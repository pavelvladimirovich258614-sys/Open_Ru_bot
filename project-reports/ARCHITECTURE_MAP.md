# Карта архитектуры OpenMausBot (0.1.206, commit b121c5e)

Дата: 2026-12-18. Составлено по фактическим файлам репозитория и документации (`README.md`, `DESIGN.md`, `docs/*.md`, `SECURITY.md`). Пути указаны относительно `D:\AI\OpenMausBot-RU`.

## 1. Общая схема

```
┌──────────────────────────── Electron desktop (electron/) ────────────────────────────┐
│ main.mjs, preload, меню/трей, окно, IPC, autoUpdater, safeStorage (credentials.bin)   │
└───────────────▲───────────────────────────────────────────────────────────────────────┘
                │ HTTP/SSE + capability-токен (loopback 127.0.0.1)
┌───────────────┴───────────────────────────────┐        ┌──────────────────────────────┐
│ Harness server (server/index.ts, ~14.7k строк)│◄──────►│ Web renderer (src/, React 19)│
│ REST /api/*, SSE, WebSocket, MCP stdio (scripts/mcp-server.ts)                       │
└───────┬───────────────┬───────────────┬───────┘        └──────────────────────────────┘
        │               │               │
   Drivers (server/drivers/)      MCP клиенты (server/mcp-*.ts)     Хранилище (DATA_DIR ~/.openmausbot)
   Claude/Codex/ACP/OpenAI-compat  stdio / Streamable HTTP / OAuth   config.json, SQLite (bots/threads), events
```

Точки входа:
- `server/openmausbot.ts` — CLI-обёртка (`openmausbot`, `serve`, `setup`, `pair`, …), 10 строк, делегирует в `server/cli.ts` / `server/index.ts`.
- `server/index.ts` — основной harness-сервер (HTTP API, SSE, движки, инструменты, права, рутины, комнаты, память, интеграции).
- `server/dev-server.ts` — dev-запуск (`pnpm dev:server`, порт 8799).
- `electron/boot.mjs` — точка входа Electron (`package.json#main`).
- `scripts/mcp-server.ts` — MCP-сервер над JSON-RPC 2.0 stdio для внешних агентов (Claude Desktop, Hermes, Cursor и т. п.), проксирует API OpenMausBot (`pnpm mcp`).
- `scripts/control-omb.ts` — поверхность управления для верификации (запуск изолированной фикстуры, doctor, new-bot, send, wait, messages, ui).

## 2. Языковые модели и провайдеры

| Механизм | Где находится |
|---|---|
| Реестр встроенных движков (`DEFAULT_FLEET`, `API_KEY_FLEET`, `PRODUCT_FLEET_ADDITIONS`) | `server/instance-fleets.ts` |
| Конфигурация инстансов (`instances` в `config.json`, `openaiCompat`, ключи, `language`, `features`, `privacy`, …) | `server/config.ts`, `shared/contracts.ts` |
| Драйверы движков | `server/drivers/*.ts` и `server/drivers/acp/*.ts` |
| Claude Agent SDK / CLI | `server/drivers/claude.ts`, `claude-sdk.ts`, `claude-spawn-contract.ts`, `claude-startup.ts`, `claude-login-auth.ts`, `claude-bot-settings.ts`, `claude-hooks.ts`, `claude-tool-scope.ts`, … |
| Codex (CLI, app-server, ChatGPT plan) | `server/drivers/codex-*.ts` (`codex-catalog.ts`, `codex-approval-config.ts`, `codex-app-approval.ts`, `chatgpt-plan-auth.ts`, …) |
| OpenAI-compatible API (без процесса) | `server/drivers/openai-compat.ts`, `openai-chat.ts`, `openai-chat-fetch.ts`, `openai-chat-protocol.ts`, `openai-chat-prompts.ts`, `openai-chat-replay.ts`, `openai-chat-refusals.ts`, `openai-responses.ts`, `compat-reasoning.ts`, `openai-compat-headers.ts` |
| Другие API-движки (DeepSeek, Groq, Mistral, MiniMax, Cerebras, Qwen, Kimi, GLM/Z.ai, Meta, ModelGo, Greenference и др.) | `server/drivers/cerebras.ts`, `server/drivers/acp/deepseek.ts`, `server/drivers/acp/gemini.ts`, `server/drivers/acp/cline.ts`, `server/drivers/acp/copilot.ts`, `server/drivers/acp/command-code.ts`, `server/drivers/acp/droid.ts`, `server/drivers/acp/devin.ts`, … (полный список — `ls server/drivers/acp`) |
| Иконки/бренды провайдеров | `server/provider-icon.ts`, `src/lib/provider-icons*`, `third_party/provider-icons` |
| Каталоги моделей, цены, манифест | `server/model-catalog/`, `server/model-manifest/`, `server/model-prices.ts`, `server/prices.ts`, `server/hosted-models.ts`, `server/agent-endpoint-models.ts`, `server/default-model-selection.ts` |
| Проверка ключей провайдеров | `server/provider-key-check.ts`, `server/key-rejections.ts`, `server/key-hint.ts`, `server/busy-providers.ts` |
| Агентские CLI (Claude, Codex, Grok Build, Kimi, Qwen, MiniMax Code, Mistral Vibe, Hermes, Pi, Cline, OpenCode, Copilot, Devin, Droid, Command Code, Antigravity и т. д.) | `server/drivers/` + `server/engine-install.ts`, `server/engine-updates*.ts`, `server/cli-updates.ts`, `server/engine-entry.ts`, `server/engine-homes/` |

