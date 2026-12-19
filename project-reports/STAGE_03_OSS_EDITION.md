# Этап №3 — OSS-редакция OpenMausBot-RU

Дата: 2026-12-19. Ветка `russian-edition`. Коммит: `f5465f5` (`oss: remove enterprise layer; open-source edition builds without enterprise/`).

## 1. Что сделано

По документированному upstream механизму (`LICENSING.md`, `enterprise/LICENSE` п. 4, CI-задача `open-source edition builds without enterprise/` в `.github/workflows/ci.yml`) удалён каталог `enterprise/` — 10 файлов:

```
enterprise/FEATURES
enterprise/LICENSE
enterprise/README.md
enterprise/scripts/issue-license.mjs
enterprise/server/index.ts
enterprise/server/license.ts
enterprise/server/license.test.ts
enterprise/server/register.test.ts
enterprise/server/workspace-access.test.ts
enterprise/server/workspace-access.ts
```

Удаление выполнено отдельным локальным коммитом; история сохранена в Git (при необходимости файлы можно восстановить из `b121c5e` или предыдущего коммита). Ядро не импортирует enterprise статически: `server/enterprise.ts` при отсутствии слоя сообщает `oss` и функции лицензии/entitlement не активны. Проверки лицензий и авторизации не обходились, закрытые функции не активировались.

## 2. Сохранённые лицензионные и атрибуционные файлы

`LICENSE`, `NOTICE`, `LICENSING.md`, `third_party/` (все сторонние лицензии) — без изменений относительно `b121c5e` (проверено `git diff b121c5e..HEAD -- LICENSE NOTICE LICENSING.md third_party` — пусто). Информация об исходном проекте (OpenMausBot, Milind Soni, Supamaus Software Private Limited; пометка о товарных знаках) сохранена.

Примечание: в `LICENSING.md` остаётся описание удалённого `enterprise/` как часть upstream-документации; в открытой редакции слоя нет физически.

## 3. Проверки

| Проверка | Результат | Журнал |
|---|---|---|
| `pnpm typecheck` без `enterprise/` | **PASS** (EXIT=0) | `logs/oss-typecheck.log` |
| `pnpm exec vitest run server/enterprise.test.ts server/brand.test.ts` | **PASS**: 2 файла, 19 tests | `logs/oss-enterprise-brand-tests.log` |
| `pnpm build` | **PASS**: vite build 58,97 с | `logs/oss-build.log` |
| `pnpm build:server` | **PASS** | `logs/oss-build-server.log` |
| `pnpm lint` | **PASS**: 0 warnings, 0 errors, 9933 файла | вывод консоли |
| Артефакты `dist/`, `dist-server/` | `dist-server/enterprise` отсутствует; поиск `OpenMausBot Enterprise License`, `issue-license`, `enterprise/FEATURES`, `enterprise/server/index` — 0 совпадений | — |

### Изолированный сервер (`/api/edition`)

Запуск: `HOME=D:\AI\tmp\omb-oss-check\home OMB_DATA_DIR=…\data OMB_PORT=18797 OMB_WEBHOOK_PORT=18796 OMB_BROWSER_CONNECTION=… OMB_LICENSE_KEY=omb1.not.real node --experimental-strip-types server/index.ts`

- `GET /api/health` → 200, `app: "openmausbot"`, `version: "0.1.206"`.
- `GET /api/edition`:

```json
{"edition":"oss","features":[],"notice":"OMB_LICENSE_KEY is set but no enterprise layer exists at D:\\AI\\OpenMausBot-RU\\enterprise or D:\\AI\\OpenMausBot-RU\\server\\enterprise"}
```

Совпадает с ожиданием CI: `"edition":"oss"` и `no enterprise layer exists`. Сервер остановлен по точному PID, временный каталог `D:\AI\tmp\omb-oss-check` удалён.

## 4. Что входит в открытую редакцию

- Всё, что лицензировано под Apache 2.0 (код ядра, локализация, сервер, Electron, веб-интерфейс).
- Русская редакция: 100 % каталог `ru` (14 557 ключей), русский по умолчанию, локализованные серверные строки (PENDING = 0).
- Без `enterprise/`: нет лицензионного слоя, SSO/админ-слоя, бюджетов/биллинга, white-label через `brand.json` (файл `brand.json` без entitlement игнорируется ядром — поведение `server/brand.ts`).

## 5. Следующий шаг (этап №4, не выполнялся)

Собственный бренд: замена `OpenMausBot`/`MausBot` в пользовательских поверхностях, иконках, `package.json`/`electron-builder.yml`, каналах обновлений и телеметрии; юридическая проверка названия. Подробно — `PROJECT_ROADMAP.md`, этап 4.
