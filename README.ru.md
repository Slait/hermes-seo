# Hermes SEO Russia

**Открытый SEO-инструментарий для Hermes Agent с поддержкой Google и Яндекса.** Проект переносит исходные SEO Skills в нативный формат Hermes, сохраняет общий Python-движок и добавляет инструменты для российского поиска.

> Сейчас разработка ведётся в ветке `feature/hermes-seo-russia`. Pull Request [#1](https://github.com/Slait/hermes-seo/pull/1) открыт как Draft. До прохождения CI и реальных smoke-тестов установка считается экспериментальной.

## Что входит

- 36 нативных Hermes Skills: координатор, техническое SEO, контент, семантика, конкуренты, локальное SEO, e-commerce, GEO/AEO и расширения.
- 21 роль делегирования для специализированных подзадач.
- Общий Python runtime — без копирования десятков скриптов в каждый Skill.
- Интеграция с Google Search Console, PageSpeed и другими исходными возможностями проекта.
- Яндекс.Метрика: чтение счётчиков и отчётов через официальный API.
- Яндекс.Вебмастер: чтение списка сайтов, сводки индексирования, популярных запросов и связей запросов с URL по регионам через официальный API.
- Сопоставление кластеров с наблюдаемыми посадочными URL и поиск кандидатов на каннибализацию с явной маркировкой неопределённости.
- Русскоязычные инструкции и отдельный workflow для региональности, коммерческих факторов и русской семантики.

Исходные каталоги Claude Code (skills/, agents/, .claude-plugin/) сохраняются отдельно. Hermes-версия находится в hermes/skills/ и hermes/agents/.

## Установка из ветки разработки

Требуются Git, Hermes Agent CLI и поддерживаемая версия Python 3.11–3.14.

### Linux / macOS

```bash
git clone --depth 1 --branch feature/hermes-seo-russia https://github.com/Slait/hermes-seo.git
cd hermes-seo
bash install-hermes.sh
```

### Windows PowerShell

```powershell
git clone --depth 1 --branch feature/hermes-seo-russia https://github.com/Slait/hermes-seo.git
Set-Location hermes-seo
.\install-hermes.ps1
```

После установки перезапусти Hermes и проверь:

```bash
hermes skills list
$HOME/.hermes/seo-russia/scripts/hermes-seo doctor --json
```

По умолчанию репозиторий устанавливается в ~/.hermes/seo-russia, а Skills — в ~/.hermes/skills/seo-russia. Установщик не перезаписывает неуправляемые каталоги и сохраняет резервные копии вне каталога обнаружения Skills.

## Яндекс.Метрика

Создай OAuth-токен с минимальным разрешением metrika:read и сохрани его в ~/.config/hermes-seo-russia/yandex-metrica.json:

```json
{
  "access_token": "YOUR_YANDEX_OAUTH_TOKEN",
  "default_counter_id": "12345678"
}
```

Или задай переменную YANDEX_METRIKA_TOKEN. Для Linux/macOS: chmod 600 ~/.config/hermes-seo-russia/yandex-metrica.json.

Примеры:

```bash
$HOME/.hermes/seo-russia/scripts/hermes-seo run yandex_metrica.py counters
$HOME/.hermes/seo-russia/scripts/hermes-seo run yandex_metrica.py report --counter-id 12345678 --date1 30daysAgo --date2 yesterday --dimensions ym:s:searchEngine --metrics ym:s:visits,ym:s:users
```

## Яндекс.Вебмастер

Для API Вебмастера зарегистрируй приложение в Яндекс OAuth. Официальная инструкция указывает разрешения webmaster:hostinfo и webmaster:verify. Клиент использует GET для чтения ресурсов и один строго разрешённый read-only POST для query-analytics/list. Отдельный yandex_webmaster_export.py создаёт только задачу выгрузки и жёстко передаёт use_pro_tariff="false"; подтверждение сайта, переобход и изменение настроек не выполняются.

Сохрани токен в ~/.config/hermes-seo-russia/yandex-webmaster.json или задай YANDEX_WEBMASTER_TOKEN:

```json
{
  "access_token": "YOUR_YANDEX_OAUTH_TOKEN"
}
```

Команды:

```bash
$HOME/.hermes/seo-russia/scripts/hermes-seo run yandex_webmaster.py auth-check
$HOME/.hermes/seo-russia/scripts/hermes-seo run yandex_webmaster.py hosts
$HOME/.hermes/seo-russia/scripts/hermes-seo run yandex_webmaster.py summary --host-id '<host_id>'
$HOME/.hermes/seo-russia/scripts/hermes-seo run yandex_webmaster.py popular-queries --host-id '<host_id>' --order-by TOTAL_SHOWS --limit 500
```

API popular-queries возвращает до 500 популярных запросов за один вызов; период по умолчанию — последняя неделя. Для связи запросов и URL используй query-analytics за последние 14 дней:

```bash
$HOME/.hermes/seo-russia/scripts/hermes-seo run yandex_webmaster.py query-analytics --host-id '<host_id>' --direction both --region-id 1 --region-id 10174 --max-rows 500 > yandex-query-analytics.json
$HOME/.hermes/seo-russia/scripts/hermes-seo run russian_semantics.py cluster --input yandex-query-analytics.json --output keyword-clusters.json
$HOME/.hermes/seo-russia/scripts/hermes-seo run seo_page_mapping.py analyse --clusters keyword-clusters.json --analytics yandex-query-analytics.json --output page-mapping.json
```

Для проверки URL по конкретному запросу используй `--direction url --query "точный запрос"`. Стандартный endpoint возвращает наиболее популярный дополнительный индикатор (URL для запроса или запрос для URL), а не полный список всех результатов SERP. Поэтому несколько URL по одному запросу — кандидат на проверку каннибализации, но не окончательный диагноз. Региональные ID запускаются отдельными срезами. Вебмастер и Метрика измеряют разные сущности: показы/клики/позиции нельзя напрямую складывать с визитами/пользователями.

## Расширенная выгрузка Яндекс.Вебмастера без PRO

Для получения полной выборки связей «дата — URL — запрос — регион — клики — показы — позиция» используется отдельный клиент:

```bash
# Доступные даты и регионы
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster_export.py export-dates --host-id 'https:example.ru:443'
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster_export.py export-regions --host-id 'https:example.ru:443' --filter "Красноярск"

# Локальная оценка квоты (без обращения к API)
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster_export.py export-quota

# Создать задачу: один URL за один доступный день расходует одну единицу
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster_export.py export-submit --host-id 'https:example.ru:443' --path "/catalog/" --date "2026-12-01" --region-id 11309

# Проверить задачу и скачать готовый CSV в нормализованный JSON
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster_export.py export-status --host-id 'https:example.ru:443' --task-id '<TASK_UUID>'
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster_export.py export-download --host-id 'https:example.ru:443' --task-id '<TASK_UUID>' --output enhanced-export.json
```

**Защита тарифа:** параметр `use_pro_tariff` жёстко задан в коде как строка `"false"`; CLI не предоставляет переключателя PRO. Локальный журнал учитывает URL-дни, блокирует превышение базового лимита 100 единиц за московские сутки и сохраняет неопределённые отправки как зарезервированные. API сообщает фактический остаток после создания задачи. Локальный журнал не видит расход квоты в интерфейсе Яндекса или других приложениях; в таком случае сервер может отклонить задание, но платный режим не запрашивается. Ссылка на готовый CSV действует 24 часа. Одна выгрузка ограничена 100 URL-днями и 100 элементами суммарно в списках дат и путей. Если выгрузка по всем регионам содержит неизвестную или пустую метку региона, импорт останавливается, чтобы не смешивать региональные данные.

Нормализованный JSON совместим с `seo_page_mapping.py`:

```bash
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run seo_page_mapping.py analyse --clusters keyword-clusters.json --analytics enhanced-export.json --output page-mapping-enhanced.json
```

## Локальная русская морфология и группировка запросов

В состав проекта входит Hermes Russian Semantics Engine — локальный Python-модуль без внешних NLP API и дополнительных пакетов.

Проверка нормализации словоформ:

```bash
$HOME/.hermes/seo-russia/scripts/hermes-seo run russian_semantics.py normalize --text "купить автомобили в Москве"
```

Предварительная группировка CSV/JSON/TXT-списка:

```bash
$HOME/.hermes/seo-russia/scripts/hermes-seo run russian_semantics.py cluster --input webmaster-queries.csv --output keyword-clusters.json
```

Поддерживаются Snowball-style стемминг русских словоформ с проверенными условными окончаниями, смешанные RU/EN запросы, расширенная классификация интента с обработкой словоформ и устойчивых фраз, контекстные алиасы городов и регионов и IDF-взвешенное лексическое сходство. Для неоднозначных топонимов (например, Владимир и Орёл) требуется географический контекст. Экспорты Вебмастера с полем query_text и показателями в indicators можно передавать в JSON; сохраняются также период, тип устройства и порядок сортировки. CSV поддерживает запятую, точку с запятой и табуляцию.

Результат — предварительные кандидаты на группы, а не доказательство одинаковой поисковой выдачи. Стемы не являются словарными леммами. Частотность, сложность, позиции и SERP overlap не рассчитываются; если таких данных нет в источнике, они остаются неизвестными. Для окончательного решения о целевой странице используй реальные SERP URL или проверенные first-party данные.

## Принципы бесплатного ядра и безопасности

- Базовые обход, технический аудит, on-page-анализ, Schema.org, sitemap и локальная обработка данных работают без платного SERP API.
- Платные сервисы (DataForSEO, Ahrefs, SE Ranking, Firecrawl и другие) остаются необязательными и не вызываются без явной настройки и разрешения пользователя.
- Яндекс API подключаются только по OAuth-токену пользователя и в рамках доступных ему прав/квот.
- Токены не печатаются и не попадают в отчёты; HTTP-редиректы блокируются.
- Отчёт отделяет факты API, локальные измерения и экспертные гипотезы. Коммерческие факторы не объявляются гарантированными факторами ранжирования.

## Документация и статус

- [Архитектура и установка Hermes](docs/HERMES-SEO-RUSSIA.md)
- [Официальная документация API Яндекс.Вебмастера](https://yandex.ru/dev/webmaster/doc/ru/)
- [Официальная документация API Яндекс.Метрики](https://yandex.ru/dev/metrika/ru/)

Пока не пройдены автоматические тесты, реальные установки Hermes на Linux/macOS/Windows и полный регрессионный набор, проект остаётся экспериментальным.
