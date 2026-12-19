# EXTERNAL_SERVICES_AUDIT — внешние сервисы и приватность после этапа 4.2

Дата: 2026-12-19. Основание: решение D3 (телеметрия и внешние сервисы по умолчанию OFF) и D4 (Cloud/Boat).

## 1. Сводная таблица

| Сервис/канал | Назначение в upstream | Решение в Open_Ru_bot | Поведение по умолчанию | Как включить (явно) | Код |
|---|---|---|---|---|---|
| PostHog (аналитика страниц и десктопа) | продуктовая аналитика | отключено, opt-in | ничего не отправляется; события до согласия не ставятся в очередь | `config.json` `privacy.usageData: true`; локальная галочка в welcome/настройках; `OMB_TELEMETRY=1` не включает, а `OMB_TELEMETRY=0/false/off/no` и `DO_NOT_TRACK` принудительно выключают | `shared/privacy.ts`, `src/lib/usage-data.ts`, `electron/desktop-privacy.mjs`, `electron/desktop-prefs.mjs`, `src/lib/analytics.ts` |
| Ежедневный check-in | анонимная статистика запуска | отключено, opt-in | выключено | `privacy.dailyCheckin: true`; `OMB_DAILY_CHECKIN=0` принудительно выключает; `DO_NOT_TRACK` его не включает | `shared/privacy.ts`, `src/lib/usage-data.ts`, `server/daily-checkin.ts` |
| «Off the grid» | полный запрет сети о человеке | сохранён | выключен (opt-in); `OMB_OFF_THE_GRID=1` принудительно включает | `privacy.offTheGrid: true` | `shared/privacy.ts` |
| Отчёты разработчику (@devs), devs-report | отправка отзывов/данных на `cloud.openmausbot.com` | отключено в составе закрытого облака | не отправляется | `OMB_CLOUD_SERVICES=1` (явное включение закрытого облака, только для совместимости/исследований) | `electron/cloud-account.mjs`, `server/devs-report-send.ts` |
| Объявления/новости/спонсоры из upstream (`raw.githubusercontent.com/.../announcements`) | карточки объявлений и спонсоров | фид отключён по умолчанию; адрес строится от собственного репозитория | не запрашивается | `OMB_DISABLE_ANNOUNCEMENTS=0/false/off/no` | `server/announcements/remote-file.ts`, `shared/announcements.ts` |
| Спонсорские/рекламные блоки (ModelGo, Boat, AdPlug и пр.) | промо-карточки | отключено по умолчанию | не показываются | `features.promotions: true` (флаг функций) | `src/lib/feature-flags.ts`, `src/components/AppNotices.tsx` |
| Управляемый Composio-брокер (`mcp.mausbot.com`) | подключённые приложения в упакованном desktop | отключён по умолчанию (D3/D4) | адрес по умолчанию не используется и регистрация не выполняется без явного включения облачных сервисов | `OMB_CLOUD_SERVICES=1` (или явный `OMB_COMPOSIO_BROKER_URL`; `OMB_COMPOSIO_BROKER=off` запрещает) | `electron/managed-composio.mjs`, `electron/managed-composio.test.mjs` |
| Закрытый Open_Ru_bot/MausBot Cloud (аккаунт, подписка, Cloud-компьютеры, relay, welcome/прайс-ссылки) | облачные компьютеры и аккаунт upstream | отключено по умолчанию; компоненты не удалены | `cloudServicesEnabled()` = false; `request()` возвращает `{ status: 503, code: "cloud_disabled", opaque: true }`; восстановление сессии Cloud при старте не выполняется; ссылки ведут на собственный репозиторий | `OMB_CLOUD_SERVICES=1` (origin можно переопределить `OMB_CLOUD_ORIGIN` для фикстур) | `electron/cloud-account.mjs`, `electron/main.mjs`, `src/lib/app-links.ts`, `server/boat*.ts`, `shared/cloud-computer-recovery.ts` |
| Boat/удалённые компьютеры Cloud | провайдер облачных компьютеров | код оставлен (нужен для части агентских сценариев), но вызовы закрытого облака выключены гейтом выше; статус отображается фактически | не используется без явного включения Cloud | `OMB_CLOUD_SERVICES=1` + настройка провайдера | `server/boat.ts`, `server/boat-recovery.ts`, `electron/cloud-*.mjs` |
| Автообновления (electron-updater) | обновления с GitHub Releases upstream | собственный канал GitHub Releases; до первого проверенного релиза автообновления выключены | `startUpdater()` возвращает `{ status: "error", messageCode: "updates-off" }`; сеть не запрашивается | `OMB_AUTO_UPDATE=1` (после публикации проверенного релиза) | `electron/updater.mjs`, `electron-builder.yml#publish` |
| models.dev | каталог моделей/провайдеров | оставлен как необязательный источник каталога | используется только там, где нужен каталог; ошибки не блокируют работу | штатные настройки провайдеров; можно не использовать | `shared/`, `server/model-manifest/` |
| Пользовательские API и облачные ИИ-модели (OpenAI, Anthropic, DeepSeek, OpenRouter и др.) | модели, выбранные пользователем | не блокируются | запросы идут только по явной настройке пользователя | настройки провайдеров/ключей | `server/drivers/`, `src/components/` |
| MCP-коннекторы и ACP-движки | инструменты и агенты | не блокируются | только явно подключённые пользователем | настройки MCP/движков | `server/mcp-*.ts`, `server/drivers/acp/` |
| Telegram/почта и др. уведомления/каналы | пользовательские интеграции | сохранены | только при настройке пользователем | настройки каналов | `server/routes/`, `server/email/` |