Вывод для целей проекта: ядро уже поддерживает произвольные `openai-compat` инстансы (`{"instances": {"<id>": {"driver": "openai-compat", "displayName": "...", "environment": {"KEY": "..."}, "config": {"url": "...", "apiKeyEnv": "KEY", "model": "..."}}}}`) и `customAcp` (`{"driver": "customAcp", "config": {"cli": "..."}}`). Российские провайдеры (Yandex AI Studio, GigaChat, Cloud.ru, MTS AI, T-Bank, AITunnel, ProxyAPI, Polza.AI, RouterAI, NeuralDeep) могут добавляться как записи `openai-compat` (там, где есть OpenAI-совместимый endpoint) или отдельными драйверами/адаптерами — без жёсткой привязки ядра к провайдеру. Каталог моделей и цены — `server/model-catalog/` / `server/model-manifest/`.

## 3. ACP (Agent Client Protocol)

- Общий драйвер: `server/drivers/acp/core.ts` (JSON-RPC 2.0 поверх stdio; `session/prompt` как завершение хода; `session/request_permission` → карточка подтверждения; fail-closed по разрешениям).
- Поддержка конкретных CLI: `server/drivers/acp/` — `cline.ts`, `copilot.ts`, `deepseek.ts`, `gemini.ts`, `droid.ts`, `devin.ts`, `command-code.ts`, `custom.ts`, `custom-model-catalog.ts`, `api-key-account.ts`, `browser-auth.ts`, `device-auth.ts` (в `server/drivers/`), `model-catalog.ts`, `session-model-controls.ts`, `session-modes.ts`, `steer.ts`, `load-replay.ts`, `quiet-watch.ts`, `harness-failure.ts`, `tool-log.ts` и др.
- Произвольные ACP-агенты: драйвер `customAcp` (`config.cli`, `config.versionCommand`, `environment`; чужие ключи провайдеров вычищаются из окружения — см. `docs/custom-engines.md`).
- Примеры в документации: Mistral Vibe (`vibe-acp`), Command Code (`cmd acp` / `cmdc acp`), MiniMax Code (`mcode.cmd acp`), ZCode, CodeBuddy, Qoder.
- Тесты/фикстуры: `server/testing/fake-acp-cli.ts`.

## 4. MCP (Model Context Protocol)

