# Этап №4 — аудит бренда и план ребрендинга OpenMausBot-RU

Дата: 2026-12-19. Ветка `russian-edition`. Контрольный коммит на входе: `933b6b3`; коммит остатков русификации: `f3cb071`.
Статус: **АУДИТ ЗАВЕРШЁН, ПЛАН ПОДГОТОВЛЕН**. Название приложения и бренд **не изменялись** — ожидается согласование владельца.

## 1. Резюме и правовая рамка

- Код — Apache 2.0; `LICENSE`, `NOTICE`, `third_party/` сохранены без изменений (этап №3). `enterprise/` удалён, редакция — OSS (`/api/edition` → `oss`).
- Товарные знаки **OpenMausBot**, **MausBot** и маскот принадлежат Supamaus Software Private Limited (см. `LICENSING.md`, раздел Trademarks; Apache 2.0 §6 не даёт прав на товарные знаки). Для публикации продукта нужны **собственное имя, иконки и маскот**.
- White-label через `brand.json` (`server/brand.ts`) в OSS-редакции **не работает**: файл применяется только с entitlement `whitelabel`, которого без `enterprise/` нет. Значит, собственный бренд должен быть задан **в коде по умолчанию** (`src/lib/brand.ts`, `server/brand.ts`), а не через `brand.json`.
- Этапы 1–3 завершены; после проведённого аудита добавлена только локализация остатков UI-копирайта (раздел 4), без изменения названий и идентификаторов.

## 2. Инвентарь точек бренда (что обнаружено)

### 2.1. Название продукта в коде и UI
| Где | Значение | Файл |
|---|---|---|
| Имя проекта (бренд по умолчанию) | `OpenMausBot` | `src/lib/brand.ts` (`DEFAULT_BRAND`), `server/brand.ts` (`DEFAULT_BRAND`, `brandSchema`) |
| Имя продукта для пользователя | `MausBot` (`PRODUCT_NAME`; через `productName()` в UI) | `src/lib/brand.ts`, `server/brand.ts` |
| `APP_NAME` для ссылок/подсказок | `OpenMausBot` | `src/lib/app-links.ts` |
| `<title>` веб-страницы | `MausBot` | `index.html` |
| `<html lang>` | `en` (статический; язык переключается скриптом) | `index.html` |
| PWA `name` / `short_name` / `apple-mobile-web-app-title` | `OpenMausBot` | `public/manifest.webmanifest`, `index.html` |
| Строки интерфейса | `OpenMausBot` — 96 ключей en / 98 ru; `MausBot` — 238 / 243; `MausBot Cloud` — 51 / 54; `Boat` — 24 / 23; всего с брендом 320 en / 321 ru | `src/locales/en.json`, `ru.json` |

