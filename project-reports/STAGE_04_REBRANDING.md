# Этап №4.2 — ребрендинг «Open_Ru_bot» (Open_Ru_bot)

Дата: 2026-12-19. Ветка: `russian-edition`. Контрольная точка входа: `91d1772`.
Исполнитель: Qoder. `git push` не выполнялся. Этап №5 не начинался.

## 1. Решения владельца (D1–D6)

| Код | Решение | Статус реализации |
|---|---|---|
| D1 | Рабочее название «Open_Ru_bot» (Latin `Open_Ru_bot`, id `openrubot`); бренд централизован | ВЫПОЛНЕНО |
| D2 | Вариант C (гибрид): свой пользовательский бренд, сохранить `OMB_*`, API, MCP, ACP, форматы БД, CLI-совместимость; безопасная миграция данных | ВЫПОЛНЕНО (оговорки в разделе 7) |
| D3 | По умолчанию OFF: PostHog, аналитика upstream, daily check-in, реклама/спонсоры, закрытое облако | ВЫПОЛНЕНО |
| D4 | Отключить привязку к закрытым облачным сервисам upstream, не удаляя нужные для агентов компоненты | ВЫПОЛНЕНО (гейт включения) |
| D5 | Убрать «Skill Burger» → «Конструктор навыков» / Skill Builder | ВЫПОЛНЕНО |
| D6 | Свой канал GitHub Releases, автообновления отключены до первого проверенного релиза, без сертификатов подписи и без сокрытия этого | ВЫПОЛНЕНО |

## 2. Централизация бренда

- `shared/brand.json` — единственный источник: `name: "Open_Ru_bot"`, `latinName: "Open_Ru_bot"`, `id: "openrubot"`, `appId: "com.openrubot.app"`, `desktopName: "com.openrubot.app.desktop"`, `protocol: "openrubot"`, `legacyProtocols: ["openmausbot"]`, `dataDir: ".openrubot"`, `legacyDataDirs: [".openmausbot", ".opengrokbot"]`, `userDataDir: "Open_Ru_bot"`, `legacyUserDataDirs: ["OpenMausBot"]`, `repository` и `updateChannel` на `pavelvladimirovich258614-sys/Open_Ru_bot`.
- Обёртки: `shared/brand.ts` (TS, типизированный `BrandIdentity`, `BRAND_REPOSITORY_URL`), `electron/brand.mjs` (чтение JSON из `shared/brand.json`; файл добавлен в `electron-builder.yml#files`).
- `src/lib/brand.ts`: `DEFAULT_BRAND.name`, `PRODUCT_NAME` из `BRAND`. `server/brand.ts`: `DEFAULT_BRAND`/`PRODUCT_NAME` из `BRAND`, механизм `brand.json` для белого лейбла сохранён.
- Замена бренда в новом продукте: изменить `shared/brand.json` (и при необходимости перегенерировать иконки/строки локалей). См. `BRAND_GUIDELINES.md`.

## 3. Идентичность, упаковка, интерфейс

- `package.json`: `name: openrubot`, `author: Pavel Novopoltsev`, `homepage`/`repository` → свой репозиторий, `desktopName: com.openrubot.app.desktop`; версия 0.1.206 сохранена; внутренние имена workspace-пакетов (`@openmausbot/*`) не менялись.
- `electron-builder.yml`: `appId com.openrubot.app`, `productName Open_Ru_bot`, артефакты `Open_Ru_bot-${version}-${arch}.${ext}`, NSIS/dmg/deb/rpm-имена, `protocols: [openrubot, openmausbot]`, `files: shared/brand.json`, лицензии `Open_Ru_bot-LICENSE.txt`/`Open_Ru_bot-NOTICE.txt`, `publish` → собственный репозиторий.
- `index.html`: `lang="ru"`, `<title>Open_Ru_bot</title>`, `apple-mobile-web-app-title: Open_Ru_bot`, иконка `/app-icon.svg`.
- `public/manifest.webmanifest`: `name: Open_Ru_bot`, `short_name: Open_Ru_bot`, `lang: ru`.
- `packages/phone-protocol/src/default-bot.ts`: имя бота по умолчанию `Open_Ru_bot`.
- Electron: `electron/main.mjs` — протокол `openrubot://` регистрируется вместе с legacy `openmausbot://`, оба нормализуются к внутреннему каноническому `openmausbot://` (`canonicalDeepLink`); tray tooltip и уведомления macOS (`com.openrubot.app`); один экземпляр.
- Web: ссылки приложения (`src/lib/app-links.ts`) указывают на собственный репозиторий/GitHub Issues; URL документации — на собственный репозиторий.
- Локали: бренд заменён во всех 19 пакетах (`Open_Ru_bot`/«Open_Ru_bot»), «Skill Burger» → «Конструктор навыков» / Skill Builder; `source-hashes.json` пересчитан; `vocabulary.test.ts` обновлён.

