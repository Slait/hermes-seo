#!/usr/bin/env python3
"""Free-tier-only client for Yandex Webmaster's enhanced URL-query export.

The export task is created with use_pro_tariff="false" in code. The caller
cannot override this value. The module never invokes paid providers or changes
site settings.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import re
import sys
import tempfile
import time
import uuid
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener
from zoneinfo import ZoneInfo

from yandex_webmaster import (
    BASE_URL,
    NoRedirectHandler,
    USER_AGENT,
    WebmasterError,
    _date_value,
    _error_message,
    _host_id,
    _user_id,
    api_get,
    get_user,
    load_config,
    profile_config_path,
    require_token,
)

MOSCOW_TZ = ZoneInfo("Europe/Moscow")
FREE_DAILY_LIMIT = 100
MAX_EXPORT_PAYLOAD_ITEMS = 100
MAX_EXPORT_UNITS = 100
MAX_DOWNLOAD_BYTES = 50 * 1024 * 1024
MAX_REGION_ROWS = 1000
TASK_ID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
EXPORT_POST_PATH_RE = re.compile(
    r"^/v4/user/[0-9]{1,20}/hosts/https?:[^/?#\s]+:[0-9]{1,5}/pro/serp/queries/download/$"
)
CSV_ALIASES = {
    "date": {"date", "дата"},
    "host": {"host", "хост"},
    "url": {"url", "страница", "адресстраницы", "адрес"},
    "query": {"query", "запрос", "поисковыйзапрос"},
    "region": {"region", "регион"},
    "clicks": {"clicks", "клики"},
    "impressions": {"impressions", "показы"},
    "position": {"position", "ranking", "позиция", "место"},
}


class WebmasterSubmissionUncertain(WebmasterError):
    """The export POST may have reached Yandex, so its quota reservation is retained."""


def _export_base_path(user_id: str | int, host_id: str) -> str:
    uid = _user_id(user_id)
    host = _host_id(host_id)
    from urllib.parse import quote
    return f"/v4/user/{uid}/hosts/{quote(host, safe=':')}/pro"


def list_export_regions(
    user_id: str | int,
    host_id: str,
    token: str,
    *,
    filter_text: str | None = None,
    limit: int = MAX_REGION_ROWS,
    opener=None,
) -> dict[str, Any]:
    if filter_text is not None and (not filter_text.strip() or len(filter_text) > 200):
        raise WebmasterError("Region filter must contain 1..200 characters.")
    if not 1 <= limit <= MAX_REGION_ROWS:
        raise WebmasterError(f"Region limit must be in the range 1..{MAX_REGION_ROWS}.")
    response = api_get(
        f"{_export_base_path(user_id, host_id)}/regions",
        {"filter": filter_text.strip() if filter_text else None, "limit": limit},
        token,
        opener=opener,
    )
    raw = response.get("regions")
    if not isinstance(raw, list):
        raise WebmasterError("Yandex Webmaster returned an invalid region directory.")
    regions = []
    seen = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        region_id, name = item.get("id"), item.get("name")
        if (
            isinstance(region_id, int) and not isinstance(region_id, bool)
            and region_id > 0 and isinstance(name, str) and name.strip()
            and region_id not in seen
        ):
            seen.add(region_id)
            regions.append({"id": region_id, "name": name.strip()})
    return {"user_id": int(_user_id(user_id)), "host_id": host_id, "regions": regions}


def available_export_dates(
    user_id: str | int,
    host_id: str,
    token: str,
    *,
    opener=None,
) -> dict[str, Any]:
    response = api_get(
        f"{_export_base_path(user_id, host_id)}/serp/dates",
        {},
        token,
        opener=opener,
    )
    raw = response.get("dates")
    if not isinstance(raw, list):
        raise WebmasterError("Yandex Webmaster returned an invalid available-dates list.")
    dates = []
    for value in raw:
        if isinstance(value, str):
            try:
                parsed = date.fromisoformat(value)
            except ValueError:
                continue
            if parsed.isoformat() == value:
                dates.append(value)
    return {
        "user_id": int(_user_id(user_id)),
        "host_id": host_id,
        "dates": sorted(set(dates), reverse=True),
    }


def _clean_export_path(value: str) -> str:
    if not isinstance(value, str) or not value or len(value) > 2048:
        raise WebmasterError("Each export path must contain 1..2048 characters.")
    from urllib.parse import unquote, urlsplit
    parsed = urlsplit(value)
    decoded_path = unquote(parsed.path)
    if (
        any(ord(char) < 32 or ord(char) == 127 for char in value + decoded_path)
        or "\\" in value or "\\" in decoded_path
    ):
        raise WebmasterError("Export paths cannot contain control characters or backslashes.")
    if (
        parsed.scheme or parsed.netloc or not parsed.path.startswith("/")
        or parsed.path.startswith("//") or parsed.fragment
        or any(part in {".", ".."} for part in decoded_path.split("/"))
    ):
        raise WebmasterError("Each export path must be a safe site-relative URL path beginning with one slash.")
    return value


def _validate_export_request(
    dates: list[str],
    paths: list[str],
    region_ids: list[int] | None,
) -> tuple[list[str], list[str], list[int], int]:
    clean_dates = []
    for value in dates:
        parsed = _date_value(value, "date")
        if parsed and parsed not in clean_dates:
            clean_dates.append(parsed)
    clean_paths = []
    for value in paths:
        path = _clean_export_path(value)
        if path not in clean_paths:
            clean_paths.append(path)
    clean_regions = []
    for value in region_ids or []:
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise WebmasterError("region_ids must contain positive integer Yandex region IDs.")
        if value not in clean_regions:
            clean_regions.append(value)
    if not clean_dates:
        raise WebmasterError("At least one --date is required.")
    if not clean_paths:
        raise WebmasterError("At least one --path is required.")
    units = len(clean_dates) * len(clean_paths)
    if len(clean_dates) + len(clean_paths) > MAX_EXPORT_PAYLOAD_ITEMS or units > MAX_EXPORT_UNITS:
        raise WebmasterError(
            "Free export request is too large. Split it so dates + paths are at most 100 "
            "and URL-days (dates × paths) are at most 100."
        )
    return clean_dates, clean_paths, clean_regions, units


def _quota_ledger_path() -> Path:
    return profile_config_path().with_name("yandex-webmaster-export-quota.json")


@contextmanager
def _quota_lock(ledger_path: Path) -> Iterator[None]:
    lock_path = ledger_path.with_name(ledger_path.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + 10
    while True:
        try:
            lock_path.mkdir()
            break
        except FileExistsError:
            try:
                if time.time() - lock_path.stat().st_mtime > 180:
                    lock_path.rmdir()
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() >= deadline:
                raise WebmasterError("Timed out waiting for the local Yandex export quota lock.")
            time.sleep(0.05)
    try:
        yield
    finally:
        try:
            lock_path.rmdir()
        except FileNotFoundError:
            pass


def _empty_ledger() -> dict[str, Any]:
    return {"schema_version": 1, "timezone": "Europe/Moscow", "days": {}, "tasks": {}}


def _read_ledger(path: Path) -> dict[str, Any]:
    if not path.exists():
        return _empty_ledger()
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise WebmasterError(f"Cannot read local export quota ledger {path}: {exc}") from None
    if (
        not isinstance(value, dict) or value.get("schema_version") != 1
        or not isinstance(value.get("days"), dict) or not isinstance(value.get("tasks"), dict)
    ):
        raise WebmasterError("Local export quota ledger is invalid; refusing to submit another task.")
    return value


def _write_ledger(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        if os.name != "nt":
            os.chmod(temporary, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
        if os.name != "nt":
            os.chmod(path, 0o600)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def _moscow_day(now: datetime | None = None) -> str:
    current = now.astimezone(MOSCOW_TZ) if now else datetime.now(MOSCOW_TZ)
    return current.date().isoformat()


def _day_entry(ledger: dict[str, Any], day: str) -> dict[str, Any]:
    entry = ledger["days"].setdefault(day, {
        "submitted_units": 0,
        "reserved_units": 0,
        "uncertain_units": 0,
        "server_free_quota_remaining": None,
    })
    for key in ("submitted_units", "reserved_units", "uncertain_units"):
        value = entry.get(key, 0)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise WebmasterError("Local export quota ledger contains invalid counters.")
    server_remaining = entry.get("server_free_quota_remaining")
    if server_remaining is not None and (
        not isinstance(server_remaining, int) or isinstance(server_remaining, bool)
        or server_remaining < 0
    ):
        raise WebmasterError("Local export quota ledger contains an invalid server quota value.")
    return entry


def _reserve_quota(path: Path, units: int, day: str) -> None:
    with _quota_lock(path):
        ledger = _read_ledger(path)
        entry = _day_entry(ledger, day)
        local_remaining = FREE_DAILY_LIMIT - (
            entry["submitted_units"] + entry["reserved_units"] + entry["uncertain_units"]
        )
        server_remaining = entry["server_free_quota_remaining"]
        available = min(local_remaining, server_remaining) if server_remaining is not None else local_remaining
        if units > available:
            raise WebmasterError(
                f"Local free-quota guard stopped this export: {available} URL-day units remain "
                f"for {day} (Moscow time), but the request needs {units}. "
                "Use export-quota to inspect the local ledger. No PRO fallback is available."
            )
        entry["reserved_units"] += units
        _write_ledger(path, ledger)


def _release_quota(path: Path, units: int, day: str) -> None:
    with _quota_lock(path):
        ledger = _read_ledger(path)
        entry = _day_entry(ledger, day)
        entry["reserved_units"] = max(0, entry["reserved_units"] - units)
        _write_ledger(path, ledger)


def _mark_quota_uncertain(path: Path, units: int, day: str) -> None:
    with _quota_lock(path):
        ledger = _read_ledger(path)
        entry = _day_entry(ledger, day)
        entry["reserved_units"] = max(0, entry["reserved_units"] - units)
        entry["uncertain_units"] += units
        _write_ledger(path, ledger)


def _commit_quota(
    path: Path,
    units: int,
    day: str,
    response: dict[str, Any],
    metadata: dict[str, Any],
) -> None:
    with _quota_lock(path):
        ledger = _read_ledger(path)
        entry = _day_entry(ledger, day)
        entry["reserved_units"] = max(0, entry["reserved_units"] - units)
        entry["submitted_units"] += units
        remaining = response.get("free_quota_remaining")
        if isinstance(remaining, int) and not isinstance(remaining, bool) and remaining >= 0:
            entry["server_free_quota_remaining"] = remaining
        task_id = response["task_id"]
        ledger["tasks"][task_id] = metadata
        _write_ledger(path, ledger)


def export_quota_snapshot(
    ledger_path: Path | None = None,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    path = ledger_path or _quota_ledger_path()
    day = _moscow_day(now)
    with _quota_lock(path):
        ledger = _read_ledger(path)
        entry = _day_entry(ledger, day)
        local_remaining = max(
            0,
            FREE_DAILY_LIMIT - entry["submitted_units"] - entry["reserved_units"] - entry["uncertain_units"],
        )
        server_remaining = entry["server_free_quota_remaining"]
        return {
            "date_moscow": day,
            "daily_free_limit": FREE_DAILY_LIMIT,
            "submitted_by_this_installation": entry["submitted_units"],
            "reserved": entry["reserved_units"],
            "uncertain_submissions": entry["uncertain_units"],
            "local_estimated_remaining": local_remaining,
            "last_server_reported_free_remaining": server_remaining,
            "effective_estimated_remaining": min(local_remaining, server_remaining)
            if server_remaining is not None else local_remaining,
            "ledger_file": str(path),
            "note": (
                "Local estimate only; usage in Yandex UI or other clients may differ. "
                "Every export task is nevertheless submitted with use_pro_tariff=false."
            ),
        }


def _export_post(
    user_id: str | int,
    host_id: str,
    dates: list[str],
    paths: list[str],
    region_ids: list[int],
    token: str,
    opener=None,
) -> dict[str, Any]:
    uid = _user_id(user_id)
    from urllib.parse import quote
    host = quote(_host_id(host_id), safe=":")
    path = f"/v4/user/{uid}/hosts/{host}/pro/serp/queries/download/"
    if not EXPORT_POST_PATH_RE.fullmatch(path):
        raise WebmasterError("Invalid enhanced-export endpoint.")
    # Deliberately hard-coded. There is no CLI flag or function argument for PRO.
    payload = {
        "dates": dates,
        "paths": paths,
        "region_ids": region_ids,
        "use_pro_tariff": "false",
    }
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    request = Request(
        f"{BASE_URL}{path}",
        data=body,
        headers={
            "Authorization": f"OAuth {token}",
            "Accept": "application/json",
            "Content-Type": "application/json; charset=UTF-8",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    client = opener or build_opener(NoRedirectHandler())
    try:
        with client.open(request, timeout=30) as response:
            raw = response.read()
    except HTTPError as exc:
        message = _error_message(exc.code, exc.read(), token)
        if exc.code >= 500:
            raise WebmasterSubmissionUncertain(
                "Yandex returned a server error after export submission; the task may have been created. "
                "The local quota reservation was retained. Check Yandex Webmaster before retrying."
            ) from None
        if exc.code == 403:
            raise WebmasterError(
                "Yandex rejected the basic export request (403). No PRO tariff was requested. "
                "Check free quota and Webmaster access."
            ) from None
        raise WebmasterError(message) from None
    except URLError:
        raise WebmasterSubmissionUncertain(
            "Connection failed during export submission; Yandex may have received the task. "
            "The local quota reservation was retained. Check Yandex Webmaster before retrying."
        ) from None
    try:
        result = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise WebmasterSubmissionUncertain(
            "Yandex accepted the HTTP request but returned an unreadable task response. "
            "The local quota reservation was retained; check Yandex Webmaster before retrying."
        ) from None
    if not isinstance(result, dict) or not isinstance(result.get("task_id"), str) or not TASK_ID_RE.fullmatch(result["task_id"]):
        raise WebmasterSubmissionUncertain(
            "Yandex returned an invalid export task response. The local quota reservation was retained."
        )
    safe = {"task_id": result["task_id"]}
    for key in (
        "free_quota_used", "pro_quota_used", "total_quota_used",
        "free_quota_remaining", "pro_quota_remaining",
    ):
        value = result.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            safe[key] = value
    if "free_quota_used" not in safe or "pro_quota_used" not in safe or "free_quota_remaining" not in safe:
        raise WebmasterSubmissionUncertain(
            "Yandex omitted required quota accounting fields. The local quota reservation was retained."
        )
    return safe


def submit_enhanced_export(
    user_id: str | int,
    host_id: str,
    dates: list[str],
    paths: list[str],
    token: str,
    *,
    region_ids: list[int] | None = None,
    ledger_path: Path | None = None,
    opener=None,
    now: datetime | None = None,
) -> dict[str, Any]:
    clean_dates, clean_paths, clean_regions, units = _validate_export_request(dates, paths, region_ids)
    available = available_export_dates(user_id, host_id, token, opener=opener)["dates"]
    missing = sorted(set(clean_dates) - set(available))
    if missing:
        raise WebmasterError(
            "Some selected dates are not currently available in Yandex Webmaster: "
            + ", ".join(missing[:10])
        )
    path = ledger_path or _quota_ledger_path()
    day = _moscow_day(now)
    _reserve_quota(path, units, day)
    try:
        response = _export_post(
            user_id, host_id, clean_dates, clean_paths, clean_regions, token, opener=opener
        )
    except WebmasterSubmissionUncertain:
        _mark_quota_uncertain(path, units, day)
        raise
    except WebmasterError:
        _release_quota(path, units, day)
        raise
    metadata = {
        "host_id": host_id,
        "dates": clean_dates,
        "paths": clean_paths,
        "region_ids": clean_regions,
        "requested_url_day_units": units,
        "submitted_on_moscow_date": day,
    }
    _commit_quota(path, units, day, response, metadata)
    response.update({
        "host_id": host_id,
        "requested_url_day_units": units,
        "use_pro_tariff": False,
        "paid_quota_used_detected": response.get("pro_quota_used", 0) != 0,
        "quota_ledger_date_moscow": day,
    })
    return response


def export_task_status(
    user_id: str | int,
    host_id: str,
    task_id: str,
    token: str,
    *,
    opener=None,
) -> dict[str, Any]:
    if not TASK_ID_RE.fullmatch(str(task_id)):
        raise WebmasterError("task_id must be a UUID returned by export-submit.")
    from urllib.parse import quote
    uid = _user_id(user_id)
    host = quote(_host_id(host_id), safe=":")
    response = api_get(
        f"/v4/user/{uid}/hosts/{host}/pro/serp/queries/download/{task_id}",
        {},
        token,
        opener=opener,
    )
    status = response.get("download_status")
    if status not in {"IN_PROGRESS", "SUCCESS", "FAILED"}:
        raise WebmasterError("Yandex Webmaster returned an unknown export task status.")
    result = {"task_id": task_id, "download_status": status}
    if status == "SUCCESS":
        url = response.get("url")
        if not isinstance(url, str):
            raise WebmasterError("Yandex reports export success but did not provide a download URL.")
        result["download_url"] = url
    if status == "FAILED":
        for key in ("error_code", "error_message"):
            value = response.get(key)
            if isinstance(value, str):
                result[key] = value[:300]
    return result


def _download_csv(url: str, opener=None) -> bytes:
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https" or parsed.hostname != "storage.mds.yandex.net"
        or parsed.username or parsed.password or parsed.port not in (None, 443)
        or not parsed.path.startswith("/get-webmaster-download/")
        or parsed.fragment
    ):
        raise WebmasterError("Yandex export download URL failed the HTTPS storage-host safety check.")
    request = Request(
        url,
        headers={"Accept": "text/csv, application/octet-stream", "User-Agent": USER_AGENT},
        method="GET",
    )
    client = opener or build_opener(NoRedirectHandler())
    try:
        with client.open(request, timeout=60) as response:
            payload = response.read(MAX_DOWNLOAD_BYTES + 1)
    except HTTPError as exc:
        raise WebmasterError(f"Yandex export download failed with HTTP {exc.code}.") from None
    except URLError:
        raise WebmasterError("Cannot download the Yandex export file.") from None
    if len(payload) > MAX_DOWNLOAD_BYTES:
        raise WebmasterError(f"Yandex export exceeds the {MAX_DOWNLOAD_BYTES // (1024 * 1024)} MiB safety limit.")
    return payload


def _header_key(value: str) -> str:
    return re.sub(r"[^a-zа-я0-9]+", "", value.strip().lower().replace("ё", "е"))


def _csv_number(value: str | None) -> float | None:
    if value is None:
        return None
    text = value.strip().replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    if not text or text in {"-", "—", "n/a", "N/A"}:
        return None
    if "," in text and "." not in text:
        text = text.replace(",", ".")
    try:
        result = float(text)
    except ValueError:
        raise WebmasterError(f"Yandex CSV contains a non-numeric metric: {value[:40]!r}.") from None
    if not math.isfinite(result) or result < 0:
        raise WebmasterError("Yandex CSV contains a negative or non-finite metric.")
    return result


def _host_name(value: str) -> str | None:
    candidate = value.strip()
    if not candidate:
        return None
    if candidate.startswith("http:") and "://" not in candidate:
        candidate = candidate.replace("http:", "http://", 1)
    elif candidate.startswith("https:") and "://" not in candidate:
        candidate = candidate.replace("https:", "https://", 1)
    elif "://" not in candidate:
        candidate = "https://" + candidate
    try:
        parsed = urlsplit(candidate)
        if not parsed.hostname:
            return None
        return parsed.hostname.encode("idna").decode("ascii").lower()
    except (UnicodeError, ValueError):
        return None


def _expected_host(host_id: str) -> str:
    clean = _host_id(host_id)
    _, rest = clean.split(":", 1)
    host = rest.rsplit(":", 1)[0]
    try:
        return host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise WebmasterError("Cannot normalize the configured Yandex host ID.") from None


def _normalise_region(value: str) -> str:
    return re.sub(r"[^a-zа-я0-9]+", "", value.strip().lower().replace("ё", "е"))


def _region_lookup(regions: list[dict[str, Any]]) -> dict[str, int]:
    candidates: dict[str, set[int]] = {}
    for item in regions:
        name, region_id = item.get("name"), item.get("id")
        if isinstance(name, str) and isinstance(region_id, int):
            candidates.setdefault(_normalise_region(name), set()).add(region_id)
    return {name: next(iter(ids)) for name, ids in candidates.items() if len(ids) == 1}


def parse_enhanced_export_csv(
    payload: bytes,
    host_id: str,
    *,
    requested_region_ids: list[int] | None = None,
    regions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if not payload or len(payload) > MAX_DOWNLOAD_BYTES:
        raise WebmasterError("Yandex export CSV is empty or exceeds the download size limit.")
    try:
        content = payload.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise WebmasterError("Yandex export CSV is not valid UTF-8.") from None
    sample = content[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        reader = csv.DictReader(io.StringIO(content), dialect=dialect)
    except csv.Error:
        first_line = sample.splitlines()[0] if sample.splitlines() else ""
        delimiter = max((",", ";", "\t"), key=lambda item: first_line.count(item))
        reader = csv.DictReader(io.StringIO(content), delimiter=delimiter)
    if not reader.fieldnames:
        raise WebmasterError("Yandex export CSV has no header row.")
    aliases = {alias: key for key, values in CSV_ALIASES.items() for alias in values}
    columns = {}
    for header in reader.fieldnames:
        field = aliases.get(_header_key(header))
        if field:
            columns[field] = header
    required = {"date", "url", "query", "region"}
    if not required.issubset(columns):
        missing = ", ".join(sorted(required - set(columns)))
        raise WebmasterError(f"Yandex export CSV is missing required columns: {missing}.")
    selected_regions = list(dict.fromkeys(requested_region_ids or []))
    region_names = {
        item["id"]: item["name"]
        for item in (regions or [])
        if isinstance(item, dict)
        and isinstance(item.get("id"), int)
        and not isinstance(item.get("id"), bool)
        and isinstance(item.get("name"), str)
    }
    region_ids_by_name = _region_lookup(regions or [])
    expected_host = _expected_host(host_id)
    grouped: dict[int | None, dict[str, Any]] = {}
    skipped_empty_rows = 0
    parsed_rows = 0
    observed_dates: set[str] = set()
    for row in reader:
        if not isinstance(row, dict):
            continue
        query = str(row.get(columns["query"], "") or "").strip()
        url = str(row.get(columns["url"], "") or "").strip()
        if not query and not url:
            skipped_empty_rows += 1
            continue
        if not query or not url:
            raise WebmasterError("Yandex CSV contains a row without both query and URL.")
        if len(query) > 500 or len(url) > 2048:
            raise WebmasterError("Yandex CSV query or URL exceeds the supported length limit.")
        raw_date = str(row.get(columns["date"], "") or "").strip()
        day = _date_value(raw_date, "CSV date")
        from urllib.parse import urlsplit
        parsed_url = urlsplit(url)
        if (
            parsed_url.scheme not in {"http", "https"} or not parsed_url.hostname
            or parsed_url.username or parsed_url.password
        ):
            raise WebmasterError("Yandex CSV contains an unsafe or non-HTTP landing URL.")
        try:
            url_host = parsed_url.hostname.encode("idna").decode("ascii").lower()
        except UnicodeError:
            raise WebmasterError("Yandex CSV contains an invalid internationalized URL host.") from None
        if url_host != expected_host:
            raise WebmasterError("Yandex CSV contains a URL outside the selected Webmaster host.")
        if "host" in columns:
            csv_host = _host_name(str(row.get(columns["host"], "") or ""))
            if csv_host and csv_host != expected_host:
                raise WebmasterError("Yandex CSV host column does not match the selected Webmaster site.")
        region_text = str(row.get(columns["region"], "") or "").strip()
        region_id: int | None = None
        if region_text.isdigit() and int(region_text) > 0:
            region_id = int(region_text)
        elif len(selected_regions) == 1:
            region_id = selected_regions[0]
        elif region_text:
            region_id = region_ids_by_name.get(_normalise_region(region_text))
        if region_id is None and region_text:
            raise WebmasterError(
                f"Cannot map CSV region {region_text!r} to a Yandex region ID. "
                "Run export-regions and check the region name before importing."
            )
        if region_id is None and not region_text and not selected_regions:
            raise WebmasterError(
                "Yandex CSV row has no region label and no region filter was selected; "
                "refusing to merge unknown regional data."
            )
        if region_id is None and len(selected_regions) > 1:
            raise WebmasterError("CSV rows without a region cannot be split across multiple selected regions.")
        if region_id is None and len(selected_regions) == 1:
            region_id = selected_regions[0]
        if selected_regions and region_id is not None and region_id not in selected_regions:
            raise WebmasterError("Yandex CSV contains a region outside the submitted region filter.")
        run = grouped.setdefault(region_id, {
            "region_id": region_id,
            "region_name": region_names.get(region_id) or region_text or None,
            "text_indicator": "QUERY",
            "records": [],
        })
        statistics = []
        for column, field in (("clicks", "CLICKS"), ("impressions", "IMPRESSIONS"), ("position", "POSITION")):
            if column in columns:
                number = _csv_number(str(row.get(columns[column], "") or ""))
                if number is not None:
                    statistics.append({"date": day, "field": field, "value": number})
        run["records"].append({
            "text_indicator": {"type": "QUERY", "value": query},
            "popular_complementary_indicator": {"type": "URL", "value": url},
            "statistics": statistics,
        })
        parsed_rows += 1
        observed_dates.add(day)
    runs = [grouped[key] for key in sorted(grouped, key=lambda value: value or 0)]
    sorted_dates = sorted(observed_dates)
    return {
        "source": "Yandex Webmaster enhanced URL-query export (beta)",
        "host_id": host_id,
        "date_window": {
            "from": sorted_dates[0] if sorted_dates else None,
            "to": sorted_dates[-1] if sorted_dates else None,
            "dates": sorted_dates,
        },
        "runs": runs,
        "summary": {
            "parsed_rows": parsed_rows,
            "skipped_empty_rows": skipped_empty_rows,
            "region_count": len(runs),
            "regions": [
                {"region_id": run["region_id"], "region": run["region_name"], "rows": len(run["records"])}
                for run in runs
            ],
        },
        "limitations": [
            "The export contains only the requested URL/date/region scope.",
            "An empty export row set means no rows were returned for this scope, not proof of zero search demand.",
            "Average position is preserved per date; downstream aggregation must weight it by impressions.",
        ],
    }


def _task_metadata(task_id: str, ledger_path: Path) -> dict[str, Any]:
    with _quota_lock(ledger_path):
        ledger = _read_ledger(ledger_path)
        value = ledger["tasks"].get(task_id)
        return value if isinstance(value, dict) else {}


def download_enhanced_export(
    user_id: str | int,
    host_id: str,
    task_id: str,
    token: str,
    output_path: Path,
    *,
    region_ids: list[int] | None = None,
    ledger_path: Path | None = None,
    api_opener=None,
    download_opener=None,
) -> dict[str, Any]:
    ledger = ledger_path or _quota_ledger_path()
    metadata = _task_metadata(task_id, ledger)
    selected_regions = list(dict.fromkeys(region_ids if region_ids is not None else metadata.get("region_ids", [])))
    if any(
        isinstance(value, bool) or not isinstance(value, int) or value <= 0
        for value in selected_regions
    ):
        raise WebmasterError("region_ids must contain positive integer Yandex region IDs.")
    status = export_task_status(user_id, host_id, task_id, token, opener=api_opener)
    if status["download_status"] == "IN_PROGRESS":
        return {"task_id": task_id, "download_status": "IN_PROGRESS", "downloaded": False}
    if status["download_status"] == "FAILED":
        raise WebmasterError(
            "Yandex export task failed: "
            + str(status.get("error_code", "unknown"))
            + " "
            + str(status.get("error_message", ""))[:200]
        )
    csv_bytes = _download_csv(status["download_url"], opener=download_opener)
    regions = []
    if len(selected_regions) != 1:
        regions = list_export_regions(user_id, host_id, token, limit=MAX_REGION_ROWS, opener=api_opener)["regions"]
    result = parse_enhanced_export_csv(
        csv_bytes,
        host_id,
        requested_region_ids=selected_regions,
        regions=regions,
    )
    result["task_id"] = task_id
    result["requested_dates"] = metadata.get("dates", [])
    if metadata.get("dates"):
        result["date_window"] = {
            "from": min(metadata["dates"]),
            "to": max(metadata["dates"]),
            "dates": metadata["dates"],
        }
    result["requested_paths"] = metadata.get("paths", [])
    result["requested_region_ids"] = selected_regions
    target = output_path.expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    target.write_text(rendered, encoding="utf-8")
    return {
        "task_id": task_id,
        "download_status": "SUCCESS",
        "downloaded": True,
        "output": str(target),
        **result["summary"],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Free-tier-only Yandex Webmaster enhanced URL-query export")
    sub = parser.add_subparsers(dest="command", required=True)

    regions = sub.add_parser("export-regions", help="list regions available for enhanced export")
    regions.add_argument("--host-id", required=True)
    regions.add_argument("--user-id")
    regions.add_argument("--filter")
    regions.add_argument("--limit", type=int, default=MAX_REGION_ROWS)

    dates = sub.add_parser("export-dates", help="list dates available for enhanced export")
    dates.add_argument("--host-id", required=True)
    dates.add_argument("--user-id")

    sub.add_parser("export-quota", help="inspect the local basic-tier quota ledger; makes no API call")

    submit = sub.add_parser("export-submit", help="submit a basic-tier URL/date export task (never PRO)")
    submit.add_argument("--host-id", required=True)
    submit.add_argument("--user-id")
    submit.add_argument("--path", action="append", required=True, help="site-relative URL path; repeat for multiple URLs")
    submit.add_argument("--date", action="append", required=True, help="available YYYY-MM-DD date; repeat for multiple dates")
    submit.add_argument("--region-id", type=int, action="append", default=[])

    status = sub.add_parser("export-status", help="check export task status without exposing the temporary download URL")
    status.add_argument("--host-id", required=True)
    status.add_argument("--user-id")
    status.add_argument("--task-id", required=True)

    download = sub.add_parser("export-download", help="download and normalize a completed export to mapper JSON")
    download.add_argument("--host-id", required=True)
    download.add_argument("--user-id")
    download.add_argument("--task-id", required=True)
    download.add_argument("--region-id", type=int, action="append")
    download.add_argument("--output", required=True)
    return parser


def _emit(value: dict[str, Any]) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "export-quota":
            _emit(export_quota_snapshot())
            return 0
        config = load_config()
        token = require_token(config)
        if args.command == "export-regions":
            uid = args.user_id or get_user(token)["user_id"]
            result = list_export_regions(uid, args.host_id, token, filter_text=args.filter, limit=args.limit)
        elif args.command == "export-dates":
            uid = args.user_id or __import__("yandex_webmaster").get_user(token)["user_id"]
            result = available_export_dates(uid, args.host_id, token)
        elif args.command == "export-submit":
            uid = args.user_id or __import__("yandex_webmaster").get_user(token)["user_id"]
            result = submit_enhanced_export(
                uid, args.host_id, args.date, args.path, token, region_ids=args.region_id
            )
        elif args.command == "export-status":
            uid = args.user_id or __import__("yandex_webmaster").get_user(token)["user_id"]
            status = export_task_status(uid, args.host_id, args.task_id, token)
            result = {
                "task_id": status["task_id"],
                "download_status": status["download_status"],
                "download_ready": status["download_status"] == "SUCCESS",
                **{key: status[key] for key in ("error_code", "error_message") if key in status},
            }
        elif args.command == "export-download":
            uid = args.user_id or __import__("yandex_webmaster").get_user(token)["user_id"]
            result = download_enhanced_export(
                uid, args.host_id, args.task_id, token, Path(args.output), region_ids=args.region_id
            )
        else:
            raise WebmasterError("Unsupported enhanced-export command.")
        _emit(result)
        return 0
    except (WebmasterError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
