#!/usr/bin/env python3
"""Read-only client for the official Yandex Webmaster API.

Only GET endpoints are implemented. The client never verifies sites, submits
recrawl requests, edits settings, or invokes paid third-party services.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
from datetime import date
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

BASE_URL = "https://api.webmaster.yandex.net"
USER_AGENT = "Hermes-SEO-Russia/0.3.0"
USER_ID_RE = re.compile(r"^[0-9]{1,20}$")
HOST_ID_RE = re.compile(r"^https?:[^/?#\s]+:[0-9]{1,5}$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
ORDER_FIELDS = {"TOTAL_SHOWS", "TOTAL_CLICKS"}
DEVICE_TYPES = {"ALL", "DESKTOP", "MOBILE_AND_TABLET", "MOBILE", "TABLET"}
QUERY_INDICATORS = {"TOTAL_SHOWS", "TOTAL_CLICKS", "AVG_SHOW_POSITION", "AVG_CLICK_POSITION"}
QUERY_ANALYTICS_INDICATORS = {"QUERY", "URL"}
QUERY_ANALYTICS_FIELDS = {"IMPRESSIONS", "POSITION", "CLICKS", "CTR", "DEMAND"}
SEARCH_LOCATIONS = {
    "ALL_LOCATIONS",
    "ALL_LOCATIONS_ORGANIC",
    "WEB_LOCATION",
    "DYNAMIC_LOCATION_ALL",
    "DYNAMIC_LOCATION_BASIC",
    "DYNAMIC_LOCATION_ADDITIONAL",
}
TEXT_OPERATIONS = {"TEXT_CONTAINS", "TEXT_MATCH", "TEXT_DOES_NOT_CONTAIN"}
ANALYTICS_MAX_ROWS = 5000
ANALYTICS_MAX_QUERY_CHARS = 500
ANALYTICS_MAX_URL_FILTER_CHARS = 2048
READ_ONLY_POST_PATH_RE = re.compile(
    r"^/v4/user/[0-9]{1,20}/hosts/https?:[^/?#\s]+:[0-9]{1,5}/query-analytics/list$"
)


class WebmasterError(RuntimeError):
    """Safe-to-display API or configuration error."""


class NoRedirectHandler(HTTPRedirectHandler):
    """Never forward OAuth credentials to a redirect destination."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


def profile_config_path() -> Path:
    try:
        from profile_paths import profile_dir

        return profile_dir() / "yandex-webmaster.json"
    except (ImportError, ValueError) as exc:
        raise WebmasterError(f"Cannot resolve the SEO profile directory: {exc}") from exc


def load_config(
    config_path: Path | None = None,
    environ: dict[str, str] | None = None,
) -> dict[str, Any]:
    env = os.environ if environ is None else environ
    path = config_path or profile_config_path()
    config: dict[str, Any] = {}
    if path.is_file():
        if os.name != "nt":
            try:
                permissions = stat.S_IMODE(path.stat().st_mode)
            except OSError as exc:
                raise WebmasterError(f"Cannot inspect {path}: {exc}") from exc
            if permissions & 0o077:
                raise WebmasterError(
                    f"Token file permissions are too open: {path}. Run chmod 600 on this file."
                )
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise WebmasterError(f"Cannot read {path}: {exc}") from exc
        if not isinstance(loaded, dict):
            raise WebmasterError(f"Configuration must be a JSON object: {path}")
        config = loaded
    token = str(env.get("YANDEX_WEBMASTER_TOKEN", "") or config.get("access_token", "")).strip()
    if token:
        config["access_token"] = token
    return config


def require_token(config: dict[str, Any]) -> str:
    token = str(config.get("access_token", "")).strip()
    if not token:
        raise WebmasterError(
            "Yandex Webmaster OAuth token is not configured. Set YANDEX_WEBMASTER_TOKEN "
            f"or add access_token to {profile_config_path()}."
        )
    return token