## 4. Собственный визуальный стиль (иконки, логотип, установщик)

- Новый знак: светящаяся сфера (cyan → blue → violet) с орбитальным кольцом, спутником и меридианами на глубоком тёмно-синем тайле; исходный курсор-маскот SupaMaus не используется.
- Пересозданы: `build/icon.svg` (сетка macOS 824×824 в 1024), `build/icon-1024.png`, `build/icon.iconset/*` (12 файлов, 16…1024), `build/icon.ico` (7 размеров: 16, 24, 32, 48, 64, 128, 256), `build/icon.icns`, `public/app-icon.svg` (полный тайл rx=224), `public/app-icon-192.png`, `public/app-icon-512.png`, `public/apple-touch-icon.png` (180).
- `build/dmg/background.svg`: поле перекрашено в брендированный индиго (`#6971C0` → `#6169B6`, относительная яркость ~0.186 → 0.16, сохранено условие читаемости Finder); перерендерены `build/background.png` и `@2x.png`.
- Маскот: удалены растровые картинки унаследованного маскота `src/assets/mausbot-steel/cursor-*.webp`; шейдер-финиш остаётся программным (папка для собственных изображений `src/assets/avatar-steel/`). Тело аватара по умолчанию изменено с унаследованного `cursor` на нейтральный `circle` (`DEFAULT_MASCOT_BODY` в `packages/phone-protocol/src/mascot-bodies.ts`, генератор `scripts/gen-mascot-bodies.ts`, все UI-фолбэки, `ready-bots.ts`, `phone-activity.ts`). Старые данные с `cursor` продолжают отображаться (совместимость), тело `cursor` остаётся в каталоге как унаследованное.

## 5. Безопасная миграция пользовательских данных

### Сервер (`~/.openmausbot` → `~/.openrubot`)

- `server/data-dir.ts`: каталог по умолчанию `join(home, BRAND.dataDir)`; защита тестов сохранена.
- `server/data-dir-migration.ts` (новый) + `server/data-dir-migration.test.ts` (6 тестов):
  - `migrateDataDir({ target, legacyDirs, now, copy })` — копирует первый непустой унаследованный каталог (`.openmausbot`, затем `.opengrokbot`) в `target`, предварительно собирая копию в `${target}.migrating` и переименовывая её только после полного успеха;
  - исходный каталог не перемещается и не изменяется; существующий непустой `target` никогда не перезаписывается (`already-in-use`);
  - в копию пишется `brand-migration.json`: `{ from, to, at, mode: "copy", sourceKept: true }`;
  - при ошибке копирования временный каталог удаляется, `target` не создаётся; возвращается `reason: "failed"` с текстом ошибки;
  - `rollbackDataDir({ target })` удаляет каталог только при наличии маркера миграции (`no-migration` иначе); исходные данные остаются читаемыми; альтернативный откат — `OMB_DATA_DIR` со старым каталогом.
- `server/config.ts#ensureDirs()`: миграция выполняется только если `OMB_DATA_DIR` не задан; результат пишется в stderr (`data: copied ...`, `data: could not copy ...`).
- `server/cli.ts`, `server/config-cli.ts`: справка и умолчания — `~/.openrubot`.

