from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import russian_semantics as semantics  # noqa: E402


@pytest.mark.parametrize(
    ("words", "expected"),
    [
        (("машина", "машины", "машиной", "машине", "машинами"), "машин"),
        (("автомобиль", "автомобиля", "автомобилем", "автомобили"), "автомобил"),
        (("красивый", "красивая", "красивого"), "красив"),
        (("пользователь", "пользователя", "пользователями"), "пользовател"),
        (("доставка", "доставки", "доставкой"), "доставк"),
    ],
)
def test_russian_inflection_forms_share_a_stem(words, expected) -> None:
    assert {semantics.russian_stem(word) for word in words} == {expected}


def test_yo_and_e_are_normalised_consistently() -> None:
    assert semantics.russian_stem("всё") == semantics.russian_stem("все")
    assert semantics.analyse_query("Ёлка")["stems"] == semantics.analyse_query("елка")["stems"]
    assert semantics.analyse_query("машины")["token_map"][0]["stem"] == "машин"


@pytest.mark.parametrize(
    ("words", "expected"),
    [
        (("сайт", "сайта", "сайте", "сайты", "сайтом", "сайтов", "сайтах", "сайту"), "сайт"),
        (("страна", "страны", "стране", "страной", "страну", "странами"), "стран"),
        (("цена", "цены", "цене", "ценой", "цену", "ценами"), "цен"),
        (("магазин", "магазина", "магазине", "магазином", "магазины", "магазинов"), "магазин"),
        (("пользователь", "пользователя", "пользователю", "пользователем", "пользователи"), "пользовател"),
        (("данные", "данных", "данными", "данным", "данное"), "дан"),
        (("сильнейший", "сильнейшая", "сильнейшие", "сильнейшего", "сильнейше"), "сильн"),
        (("быстрейший", "быстрейшая", "быстрейшие", "быстрейшего"), "быстр"),
    ],
)
def test_snowball_regression_forms_do_not_overstrip(words, expected) -> None:
    assert {semantics.russian_stem(word) for word in words} == {expected}


def test_latin_tokens_are_preserved_and_no_external_nlp_is_used() -> None:
    assert semantics.russian_stem("Google") == "google"
    assert semantics.russian_stem("SEO") == "seo"


def test_negation_is_preserved_as_a_semantic_token() -> None:
    assert "не" in semantics.analyse_query("не купить автомобиль")["stems"]
    assert "без" in semantics.analyse_query("без доставки")["stems"]


def test_intent_classifier_separates_information_from_purchase() -> None:
    assert semantics.analyse_query("как выбрать автомобиль")["intent"] == "informational"
    assert semantics.analyse_query("купить автомобиль")["intent"] == "transactional"


def test_intent_vocabulary_handles_inflections_and_phrase_context() -> None:
    assert semantics.analyse_query("покупают автомобили")["intent"] == "transactional"
    assert semantics.analyse_query("заказываю доставку")["intent"] == "transactional"
    assert semantics.analyse_query("сколько стоит ремонт")["intent"] == "commercial_research"
    assert semantics.analyse_query("личный кабинет")["intent"] == "navigational"
    assert semantics.analyse_query("личный бренд для бизнеса")["intent"] != "navigational"


def test_generic_store_words_do_not_imply_local_intent() -> None:
    assert semantics.analyse_query("магазин мебели онлайн")["local_modifier"] is False
    assert semantics.analyse_query("магазин мебели рядом")["local_modifier"] is True


def test_region_aliases_detect_common_city_forms() -> None:
    assert semantics.analyse_query("купить машину в Москве")["geo"] == ["moscow"]
    assert semantics.analyse_query("купить машину в Санкт-Петербурге")["geo"] == ["saint_petersburg"]
    assert semantics.analyse_query("купить машину в Казани")["geo"] == ["kazan"]


def test_ambiguous_place_names_require_geographic_context() -> None:
    assert semantics.analyse_query("орёл для автомобиля")["geo"] == []
    assert semantics.analyse_query("ремонт авто в Орле")["geo"] == ["orel"]
    assert semantics.analyse_query("Владимир SEO")["geo"] == []
    assert semantics.analyse_query("SEO во Владимире")["geo"] == ["vladimir"]


def test_expanded_city_and_region_aliases_are_recognised() -> None:
    assert semantics.analyse_query("ремонт квартир в Ижевске")["geo"] == ["izhevsk"]
    assert semantics.analyse_query("доставка в Набережных Челнах")["geo"] == ["naberezhnye_chelny"]
    assert semantics.analyse_query("услуги в Свердловской области")["geo"] == ["sverdlovsk_oblast"]