## 2. Проверка поведения

- Изолированный сервер (фикстура `control-omb`) отработал сценарий `doctor → new-bot → send → wait → messages`; в журнале сервера (`D:\AI\tmp\openmausbot-verification-evidence\server-*.log`) не обнаружено обращений к PostHog, `cloud.openmausbot.com`, `raw.githubusercontent.com`, `announcements`, `daily check-in`, `devs-report`, `openmausbot.com`. В журнале только локальные адреса `http://127.0.0.1:*`.
- Модульные тесты:
  - `server/privacy.test.ts` — PASS (10 тестов; значения по умолчанию — оба выключены, принудительные env-переключатели работают);
  - `src/lib/analytics.test.ts`, `analytics.wire.test.ts`, `analytics.desktop-wire.test.ts` — PASS (выбор по умолчанию OFF, события до согласия не отправляются и не ставятся в очередь; после явного включения отправка идёт);
  - `electron/cloud-account.node-test.mjs` — PASS (в составе 101 теста: свежий старт остаётся локальным, сеть не используется без явного входа; `cloud_disabled` при выключенном Cloud);
  - `electron/updater.test.mjs` — 17 PASS (автообновление выключено без `OMB_AUTO_UPDATE=1`);
  - `server/announcements/*.test.ts` — PASS (фид отключён по умолчанию);
  - `src/components/AppNotices.test.ts`, `UpgradeCard.dom.test.ts`, `MissedRunsLine.dom.test.ts` — PASS (промо скрыты по умолчанию, показываются при `features.promotions: true`).

## 3. Остатки и замечания

- В технических документах `docs/` и `apps/docs/content` остались упоминания фактических upstream-хостов (`cloud.openmausbot.com`, `accounts.openmausbot.com`, `relay1.openmausbot.com`) в описаниях унаследованных функций и таблицах приватности; они не используются по умолчанию (см. гейты выше) и подлежат редакторской вычитке вместе с остальной документацией сайта.
- Управляемый Composio-брокер (`https://mcp.mausbot.com`) ранее включался по умолчанию в упакованной сборке; теперь адрес по умолчанию применяется только при явном `OMB_CLOUD_SERVICES=1`, а явный `OMB_COMPOSIO_BROKER_URL` по-прежнему главнее; тест `electron/managed-composio.test.mjs` (13) подтверждает.
- `server/boat*.ts`, `electron/cloud-*.mjs`, `src/lib/cloud-offer-popup.ts` и связанные компоненты оставлены в кодовой базе (не удалялись вслепую): они нужны для совместимости и части агентских сценариев; доступ к закрытому облаку перекрыт гейтом `cloudServicesEnabled()`, отключённые функции показывают фактический статус (ошибка 503 `cloud_disabled`).
- Каталог `models.dev` — единственный внешний каталожный источник, оставленный по решению D3; он необязателен.
- Подпись кода не приобреталась; автообновления не включаются до публикации первого проверенного релиза в собственном репозитории.
