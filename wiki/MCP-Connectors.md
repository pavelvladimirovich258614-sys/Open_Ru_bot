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

## Новый коннектор

Скопируйте `packages/mcp-connectors/src/agentsfera_mcp/template/`, переименуйте клиент и инструменты с префиксом `<service>_`, добавьте тесты с локальным fake-сервером на 127.0.0.1. Подробности — в `packages/mcp-connectors/README.md`.

## Безопасность

- секреты только из переменных окружения;
- редакция секретов в ошибках и результатах;
- запрет редиректов HTTP-клиента;
- коннектор не читает локальные файлы;
- сервер не делает внешних запросов, кроме API сервиса (баннер FastMCP с проверкой PyPI отключён).

## План

Следующие коннекторы: Битрикс24, amoCRM, МойСклад, 1С, Яндекс Почта, Яндекс Диск, Яндекс Трекер, Яндекс Метрика и др.