### 2.2. Идентификаторы, пути и идентификаторы ОС
| Что | Значение | Где |
|---|---|---|
| npm-имя пакета, `desktopName` | `openmausbot`, `com.openmausbot.app.desktop` | `package.json` |
| `homepage` / `repository` / `author` | `github.com/milind-soni/OpenMausBot`, Milind Soni | `package.json` |
| `appId` / `productName` / `artifactName` | `com.openmausbot.app` / `OpenMausBot` / `OpenMausBot-${version}-${arch}.${ext}` | `electron-builder.yml` |
| Протокол глубоких ссылок | `openmausbot://` (`setAsDefaultProtocolClient("openmausbot")`) | `electron-builder.yml` (`protocols`), `electron/main.mjs:2723` |
| Windows NSIS | `shortcutName: OpenMausBot`, `artifactName: OpenMausBot-${version}-setup.${ext}`, perMachine false, без подписи | `electron-builder.yml` |
| macOS | helper-приложения `OpenMausBot Speech.app`, `OpenMausBot Pointer.app`; Bonjour `_openmausbot._tcp`; строки разрешений «OpenMausBot uses…» | `electron-builder.yml`, `electron/resources/` |
| Linux | `executableName: openmausbot`, `vendor: OpenMausBot`, desktop `Name: OpenMausBot`, каталог RPM `/opt/OpenMausBot`, AppArmor-профиль `build/linux-openmausbot-browser.apparmor` | `electron-builder.yml`, `build/` |
| Каталог данных сервера | `~/.openmausbot` (+ миграция из `~/.opengrokbot`) | `server/config.ts` |
| Каталог данных companion | `~/.openmausbot-companion` | `electron/companion-settings.mjs` |
| `userData` Electron | по умолчанию от имени приложения (`OpenMausBot` в упакованной сборке) | `electron/boot.mjs`, `electron/main.mjs` |
| Автозапуск | Windows Run-запись `OpenMausBot at login`; Linux `~/.config/autostart/openmausbot.desktop` (`Name=OpenMausBot`, маркер `X-OpenMausBot-Lending=true`) | `electron/open-at-login.mjs` |
| Трей | tooltip `OpenMausBot: …` | `electron/lending-indicator.mjs:82` |
| Заголовок окна | `mainWindowTitle()`: имя из `brand`/`productName` и среды | `electron/main.mjs:1513` |
| CLI | `openmausbot` (`server/openmausbot.ts`, bin npm-пакета `openmausbot`, `.well-known/openmausbot/environment`) | `scripts/build-npm-package.mjs`, `server/cli.ts:303,420` |
| Docker | проект/образы/тома `openmausbot`, базовый образ `ghcr.io/milind-soni/openmausbot:latest`, `/opt/openmausbot`, `/data/.openmausbot`, health-check `grep openmausbot` | `compose.yaml`, `Dockerfile` |
| Драйверы/клиентские метаданные | `clientInfo: { name: "openmausbot", title: "OpenMausBot" }` | `server/drivers/codex.ts:1175`, `server/drivers/muse-code.ts:33` |
| Переменные окружения | **673** различных `OMB_*` + 5 `OPENMAUS_*` | `electron/`, `server/`, `src/`, `shared/`, `scripts/`, `companion/` |
| MCP/коннекторы | «MausBot MCP», `MausBot Relay` и др. в строках; внутренние имена серверов — идентификаторы | `src/locales/*.json`, `server/` |
| SQLite/файлы | имена БД/форматов нейтральны (`messages.db`, `registry.db`, `OMB-WORKSPACE-1`) | `server/` |

### 2.3. Иконки, изображения, маскот
- Упаковка: `build/icon.ico`, `build/icon.icns`, `build/icon.svg` (275 КБ), `build/icon-1024.png`, `build/icon.iconset/*` (11 размеров), `build/background.png` и `@2x` (фон DMG), `build/icon.html`.
- Веб/PWA: `public/app-icon.svg`, `app-icon-192.png`, `app-icon-512.png`, `apple-touch-icon.png`.
- Маскот (товарный знак Supamaus): `src/assets/mausbot-steel`, `scripts/mascot-bodies/` и `scripts/gen-mascot-bodies.ts`, `mascot-preview.html`, компоненты `MausBotWelcome.tsx`, `MausBotCustomize.tsx`, `Mascot*` и строки `mascot.*`/`native.*` в каталогах.
- Сторонние иконки провайдеров: `third_party/app-icons`, `third_party/provider-icons` — **не бренд продукта**, сохраняются со своими лицензиями.
- Документация: `docs/keep-chatting/05-mascot-sidebar-one-line-composer.gif`, GIF-ассеты в `docs/`.

### 2.4. Веб-интерфейс
- `index.html` (title `MausBot`), PWA-манифест, favicon и apple-touch-icon (2.3).
- Пользовательские строки `en.json`/`ru.json` (2.1) — включая `onboarding.*`, `native.*`, `chat.*`, `settings.*`, `server.*`.
- Ссылки: `src/lib/app-links.ts` (репозиторий, docs, Discord, прайс, Cloud), `src/lib/whats-new.ts` (`cloud.openmausbot.com`, `omb-cloud-staging.fly.dev`).

