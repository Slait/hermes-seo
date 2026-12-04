from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import seo_page_mapping as mapping  # noqa: E402


def _record(query: str, url: str, direction: str, impressions: float, clicks: float, position: float):
    if direction == "QUERY":
        primary = {"type": "QUERY", "value": query}
        complementary = {"type": "URL", "value": url}
    else:
        primary = {"type": "URL", "value": url}
        complementary = {"type": "QUERY", "value": query}
    return {
        "text_indicator": primary,
        "popular_complementary_indicator": complementary,
        "statistics": [
            {"date": "2026-12-01", "field": "IMPRESSIONS", "value": impressions},
            {"date": "2026-12-01", "field": "CLICKS", "value": clicks},
            {"date": "2026-12-01", "field": "POSITION", "value": position},
        ],
    }


def _clusters(queries: list[str]):
    return {
        "clusters": [{
            "cluster_id": "RU-001",
            "label": queries[0],
            "intent": "transactional",
            "keywords": [{"query": query} for query in queries],
        }]
    }


def test_query_and_url_directions_are_joined_without_double_counting() -> None:
    query = "Купить велосипед в Москве!"
    url = "https://EXAMPLE.ru/bikes#top"
    analytics = {
        "source": "fixture",
        "runs": [
            {"region_id": 1, "text_indicator": "QUERY", "records": [
                _record(query, url, "QUERY", 100, 10, 4.0)
            ]},
            {"region_id": 1, "text_indicator": "URL", "records": [
                _record(query, "https://example.ru/bikes", "URL", 100, 10, 4.0)
            ]},
        ],
    }
    result = mapping.analyse_mapping(_clusters(["купить велосипед в Москве"]), analytics)
    assert result["summary"]["matched_cluster_queries"] == 1
    assert result["summary"]["possible_cannibalization_candidates"] == 0
    page = result["cluster_mappings"][0]
    assert page["status"] == "single_observed_target"
    assert page["target_url"] == url
    assert page["url_candidates"][0]["impressions"] == 100
    assert page["url_candidates"][0]["clicks"] == 10
    assert page["url_candidates"][0]["ctr_percent"] == 10.0
    assert page["queries"][0]["geo_validation"]["status"] == "match"


def test_same_query_with_multiple_visible_urls_is_a_candidate_not_a_verdict() -> None:
    query = "купить велосипед в Москве"
    analytics = {
        "runs": [{
            "region_id": 1,
            "text_indicator": "URL",
            "records": [
                _record(query, "https://example.ru/bikes", "URL", 100, 10, 4.0),
                _record(query, "https://example.ru/catalog/bikes", "URL", 45, 2, 8.0),
            ],
        }],
    }
    result = mapping.analyse_mapping(_clusters([query]), analytics)
    assert result["summary"]["possible_cannibalization_candidates"] == 1
    candidate = result["possible_cannibalization"][0]
    assert candidate["confirmed"] is False
    assert len(candidate["urls"]) == 2
    assert result["cluster_mappings"][0]["target_url"] is None
    assert result["cluster_mappings"][0]["status"] == "multiple_target_urls_review"


def test_distinct_queries_with_distinct_urls_are_not_query_cannibalization() -> None:
    queries = ["купить велосипед в Москве", "купить самокат в Москве"]
    analytics = {
        "runs": [{
            "region_id": 1,
            "text_indicator": "QUERY",
            "records": [
                _record(queries[0], "https://example.ru/bikes", "QUERY", 100, 10, 4.0),
                _record(queries[1], "https://example.ru/scooters", "QUERY", 90, 8, 5.0),
            ],
        }],
    }
    result = mapping.analyse_mapping(_clusters(queries), analytics)
    assert result["summary"]["possible_cannibalization_candidates"] == 0
    assert result["cluster_mappings"][0]["status"] == "multiple_target_urls_review"
    assert all(not item["possible_cannibalization"] for item in result["cluster_mappings"][0]["queries"])


