# Установка и запуск

## Требования

- Node.js 24+ и pnpm 10+ (для сборки из исходников).
- Python 3.12+ (для MCP-коннекторов).

## Из исходников

```bash
pnpm install
pnpm build           # веб-интерфейс (dist/)
pnpm build:server    # сервер (dist-server/)
pnpm dev:server      # локальный сервер разработки
pnpm dev             # веб-интерфейс разработки (Vite)
```

## Проверки

```bash
pnpm i18n:check
pnpm lint
pnpm typecheck
pnpm check:electron
pnpm exec vitest run src/locales src/lib/russian-providers.test.ts
node --test electron/userdata-migration.node-test.mjs electron/companion-settings.node-test.mjs
PYTHONPATH=packages/mcp-connectors/src python -m pytest packages/mcp-connectors/tests -q
```

## Данные пользователя

Каталог данных по умолчанию — `~/.agentsfera` (Windows: `%USERPROFILE%\.agentsfera`). При первом запуске данные из `~/.openmausbot` или `~/.opengrokbot` копируются безопасно: исходный каталог остаётся как резервная копия, существующие данные не перезаписываются, в новый каталог пишется маркер `brand-migration.json`. Откат удаляет только созданную миграцией копию; альтернатива — задать `OMB_DATA_DIR` со старым каталогом.

## Установщик Windows

Установщики не подписаны цифровым сертификатом — система может показать предупреждение. Автоматические обновления выключены до первого проверенного релиза. Сборка установщика относится к этапу 10 дорожной карты.
