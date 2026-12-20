<p align="center">
  <img src="docs/assets/openrubot-banner.svg" alt="Open_Ru_bot — открытая платформа ИИ-агентов" width="100%">
</p>

# Open_Ru_bot (Open_Ru_bot)

**Открытая платформа ИИ-агентов для работы и бизнеса: своя команда ботов в чат-интерфейсе, на вашей машине или на вашем сервере.**

[Репозиторий](https://github.com/pavelvladimirovich258614-sys/Open_Ru_bot) · [Wiki](https://github.com/pavelvladimirovich258614-sys/Open_Ru_bot/wiki) · [Releases](https://github.com/pavelvladimirovich258614-sys/Open_Ru_bot/releases) · [Issues](https://github.com/pavelvladimirovich258614-sys/Open_Ru_bot/issues)

> Рабочее название продукта — **«Open_Ru_bot»** (латинское написание Open_Ru_bot, технический идентификатор `openrubot`). Название используется до проверки товарных знаков.

Open_Ru_bot — российская редакция открытого проекта [OpenMausBot](https://github.com/milind-soni/OpenMausBot) (лицензия Apache 2.0). Каждый бот в списке слева — настоящий агент со своей моделью, памятью беседы, инструментами и доступом к подключённым сервисам. С ним общаются как с сотрудником: ставят задачи, смотрят ход работы, подтверждают важные действия.

**Статус сборки:** ранняя рабочая сборка. Установщики не подписаны цифровым сертификатом — операционная система может показать предупреждение. Автоматические обновления отключены до первого проверенного релиза; обновления будут публиковаться в собственном канале GitHub Releases этого репозитория.

## Что уже есть

- **Своя модель для каждого бота.** Локальные CLI-движки (Claude, Codex, Kimi и другие ACP-совместимые), Grok Build, а также OpenAI-совместимые провайдеры и пользовательские API-интеграции. Ключи и настройки хранятся локально.
- **Локальный сервер.** Один процесс на `127.0.0.1` (или на вашем сервере) управляет агентами, историей бесед и инструментами. Данные хранятся в `~/.openrubot` (Windows: `%USERPROFILE%\.openrubot`).
- **Навыки и автоматизации.** Каталог готовых сценариев и «Конструктор навыков» для сборки собственных действий без программирования.
- **MCP-коннекторы и инструменты.** Подключение внешних MCP-серверов и сервисов, работа с браузером и компьютером.
- **Русский интерфейс.** Все 19 языковых пакетов сохранены, русская локализация — 100 % (см. `project-reports/STAGE_02_LOCALIZATION.md`).

## Провайдеры моделей

В разделе **Настройки → AI → Провайдеры** можно подключить собственного OpenAI-совместимого провайдера без изменения кода: название, Base URL, API-ключ, ID моделей, контекстное окно, вызов инструментов, ввод изображений, потоковые ответы и лимиты расходов.

Проверенные российские пресеты (OpenAI-совместимые):

- Yandex AI Studio — `https://ai.api.cloud.yandex.net/v1` (API-ключ сервисного аккаунта, модель в формате `gpt://<folder_id>/yandexgpt/latest`);
- GigaChat — `https://api.giga.chat/v1` (ключ авторизации автоматически обменивается на короткоживущий access token);
- Cloud.ru Foundation Models — `https://foundation-models.api.cloud.ru/v1`;
- AITunnel — `https://api.aitunnel.ru/v1`;
- ProxyAPI — `https://api.proxyapi.ru/v1`;
- Polza.AI — `https://polza.ai/api/v1`;
- RouterAI — `https://routerai.ru/api/v1`;
- NeuralDeep — `https://api.neuraldeep.ru/v1`.

MTS Cotype (разворачивается у заказчика, публичного URL нет) и T-Bank AI Studio (нет публичной документации API) будут добавлены после появления официальных документов. Зарубежные провайдеры и агентские движки (Codex, Kimi CLI, Qwen Code, MiniMax Code, Mistral Vibe, Hermes Agent, Pi Agent, произвольный ACP) доступны через существующие драйверы.

## MCP-коннекторы

В каталоге [`packages/mcp-connectors/`](packages/mcp-connectors/README.md) — независимые MCP-серверы на Python 3.12 и FastMCP: общий runtime, шаблон нового коннектора и 11 готовых коннекторов — **Telegram, MAX, VK, Битрикс24, МойСклад, amoCRM, Яндекс Трекер, Яндекс Диск, Яндекс Метрика, ЮKassa, YCLIENTS**. Секреты берутся только из переменных окружения и не попадают в логи и результаты инструментов.

В интерфейсе откройте **Плагины → MCP → Российские сервисы (MCP)**: укажите токен в карточке сервиса, и приложение само добавит MCP-сервер, проверит инструменты и включит его.

## Приватность и внешние сервисы по умолчанию

В этой редакции по умолчанию **выключены**:

- отправка аналитики и телеметрии (PostHog, ежедневные отчёты, аналитика десктопа);
- объявления, спонсорские и рекламные блоки;
- обращения к закрытой облачной инфраструктуре upstream (аккаунт Cloud, доставка отчётов разработчику);
- автоматическая проверка и установка обновлений с upstream-репозитория.

Приложение сохраняет основные возможности без доступа к сервисам разработчика. Пользовательские API, MCP-коннекторы и подключения к облачным моделям не блокируются. Каталог `models.dev` остаётся необязательным источником данных о моделях. Все переключатели можно включить явно в настройках или переменными окружения (`OMB_*`).

Подробности — в `project-reports/EXTERNAL_SERVICES_AUDIT.md`.

## Установка и запуск из исходников

Требуется Node.js 24+ и pnpm 10+.

```bash
pnpm install
pnpm build           # веб-интерфейс (dist/)
pnpm build:server    # сервер (dist-server/)
pnpm dev:server      # локальный сервер разработки
pnpm dev             # веб-интерфейс разработки (Vite)
```

Проверки:

```bash
pnpm i18n:check      # целостность каталогов локализации
pnpm lint            # oxlint
pnpm typecheck       # TypeScript
pnpm check:electron  # проверка Electron-модулей
pnpm exec vitest run src/locales server/brand.test.ts server/data-dir-migration.test.ts
node --test electron/userdata-migration.node-test.mjs electron/companion-settings.node-test.mjs
node --test electron/updater.test.mjs
```

Сборка настольного приложения выполняется через `electron-builder` (конфигурация `electron-builder.yml`: `appId com.openrubot.app`, продукт `Open_Ru_bot`, артефакты `Open_Ru_bot-<версия>-<арх>.*`).

Правила изолированной проверки сервера и бесед — в `docs/verification/README.md`. Никогда не проверяйте изменения на рабочей копии данных пользователя.

## Развёртывание на сервере (Ubuntu 22.04/24.04)

Сервер может работать круглосуточно на собственном VPS/VDS без Electron и без лицензионного ключа: **Docker Compose + Caddy** (`compose.yaml`, `deploy/docker-compose.yml`) или **systemd + Nginx** (`deploy/ubuntu/install-systemd.sh`, `backup.sh`, `restore.sh`, `update.sh` с откатом). Настольное приложение Windows подключается к такому серверу как клиент (режим Hybrid). Пошаговое руководство на русском с командами, портами, файрволом, резервным копированием и обновлением — в [`docs/deployment-ubuntu.md`](docs/deployment-ubuntu.md) и [wiki/Deployment.md](wiki/Deployment.md).

## Данные пользователя и переход со старой версии

Каталог данных по умолчанию — `~/.openrubot`. При первом запуске новой версии, если каталог `~/.openrubot` ещё пуст, а рядом есть каталог предыдущей версии (`~/.openmausbot` или более старый `~/.opengrokbot`), сервер **копирует** его в `~/.openrubot`:

- исходный каталог остаётся на месте как резервная копия и не изменяется;
- существующие данные в `~/.openrubot` никогда не перезаписываются;
- копия сначала собирается во временном каталоге рядом и переименовывается только после успешного завершения;
- в новый каталог записывается отметка `brand-migration.json` (`from`, `to`, `at`, `mode: "copy"`, `sourceKept: true`);
- откат удаляет только созданную миграцией копию (`rollbackDataDir`) и не затрагивает исходные данные; можно также задать `OMB_DATA_DIR` со старым каталогом.

Настольное приложение аналогично переносит каталог `userData` (`OpenMausBot` → `Open_Ru_bot`) копированием с сохранением исходного каталога. Хранилище сопряжённых устройств companion использует `~/.openrubot-companion`, сохраняя старый `~/.openmausbot-companion` до появления нового.

Переменные окружения `OMB_*`, HTTP API, протоколы MCP/ACP, форматы баз данных и существующие файлы конфигурации сохранены для совместимости. Протокол глубоких ссылок — `openrubot://`; старый `openmausbot://` принимается как алиас.

## Лицензия и атрибуция

Код распространяется по лицензии [Apache License 2.0](LICENSE). Исходный проект — OpenMausBot, Copyright 2026 Milind Soni and OpenMausBot contributors. Атрибуция сторонних компонентов и уведомление об изменениях — в [NOTICE](NOTICE) и каталоге [`third_party/`](third_party/). Названия OpenMausBot/MausBot и исходный маскот являются товарными знаками Supamaus Software Private Limited и в этой редакции не используются; собственный бренд «Open_Ru_bot» — рабочее название (см. `project-reports/BRAND_GUIDELINES.md`).

## Репозиторий, вики и релизы

Это отдельный независимый проект «Open_Ru_bot» (не GitHub-форк): исходная кодовая база OpenMausBot распространяется под Apache 2.0, атрибуция сохранена в [NOTICE](NOTICE). Материалы проекта:

- [Wiki](https://github.com/pavelvladimirovich258614-sys/Open_Ru_bot/wiki) — руководства по установке, провайдерам, MCP-коннекторам, обновлениям и развёртыванию; исходники страниц лежат в `wiki/`.
- [Releases](https://github.com/pavelvladimirovich258614-sys/Open_Ru_bot/releases) — сборки и заметки к релизам; автообновления используют канал этого репозитория.
- [Issues](https://github.com/pavelvladimirovich258614-sys/Open_Ru_bot/issues) — обратная связь и ошибки.
- Новые релизы upstream OpenMausBot отслеживаются workflow «Upstream release watch»: в Releases появляется предварительный релиз `upstream-*`, а в Issues — задача на синхронизацию (автоматическая замена приложения upstream-сборкой не выполняется).

## Документация проекта

- `project-reports/STAGE_04_REBRANDING.md` — отчёт о ребрендинге;
- `project-reports/BRAND_GUIDELINES.md` — правила бренда и визуальный стиль;
- `project-reports/EXTERNAL_SERVICES_AUDIT.md` — аудит внешних сервисов и приватности;
- `project-reports/BRAND_TEST_RESULTS.md` — результаты проверок;
- `project-reports/PROGRESS.md` — журнал выполнения этапов;
- `project-reports/PROJECT_ROADMAP.md` — план развития и архитектурные требования;
- `docs/localization-ru.md` — глоссарий и правила русской локализации;
- `docs/verification/README.md` — как безопасно проверять изменения.

Вопросы и сообщения об ошибках — в GitHub Issues этого репозитория: <https://github.com/pavelvladimirovich258614-sys/Open_Ru_bot/issues>.