### Electron userData (`OpenMausBot` → `Open_Ru_bot`)

- `electron/userdata-migration.mjs`: копирование с сохранением исходного каталога, маркер `brand-migration.json`, `rollbackUserDataDir`. `electron/boot.mjs`: `app.setName(BRAND.name)`, миграция и `app.setPath("userData", join(appData, BRAND.userDataDir))` до инициализации кеша.
- `electron/userdata-migration.node-test.mjs` — 5 тестов (после исправления имён каталогов в фикстуре: legacy `OpenMausBot` → `Open_Ru_bot`).

### Companion (сопряжённые устройства)

- `companion/src/state.ts` и `electron/companion-settings.mjs`: новый каталог `~/.openrubot-companion`; если его ещё нет, а `~/.openmausbot-companion` существует — используется старый (совместимость без переноса и потери сопряжённых устройств); `OMB_COMPANION_DIR` имеет приоритет. Тест добавлен (`companion-settings.node-test.mjs`, 13 тестов).

## 6. Приватность, внешние сервисы, обновления

- `shared/privacy.ts`: отсутствие значения = выключено (opt-in: `config.json` `privacy.usageData === true`, `privacy.dailyCheckin === true`); принудительное выключение `OMB_TELEMETRY=0/...`, `DO_NOT_TRACK`, `OMB_DAILY_CHECKIN=0`, `OMB_OFF_THE_GRID=1`.
- `src/lib/usage-data.ts`: локальный выбор по умолчанию OFF; `settleAnalyticsChoice()` сохраняет выбор «выкл», если человек не поставил галочку; события до согласия не ставятся в очередь.
- `electron/desktop-privacy.mjs`, `electron/desktop-prefs.mjs`: аналитика десктопа только при явном `true`.
- `src/lib/feature-flags.ts`: промо/спонсоры только при `features.promotions === true`.
- `server/announcements/remote-file.ts`: фид объявлений upstream отключён по умолчанию; `shared/announcements.ts` строит адрес от `BRAND.repository`.
- `electron/cloud-account.mjs`: закрытые облачные сервисы отключены по умолчанию (`OMB_CLOUD_SERVICES=1` — явное включение; при отключении `request()` возвращает `{ status: 503, code: "cloud_disabled" }`); `OMB_CLOUD_ORIGIN` для фикстур; восстановление сессии Cloud при старте не выполняется.
- `electron/updater.mjs`: `startUpdater` без `OMB_AUTO_UPDATE=1` возвращает `{ status: "error", messageCode: "updates-off" }`; `electron-builder.yml#publish` указывает на собственный репозиторий (канал GitHub Releases). Подпись кода не приобреталась; отсутствие подписи должно показываться пользователю (см. README).
- `models.dev` оставлен как опциональный источник каталога моделей; пользовательские API/MCP/облачные модели не блокируются.

Подробная таблица — в `EXTERNAL_SERVICES_AUDIT.md`.

## 7. Документация и лицензия

- `README.md` переписан на русский под «Open_Ru_bot» (статус, запуск, приватность, миграция данных, лицензия).
- В `NOTICE` добавлено уведомление об изменениях и copyright Pavel Novopoltsev (Apache 2.0 §4b) без удаления исходных атрибуций.
- `LICENSE`, `LICENSING.md`, `third_party/` сохранены; `LICENSE` не изменялся.
- В `docs/` и `apps/docs/` (215 файлов .md/.mdx) заменены бренд-токены `OpenMausBot`/`MausBot` → `Open_Ru_bot`, путь `~/.openmausbot` → `~/.openrubot`, `~/.openmausbot-companion` → `~/.openrubot-companion`; битые ссылки `milind-soni/Open_Ru_bot` исправлены на собственный репозиторий.
- **Оговорка:** документационный сайт `apps/docs` унаследован от upstream и после массовой замены бренда ещё требует редакторской вычитки (описания отключённых облачных функций, скриншоты, ссылки на upstream-хостинги). README и отчёты этапа актуальны; полная переработка сайта документации — отдельная задача (см. раздел 8).