def test_explicit_query_city_is_compared_with_yandex_region_id() -> None:
    query = "ремонт велосипедов в Москве"
    analytics = {
        "runs": [{
            "region_id": 10174,
            "text_indicator": "QUERY",
            "records": [_record(query, "https://example.ru/repair", "QUERY", 50, 3, 7.0)],
        }],
    }
    result = mapping.analyse_mapping(_clusters([query]), analytics)
    geo = result["query_mappings"][0]["geo_validation"]
    assert geo["status"] == "region_mismatch"
    assert geo["expected_yandex_region_ids"] == [1]
    assert geo["observed_region_id"] == 10174


def test_clusters_without_observed_urls_are_still_reported() -> None:
    analytics = {"runs": [{"region_id": 1, "text_indicator": "QUERY", "records": []}]}
    result = mapping.analyse_mapping(_clusters(["купить велосипед в Москве"]), analytics)
    assert len(result["cluster_mappings"]) == 1
    assert result["cluster_mappings"][0]["status"] == "no_observed_url"
    assert result["cluster_mappings"][0]["queries"][0]["status"] == "no_data"


def test_non_http_urls_are_not_treated_as_landing_pages() -> None:
    query = "купить велосипед в Москве"
    analytics = {
        "runs": [{
            "region_id": 1,
            "text_indicator": "QUERY",
            "records": [_record(query, "javascript:alert(1)", "QUERY", 50, 3, 7.0)],
        }],
    }
    result = mapping.analyse_mapping(_clusters([query]), analytics)
    assert result["summary"]["query_region_pairs"] == 0
    assert result["cluster_mappings"][0]["status"] == "no_observed_url"


def test_raw_yandex_response_shape_is_accepted_without_wrapper() -> None:
    query = "купить велосипед в Москве"
    payload = {
        "count": 1,
        "text_indicator_to_statistics": [
            _record(query, "https://example.ru/bikes", "QUERY", 70, 7, 5.0)
        ],
    }
    result = mapping.analyse_mapping(_clusters([query]), payload)
    assert result["summary"]["possible_cannibalization_candidates"] == 0
    assert result["cluster_mappings"][0]["target_url"] == "https://example.ru/bikes"


def test_one_cluster_can_be_evaluated_in_separate_regions() -> None:
    query = "купить велосипед в Москве"
    analytics = {
        "runs": [
            {"region_id": 1, "records": [
                _record(query, "https://example.ru/bikes", "QUERY", 70, 7, 5.0)
            ]},
            {"region_id": 10174, "records": [
                _record(query, "https://example.ru/bikes", "QUERY", 12, 1, 14.0)
            ]},
        ],
    }
    result = mapping.analyse_mapping(_clusters([query]), analytics)
    assert {item["region_id"] for item in result["cluster_mappings"]} == {1, 10174}
    geo = {item["region_id"]: item["queries"][0]["geo_validation"]["status"] for item in result["cluster_mappings"]}
    assert geo == {1: "match", 10174: "region_mismatch"}


def test_krasnoyarsk_neighbourhood_query_matches_parent_yandex_region() -> None:
    query = "купить квартиру в Октябрьском районе Красноярска"
    analytics = {
        "runs": [{
            "region_id": 11309,
            "text_indicator": "QUERY",
            "records": [_record(query, "https://pskomega.ru/flats", "QUERY", 80, 6, 6.0)],
        }],
    }
    result = mapping.analyse_mapping(_clusters([query]), analytics)
    geo = result["query_mappings"][0]["geo_validation"]
    assert geo["status"] == "match"
    assert geo["detected_geo"] == ["krasnoyarsk", "krasnoyarsk_oktyabrsky"]
    assert geo["expected_yandex_region_ids"] == [11309]


def test_enhanced_export_input_gets_correct_coverage_note_and_scope_warning() -> None:
    query = "купить велосипед в Красноярске"
    payload = {
        "source": "Yandex Webmaster enhanced URL-query export (beta)",
        "date_window": {"from": "2026-12-01", "to": "2026-12-03"},
        "runs": [{
            "region_id": 11309,
            "records": [_record(query, "https://example.ru/bikes", "QUERY", 70, 7, 5.0)],
        }],
    }
    result = mapping.analyse_mapping(_clusters([query]), payload)
    assert "requested URL/date/region scope" in result["coverage_note"]
    assert any("unrequested URLs are absent" in item for item in result["limitations"])
