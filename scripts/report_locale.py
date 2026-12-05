"""Russian localization helpers for generated SEO reports.

The report schema and API payloads remain language-neutral. This module localizes
only human-facing labels in rendered HTML/PDF/XLSX artifacts.
"""
from __future__ import annotations

import html as _html
import re
from datetime import datetime
from typing import Any


_TRANSLATIONS = {
    # Report names and cover copy
    "Powered by Google APIs": "Работает на базе API Google",
    "Score (0-100)": "Оценка (0–100)",
    "Score": "Оценка",
    "Status": "Статус",
    "Audit": "Аудит",
    "Core Web Vitals Trends": "Динамика Core Web Vitals",
    " (25-week)": " (за 25 недель)",
    "impressions during this period.": "показов за этот период.",
    "appeared in": "появился в",
    " performance optimization(s)": " улучшений производительности",
    "Review and improve content depth for underperforming pages": "Проверьте и улучшите глубину контента на страницах с низкой эффективностью",
    "Platform": "Платформа",
    "On-page metadata, headings, links, schema, and technical checks collected during the audit.": "Метаданные страниц, заголовки, ссылки, микроразметка и технические проверки, собранные во время аудита.",
    "Warning:": "Предупреждение:",
    "Validation skipped (--skip-validation); metrics and fix-kit files were not verified by validate_audit_data.py.": "Проверка пропущена (--skip-validation); показатели и файлы набора исправлений не проверялись модулем validate_audit_data.py.",
    "Many keywords surface as '(not provided)' due to browser and Matomo privacy anonymization. High anonymized_share_pct is normal.": "Многие поисковые запросы скрываются и отображаются как «(not provided)» из-за ограничений браузеров и механизмов анонимизации Matomo. Высокая доля anonymized_share_pct — обычное явление.",
    "Prioritized action items based on the data collected. Items are ranked by expected impact on search visibility and user experience.": "Список приоритетных задач, сформированный на основе собранных данных. Задачи ранжированы по ожидаемому влиянию на видимость сайта в поиске и удобство пользователей.",
    "Improve Lighthouse Performance Score": "Повысить оценку производительности Lighthouse",
    "Current score is ": "Текущая оценка — ",
    "/100. Focus on reducing Largest Contentful Paint ": "/100. Сосредоточьтесь на сокращении времени отрисовки крупнейшего контента ",
    "and Total Blocking Time. Defer non-critical JavaScript and optimize images.": "и общего времени блокировки. Отложите загрузку некритичного JavaScript и оптимизируйте изображения.",
    "Fix SEO Issue: ": "Исправить SEO-проблему: ",
    "This Lighthouse SEO check is failing. Address it to ensure proper crawling ": "Эта SEO-проверка Lighthouse не пройдена. Исправьте проблему, чтобы обеспечить корректное сканирование ",
    "and indexing by search engines.": "и индексацию поисковыми системами.",
    "These pages are not appearing in Google's index. Review coverage state, ": "Эти страницы отсутствуют в индексе Google. Проверьте состояние покрытия, ",
    "fix crawl errors, and request re-indexing via Search Console.": "устраните ошибки сканирования и запросите повторную индексацию через Search Console.",
    "Address: ": "Исправить: ",
    "Review and optimize this audit.": "Проверьте и оптимизируйте этот пункт аудита.",
    "Potential savings of ~": "Потенциальная экономия — около ",
    "ms. Implement this to improve page load speed.": " мс. Внедрите это улучшение, чтобы ускорить загрузку страницы.",
    "These queries rank at positions 4-10 with high impressions. ": "Эти запросы находятся на позициях 4–10 и имеют много показов. ",
    "Improve on-page SEO and content depth to push them into top 3.": "Улучшите внутреннюю SEO-оптимизацию и расширьте контент, чтобы вывести их в топ-3.",
    " Accessibility Issue(s)": " проблем доступности",
    "Accessibility improvements benefit SEO (Lighthouse score) and user experience. ": "Улучшение доступности положительно влияет на SEO (оценку Lighthouse) и удобство пользователей. ",
    "Address failing accessibility audits.": "Исправьте ошибки, выявленные при проверке доступности.",
    "Improve Accessibility Score": "Повысить оценку доступности",
    "Current score: ": "Текущая оценка: ",
    ". Run a detailed accessibility audit ": ". Проведите подробный аудит доступности ",
    "and address any violations.": "и устраните обнаруженные нарушения.",
    "Address Best Practices Issues": "Устранить проблемы с лучшими практиками",
    "Review browser console for errors, ": "Проверьте консоль браузера на наличие ошибок, ",
    "update deprecated APIs, and ensure HTTPS for all resources.": "обновите устаревшие API и убедитесь, что все ресурсы загружаются по HTTPS.",
    "Fix Immediately": "Исправить немедленно",
    "Fix Within 1 Week": "Исправить в течение недели",
    "Fix Within 1 Month": "Исправить в течение месяца",
    "Upstream data sources returned errors (": "Источники данных вернули ошибки (",
    "). Resolve these collection failures and re-run the report before treating ": "). Устраните ошибки сбора данных и повторно сформируйте отчёт, прежде чем считать ",
    "the site as issue-free.": "сайт не имеющим проблем.",
    "No measurable SEO metrics were present in the input payload, so automated recommendations could not be evaluated.": "Во входных данных нет измеримых SEO-показателей, поэтому автоматические рекомендации сформировать не удалось.",
    "Continue monitoring Core Web Vitals and search performance regularly.": "Продолжайте регулярно отслеживать Core Web Vitals и эффективность сайта в поиске.",
    "Review and fix Best Practices issues": "Проверьте и устраните проблемы с лучшими практиками",
    "Failed / Warning Audits": "Не пройденные проверки / предупреждения",
    " Error:": " Ошибка:",
    "Tested Queries": "Проверенных запросов",
    "Check current Google Search rich-result eligibility for non-retired ": "Проверьте актуальную поддержку расширенных результатов Google Search для типов, не выведенных из эксплуатации: ",
    "Data unavailable:": "Данные недоступны:",
    "High Impact / Low Effort": "Высокий эффект / низкие трудозатраты",
    "High Impact / High Effort": "Высокий эффект / высокие трудозатраты",
    "Low Impact / Low Effort": "Низкий эффект / низкие трудозатраты",
    "Low Impact / High Effort": "Низкий эффект / высокие трудозатраты",
    "Low Effort": "Низкие трудозатраты",
    "High Effort": "Высокие трудозатраты",
    "Implementation Effort": "Трудоёмкость внедрения",
    " Failed / Warning Audits (": " Не пройденные проверки / предупреждения (",
    "Google Search Console Error:": "Ошибка Google Search Console:",
    "URL Inspection API Error:": "Ошибка URL Inspection API:",
    "Key Metrics": "Ключевые показатели",
    "Query Position Analysis": "Анализ позиций запросов",
    "Figure ": "Рисунок ",
    "URL indexation status distribution from Google URL Inspection API.": "распределение статусов индексации URL по данным URL Inspection API.",
    " of inspected URLs are indexed by Google.": " из проверенных URL находятся в индексе Google.",
    " of inspected URLs are indexed.": " из проверенных URL находятся в индексе.",
    "Rich Results Detected": "Обнаруженные расширенные результаты",
    " Recommendations": " Рекомендации",
    " Non-Indexed URL(s)": " неиндексируемыми URL",
    " non-indexed URL(s)": " неиндексируемыми URL",
    "not indexed": "не проиндексированы",
    "Target Keywords": "Целевые запросы",
    "Source: ": "Источник: ",
    "Data Source:": "Источник данных:",
    "30-Day Recheck Target:": "Цель повторной проверки через 30 дней:",
    "URL / Handle": "URL / идентификатор",
    "Verdict:": "Вывод:",
    "Per-URL index status, coverage state, crawl info": "Статус индексации, состояние покрытия и сведения о сканировании для каждого URL",
    "Report generated by ": "Отчёт сформирован модулем ",
    " (Google SEO Intelligence Skill), ": " (навык Google SEO Intelligence), ",
    "URL(s)": "URL",
    "Unknown": "Неизвестно",
    "AI Crawler / Policy": "ИИ-краулер / политика доступа",
    "All Categories": "Все категории",
    "All": "Все",
    "Report Workbench Controls": "Управление интерактивным отчётом",
    "Scope, Sources & Data Limitations": "Объём аудита, источники и ограничения данных",
    "Data Source": "Источник данных",
    "Status / Coverage": "Статус / охват",
    "Verified Profiles & Directories": "Проверенные профили и каталоги",
    "Visual Proof & Above-the-Fold Captures": "Визуальные подтверждения и скриншоты первого экрана",
    "Unavailable Data Sources:": "Недоступные источники данных:",
    "Site Crawl & HTML Analysis": "Сканирование сайта и анализ HTML",
    "Audited URL:": "Проверяемый URL:",
    "Pages Crawled:": "Просканировано страниц:",
    "HTML Pages:": "HTML-страниц:",
    "Sitemap URLs:": "URL в файлах Sitemap:",
    "Scope:": "Область аудита:",
    "Lighthouse lab diagnostics and 28-day field Core Web Vitals where available.": "Лабораторная диагностика Lighthouse и полевые данные Core Web Vitals за 28 дней, если доступны.",
    "Search Analytics query performance data (2-3 day reporting lag).": "Данные об эффективности поисковых запросов Search Analytics (задержка публикации — 2–3 дня).",
    "Per-URL Google index coverage and crawl state.": "Покрытие индекса Google и состояние сканирования для каждого URL.",
    "Filter findings by severity": "Фильтр проблем по критичности",
    "Filter by category": "Фильтр по категории",
    "Search findings": "Поиск проблем",
    "Search findings...": "Поиск проблем...",
    " fixes checked": " исправлений отмечено",
    "Alternate Names:": "Альтернативные названия:",
    "Answered on Site": "Есть ответ на сайте",
    "Appeared": "Появился",
    "Assistant": "Ассистент",
    "Audit Source": "Источник аудита",
    "Brand / Topic Appeared in Results": "Бренд / тема найдены в результатах",
    "Cadence:": "Периодичность:",
    "Canonical Name:": "Каноническое название:",
    "Change": "Изменение",
    "Check / Metric": "Проверка / показатель",
    "Cited Sources": "Цитируемые источники",
    "Cluster": "Кластер",
    "Competitors Compared:": "Сравниваемые конкуренты:",
    "Conflicting Claim": "Противоречащее утверждение",
    "Copy Remaining as Markdown": "Скопировать оставшееся в Markdown",
    "CrUX Field Data:": "Полевые данные CrUX:",
    "CrUX History Error:": "Ошибка истории CrUX:",
    "Current Ranking": "Текущая позиция",
    "Dark / Light": "Тёмная / светлая тема",
    "Data Limitations & Caveats": "Ограничения данных и примечания",
    "Description": "Описание",
    "Details": "Подробности",
    "Difficulty": "Сложность",
    "Direction": "Направление",
    "Earliest Avg": "Самое раннее среднее",
    "Estimated Savings": "Ожидаемая экономия",
    "Expected Impact": "Ожидаемый эффект",
    "Fact / Attribute": "Факт / атрибут",
    "Factual Errors": "Фактические ошибки",
    "Figure": "Рисунок",
    "GSC data warning:": "Предупреждение по данным GSC:",
    "Good %": "Хорошие показатели, %",
    "Index Rate:": "Доля индексации:",
    "Intent / Stage": "Намерение / этап",
    "Issue": "Проблема",
    "Keyword": "Ключевой запрос",
    "Latest Avg": "Последнее среднее",
    "Lighthouse lab audit": "Лабораторный аудит Lighthouse",
    "Metric": "Метрика",
    "No additional details recorded.": "Дополнительные сведения не указаны.",
    "No data available": "Данные недоступны",
    "schema blocks": "блоков структурированных данных",
    "H2s": "заголовков H2",
    "Canonical tag has been removed. Google will guess the canonical, often incorrectly.": "Тег canonical удалён. Google определит канонический URL самостоятельно, и часто ошибочно.",
    "A 'noindex' directive has been added. The page will be dropped from search results within days.": "Добавлена директива 'noindex'. В ближайшие дни страница выпадет из результатов поиска.",
    "H1 heading has been removed. Primary topic signal for search engines is gone.": "Заголовок H1 удалён. Поисковые системы потеряли основной сигнал о тематике страницы.",
    "All Open Graph tags have been removed. Social sharing will show generic previews.": "Все теги Open Graph удалены. При публикации в социальных сетях будут показываться стандартные превью.",
    "Schema/JSON-LD content has been modified. Validate with /seo schema.": "Содержимое Schema/JSON-LD изменено. Проверьте разметку с помощью команды /seo schema.",
    "New structured data added. Validate with /seo schema.": "Добавлена новая структурированная разметка. Проверьте её с помощью команды /seo schema.",
    "Page content has changed (HTML body hash differs from baseline).": "Содержимое страницы изменилось: контрольная сумма HTML отличается от базовой версии.",
    "All JSON-LD structured data has been removed. Validate schema types individually before assuming rich-result impact.": "Вся структурированная разметка JSON-LD удалена. Проверьте каждый тип отдельно, прежде чем делать вывод о потере расширенных результатов.",
    " types; FAQPage, HowTo, and Dataset should not be treated as ": " типов; FAQPage, HowTo и Dataset не следует считать причиной ",
    "Google Search rich-result loss.": "потери расширенных результатов Google Search.",
    "Check current Google Search rich-result eligibility before assuming rich-result impact.": "Проверьте актуальную поддержку расширенных результатов Google Search, прежде чем делать вывод об их потере.",
    " are retired or unsupported for Google Search rich results. Keep only if useful outside rich results.": " выведены из эксплуатации или не поддерживаются для расширенных результатов Google Search. Оставляйте их только в том случае, если они полезны вне расширенных результатов.",
    "Structured data removed for": "Удалена структурированная разметка типов",
    "Removed JSON-LD types": "Удалены типы JSON-LD",
    "schema block(s)": "блоков структурированных данных",
    "Schema presence unchanged.": "Наличие структурированной разметки не изменилось.",
    "Canonical URL changed from '": "Канонический URL изменён с '",
    "'. Verify this is intentional.": "'. Проверьте, что это сделано намеренно.",
    "Canonical URL unchanged.": "Канонический URL не изменился.",
    "Canonical tag presence unchanged.": "Наличие тега canonical не изменилось.",
    "Robots directives unchanged regarding noindex.": "Директивы robots, связанные с noindex, не изменились.",
    "H1 presence unchanged.": "Наличие H1 не изменилось.",
    "H1 comparison skipped (one side empty).": "Сравнение H1 пропущено: одно из значений пустое.",
    "H1 changed significantly (similarity: ": "Текст H1 существенно изменился (сходство: ",
    "). Verify keyword targeting is preserved.": "). Убедитесь, что целевые запросы сохранены.",
    "H1 text is similar enough (similarity: ": "Текст H1 достаточно похож (сходство: ",
    "Title tag has been removed. Google will auto-generate one, often poorly.": "Тег title удалён. Google создаст его автоматически, часто неудачно.",
    "Title tag presence unchanged.": "Наличие тега title не изменилось.",
    "Page now returns HTTP ": "Страница теперь возвращает HTTP ",
    " (was ": " (ранее ",
    "). Rankings will drop within days.": "). Позиции могут снизиться в ближайшие дни.",
    "Status code: ": "Код ответа: ",
    "Title tag text has changed. Monitor CTR in Search Console over 2 weeks.": "Текст title изменился. Отслеживайте CTR в Search Console в течение двух недель.",
    "Title text unchanged.": "Текст title не изменился.",
    "Meta description has changed. Verify it includes target keywords and CTA.": "Метаописание изменилось. Проверьте наличие целевых запросов и призыва к действию.",
    "Meta description has been removed. Restore it if the removal was unintentional.": "Метаописание удалено. Восстановите его, если удаление не было намеренным.",
    "Meta description unchanged.": "Метаописание не изменилось.",
    "CWV comparison skipped (data unavailable).": "Сравнение CWV пропущено: данные недоступны.",
    "CWV field comparison skipped (field data unavailable).": "Сравнение полевых данных CWV пропущено: данные недоступны.",
    "CWV field comparison skipped (no matching URL/origin scope).": "Сравнение полевых данных CWV пропущено: не совпадает область URL или домена.",
    "CWV regressions detected:": "Обнаружено ухудшение CWV:",
    "Performance score comparison skipped.": "Сравнение оценки производительности пропущено.",
    "Performance score unavailable.": "Оценка производительности недоступна.",
    "Performance score dropped ": "Оценка производительности снизилась на ",
    " points (": " пунктов (",
    "). Run full PageSpeed analysis.": "). Запустите полный анализ PageSpeed.",
    "Performance score: ": "Оценка производительности: ",
    " (change: ": " (изменение: ",
    "OG tags presence unchanged.": "Наличие тегов Open Graph не изменилось.",
    "Schema content hash unchanged.": "Контрольная сумма структурированных данных не изменилась.",
    "No new schema added.": "Новые блоки структурированных данных не добавлены.",
    "H2 heading structure changed (": "Структура заголовков H2 изменилась (",
    " headings).": " заголовков).",
    "H2 structure unchanged.": "Структура H2 не изменилась.",
    "Page content hash unchanged.": "Контрольная сумма содержимого страницы не изменилась.",
    "No baseline found for ": "Не найдена базовая версия для ",
    "Database error:": "Ошибка базы данных:",
    "Could not save comparison:": "Не удалось сохранить сравнение:",
    "No significant CWV regressions.": "Значимого ухудшения CWV не обнаружено.",
    "No baseline found for": "Не найдена базовая версия для",
    "Not measured": "Не измерено",
    "Notes": "Примечания",
    "On-Site Claim": "Утверждение на сайте",
    "Opportunity": "Возможность",
    "Optimization Opportunities": "Возможности оптимизации",
    "Own Domain Directly Cited": "Домен сайта указан в источниках напрямую",
    "Poor %": "Плохие показатели, %",
    "Print / Save PDF": "Печать / сохранить PDF",
    "Question": "Вопрос",
    "Quick Wins:": "Быстрые улучшения:",
    "Rating": "Оценка",
    "Real-time": "В реальном времени",
    "Recommended Action": "Рекомендуемое действие",
    "Report Scope": "Область отчёта",
    "Result": "Результат",
    "Rich Result Type": "Тип расширенного результата",
    "Score Snapshot": "Сводная оценка",
    "Selection Method:": "Метод выбора:",
    "Severity": "Критичность",
    "Site Crawl & HTML Analysis": "Сканирование сайта и анализ HTML",
    "Site-wide totals are unavailable.": "Общие показатели сайта недоступны.",
    "Snippet Unavailable:": "Фрагмент недоступен:",
    "Source": "Источник",
    "Source / Action": "Источник / действие",
    "Status / Coverage": "Статус / покрытие",
    "Target (80)": "Цель (80)",
    "Target Recheck Date:": "Дата повторной проверки:",
    "Target URL / Format": "Целевой URL / формат",
    "Threshold": "Порог",
    "Total URLs inspected:": "Всего проверено URL:",
    "Update Frequency": "Частота обновления",
    "Used": "Используется",
    "Value": "Значение",
    "Verification Method": "Метод проверки",
    "Verified Profiles & Directories": "Проверенные профили и каталоги",
    "Weekly": "Еженедельно",
    "Weight": "Вес",
    "Weighted Pts": "Взвешенные баллы",
    "2-3 day lag": "Задержка 2–3 дня",
    "25-week p75 trend data per metric": "Динамика p75 за 25 недель по каждой метрике",
    "28-day rolling field data from real Chrome users": "Полевые данные реальных пользователей Chrome за скользящий период 28 дней",
    "Daily ~04:00 UTC": "Ежедневно примерно в 04:00 UTC",
    "PageSpeed Insights / CrUX": "PageSpeed Insights / CrUX",
    "Per-URL Google index coverage and crawl state.": "Покрытие индекса Google и состояние сканирования для каждого URL.",
    "Search Analytics query performance data (2-3 day reporting lag).": "Данные Search Analytics о запросах (задержка публикации 2–3 дня).",
    "Lighthouse lab diagnostics and 28-day field Core Web Vitals where available.": "Лабораторная диагностика Lighthouse и полевые данные Core Web Vitals за 28 дней, если доступны.",
    "Implementation Roadmap": "План внедрения",
    "SEO Audit Issues": "Проблемы SEO-аудита",
    "Accessibility Issues": "Проблемы доступности",
    " accessibility issue(s)": " проблем(ы) доступности",
    "Maintain current performance levels and monitor trends": "Поддерживайте текущую производительность и отслеживайте динамику",
    "Fix failing Lighthouse SEO checks": "Исправьте непройденные SEO-проверки Lighthouse",
    "Optimize Largest Contentful Paint and Total Blocking Time": "Оптимизируйте отрисовку крупнейшего контента и общее время блокировки",
    " quick-win queries for top-3 rankings": " быстрых запросов для выхода в топ-3",
    "Set up ongoing monitoring and reporting cadence": "Настройте регулярный мониторинг и подготовку отчётов",
    "Implementation-ready snippets for engineers and CMS editors. Review all placeholders and verify against production configuration before deploying.": "Готовые к внедрению фрагменты для разработчиков и редакторов CMS. Перед публикацией проверьте все заполнители и сопоставьте настройки с рабочей конфигурацией.",
    "Verified above-the-fold page captures rendered during the audit for desktop and mobile visual inspection.": "Проверенные скриншоты первого экрана, полученные во время аудита для визуальной проверки на компьютерах и мобильных устройствах.",
    "Verify all monitoring dashboards are active": "Убедитесь, что все панели мониторинга работают",
    "Week 1: Quick Wins": "Неделя 1: быстрые улучшения",
    "Week 4: Content & Search Optimization": "Неделя 4: контент и поисковая оптимизация",
    "Weeks 2 to 3: Performance & Indexation": "Недели 2–3: производительность и индексация",
    "Real-time (2,000/day)": "В реальном времени (2 000 в день)",
    "Google Search Analytics Report": "Отчёт по поисковой аналитике Google",
    "Unknown URL": "Неизвестный URL",
    "SEO Audit Report": "Отчёт SEO-аудита",
    "Google SEO Report": "Отчёт Google SEO",
    "Full SEO & AI Search Audit": "Полный SEO-аудит и аудит видимости в ИИ-поиске",
    "Google SEO Intelligence Report": "Аналитический отчёт Google SEO",
    "Comprehensive SEO Audit & Remediation Plan": "Комплексный SEO-аудит и план исправлений",
    "Comprehensive Google SEO Analysis": "Комплексный анализ Google SEO",
    "Core Web Vitals Audit": "Аудит Core Web Vitals",
    "Performance & User Experience Analysis": "Анализ производительности и пользовательского опыта",
    "Search Console Performance": "Эффективность Search Console",
    "Indexation Status Report": "Отчёт о статусе индексации",
    "URL Index Coverage Analysis": "Анализ покрытия URL в индексе",
    "Full Audit": "Полный аудит",
    "People Also Ask & Question Queries": "Блок «Люди также спрашивают» и поисковые вопросы",
    "Competitor Comparison Snapshot": "Сравнение с конкурентами",
    "Content Gap Matrix": "Матрица пробелов в контенте",
    "AI Search & Agentic Readiness": "Готовность к ИИ-поиску и ИИ-агентам",
    "Live Assistant Visibility Snapshot": "Срез реальной видимости в ИИ-ассистентах",
    "Point-in-Time Snapshot Disclaimer": "Оговорка о разовом срезе данных",
    "Off-Site Entity & Fact Consistency": "Согласованность сущностей и фактов на внешних площадках",
    "Backlinks & Authority": "Обратные ссылки и авторитетность",
    "Search Experience Optimization (SXO)": "Оптимизация поискового опыта (SXO)",
    "Review Required:": "Требуется проверка:",
    "OAuth credentials not configured": "Учётные данные OAuth не настроены",
    "robots.txt AI Crawler Policy": "Политика ИИ-краулеров в robots.txt",
    "Aligned": "Согласовано",
    "Exact": "Точное совпадение",
    "Direct FAQ paragraph": "Прямой абзац с ответом на частый вопрос",
    "Executive Summary": "Краткое резюме",
    "Executive Takeaway": "Главный вывод",
    "Category Score Breakdown": "Разбивка оценок по категориям",
    "Weighted Overall": "Итоговая взвешенная оценка",
    "Strong Foundation": "Сильная основа",
    "Category Score Radar Chart": "Радарная диаграмма оценок по категориям",
    "Keyword Opportunity & Intent Mix": "Возможности по запросам и поисковые намерения",
    "On-Site Question Coverage": "Охват вопросов на сайте",
    "Visibility vs. Domain Citation Gap": "Разрыв между видимостью и цитированием домена",
    "On-Page": "Внутренняя оптимизация",
    "Schema": "Микроразметка",
    "AI Search": "ИИ-поиск",
    "Target URL": "Целевой URL",
    "Source Type": "Тип источника",
    "Effort": "Трудоёмкость",
    "Recommendation": "Рекомендация",
    "Table of Contents": "Содержание",
    "Prepared for": "Подготовлено для",
    "Pages Crawled": "Просканировано страниц",
    "HTML Pages": "HTML-страниц",
    "Sitemap URLs": "URL в sitemap",
    "High / Critical": "Высокий / критический",
    "Keyword Targets": "Целевые запросы",
    "Fix Kit Files": "Файлы набора исправлений",
    "Queries to Re-Run": "Запросы для повторной проверки",
    "Total Impressions": "Всего показов",
    "Top organic SERP overlap across": "Пересечение органической выдачи по",
    "commercial queries": "коммерческим запросам",
    "Dimension": "Параметр",
    "Your Site": "Ваш сайт",
    "Winner": "Лидер",
    "Domain Cited": "Домен процитирован",
    "Structured Data Depth": "Глубина структурированных данных",
    "Score Breakdown": "Разбивка оценок",
    "Findings": "Проблемы",
    "PAA & Questions": "Вопросы пользователей",
    "Data Sources": "Источники данных",
    "Recheck Schedule": "Повторная проверка",
    "Recheck": "Повторная проверка",
    "largest_contentful_paint": "Отрисовка крупнейшего контента",
    "interaction_to_next_paint": "Взаимодействие до следующей отрисовки",
    "cumulative_layout_shift": "Совокупное смещение макета",
    "first_contentful_paint": "Отрисовка первого контента",
    "experimental_time_to_first_byte": "Время до первого байта",
    "SEO Health Score": "Оценка SEO-здоровья",
    "Lighthouse Performance Score": "Оценка производительности Lighthouse",
    "Lighthouse Performance": "Производительность Lighthouse",
    "Lighthouse SEO": "SEO-оценка Lighthouse",
    "Clicks in Returned Rows": "Клики в полученных строках",
    "Impressions in Returned Rows": "Показы в полученных строках",
    "Total Clicks": "Всего кликов",
    "Indexed URLs": "Проиндексированные URL",
    "Key Metrics & Critical Issues": "Ключевые показатели и критические проблемы",
    "Key Metrics & Quick Wins": "Ключевые показатели и быстрые улучшения",
    "Key Metrics, Critical Issues & Quick Wins": "Ключевые показатели, критические проблемы и быстрые улучшения",
    "Core Web Vitals & Performance": "Core Web Vitals и производительность",
    "Lighthouse Scores": "Оценки Lighthouse",
    "Lab Metrics": "Лабораторные показатели",
    "CrUX Field Data": "Полевые данные CrUX",
    "Failed Audits & SEO Checks": "Непройденные проверки аудита и SEO",
    "Recommendations": "Рекомендации",
    "Prioritized Action Items": "Приоритетные задачи",
    "Data Sources & Methodology": "Источники данных и методология",
    "Index Coverage Overview": "Обзор покрытия индекса",
    "Per-URL Results": "Результаты по URL",
    "Indexation Status": "Статус индексации",
    "Audit Categories": "Категории аудита",
    "What Works": "Что работает хорошо",
    "Findings by Severity": "Проблемы по уровню критичности",
    "Visual Proof & Above-the-Fold Captures": "Визуальные материалы и скриншоты первого экрана",
    "Desktop & Mobile Visual Gallery": "Галерея для компьютеров и мобильных устройств",
    "Lighthouse Scores & Lab Metrics": "Оценки Lighthouse и лабораторные показатели",
    "CrUX Field Data & Trends": "Полевые данные и динамика CrUX",
    "Failed Audits & Opportunities": "Непройденные проверки и возможности улучшения",
    "Top Queries by Impressions": "Популярные запросы по показам",
    "Query Detail Table": "Таблица поисковых запросов",
    "Position Analysis & Quick Wins": "Анализ позиций и быстрые улучшения",
    "Keyword Opportunities": "Возможности запросов",
    "Clustered Keyword Priorities": "Приоритеты сгруппированных запросов",
    "Question Coverage Matrix": "Матрица охвата вопросов",
    "Competitive Snapshot & Content Gaps": "Сравнение с конкурентами и пробелы в контенте",
    "AI Search, Visibility & Entity Integrity": "ИИ-поиск, видимость и целостность сущностей",
    "Supplementary Findings": "Дополнительные результаты",
    "Ready-to-Paste Fix Kit": "Набор готовых исправлений",
    "Implementation Snippets": "Фрагменты для внедрения",
    "Action Plan": "План действий",
    "Phased Roadmap": "План по этапам",
    "30-Day Recheck Schedule": "План повторной проверки через 30 дней",
    "Verification Milestones": "Контрольные точки проверки",
    "Scope, Sources & Data Limitations": "Объём проверки, источники и ограничения данных",
    "Effort vs. Impact Prioritization Quadrant": "Матрица приоритетов «Трудозатраты / Эффект»",
    "Copy Snippet": "Скопировать фрагмент",
    "Half day": "Полдня",
    "15 min": "15 мин.",
    "Week 1": "Неделя 1",
    "Decision": "Принятие решения",
    "Depth gap": "Недостаток глубины",
    "Findings Severity Distribution": "Распределение проблем по критичности",
    "Findings Severity Distribution across all audited categories.": "Распределение проблем по уровню критичности во всех проверенных категориях.",
    "Data Collection Warnings:": "Предупреждения при сборе данных:",
    "Critical Issues Found:": "Обнаружены критические проблемы:",
    "Key Findings & Priority Issues:": "Ключевые выводы и приоритетные проблемы:",
    "No critical issues detected.": "Критических проблем не обнаружено.",
    "Validation Skipped:": "Проверка пропущена:",
    "Validation Skipped": "Проверка пропущена",
    "Recommendation:": "Рекомендация:",
    "Affected URLs:": "Затронутые URL:",
    "Effort:": "Трудоёмкость:",
    "Mark resolved": "Отметить как исправленное",
    "No matching findings for the active filter.": "Нет результатов, соответствующих выбранному фильтру.",
    "Total:": "Всего:",
    "Score:": "Оценка:",
    "Before:": "До:",
    "After:": "После:",
    "Quick Wins": "Быстрые улучшения",
    "Strategic Bets": "Стратегические инициативы",
    "Fill-Ins": "Дополнительные улучшения",
    "Low Priority": "Низкий приоритет",
    "Opportunity Priority": "Приоритет возможностей",
    "Search Intent Mix": "Распределение поисковых намерений",
    "Search Intent": "Поисковое намерение",
    "Priority Distribution": "Распределение по приоритетам",
    "Generated by": "Сформировано",
    "Report generated by": "Отчёт сформирован",
    "Prepared by": "Подготовил",
    "Generated": "Дата формирования",
    "Domain": "Домен",
    "Report Type": "Тип отчёта",
    "Prepared By": "Подготовил",
    "Client": "Клиент",
    "Business Type": "Тип бизнеса",
    "Category": "Категория",
    "Clicks": "Клики",
    "Impressions": "Показы",
    "CTR": "CTR",
    "Position": "Позиция",
    "Query": "Запрос",
    "URL": "URL",
    "Verdict": "Вердикт",
    "Coverage State": "Состояние покрытия",
    "Indexing State": "Состояние индексации",
    "Crawled As": "Тип сканирования",
    "Last Crawl": "Последнее сканирование",
    "Phase": "Этап",
    "Timeframe": "Срок",
    "Action Item": "Задача",
    "Priority": "Приоритет",
    "Owner / Effort": "Ответственный / трудоёмкость",
    "Competitors": "Конкуренты",
    "Content Gaps": "Пробелы в контенте",
    "AI Visibility & Entity": "Видимость ИИ и сущности",
    "Fix Kit": "Набор исправлений",
    "Limitations": "Ограничения",
    "Queries": "Запросы",
    "Pages": "Страницы",
    "Indexation": "Индексация",
    "Summary": "Сводка",
    "Data Source": "Источник данных",
    "Unavailable": "Недоступно",
    "Limitation": "Ограничение",
    "Source / Area": "Источник / область",
    "Status / Detail": "Статус / подробности",
    "Type": "Тип",
    "Check / Query": "Проверка / запрос",
    "Baseline": "Исходное значение",
    "Target": "Цель",
    "Method / Assistant": "Метод / ассистент",
    "Due": "Срок",
    "Topic / Gap": "Тема / пробел",
    "Intent": "Намерение",
    "Funnel Stage": "Этап воронки",
    "Competitor Coverage": "Покрытие у конкурентов",
    "Site Status / Gap Type": "Статус сайта / тип пробела",
    "Recommended Content": "Рекомендуемый контент",
    "Why It Matters": "Почему это важно",
    "AI Readiness": "Готовность к ИИ-поиску",
    "AI Readiness Score": "Оценка готовности к ИИ-поиску",
    "Citability Score": "Оценка цитируемости",
    "Agentic Browsing": "Навигация ИИ-агентов",
    "AI Check": "Проверка ИИ",
    "AI Crawler": "ИИ-краулер",
    "Assistant Visibility": "Видимость в ИИ-ассистентах",
    "Entity": "Сущность",
    "Entity Profile": "Профиль сущности",
    "Fact Contradiction": "Противоречие в фактах",
    "Canonical Name": "Каноническое название",
    "URL / Cited Sources": "URL / цитируемые источники",
    "Notes / Errors": "Примечания / ошибки",
    "Title": "Название",
    "Target / File": "Цель / файл",
    "Type / Format": "Тип / формат",
    "Impact": "Эффект",
    "Has Placeholders": "Есть незаполненные поля",
    "Unconfirmed Facts": "Неподтверждённые факты",
    "Top-Level Review Required": "Требуется итоговая проверка",
    "Needs Improvement": "Требует улучшения",
    "Pass": "Пройдено",
    "Fail": "Не пройдено",
    "ERROR": "ОШИБКА",
    "CRITICAL": "КРИТИЧЕСКИЙ",
    "HIGH": "ВЫСОКИЙ",
    "MEDIUM": "СРЕДНИЙ",
    "LOW": "НИЗКИЙ",
    "INFO": "ИНФОРМАЦИЯ",
    "N/A": "Н/Д",
    "SEO": "SEO",
    "Seo": "SEO",
    "Technical SEO": "Техническое SEO",
    "Content Quality": "Качество контента",
    "On-Page SEO": "Внутренняя SEO-оптимизация",
    "Schema / Structured Data": "Микроразметка / структурированные данные",
    "Performance (CWV)": "Производительность (CWV)",
    "AI Search Readiness": "Готовность к поиску с ИИ",
    "Images": "Изображения",
    "Technical": "Техническая часть",
    "Content": "Контент",
    "Performance": "Производительность",
    "Accessibility": "Доступность",
    "Best Practices": "Лучшие практики",
    "Largest Contentful Paint": "Отрисовка крупнейшего контента",
    "Interaction to Next Paint": "Взаимодействие до следующей отрисовки",
    "Cumulative Layout Shift": "Совокупное смещение макета",
    "First Contentful Paint": "Отрисовка первого контента",
    "Time to First Byte": "Время до первого байта",
    "% of page loads": "% загрузок страниц",
    "Count": "Количество",
    "Indexed": "В индексе",
    "Not Indexed": "Не в индексе",
    "Neutral": "Нейтрально",
    "Error": "Ошибка",
    "URLs": "URL",
    "clicks": "кликов",
    "Critical Issues": "Критические проблемы",
    "Organic Traffic": "Органический трафик",
    "Search Engines": "Поисковые системы",
    "Direct Entry": "Прямые переходы",
    "Direkte Zugriffe": "Прямые переходы",
    "Suchmaschinen": "Поисковые системы",
    "Soziale Netzwerke": "Социальные сети",
    "Kampagnen": "Кампании",
    "Deutschland": "Германия",
    "United States": "США",
    "desktop": "Компьютер",
    "mobile": "Мобильное устройство",
    "tablet": "Планшет",
    "Germany": "Германия",
    "France": "Франция",
    "Canada": "Канада",
    "Australia": "Австралия",
    "India": "Индия",
    "Japan": "Япония",
    "Ukraine": "Украина",
    "Kazakhstan": "Казахстан",
    "Belarus": "Беларусь",
    "Poland": "Польша",
    "Brazil": "Бразилия",
    "United Kingdom": "Великобритания",
    "Russia": "Россия",
    "Websites": "Сайты",
    "Social Networks": "Социальные сети",
    "Campaigns": "Кампании",
    "Internal": "Внутренние переходы",
    "Desktop": "Компьютер",
    "Smartphone": "Смартфон",
    "Tablet": "Планшет",
    "Search Analytics": "Поисковая аналитика",
    "Index Coverage": "Покрытие индекса",
    "Methodology": "Методология",
    "Confidential": "Конфиденциально",
}

