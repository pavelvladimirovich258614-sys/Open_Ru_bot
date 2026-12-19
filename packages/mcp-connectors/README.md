# AgentSfera MCP-коннекторы

Пакет `agentsfera-mcp-connectors` — независимые MCP-серверы для российских сервисов (этап 6 дорожной карты). Коннекторы: Telegram, MAX, VK, Битрикс24, МойСклад, amoCRM, Яндекс Трекер, Яндекс Диск, Яндекс Метрика, ЮKassa, YCLIENTS. Все серверы работают по stdio через FastMCP (Python 3.12), секреты берутся только из переменных окружения.

## Архитектура

- `src/agentsfera_mcp/runtime.py` — общий runtime: чтение переменных окружения, редактирование секретов, HTTP-клиент httpx с таймаутами (connect 5 с, read 30 с) и User-Agent `AgentSfera-MCP/1.0`, превращение ошибок API и сети в понятные ошибки инструментов, создание FastMCP-сервера с едиными настройками.
- `src/agentsfera_mcp/telegram/` — коннектор Telegram Bot API: `client.py` (HTTP-слой), `format.py` (компактные ответы), `server.py` (инструменты), `__main__.py` (запуск по stdio).
- `src/agentsfera_mcp/template/` — рабочий скелет нового коннектора.
- Один коннектор — один пакет в `src/agentsfera_mcp/`, один MCP-сервер на интеграцию. Коннекторы не импортируют друг друга, только `agentsfera_mcp.runtime`.

Каждый инструмент возвращает компактный JSON-текст (`json.dumps(..., ensure_ascii=False)`). Ошибки возвращаются как ошибка инструмента MCP (`ToolError`) с текстом, по которому модель или пользователь понимает, что исправить.

## Инструменты Telegram

| Инструмент | Метод Bot API | Аннотации | Результат |
| --- | --- | --- | --- |
| `telegram_get_me` | `getMe` | readOnly | `id`, `is_bot`, имя, `username`, `can_join_groups`, `can_read_all_group_messages` |
| `telegram_send_message` | `sendMessage` | destructiveHint=false, openWorldHint=true | `message_id`, `chat`, `date` |
| `telegram_get_chat` | `getChat` | readOnly | `id`, `type`, `title`, `username` |
| `telegram_get_updates` | `getUpdates` | readOnly | `count`, `updates` (`update_id`, `kind`, `summary`), `next_offset` |

`telegram_send_message` принимает `chat_id` (числовой id или публичный `@username`), `text` (1–4096 символов), `parse_mode` (`HTML`, `MarkdownV2` или не задан), `disable_notification`, `disable_web_page_preview`. Загрузка файлов и документов в этот срез не входит.

## Инструменты MAX

| Инструмент | Назначение | Аннотации |
| --- | --- | --- |
| `max_get_me` | информация о боте (getMe) | readOnly |
| `max_send_message` | сообщение пользователю (`user_id`) или в чат (`chat_id`), текст 1–4000 символов, `notify`, `format` (markdown/html) | destructiveHint=false, openWorldHint=true |
| `max_get_chat` | информация о чате (getChat) | readOnly |
| `max_get_chat_members` | участники чата (нужны права администратора) | readOnly |
| `max_get_updates` | long polling по `marker` с компактной сводкой (для разработки и тестирования) | readOnly |

Base URL по официальной документации — `https://platform-api2.max.ru`, токен передаётся в заголовке `Authorization` без `Bearer`. Переменные: `MAX_BOT_TOKEN` (обязательна), `MAX_API_BASE` (для тестового шлюза).

## Инструменты VK

| Инструмент | Назначение | Аннотации |
| --- | --- | --- |
| `vk_get_me` | профиль владельца токена (`users.get`) | readOnly |
| `vk_get_user` | профили пользователей по id | readOnly |
| `vk_send_message` | отправка сообщения (`messages.send`, `peer_id`/`user_id`, `random_id` генерируется автоматически, текст до 9000 символов) | destructiveHint=false, openWorldHint=true |
| `vk_get_group` | информация о сообществе (`groups.getById`) | readOnly |