- **Клиент MCP (сервер OpenMausBot → внешние MCP-серверы):**
  - `server/mcp-bridge.ts`, `server/mcp-http.ts` (Streamable HTTP), `server/mcp-remote-proxy.ts`, `server/mcp-registry.ts`, `server/mcp-directory.ts`, `server/mcp-gate.ts`, `server/mcp-gate-config.ts`, `server/mcp-grant-spec.ts`, `server/mcp-bot-servers.ts`, `server/mcp-bot-rules.ts`, `server/mcp-health.ts`, `server/mcp-probe.ts`, `server/mcp-list-cache.ts`, `server/mcp-list-front.ts`, `server/mcp-shape.ts`, `server/mcp-tool-menu.ts`, `server/mcp-tool-schema.ts`, `server/mcp-schema-validator.ts`, `server/mcp-tool-content.ts`, `server/mcp-tool-images.ts`, `server/mcp-result-budget.ts`, `server/mcp-trim.ts`, `server/mcp-text-only.ts`, `server/mcp-failure.ts`, `server/mcp-error-result.ts`, `server/mcp-environment.ts`, `server/mcp-start-clock.ts`, `server/mcp-start-time.ts`.
  - OAuth и авторизация: `server/mcp-oauth.ts`, `mcp-oauth-discovery.ts`, `mcp-oauth-form.ts`, `mcp-oauth-google.ts`, `mcp-oauth-store.ts`, `mcp-oauth-sealed.ts` (AES-256-GCM `mcp-oauth.sealed` на packaged desktop), `server/mcp-keys.ts`/`server/vault/mcp-keys.ts`.
  - Транспорт stdio-серверов, запуск процессов, проксирование: `server/mcp-bridge.ts`, `server/container-mcp.ts`, `server/lent-mcp.ts`, `server/harness-mcp-proxy.ts`, `server/harness-mcp-request.ts`, `server/harness-mcp-token.ts`.
  - Каталог приложений/коннекторов: `server/connector-tools.ts`, `connector-app-tools.ts`, `connector-tools-list.ts`, `server/composio*.ts` (Composio — 500+ приложений), `server/mcp-app-catalog.ts`, `mcp-app-connections.ts`, `mcp-app-observer.ts`.
  - Документация: `docs/custom-mcp-servers.md`, `docs/verification/mcp-sign-in.md`, `docs/verification/connected-apps-oauth.md`.
- **Сервер MCP (внешние агенты → OpenMausBot):** `scripts/mcp-server.ts` (`pnpm mcp`), документация `docs/mcp-server.md`, `docs/headless-cli.md`.
- Для российских коннекторов (этап №6) правильный путь — отдельные MCP-серверы (Python 3.12 + FastMCP или готовые), подключаемые как обычные MCP-серверы через этот слой (stdio или Streamable HTTP + OAuth).

## 5. Хранение секретов

| Что | Где |
|---|---|
| `config.json` (данные сервера, `~/.openmausbot` / `OMB_DATA_DIR`) | `server/config.ts`; API-ключи пишутся и отдаются write-only (`configured`-флаги, значения не возвращаются — `SECURITY.md`) |
| Зашифрованное хранилище ключей packaged desktop | `electron/secure-credential-state.mjs`, `electron/main.mjs` (`safeStorage`, `credentials.bin`), `electron/mcp-sign-in-key.mjs` |
| Vault для секретов, заданных ботом (secret cards) | `server/vault/providers.ts`, `server/vault/choices.ts`, `server/vault/value-limits.ts`, `server/vault/mcp-keys.ts`, `server/host/secret-cards.ts`, указатель `vault:<id>` в `config.json` |
| MCP OAuth-токены | `server/mcp-oauth-store.ts`, `mcp-oauth-sealed.ts`, `electron/mcp-sign-in-key.mjs` |
| Ключи провайдеров в окружении | `server/config.ts` (`PROVIDER_CREDENTIAL_ENV`, `WORKSPACE_CREDENTIAL_ENV`), `server/credential-env.ts`, `server/anthropic-key-env.ts` |
| Запрет утечек | `server/redact*`/`redactSecretsInText`, тесты безопасности, правило «секрет не попадает в ответ/SSE/лог/argv» (`SECURITY.md`) |

## 6. Разрешения агентов, инструменты, политика безопасности