def test_inflected_keywords_cluster_without_external_metrics() -> None:
    rows = [
        {"query": "купить автомобиль", "source_index": 1},
        {"query": "купить автомобили", "source_index": 2},
        {"query": "купить автомобиль недорого", "source_index": 3},
    ]
    result = semantics.cluster_keywords(rows)
    multi = [cluster for cluster in result["clusters"] if cluster["size"] > 1]
    assert len(multi) == 1
    assert multi[0]["size"] == 3
    assert result["search_metrics"]["search_volume"] is None
    assert result["search_metrics"]["serp_overlap"] is None


def test_different_regions_are_never_merged() -> None:
    rows = [
        {"query": "купить машину в Москве", "source_index": 1},
        {"query": "купить машину в Санкт-Петербурге", "source_index": 2},
    ]
    result = semantics.cluster_keywords(rows)
    assert all(cluster["size"] == 1 for cluster in result["clusters"])


def test_informational_and_transactional_queries_are_not_merged() -> None:
    rows = [
        {"query": "купить автомобиль", "source_index": 1},
        {"query": "как выбрать автомобиль", "source_index": 2},
    ]
    result = semantics.cluster_keywords(rows)
    assert all(cluster["size"] == 1 for cluster in result["clusters"])


def test_mixed_intent_requires_serp_review_before_merging() -> None:
    rows = [
        {"query": "купить автомобиль", "source_index": 1},
        {"query": "как купить автомобиль", "source_index": 2},
    ]
    result = semantics.cluster_keywords(rows)
    assert all(cluster["size"] == 1 for cluster in result["clusters"])


def test_unknown_head_term_does_not_auto_join_transactional_cluster() -> None:
    rows = [
        {"query": "автомобиль", "source_index": 1},
        {"query": "купить автомобиль", "source_index": 2},
    ]
    result = semantics.cluster_keywords(rows)
    assert all(cluster["size"] == 1 for cluster in result["clusters"])


def test_webmaster_nested_indicators_are_preserved() -> None:
    metrics = semantics._source_metrics({
        "query_id": "q-1",
        "indicators": {"TOTAL_SHOWS": 120, "TOTAL_CLICKS": 7, "AVG_SHOW_POSITION": 4.2},
    })
    assert metrics == {"query_id": "q-1", "impressions": 120, "clicks": 7, "average_show_position": 4.2}


def test_cluster_output_keeps_original_queries_and_source_metrics() -> None:
    rows = [
        {
            "query": "купить автомобиль",
            "source_index": 1,
            "source_metrics": {"impressions": "120", "clicks": "7"},
        },
        {
            "query": "купить автомобили",
            "source_index": 2,
            "source_metrics": {"impressions": "30", "clicks": "2"},
        },
    ]
    result = semantics.cluster_keywords(rows)
    members = result["clusters"][0]["keywords"]
    assert {item["query"] for item in members} == {"купить автомобиль", "купить автомобили"}
    assert members[0]["source_metrics"] or members[1]["source_metrics"]


def test_uninformative_rows_are_reported_not_discarded() -> None:
    result = semantics.cluster_keywords([{"query": "и в на"}])
    assert result["summary"]["unclustered"] == 1
    assert result["unclustered"][0]["reason"] == "no_content_tokens_after_local_normalisation"


def test_threshold_is_bounded() -> None:
    with pytest.raises(ValueError, match="threshold"):
        semantics.cluster_keywords([{"query": "автомобиль"}], threshold=0.1)


def test_csv_input_detects_russian_query_and_metric_columns(tmp_path: Path) -> None:
    path = tmp_path / "queries.csv"
    path.write_text("Запрос;Показы;Клики\nкупить автомобиль;120;7\n", encoding="utf-8")
    rows = semantics._read_input(str(path))
    assert rows[0]["query"] == "купить автомобиль"
    assert rows[0]["source_metrics"] == {"impressions": "120", "clicks": "7"}


def test_json_input_accepts_webmaster_query_text(tmp_path: Path) -> None:
    path = tmp_path / "queries.json"
    path.write_text(json.dumps({"queries": [{"query_text": "купить машину"}]}), encoding="utf-8")
    assert semantics._read_input(str(path))[0]["query"] == "купить машину"