_WORD_TRANSLATIONS = {
    "Yes": "Да",
    "No": "Нет",
    "of": "из",
    "Page": "Страница",
    "Present": "Присутствует",
    "Missing": "Отсутствует",
    "Good": "Хорошо",
    "Poor": "Плохо",
    "Critical": "Критический",
    "High": "Высокий",
    "Medium": "Средний",
    "Low": "Низкий",
    "Info": "Информация",
    "WARNING": "ПРЕДУПРЕЖДЕНИЕ",
}

_RU_MONTHS = (
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
)


def format_report_date(value: Any, language: str = "ru") -> str:
    """Format an ISO date or datetime for a human-facing report."""
    if isinstance(value, datetime):
        parsed = value
    else:
        raw = str(value or "").strip()
        if not raw:
            return ""
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            parsed = None
            for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%B %d, %Y", "%b %d, %Y"):
                try:
                    parsed = datetime.strptime(raw[:19], fmt)
                    break
                except ValueError:
                    continue
            if parsed is None:
                return raw

    if language.lower().split("-")[0] == "ru":
        return f"{parsed.day} {_RU_MONTHS[parsed.month - 1]} {parsed.year} г."
    return parsed.strftime("%B %d, %Y")


def translate_text(value: Any, language: str = "ru") -> Any:
    """Translate known report labels while leaving non-string values untouched."""
    if not isinstance(value, str) or language.lower().split("-")[0] != "ru":
        return value

    def issue_word(count: int) -> str:
        last_two = count % 100
        last = count % 10
        if last == 1 and last_two != 11:
            return "проблему"
        if 2 <= last <= 4 and not 12 <= last_two <= 14:
            return "проблемы"
        return "проблем"

    accessibility_match = re.fullmatch(
        r"(Fix|Address)\s+(\d+)\s+Accessibility Issue\(s\)",
        value.strip(),
        re.IGNORECASE,
    )
    if accessibility_match:
        action = "Устранить" if accessibility_match.group(1).lower() == "fix" else "Устраните"
        count = int(accessibility_match.group(2))
        return f"{action} {count} {issue_word(count)} доступности"

    def counted_noun(count: int, one: str, few: str, many: str) -> str:
        last_two = count % 100
        last = count % 10
        if last == 1 and last_two != 11:
            return one
        if 2 <= last <= 4 and not 12 <= last_two <= 14:
            return few
        return many

    resolve_match = re.fullmatch(
        r"Resolve\s+([\d.,]+)\s+Non-Indexed URL\(s\)",
        value.strip(),
        re.IGNORECASE,
    )
    if resolve_match:
        raw_count = resolve_match.group(1)
        return f"Устранить проблемы с {raw_count} неиндексируемыми URL"

    optimize_match = re.fullmatch(
        r"Optimize\s+(\d+)\s+Quick-Win Queries",
        value.strip(),
        re.IGNORECASE,
    )
    if optimize_match:
        count = int(optimize_match.group(1))
        noun = counted_noun(count, "запрос", "запроса", "запросов")
        return f"Оптимизировать {count} перспективных {noun}"

    roadmap_optimize_match = re.fullmatch(
        r"Optimize\s+(\d+)\s+quick-win queries for top-3 rankings",
        value.strip(),
        re.IGNORECASE,
    )
    if roadmap_optimize_match:
        count = int(roadmap_optimize_match.group(1))
        noun = counted_noun(count, "запрос", "запроса", "запросов")
        return f"Оптимизировать {count} перспективных {noun} для выхода в топ-3"

    implement_match = re.fullmatch(
        r"Implement\s+(\d+)\s+performance optimization\(s\)",
        value.strip(),
        re.IGNORECASE,
    )
    if implement_match:
        count = int(implement_match.group(1))
        noun = counted_noun(count, "улучшение", "улучшения", "улучшений")
        return f"Внедрить {count} {noun} производительности"

    translated = value
    for source, target in sorted(_TRANSLATIONS.items(), key=lambda item: len(item[0]), reverse=True):
        if source.isalpha():
            # Single-word labels are translated only as complete text nodes;
            # do not alter compounds or arbitrary quoted page copy.
            leading = translated[: len(translated) - len(translated.lstrip())]
            trailing = translated[len(translated.rstrip()):]
            if translated.strip() == source:
                translated = leading + target + trailing
        else:
            translated = translated.replace(source, target)

    # Translate standalone status labels only. Replacing common words inside
    # arbitrary page copy or verbatim source text creates broken mixed-language
    # sentences (for example, "High-impact" -> "Высокий-impact").
    leading = translated[: len(translated) - len(translated.lstrip())]
    trailing = translated[len(translated.rstrip()):]
    label = translated.strip()
    if label in _WORD_TRANSLATIONS:
        translated = leading + _WORD_TRANSLATIONS[label] + trailing
    else:
        page_counter = re.fullmatch(r"Page\s+(\d+)\s+of\s+(\d+)", label, re.IGNORECASE)
        if page_counter:
            translated = (
                leading + f"Страница {page_counter.group(1)} из {page_counter.group(2)}" + trailing
            )
    return translated