Base URL — `https://api.vk.ru/method`, версия API по умолчанию `5.199`, токен передаётся в заголовке `Authorization: Bearer` и в теле формы `v`. Переменные: `VK_ACCESS_TOKEN` (обязательна), `VK_API_VERSION`, `VK_API_BASE`.

## Инструменты Битрикс24

| Инструмент | Назначение | Аннотации |
| --- | --- | --- |
| `bitrix24_get_profile` | профиль пользователя webhook | readOnly |
| `bitrix24_list_deals` | список сделок (`crm.deal.list`, до 50 за страницу) | readOnly |
| `bitrix24_get_deal` | сделка по ID (`crm.deal.get`) | readOnly |
| `bitrix24_list_tasks` | список задач (`tasks.task.list`) | readOnly |
| `bitrix24_create_lead` | создание лида (`crm.lead.add`) | destructiveHint=false, openWorldHint=true |

Переменная `BITRIX24_WEBHOOK_URL` — URL входящего webhook вида `https://portal.example/rest/USER_ID/CODE/`; URL является секретом и редактируется из всех ошибок и результатов. OAuth не поддерживается в этом срезе; используется классический webhook-конверт `.json` (методы REST 3.0 `/rest/api/` пока не применяются).

## Инструменты МойСклад

| Инструмент | Назначение | Аннотации |
| --- | --- | --- |
| `moysklad_get_employee` | контекст сотрудника (`/context/employee`) | readOnly |
| `moysklad_list_products` | товары (`/entity/product`, поиск, до 100) | readOnly |
| `moysklad_get_stock` | остатки (`/report/stock/all`, суммарно по складам) | readOnly |
| `moysklad_list_counterparties` | контрагенты (`/entity/counterparty`, поиск, до 100) | readOnly |

Переменные: `MOYSKLAD_TOKEN` (обязательна, `Authorization: Bearer`), `MOYSKLAD_API_BASE` (по умолчанию `https://api.moysklad.ru/api/remap/1.2`). Клиент отправляет `Accept-Encoding: gzip` (требование API). Коннектор только читает данные и не создаёт документы.

## Инструменты amoCRM

Только чтение: `amocrm_get_account`, `amocrm_list_leads`, `amocrm_get_lead`, `amocrm_list_pipelines`, `amocrm_list_contacts`. Переменные: `AMOCRM_BASE_URL` (адрес портала, HTTPS), `AMOCRM_ACCESS_TOKEN` (долгосрочный токен интеграции, `Authorization: Bearer`).

## Инструменты Яндекс Трекера

`yandex_tracker_get_myself`, `yandex_tracker_list_issues`, `yandex_tracker_get_issue`, `yandex_tracker_create_issue`, `yandex_tracker_list_queues`. Переменные: `YANDEX_TRACKER_TOKEN` (OAuth-токен), `YANDEX_TRACKER_ORG_ID` (обязателен), необязательные `YANDEX_TRACKER_ORG_HEADER` (`X-Org-ID` по умолчанию или `X-Cloud-Org-ID`), `YANDEX_TRACKER_AUTH_SCHEME` (`OAuth` или `Bearer`), `YANDEX_TRACKER_API_BASE` (по умолчанию `https://api.tracker.yandex.net/v3`).

## Инструменты Яндекс Диска

Только чтение: `yandex_disk_get_disk_info`, `yandex_disk_list`, `yandex_disk_get_resource_meta`, `yandex_disk_get_download_link` (возвращает ссылку, содержимое не скачивается). Переменные: `YANDEX_DISK_TOKEN` (OAuth, заголовок `Authorization: OAuth <токен>`), `YANDEX_DISK_API_BASE` (по умолчанию `https://cloud-api.yandex.net/v1/disk`).

## Инструменты Яндекс Метрики

