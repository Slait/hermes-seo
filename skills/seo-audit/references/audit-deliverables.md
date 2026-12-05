# Audit Deliverables: Envelope, Fix Kit, and Reports

> **Язык результатов (обязательное правило):** все человекочитаемые материалы аудита должны быть на русском языке — `FULL-AUDIT-REPORT.md`, `ACTION-PLAN.md`, `findings/*.md`, текстовые значения в `audit-data.json`, README и пояснения к Fix Kit, таблицы и рекомендации. Английский допустим только по прямой просьбе пользователя. Ключи JSON, имена полей API, коды статусов, команды, код, URL, названия сервисов и стандартные аббревиатуры оставляй без изменений. Цитаты и исходные заголовки страниц можно сохранять на языке оригинала, но пояснения и выводы пиши по-русски.

Single source of truth for full-audit artifacts written under `{domain}-audit/`.
All keys added beyond the minimal envelope are backward-compatible and optional:
include every key you have evidence for, and omit or set `null` where data was
not collected rather than inventing numbers.

## 1. Expanded `audit-data.json` Envelope

```json
{
  "meta": {
    "domain": "example.com",
    "url": "https://example.com/",
    "audit_date": "2026-05-01",
    "pages_crawled": 18,
    "html_pages": 16,
    "sitemap_urls": 20,
    "data_sources": ["render_page", "transport_check", "page_checks", "WebSearch"],
    "unavailable": ["GSC", "GA4", "CrUX", "DataForSEO"]
  },
  "summary": {
    "health_score": 0, "business_type": "detected type",
    "top_findings": [], "quick_wins": []
  },
  "categories": [
    {
      "name": "Technical SEO", "score": 0, "weight": 22,
      "what_works": ["HTTPS enforced on single hop"],
      "findings": [
        {
          "title": "Finding title", "severity": "Critical|High|Medium|Low|Info",
          "description": "Evidence-backed detail with URLs/counts",
          "recommendation": "Specific fix",
          "effort": "Low|Medium|High",
          "surface": "Codebase/CMS|Off-Site Accounts|Hosting/DNS",
          "verify_check": "How to verify success or falsify the hypothesis"
        }
      ]
    }
  ],
  "keyword_opportunities": {
    "data_source": "WebSearch (zero-paid-tool fallback) | DataForSEO | GSC",
    "note": "Monthly search volume is unmeasured without a paid keyword tool or GSC.",
    "items": [
      {
        "keyword": "primary target phrase",
        "cluster": "Core Topic",
        "intent": "Informational|Commercial|Transactional|Navigational",
        "est_difficulty": "Low|Medium|High (SERP-inferred)",
        "opportunity": "High|Medium|Low",
        "search_volume": null, "difficulty_score": null, "current_position": null,
        "current_ranking": "Not in top 10 (WebSearch) | Observed #4 (WebSearch)",
        "serp_features": ["AI Overview", "PAA", "Video"],
        "recommended_action": "Create dedicated page | Optimize existing URL",
        "target_url": "https://example.com/target"
      }
    ]
  },
  "paa_and_questions": {
    "data_source": "SERP PAA | Question-mining fallback (live Google PAA box hidden in WebSearch)",
    "items": [
      {
        "question": "How does X work?",
        "source_type": "live_serp_paa|autocomplete_or_forum|inferred_question",
        "intent": "Informational|Commercial", "funnel_stage": "TOFU|MOFU|BOFU",
        "answered_on_site": false,
        "target_url": "https://example.com/guide",
        "serp_format": "Direct answer block|Comparison table|How-to steps"
      }
    ]
  },
  "competitor_comparison": {
    "selection_method": "Top organic SERP overlap on 3 core category queries",
    "competitors": ["comp1.com", "comp2.com", "comp3.com"],
    "dimensions": [
      {
        "dimension": "Commercial landing pages",
        "your_site": "1 generic page",
        "competitors": "3-6 dedicated use-case pages",
        "winner": "Competitors"
      }
    ]
  },
  "content_gaps": [
    {
      "topic": "Topic missing on site",
      "gap_type": "Missing page|Thin coverage|Missing comparison|Missing proof",
      "funnel_stage": "TOFU|MOFU|BOFU",
      "why_it_matters": "Captured by 3/3 SERP competitors for commercial intent",
      "recommended_format": "Comparison page|Guide|Tool|Case study",
      "priority": "Critical|High|Medium|Low",
      "effort": "Low|Medium|High"
    }
  ],
  "ai_readiness": {"summary": "", "score": 0, "citability_score": 0, "agentic_fraction": "", "llms_txt": "Present|Missing", "crawlers": {}},
  "assistant_visibility": {
    "tested_date": "2026-05-01",
    "recheck_date": "2026-05-31",
    "method": "Search & Entity Grounding Check (WebSearch Proxy) | Live Assistant Visibility Snapshot",
    "disclaimer": "Point-in-time directional snapshot; LLM answers vary by model, session, and location.",
    "queries": [
      {
        "query": "exact query tested",
        "query_type": "Brand|Category|Use-Case",
        "appeared": true,
        "domain_cited": false,
        "sources_cited": ["github.com/org", "linkedin.com/in/founder"],
        "factual_errors": "None | Exact discrepancy observed"
      }
    ]
  },
  "offsite_entity": {
    "canonical_name": "Canonical Brand or Person Name",
    "alternate_names": ["Observed variant"],
    "profiles": [
      {
        "platform": "GitHub|LinkedIn|YouTube|X|GBP|Directory|Wikidata",
        "url": "https://...",
        "links_to_site": true,
        "name_match": "Exact|Split|Mismatch",
        "facts_status": "Aligned|Stale|Contradicts site",
        "notes": "Specific gap or required edit"
      }
    ],
    "fact_contradictions": ["Homepage says 12 tools; GitHub README says 8 tools"]
  },
  "fix_kit": {
    "fixes_dir": "fixes/",
    "unconfirmed_facts": ["TO CONFIRM: Exact pricing tier and founding year"],
    "files": [
      {
        "filename": "01-person-schema.jsonld",
        "type": "jsonld|txt|csv|md",
        "title": "Person / Organization JSON-LD",
        "target": "Homepage <head>",
        "impact": "High",
        "effort": "Low",
        "ready_to_paste": true
      }
    ]
  },
  "supplementary": {"backlinks": {}, "sxo": {}, "visual_mobile": {}},
  "limitations": ["No GSC/GA4 credentials configured; traffic and click data unavailable."],
  "recheck": {
    "target_date": "2026-05-31",
    "checks": ["Re-run 5-6 assistant visibility queries", "Validate JSON-LD in Rich Results Test"]
  },
  "action_plan": {"phases": []},
  "artifacts": {"findings_dir": "findings/", "screenshots_dir": "screenshots/", "fixes_dir": "fixes/"},
  "psi": {}, "crux": {}, "crux_history": {}, "gsc": {}, "inspection": {}
}
```

