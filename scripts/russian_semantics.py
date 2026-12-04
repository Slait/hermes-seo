#!/usr/bin/env python3
"""Offline Russian morphology and conservative keyword pre-clustering.

The module uses only the Python standard library. Russian words are reduced
with a Snowball-style Russian stemmer; English tokens are preserved in their
lowercase form. Clusters are lexical/intent/region candidates, never a claim
that two queries share a live search-results page.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

VERSION = "0.2.0"
MAX_INPUT_BYTES = 10 * 1024 * 1024
MAX_KEYWORDS = 5000
MAX_QUERY_CHARS = 500
MAX_CLUSTER_MEMBERS = 100
MAX_CANDIDATE_CLUSTERS = 50
TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
CYRILLIC_RE = re.compile(r"[а-яё]", re.IGNORECASE)
VOWELS = frozenset("аеёиоуыэюя")

PERFECTIVE_ALWAYS = tuple(sorted(
    ("ившись", "ывшись", "ивши", "ывши", "ив", "ыв"), key=len, reverse=True
))
PERFECTIVE_CONDITIONAL = tuple(sorted(("вшись", "вши", "в"), key=len, reverse=True))
REFLEXIVE = ("ся", "сь")
ADJECTIVE = tuple(sorted(
    ("ими", "ыми", "его", "ого", "ему", "ому", "ее", "ие", "ые", "ое",
     "ей", "ий", "ый", "ой", "ем", "им", "ым", "ом", "их", "ых",
     "ую", "юю", "ая", "яя", "ою", "ею"),
    key=len, reverse=True
))
PARTICIPLE = tuple(sorted(
    ("ивш", "ывш", "ующ", "ем", "вш", "ющ", "щ"),
    key=len, reverse=True
))
# Snowball's verb endings that are only removable when preceded by а/я
# inside RV. Keeping these separate prevents nouns such as "магазин" and
# "сайте" from being truncated by an unconditional suffix match.
VERB_CONDITIONAL = tuple(sorted(
    ("ейте", "уйте", "ете", "йте", "ли", "й", "ла", "на", "л", "ем",
     "н", "ло", "но", "ет", "ют", "ны", "ть", "ешь", "нно"),
    key=len, reverse=True
))
VERB = tuple(sorted(
    ("ила", "ыла", "ена", "ите", "или", "ыли", "ей", "уй", "ил", "ыл",
     "им", "ым", "ен", "ило", "ыло", "ено", "ят", "ует", "уют", "ит",
     "ыт", "ены", "ить", "ыть", "ишь", "ую", "ю"),
    key=len, reverse=True
))
SUPERLATIVE = ("ейше", "ейш")
NOUN = tuple(sorted(
    ("иями", "ями", "ами", "ией", "иям", "ием", "иях", "ев", "ов",
     "ие", "ье", "еи", "ии", "ей", "ой", "ий", "ия", "ья", "ию", "ью",
     "ям", "ем", "ам", "ом", "ах", "ях", "ы", "ь", "а", "е", "и", "й",
     "о", "у", "ю", "я"),
    key=len, reverse=True
))
DERIVATIONAL = ("ость", "ост")

STOPWORDS_RU = frozenset(
    "а более бы был была были было быть в вам вас весь во вот все всего "
    "всех вы где да даже для до его ее если есть ещё же за здесь и из или им "
    "их к как ко когда кто ли либо мне много мы на над наш него нее "
    "ни них но ну о об от по под при про с со так такой там те тем то того "
    "тоже той только том ты у уже что чтобы эта эти это я".split()
)
STOPWORDS_EN = frozenset(
    "a an and are as at be been being by can could did do does for from had "
    "has have he her hers him his how i if in into is it its may me might "
    "more most my no nor not of off on once only or our ours she so some "
    "such than that the their them then there these they this those through "
    "to too under until up us very was we were what when where which while "
    "who why will with would you your".split()
)
TRANSACTIONAL_TERMS = frozenset(
    "купить куплю покупка покупатель покупаю покупают покупаем покупаете "
    "покупал покупала покупали приобрести приобретают приобрел приобрела приобрели "
    "заказ заказы заказать заказал заказала заказали заказываю заказывают "
    "цена цены стоимость прайс расценки тариф тарифы доставка доставить "
    "оптом недорого дешево продажа продажу продать продаю продают продается "
    "аренда арендовать аренду снять прокат вызов вызвать записаться "
    "бронирование бронь забронировать бронировать оплата оплатить "
    "buy order price pricing shop purchase rent rental hire book booking delivery".split()
)
INFORMATIONAL_TERMS = frozenset(
    "как что почему когда где кто какой какая какие инструкция руководство "
    "принцип устройство самостоятельно своими руками настройка настроить "
    "обучение урок пример примеры объяснение разбор руководство how what why "
    "when where guide tutorial learn instructions".split()
)
RESEARCH_TERMS = frozenset(
    "отзывы отзыв рейтинг лучший лучшая лучшие топ сравнение сравнить обзор "
    "альтернатива преимущества недостатки vs review reviews best top compare "
    "comparison alternative rating".split()
)
RESEARCH_PHRASES = ("сколько стоит", "сколько стоят", "сколько будет стоить")
NAVIGATIONAL_TERMS = frozenset(
    "вход войти логин login".split()
)
NAVIGATIONAL_PHRASES = (
    "личный кабинет", "официальный сайт", "official website", "sign in", "account login"
)
LOCAL_TERMS = frozenset(
    "рядом поблизости ближайший ближайшая ближайшие адрес адреса карта карте "
    "филиал филиалы near nearby local address map branch closest nearest".split()
)

GEO_ALIASES: dict[str, tuple[str, ...]] = {
    "moscow": ("москва", "москве", "москвы", "москву", "москвой"),
    "moscow_oblast": ("московская область", "московской области", "московскую область"),
    "saint_petersburg": (
        "санкт петербург", "санкт-петербург", "санкт петербурге",
        "санкт петербурга", "петербург", "питере", "питер",
    ),
    "leningrad_oblast": ("ленинградская область", "ленинградской области"),
    "novosibirsk": ("новосибирск", "новосибирске", "новосибирска"),
    "yekaterinburg": ("екатеринбург", "екатеринбурге", "екатеринбурга"),
    "kazan": ("казань", "казани", "казанью"),
    "nizhny_novgorod": ("нижний новгород", "нижнем новгороде", "нижнего новгорода"),
    "chelyabinsk": ("челябинск", "челябинске", "челябинска"),
    "samara": ("самара", "самаре", "самары"),
    "omsk": ("омск", "омске", "омска"),
    "rostov_on_don": ("ростов на дону", "ростове на дону", "ростов-на-дону"),
    "ufa": ("уфа", "уфе", "уфы"),
    "krasnoyarsk": ("красноярск", "красноярске", "красноярска"),
    "perm": ("пермь", "перми", "пермью"),
    "voronezh": ("воронеж", "воронеже", "воронежа"),
    "volgograd": ("волгоград", "волгограде", "волгограда"),
    "krasnodar": ("краснодар", "краснодаре", "краснодара"),
    "sochi": ("сочи",),
    "vladivostok": ("владивосток", "владивостоке", "владивостока"),
    "tyumen": ("тюмень", "тюмени", "тюменью"),
    "irkutsk": ("иркутск", "иркутске", "иркутска"),
    "khabarovsk": ("хабаровск", "хабаровске", "хабаровска"),
    "kaliningrad": ("калининград", "калининграде", "калининграда"),
    "tomsk": ("томск", "томске", "томска"),
    "barnaul": ("барнаул", "барнауле", "барнаула"),
    "saratov": ("саратов", "саратове", "саратова"),
    "tula": ("тула", "туле", "тулы"),
    "tver": ("тверь", "твери", "тверью"),
    "ryazan": ("рязань", "рязани", "рязанью"),
    "penza": ("пенза", "пензе", "пензы"),
    "murmansk": ("мурманск", "мурманске", "мурманска"),
    "kemerovo": ("кемерово",),
    "belgorod": ("белгород", "белгороде", "белгорода"),
    "vladimir": ("владимир", "владимире", "владимира"),
    "yaroslavl": ("ярославль", "ярославле", "ярославля"),
    "orel": ("орел", "орле", "орла"),
    "kursk": ("курск", "курске", "курска"),
    "kaluga": ("калуга", "калуге", "калуги"),
    "tatarstan": ("татарстан", "республика татарстан"),
    "bashkortostan": ("башкортостан", "республика башкортостан"),
    "krasnodar_krai": ("краснодарский край", "краснодарском крае"),
    "cheboksary": ("чебоксары", "чебоксарах", "чебоксарами"),
    "izhevsk": ("ижевск", "ижевске", "ижевска"),
    "stavropol": ("ставрополь", "ставрополе", "ставрополя"),
    "orenburg": ("оренбург", "оренбурге", "оренбурга"),
    "lipetsk": ("липецк", "липецке", "липецка"),
    "ivanovo": ("иваново", "иванове", "иванова"),
    "bryansk": ("брянск", "брянске", "брянска"),
    "smolensk": ("смоленск", "смоленске", "смоленска"),
    "arkhangelsk": ("архангельск", "архангельске", "архангельска"),
    "surgut": ("сургут", "сургуте", "сургута"),
    "nizhnevartovsk": ("нижневартовск", "нижневартовске", "нижневартовска"),
    "magnitogorsk": ("магнитогорск", "магнитогорске", "магнитогорска"),
    "naberezhnye_chelny": ("набережные челны", "набережных челнах", "набережным челнам"),
    "ulyanovsk": ("ульяновск", "ульяновске", "ульяновска"),
    "chita": ("чита", "чите", "читой"),
    "abakan": ("абакан", "абакане", "абакана"),
    "yoshkar_ola": ("йошкар ола", "йошкар-ола", "йошкар оле", "йошкар-оле"),
    "pskov": ("псков", "пскове", "пскова"),
    "kostroma": ("кострома", "костроме", "костромы"),
    "saransk": ("саранск", "саранске", "саранска"),
    "kurgan": ("курган", "кургане", "кургана"),
    "vologda": ("вологда", "вологде", "вологды"),
    "tambov": ("тамбов", "тамбове", "тамбова"),
    "petrozavodsk": ("петрозаводск", "петрозаводске", "петрозаводска"),
    "sevastopol": ("севастополь", "севастополе", "севастополя"),
    "simferopol": ("симферополь", "симферополе", "симферополя"),
    "astrakhan": ("астрахань", "астрахани", "астраханью"),
    "makhachkala": ("махачкала", "махачкале", "махачкалы"),
    "grozny": ("грозный", "грозном", "грозного"),
    "vladimir_oblast": ("владимирская область", "владимирской области", "владимирскую область"),
    "nizhny_novgorod_oblast": ("нижегородская область", "нижегородской области", "нижегородскую область"),
    "novosibirsk_oblast": ("новосибирская область", "новосибирской области"),
    "sverdlovsk_oblast": ("свердловская область", "свердловской области"),
    "chelyabinsk_oblast": ("челябинская область", "челябинской области"),
    "rostov_oblast": ("ростовская область", "ростовской области"),
    "samara_oblast": ("самарская область", "самарской области"),
    "saratov_oblast": ("саратовская область", "саратовской области"),
    "tver_oblast": ("тверская область", "тверской области"),
    "tula_oblast": ("тульская область", "тульской области"),
    "ryazan_oblast": ("рязанская область", "рязанской области"),
    "kaluga_oblast": ("калужская область", "калужской области"),
    "kursk_oblast": ("курская область", "курской области"),
    "orenburg_oblast": ("оренбургская область", "оренбургской области"),
    "oryol_oblast": ("орловская область", "орловской области"),
    "primorsky_krai": ("приморский край", "приморском крае"),
    "altai_krai": ("алтайский край", "алтайском крае"),
    "stavropol_krai": ("ставропольский край", "ставропольском крае"),
    "khabarovsk_krai": ("хабаровский край", "хабаровском крае"),
    "perm_krai": ("пермский край", "пермском крае"),
    "krasnoyarsk_oktyabrsky": (
        "октябрьский район", "октябрьском районе", "октябрьского района",
        "октябрьскому району",
    ),
    "krasnoyarsk_solnechny": (
        "солнечный", "солнечном", "солнечного", "солнечному",
        "микрорайон солнечный", "микрорайоне солнечный", "мкр солнечный",
    ),
}

GEO_CONTEXT_REQUIRED = frozenset({
    "vladimir", "orel", "ivanovo", "grozny", "krasnoyarsk_solnechny",
})
GEO_CONTEXT_TOKENS = frozenset({
    "в", "во", "из", "изо", "около", "рядом", "город", "города",
    "городе", "регион", "регионе", "область", "области", "край",
    "крае", "республика", "республике", "г", "район", "районе",
    "микрорайон", "микрорайоне", "мкр",
})
GEO_REQUIRES_ENTITY = {
    "krasnoyarsk_oktyabrsky": frozenset({"krasnoyarsk"}),
    "krasnoyarsk_solnechny": frozenset({"krasnoyarsk"}),
}

def _normalise_text(value: str) -> str:
    return " ".join(str(value or "").lower().replace("ё", "е").split())


def _region_after_vowel(word: str, start: int = 0) -> int:
    """Snowball R1/R2 boundary: after the first non-vowel following a vowel."""
    for index in range(start, len(word)):
        if word[index] in VOWELS:
            cursor = index + 1
            while cursor < len(word) and word[cursor] in VOWELS:
                cursor += 1
            if cursor < len(word):
                return cursor + 1
            return len(word)
    return len(word)


def _rv_start(word: str) -> int:
    """Russian RV region begins immediately after the first vowel."""
    for index, char in enumerate(word):
        if char in VOWELS:
            return index + 1
    return len(word)


def _remove_suffix(word: str, suffixes: Iterable[str], region_start: int) -> tuple[str, bool]:
    for suffix in suffixes:
        start = len(word) - len(suffix)
        if start >= region_start and start >= 0 and word.endswith(suffix):
            return word[:start], True
    return word, False


def _remove_conditional_suffix(
    word: str, suffixes: Iterable[str], region_start: int
) -> tuple[str, bool]:
    """Remove a Snowball conditional suffix only after а/я inside RV."""
    for suffix in suffixes:
        start = len(word) - len(suffix)
        if (
            start > region_start
            and word.endswith(suffix)
            and word[start - 1] in "ая"
        ):
            return word[:start], True
    return word, False


def russian_stem(token: str) -> str:
    """Return a deterministic Snowball-style stem, not a dictionary lemma."""
    word = _normalise_text(token)
    if len(word) < 3 or not CYRILLIC_RE.search(word):
        return word

    rv = _rv_start(word)
    r1 = _region_after_vowel(word)
    r2 = _region_after_vowel(word, r1)

    word, removed = _remove_suffix(word, PERFECTIVE_ALWAYS, rv)
    if not removed:
        word, removed = _remove_conditional_suffix(word, PERFECTIVE_CONDITIONAL, rv)

    if not removed:
        word, _ = _remove_suffix(word, REFLEXIVE, rv)
        word, adjective_removed = _remove_suffix(word, ADJECTIVE, rv)
        if adjective_removed:
            word, _ = _remove_suffix(word, PARTICIPLE, rv)
        else:
            word, verb_removed = _remove_suffix(word, VERB, rv)
            if not verb_removed:
                word, verb_removed = _remove_conditional_suffix(word, VERB_CONDITIONAL, rv)
            if not verb_removed:
                word, _ = _remove_suffix(word, NOUN, rv)

    word, _ = _remove_suffix(word, ("и",), rv)
    word, _ = _remove_suffix(word, DERIVATIONAL, r2)

    if word.endswith("нн") and len(word) - 2 >= rv:
        word = word[:-1]
    else:
        word, superlative_removed = _remove_suffix(word, SUPERLATIVE, rv)
        if word.endswith("нн") and len(word) - 2 >= rv:
            word = word[:-1]
        elif not superlative_removed:
            word, _ = _remove_suffix(word, ("ь",), rv)
    return word or _normalise_text(token)


def _tokenise(text: str) -> list[str]:
    return [match.group(0).lower().replace("ё", "е") for match in TOKEN_RE.finditer(text or "")]


def _language_for(tokens: list[str], requested: str) -> str:
    if requested != "auto":
        return requested
    cyrillic = sum(1 for token in tokens if CYRILLIC_RE.search(token))
    latin = sum(1 for token in tokens if token.isascii() and token.isalpha())
    if cyrillic and latin:
        return "mixed"
    return "ru" if cyrillic else "en"


def _stem(token: str, language: str) -> str:
    if language in ("ru", "mixed") and CYRILLIC_RE.search(token):
        return russian_stem(token)
    return token.lower().replace("ё", "е")


def _geo_signatures() -> dict[str, set[tuple[str, ...]]]:
    signatures: dict[str, set[tuple[str, ...]]] = {}
    for entity, aliases in GEO_ALIASES.items():
        signatures[entity] = {
            tuple(russian_stem(token) for token in _tokenise(alias))
            for alias in aliases
        }
    return signatures


_GEO_SIGNATURES = _geo_signatures()


def _find_geo(tokens: list[str]) -> list[str]:
    stems = [russian_stem(token) if CYRILLIC_RE.search(token) else token for token in tokens]
    found: set[str] = set()
    for entity, aliases in _GEO_SIGNATURES.items():
        for alias in aliases:
            width = len(alias)
            if not width:
                continue
            for index in range(len(stems) - width + 1):
                if tuple(stems[index:index + width]) != alias:
                    continue
                if entity in GEO_CONTEXT_REQUIRED and width == 1:
                    has_context = index > 0 and tokens[index - 1] in GEO_CONTEXT_TOKENS
                    if not has_context:
                        continue
                found.add(entity)
                break
            if entity in found:
                break
    for entity, required_entities in GEO_REQUIRES_ENTITY.items():
        if entity in found and not (found & required_entities):
            found.remove(entity)
    return sorted(found)


def _term_hit(tokens: list[str], vocabulary: frozenset[str]) -> bool:
    words = set(tokens)
    stems = {
        russian_stem(token) if CYRILLIC_RE.search(token) else token
        for token in tokens
    }
    term_stems = {
        russian_stem(term) if CYRILLIC_RE.search(term) else term
        for term in vocabulary
    }
    return bool(words & vocabulary or stems & term_stems)


def _phrase_hit(tokens: list[str], phrases: Iterable[str]) -> bool:
    query = " ".join(tokens)
    return any(" ".join(_tokenise(phrase)) in query for phrase in phrases)


def _classify_intent(tokens: list[str]) -> str:
    transactional = _term_hit(tokens, TRANSACTIONAL_TERMS)
    informational = _term_hit(tokens, INFORMATIONAL_TERMS)
    research = _term_hit(tokens, RESEARCH_TERMS) or _phrase_hit(tokens, RESEARCH_PHRASES)
    navigational = _term_hit(tokens, NAVIGATIONAL_TERMS) or _phrase_hit(tokens, NAVIGATIONAL_PHRASES)
    if navigational and not (transactional or informational or research):
        return "navigational"
    if transactional and informational:
        return "mixed"
    if transactional:
        return "transactional"
    if research:
        return "commercial_research"
    if informational:
        return "informational"
    return "unknown"


def analyse_query(query: str, language: str = "auto") -> dict[str, Any]:
    original = str(query or "").strip()
    raw_tokens = _tokenise(original)
    detected_language = _language_for(raw_tokens, language)
    stopwords = STOPWORDS_EN if detected_language == "en" else STOPWORDS_RU | STOPWORDS_EN
    content_tokens: list[str] = []
    token_map = []
    for token in raw_tokens:
        stem = _stem(token, detected_language)
        excluded = token in stopwords or token.isdigit()
        token_map.append({"token": token, "stem": stem, "excluded_from_similarity": excluded})
        if not excluded and len(stem) >= 2:
            content_tokens.append(stem)
    geo = _find_geo(raw_tokens) if detected_language in ("ru", "mixed") else []
    local = _term_hit(raw_tokens, LOCAL_TERMS) or _phrase_hit(
        raw_tokens, ("рядом с", "near me", "close to me")
    )
    return {
        "query": original,
        "normalised_query": _normalise_text(original),
        "language": detected_language,
        "tokens": raw_tokens,
        "token_map": token_map,
        "stems": content_tokens,
        "intent": _classify_intent(raw_tokens),
        "geo": geo,
        "local_modifier": local,
    }


def _intent_factor(left: str, right: str) -> float:
    if left == right:
        return 1.0
    # Unknown intent is not neutral: discount it so a broad head term does not
    # automatically join a clearly transactional or informational cluster.
    if "unknown" in (left, right):
        return 0.82
    # Mixed intent is deliberately not auto-merged with a pure intent class.
    # A query such as "how to buy" needs SERP evidence before page assignment.
    if "mixed" in (left, right):
        return 0.0
    if {left, right} == {"transactional", "commercial_research"}:
        return 0.88
    return 0.0


def _similarity(left: dict[str, Any], right: dict[str, Any], idf: dict[str, float]) -> float:
    left_terms = set(left["stems"])
    right_terms = set(right["stems"])
    common = left_terms & right_terms
    if not common:
        return 0.0
    intent_factor = _intent_factor(left["intent"], right["intent"])
    if intent_factor == 0:
        return 0.0
    left_geo, right_geo = set(left["geo"]), set(right["geo"])
    if left_geo and right_geo and left_geo != right_geo:
        return 0.0
    geo_factor = 0.70 if bool(left_geo) != bool(right_geo) else 1.0
    local_factor = 0.88 if left["local_modifier"] != right["local_modifier"] else 1.0

    common_weight = sum(idf.get(term, 1.0) for term in common)
    left_weight = sum(idf.get(term, 1.0) for term in left_terms)
    right_weight = sum(idf.get(term, 1.0) for term in right_terms)
    union_weight = left_weight + right_weight - common_weight
    if not union_weight or not min(left_weight, right_weight):
        return 0.0
    weighted_jaccard = common_weight / union_weight
    overlap = common_weight / min(left_weight, right_weight)
    score = (0.72 * weighted_jaccard + 0.28 * overlap) * intent_factor * geo_factor * local_factor
    return round(max(0.0, min(1.0, score)), 4)


def _source_metrics(row: dict[str, Any]) -> dict[str, Any]:
    aliases = {
        "search_volume": "search_volume", "volume": "volume", "impressions": "impressions",
        "показы": "impressions", "clicks": "clicks", "клики": "clicks", "ctr": "ctr",
        "position": "position", "позиция": "position", "average_position": "average_position",
        "current_position": "current_position", "difficulty": "difficulty",
        "difficulty_score": "difficulty_score", "query_id": "query_id", "url": "url", "source": "source",
    }
    result: dict[str, Any] = {}
    for key, value in row.items():
        normalised = str(key).strip().lower()
        if normalised in aliases and value not in (None, ""):
            result[aliases[normalised]] = value
    indicators = row.get("indicators")
    if isinstance(indicators, dict):
        indicator_aliases = {
            "TOTAL_SHOWS": "impressions",
            "TOTAL_CLICKS": "clicks",
            "AVG_SHOW_POSITION": "average_show_position",
            "AVG_CLICK_POSITION": "average_click_position",
        }
        for key, value in indicators.items():
            if key in indicator_aliases and value not in (None, ""):
                result[indicator_aliases[key]] = value
    return result


def _extract_query(row: Any, query_field: str | None = None) -> tuple[str, dict[str, Any]]:
    if isinstance(row, str):
        return row.strip(), {}
    if not isinstance(row, dict):
        return str(row or "").strip(), {}
    normalised = {str(key).strip().lower(): value for key, value in row.items()}
    if query_field:
        selected = normalised.get(str(query_field).strip().lower())
        if selected not in (None, ""):
            return str(selected).strip(), row
    for key in ("query_text", "keyword", "query", "phrase", "search_query", "запрос", "ключевой запрос", "ключ", "фраза"):
        if normalised.get(key) not in (None, ""):
            return str(normalised[key]).strip(), row
    for value in row.values():
        if value not in (None, ""):
            return str(value).strip(), row
    return "", row


def _read_input(path: str, query_field: str | None = None) -> list[dict[str, Any]]:
    if path == "-":
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        suffix = ""
    else:
        source = Path(path)
        if source.stat().st_size > MAX_INPUT_BYTES:
            raise ValueError(f"Input exceeds the {MAX_INPUT_BYTES // (1024 * 1024)} MiB limit.")
        suffix = source.suffix.lower()
        with source.open("rb") as stream:
            raw = stream.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError(f"Input exceeds the {MAX_INPUT_BYTES // (1024 * 1024)} MiB limit.")
    text = raw.decode("utf-8-sig")
    rows: list[Any]
    source_metadata: dict[str, Any] = {}
    if suffix == ".json" or text.lstrip().startswith(("[", "{")):
        payload = json.loads(text)
        if isinstance(payload, dict) and isinstance(payload.get("runs"), list):
            source_metadata = {
                key: payload[key]
                for key in ("source", "date_window", "device_type_indicator", "search_location")
                if key in payload
            }
            deduplicated: dict[str, dict[str, Any]] = {}
            for run in payload["runs"]:
                if not isinstance(run, dict):
                    continue
                region_ids = []
                if isinstance(run.get("region_id"), int) and not isinstance(run.get("region_id"), bool):
                    region_ids.append(run["region_id"])
                elif isinstance(run.get("region_ids"), list):
                    region_ids.extend(
                        value for value in run["region_ids"]
                        if isinstance(value, int) and not isinstance(value, bool)
                    )
                records = run.get("records")
                if not isinstance(records, list):
                    records = run.get("text_indicator_to_statistics", [])
                if not isinstance(records, list):
                    continue
                for record in records:
                    if not isinstance(record, dict):
                        continue
                    primary = record.get("text_indicator")
                    complementary = record.get("popular_complementary_indicator")
                    if not isinstance(primary, dict) or not isinstance(complementary, dict):
                        continue
                    if primary.get("type") == "QUERY":
                        query = primary.get("value")
                    elif complementary.get("type") == "QUERY":
                        query = complementary.get("value")
                    else:
                        continue
                    if not isinstance(query, str) or not query.strip():
                        continue
                    query = query.strip()
                    key = re.sub(r"[^\w]+", " ", query.lower().replace("ё", "е")).strip()
                    if not key:
                        continue
                    item = deduplicated.setdefault(key, {
                        "query": query,
                        "region_ids": set(),
                        "text_indicators": set(),
                    })
                    item["region_ids"].update(region_ids)
                    direction = run.get("text_indicator") or primary.get("type")
                    if isinstance(direction, str):
                        item["text_indicators"].add(direction)
            rows = [
                {
                    "query": item["query"],
                    "source_regions": sorted(item["region_ids"]),
                    "source_indicators": sorted(item["text_indicators"]),
                    "source_metadata": source_metadata,
                }
                for item in deduplicated.values()
            ]
            payload = rows
        elif isinstance(payload, dict):
            metadata_keys = (
                "date_from", "date_to", "count", "order_by",
                "device_type_indicator", "source",
            )
            source_metadata = {
                key: payload[key] for key in metadata_keys if key in payload
            }
            for key in ("keywords", "queries", "items", "data"):
                if isinstance(payload.get(key), list):
                    payload = payload[key]
                    break
            else:
                payload = [payload]
        if not isinstance(payload, list):
            raise ValueError("JSON input must be an array or an object containing keywords/queries/items/data.")
        rows = payload
    elif suffix == ".csv":
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        raw_rows = list(csv.reader(text.splitlines(), dialect=dialect))
        if not raw_rows:
            rows = []
        else:
            header = [cell.strip().lower() for cell in raw_rows[0]]
            known = {"query_text", "keyword", "query", "phrase", "search_query", "запрос", "ключевой запрос", "ключ", "фраза"}
            if set(header) & known:
                rows = list(csv.DictReader(text.splitlines(), dialect=dialect))
            else:
                rows = [row[0] if row else "" for row in raw_rows]
    else:
        rows = [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]

    if len(rows) > MAX_KEYWORDS:
        raise ValueError(f"Input contains more than {MAX_KEYWORDS} keyword rows.")
    result = []
    for index, row in enumerate(rows, start=1):
        query, source_row = _extract_query(row, query_field)
        if not query:
            continue
        if len(query) > MAX_QUERY_CHARS:
            raise ValueError(f"Query on input row {index} exceeds {MAX_QUERY_CHARS} characters.")
        row_metadata = dict(source_row.get("source_metadata", source_metadata)) if isinstance(source_row, dict) else dict(source_metadata)
        if isinstance(source_row, dict):
            if source_row.get("source_regions"):
                row_metadata["region_ids"] = source_row["source_regions"]
            if source_row.get("source_indicators"):
                row_metadata["text_indicators"] = source_row["source_indicators"]
        result.append({
            "query": query,
            "source_index": index,
            "source_metrics": _source_metrics(source_row),
            "source_metadata": row_metadata,
        })
    return result


def cluster_keywords(
    rows: list[dict[str, Any]],
    *,
    threshold: float = 0.58,
    language: str = "auto",
) -> dict[str, Any]:
    if not 0.35 <= threshold <= 0.95:
        raise ValueError("threshold must be between 0.35 and 0.95.")
    if len(rows) > MAX_KEYWORDS:
        raise ValueError(f"At most {MAX_KEYWORDS} keywords are supported per run.")

    features = []
    for row in rows:
        feature = analyse_query(str(row.get("query", "")), language)
        feature["source_index"] = row.get("source_index")
        feature["source_metrics"] = row.get("source_metrics", {})
        feature["source_metadata"] = row.get("source_metadata", {})
        features.append(feature)

    document_frequency: defaultdict[str, int] = defaultdict(int)
    for feature in features:
        for term in set(feature["stems"]):
            document_frequency[term] += 1
    total = max(1, len(features))
    idf = {term: math.log((total + 1) / (count + 1)) + 1.0 for term, count in document_frequency.items()}
    source_metadata = next(
        (feature["source_metadata"] for feature in features if feature["source_metadata"]),
        {},
    )

    order = sorted(
        range(len(features)),
        key=lambda index: (-len(set(features[index]["stems"])), features[index]["normalised_query"], index),
    )
    # Very common terms are poor retrieval keys and can create quadratic work.
    # Keep them in the similarity score, but do not use them to discover candidates.
    candidate_df_limit = max(20, int(total * 0.05))
    candidate_terms = {
        term for term, frequency in document_frequency.items()
        if frequency <= candidate_df_limit
    }
    clusters: list[dict[str, Any]] = []
    term_to_clusters: defaultdict[str, set[int]] = defaultdict(set)
    unclustered: list[dict[str, Any]] = []

    for index in order:
        feature = features[index]
        terms = set(feature["stems"])
        if not terms:
            unclustered.append(feature)
            continue
        candidate_hits: defaultdict[int, int] = defaultdict(int)
        for term in terms & candidate_terms:
            for cluster_id in term_to_clusters.get(term, set()):
                candidate_hits[cluster_id] += 1
        candidates = sorted(
            candidate_hits,
            key=lambda cluster_id: (-candidate_hits[cluster_id], cluster_id),
        )[:MAX_CANDIDATE_CLUSTERS]

        best_cluster: int | None = None
        best_score = 0.0
        for cluster_id in candidates:
            members = clusters[cluster_id]["members"]
            if len(members) >= MAX_CLUSTER_MEMBERS:
                continue
            core_score = _similarity(feature, features[members[0]], idf)
            if core_score < threshold:
                continue
            member_scores = [_similarity(feature, features[member], idf) for member in members[1:]]
            if member_scores and min(member_scores) < max(0.35, threshold - 0.12):
                continue
            score = (core_score + (sum(member_scores) / len(member_scores) if member_scores else core_score)) / 2
            if score > best_score:
                best_score = score
                best_cluster = cluster_id

        if best_cluster is None:
            best_cluster = len(clusters)
            clusters.append({"members": [index], "core_index": index})
        else:
            clusters[best_cluster]["members"].append(index)
        for term in terms & candidate_terms:
            term_to_clusters[term].add(best_cluster)

    clusters.sort(key=lambda item: features[item["core_index"]]["normalised_query"])
    output_clusters = []
    for number, cluster in enumerate(clusters, start=1):
        core = features[cluster["core_index"]]
        members = cluster["members"]
        scores = []
        output_members = []
        for member_index in members:
            item = features[member_index]
            score = 1.0 if member_index == cluster["core_index"] else _similarity(item, core, idf)
            scores.append(score)
            output_members.append({
                "query": item["query"],
                "source_index": item["source_index"],
                "language": item["language"],
                "intent": item["intent"],
                "geo": item["geo"],
                "stemmed_tokens": item["stems"],
                "similarity_to_core": round(score, 4),
                "source_metrics": item["source_metrics"],
                "source_metadata": item["source_metadata"],
            })
        output_clusters.append({
            "cluster_id": f"RU-{number:03d}",
            "label": core["query"],
            "core_query": core["query"],
            "intent": core["intent"],
            "geo": core["geo"],
            "size": len(members),
            "status": "candidate" if len(members) > 1 else "single",
            "mean_similarity_to_core": round(sum(scores) / len(scores), 4),
            "review_required": True,
            "keywords": output_members,
        })

    return {
        "engine": "Hermes Russian Semantics Engine",
        "version": VERSION,
        "method": "offline_snowball_style_morphology_intent_geo_weighted_lexical_similarity",
        "language_mode": language,
        "threshold": threshold,
        "source_metadata": source_metadata,
        "summary": {
            "input_keywords": len(rows),
            "cluster_count": len(output_clusters),
            "multi_keyword_clusters": sum(1 for item in output_clusters if item["size"] > 1),
            "single_keyword_clusters": sum(1 for item in output_clusters if item["size"] == 1),
            "unclustered": len(unclustered),
        },
        "clusters": output_clusters,
        "unclustered": [
            {
                "query": item["query"],
                "source_index": item["source_index"],
                "reason": "no_content_tokens_after_local_normalisation",
            }
            for item in unclustered
        ],
        "search_metrics": {
            "search_volume": None,
            "difficulty": None,
            "serp_overlap": None,
            "note": "No search-volume, difficulty, ranking, or live SERP data is inferred by this offline engine.",
        },
        "limitations": [
            "Stems are not dictionary lemmas; derivationally related words may remain different.",
            "Geo detection uses a curated alias list; unlisted place names are not classified.",
            "Lexical similarity and intent are candidate signals, not proof of shared SERP URLs or page equivalence.",
            "Validate final page grouping with live SERP overlap or first-party search data when available.",
            "Candidate search and cluster membership are bounded to keep large input files predictable."
        ],
    }


def _json_dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Offline Russian morphology and keyword clustering")
    sub = parser.add_subparsers(dest="command", required=True)

    normalise = sub.add_parser("normalize", help="normalise one query locally")
    normalise.add_argument("--text", required=True, help="query text")
    normalise.add_argument("--language", choices=("auto", "ru", "en", "mixed"), default="auto")

    cluster = sub.add_parser("cluster", help="pre-cluster keywords from CSV, JSON, TXT, or stdin")
    cluster.add_argument("--input", required=True, help="input file path or - for stdin")
    cluster.add_argument("--field", help="explicit query column/key name")
    cluster.add_argument("--threshold", type=float, default=0.58)
    cluster.add_argument("--language", choices=("auto", "ru", "en", "mixed"), default="auto")
    cluster.add_argument("--output", help="write JSON result to this path instead of stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "normalize":
            result = analyse_query(args.text, args.language)
            result["engine"] = "Hermes Russian Semantics Engine"
            result["version"] = VERSION
        else:
            rows = _read_input(args.input, args.field)
            if not rows:
                raise ValueError("No keyword rows were found in the input.")
            result = cluster_keywords(rows, threshold=args.threshold, language=args.language)
        rendered = _json_dump(result) + "\n"
        if args.command == "cluster" and args.output:
            target = Path(args.output)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(rendered, encoding="utf-8")
            print(f"Wrote {target}")
        else:
            print(rendered, end="")
        return 0
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, csv.Error, ValueError) as exc:
        print(f"russian_semantics: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
