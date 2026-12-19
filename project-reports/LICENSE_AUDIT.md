# Аудит лицензирования OpenMausBot-RU

Дата: 2026-12-18. Изучены: `LICENSE`, `NOTICE`, `LICENSING.md`, `enterprise/LICENSE`, `enterprise/README.md`, `enterprise/FEATURES`, `CLA.md`, `third_party/`, `package.json`, `Dockerfile`, `electron-builder.yml`, `scripts/bundle-server.mjs`, `.github/workflows/ci.yml`, `server/enterprise.ts`, `server/brand.ts`.

## 1. Структура лицензий upstream

| Компонент | Лицензия | Условия |
|---|---|---|
| Весь репозиторий **кроме** `enterprise/` | **Apache License 2.0** (`LICENSE`) | Свободное использование, модификация, распространение, коммерческое использование; сохраняются уведомления и указания изменений; патентная оговорка; товарные знаки не предоставляются (§6). |
| `enterprise/` | **OpenMausBot Enterprise License** (`enterprise/LICENSE`) — source-available, не Apache 2.0 | Чтение, сборка, оценка и тестирование — бесплатно. Эксплуатация enterprise-функций в production требует действующего лицензионного ключа от правообладателя. Запрещены перераспространение, сублицензирование, продажа, хостинг для третьих лиц и white-label без партнёрского договора; запрещено снимать/обходить проверку лицензии. |
| Сторонние компоненты | Свои лицензии | Уведомления и тексты — в `NOTICE` и `third_party/` (23 каталога: `t3-code`, `cache-tax`, `hermes-agent`, `opencode`, `cua-driver`, `browser`, `cloudflared`, `puppeteer`, `scrcpy`, `whisperkit`, `fluidaudio`, `vexa`, `orca`, `hpke-js`, `onepassword-sdk`, `psychoscript`, `models-dev`, `provider-icons`, `app-icons`, `minimock`, `cloudflared` и др.). |
| `NOTICE` | — | © 2026 Milind Soni and OpenMausBot contributors. Релицензирование MIT → Apache 2.0 с согласия всех вкладчиков. Перечислены MIT-заимствования: T3 Code (T3 Tools Inc.), Cache Tax (Karan Bansal), hermes-official-plugins (Nous Research). |

`CLA.md` действует только для вкладов **внутрь** `enterprise/`; вклады вне `enterprise/` принимаются под Apache 2.0 без CLA/DCO (`LICENSING.md`, раздел Contributions).

## 2. Граница open-core и как она реализована технически

- Ядро **не импортирует** `enterprise/` статически. Единственная точка подключения — `server/enterprise.ts`: он ищет слой в `OMB_ENTERPRISE_DIR` (если задан), иначе рядом с корнем сервера (`../enterprise` в checkout, `dist-server/enterprise` в Docker/desktop-сборке).
- Если слоя нет, сервер сообщает `{"edition":"oss"}` и работает в обычном режиме. Если слой есть, но ключа нет — `{"edition":"oss","features":[],"notice":"enterprise layer present but there is no licence..."}`.
- Формат ключа: `omb1.<claims>.<signature>`, подпись Ed25519, проверка офлайн; ключ берётся из `OMB_LICENSE_KEY` или `<data>/license.key`; после истечения действует льготный период 14 дней (`LICENSE_GRACE_DAYS`).
- Права (entitlements) перечислены в `enterprise/FEATURES`: `whitelabel` (свой бренд из `brand.json`), `sso`, `admin`, `budgets`, `billing`.
- **Фактическое состояние сейчас:** каталог `enterprise/` присутствует; изолированный сервер вернул `edition: "oss"` с указанным notice. Enterprise-функции не активны, обход лицензии не требуется и не выполнялся.

## 3. Документированный способ подготовки открытой OSS-сборки

`LICENSING.md` и `enterprise/LICENSE` (п. 4) прямо описывают способ: **удалить каталог `enterprise/`** — оставшаяся часть репозитория собирается и работает как open-source edition под Apache 2.0 без обязательств по Enterprise License.

Подтверждение в репозитории:
- CI-задача **`open-source edition builds without enterprise/`** (`.github/workflows/ci.yml`, строки ~480–509): копия репозитория, `rm -rf enterprise`, затем `pnpm typecheck`, `vitest run server/enterprise.test.ts server/brand.test.ts`, запуск сервера с заведомо невалидным `OMB_LICENSE_KEY=omb1.not.real` и проверка, что `/api/edition` содержит `"edition":"oss"` и `"no enterprise layer exists"`.
- `scripts/bundle-server.mjs` (строки 190–206): если `enterprise/server/index.ts` отсутствует, бандл enterprise не собирается; при наличии — собирается в `dist-server/enterprise/server/index.js` и копируется `enterprise/LICENSE`.
- `Dockerfile` и `electron-builder.yml` enterprise-код отдельно не упоминают: в образ/пакет попадает то, что лежит в рабочем дереве (через `bundle-server.mjs`).