def test_yandex_webmaster_json_preserves_period_and_indicators(tmp_path: Path) -> None:
    path = tmp_path / "webmaster.json"
    path.write_text(
        json.dumps({
            "user_id": 42,
            "host_id": "https:example.ru:443",
            "order_by": "TOTAL_SHOWS",
            "device_type_indicator": "ALL",
            "date_from": "2026-11-01",
            "date_to": "2026-11-30",
            "count": 1,
            "queries": [{
                "query_id": "q1",
                "query_text": "купить велосипед",
                "indicators": {"TOTAL_SHOWS": 100, "TOTAL_CLICKS": 8},
            }],
        }),
        encoding="utf-8",
    )
    rows = semantics._read_input(str(path))
    assert rows[0]["query"] == "купить велосипед"
    assert rows[0]["source_metrics"] == {"query_id": "q1", "impressions": 100, "clicks": 8}
    result = semantics.cluster_keywords(rows)
    assert result["source_metadata"] == {
        "date_from": "2026-11-01",
        "date_to": "2026-11-30",
        "count": 1,
        "order_by": "TOTAL_SHOWS",
        "device_type_indicator": "ALL",
    }


def test_module_uses_no_external_nlp_or_paid_api_dependencies() -> None:
    source = (SCRIPTS / "russian_semantics.py").read_text(encoding="utf-8")
    assert "import requests" not in source
    assert "pymorphy" not in source.lower()
    assert "nltk" not in source.lower()


def test_normalize_cli_returns_json() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "russian_semantics.py"), "normalize", "--text", "машины"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["stems"] == ["машин"]


def test_cluster_cli_writes_json_file(tmp_path: Path) -> None:
    source = tmp_path / "keywords.txt"
    target = tmp_path / "clusters.json"
    source.write_text("купить автомобиль\nкупить автомобили\n", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "russian_semantics.py"), "cluster", "--input", str(source), "--output", str(target)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["summary"]["input_keywords"] == 2
    assert payload["summary"]["multi_keyword_clusters"] == 1


def test_query_analytics_runs_json_is_deduplicated_and_preserves_region_provenance(tmp_path: Path) -> None:
    path = tmp_path / "query-analytics.json"
    query = "купить велосипед в Красноярске"
    record_query = {
        "text_indicator": {"type": "QUERY", "value": query},
        "popular_complementary_indicator": {"type": "URL", "value": "https://example.ru/bikes"},
        "statistics": [],
    }
    record_url = {
        "text_indicator": {"type": "URL", "value": "https://example.ru/bikes"},
        "popular_complementary_indicator": {"type": "QUERY", "value": query},
        "statistics": [],
    }
    path.write_text(json.dumps({
        "source": "Yandex Webmaster query-analytics/list",
        "date_window": "last_14_days",
        "runs": [
            {"region_id": 11309, "text_indicator": "QUERY", "records": [record_query]},
            {"region_id": 11309, "text_indicator": "URL", "records": [record_url]},
            {"region_id": 1, "text_indicator": "QUERY", "records": [record_query]},
        ],
    }, ensure_ascii=False), encoding="utf-8")
    rows = semantics._read_input(str(path))
    assert len(rows) == 1
    assert rows[0]["query"] == query
    assert rows[0]["source_metadata"]["source"] == "Yandex Webmaster query-analytics/list"
    assert rows[0]["source_metadata"]["region_ids"] == [1, 11309]
    assert rows[0]["source_metadata"]["date_window"] == "last_14_days"
    result = semantics.cluster_keywords(rows)
    member = result["clusters"][0]["keywords"][0]
    assert member["source_metadata"]["source"] == "Yandex Webmaster query-analytics/list"


def test_krasnoyarsk_district_and_neighbourhood_are_contextual_geo_entities() -> None:
    district = semantics.analyse_query("купить квартиру в Октябрьском районе Красноярска")["geo"]
    assert district == ["krasnoyarsk", "krasnoyarsk_oktyabrsky"]
    neighbourhood = semantics.analyse_query("квартира в Солнечном, Красноярск")["geo"]
    assert neighbourhood == ["krasnoyarsk", "krasnoyarsk_solnechny"]


def test_krasnoyarsk_neighbourhood_names_do_not_trigger_without_city_context() -> None:
    assert semantics.analyse_query("солнечный свет купить")["geo"] == []
    assert semantics.analyse_query("квартира в Солнечном")["geo"] == []
    assert semantics.analyse_query("квартира в Октябрьском районе")["geo"] == []
