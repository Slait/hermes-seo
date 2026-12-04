---
name: seo-yandex
description: "Анализ SEO для Яндекса: Метрика, Вебмастер, региональность и коммерческие факторы"
version: "0.1.0"
author: "Hermes SEO Russia contributors"
license: MIT
metadata:
  version: "0.1.0"
  hermes:
    tags: [seo, marketing, yandex, metrika, webmaster, russian-search]
    category: marketing
---

## Hermes Agent runtime

- Linux/macOS runtime: `"${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run <script.py> [arguments]`
- Windows PowerShell: `& "$env:HERMES_HOME\seo-russia\scripts\hermes-seo.ps1" run <script.py> [arguments]`
- Supporting references remain in the source checkout under `skills/seo-yandex/`.
- Respond in Russian by default. This Skill uses Hermes-native tools.

## Проверенные пути runtime и особенности Windows / Git Bash

Этот Skill загружается из checkout репозитория. Каталог исходного checkout и активный профиль Hermes могут быть разными путями.

- Стандартный clone на Linux/macOS: `"${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run <script.py> [arguments]`.
- Если checkout размещён непосредственно в каталоге Hermes Skills: `"$HOME/.hermes/skills/seo-russia/scripts/hermes-seo" run <script.py> [arguments]`.
- Windows PowerShell, checkout в каталоге Hermes Skills:
  ```powershell
  $HermesHome = if ($env:HERMES_HOME) { $env:HERMES_HOME } else { Join-Path $HOME ".hermes" }
  & (Join-Path $HermesHome "skills\seo-russia\scripts\hermes-seo.ps1") run <script.py> [arguments]
  ```
- На проверенной установке Windows + Git Bash checkout находится в `~/.hermes/skills/seo-russia/`, а launcher — `"$HOME/.hermes/skills/seo-russia/scripts/hermes-seo"`. Путь `~/.hermes/seo-russia/` для этой установки неверен.
- В Git Bash переменная `HERMES_SEO_PROFILE_DIR` должна содержать абсолютный путь в нативном Windows-формате. MSYS-путь `/c/Users/...` runtime не принимает. Перед запуском команд в каждой новой сессии Git Bash выполни:
  ```bash
  export HERMES_SEO_PROFILE_DIR="$(cygpath -am "$HOME/.config/hermes-seo-russia")"
  ```
- Если первая команда сообщает `runtime is not ready`, один раз инициализируй runtime: `"$HOME/.hermes/skills/seo-russia/scripts/hermes-seo" setup --skip-browser`. Для API Яндекса Chromium не нужен.
- Установленная копия в `~/.hermes/skills/seo-russia/` может быть обычной копией файлов без каталога `.git`. В таком случае `git rev-parse HEAD` неприменим и не является проверкой версии. Проверяй фактический путь launcher, путь checkout, из которого runtime разрешает скрипты, содержимое файла и результат запуска.

### Какие команды требуют OAuth

| Команда | Нужен OAuth | Что делает |
|---|---:|---|
| `export-quota` | Нет | Читает только локальный журнал квоты; не вызывает API Яндекса. |
| `auth-check` | Нет | Проверяет только наличие непустого локального токена; не проверяет его действительность на стороне Яндекса. |
| `hosts`, `user` | Да | Читает пользователя и список подтверждённых сайтов через Webmaster API. |
| `export-dates`, `export-regions` | Да | Получает доступные даты и регионы через Webmaster API. |
| `export-submit`, `export-status`, `export-download` | Да | Создаёт, проверяет и скачивает задачу расширенной выгрузки. |

`export-quota` обрабатывается до загрузки OAuth-конфигурации. Поэтому команда должна успешно работать при пустом или отсутствующем `access_token`. Не делай вывод об устаревшей копии из ошибки OAuth на команде `hosts`: это отдельная команда `yandex_webmaster.py`, и ей действительно нужен токен. Если именно `export-quota` сообщает об OAuth, сохрани полный текст команды и ошибки и проверь путь запуска/фактически исполняемый файл; не проси пользователя вводить токен для локального чтения квоты.

