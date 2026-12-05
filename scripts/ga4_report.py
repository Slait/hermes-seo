#!/usr/bin/env python3
"""
GA4 Data API v1beta - organic traffic reporting.

Queries the Google Analytics Data API for organic search traffic,
top landing pages, and session metrics with channel filtering.

Usage:
    python ga4_report.py --property 123456789
    python ga4_report.py --property 123456789 --days 90 --report top-pages
    python ga4_report.py --property 123456789 --report organic --json
"""

import argparse
import json
import sys
from datetime import datetime, timedelta

try:
    from report_locale import translate_text
except ImportError:
    from scripts.report_locale import translate_text

try:
    from google.analytics.data_v1beta import BetaAnalyticsDataClient
    from google.analytics.data_v1beta.types import (
        DateRange,
        Dimension,
        Filter,
        FilterExpression,
        Metric,
        OrderBy,
        RunReportRequest,
    )
except ImportError:
    print(
        "Ошибка: требуется пакет google-analytics-data. "
        "Установите его командой: pip install google-analytics-data",
        file=sys.stderr,
    )
    sys.exit(1)

try:
    from google_auth import get_oauth_credentials, load_config
    from google_properties import resolve_site_property
except ImportError:
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from google_auth import get_oauth_credentials, load_config
    from google_properties import resolve_site_property

GA4_SCOPES = ["https://www.googleapis.com/auth/analytics.readonly"]


def _api_status(error: Exception) -> int | None:
    """HTTP status carried by a Google API exception, or None.

    The status comes from the exception itself, never from its text: with the
    REST transport the message includes the request URL, so a property ID
    such as 314040392 would read as a 403 or a 404 to a substring test.
    """
    code = getattr(error, "code", None)
    try:
        return int(code)
    except (TypeError, ValueError):
        return None


def _build_ga4_client():
    """Build the GA4 BetaAnalyticsDataClient."""
    credentials = get_oauth_credentials(GA4_SCOPES)
    if not credentials:
        return None
    try:
        # gRPC reaches an HTTP proxy through a dual-stack IPv6 socket, which the
        # macOS sandbox refuses; REST connects over plain IPv4.
        return BetaAnalyticsDataClient(credentials=credentials, transport="rest")
    except Exception as e:
        print(f"Ошибка создания клиента GA4: {e}", file=sys.stderr)
        return None


def _resolve_property(property_id: str) -> str:
    """Ensure property ID is in the correct format."""
    if not property_id:
        return ""
    if property_id.startswith("properties/"):
        return property_id
    return f"properties/{property_id}"