| Механизм | Файлы |
|---|---|
| Карточки подтверждения (approval cards), брокер разрешений | `server/host/live-approval.ts`, `server/drivers/chat-tool-approval.ts`, `server/drivers/codex-app-approval.ts`, `codex-approval-config.ts`, `server/drivers/acp/dsh-approval-plugin.ts`, `electron/approval-trusted-mode.cjs`, `server/app-trigger-broker.ts` |
| Allowlist команд и «always allow» | `server/command-allowlist.ts`, `server/always-allow.ts` |
| Политики инструментов и «safety floor» | `server/agent-tool-policy.ts`, `server/safety-floor.ts`, `server/safety-floor-gate.ts`, `server/provider-tool-allow.ts`, `server/department-grants.ts`, `server/managed-policy.ts`, `server/cloud-team-policy.ts`, `server/gmail-draft-policy.ts`, `server/share-allow-list.ts`, `server/bot-safety-digest.ts` |
| Уровни доступа (approval levels, Full access) | `docs/approval-levels.md`, `docs/verification/full-access.md`, `docs/verification/safety-floor.md`, `docs/verification/command-allowlist.md` |
| Встроенные инструменты агента (файлы, компьютер, браузер, речь, изображения, видео, встречи, виджеты, память, команда) | `server/drivers/agents-*.ts` (около 60 файлов: `agents-bridge.ts`, `agents-mcp.ts`, `agents-computer-ask-tool.ts`, `agents-image-tools.ts`, `agents-media-tools.ts`, `agents-speech-tools.ts`, `agents-skill-tools.ts`, `agents-team-memory-tool.ts`, `agents-workflow-tool.ts`, `agents-wait-tools.ts`, …), `server/computer-tool-list.ts`, `server/cloud-computer-tools.ts`, `server/host-file-tools.ts`, `server/browser-tool-shape.ts`, `server/agent-tool-policy.ts` |
| Управление компьютером (host, Local VM, Cloud) | `server/computer-control.ts`, `server/host/`, `server/bot-box/`, `electron/computer-sharing.mjs`, `electron/shared-computer-access.mjs`, `docs/computer-use-integration.md`, `docs/verification/computer-wait.md`, `take-control.md` |
| Браузерная автоматизация | `server/browser/`, `server/browser-engine-release.ts`, `server/cloud-browser/`, `electron/browser-pane-*.mjs`, `docs/verification/browser-live.md` |
| Аутентификация запросов к серверу (loopback trust, сессии, capability-токены) | `server/request-auth.ts`, `server/sessions.ts`, `server/account-signin.ts`, `server/loopback*` (см. `SECURITY.md`, `docs/self-hosting.md` раздел «Loopback trust») |

## 7. Команды агентов, комнаты, память, расписания, webhooks

| Подсистема | Ключевые файлы |
|---|---|
| Боты и задачи (треды) | `server/index.ts` (API `/api/bots`, `/api/bots/:id/tasks/...`), хранилище `bots.json` + SQLite (`server/registry-*.ts`, `server/thread-rows/`), `server/default-groups.ts` |
| Команды/департаменты/комнаты (групповые чаты, Chief of Staff, координация) | `server/group-exec.ts`, `group-goal-run.ts`, `group-task-state.ts`, `group-thread-usage.ts`, `process-room.ts`, `room-*.ts`, `team-*.ts` (`team-memory.ts`, `team-people.ts`, `team-backup.ts`, `team-connections.ts`, `team-coordination-rules.ts`, `team-library.ts`, `team-manifest.ts`), `server/agents-*.ts`, `docs/teams.md`, `docs/verification/room-coordination.md`, `team-setup.md` |
| Память (индивидуальная и командная) | `server/memory-store.ts`, `memory-entries.ts`, `memory-capture.ts`, `memory-dream.ts`, `memory-fact-checks.ts`, `memory-forget.ts`, `memory-freeze-restart.ts`, `memory-journal.ts`, `memory-move.ts`, `memory-organize.ts`, `memory-pressure.ts`, `memory-tidy.ts`, `memory-topics.ts`, `memory-upkeep.ts`, `team-memory.ts`, `team-memory-requests.ts`, `server/lending-memory*.ts`, `docs/memory.md`, `docs/verification/memory-layer.md` |
| Расписания (routines) | `server/routine-*.ts` (~40 файлов: `routine-schedules.ts`, `routine-cron-text.ts`, `routine-due.ts`, `routine-execution.ts`, `routine-occurrences.ts`, `routine-health.ts`, `routine-holds.ts`, `routine-ledger.ts`, `routine-lanes.ts`, `routine-input.ts`, …), `croner` (package.json), `docs/routine-schedules.md`, `docs/proactive-routines.md`, `docs/verification/routines.md`, `interval-restrictions.md` |
| Webhooks и триггеры приложений | `server/webhooks.ts`, `webhook-ingress.ts`, `webhook-requests.ts`, `webhook-address.ts`, `server/app-triggers.ts`, `app-trigger-host.ts`, `app-trigger-broker.ts`, `app-trigger-requests.ts`, `server/hooks/`, `docs/verification/channels.md`, `docs/self-hosting.md` (порт вебхуков = PORT+1 в фикстуре) |
| Инструменты/навыки (skills) | `server/mcp-skills.ts`, `server/skill-ownership/`, `server/skill-burger/`, `skills/`, `docs/verification/tool-selection.md`, `docs/presets.md` |
| Почта/каналы (Gmail, Slack, Telegram и др.) | `server/email/`, `server/composio*.ts`, `server/postiz/`, `server/meetings/`, `docs/verification/gmail-drafts.md`, `docs/verification/channels.md` |