## 8. Известные остатки и ограничения

1. **Документация upstream:** сайт `apps/docs` и часть `docs/*.md` описывают унаследованные облачные/платные функции, которые в этой редакции отключены по умолчанию; массовая замена бренда выполнена, смысловая вычитка — нет.
2. **Аватар `cursor`:** унаследованное тело `cursor` осталось в каталоге и доступно для совместимости со старыми данными; по умолчанию новые боты и приветствие используют нейтральный `circle`, растровые изображения унаследованного маскота удалены.
3. **Внутренние идентификаторы:** исполняемый файл/CLI `openmausbot`, `/api/health.app = "openmausbot"`, заголовки `x-openmausbot-*`, пути протокола `~/.openmausbot` как legacy, имена компонентов `MausBotWelcome`/`MausBotCustomize`, workspace-пакеты `@openmausbot/*`, строки серверного баннера `openmausbot server on ...` — сохранены осознанно для совместимости API/CLI и тестов (пользовательский бренд — в интерфейсе, метаданных, локалях, установщике, иконках).
4. **Подпись кода:** сертификат не приобретался; установщики без подписи — это должно быть явно указано пользователю (README).
5. **Визуальный GUI-прогон Electron** — BLOCKED (нет дисплея в среде); smoke выполнен для сервера и веб-сборки. Установщик Windows (этап №10) не пересобирался.
6. **Тест `server/cli.test.ts`**: 2 падения среды на Windows (`EPERM` при удалении временного каталога `omb-muse-models-*` на диске D в `server/drivers/muse-code.ts:349`) — не связано с ребрендингом; `server/cli-pairing` тест PASS.
7. `build/background*.png` не меняют цвет текста Finder; проверка контраста — по `build/dmg/README.md`.
8. **Архитектурные требования** (3 варианта развёртывания, провайдеры, универсальное подключение моделей, агентские движки, принципы) зафиксированы только в `PROJECT_ROADMAP.md` и `ARCHITECTURE_MAP.md` (раздел «Архитектурные требования Open_Ru_bot»); интеграции не реализовывались.

## 9. Коммиты этапа 4.2

| Коммит | Содержание |
|---|---|
| `50c35b8` | brand: central Open_Ru_bot identity (metadata, Electron, PWA, userData migration) and locale brand replacement |
| `5d04df2` | privacy: telemetry, announcements, promotions and upstream cloud off by default (opt-in); own repo URLs |
| `184d881` | updates: own GitHub releases feed and automatic updates off until first verified release |
| `eae8a07` | ru: rename the Skill Burger feature to Skill Builder / Конструктор навыков |
| `440cde6` | data: move the default data folder to ~/.openrubot with a safe copy migration and rollback |
| `aa54987` | data: companion store uses the branded folder with legacy fallback |
| `fccecf2` | brand: CLI pairing copy names the Open_Ru_bot app |
| `d6b0b72` | brand: own Open_Ru_bot sphere-and-orbit icon set for app, installer and PWA (включая удаление `src/assets/mausbot-steel/*`) |
| `feea8cf` | brand: default bot avatar is the neutral circle; drop the inherited cursor mascot pictures |
| (этот коммит) | docs(stage 4): rebranding report, brand guidelines, external services audit, test results, README/NOTICE/architecture requirements |

## 10. Результаты проверок

Кратко: `i18n:check` PASS; тесты локализации/бренда/миграции/приватности PASS; mascot-тесты PASS; `lint` 0/0; `typecheck` PASS; `build` PASS; `build:server` PASS; `check:electron` PASS (629 модулей); smoke-фикстура PASS; фикстура создания/миграции данных PASS; нежелательных сетевых обращений в логе изолированного сервера не обнаружено. Подробности — в `BRAND_TEST_RESULTS.md`.