def organic_traffic_report(
    property_id: str,
    days: int = 28,
    limit: int = 100,
) -> dict:
    """
    Generate organic traffic report from GA4.

    Filters by sessionDefaultChannelGroup == "Organic Search" and returns
    daily sessions, top landing pages, and key metrics.

    Args:
        property_id: GA4 property ID (numeric or 'properties/123456789').
        days: Number of days to query (default: 28).
        limit: Max rows (default: 100).

    Returns:
        Dictionary with daily_data, top_pages, totals, and quota usage.
    """
    result = {
        "property": property_id,
        "report": "organic_traffic",
        "date_range": None,
        "totals": {},
        "daily_data": [],
        "top_pages": [],
        "quota_tokens_used": None,
        "error": None,
    }

    client = _build_ga4_client()
    if not client:
        result["error"] = (
            "Не удалось создать клиент GA4. Ensure the service account has "
            "Viewer access in GA4 Admin > раздел «Управление доступом к ресурсу»."
        )
        return result

    prop = _resolve_property(property_id)
    start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    end_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    result["date_range"] = {"start": start_date, "end": end_date}

    # Daily organic sessions
    try:
        daily_request = RunReportRequest(
            property=prop,
            dimensions=[Dimension(name="date")],
            metrics=[
                Metric(name="sessions"),
                Metric(name="totalUsers"),
                Metric(name="screenPageViews"),
                Metric(name="bounceRate"),
                Metric(name="averageSessionDuration"),
                Metric(name="engagementRate"),
            ],
            date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
            dimension_filter=FilterExpression(
                filter=Filter(
                    field_name="sessionDefaultChannelGroup",
                    string_filter=Filter.StringFilter(
                        match_type=Filter.StringFilter.MatchType.EXACT,
                        value="Organic Search",
                    ),
                )
            ),
            order_bys=[OrderBy(dimension=OrderBy.DimensionOrderBy(dimension_name="date"))],
            limit=days + 5,
            return_property_quota=True,
        )

        daily_response = client.run_report(daily_request)

        for row in daily_response.rows:
            result["daily_data"].append({
                "date": row.dimension_values[0].value,
                "sessions": int(row.metric_values[0].value),
                "users": int(row.metric_values[1].value),
                "pageviews": int(row.metric_values[2].value),
                "bounce_rate": round(float(row.metric_values[3].value) * 100, 1),
                "avg_session_duration": round(float(row.metric_values[4].value), 1),
                "engagement_rate": round(float(row.metric_values[5].value) * 100, 1),
            })

        # Quota info
        if daily_response.property_quota:
            pq = daily_response.property_quota
            result["quota_tokens_used"] = {
                "daily_consumed": pq.tokens_per_day.consumed if pq.tokens_per_day else None,
                "daily_remaining": pq.tokens_per_day.remaining if pq.tokens_per_day else None,
                "hourly_consumed": pq.tokens_per_hour.consumed if pq.tokens_per_hour else None,
                "hourly_remaining": pq.tokens_per_hour.remaining if pq.tokens_per_hour else None,
            }

    except Exception as e:
        error_str = str(e)
        status = _api_status(e)
        if status == 403 or "PERMISSION_DENIED" in error_str:
            result["error"] = (
                f"Нет доступа к ресурсу '{property_id}'. "
                "Добавьте адрес сервисного аккаунта с ролью «Читатель» в "
                "GA4 Admin > Property Access Management."
            )
        elif status == 404 or "NOT_FOUND" in error_str:
            result["error"] = (
                f"Ресурс '{property_id}' не найден. "
                "Проверьте числовой идентификатор в GA4 Admin > «Сведения о ресурсе»."
            )
        else:
            result["error"] = f"Ошибка API GA4: {e}"
        return result

    # Users are distinct across the requested period, not additive across
    # dates. Ask GA4 to aggregate without the date dimension rather than
    # counting a returning user once for every day they visited.
    total_sessions = sum(d["sessions"] for d in result["daily_data"])
    result["totals"] = {
        "sessions": total_sessions,
        "users": None,
        "pageviews": sum(d["pageviews"] for d in result["daily_data"]),
        "avg_daily_sessions": round(total_sessions / max(1, days), 1),
    }
    try:
        totals_request = RunReportRequest(
            property=prop,
            metrics=[
                Metric(name="sessions"),
                Metric(name="totalUsers"),
                Metric(name="screenPageViews"),
            ],
            date_ranges=daily_request.date_ranges,
            dimension_filter=daily_request.dimension_filter,
            limit=1,
        )
        totals_response = client.run_report(totals_request)
        values = totals_response.rows[0].metric_values if totals_response.rows else None
        sessions, users, pageviews = (int(v.value) for v in values) if values else (0, 0, 0)
        result["totals"] = {
            "sessions": sessions,
            "users": users,
            "pageviews": pageviews,
            "avg_daily_sessions": round(sessions / max(1, days), 1),
        }
    except Exception as e:
        # Keep the daily and landing-page reports useful, but never present
        # summed daily users as a period-wide distinct count.
        result["totals_error"] = f"Ошибка получения итоговых показателей за период: {e}"

    # Top landing pages by organic sessions
    try:
        pages_request = RunReportRequest(
            property=prop,
            dimensions=[Dimension(name="landingPage")],
            metrics=[
                Metric(name="sessions"),
                Metric(name="totalUsers"),
                Metric(name="screenPageViews"),
                Metric(name="bounceRate"),
                Metric(name="engagementRate"),
            ],
            date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
            dimension_filter=FilterExpression(
                filter=Filter(
                    field_name="sessionDefaultChannelGroup",
                    string_filter=Filter.StringFilter(
                        match_type=Filter.StringFilter.MatchType.EXACT,
                        value="Organic Search",
                    ),
                )
            ),
            order_bys=[
                OrderBy(
                    metric=OrderBy.MetricOrderBy(metric_name="sessions"),
                    desc=True,
                )
            ],
            limit=limit,
        )

        pages_response = client.run_report(pages_request)

        for row in pages_response.rows:
            result["top_pages"].append({
                "landing_page": row.dimension_values[0].value,
                "sessions": int(row.metric_values[0].value),
                "users": int(row.metric_values[1].value),
                "pageviews": int(row.metric_values[2].value),
                "bounce_rate": round(float(row.metric_values[3].value) * 100, 1),
                "engagement_rate": round(float(row.metric_values[4].value) * 100, 1),
            })

    except Exception as e:
        # Non-fatal: daily data succeeded, pages failed
        result["pages_error"] = f"Ошибка получения популярных страниц: {e}"

    return result