## 8. Electron и обновления

- Точка входа: `electron/boot.mjs` → `electron/main.mjs` (окно, IPC, трей, меню, автообновление, `safeStorage`, `utilityProcess`, управление локальным сервером, Cloud/окна мест).
- Ключевые модули: `electron/menu.mjs` (меню приложения, локализация через `native-text.cjs`), `context-menu.mjs`, `system-tray.mjs`, `app-frame-guard.mjs`, `app-permissions.mjs`, `settings-file.mjs`, `preload` (см. `electron/*.cjs`, `bridge-contract.json`), `place-*.mjs`, `cloud-*.mjs`, `browser-pane-*.mjs`, `server-menu-places.mjs`, `lending-indicator.mjs`.
- Обновления приложения: `electron-updater` (`package.json#devDependencies`), `electron/updater.mjs`, `update-when-quiet*.mjs`, `updater-coordinator.mjs`, `updates-consent.mjs`, `server/desktop-updates.ts`, `server/update-check.ts`, `server/server-update.ts`, `server/engine-updates*.ts`, `server/engine-npm-update.ts`, `scripts/bundle-updater.mjs`, `electron-builder.yml` (publish-канал), `docs/verification/` (обновления описаны в `docs/self-hosting.md` раздел «Updating»).
- Локализация Electron: `electron/native-text.cjs` читает `native.*` из `src/locales/*.json`.

## 9. Серверное развёртывание, Docker, self-hosting

| Компонент | Файлы |
|---|---|
| CLI установки/запуска/обслуживания | `server/cli.ts`, `server/openmausbot.ts`, `server/headless/`, `docs/self-hosting.md` (2299 строк), `docs/headless-cli.md`, `docs/cli-onboarding.md`, `docs/deploy-vps.md`, `docs/byo-vps.md` |
| Docker-образ | `Dockerfile` (multi-stage: `edge` Caddy 2.10.2, `tunnel` cloudflared, `build` node:24-bookworm-slim с `ELECTRON_SKIP_BINARY_DOWNLOAD=1`, `runtime` node:24-bookworm-slim + tini + Chrome-зависимости; entrypoint `tini`; `HOME=/data`) |
| Compose | `compose.yaml` (корень), `deploy/docker-compose.yml`, `deploy/Caddyfile` (Caddy в одном network namespace терминирует TLS/аутентификацию на edge), `deploy/install.sh`, `deploy/update.sh`, `deploy/update-runner.sh`, `deploy/update-npm.sh`, `deploy/box/`, `deploy/fly/`, `deploy/podman/`, `deploy/local/`, `deploy/e2e/` |
| Обновление сервера | `server/server-update.ts`, `deploy/update*.sh`, `docs/self-hosting.md` (Updating) |
| Телеметрия/приватность | `docs/analytics.md`, `src/lib/analytics.ts`, `src/lib/analytics-allowlist.ts`, `src/lib/usage-data.ts`, `server/daily-checkin.ts`, `server/composio.ts` (PostHog); переключатели `privacy.offTheGrid`, `privacy.usageData`, `privacy.dailyCheckin` в `config.json`; переменные `OMB_OFF_THE_GRID`, `OMB_TELEMETRY`, `DO_NOT_TRACK`, `OMB_DAILY_CHECKIN` |
| Аналитика/учёт расходов | `server/usage-ledger.ts`, `server/usage-attribution.ts`, `server/usage-trace/`, `server/group-thread-usage.ts`, `docs/analytics.md`, `docs/verification/usage-ledger.md`, `spend-cap.md` |
| Enterprise-слой | `server/enterprise.ts` (единственная точка подключения), `enterprise/` (source-available), `server/brand.ts` (`whitelabel`), `docs/enterprise-license.md` отсутствует (см. `docs/verification/enterprise-license.md`) |

## 10. Ключевые выводы для дальнейшей работы

