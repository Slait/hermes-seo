# Hermes SEO Russia

## Scope

Hermes SEO Russia is a separate Hermes Agent implementation of the SEO toolkit in this repository. The Claude Code plugin remains in its original directories and is not replaced by the Hermes port.

- Claude implementation: `skills/`, `agents/`, `.claude-plugin/`.
- Hermes implementation: `hermes/skills/`, `hermes/agents/`.
- Shared Python engine: `scripts/`.
- Hermes runtime entry points: `scripts/hermes-seo` and `scripts/hermes-seo.ps1`.

The Hermes bundle currently contains 36 Skills (the SEO coordinator plus 35 specialist workflows, including 11 optional extension Skills) and 21 delegation role prompts. It preserves the original 29 Claude Skills and 20 Claude agent definitions.

## Installation

Development branch:

```bash
git clone --depth 1 --branch feature/hermes-seo-russia https://github.com/Slait/hermes-seo.git
cd hermes-seo
bash install-hermes.sh
```

Windows PowerShell:

```powershell
git clone --depth 1 --branch feature/hermes-seo-russia https://github.com/Slait/hermes-seo.git
Set-Location hermes-seo
.\install-hermes.ps1
```

The installer:
1. Clones or fast-forwards the repository under `$HERMES_HOME/seo-russia` (default `~/.hermes/seo-russia`).
2. Copies the Hermes Skill directories into `$HERMES_HOME/skills/seo-russia`.
3. Refuses to overwrite an unmanaged skill directory.
4. Backs up the previous managed Skill directory under `$HERMES_HOME/cache/seo-russia-skills-backup-*`, outside Hermes' Skill discovery path, before an update.
5. Does not configure or invoke paid providers.

After installation, restart Hermes or refresh the session's skill catalog, then check:

```bash
hermes skills list
$HERMES_HOME/seo-russia/scripts/hermes-seo doctor --json
```

## Publishing as a Hermes Skills Tap

After this pull request is merged to the repository's default branch, users can subscribe to the Hermes-specific tree without installing the Claude Code Skills:

```bash
hermes skills tap add Slait/hermes-seo
```

The CLI defaults a tap to the repository's `skills/` directory, which intentionally remains the original Claude Code source. Set the tap's path to `hermes/skills/` in `~/.hermes/skills/.hub/taps.json`:

The tap supplies Skill entry points only. Keep a full repository checkout at `$HERMES_HOME/seo-russia` for the shared Python runtime, agent prompts, references, and extension installers. Do not combine tap-installed Skills with the local-copy installer below, because that can create duplicate Skill names.

```json
{
  "taps": [
    { "repo": "Slait/hermes-seo", "path": "hermes/skills/" }
  ]
}
```

The repository root includes `skills.sh.json`, which groups the SEO Skills and declares `./hermes/skills` as an additional discovery path for the Skills CLI. Because the conventional `skills/` directory contains same-named Claude variants, the Skills CLI may deduplicate those names in favor of the conventional path. For Hermes-native versions, use the Hermes Tap configured above; it scans `hermes/skills/` directly. Then run `hermes skills tap list`, search for SEO Skills, and install the ones you want, for example `hermes skills install Slait/hermes-seo/hermes/skills/seo` or `hermes skills install Slait/hermes-seo/hermes/skills/seo-yandex`. The full identifier includes the configured tap path. Until the PR is merged, use the development-branch installer above; a tap reads the repository's default branch, not the feature branch.

## Runtime and profiles

The runtime reuses the upstream isolated Python environment and its script allowlist. It supports Python 3.11–3.14 and retains the existing setup, doctor, and run subcommands.

- Linux/macOS: `$HERMES_HOME/seo-russia/scripts/hermes-seo`
- Windows: `$HERMES_HOME/seo-russia/scripts/hermes-seo.ps1`
- Runtime data: `$HERMES_HOME/seo-russia-data`
- Credentials: `~/.config/hermes-seo-russia/` by default, or `HERMES_SEO_PROFILE_DIR`.
- Python override: `HERMES_SEO_PYTHON`.

The legacy `CLAUDE_SEO_*` variables remain supported for the original Claude installation. Hermes variables take precedence when set.

## Hermes delegation

The files in `hermes/agents/` are role prompts, not Claude Code agent definitions. The coordinator reads each role prompt and passes its full text, the URL, evidence, raw corpus paths, output directory, and tool availability to Hermes `delegate_task`.