def top_pages_report(
    property_id: str,
    days: int = 28,
    limit: int = 50,
) -> dict:
    """
    Get top organic landing pages from GA4.

    Args:
        property_id: GA4 property ID.
        days: Number of days.
        limit: Max pages to return.

    Returns:
        Dictionary with top pages ranked by organic sessions.
    """
    report = organic_traffic_report(property_id, days, limit)
    # Slim it down to just pages
    result = {
        "property": property_id,
        "report": "top_organic_pages",
        "date_range": report.get("date_range"),
        "pages": report.get("top_pages", []),
        "total_organic_sessions": report.get("totals", {}).get("sessions", 0),
        "quota_tokens_used": report.get("quota_tokens_used"),
        "error": report.get("error") or report.get("pages_error"),
    }
    if report.get("totals_error"):
        result["totals_error"] = report["totals_error"]
    return result


def device_breakdown(
    property_id: str,
    days: int = 28,
) -> dict:
    """
    Organic sessions broken down by device category.

    Args:
        property_id: GA4 property ID.
        days: Number of days.

    Returns:
        Dictionary with device breakdown data.
    """
    result = {"property": property_id, "report": "device_breakdown", "devices": [], "error": None}

    client = _build_ga4_client()
    if not client:
        result["error"] = "Could not build GA4 client."
        return result

    prop = _resolve_property(property_id)
    start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    end_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    result["date_range"] = {"start": start_date, "end": end_date}

    try:
        request = RunReportRequest(
            property=prop,
            dimensions=[Dimension(name="deviceCategory")],
            metrics=[
                Metric(name="sessions"),
                Metric(name="totalUsers"),
                Metric(name="bounceRate"),
                Metric(name="engagementRate"),
            ],
            date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
            dimension_filter=FilterExpression(
                filter=Filter(
                    field_name="sessionDefaultChannelGroup",
                    string_filter=Filter.StringFilter(
                        match_type=Filter.StringFilter.MatchType.EXACT,
                        value="Organic Search",
                    ),
                )
            ),
            order_bys=[OrderBy(metric=OrderBy.MetricOrderBy(metric_name="sessions"), desc=True)],
        )
        response = client.run_report(request)
        for row in response.rows:
            result["devices"].append({
                "category": row.dimension_values[0].value,
                "sessions": int(row.metric_values[0].value),
                "users": int(row.metric_values[1].value),
                "bounce_rate": round(float(row.metric_values[2].value) * 100, 1),
                "engagement_rate": round(float(row.metric_values[3].value) * 100, 1),
            })
    except Exception as e:
        result["error"] = f"Ошибка получения разбивки GA4 по устройствам: {e}"

    return result