1. Ядро модульное: движки — драйверы (`server/drivers/`), внешние сервисы — MCP-клиенты (`server/mcp-*.ts`), провайдеры — `openai-compat`/`customAcp` инстансы. Российские провайдеры и коннекторы можно добавлять без переписывания ядра.
2. Все пользовательские строки UI — в `src/locales/*.json`; серверные строки — `server.*` (через `server/server-lines.ts`), меню Electron — `native.*` (`electron/native-text.cjs`).
3. Секреты: `config.json` (plaintext на сервере), `credentials.bin` + `safeStorage` (desktop), Vault (`vault:<id>`), sealed MCP OAuth. Для российских сервисов нужно предусмотреть OAuth/токены через эти же механизмы.
4. Телеметрия включается по умолчанию для usage data (PostHog) и daily check-in; для российского продукта и приватности — отключать/заменять на этапе ребрендинга (переменные `OMB_OFF_THE_GRID=1`, `OMB_TELEMETRY=0`, `OMB_DAILY_CHECKIN=0` или настройки по умолчанию).
5. Верификация — через `scripts/control-omb.ts` (изолированная фикстура с фейковым движком, отдельные порты и временный HOME), без живых данных пользователя.

## Архитектурные требования Open_Ru_bot (зафиксировано на этапе 4.2, реализация — этапы 5–12)

> Требования зафиксированы в документации по решению владельца. На этапе 4.2 они **не реализуются**; этапы 5+ не начинались.

### 1. Варианты развёртывания

1. **Desktop (Windows)** — настольное приложение Electron с локальным сервером и локальным хранением данных; установщик без обязательных внешних сервисов.
2. **Self-hosted VPS/VDS (Linux)** — сервер 24/7 без Electron и графического интерфейса: Ubuntu 22.04/24.04; запуск в Docker/Compose и без Docker через systemd; обратный прокси Nginx и HTTPS; собственный домен; аутентификация пользователей; резервное копирование и восстановление; безопасное обновление; работа агентов 24/7. Российские хостинги: HOSTKEY, Timeweb Cloud, Selectel, REG.RU и др.
3. **Hybrid** — настольный клиент (Windows) подключается к удалённому серверу Open_Ru_bot (VPS/VDS) с собственным хранением данных на сервере.

### 2. Российские ИИ-провайдеры

Yandex AI Studio / YandexGPT, GigaChat, Cloud.ru Foundation Models, MTS AI, T-Bank AI Studio, AITunnel, ProxyAPI, Polza.AI, RouterAI, NeuralDeep. По каждому провайдеру — проверять официальную документацию; **не считать все API OpenAI-совместимыми**, для несовместимых предусматривать отдельный адаптер/драйвер.

### 3. Зарубежные провайдеры

DeepSeek, Qwen, Kimi, MiniMax, GLM, Mistral, OpenRouter, Groq, OpenAI, Gemini, Anthropic.

### 4. Универсальное подключение моделей через интерфейс

Пользователь добавляет провайдера/модель через UI без изменения кода: название, Base URL, API Key, id модели, размер контекста, поддержка стриминга, вызов инструментов, мультимодальность, лимиты расходов.

### 5. Агентские движки

Mistral Vibe, Codex, Kimi CLI, Qwen Code, MiniMax Code, Hermes Agent, Pi Agent, а также ACP-совместимые движки. Использование подписок и авторизации — только там, где это официально разрешено.

### 6. Принципы архитектуры

- отсутствие обязательной привязки к одному ИИ-провайдеру;
- раздельные модели для агентов (у каждого агента может быть своя модель);
- безопасное хранение API-ключей и секретов;
- работа без зарубежных провайдеров;
- отсутствие обязательной подписки на платформу;
- отсутствие обязательных локальных LLM/GPU;
- независимость от закрытой облачной инфраструктуры upstream;
- собственное хранение данных и истории бесед.

### Целевая схема (ASCII)

```
Windows (desktop) / Браузер / Мобильный
                    |
        Локальный сервер или VPS (Ubuntu, Docker/systemd, Nginx/HTTPS)
                    |
        Управление ИИ-агентами (агентские движки, ACP)
                    |
   Российские провайдеры / Зарубежные провайдеры / Агентские движки
                    |
   MCP-коннекторы: Яндекс, GigaChat, Контур, МойСклад, Битрикс24,
   amoCRM, 1С, Collabis, Telegram, MAX, VK, Почта
```