def _error_message(code: int, body: bytes, token: str = "") -> str:
    try:
        data = json.loads(body.decode("utf-8", errors="replace"))
        detail = data.get("error_message") or data.get("message") or data.get("error_code")
        detail = str(detail or "").strip()
        if token:
            detail = detail.replace(token, "<redacted>")
    except (ValueError, AttributeError):
        detail = ""
    if code == 401:
        return "Yandex Webmaster rejected the OAuth token (401). Check that it is valid and not expired."
    if code == 403:
        return (
            "Yandex Webmaster denied access (403). Check the OAuth application permissions, "
            "token owner, and access to this site."
        )
    if code == 404:
        return "Yandex Webmaster could not find this site or its data (404). Check host_id and site verification."
    if code == 429:
        return "Yandex Webmaster request quota was exceeded (429). Wait before retrying; no automatic retry was made."
    if code in (301, 302, 303, 307, 308):
        return "Yandex Webmaster attempted an HTTP redirect. The request was stopped to protect the OAuth token."
    return f"Yandex Webmaster API returned HTTP {code}" + (f": {detail[:400]}" if detail else ".")


def api_get(
    path: str,
    params: dict[str, Any],
    token: str,
    opener=None,
) -> dict[str, Any]:
    if not path.startswith("/v4/") or ".." in path.split("/"):
        raise WebmasterError("Invalid API path.")
    query = urlencode({key: value for key, value in params.items() if value is not None and value != ""})
    url = f"{BASE_URL}{path}" + (f"?{query}" if query else "")
    request = Request(
        url,
        headers={
            "Authorization": f"OAuth {token}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="GET",
    )
    client = opener or build_opener(NoRedirectHandler())
    try:
        with client.open(request, timeout=30) as response:
            payload = response.read()
    except HTTPError as exc:
        raise WebmasterError(_error_message(exc.code, exc.read(), token)) from None
    except URLError as exc:
        raise WebmasterError(f"Cannot reach Yandex Webmaster API: {exc.reason}") from None
    try:
        result = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WebmasterError(f"Yandex Webmaster returned invalid JSON: {exc}") from None
    if not isinstance(result, dict):
        raise WebmasterError("Yandex Webmaster returned an unexpected response.")
    return result


def api_post_readonly(
    path: str,
    payload: dict[str, Any],
    token: str,
    opener=None,
) -> dict[str, Any]:
    """Call the one allowlisted read-only analytics endpoint that uses POST."""
    if not READ_ONLY_POST_PATH_RE.fullmatch(path):
        raise WebmasterError("POST is restricted to the read-only query-analytics endpoint.")
    if not isinstance(payload, dict):
        raise WebmasterError("Query analytics payload must be a JSON object.")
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
        raise WebmasterError(_error_message(exc.code, exc.read(), token)) from None
    except URLError as exc:
        raise WebmasterError(f"Cannot reach Yandex Webmaster API: {exc.reason}") from None
    try:
        result = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise WebmasterError("Yandex Webmaster returned invalid JSON.") from None
    if not isinstance(result, dict):
        raise WebmasterError("Yandex Webmaster returned an unexpected response.")
    return result


def _user_id(value: str | int) -> str:
    result = str(value).strip()
    if not USER_ID_RE.fullmatch(result):
        raise WebmasterError("user_id must be a numeric Yandex Webmaster user ID.")
    return result


def _host_id(value: str) -> str:
    result = str(value).strip()
    if not HOST_ID_RE.fullmatch(result):
        raise WebmasterError(
            "host_id must be copied from the hosts command (for example, https:example.ru:443)."
        )
    return result


def _date_value(value: str | None, label: str) -> str | None:
    if value is None:
        return None
    if not DATE_RE.fullmatch(value):
        raise WebmasterError(f"{label} must use YYYY-MM-DD.")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise WebmasterError(f"{label} is not a valid calendar date.") from exc
    return value


def get_user(token: str) -> dict[str, int]:
    response = api_get("/v4/user", {}, token)
    return {"user_id": int(_user_id(response.get("user_id", "")))}


def list_hosts(user_id: str | int, token: str) -> dict[str, Any]:
    uid = _user_id(user_id)
    response = api_get(f"/v4/user/{uid}/hosts", {}, token)
    hosts = []
    for item in response.get("hosts", []):
        if not isinstance(item, dict):
            continue
        mirror = item.get("main_mirror")
        safe_mirror = None
        if isinstance(mirror, dict):
            safe_mirror = {
                key: mirror.get(key)
                for key in ("host_id", "ascii_host_url", "unicode_host_url", "verified")
                if key in mirror
            }
        safe_host = {
            key: item.get(key)
            for key in ("host_id", "ascii_host_url", "unicode_host_url", "verified")
            if key in item
        }
        if safe_mirror is not None:
            safe_host["main_mirror"] = safe_mirror
        hosts.append(safe_host)
    return {"user_id": int(uid), "hosts": hosts}


def site_summary(user_id: str | int, host_id: str, token: str) -> dict[str, Any]:
    uid = _user_id(user_id)
    host = quote(_host_id(host_id), safe=":")
    response = api_get(f"/v4/user/{uid}/hosts/{host}/summary", {}, token)
    result = {
        key: response.get(key)
        for key in ("sqi", "excluded_pages_count", "searchable_pages_count", "site_problems")
        if key in response
    }
    result.update({"user_id": int(uid), "host_id": host_id})
    return result


def popular_queries(
    user_id: str | int,
    host_id: str,
    token: str,
    *,
    order_by: str = "TOTAL_SHOWS",
    device_type_indicator: str = "ALL",
    date_from: str | None = None,
    date_to: str | None = None,
    offset: int = 0,
    limit: int = 500,
) -> dict[str, Any]:
    uid = _user_id(user_id)
    host = quote(_host_id(host_id), safe=":")
    if order_by not in ORDER_FIELDS:
        raise WebmasterError(f"order_by must be one of: {', '.join(sorted(ORDER_FIELDS))}.")
    if device_type_indicator not in DEVICE_TYPES:
        raise WebmasterError(f"device_type_indicator must be one of: {', '.join(sorted(DEVICE_TYPES))}.")
    date_from = _date_value(date_from, "date_from")
    date_to = _date_value(date_to, "date_to")
    if date_from and date_to and date_from > date_to:
        raise WebmasterError("date_from must not be later than date_to.")
    if offset < 0 or not 1 <= limit <= 500:
        raise WebmasterError("offset must be at least 0 and limit must be in the range 1..500.")
    params = {
        "order_by": order_by,
        "device_type_indicator": device_type_indicator,
        "date_from": date_from,
        "date_to": date_to,
        "offset": offset,
        "limit": limit,
    }
    response = api_get(f"/v4/user/{uid}/hosts/{host}/search-queries/popular", params, token)
    queries = []
    for item in response.get("queries", []):
        if not isinstance(item, dict):
            continue
        raw_indicators = item.get("indicators")
        indicators = {}
        if isinstance(raw_indicators, dict):
            indicators = {
                key: value
                for key, value in raw_indicators.items()
                if key in QUERY_INDICATORS and isinstance(value, (int, float, str))
            }
        queries.append(
            {
                "query_id": item.get("query_id"),
                "query_text": item.get("query_text"),
                "indicators": indicators,
            }
        )
    return {
        "user_id": int(uid),
        "host_id": host_id,
        "order_by": order_by,
        "device_type_indicator": device_type_indicator,
        "date_from": response.get("date_from"),
        "date_to": response.get("date_to"),
        "count": response.get("count"),
        "queries": queries,
    }


def _safe_analytics_indicator(value: Any) -> dict[str, str] | None:
    if not isinstance(value, dict):
        return None
    kind, text = value.get("type"), value.get("value")
    if kind not in QUERY_ANALYTICS_INDICATORS or not isinstance(text, str) or not text.strip():
        return None
    maximum = ANALYTICS_MAX_QUERY_CHARS if kind == "QUERY" else ANALYTICS_MAX_URL_FILTER_CHARS
    if len(text) > maximum:
        return None
    return {"type": kind, "value": text.strip()}


def query_analytics_page(
    user_id: str | int,
    host_id: str,
    token: str,
    *,
    text_indicator: str = "QUERY",
    device_type_indicator: str = "ALL",
    search_location: str = "WEB_LOCATION",
    region_ids: list[int] | None = None,
    query: str | None = None,
    url_contains: str | None = None,
    offset: int = 0,
    limit: int = 500,
    opener=None,
) -> dict[str, Any]:
    """Fetch one page of query↔URL visibility data; this endpoint is read-only."""
    uid = _user_id(user_id)
    host = quote(_host_id(host_id), safe=":")
    if text_indicator not in QUERY_ANALYTICS_INDICATORS:
        raise WebmasterError("text_indicator must be QUERY or URL.")
    if device_type_indicator not in DEVICE_TYPES:
        raise WebmasterError(f"device_type_indicator must be one of: {', '.join(sorted(DEVICE_TYPES))}.")
    if search_location not in SEARCH_LOCATIONS:
        raise WebmasterError(f"search_location must be one of: {', '.join(sorted(SEARCH_LOCATIONS))}.")
    if offset < 0 or not 1 <= limit <= 500:
        raise WebmasterError("offset must be at least 0 and limit must be in the range 1..500.")
    if query is not None and (not query.strip() or len(query) > ANALYTICS_MAX_QUERY_CHARS):
        raise WebmasterError(f"query must contain 1..{ANALYTICS_MAX_QUERY_CHARS} characters.")
    if url_contains is not None and (
        not url_contains.strip() or len(url_contains) > ANALYTICS_MAX_URL_FILTER_CHARS
    ):
        raise WebmasterError(f"url_contains must contain 1..{ANALYTICS_MAX_URL_FILTER_CHARS} characters.")
    clean_regions: list[int] = []
    for region_id in region_ids or []:
        if isinstance(region_id, bool) or not isinstance(region_id, int) or region_id <= 0:
            raise WebmasterError("region_ids must contain positive integer Yandex region IDs.")
        if region_id not in clean_regions:
            clean_regions.append(region_id)

    text_filters = []
    if query is not None:
        text_filters.append({
            "text_indicator": "QUERY",
            "operation": "TEXT_MATCH",
            "value": query.strip(),
        })
    if url_contains is not None:
        text_filters.append({
            "text_indicator": "URL",
            "operation": "TEXT_CONTAINS",
            "value": url_contains.strip(),
        })
    payload: dict[str, Any] = {
        "offset": offset,
        "limit": limit,
        "device_type_indicator": device_type_indicator,
        "search_location": search_location,
        "text_indicator": text_indicator,
    }
    if clean_regions:
        payload["region_ids"] = clean_regions
    if text_filters:
        payload["filters"] = {"text_filters": text_filters}

    path = f"/v4/user/{uid}/hosts/{host}/query-analytics/list"
    response = api_post_readonly(path, payload, token, opener=opener)
    raw_records = response.get("text_indicator_to_statistics", [])
    if not isinstance(raw_records, list):
        raise WebmasterError("Yandex Webmaster returned an invalid query-analytics record list.")

    records = []
    for item in raw_records:
        if not isinstance(item, dict):
            continue
        primary = _safe_analytics_indicator(item.get("text_indicator"))
        complementary = _safe_analytics_indicator(item.get("popular_complementary_indicator"))
        if primary is None or complementary is None or primary["type"] == complementary["type"]:
            continue
        raw_statistics = item.get("statistics")
        statistics = []
        if isinstance(raw_statistics, list):
            for statistic in raw_statistics:
                if not isinstance(statistic, dict):
                    continue
                field = statistic.get("field")
                value = statistic.get("value")
                day = statistic.get("date")
                if (
                    field in QUERY_ANALYTICS_FIELDS
                    and isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and isinstance(day, str)
                    and DATE_RE.fullmatch(day)
                ):
                    statistics.append({"date": day, "field": field, "value": float(value)})
        records.append({
            "text_indicator": primary,
            "popular_complementary_indicator": complementary,
            "statistics": statistics,
        })

    count = response.get("count")
    if not isinstance(count, int) or isinstance(count, bool) or count < 0:
        count = None
    return {
        "user_id": int(uid),
        "host_id": host_id,
        "text_indicator": text_indicator,
        "device_type_indicator": device_type_indicator,
        "search_location": search_location,
        "region_ids": clean_regions,
        "offset": offset,
        "limit": limit,
        "count": count,
        "records": records,
        "date_window": "last_14_days",
    }


def fetch_query_analytics(
    user_id: str | int,
    host_id: str,
    token: str,
    *,
    text_indicator: str = "QUERY",
    device_type_indicator: str = "ALL",
    search_location: str = "WEB_LOCATION",
    region_ids: list[int] | None = None,
    query: str | None = None,
    url_contains: str | None = None,
    max_rows: int = 500,
    opener=None,
) -> dict[str, Any]:
    """Page through the bounded query-analytics result set (at most 5,000 rows)."""
    if not 1 <= max_rows <= ANALYTICS_MAX_ROWS:
        raise WebmasterError(f"max_rows must be in the range 1..{ANALYTICS_MAX_ROWS}.")
    records: list[dict[str, Any]] = []
    total_count: int | None = None
    while len(records) < max_rows:
        page_limit = min(500, max_rows - len(records))
        page = query_analytics_page(
            user_id,
            host_id,
            token,
            text_indicator=text_indicator,
            device_type_indicator=device_type_indicator,
            search_location=search_location,
            region_ids=region_ids,
            query=query,
            url_contains=url_contains,
            offset=len(records),
            limit=page_limit,
            opener=opener,
        )
        if total_count is None:
            total_count = page["count"]
        page_records = page["records"]
        records.extend(page_records)
        if len(page_records) < page_limit:
            break
        if total_count is not None and len(records) >= total_count:
            break
    return {
        "user_id": int(_user_id(user_id)),
        "host_id": host_id,
        "text_indicator": text_indicator,
        "device_type_indicator": device_type_indicator,
        "search_location": search_location,
        "region_ids": list(dict.fromkeys(region_ids or [])),
        "count": total_count,
        "fetched_count": len(records),
        "truncated": (total_count is not None and len(records) < total_count) or (total_count is None and len(records) == max_rows),
        "records": records,
        "date_window": "last_14_days",
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read-only client for the Yandex Webmaster API")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("auth-check", help="check local token configuration without displaying the token")
    sub.add_parser("user", help="get the numeric user ID associated with the token")
    hosts = sub.add_parser("hosts", help="list sites available to the token")
    hosts.add_argument("--user-id")
    summary = sub.add_parser("summary", help="get site indexing summary")
    summary.add_argument("--host-id", required=True)
    summary.add_argument("--user-id")
    queries = sub.add_parser("popular-queries", help="get popular Yandex search queries for a site")
    queries.add_argument("--host-id", required=True)
    queries.add_argument("--user-id")
    queries.add_argument("--order-by", choices=sorted(ORDER_FIELDS), default="TOTAL_SHOWS")
    queries.add_argument("--device-type-indicator", choices=sorted(DEVICE_TYPES), default="ALL")
    queries.add_argument("--date-from")
    queries.add_argument("--date-to")
    queries.add_argument("--offset", type=int, default=0)
    queries.add_argument("--limit", type=int, default=500)
    analytics = sub.add_parser(
        "query-analytics",
        help="read query-to-URL search visibility data (read-only analytics POST)",
    )
    analytics.add_argument("--host-id", required=True)
    analytics.add_argument("--user-id")
    analytics.add_argument("--direction", choices=("query", "url", "both"), default="both")
    analytics.add_argument("--region-id", type=int, action="append", default=[])
    analytics.add_argument("--device-type-indicator", choices=sorted(DEVICE_TYPES), default="ALL")
    analytics.add_argument("--search-location", choices=sorted(SEARCH_LOCATIONS), default="WEB_LOCATION")
    analytics.add_argument("--query", help="exact query filter; useful with --direction url")
    analytics.add_argument("--url-contains", help="filter to URLs containing this path or text")
    analytics.add_argument("--max-rows", type=int, default=500, help="maximum rows per direction and region (1..5000)")
    return parser


def _emit(value: dict[str, Any]) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config()
        if args.command == "auth-check":
            configured = bool(str(config.get("access_token", "")).strip())
            _emit({"configured": configured, "config_file": str(profile_config_path())})
            return 0 if configured else 1
        token = require_token(config)
        if args.command == "user":
            result = get_user(token)
        elif args.command == "hosts":
            uid = args.user_id or get_user(token)["user_id"]
            result = list_hosts(uid, token)
        elif args.command == "summary":
            uid = args.user_id or get_user(token)["user_id"]
            result = site_summary(uid, args.host_id, token)
        elif args.command == "popular-queries":
            uid = args.user_id or get_user(token)["user_id"]
            result = popular_queries(
                uid,
                args.host_id,
                token,
                order_by=args.order_by,
                device_type_indicator=args.device_type_indicator,
                date_from=args.date_from,
                date_to=args.date_to,
                offset=args.offset,
                limit=args.limit,
            )
        elif args.command == "query-analytics":
            uid = args.user_id or get_user(token)["user_id"]
            directions = ("QUERY", "URL") if args.direction == "both" else (args.direction.upper(),)
            regions = args.region_id or [None]
            runs = []
            for region_id in regions:
                for direction in directions:
                    run = fetch_query_analytics(
                        uid,
                        args.host_id,
                        token,
                        text_indicator=direction,
                        device_type_indicator=args.device_type_indicator,
                        search_location=args.search_location,
                        region_ids=[region_id] if region_id is not None else None,
                        query=args.query,
                        url_contains=args.url_contains,
                        max_rows=args.max_rows,
                    )
                    run["region_id"] = region_id
                    runs.append(run)
            result = {
                "source": "Yandex Webmaster query-analytics/list",
                "date_window": "last_14_days",
                "runs": runs,
            }
        else:
            raise WebmasterError("Unsupported command.")
        _emit(result)
        return 0
    except WebmasterError as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