### Zero-Paid-Tool Fallbacks & Honest Labels
- **Keyword Opportunities (strict null rule):** When DataForSEO and GSC are unavailable, use `keyword_discover.py` + WebSearch. Set unmeasured numeric fields to `null` (`search_volume: null`, `difficulty_score: null`, `current_position: null`), record any SERP spot-check in `current_ranking` as a qualified observation (such as `"Not in top 10 (WebSearch)"` or `"Observed #4 (WebSearch)"`, never a bare numeric rank like `"#4"`), infer qualitative `est_difficulty` and `opportunity` from top-10 SERP competition, and never fabricate numeric volumes, difficulty scores, or ranks.
- **Measured keyword sources (allowlist):** `validate_audit_data.py` accepts a numeric keyword metric (`search_volume`, `difficulty_score`, `current_position`, their aliases, or a bare numeric `current_ranking`) only when the `data_source` (or the item's own `data_source` / `source`) names one of: `gsc`, `google search console`, `search console`, `dataforseo`, `ahrefs`, `semrush`, `moz`, `se ranking`, `seranking`, `majestic`, `sistrix`, `google ads`, `keyword planner`, `bing webmaster`, `ga4`, `google analytics` (case-insensitive, whole words). Any other source, and any label that marks a fallback, proxy or estimate, must leave those numeric fields `null`. `summary.health_score` must be a number from 0 to 100, `null`, or `"N/A"`.
- **PAA & Questions (`source_type` enum):** Tag every item with `source_type` set to `"live_serp_paa"`, `"autocomplete_or_forum"`, or `"inferred_question"`. When WebSearch hides live Google PAA boxes, label `data_source` as `"Question-mining fallback (live Google PAA box hidden in WebSearch)"`.
- **Assistant Visibility Label:** Label WebSearch-only checks **"Search & Entity Grounding Check (WebSearch Proxy)"**; reserve **"Live Assistant Visibility Snapshot"** strictly for real assistant scrapers (DataForSEO, SE Ranking, Profound).

## 2. Ready-to-Paste Fix Kit (`{domain}-audit/fixes/`)

Ship copy-pasteable files for the highest-impact fixes so the owner can deploy immediately:
- `01-person-schema.jsonld` (or `01-organization-schema.jsonld`): Entity JSON-LD with verified `sameAs` links.
- `02-software-schema.jsonld` (or page-appropriate `Product`, `Article`, `Service`, or `LocalBusiness` JSON-LD).
- `03-robots-or-llms.txt`: Ready-to-paste `robots.txt` directives (preserving site-owner policy) and/or optional `/llms.txt` draft from `agentic_fix.py`.
- `04-titles-and-descriptions.csv`: Columns `url,current_title,proposed_title,current_description,proposed_description,rationale`.
- `05-copy-and-offsite.md`: Rewritten hero/answer-block copy snippets and exact off-site profile bio/link updates.
- `README.md`: Deployment checklist, target locations, verification commands, and every `TO CONFIRM` item (set `"ready_to_paste": false` in `fix_kit.files` whenever `README.md` lists `TO CONFIRM` items).

### Verified-Facts / `TO CONFIRM` Honesty Gate
Never invent unconfirmed prices, credentials, job titles, review ratings, customer counts, awards, or video `Clip` timestamps inside live JSON-LD, CSV metadata, or copy. Omit unverified properties from `.jsonld` files so the snippet remains valid JSON-LD, and list every missing fact under `TO CONFIRM` in `fixes/README.md` and `fix_kit.unconfirmed_facts`.

## 3. Структура итоговых Markdown-отчётов

### `FULL-AUDIT-REPORT.md`

1. **Итоговый вердикт (сначала ответ):** диагноз в 3 предложениях, оценка SEO-здоровья (0–100), тип бизнеса, главный рычаг роста и 3 основных препятствия.
2. **Охват проверки и ограничения данных (таблица в начале):** количество просканированных HTML-страниц, URL в sitemap, использованные и недоступные источники (`GSC`, `GA4`, `CrUX`, `DataForSEO`, `Playwright`).
3. **Взвешенная оценка:** таблица по всем 7 категориям с весом, исходной оценкой, вкладом в общий балл и главным выводом.
4. **Возможности по ключевым запросам и вопросы:** таблица из 15–25 запросов и таблица вопросов с отметкой, есть ли ответ на сайте.
5. **Сравнение с конкурентами и пробелы контента:** сравнение 2–3 конкурентов из поисковой выдачи и матрица приоритетных пробелов.
6. **Готовность к ИИ-поиску и агентам, видимость и согласованность сущностей:** матрица краулеров, результаты для ИИ-агентов, таблица 5–6 проверенных запросов и согласованность сведений о компании на внешних площадках.
7. **3–5 готовых исправлений для копирования:** короткие фрагменты с путями к полным файлам в `{domain}-audit/fixes/`.
8. **Результаты по категориям:** подтверждённые наблюдения и рекомендации по техническому SEO, контенту, внутренней оптимизации, микроразметке, производительности, изображениям и ИИ-поиску; дополнительные данные по ссылкам, SXO и визуальной проверке.

### `ACTION-PLAN.md`

- Раздели задачи на **Быстрые улучшения (дни 1–7)** и **Стратегические инициативы (недели 2–8)**.
- Для каждой задачи укажи: **Приоритет**, **Область изменений** (`Codebase/CMS`, `Off-Site Accounts` или `Hosting/DNS`), **Трудоёмкость** (`Низкая`/`Средняя`/`Высокая`), **Что разблокирует / от чего зависит**, **Проверка результата или опровержение гипотезы**, **Опережающий показатель**.
- Заверши **протоколом повторной проверки через 30 дней**: точная дата, 5–6 запросов для повторной проверки видимости, проверки Rich Results / Search Console / транспорта и критерии успеха.

### Приоритеты

- **Критический:** блокирует индексацию или создаёт риск санкций; исправить немедленно.
- **Высокий:** существенно влияет на позиции; исправить в течение недели.
- **Средний:** возможность оптимизации; исправить в течение месяца.
- **Низкий:** полезное, но необязательное улучшение; добавить в бэклог.