def country_breakdown(
    property_id: str,
    days: int = 28,
    limit: int = 20,
) -> dict:
    """
    Organic sessions broken down by country.

    Args:
        property_id: GA4 property ID.
        days: Number of days.
        limit: Max countries to return.

    Returns:
        Dictionary with country breakdown data.
    """
    result = {"property": property_id, "report": "country_breakdown", "countries": [], "error": None}

    client = _build_ga4_client()
    if not client:
        result["error"] = "Could not build GA4 client."
        return result

    prop = _resolve_property(property_id)
    start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    end_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    result["date_range"] = {"start": start_date, "end": end_date}

    try:
        request = RunReportRequest(
            property=prop,
            dimensions=[Dimension(name="country")],
            metrics=[
                Metric(name="sessions"),
                Metric(name="totalUsers"),
            ],
            date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
            dimension_filter=FilterExpression(
                filter=Filter(
                    field_name="sessionDefaultChannelGroup",
                    string_filter=Filter.StringFilter(
                        match_type=Filter.StringFilter.MatchType.EXACT,
                        value="Organic Search",
                    ),
                )
            ),
            order_bys=[OrderBy(metric=OrderBy.MetricOrderBy(metric_name="sessions"), desc=True)],
            limit=limit,
        )
        response = client.run_report(request)
        for row in response.rows:
            result["countries"].append({
                "country": row.dimension_values[0].value,
                "sessions": int(row.metric_values[0].value),
                "users": int(row.metric_values[1].value),
            })
    except Exception as e:
        result["error"] = f"Ошибка получения разбивки GA4 по странам: {e}"

    return result