Токен Webmaster читается из `YANDEX_WEBMASTER_TOKEN` или `~/.config/hermes-seo-russia/yandex-webmaster.json`. Пользователь самостоятельно регистрирует приложение Яндекс OAuth и выдаёт ему необходимые права (`webmaster:hostinfo` и, если требуется, `webmaster:verify`). Встроенного браузерного OAuth flow в этих скриптах нет.

Не проси пользователя отправлять токен в чат или передавать bearer token через URL браузерного redirect. Токен должен оставаться в локальной переменной окружения или конфигурационном файле; не коммить его и не включай в логи.

# SEO для Яндекса

Специализированный workflow для сайтов, ориентированных на российскую аудиторию и органический поиск Яндекса. По умолчанию отвечай на русском.

## Область работы

- Яндекс.Метрика: поисковый и органический трафик, визиты, пользователи, посадочные страницы, регионы, устройства, динамика.
- Яндекс.Вебмастер: индексирование, sitemap, исключённые страницы, ошибки обхода и поисковые запросы — только через доступный пользователю API, интерфейс или предоставленный экспорт.
- Региональное SEO: соответствие регионам обслуживания, контактные данные, локальные страницы, географическая релевантность.
- Коммерческие факторы: цены, ассортимент, условия оплаты и доставки, гарантии, контакты, доверие, удобство заказа. Не представляй их как гарантированные факторы ранжирования без проверяемого источника.
- Русская семантика: морфология, словоформы, синонимы, транзакционный и информационный интент, региональные формулировки.
- Технические требования: доступность роботу Яндекса, canonical, robots.txt, sitemap, редиректы, мобильная версия и скорость.

## Яндекс.Метрика: подключение

Нужен OAuth-токен с минимальным разрешением `metrika:read`. Для чтения статистики не запрашивай `metrika:write` и не выполняй операции изменения счётчика.

Сохраняй токен локально в JSON-файле:

`~/.config/hermes-seo-russia/yandex-metrica.json`

Формат:

```json
{
  "access_token": "YOUR_YANDEX_OAUTH_TOKEN",
  "default_counter_id": "12345678"
}
```

На Linux/macOS ограничь права файла: `chmod 600 ~/.config/hermes-seo-russia/yandex-metrica.json`.

Альтернатива — переменная окружения `YANDEX_METRIKA_TOKEN`. Никогда не выводи токен, не записывай его в отчёты и не передавай сторонним сервисам.

Официальная документация:
- OAuth и права: https://yandex.ru/dev/metrika/ru/intro/authorization
- API отчётов: https://yandex.ru/dev/metrika/ru/stat/
- Список счётчиков: https://yandex.com/dev/metrika/en/management/

## Команды

Проверка конфигурации:

```bash
"${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run yandex_metrica.py auth-check
```

Список доступных счётчиков:

```bash
"${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run yandex_metrica.py counters
```

Отчёт по поисковым системам за последние 30 дней:

```bash
"${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run yandex_metrica.py report --counter-id 12345678 --date1 30daysAgo --date2 yesterday --dimensions ym:s:searchEngine --metrics ym:s:visits,ym:s:users
```

Отчёт по посадочным страницам:

```bash
"${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run yandex_metrica.py report --counter-id 12345678 --date1 30daysAgo --date2 yesterday --dimensions ym:s:startURL --metrics ym:s:visits,ym:s:users,ym:s:bounceRate --limit 100
```

В Windows PowerShell используй `$HOME\.hermes\seo-russia\scripts\hermes-seo.ps1` (или каталог из `$env:HERMES_HOME`).

## Яндекс.Вебмастер: подключение и чтение данных