### 2.5. Установщик Windows
- NSIS one-click per-user: ярлык `OpenMausBot`, артефакт `OpenMausBot-<ver>-setup.exe`, zip; иконка `build/icon.ico`; `appId com.openmausbot.app`; подпись отсутствует (SmartScreen «unknown publisher», см. комментарий в `electron-builder.yml`).
- Автозапуск и записи Run (2.2).
- При смене `appId`/`productName` установщик станет для Windows **новым приложением** (не обновит upstream-установку) — это ожидаемо для отдельного продукта.

### 2.6. PWA
- `manifest.webmanifest`: id `/`, name/short_name `OpenMausBot`, иконки `app-icon-192/512.png`, цвета `#121212`. Иконки и имя — заменить.

### 2.7. Телеметрия и приватность
| Канал | Что отправляется | Где |
|---|---|---|
| PostHog (веб) | события страницы на `https://us.i.posthog.com`, публичный ключ `phc_m2hP…` | `src/lib/analytics.ts` |
| PostHog (сервер, daily check-in) | один анонимный `app_active` в день на локальный день для серверов без desktop | `server/daily-checkin.ts` |
| PostHog (Electron) | стадии запуска (`started`, `server_ready`, …) | `electron/launch-analytics.mjs` |
| Отчёты об ошибках (devs report) | на `https://cloud.openmausbot.com` (если включено/настроено) | `server/devs-report-send.ts` |

- Свитчи: «Share usage data…» (`privacy.usageData`), «Daily check-in» (`privacy.dailyCheckin`), общий `privacy.offTheGrid`; переменные `OMB_DAILY_CHECKIN=0`, `OMB_TELEMETRY`/`OMB_DISABLE_ANNOUNCEMENTS` (см. `electron/desktop-privacy.mjs`, `server/registry-dual.ts`).
- Для RU-редакции рекомендуется **off-by-default**: телеметрия выключена (или свой приёмник), проверка — отдельным этапом проекта (этап №9 «Безопасность»).