def main():
    parser = argparse.ArgumentParser(
        description="Отчёты об органическом трафике через GA4 Data API"
    )
    property_group = parser.add_mutually_exclusive_group()
    property_group.add_argument(
        "--property", "-p",
        help="Числовой идентификатор ресурса GA4 (например, 123456789). Если не указаны --property или --domain, используется значение из конфигурации, если не задано сопоставление сайтов.",
    )
    property_group.add_argument(
        "--domain",
        help="Домен или URL проверяемого сайта: определяет соответствующую запись sites и не допускает использование ресурса другого сайта.",
    )
    parser.add_argument("--days", "-d", type=int, default=28, help="Количество дней (по умолчанию: 28)")
    parser.add_argument(
        "--report", "-r",
        choices=["organic", "top-pages", "device", "country"],
        default="organic",
        help="Тип отчёта (по умолчанию: organic)",
    )
    parser.add_argument("--limit", type=int, default=50, help="Максимальное число строк (по умолчанию: 50)")
    parser.add_argument("--json", "-j", action="store_true", help="Вывести данные в формате JSON")

    args = parser.parse_args()

    # Resolve property. An empty flag value (an unset shell variable, say) must
    # not fall through to the global default and report another site's data.
    for flag, value in (("--property", args.property), ("--domain", args.domain)):
        if value is not None and not value.strip():
            print(f"Ошибка: для параметра {flag} не указано значение.", file=sys.stderr)
            sys.exit(1)
    prop = args.property
    if prop is None:
        config = load_config()
        if args.domain is not None:
            try:
                prop = resolve_site_property(config, "ga4", args.domain)
            except ValueError as error:
                print(f"Ошибка: {error}", file=sys.stderr)
                sys.exit(1)
        elif config.get("sites"):
            print(
                "Ошибка: настроено сопоставление сайтов, поэтому ресурс GA4 по умолчанию "
                "не выбирается автоматически. Укажите --domain <audited-domain> или --property <id>.",
                file=sys.stderr,
            )
            sys.exit(1)
        else:
            prop = config.get("ga4_property_id") or ""
        # Strip 'properties/' prefix if present for consistency
        if prop and prop.startswith("properties/"):
            prop = prop[len("properties/"):]
        if prop and args.domain is None:
            print(
                f"Примечание: не указан --domain или --property; используется ресурс GA4 "
                f"{prop} из конфигурации. Укажите --domain <audited-domain>, чтобы "
                "привязать отчёт к проверяемому сайту.",
                file=sys.stderr,
            )
    if not prop:
        print(
            "Ошибка: не указан ресурс GA4. Используйте --property или задайте ga4_property_id в конфигурации.",
            file=sys.stderr,
        )
        sys.exit(1)

    if args.report == "top-pages":
        result = top_pages_report(prop, args.days, args.limit)
    elif args.report == "device":
        result = device_breakdown(prop, args.days)
    elif args.report == "country":
        result = country_breakdown(prop, args.days, args.limit)
    else:
        result = organic_traffic_report(prop, args.days, args.limit)

    if result.get("error"):
        print(f"Ошибка GA4: {result['error']}", file=sys.stderr)
        if not args.json:
            sys.exit(1)

    if result.get("totals_error"):
        print(f"Предупреждение GA4: {result['totals_error']}", file=sys.stderr)

    if args.json:
        # Keep the JSON envelope and field names stable for integrations.
        print(json.dumps(result, indent=2, default=str))
    else:
        if args.report == "top-pages":
            print("=== Топ целевых страниц из органического поиска ===")
            date_range = result.get("date_range", {})
            print(f"Ресурс GA4: {prop} | Период: с {date_range.get('start')} по {date_range.get('end')}")
            print(f"Всего органических сеансов: {result.get('total_organic_sessions', 0):,}")
            print()
            for i, page in enumerate(result.get("pages", [])[:20], 1):
                print(f"  {i:2d}. {page['landing_page']}")
                print(
                    f"      Сеансы: {page['sessions']:,} | Пользователи: {page['users']:,} "
                    f"| Отказы: {page['bounce_rate']}%"
                )
        elif args.report in {"device", "country"}:
            is_device = args.report == "device"
            group_label = "устройствам" if is_device else "странам"
            print(f"=== Органический трафик по {group_label} ===")
            print(f"Ресурс GA4: {prop}")
            dr = result.get("date_range", {})
            print(f"Период: с {dr.get('start')} по {dr.get('end')}")
            rows = result.get("devices" if is_device else "countries", [])
            if not rows:
                print("\nЗа этот период нет данных об органическом трафике.")
            for row in rows:
                label = translate_text(row["category" if is_device else "country"])
                print(f"\n  {label}: сеансы — {row['sessions']:,} | пользователи — {row['users']:,}")
                if is_device:
                    print(
                        f"    Отказы: {row['bounce_rate']}% | "
                        f"Вовлечённость: {row['engagement_rate']}%"
                    )
        else:
            totals = result.get("totals", {})
            print("=== Отчёт GA4 по органическому трафику ===")
            print(f"Ресурс GA4: {prop}")
            dr = result.get("date_range", {})
            print(f"Период: с {dr.get('start')} по {dr.get('end')}")
            users = totals.get("users")
            users_text = f"{users:,}" if users is not None else "недоступно"
            print(
                f"\nСеансы: {totals.get('sessions', 0):,} | Пользователи: {users_text} "
                f"| Просмотры страниц: {totals.get('pageviews', 0):,}"
            )
            print(f"Среднее число сеансов в день: {totals.get('avg_daily_sessions', 0):,.0f}")

            quota = result.get("quota_tokens_used")
            if quota and quota.get("daily_remaining") is not None:
                print(
                    f"\nКвота: использовано {quota['daily_consumed']} токенов / "
                    f"осталось {quota['daily_remaining']} (за сутки)"
                )

            pages = result.get("top_pages", [])
            if pages:
                print(f"\nТоп-{min(10, len(pages))} целевых страниц из органического поиска:")
                for i, page in enumerate(pages[:10], 1):
                    print(f"  {i:2d}. {page['landing_page']} (сеансов: {page['sessions']:,})")



if __name__ == "__main__":
    main()
