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
USER_AGENT = "Hermes-SEO-Russia/0.2.0"
USER_ID_RE = re.compile(r"^[0-9]{1,20}$")
HOST_ID_RE = re.compile(r"^https?:[^/?#\s]+:[0-9]{1,5}$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
ORDER_FIELDS = {"TOTAL_SHOWS", "TOTAL_CLICKS"}
DEVICE_TYPES = {"ALL", "DESKTOP", "MOBILE_AND_TABLET", "MOBILE", "TABLET"}
QUERY_INDICATORS = {"TOTAL_SHOWS", "TOTAL_CLICKS", "AVG_SHOW_POSITION", "AVG_CLICK_POSITION"}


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
        else:
            raise WebmasterError("Unsupported command.")
        _emit(result)
        return 0
    except WebmasterError as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