Hermes child agents start with fresh context. The coordinator must explicitly pass every fact and path required by the task. The default delegation batch size is at most 10 concurrent tasks; use subsequent batches for larger audits.

Supporting references remain in the cloned repository under `skills/<skill-name>/references/`. The Hermes installer installs compact Skill entry points and does not duplicate those reference files.

## Yandex Metrica

The `seo-yandex` Skill uses the official Metrica Reports and Management APIs in read-only mode. Configure an OAuth token with only the `metrika:read` scope in `~/.config/hermes-seo-russia/yandex-metrica.json`:

```json
{
  "access_token": "YOUR_YANDEX_OAUTH_TOKEN",
  "default_counter_id": "12345678"
}
```

Or set `YANDEX_METRIKA_TOKEN`. The token is never printed or included in report output. API requests use HTTPS GET only and refuse redirects to avoid forwarding credentials. Yandex Webmaster access is not assumed; it depends on the user's registered app, permissions, and the applicable API terms.

Official references:
- [Yandex Metrica OAuth authorization](https://yandex.ru/dev/metrika/ru/intro/authorization)
- [Yandex Metrica Reports API](https://yandex.ru/dev/metrika/ru/stat/)
- [Yandex Metrica counter list](https://yandex.com/dev/metrika/en/management/openapi/counter/counters)
- [Yandex Webmaster API introduction](https://yandex.com/dev/webmaster/doc/ru/)
- [Yandex Webmaster query analytics](https://yandex.ru/dev/webmaster/doc/ru/reference/host-query-analytics)
- [Yandex Webmaster extended URL-query export](https://www.yandex.ru/dev/webmaster/doc/ru/reference/enhanced-export)

### Yandex Webmaster (read-only)

The optional scripts/yandex_webmaster.py client reads the official Webmaster API over HTTPS. It supports user ID, verified-site listing, site indexing summary, popular search queries, and the read-only query-analytics/list endpoint. GET is used for ordinary resources; one POST is restricted in code to query-analytics/list. The separate scripts/yandex_webmaster_export.py client can create only an enhanced-export task, with use_pro_tariff="false" hard-coded. Neither client submits recrawl requests, verifies sites, or edits site settings.

Configure YANDEX_WEBMASTER_TOKEN or ~/.config/hermes-seo-russia/yandex-webmaster.json with an OAuth token. Yandex's current authorization guide asks application owners to select webmaster:hostinfo and webmaster:verify; the read client uses GET plus one POST restricted in code to query-analytics/list; the export client creates only the export task and hard-codes the basic tariff. Tokens are not logged, redirects are blocked, and response fields are allowlisted.

The popular-queries endpoint returns a maximum of 500 rows per request (up to 3,000 popular queries for the preceding week). The read-only query-analytics/list endpoint returns query/URL pairs with daily impressions, clicks, CTR, and positions for the last two weeks; each request is limited to 500 rows. Its response contains a popular complementary indicator, not an exhaustive list of every SERP URL. Use both directions (QUERY and URL) and separate region filters to improve coverage.

Example:

```bash
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster.py query-analytics --host-id 'https:example.ru:443' --direction both --region-id 1 --region-id 10174 --max-rows 500 > yandex-query-analytics.json
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run russian_semantics.py cluster --input yandex-query-analytics.json --output keyword-clusters.json
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run seo_page_mapping.py analyse --clusters keyword-clusters.json --analytics yandex-query-analytics.json --output page-mapping.json
```

The page mapper performs exact query-to-cluster matching, maps observed landing URLs, compares explicit query geo aliases with documented Yandex region IDs, and flags multi-URL query/region pairs for review. It never labels cannibalization as confirmed: legitimate SERP diversity, canonicalization, intent, and live SERP evidence must be checked. It preserves clusters with no observed URL so missing data is visible. Treat impressions, clicks, and average positions as Webmaster search metrics; do not combine them directly with Metrica visits or users.

## Free-tier Yandex Webmaster enhanced URL-query export

The separate `scripts/yandex_webmaster_export.py` client supports the official enhanced URL-query export (beta): region directory, available dates, task submission, status checks, and CSV download/normalization.

The task body is constructed in code and always contains `"use_pro_tariff": "false"`. There is no CLI option or environment variable that can enable PRO. The client never calls a paid provider or changes site settings.

The basic quota is 100 URL-day units per Moscow calendar day. One URL for one date consumes one unit; a task is also conservatively limited to 100 URL-day units and 100 combined date/path list entries. The local ledger is protected by an atomic lock, tracks submitted/reserved/uncertain units, and uses the server-reported free remaining value after each accepted task. It cannot observe usage made in Yandex's UI or by another client. If the remote free quota is already exhausted, Yandex may reject the request; because PRO is always false, no paid fallback is requested. Export tasks are asynchronous, and the temporary download URL expires after 24 hours.

Commands:

```bash
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster_export.py export-dates --host-id 'https:example.ru:443'
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster_export.py export-regions --host-id 'https:example.ru:443'
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster_export.py export-quota
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster_export.py export-submit --host-id 'https:example.ru:443' --path '/catalog/' --date '2026-12-01' --region-id 11309
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster_export.py export-status --host-id 'https:example.ru:443' --task-id '<TASK_UUID>'
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster_export.py export-download --host-id 'https:example.ru:443' --task-id '<TASK_UUID>' --output enhanced-export.json
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run seo_page_mapping.py analyse --clusters keyword-clusters.json --analytics enhanced-export.json --output page-mapping-enhanced.json
```

The CSV parser validates UTF-8, required columns, dates, numeric metrics, and that every landing URL belongs to the selected Webmaster host. It resolves region labels through the Webmaster region directory or the selected single region. The normalized output preserves per-day clicks, impressions, and position in the same query/URL structure consumed by Page Mapping. When no single region filter is supplied, region labels must resolve through the Webmaster region directory; unknown or blank regions are rejected rather than merged into one global bucket.

Official API references:
- [Enhanced URL-query export overview](https://www.yandex.ru/dev/webmaster/doc/ru/reference/enhanced-export)
- [Regions](https://www.yandex.ru/dev/webmaster/doc/ru/reference/regions-directory)
- [Available dates](https://www.yandex.ru/dev/webmaster/doc/ru/reference/available-dates)
- [Initialize export](https://yandex.ru/dev/webmaster/doc/ru/reference/initialization-export)
- [Export task status](https://www.yandex.ru/dev/webmaster/doc/ru/reference/status-retrieval)

## Offline Russian morphology and keyword pre-clustering

scripts/russian_semantics.py is a standard-library-only local engine. It provides a Snowball-style Russian stemmer, mixed Russian/English token handling, basic intent classification, curated aliases for common Russian cities/regions, and conservative IDF-weighted lexical clustering.

Examples:

    "$HOME/.hermes/seo-russia/scripts/hermes-seo" run russian_semantics.py normalize --text "купить автомобили в Москве"
    "$HOME/.hermes/seo-russia/scripts/hermes-seo" run russian_semantics.py cluster --input webmaster-queries.csv --output keyword-clusters.json

Accepted inputs are UTF-8 TXT, CSV, and JSON (including Webmaster query objects with query_text and indicators). The parser is bounded to 10 MiB, 5,000 rows, and 500 characters per query. Comma, semicolon, and tab-delimited CSV files are supported. The result preserves original query text, recognized source metrics, and available Yandex Webmaster period/device/sort metadata.

This is a candidate-generation tool, not a dictionary lemmatizer or a SERP-equivalence classifier. Stems are not lemmas; derivational synonyms may remain distinct; the geo list is curated and does not guess unknown locations. It does not infer search volume, difficulty, rankings, or SERP overlap. If live organic URLs are available, the SERP overlap check remains the final page-grouping signal. The tool makes no network requests and has no third-party NLP dependencies.

## Free-core policy

The base crawl, on-page analysis, schema checks, sitemap checks, content review, and Yandex Metrica read-only integration do not require a paid SERP provider. DataForSEO, Ahrefs, SE Ranking, Firecrawl, and other paid or metered integrations remain optional and must not be called unless the user configured and authorized them.

## Development checks

```bash
python -m pytest tests/test_hermes_migration.py tests/test_yandex_metrica.py tests/test_profile_paths.py tests/test_runtime.py
python scripts/portability_check.py
```

Do not describe a successful static check as a full Hermes runtime validation. A release requires a real Hermes install smoke test on Linux, Windows, and macOS, plus the complete upstream regression suite.