Только чтение: `yandex_metrica_list_counters`, `yandex_metrica_get_counter`, `yandex_metrica_list_goals`, `yandex_metrica_get_stats` (`/stat/v1/data`: метрики до 20, измерения до 10, даты `YYYY-MM-DD`/`today`/`yesterday`/`ndaysAgo`, лимит до 100). Переменные: `YANDEX_METRICA_TOKEN` (OAuth), `YANDEX_METRICA_API_BASE` (по умолчанию `https://api-metrika.yandex.net`).

## Инструменты ЮKassa

Только чтение: `yookassa_get_payment`, `yookassa_list_payments`, `yookassa_get_refund`, `yookassa_list_refunds` (платежи и возвраты не создаются). Переменные: `YOOKASSA_SHOP_ID`, `YOOKASSA_SECRET_KEY` (HTTP Basic), необязательный `YOOKASSA_API_BASE` (по умолчанию `https://api.yookassa.ru/v3`).

## Инструменты YCLIENTS

Только чтение: `yclients_list_companies`, `yclients_get_company`, `yclients_list_staff`, `yclients_list_services`, `yclients_list_records`. Переменная `YCLIENTS_PARTNER_TOKEN` (JWT, `Authorization: Bearer <token>`), необязательный `YCLIENTS_USER_TOKEN` для legacy-заголовка `Bearer <partner>, User <user>`, необязательный `YCLIENTS_API_BASE` (по умолчанию `https://partner-api.yclients.ru/api/v1`).

## Переменные окружения

| Переменная | Обязательна | По умолчанию | Назначение |
| --- | --- | --- | --- |
| `TELEGRAM_BOT_TOKEN` | да | — | токен бота, выданный `@BotFather` |
| `TELEGRAM_API_BASE` | нет | `https://api.telegram.org` | базовый URL Bot API для тестового шлюза или прокси |
| `MAX_BOT_TOKEN` | да (MAX) | — | токен бота MAX for Business |
| `MAX_API_BASE` | нет | `https://platform-api2.max.ru` | базовый URL MAX Bot API |
| `VK_ACCESS_TOKEN` | да (VK) | — | токен доступа VK с нужными правами (например, `messages`) |
| `VK_API_VERSION` | нет | `5.199` | версия VK API |
| `VK_API_BASE` | нет | `https://api.vk.ru/method` | базовый URL методов VK API |
| `BITRIX24_WEBHOOK_URL` | да (Битрикс24) | — | URL входящего webhook (секрет, не логируется) |
| `MOYSKLAD_TOKEN` | да (МойСклад) | — | токен доступа JSON API 1.2 |
| `MOYSKLAD_API_BASE` | нет | `https://api.moysklad.ru/api/remap/1.2` | базовый URL API МойСклад |
| `AMOCRM_BASE_URL` | да (amoCRM) | — | адрес портала amoCRM (`https://example.amocrm.ru`) |
| `AMOCRM_ACCESS_TOKEN` | да (amoCRM) | — | долгосрочный токен доступа amoCRM |
| `YANDEX_TRACKER_TOKEN` | да (Трекер) | — | OAuth-токен Яндекс Трекера |
| `YANDEX_TRACKER_ORG_ID` | да (Трекер) | — | ID организации Яндекс Трекера |
| `YANDEX_TRACKER_ORG_HEADER` | нет | `X-Org-ID` | `X-Org-ID` или `X-Cloud-Org-ID` |
| `YANDEX_DISK_TOKEN` | да (Диск) | — | OAuth-токен Яндекс Диска |
| `YANDEX_METRICA_TOKEN` | да (Метрика) | — | OAuth-токен Яндекс Метрики |
| `YOOKASSA_SHOP_ID` | да (ЮKassa) | — | идентификатор магазина shopId |
| `YOOKASSA_SECRET_KEY` | да (ЮKassa) | — | секретный ключ магазина |
| `YCLIENTS_PARTNER_TOKEN` | да (YCLIENTS) | — | токен партнёра |
| `YCLIENTS_USER_TOKEN` | нет | — | токен пользователя для legacy-авторизации |
| `EXAMPLE_API_TOKEN` | для шаблона | — | пример токена в шаблоне |
| `EXAMPLE_API_BASE` | нет | `https://api.example.invalid` | пример базового URL в шаблоне |