Для API Вебмастера пользователь должен зарегистрировать собственное приложение в Яндекс OAuth. В официальной инструкции указаны права `webmaster:hostinfo` и `webmaster:verify`; yandex_webmaster.py использует GET для чтения ресурсов и один строго разрешённый read-only POST для `query-analytics/list`. Отдельный yandex_webmaster_export.py создаёт только задачу выгрузки с жёстко заданным `use_pro_tariff="false"`. Подтверждение сайта, переобход и изменение настроек не выполняются. Токен по документации действует 6 месяцев.

Сохраняй токен локально в `~/.config/hermes-seo-russia/yandex-webmaster.json`:

```json
{
  "access_token": "YOUR_YANDEX_OAUTH_TOKEN"
}
```

Либо используй переменную окружения `YANDEX_WEBMASTER_TOKEN`. На Linux/macOS установи права `chmod 600 ~/.config/hermes-seo-russia/yandex-webmaster.json`. Не выводи токен и не добавляй его в отчёты.

Команды:

```bash
"${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run yandex_webmaster.py auth-check
"${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run yandex_webmaster.py user
"${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run yandex_webmaster.py hosts
"${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run yandex_webmaster.py summary --host-id '<host_id из команды hosts>'
"${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run yandex_webmaster.py popular-queries --host-id '<host_id>' --order-by TOTAL_SHOWS --limit 500
```

`popular-queries` по умолчанию использует последнюю неделю; API позволяет запросить не более 500 строк за вызов. Поддерживаются фильтры периода и типа устройства.

Для реальной связи поисковых запросов с URL используй read-only `query-analytics/list` (данные за последние 14 дней, до 500 строк на запрос, только HTTPS). По умолчанию `search_location=WEB_LOCATION` — органическая выдача. Регионы задавай отдельными срезами через `--region-id`; например, 1 — Москва и Московская область, 10174 — Санкт-Петербург и Ленинградская область.

```bash
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster.py query-analytics --host-id '<host_id>' --direction both --region-id 1 --region-id 10174 --max-rows 500 > yandex-query-analytics.json
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run yandex_webmaster.py query-analytics --host-id '<host_id>' --direction url --query "купить велосипед в Москве" --region-id 1 > query-pages.json
```

Если готового списка ключевых запросов ещё нет, получи предварительные кластеры прямо из выгрузки query-analytics:

```bash
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run russian_semantics.py cluster --input yandex-query-analytics.json --output keyword-clusters.json
```

Далее сопоставь результаты с кандидатными кластерами:

```bash
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run russian_semantics.py cluster --input yandex-query-analytics.json --output keyword-clusters.json
"$HOME/.hermes/seo-russia/scripts/hermes-seo" run seo_page_mapping.py analyse --clusters keyword-clusters.json --analytics yandex-query-analytics.json --output page-mapping.json
```

Mapper использует точное совпадение текста запроса после безопасной нормализации, связывает кластеры с наблюдаемыми URL и сравнивает явную географию запроса с ID региона Яндекса. Несколько URL по одному запросу — только кандидат на проверку каннибализации: это может быть легитимное разнообразие выдачи. Обязательно проверь SERP, canonical и соответствие интента. Обычный query-analytics endpoint возвращает наиболее популярный дополнительный индикатор, а не полный список всех URL выдачи. Если доступа нет или сайт не подтверждён, используй экспорт пользователя и явно обозначай отсутствие API-данных. Не смешивай данные Вебмастера с визитами Метрики.

Официальная документация:
- https://yandex.ru/dev/webmaster/doc/ru/tasks/how-to-get-oauth
- https://yandex.ru/dev/webmaster/doc/ru/reference/user
- https://yandex.ru/dev/webmaster/doc/ru/reference/hosts
- https://yandex.ru/dev/webmaster/doc/ru/reference/host-id-summary
- https://yandex.ru/dev/webmaster/doc/ru/reference/host-search-queries-popular
- https://yandex.ru/dev/webmaster/doc/ru/reference/host-query-analytics
- https://www.yandex.ru/dev/webmaster/doc/ru/reference/enhanced-export

## Расширенная выгрузка URL–запрос–регион без платного тарифа