_PROTECTED_HTML_BLOCK = re.compile(
    r"(<script\b[^>]*>.*?</script\s*>|<style\b[^>]*>.*?</style\s*>|"
    r"<pre\b[^>]*>.*?</pre\s*>|<code\b[^>]*>.*?</code\s*>|"
    r"<textarea\b[^>]*>.*?</textarea\s*>|"
    r"<blockquote\b[^>]*>.*?</blockquote\s*>|<q\b[^>]*>.*?</q\s*>)",
    re.IGNORECASE | re.DOTALL,
)


def translate_report_html(document: str, language: str = "ru") -> str:
    """Localize visible HTML text and accessible labels without touching JS/CSS/code."""
    if language.lower().split("-")[0] != "ru":
        return document

    effort_values = {"Low": "Низкая", "Medium": "Средняя", "High": "Высокая"}
    effort_pattern = re.compile(
        r"((?:<[^>]+>\s*)?(?:Effort|Трудоёмкость):\s*(?:</[^>]+>\s*)?)(Low|Medium|High)(?:\s*\(([^)]*)\))?",
        re.IGNORECASE,
    )

    def translate_fragment(fragment: str) -> str:
        # Only localize renderer-owned fragments; protected blockquotes and
        # code remain verbatim, including any English labels they contain.
        def replace_effort(match: re.Match) -> str:
            label = effort_values.get(match.group(2).title(), match.group(2))
            detail = match.group(3)
            if detail:
                detail = re.sub(r"\bhrs?\b", "ч", detail, flags=re.IGNORECASE)
                detail = re.sub(r"\bmins?\b", "мин", detail, flags=re.IGNORECASE)
                detail = re.sub(r"(?<=\d)\s*-\s*(?=\d)", "–", detail)
                return f"{match.group(1)}{label} ({detail})"
            return match.group(1) + label

        fragment = effort_pattern.sub(replace_effort, fragment)

        def replace_text(match: re.Match) -> str:
            raw = match.group(1)
            decoded = _html.unescape(raw)
            return _html.escape(translate_text(decoded, language), quote=False)

        fragment = re.sub(r"(?<=>)([^<]+)(?=<)", replace_text, fragment)
        for attribute in ("aria-label", "alt", "title", "placeholder", "data-default-label", "data-title", "data-category-label"):
            pattern = re.compile(rf"(\b{attribute}\s*=\s*)(['\"])(.*?)\2", re.IGNORECASE | re.DOTALL)

            def replace_attribute(match: re.Match) -> str:
                return match.group(1) + match.group(2) + _html.escape(
                    translate_text(_html.unescape(match.group(3)), language), quote=True
                ) + match.group(2)

            fragment = pattern.sub(replace_attribute, fragment)
        return fragment

    parts = _PROTECTED_HTML_BLOCK.split(document)
    localized = "".join(
        part if _PROTECTED_HTML_BLOCK.fullmatch(part or "") else translate_fragment(part)
        for part in parts
    )
    localized = re.sub(
        r'(<html\b[^>]*\blang\s*=\s*)(["\']).*?\2',
        r'\1"ru"',
        localized,
        count=1,
        flags=re.IGNORECASE,
    )
    return localized


