# MCP-коннекторы

Пакет [`packages/mcp-connectors/`](https://github.com/pavelvladimirovich258614-sys/AgentSfera/tree/main/packages/mcp-connectors) содержит независимые MCP-серверы на Python 3.12 и FastMCP.

## Telegram

Инструменты: `telegram_get_me`, `telegram_send_message`, `telegram_get_chat`, `telegram_get_updates`.

Переменные окружения:

- `TELEGRAM_BOT_TOKEN` — токен бота из @BotFather (обязателен, читается лениво);
- `TELEGRAM_API_BASE` — базовый URL Bot API (по умолчанию `https://api.telegram.org`, для тестового шлюза).

Подключение как пользовательского MCP-сервера:

```json
{
  "mcpServers": {
    "agentsfera-telegram": {
      "command": "python",
      "args": ["-m", "agentsfera_mcp.telegram"],
      "env": {
        "PYTHONPATH": "<путь к репозиторию>/packages/mcp-connectors/src",
        "TELEGRAM_BOT_TOKEN": "<токен из @BotFather>"
      }
    }
  }
}
```

## MAX

Инструменты: `max_get_me`, `max_send_message`, `max_get_chat`, `max_get_chat_members`, `max_get_updates`. Переменные: `MAX_BOT_TOKEN`, `MAX_API_BASE` (по умолчанию `https://platform-api2.max.ru`). Токен передаётся в заголовке `Authorization` без `Bearer`; текст сообщения до 4000 символов; для членов чата нужны права администратора; long polling рекомендован MAX для разработки и тестирования.

## VK

Инструменты: `vk_get_me`, `vk_get_user`, `vk_send_message`, `vk_get_group`. Переменные: `VK_ACCESS_TOKEN`, `VK_API_VERSION` (по умолчанию `5.199`), `VK_API_BASE` (по умолчанию `https://api.vk.ru/method`). Токен передаётся в заголовке `Authorization: Bearer`; для `messages.send` нужно право `messages` и сообщество; `random_id` генерируется автоматически; текст до 9000 символов.

## Битрикс24

Инструменты: `bitrix24_get_profile`, `bitrix24_list_deals`, `bitrix24_get_deal`, `bitrix24_list_tasks`, `bitrix24_create_lead`. Переменная `BITRIX24_WEBHOOK_URL` — URL входящего webhook; он является секретом и не попадает в ошибки. Методы — классический webhook-конверт `.json` (REST 3.0 `/rest/api/` пока не используется).

## МойСклад

Инструменты (только чтение): `moysklad_get_employee`, `moysklad_list_products`, `moysklad_get_stock`, `moysklad_list_counterparties`. Переменные: `MOYSKLAD_TOKEN`, `MOYSKLAD_API_BASE` (по умолчанию `https://api.moysklad.ru/api/remap/1.2`). Клиент отправляет `Accept-Encoding: gzip`; остатки — суммарно по складам; запись документов не выполняется.

## amoCRM, Яндекс Трекер, Яндекс Диск, Яндекс Метрика, ЮKassa, YCLIENTS

- **amoCRM:** `amocrm_get_account`, `amocrm_list_leads`, `amocrm_get_lead`, `amocrm_list_pipelines`, `amocrm_list_contacts` (только чтение). Переменные: `AMOCRM_BASE_URL`, `AMOCRM_ACCESS_TOKEN`.
- **Яндекс Трекер:** `yandex_tracker_get_myself`, `yandex_tracker_list_issues`, `yandex_tracker_get_issue`, `yandex_tracker_create_issue`, `yandex_tracker_list_queues`. Переменные: `YANDEX_TRACKER_TOKEN`, `YANDEX_TRACKER_ORG_ID`, необязательные `YANDEX_TRACKER_ORG_HEADER`, `YANDEX_TRACKER_AUTH_SCHEME`.
- **Яндекс Диск:** `yandex_disk_get_disk_info`, `yandex_disk_list`, `yandex_disk_get_resource_meta`, `yandex_disk_get_download_link` (только чтение и ссылка, без скачивания). Переменная: `YANDEX_DISK_TOKEN` (заголовок `Authorization: OAuth`).
- **Яндекс Метрика:** `yandex_metrica_list_counters`, `yandex_metrica_get_counter`, `yandex_metrica_list_goals`, `yandex_metrica_get_stats` (только чтение). Переменная: `YANDEX_METRICA_TOKEN` (`Authorization: OAuth`).
- **ЮKassa:** `yookassa_get_payment`, `yookassa_list_payments`, `yookassa_get_refund`, `yookassa_list_refunds` (только чтение, платежи не создаются). Переменные: `YOOKASSA_SHOP_ID`, `YOOKASSA_SECRET_KEY`.
- **YCLIENTS:** `yclients_list_companies`, `yclients_get_company`, `yclients_list_staff`, `yclients_list_services`, `yclients_list_records` (только чтение). Переменная `YCLIENTS_PARTNER_TOKEN` (JWT), `YCLIENTS_USER_TOKEN` необязателен для legacy-авторизации.

В интерфейсе АгентСфера эти и остальные коннекторы доступны как карточки **Плагины → MCP → Российские сервисы (MCP)**: введите токен, приложение добавит MCP-сервер, проверит инструменты и включит его.

## Новый коннектор

Скопируйте `packages/mcp-connectors/src/agentsfera_mcp/template/`, переименуйте клиент и инструменты с префиксом `<service>_`, добавьте тесты с локальным fake-сервером на 127.0.0.1. Подробности — в `packages/mcp-connectors/README.md`.

## Безопасность

- секреты только из переменных окружения;
- редакция секретов в ошибках и результатах;
- запрет редиректов HTTP-клиента;
- коннектор не читает локальные файлы;
- сервер не делает внешних запросов, кроме API сервиса (баннер FastMCP с проверкой PyPI отключён).

## План

Следующие коннекторы: 1С, Яндекс Почта, Яндекс Вебмастер, Яндекс Wordstat, Яндекс Карты/Бизнес, 2ГИС, Avito, Kaiten, ПланФикс, SpeechKit, GitFlic/GitVerse и др.
