#!/usr/bin/env python3
"""Map Russian semantic clusters to observed Yandex landing URLs.

This is an evidence mapper, not a SERP crawler. Yandex query analytics returns
the most popular complementary query/URL for each row; multiple URLs are
therefore review signals, not proof of harmful cannibalization.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import russian_semantics  # noqa: E402

MAX_INPUT_BYTES = 20 * 1024 * 1024

REGION_NAMES = {
    1: "Москва и Московская область",
    225: "Россия",
    10645: "Белгородская область",
    10650: "Брянская область",
    10658: "Владимирская область",
    10950: "Волгоградская область",
    10853: "Вологодская область",
    10672: "Воронежская область",
    10687: "Ивановская область",
    11266: "Иркутская область",
    10857: "Калининградская область",
    11282: "Кемеровская область",
    10699: "Костромская область",
    10995: "Краснодарский край",
    11309: "Красноярский край",
    11158: "Курганская область",
    10705: "Курская область",
    10712: "Липецкая область",
    10897: "Мурманская область",
    11079: "Нижегородская область",
    10904: "Новгородская область",
    11316: "Новосибирская область",
    11318: "Омская область",
    11084: "Оренбургская область",
    10772: "Орловская область",
    11095: "Пензенская область",
    11108: "Пермский край",
    11409: "Приморский край",
    10926: "Псковская область",
    11111: "Республика Башкортостан",
    11010: "Республика Дагестан",
    11012: "Республика Ингушетия",
    11077: "Республика Марий Эл",
    11117: "Республика Мордовия",
    11021: "Республика Северная Осетия — Алания",
    11119: "Республика Татарстан",
    11029: "Ростовская область",
    10776: "Рязанская область",
    11131: "Самарская область",
    10174: "Санкт-Петербург и Ленинградская область",
    11162: "Свердловская область",
    10795: "Смоленская область",
    11069: "Ставропольский край",
    10802: "Тамбовская область",
    10819: "Тверская область",
    11353: "Томская область",
    10832: "Тульская область",
    11153: "Ульяновская область",
    11457: "Хабаровский край",
    11193: "Ханты-Мансийский автономный округ — Югра",
    11225: "Челябинская область",
    11024: "Чеченская Республика",
    11156: "Чувашская Республика",
    10841: "Ярославская область",
    11235: "Алтайский край",
    11375: "Амурская область",
    10842: "Архангельская область",
    10946: "Астраханская область",
}

# City and oblast aliases are mapped to the official regional IDs published
# in Yandex's query-analytics API documentation. Unknown cities stay unknown.
GEO_REGION_IDS = {
    "moscow": (1,), "moscow_oblast": (1,),
    "saint_petersburg": (10174,), "leningrad_oblast": (10174,),
    "novosibirsk": (11316,), "novosibirsk_oblast": (11316,),
    "yekaterinburg": (11162,), "sverdlovsk_oblast": (11162,),
    "kazan": (11119,), "tatarstan": (11119,),
    "nizhny_novgorod": (11079,), "nizhny_novgorod_oblast": (11079,),
    "chelyabinsk": (11225,), "chelyabinsk_oblast": (11225,),
    "samara": (11131,), "samara_oblast": (11131,),
    "omsk": (11318,), "rostov_on_don": (11029,), "rostov_oblast": (11029,),
    "ufa": (11111,), "bashkortostan": (11111,),
    "krasnoyarsk": (11309,), "krasnoyarsk_oktyabrsky": (11309,),
    "krasnoyarsk_solnechny": (11309,), "perm": (11108,), "perm_krai": (11108,),
    "voronezh": (10672,), "volgograd": (10950,),
    "krasnodar": (10995,), "sochi": (10995,), "krasnodar_krai": (10995,),
    "vladivostok": (11409,), "primorsky_krai": (11409,),
    "irkutsk": (11266,), "khabarovsk": (11457,), "khabarovsk_krai": (11457,),
    "kaliningrad": (10857,), "tomsk": (11353,), "barnaul": (11235,), "altai_krai": (11235,),
    "belgorod": (10645,), "bryansk": (10650,), "vladimir": (10658,),
    "vladimir_oblast": (10658,), "ivanovo": (10687,), "kostroma": (10699,),
    "kursk": (10705,), "lipetsk": (10712,), "orenburg": (11084,),
    "orel": (10772,), "ryazan": (10776,), "pskov": (10926,),
    "tver": (10819,), "tula": (10832,), "yaroslavl": (10841,),
    "vologda": (10853,), "murmansk": (10897,), "kurgan": (11158,),
    "smolensk": (10795,), "stavropol": (11069,), "tambov": (10802,),
    "ulyanovsk": (11153,), "grozny": (11024,),
    "cheboksary": (11156,),
}

METRIC_FIELDS = {"IMPRESSIONS", "CLICKS", "POSITION", "CTR", "DEMAND"}
QUERY_RE = re.compile(r"[^\w]+", re.UNICODE)


def _read_json(path: str) -> dict[str, Any]:
    source = Path(path)
    if source.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError(f"{path} exceeds the {MAX_INPUT_BYTES // (1024 * 1024)} MiB limit.")
    payload = json.loads(source.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path} must contain a JSON object.")
    return payload


def _normalise_query(value: str) -> str:
    return " ".join(QUERY_RE.sub(" ", value.lower().replace("ё", "е")).split())


def _normalise_url(value: str) -> str | None:
    try:
        parsed = urlsplit(value.strip())
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            return None
        try:
            host = parsed.hostname.encode("idna").decode("ascii").lower()
        except UnicodeError:
            return None
        if parsed.port:
            default_port = (parsed.scheme.lower() == "http" and parsed.port == 80) or (
                parsed.scheme.lower() == "https" and parsed.port == 443
            )
            if not default_port:
                host = f"{host}:{parsed.port}"
        if parsed.username or parsed.password:
            return None
        return urlunsplit((parsed.scheme.lower(), host, parsed.path or "/", parsed.query, ""))
    except ValueError:
        return None


def _cluster_query_index(clusters_payload: dict[str, Any]) -> tuple[dict[str, set[str]], dict[str, dict[str, Any]]]:
    raw_clusters = clusters_payload.get("clusters")
    if not isinstance(raw_clusters, list):
        raise ValueError("Cluster file must contain a clusters array.")
    query_to_clusters: dict[str, set[str]] = defaultdict(set)
    cluster_info: dict[str, dict[str, Any]] = {}
    for index, cluster in enumerate(raw_clusters, start=1):
        if not isinstance(cluster, dict):
            continue
        cluster_id = str(cluster.get("cluster_id") or f"CL-{index:03d}")
        cluster_info[cluster_id] = {
            "cluster_id": cluster_id,
            "label": str(cluster.get("label") or cluster.get("core_query") or cluster_id),
            "intent": cluster.get("intent"),
            "geo": cluster.get("geo", []),
            "queries": set(),
            "query_texts": {},
        }
        members = cluster.get("keywords")
        if isinstance(members, list) and members:
            queries = [member.get("query") for member in members if isinstance(member, dict)]
        else:
            queries = [cluster.get("core_query") or cluster.get("label")]
        for query in queries:
            if isinstance(query, str) and query.strip():
                key = _normalise_query(query)
                if key:
                    query_to_clusters[key].add(cluster_id)
                    cluster_info[cluster_id]["queries"].add(key)
                    cluster_info[cluster_id]["query_texts"][key] = query.strip()
    return query_to_clusters, cluster_info


def _runs(payload: dict[str, Any]) -> list[dict[str, Any]]:
    runs = payload.get("runs")
    if isinstance(runs, list):
        return [run for run in runs if isinstance(run, dict)]
    if isinstance(payload.get("records"), list) or isinstance(payload.get("text_indicator_to_statistics"), list):
        return [payload]
    raise ValueError("Analytics file must contain runs or a query-analytics records array.")


def _records_for_run(run: dict[str, Any]) -> list[dict[str, Any]]:
    records = run.get("records")
    if isinstance(records, list):
        return [item for item in records if isinstance(item, dict)]
    raw = run.get("text_indicator_to_statistics")
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    return []


def _pair(record: dict[str, Any]) -> tuple[str, str, str] | None:
    primary = record.get("text_indicator")
    complementary = record.get("popular_complementary_indicator")
    if not isinstance(primary, dict) or not isinstance(complementary, dict):
        return None
    p_type, p_value = primary.get("type"), primary.get("value")
    c_type, c_value = complementary.get("type"), complementary.get("value")
    if p_type == "QUERY" and c_type == "URL":
        query, url = p_value, c_value
    elif p_type == "URL" and c_type == "QUERY":
        query, url = c_value, p_value
    else:
        return None
    if not isinstance(query, str) or not query.strip() or not isinstance(url, str):
        return None
    url_key = _normalise_url(url)
    query_key = _normalise_query(query)
    if not url_key or not query_key:
        return None
    return query.strip(), url.strip(), query_key + "\u241f" + url_key


def _region_id(run: dict[str, Any]) -> int | None:
    value = run.get("region_id")
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    region_ids = run.get("region_ids")
    if isinstance(region_ids, list) and len(region_ids) == 1:
        candidate = region_ids[0]
        if isinstance(candidate, int) and not isinstance(candidate, bool) and candidate > 0:
            return candidate
    return None


def _geo_validation(query: str, region_id: int | None) -> dict[str, Any]:
    entities = russian_semantics.analyse_query(query).get("geo", [])
    expected = sorted({rid for entity in entities for rid in GEO_REGION_IDS.get(entity, ())})
    if not entities:
        status = "no_explicit_geo"
    elif region_id is None or region_id == 225:
        status = "not_comparable"
    elif not expected:
        status = "unmapped_geo_alias"
    elif region_id in expected:
        status = "match"
    else:
        status = "region_mismatch"
    return {
        "detected_geo": entities,
        "expected_yandex_region_ids": expected,
        "observed_region_id": region_id,
        "observed_region": REGION_NAMES.get(region_id) if region_id is not None else None,
        "status": status,
    }


def _add_record(
    edge_store: dict[tuple[str, str, int | None], dict[str, Any]],
    run: dict[str, Any],
    record: dict[str, Any],
) -> None:
    pair = _pair(record)
    if pair is None:
        return
    query, url, combined_key = pair
    query_key = _normalise_query(query)
    url_key = combined_key.split("\u241f", 1)[1]
    region_id = _region_id(run)
    key = (query_key, url_key, region_id)
    primary = record.get("text_indicator", {})
    direction = primary.get("type") if isinstance(primary, dict) else None
    priority = 2 if direction == "QUERY" else 1
    edge = edge_store.setdefault(key, {
        "query": query,
        "query_key": query_key,
        "url": url,
        "url_key": url_key,
        "region_id": region_id,
        "daily": {},
        "sources": set(),
        "source_priority": {},
        "source_conflicts": [],
    })
    edge["sources"].add(direction or "unknown")
    stats = record.get("statistics")
    if not isinstance(stats, list):
        return
    for item in stats:
        if not isinstance(item, dict):
            continue
        day, field, value = item.get("date"), item.get("field"), item.get("value")
        if (
            not isinstance(day, str)
            or field not in METRIC_FIELDS
            or not isinstance(value, (int, float))
            or isinstance(value, bool)
        ):
            continue
        slot = edge["daily"].setdefault(day, {})
        old = slot.get(field)
        old_priority = edge["source_priority"].get((day, field), 0)
        if old is not None and float(old) != float(value):
            edge["source_conflicts"].append({
                "date": day, "field": field, "values": [float(old), float(value)],
            })
        if old is None or priority > old_priority:
            slot[field] = float(value)
            edge["source_priority"][(day, field)] = priority


def _edge_metrics(edge: dict[str, Any]) -> dict[str, Any]:
    impressions = 0.0
    clicks = 0.0
    position_weight = 0.0
    position_impressions = 0.0
    demand_values = []
    days_with_impressions = 0
    seen_dates = []
    has_impressions = has_clicks = False
    for day, fields in edge["daily"].items():
        seen_dates.append(day)
        if "IMPRESSIONS" in fields:
            has_impressions = True
            impressions += fields["IMPRESSIONS"]
            if fields["IMPRESSIONS"] > 0:
                days_with_impressions += 1
            if "POSITION" in fields and fields["IMPRESSIONS"] > 0:
                position_weight += fields["POSITION"] * fields["IMPRESSIONS"]
                position_impressions += fields["IMPRESSIONS"]
        if "CLICKS" in fields:
            has_clicks = True
            clicks += fields["CLICKS"]
        if "DEMAND" in fields:
            demand_values.append(fields["DEMAND"])
    return {
        "impressions": impressions if has_impressions else None,
        "clicks": clicks if has_clicks else None,
        "ctr_percent": round(clicks / impressions * 100, 4) if has_impressions and has_clicks and impressions else None,
        "average_position": round(position_weight / position_impressions, 4) if position_impressions else None,
        "demand_max": max(demand_values) if demand_values else None,
        "days_with_impressions": days_with_impressions if has_impressions else None,
        "first_seen": min(seen_dates) if seen_dates else None,
        "last_seen": max(seen_dates) if seen_dates else None,
        "statistics_days": len(seen_dates),
    }


def _public_edge(edge: dict[str, Any]) -> dict[str, Any]:
    return {
        "query": edge["query"],
        "url": edge["url"],
        "region_id": edge["region_id"],
        "region": REGION_NAMES.get(edge["region_id"]) if edge["region_id"] is not None else None,
        "metrics": _edge_metrics(edge),
        "sources": sorted(edge["sources"]),
        "source_conflicts": edge["source_conflicts"],
    }


def analyse_mapping(
    clusters_payload: dict[str, Any],
    analytics_payload: dict[str, Any],
) -> dict[str, Any]:
    query_to_clusters, cluster_info = _cluster_query_index(clusters_payload)
    edge_store: dict[tuple[str, str, int | None], dict[str, Any]] = {}
    runs = _runs(analytics_payload)
    for run in runs:
        for record in _records_for_run(run):
            _add_record(edge_store, run, record)

    enhanced_export = "enhanced URL-query export" in str(analytics_payload.get("source", "")).lower()
    edges = list(edge_store.values())
    query_groups: dict[tuple[str, int | None], list[dict[str, Any]]] = defaultdict(list)
    cluster_groups: dict[tuple[str, int | None], list[dict[str, Any]]] = defaultdict(list)
    matched_queries: set[str] = set()
    for edge in edges:
        query_groups[(edge["query_key"], edge["region_id"])].append(edge)
        cluster_ids = query_to_clusters.get(edge["query_key"], set())
        if len(cluster_ids) == 1:
            cluster_id = next(iter(cluster_ids))
            cluster_groups[(cluster_id, edge["region_id"])].append(edge)
            matched_queries.add(edge["query_key"])

    query_reports = []
    cannibalization_candidates = []
    geo_counts = defaultdict(int)
    for (query_key, region_id), group in sorted(
        query_groups.items(), key=lambda item: (item[0][1] or 0, item[0][0])
    ):
        query = group[0]["query"]
        urls = [_public_edge(edge) for edge in sorted(group, key=lambda item: item["url_key"])]
        observed = [
            item for item in urls
            if (item["metrics"]["impressions"] or 0) > 0 or (item["metrics"]["clicks"] or 0) > 0
        ]
        multi_url = len(observed) > 1
        geo = _geo_validation(query, region_id)
        geo_counts[geo["status"]] += 1
        cluster_ids = sorted(query_to_clusters.get(query_key, set()))
        report = {
            "query": query,
            "region_id": region_id,
            "region": REGION_NAMES.get(region_id) if region_id is not None else None,
            "cluster_ids": cluster_ids,
            "urls": urls,
            "status": "multiple_urls_observed" if len(urls) > 1 else "single_url_observed",
            "possible_cannibalization": multi_url,
            "interpretation": (
                "Multiple URLs have measured visibility for the same query; this may be cannibalization "
                "or legitimate SERP diversity and requires a manual SERP/canonical review."
                if multi_url else "No multiple-URL signal was observed in the supplied query-analytics rows."
            ),
            "requires_manual_serp_review": multi_url,
            "geo_validation": geo,
        }
        query_reports.append(report)
        if multi_url:
            cannibalization_candidates.append({
                "query": query,
                "region_id": region_id,
                "region": report["region"],
                "cluster_ids": cluster_ids,
                "urls": urls,
                "evidence": "More than one URL has non-zero impressions or clicks for the exact query.",
                "confirmed": False,
                "requires_manual_serp_review": True,
            })

    cluster_reports = []
    observed_regions = {_region_id(run) for run in runs}
    if not observed_regions:
        observed_regions = {None}
    for cluster_id, info in sorted(cluster_info.items()):
        for region_id in sorted(observed_regions, key=lambda value: value or 0):
            group = cluster_groups.get((cluster_id, region_id), [])
            by_url: dict[str, list[dict[str, Any]]] = defaultdict(list)
            by_query: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for edge in group:
                by_url[edge["url_key"]].append(edge)
                by_query[edge["query_key"]].append(edge)
            url_summaries = []
            for _url_key, url_edges in by_url.items():
                public = [_edge_metrics(edge) for edge in url_edges]
                imp_known = any(item["impressions"] is not None for item in public)
                click_known = any(item["clicks"] is not None for item in public)
                impressions = sum(item["impressions"] or 0 for item in public) if imp_known else None
                clicks = sum(item["clicks"] or 0 for item in public) if click_known else None
                weighted_positions = [
                    (item["average_position"], item["impressions"])
                    for item in public
                    if item["average_position"] is not None and item["impressions"]
                ]
                pos_denominator = sum(weight for _, weight in weighted_positions)
                average_position = (
                    round(sum(pos * weight for pos, weight in weighted_positions) / pos_denominator, 4)
                    if pos_denominator else None
                )
                exemplar = url_edges[0]
                url_summaries.append({
                    "url": exemplar["url"],
                    "impressions": impressions,
                    "clicks": clicks,
                    "ctr_percent": round(clicks / impressions * 100, 4) if impressions and clicks is not None else None,
                    "average_position": average_position,
                    "matched_queries": sorted({edge["query"] for edge in url_edges}),
                })
            url_summaries.sort(
                key=lambda item: (-(item["clicks"] or 0), -(item["impressions"] or 0), item["url"])
            )
            query_summaries = []
            for query_key in sorted(info["queries"]):
                query_edges = by_query.get(query_key, [])
                query = info["query_texts"].get(query_key) or (
                    query_edges[0]["query"] if query_edges else query_key
                )
                urls = sorted({edge["url"] for edge in query_edges})
                observed_urls = {
                    edge["url_key"] for edge in query_edges
                    if (_edge_metrics(edge)["impressions"] or 0) > 0
                    or (_edge_metrics(edge)["clicks"] or 0) > 0
                }
                query_summaries.append({
                    "query": query,
                    "observed_urls": urls,
                    "status": (
                        "no_data" if not query_edges else
                        "multiple_urls_observed" if len(urls) > 1 else "single_url_observed"
                    ),
                    "possible_cannibalization": len(observed_urls) > 1,
                    "geo_validation": _geo_validation(query, region_id),
                })
            unique_urls = {edge["url_key"] for edge in group}
            if not unique_urls:
                status = "no_observed_url"
            elif len(unique_urls) == 1:
                status = "single_observed_target"
            else:
                status = "multiple_target_urls_review"
            cluster_reports.append({
                "cluster_id": cluster_id,
                "label": info["label"],
                "intent": info["intent"],
                "region_id": region_id,
                "region": REGION_NAMES.get(region_id) if region_id is not None else None,
                "status": status,
                "target_url": url_summaries[0]["url"] if len(unique_urls) == 1 and url_summaries else None,
                "url_count": len(unique_urls),
                "url_candidates": url_summaries,
                "queries": query_summaries,
            })

    total_cluster_queries = sum(len(info["queries"]) for info in cluster_info.values())
    matched_cluster_queries = len(matched_queries)
    return {
        "engine": "Hermes Yandex Page Mapping",
        "version": "0.1.0",
        "source": analytics_payload.get("source", "Yandex Webmaster query analytics"),
        "date_window": analytics_payload.get("date_window", "last_14_days"),
        "coverage_note": (
            "Enhanced URL-query export provides daily query-to-URL rows only for the requested URL/date/region "
            "scope; it is not a sitewide inventory outside that scope. Multiple-URL findings are candidates, "
            "not confirmed cannibalization."
            if enhanced_export else
            "Yandex query-analytics returns a popular complementary query or URL per row, not a complete "
            "SERP URL inventory. Multiple-URL findings are candidates, not confirmed cannibalization."
        ),
        "summary": {
            "cluster_count": len(cluster_info),
            "cluster_region_mappings": len(cluster_reports),
            "matched_cluster_queries": matched_cluster_queries,
            "cluster_queries_in_input": total_cluster_queries,
            "unmatched_cluster_queries": max(0, total_cluster_queries - matched_cluster_queries),
            "query_region_pairs": len(query_reports),
            "multiple_url_query_region_pairs": len(cannibalization_candidates),
            "possible_cannibalization_candidates": len(cannibalization_candidates),
            "geo_validation": dict(geo_counts),
        },
        "cluster_mappings": cluster_reports,
        "query_mappings": query_reports,
        "possible_cannibalization": cannibalization_candidates,
        "limitations": [
            "A multiple-URL signal is not proof of harmful cannibalization; legitimate SERP diversity is possible.",
            (
                "Enhanced export covers only the submitted URL/date/region scope; unrequested URLs are absent."
                if enhanced_export else
                "The standard query-analytics endpoint reports popular complementary indicators, not every URL/query pair."
            ),
            (
                "Enhanced export can cover dates available to the account (up to the documented 550-day window)."
                if enhanced_export else
                "The standard endpoint covers the last two weeks; older history requires another Yandex export product."
            ),
            "Geo comparison is available only for aliases mapped to documented Yandex region IDs.",
            "Exact query matching is intentional; unmatched variants are not fuzzily assigned to a cluster.",
            "A final diagnosis requires canonical checks, intent review, and page-content comparison; a current SERP snapshot is still useful.",
        ],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Map keyword clusters to observed Yandex landing URLs")
    sub = parser.add_subparsers(dest="command", required=True)
    analyse = sub.add_parser("analyse", help="join cluster JSON with Yandex query-analytics JSON")
    analyse.add_argument("--clusters", required=True)
    analyse.add_argument("--analytics", required=True)
    analyse.add_argument("--output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = analyse_mapping(_read_json(args.clusters), _read_json(args.analytics))
        rendered = json.dumps(result, ensure_ascii=False, indent=2)
        if args.output:
            target = Path(args.output)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(rendered + "\n", encoding="utf-8")
        else:
            print(rendered)
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"seo_page_mapping: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