Токен читается лениво, при первом вызове инструмента: сервер стартует и отвечает на `initialize`/`tools/list` даже без токена, а вызов инструмента возвращает понятную ошибку с именем недостающей переменной.

## Запуск из приложения

Из репозитория, без установки:

```json
{
  "mcpServers": {
    "agentsfera-telegram": {
      "command": "python",
      "args": ["-m", "agentsfera_mcp.telegram"],
      "env": {
        "PYTHONPATH": "D:\\AI\\OpenMausBot-RU\\packages\\mcp-connectors\\src",
        "TELEGRAM_BOT_TOKEN": "<токен из @BotFather>"
      }
    }
  }
}
```

После установки пакета (`pip install packages/mcp-connectors`) доступна консольная команда `agentsfera-mcp-telegram`, запускающая тот же stdio-сервер. Ручная проверка из терминала: `python -m agentsfera_mcp.telegram` (обмен идёт по stdin/stdout, служебные сообщения — в stderr; баннер FastMCP отключён, в том числе потому, что он вызывает проверку обновлений на PyPI).

## Как добавить новый коннектор

1. Скопируйте каталог `src/agentsfera_mcp/template/` в `src/agentsfera_mcp/<service>/`.
2. В `client.py` переименуйте `ExampleClient`, `EXAMPLE_API_TOKEN`, `EXAMPLE_API_BASE`, `DEFAULT_API_BASE`; замените методы на вызовы реального API. Токен передавайте в заголовке, если API это позволяет; ошибки формируйте через `api_error`/`network_error` с `secrets=[...]`.
3. В `server.py` задайте `SERVER_NAME` (`agentsfera-<service>`), `INSTRUCTIONS`, имена инструментов с префиксом `<service>_`, аргументы через `Annotated[..., Field(...)]` и аннотации `ToolAnnotations` (`readOnlyHint`, `destructiveHint`, `openWorldHint`).
4. Оставьте `__main__.py` с `mcp.run(transport="stdio")` и добавьте при желании console script в `[project.scripts]`.
5. Добавьте тесты с локальным fake-сервером на `127.0.0.1` (образец — `tests/fake_telegram.py`) и опишите инструменты в этой таблице.

## Безопасность

- Секреты — только из переменных окружения; в файлах пакета и в репозитории они не хранятся.
- Секреты не пишутся в логи, не возвращаются в результатах инструментов и не попадают в тексты ошибок: `redact` заменяет вхождения на `***`, через него проходят все сообщения `api_error` и `network_error`.
- В Telegram токен является частью пути URL (`/bot<token>/<method>`), поэтому HTTP-клиент не следует редиректам, а исключения httpx редактируются. Не включайте отладочное логирование HTTP-запросов.
- Ошибки называют причину и следующий шаг: например, `Telegram API error 401: Unauthorized (check TELEGRAM_BOT_TOKEN)`.
- Баннер FastMCP отключён при запуске: в FastMCP 3.2.0 его отрисовка вызывает проверку обновлений на PyPI. Коннекторы не делают внешних запросов, кроме обращений к API сервиса.
- Коннектор не принимает пути к локальным файлам и не читает их; загрузка документов отложена до отдельного решения.

## Тесты

Из корня репозитория:

```
PYTHONPATH=packages/mcp-connectors/src python -m pytest packages/mcp-connectors/tests -q
```

Можно и без `PYTHONPATH`: `python -m pytest packages/mcp-connectors/tests` (в `pyproject.toml` задано `pythonpath = ["src"]`).

Тесты полностью офлайн: локальный fake-сервер Telegram Bot API слушает `127.0.0.1` на случайном порту, проверяет путь `/bot<TOKEN>/<method>`, тело JSON и User-Agent, отдаёт ответы в формате Telegram. Покрыты: помощники runtime, ошибки 400/401/429/502 и сетевая ошибка (токен не попадает в текст), отсутствие токена, все четыре инструмента, валидация аргументов и аннотации, шаблон, а также smoke-тест запуска `python -m agentsfera_mcp.telegram` по stdio через MCP-клиент.