### 2.8. Внешние сервисы и ссылки (продуктовые, не модели пользователя)
| Хост/сервис | Назначение | Где |
|---|---|---|
| `cloud.openmausbot.com` | аккаунт/покупка Cloud, админ-страницы команд, приём отчётов, What's new | `electron/cloud-account.mjs:11`, `src/lib/whats-new.ts:21`, `src/lib/app-links.ts`, `server/devs-report-send.ts:12` |
| `admin.openmausbot.com` | ссылка онбординга админа | `src/lib/onboarding.ts`, `src/components/OrganizationSettings.tsx` |
| `accounts.openmausbot.com`, `relay1.openmausbot.com` | control plane companion и синхронизация времени (`CLOCK_HOSTS`) | `electron/companion-account-service.mjs:53`, `server/cloud-clock.ts:21` |
| `www.openmausbot.com/pricing` | прайс/планы команд | `src/lib/app-links.ts` |
| `docs.openmausbot.com` | справка (passkey, notes, analytics, Google) | `src/lib/app-links.ts`, `shared/google-mcp.ts` |
| `github.com/milind-soni/OpenMausBot` | репозиторий, релизы, `LICENSE`/`docs` ссылки; **источник автообновлений** | `src/lib/app-links.ts`, `electron-builder.yml` (`publish`) |
| `raw.githubusercontent.com/milind-soni/OpenMausBot/main/announcements/…` | лента объявлений и картинки (лента содержит карточки спонсора ModelGo) | `shared/announcements.ts:15-17`, `announcements/announcements.json` |
| `models.dev/api.json` | обновление каталога моделей | `server/model-catalog/catalog.ts:43` |
| `boat.dev/api/v1` (Boat) | облачные компьютеры (провайдер Cloud) | `server/included-services.ts:12`, `server/boat*.ts` |
| `modelgo.ai` | спонсор/оффер (карточки What's new, `MODELGO_OFFER_NOTICE`, `MODELGO_CARD_NOTICE`) | `src/lib/notices.ts`, `src/lib/modelgo-offer.ts`, компоненты Announcements |
| `discord.gg/9Wb8MEpXRs` | обратная связь/сообщество | `src/lib/app-links.ts:10` |
| Composio, OpenCode, xAI/OpenAI/Anthropic/Google и др. | интеграции и провайдеры моделей (пользовательские/сторонние) | `server/composio.ts`, `server/model-catalog/*`, `server/drivers/*` |

### 2.9. Автоматические обновления
- `electron-builder.yml`: `publish: github` → **`milind-soni/OpenMausBot`**. Встроенный electron-updater читает `latest.yml`/`latest-mac.yml` и артефакты из публичных релизов **upstream**.
- `electron/updater.mjs`, `electron/updater-coordinator.mjs`, `electron/update-errors.mjs` — механизм готов к другому источнику (менять только `publish` на свой репозиторий/сервер; подпись/`publisherName` — см. комментарий в `electron-builder.yml`).
- README/сайт содержат кнопки `/latest/download/OpenMausBot*.dmg|.exe` — ссылки на upstream-релизы.
- Риск для RU-редакции: с текущим `publish` автообновление установило бы **upstream-сборку** поверх бренда. Обязательно сменить/отключить до первого релиза.

### 2.10. Документация и репозиторий
- `README.md` (бренд, сайт, кнопки загрузки, сравнения с конкурентами, «Not affiliated…»), `docs/` (184 файла с брендом), `apps/docs/` (83 файла, пакет `@openmausbot/docs`, сайт `docs.openmausbot.com`), `LICENSE`, `NOTICE`, `LICENSING.md`, `third_party/`.
- `.github/workflows/`: 11 workflow публикуют образы/пакеты/релизы с именем `openmausbot`/`ghcr.io/milind-soni/...`.
- Тесты, закрепляющие бренд-правила: `src/locales/words.test.ts`, `src/locales/vocabulary.test.ts` (правила «MausBot Cloud», запрет OMB/старых имён, `ALLOWED`), `src/locales/everyday-words.test.ts`, `server/brand.test.ts`, а также 710 тест-файлов, упоминающих бренд в фикстурах/названиях.

## 3. Матрица решений: что менять, что оставлять

| Слой | Менять при ребрендинге | Оставить ради совместимости |
|---|---|---|
| Пользовательское имя, title, PWA, трей, меню, диалоги | **Обязательно** | — |
| Иконки, DMG-фон, маскот, GIF документации с маскотом | **Обязательно** (маскот — товарный знак) | Сторонние иконки провайдеров |
| `package.json` (`name`, `author`, `homepage`, `repository`), `electron-builder.yml` (`appId`, `productName`, `artifactName`, `shortcutName`, `vendor`, `maintainer`) | **Обязательно** (новые значения — после выбора названия) | `license: Apache-2.0` |
| `publish` (автообновления), README-ссылки загрузки | **Обязательно** — свой репозиторий/канал или отключить | Механизм `electron-updater` |
| Телеметрия (PostHog ×3) и daily check-in | **Выключить по умолчанию** (или свой приёмник) | Код/интерфейс свитчей |
| Объявления (raw.githubusercontent upstream) и спонсор ModelGo | **Отключить/свой фид** (иначе русская сборка тянет upstream-объявления и рекламу) | Механизм `OMB_DISABLE_ANNOUNCEMENTS` |
| Внешние ссылки openmausbot.com / docs / Discord / прайс / Cloud | Заменить на свои или скрыть в OSS-редакции | Ссылки на `LICENSE`/`NOTICE` upstream и его репозиторий как атрибуция |
| Cloud-функции (`cloud.*`, `MausBot Cloud`, Boat) | Решение владельца: скрыть/выключить по умолчанию или перенаправить на свой backend (этапы 5–11) | API/маршруты и ключи строк |
| Строки локализации с брендом (320 en / 321 ru ключей) | Заменить массово (с `{app}`/новым именем), обновить тесты бренда | Идентификаторы, бренды сторонних продуктов (`Claude`, `Codex`, `GitHub`…), `Boat` как сторонний провайдер |
| Протокол `openmausbot://` | Новый scheme для бренда; старый можно оставить алиасом | — |
| Каталог данных `~/.openmausbot`, `OMB_*` (673 переменные), CLI `openmausbot` | По варианту (см. раздел 5) | Рекомендуется сохранить `OMB_*` и формат данных — публичные точки совместимости |
| `LICENSE`, `NOTICE`, `LICENSING.md`, `third_party/` | Дополнить `NOTICE` своим copyright и уведомлением об изменениях (§4b Apache 2.0) | Все исходные тексты и атрибуции — неприкосновенны |

## 4. Остатки русификации (шаг 3 сессии, коммит `f3cb071`)

Исправлено в карточках, отображаемых пользователю (en/de/ru, +79+1 ключей; английский текст дословно сохранён, поэтому существующие тесты не менялись, кроме обновления формулировки «workspace» → «folder»/«installation» по правилу `words.test.ts`):

| Что | Файлы | Ключи |
|---|---|---|
| `ACTION_TITLE` и заголовки карточек автоматизаций/вебхуков/триггеров приложений | `server/webhook-requests.ts`, `server/app-trigger-requests.ts` | `server.webhooks.action.*`, `server.appTriggers.action.*` |
| Действия и детали карточки автоматизации (`Schedule/Update/…`, `Action:/Name:/Schedule:/Instructions:`, `· Remains paused`, `Now`, `None`, заголовок с `for @bot`) | `server/routine-requests.ts` | `server.routines.action.*`, `server.routines.card.*` |
| `Why:` в карточках модели, профиля, команды | `server/model-requests.ts`, `server/profile-requests.ts`, `server/team-setup-requests.ts` | `server.common.why` |
| Карточка модели: переход модели, примечание о моделях по умолчанию, «Nothing runs.», суффикс сводки | `server/model-requests.ts` | `server.common.defaultModelChange*`, `server.common.defaultsApply`, `server.common.nothingRuns`, `server.modelRequest.summarySuffix` |
| Карточка профиля: метки полей, `on/off`, рабочая папка, профиль браузера, «its private folder», примечания | `server/profile-requests.ts` | `server.profileRequest.*` |
| Карточка настройки команды: все строки `detail`, заголовки, названия полей, MCP, правки chief, примечания | `server/team-setup-requests.ts` | `server.teamSetup.*` |

**Skill Burger:** оставлено как имя функции upstream (8 ключей en / 9 ru; согласовано с глоссарием «названия функций не переводим»). Это не английское предложение, а собственное имя функции; переименование имеет смысл только вместе с ребрендингом (этап №4) — см. решение D5 ниже.

**Остаётся английским осознанно:** идентификаторы действий (`Allow`/`Deny`, `Enable`/`Rename`/`Update`, `Delete bot`/`Apply setup` — по ним клиент различает ответ), имена инструментов (`schedule_routine`, `stage_skill`…), промпты для модели, технические ошибки валидации (`RoutineRequestError` и т. п. — идут модели/в API), заголовки проверок `doctor`, диагностические `title`/`warning` драйверов, HTML-страницы входа Boat. Кандидаты на следующий проход (не в этой сессии): `server/doctor/checks/*`, `server/host/access-requests.ts`, `server/host/share-notice.ts`, `server/boat-sign-in*.ts`, `server/spend.ts`, `server/drivers/*` предупреждения, `src/` — точечный аудит перед этапом №12.

Проверки после правок: `pnpm i18n:check` (14 637 строк, 19 языков) — PASS; `vitest src/locales` + тесты routine/webhook/app-trigger/model/profile/team-setup — 23 файла, 347 passed, 3 todo; `lint` — 0 warnings/0 errors; `typecheck` — EXIT=0; `build` — EXIT=0.

## 5. Варианты ребрендинга

| | Вариант A. «Витрина» (минимальный) | Вариант B. «Полный новый продукт» | Вариант C. «Гибрид» (рекомендуемый) |
|---|---|---|---|
| Пользовательский бренд (имя, иконки, маскот, окно, установщик, PWA, строки, документация) | Новый | Новый | Новый |
| `appId`, `productName`, ярлык, артефакты | Новые | Новые | Новые |
| Протокол глубоких ссылок | `openmausbot` остаётся | Новый scheme (старый — алиас на переходный период) | Новый scheme + старый как алиас |
| `OMB_*` env (673), формат данных, HTTP API | Без изменений | Переименование (огромный объём, ломает скрипты/тесты/доки) | **Без изменений** (внутренний префикс, документируется как совместимый) |
| Каталог данных `~/.openmausbot` | Остаётся (нет миграции) | Новый (`~/.<brand>`) + миграция | Новый или остаётся по решению; при новом — миграция с `~/.openmausbot` |
| CLI `openmausbot`, npm-пакет, Docker-образы | Остаются | Новые имена | CLI/пакет — по желанию; Docker — новые теги |
| Объём и риск | Минимум, но старые имена в путях/протоколе/CLI | Максимум, высокий риск регрессий (710 тест-файлов, 673 env) | Средний; закрывает пользовательские поверхности и юридические требования, сохраняет совместимость |
| Совместимость с upstream-обновлениями | Высокая | Низкая | Средняя/высокая (бренд изолирован в `brand.ts` + `electron-builder.yml` + каталогах) |

**Рекомендация:** вариант **C**. Все пользовательские поверхности получают новый бренд; техническая совместимость (`OMB_*`, API, форматы файлов) сохраняется; бренд-зависимые точки выносятся в `src/lib/brand.ts`/`server/brand.ts` и метаданные упаковки, чтобы upstream-обновления ядра не возвращали старое имя.

### Кандидаты названий (только идеи — требуют юридической проверки в Роспатенте и по базам товарных знаков)
- Русскоязычные: «Стая» (команда ИИ-агентов), «Рой», «Агентник», «Команда» — проверить занятость в классах 9 (ПО) и 42 (IT-услуги).
- Нейтральные латиницей: `AgentDeck`, `BotBoard`, `SquadKit`, `Maus`-производные **запрещены** (сходство с MausBot/Supamaus).
- Критерии: короткое, читается по-русски без искажений; свободный домен и GitHub-организация; нет сходства с `OpenMausBot`/`MausBot`/`Supamaus`; пригодно для `productName`, `appId` (`com.<brand>.app`), протокола и имени CLI.

## 6. План этапа №4 после согласования владельца

1. **4.1. Решения владельца** (см. раздел 7): название, вариант (A/B/C), политика Cloud/Boat/ModelGo/объявлений, телеметрия, судьба Skill Burger.
2. **4.2. Бренд-слой в коде:** `src/lib/brand.ts` (`DEFAULT_BRAND`, `PRODUCT_NAME`), `server/brand.ts` (зеркально; white-label остаётся только при entitlement), `src/lib/app-links.ts` (`APP_NAME`, ссылки), `index.html` (`<title>`, `apple-mobile-web-app-title`), `public/manifest.webmanifest`; обновить `server/brand.test.ts`.
3. **4.3. Метаданные и упаковка:** `package.json` (`name`, `author`, `homepage`, `repository`, `desktopName`), `electron-builder.yml` (`appId`, `productName`, `artifactName`, `shortcutName`, `executableName`, `vendor`, `maintainer`, `protocols`, `publish`, пути helper-приложений/AppArmor/RPM), `scripts/build-npm-package.mjs`, `compose.yaml`, `Dockerfile`, workflow публикации.
4. **4.4. Иконки и маскот:** новый SVG-знак → `build/icon.{svg,png,ico,icns}`, `icon.iconset/*`, `background*.png`, `public/app-icon-*.{svg,png}`, `apple-touch-icon.png`; заменить/отключить маскота (`src/assets/mausbot-steel`, `scripts/mascot-bodies`, компоненты `MausBot*`, строки `mascot.*`); перерисовать GIF в `docs/`.
5. **4.5. Electron runtime:** заголовок окна, tooltip трея, имя меню/уведомлений, `userData` (новый каталог), автозапуск (`openmausbot.desktop`/Run-имя), протокол глубоких ссылок, helper-приложения macOS, Bonjour, AppArmor, `/opt/<brand>`; при варианте C — алиас старого протокола.
6. **4.6. Локализация бренда:** массовая замена 320 en / 321 ru строк (с `{app}`/новым именем; `MausBot Cloud` → нейтральное «Облако» или своё имя; `Boat` — оставить как сторонний провайдер или скрыть); обновить `words.test.ts`, `vocabulary.test.ts` (правила бренда и `ALLOWED`), `everyday-words.test.ts`, `sent-keys`, `settings-words`; проверить `de.json` для `server.*`; прогнать `i18n:check` и `vitest src/locales`.
7. **4.7. Телеметрия, внешние сервисы, объявления:** выключить PostHog/daily check-in/launch analytics по умолчанию (или свой endpoint и токен); `OMB_DISABLE_ANNOUNCEMENTS=1` по умолчанию для RU-сборки или свой фид; убрать/заменить ссылки `openmausbot.com`/`docs`/`discord`/прайс/Cloud; скрыть/выключить спонсорские карточки ModelGo; `models.dev` — оставить или зеркалировать; Cloud/Boat-функции — скрыть или требовать явной настройки.
8. **4.8. Обновления и документация:** `publish` → свой репозиторий/сервер или отключить проверку; новые ключи подписи (или честная пометка «без подписи»); переписать `README.md`, `docs/`, `apps/docs/` (бренд, ссылки, скриншоты); в `NOTICE` добавить свой copyright и уведомление об изменениях Apache 2.0 §4(b); сохранить атрибуцию Supamaus/Milind Soni и сторонних компонентов.
9. **4.9. Проверка:** grep-чек-лист `OpenMausBot|MausBot|Supamaus` по пользовательским поверхностям, исходникам сборки и артефактам; `typecheck`, `lint`, `build`, `build:server`, тесты бренда/локализации, `test:electron`; изолированная фикстура (`/api/edition` → `oss`); smoke установленного приложения и установщика — на машине с дисплеем (этап №10/№12).

## 7. Решения, необходимые от владельца (до начала изменений)

- **D1. Название** продукта (русское/латиница), `productName`, `appId`, домен, GitHub-организация; кто проводит юридическую проверку (Роспатент, классы 9/42).
- **D2. Вариант ребрендинга** (рекомендуется C): сохранять ли `OMB_*` env/API/формат данных; новый каталог данных или текущий; протокол `openmausbot://` — алиас или отказ.
- **D3. Телеметрия и внешние сервисы:** полностью off-the-grid по умолчанию или собственный приёмник; статус `models.dev`; статус объявлений и спонсорских карточек ModelGo.
- **D4. Облачные функции (MausBot Cloud, Boat):** скрыть в RU-сборке до появления своего backend или оставить как опциональные с внешним провайдером.
- **D5. Skill Burger:** оставить имя функции как есть / переименовать вместе с брендом (например, «Навык-сценарий»).
- **D6. Канал обновлений:** собственный GitHub Releases или отключить автообновление; план подписи кода Windows/macOS.

## 8. Границы этой сессии

Название приложения, иконки, маскот и идентификаторы **не изменялись** (требование согласования). Этапы №5+ не начинались. Изменённые файлы сессии — только остатки русификации (`f3cb071`) и отчётность (`project-reports/`).
