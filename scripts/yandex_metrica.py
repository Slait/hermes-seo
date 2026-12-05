#!/usr/bin/env python3
"""Read-only Yandex Metrica API client for Hermes SEO Russia.

Only HTTPS GET requests to api-metrika.yandex.net are permitted. OAuth tokens
are read from YANDEX_METRIKA_TOKEN or the local project profile and are never
printed or included in report output.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

BASE_URL = "https://api-metrika.yandex.net"
USER_AGENT = "Hermes-SEO-Russia/0.1.0"
COUNTER_ID_RE = re.compile(r"^[0-9]{1,20}$")
DATE_RE = re.compile(r"^(?:[0-9]{4}-[0-9]{2}-[0-9]{2}|today|yesterday|[0-9]+daysAgo)$")


class MetricaError(RuntimeError):
    """Safe-to-display API or configuration error."""


class NoRedirectHandler(HTTPRedirectHandler):
    """Do not forward OAuth credentials through redirects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


def profile_config_path() -> Path:
    try:
        from profile_paths import profile_dir
        return profile_dir() / "yandex-metrica.json"
    except (ImportError, ValueError) as exc:
        raise MetricaError(f"Cannot resolve the SEO profile directory: {exc}") from exc


def load_config(config_path: Path | None = None, environ: dict[str, str] | None = None) -> dict[str, Any]:
    env = os.environ if environ is None else environ
    path = config_path or profile_config_path()
    config: dict[str, Any] = {}
    if path.is_file():
        if os.name != "nt":
            try:
                permissions = stat.S_IMODE(path.stat().st_mode)
            except OSError as exc:
                raise MetricaError(f"Cannot inspect {path}: {exc}") from exc
            if permissions & 0o077:
                raise MetricaError(f"Token file permissions are too open: {path}. Run chmod 600 on this file.")
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise MetricaError(f"Cannot read {path}: {exc}") from exc
        if not isinstance(loaded, dict):
            raise MetricaError(f"Configuration must be a JSON object: {path}")
        config = loaded
    token = str(env.get("YANDEX_METRIKA_TOKEN", "") or config.get("access_token", "")).strip()
    if token:
        config["access_token"] = token
    return config


def require_token(config: dict[str, Any]) -> str:
    token = str(config.get("access_token", "")).strip()
    if not token:
        path = profile_config_path()
        raise MetricaError(
            "Yandex Metrica OAuth token is not configured. Set YANDEX_METRIKA_TOKEN "
            f"or add access_token to {path}. Request only the metrika:read scope."
        )
    return token


def _error_message(code: int, body: bytes, token: str = "") -> str:
    try:
        data = json.loads(body.decode("utf-8", errors="replace"))
        detail = data.get("message") or data.get("error") or data.get("errors")
        if isinstance(detail, (dict, list)):
            detail = json.dumps(detail, ensure_ascii=False)
        detail = str(detail or "").strip()
        if token:
            detail = detail.replace(token, "<redacted>")
    except (ValueError, AttributeError):
        detail = ""
    if code == 401:
        return "Yandex Metrica rejected the OAuth token (401). Check that it is valid and has metrika:read."
    if code == 403:
        return "Yandex Metrica denied access (403). Check the metrika:read scope and the user's permission for this counter."
    if code == 429:
        return "Yandex Metrica request quota was exceeded (429). Wait for the quota window to reset; no automatic retry was made."
    if code in (301, 302, 303, 307, 308):
        return "Yandex Metrica attempted an HTTP redirect. The request was stopped so OAuth credentials are not forwarded."
    return f"Yandex Metrica API returned HTTP {code}" + (f": {detail[:500]}" if detail else ".")


def api_get(path: str, params: dict[str, Any], token: str, opener=None) -> dict[str, Any]:
    if not path.startswith("/") or ".." in path:
        raise MetricaError("Invalid API path.")
    query = urlencode({k: v for k, v in params.items() if v is not None and v != ""})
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
        raise MetricaError(_error_message(exc.code, exc.read(), token)) from None
    except URLError as exc:
        raise MetricaError(f"Cannot reach Yandex Metrica API: {exc.reason}") from None
    try:
        result = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MetricaError(f"Yandex Metrica returned invalid JSON: {exc}") from None
    if not isinstance(result, dict):
        raise MetricaError("Yandex Metrica returned an unexpected response.")
    return result