Практический вывод для OpenMausBot-RU: для чистой OSS-редакции достаточно:
1. Удалить каталог `enterprise/` из ветки `russian-edition` (сейчас **не удалён** — по условиям этапа).
2. Проверить `pnpm typecheck`, `pnpm build`, `pnpm build:server`, тесты `server/enterprise.test.ts`, `server/brand.test.ts`, `server/brand.test.ts` и ответ `/api/edition` → `oss` + `no enterprise layer exists`.
3. Убедиться, что в `dist-server/` и `dist/` не попал бандл enterprise.
4. Сохранить `LICENSE`, `NOTICE`, `third_party/` и тексты MIT-компонентов (требование Apache 2.0 и MIT).

Важно: `LICENSING.md` предупреждает, что для workspace, настроенного на hosted sign-in, удаление enterprise-слоя не должно обходить настроенную авторизацию (fail closed). В OSS-сборке это нужно учесть при тестировании.

## 4. Товарные знаки и брендинг

- `LICENSING.md` (раздел Trademarks): названия **OpenMausBot** и **MausBot**, а также маскот — товарные знаки **Supamaus Software Private Limited**; Apache License 2.0 (§6) не даёт прав на товарные знаки. Продукт на основе OpenMausBot **должен иметь собственное имя**, если нет партнёрского соглашения.
- В коде бренд задаётся в нескольких местах:
  - `src/lib/brand.ts`: `DEFAULT_BRAND = { name: "OpenMausBot" }`, `PRODUCT_NAME = "MausBot"`; `productName()` возвращает имя из `brand.json` только если применён white-label (`source === "file"`).
  - `server/brand.ts`: `brand.json` рядом с data dir (`OMB_BRAND_FILE` или `join(DATA_DIR, "brand.json")`) применяется **только при наличии entitlement `whitelabel`** (enterprise). Без лицензии сервер сообщает, что нашёл файл, но оставляет бренд по умолчанию.
  - `package.json`: `name: "openmausbot"`, `desktopName: "com.openmausbot.app.desktop"`, `homepage`/`repository`/`author` указывают на upstream.
  - `electron-builder.yml`: `appId: com.openmausbot.app`, `productName: OpenMausBot`, `artifactName: OpenMausBot-${version}-${arch}.${ext}`, `executableName: openmausbot`; иконки — `build/`, `public/`, `third_party/app-icons`.
  - Строки интерфейса содержат `MausBot`/`OpenMausBot`/`MausBot Cloud`/`Boat`; тесты `src/locales/words.test.ts`, `sent-keys.test.ts`, `everyday-words.test.ts` следят за единообразием названий.
  - Упоминания upstream в `README.md`, `NOTICE`, `docs/` — их нужно сохранить как атрибуцию Apache 2.0, но убрать из пользовательских поверхностей.

## 5. Рекомендации по ребрендингу (этап №4, без выполнения сейчас)

1. **Юридическая рамка.** Зафиксировать: код — Apache 2.0 (сохраняем `LICENSE`, `NOTICE`, уведомления об изменениях); собственное имя продукта, логотип и домен; не использовать `MausBot`/`OpenMausBot`/маскота Supamaus в названии, иконках, домене, установщике. Убрать упоминания «MausBot Cloud», «Boat» из пользовательских текстов или заменить на свои сервисы/нейтральные формулировки (это также тесты локализации).
2. **Технические точки замены:** `package.json` (`name`, `productName` при необходимости, `desktopName`, `repository`, `homepage`, `author`), `electron-builder.yml` (`appId`, `productName`, `artifactName`, `executableName`, иконки, `publish`/URL обновлений), `src/lib/brand.ts` (`PRODUCT_NAME`, `DEFAULT_BRAND`), `server/brand.ts` (решить, оставлять ли white-label только enterprise или вводить собственный бренд по умолчанию), `index.html`/`<title>`, PWA-манифест (`public/manifest.webmanifest`, `app-icon-*.png`), `electron/menu.mjs`/`native.*` (имя в меню), `docs/`, `README.md`, `NOTICE` (добавить свой copyright рядом с upstream), URL обновлений/телеметрии (PostHog/`cloud.openmausbot.com` — отключить или заменить; см. `docs/analytics.md`).
3. **Сборка OSS-редакции:** удалить `enterprise/`, проверить, что `dist-server/enterprise` не создаётся, `GET /api/edition` → `oss` + `no enterprise layer exists`.
4. **Проверка:** `pnpm typecheck`, `pnpm build`, `pnpm build:server`, `pnpm exec vitest run server/enterprise.test.ts server/brand.test.ts src/locales`, smoke-запуск изолированной фикстуры; проверить, что в `dist/` и установщике нет строк/иконок upstream-бренда (кроме `NOTICE`/`LICENSE`).
5. **Риск:** обновления upstream и `pnpm-lock.yaml` могут возвращать upstream-брендинг; нужен регулярный чек-лист (grep по `OpenMausBot|MausBot|Supamaus` в пользовательских поверхностях) и, при необходимости, собственный слой брендинга.