def translate_workbook(workbook: Any, language: str = "ru") -> Any:
    """Translate workbook sheet names and text cells; preserve formulas and numbers."""
    if language.lower().split("-")[0] != "ru":
        return workbook

    for worksheet in workbook.worksheets:
        title = str(translate_text(worksheet.title, language))[:31]
        worksheet.title = title
        effort_columns = set()
        for header_row in worksheet.iter_rows(min_row=1, max_row=min(worksheet.max_row, 10)):
            for header_cell in header_row:
                if isinstance(header_cell.value, str) and re.search(
                    r"\bEffort\b|Трудоёмкость", header_cell.value, re.IGNORECASE
                ):
                    effort_columns.add(header_cell.column)

        for row in worksheet.iter_rows():
            for cell in row:
                if not isinstance(cell.value, str) or cell.data_type == "f":
                    continue
                # Preserve machine identifiers such as largest_contentful_paint.
                if re.fullmatch(r"[a-z][a-z0-9_]*", cell.value):
                    continue
                if cell.column in effort_columns:
                    effort_labels = {"Low": "Низкая", "Medium": "Средняя", "High": "Высокая"}
                    for source, target in effort_labels.items():
                        cell.value = re.sub(
                            rf"(?<![A-Za-z0-9_]){source}(?![A-Za-z0-9_])",
                            target,
                            cell.value,
                        )
                    cell.value = re.sub(r"\bhrs?\b", "ч", cell.value, flags=re.IGNORECASE)
                    cell.value = re.sub(r"\bmins?\b", "мин", cell.value, flags=re.IGNORECASE)
                    cell.value = re.sub(r"(?<=\d)\s*-\s*(?=\d)", "–", cell.value)
                cell.value = translate_text(cell.value, language)
    return workbook