def list_counters(token: str) -> dict[str, Any]:
    response = api_get("/management/v1/counters", {}, token)
    counters = []
    for item in response.get("counters", []):
        if not isinstance(item, dict):
            continue
        site = item.get("site") or (item.get("site2") or {}).get("site")
        counters.append({
            "id": item.get("id"),
            "name": item.get("name"),
            "site": site,
            "status": item.get("status"),
            "permission": item.get("permission"),
            "time_zone_name": item.get("time_zone_name"),
        })
    return {"rows": response.get("rows", len(counters)), "counters": counters}


def _csv_values(raw: str, label: str, maximum: int, allow_empty: bool = False) -> list[str]:
    values = [value.strip() for value in raw.split(",") if value.strip()]
    if not values and not allow_empty:
        raise MetricaError(f"At least one {label} value is required.")
    if len(values) > maximum:
        raise MetricaError(f"At most {maximum} {label} values are allowed per request.")
    if any(not re.fullmatch(r"ym:(?:s|pv):[A-Za-z0-9_]+", value) for value in values):
        raise MetricaError(f"Invalid {label} identifier. Use documented ym:s: or ym:pv: values.")
    return values


def report(args: argparse.Namespace, config: dict[str, Any], token: str) -> dict[str, Any]:
    counter_id = str(args.counter_id or config.get("default_counter_id", "")).strip()
    if not COUNTER_ID_RE.fullmatch(counter_id):
        raise MetricaError("Provide a numeric --counter-id or set default_counter_id in the local config.")
    if not DATE_RE.fullmatch(args.date1) or not DATE_RE.fullmatch(args.date2):
        raise MetricaError("Dates must be YYYY-MM-DD, today, yesterday, or NdAgo (for example 30daysAgo).")
    if not 1 <= args.limit <= 100000 or args.offset < 1:
        raise MetricaError("limit must be 1..100000 and offset must be at least 1.")
    metrics = _csv_values(args.metrics, "metric", 20)
    dimensions = _csv_values(args.dimensions, "dimension", 10, allow_empty=True)
    params: dict[str, Any] = {
        "ids": counter_id,
        "metrics": ",".join(metrics),
        "dimensions": ",".join(dimensions),
        "date1": args.date1,
        "date2": args.date2,
        "limit": args.limit,
        "offset": args.offset,
        "lang": "ru",
        "accuracy": args.accuracy,
        "filters": args.filters,
    }
    result = api_get("/stat/v1/data", params, token)
    return {
        "counter_id": counter_id,
        "period": {"date1": args.date1, "date2": args.date2},
        "dimensions": dimensions,
        "metrics": metrics,
        "sampled": result.get("sampled"),
        "sample_share": result.get("sample_share"),
        "contains_sensitive_data": result.get("contains_sensitive_data"),
        "data_lag": result.get("data_lag"),
        "total_rows": result.get("total_rows"),
        "total_rows_rounded": result.get("total_rows_rounded"),
        "sample_size": result.get("sample_size"),
        "sample_space": result.get("sample_space"),
        "totals": result.get("totals"),
        "min": result.get("min"),
        "max": result.get("max"),
        "data": result.get("data", []),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read-only Yandex Metrica reports")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("auth-check", help="check whether a token is configured without displaying it")
    sub.add_parser("counters", help="list counters available to the authenticated user")
    rep = sub.add_parser("report", help="fetch a read-only Reports API table")
    rep.add_argument("--counter-id")
    rep.add_argument("--date1", default="30daysAgo")
    rep.add_argument("--date2", default="yesterday")
    rep.add_argument("--dimensions", default="ym:s:lastTrafficSource")
    rep.add_argument("--metrics", default="ym:s:visits,ym:s:users")
    rep.add_argument("--filters", default="")
    rep.add_argument("--accuracy", choices=("low", "medium", "high", "full"), default="medium")
    rep.add_argument("--limit", type=int, default=100)
    rep.add_argument("--offset", type=int, default=1)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config()
        token = require_token(config)
        if args.command == "auth-check":
            path = profile_config_path()
            print(json.dumps({"configured": True, "source": "environment" if os.environ.get("YANDEX_METRIKA_TOKEN") else str(path)}, ensure_ascii=False, indent=2))
            return 0
        if args.command == "counters":
            result = list_counters(token)
        else:
            result = report(args, config, token)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except MetricaError as exc:
        print(f"yandex_metrica: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