Для подробной проверки конкурирующих страниц используй отдельный клиент `yandex_webmaster_export.py`. Он получает доступные даты и регионы, создаёт задачу, проверяет её статус и скачивает CSV в нормализованный JSON.

- Всегда сначала проверь `export-quota` и доступные даты.
- Задачи создаются только с `use_pro_tariff="false"`, это жёстко зафиксировано в коде; не добавляй обходной параметр для PRO.
- Один URL за один день расходует одну базовую единицу. Локальный журнал — оценка только расхода этой установки; он не видит другие клиенты и интерфейс Яндекса.
- Если API сообщает об исчерпанной квоте, остановись. Не переключайся на платный тариф и не повторяй запрос автоматически.
- Не запускай выгрузку без согласования с пользователем: базовая квота ограничена и может быть нужна другим задачам.
- Скачивай результат в течение 24 часов после готовности ссылки.
- Передавай нормализованный JSON в `seo_page_mapping.py analyse`; учитывай, что данные ограничены выбранными URL, датами и регионами. Если метку региона нельзя однозначно сопоставить с ID Яндекса, исправь выборку или справочник; не объединяй неизвестные регионы.

## Локальная русская морфология и семантика

Перед кластеризацией русскоязычных запросов используй локальный движок, а не внешний NLP API:

    "${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run russian_semantics.py normalize --text "купить автомобиль в Москве"
    "${HERMES_HOME:-$HOME/.hermes}/seo-russia/scripts/hermes-seo" run russian_semantics.py cluster --input webmaster-queries.csv --output yandex-keyword-clusters.json

Он поддерживает русскую нормализацию словоформ с условными окончаниями, классификацию интента с учётом словоформ и фраз, расширенные алиасы городов и регионов (неоднозначные названия требуют географического контекста) и консервативную предварительную группировку. JSON-ответ Вебмастера с полем query_text и CSV-экспорт с колонкой «Запрос» или Query принимаются напрямую. Вложенные indicators (показы, клики и средние позиции) сохраняются в исходных строках результата; период, тип устройства и сортировка сохраняются в source_metadata.

Не выдавай локальный stem за словарную лемму. Не объединяй разные города, коммерческий и информационный интенты без оснований. Частотность, позиции, CTR и SERP overlap нельзя вычислить из одной морфологии: используй реальные данные Вебмастера/Метрики или оставляй поле неизвестным. Никаких внешних или платных российских NLP/SERP API этот модуль не вызывает.

## Интерпретация данных

1. Отделяй переходы из Яндекса от совокупного органического трафика. Не считай весь канал organic трафиком Яндекса.
2. Учитывай задержку обработки и ограничения раскрытия чувствительных данных.
3. Сверяй динамику с сезонностью, изменениями сайта, рекламными кампаниями и периодами сравнения.
4. Не суммируй выборочные строки как общие итоги, если API помечает выборку или округлённые totals.
5. Сопоставляй данные Метрики с данными Вебмастера, но не смешивай разные определения кликов, визитов и пользователей.
6. При отсутствии доступа к API используй CSV/XLSX-экспорт пользователя и явно указывай источник.

## Безопасность и ограничения

- Все API-вызовы только HTTPS и только к официальному хосту `api-metrika.yandex.net`.
- Только read-only GET для обычных ресурсов и один allowlisted read-only POST для `query-analytics/list`; отдельный POST для создания enhanced-export task разрешён только в фиксированный endpoint и всегда с `use_pro_tariff="false"`. Другие POST-запросы запрещены.
- Не обходи OAuth, квоты, robots.txt, CAPTCHA или ограничения доступа.
- Не утверждай, что API Вебмастера доступен любому приложению без проверки условий и прав.
- Не обещай точные позиции по одному наблюдению; разделяй измеренные данные и гипотезы.

## Формат результата

- Источник и период данных.
- Счётчик и регион, если применимо.
- Измеренные показатели и ограничения выборки.
- Выводы по Яндексу отдельно от Google и других источников.
- Приоритетные рекомендации с доказательством, стоимостью внедрения и способом проверки.
