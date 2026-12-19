# Провайдеры моделей

## Универсальное подключение

**Настройки → AI → Провайдеры → Другие серверы (OpenAI-совместимые)**. Поля: название, Base URL, API-ключ, ID моделей, контекстное окно, вызов инструментов, ввод изображений, потоковые ответы. В расширенном режиме можно указать заголовки запроса и локальный сервер.

Ключи хранятся локально: на desktop — в зашифрованном `credentials.bin` (если ключ введён в стандартных полях), на self-hosted сервере — в `config.json` с ограниченными правами; для секретов MCP используется Vault.

## Российские провайдеры

| Провайдер | Base URL | Ключ | Примечания |
| --- | --- | --- | --- |
| Yandex AI Studio | `https://ai.api.cloud.yandex.net/v1` | API-ключ сервисного аккаунта | модель `gpt://<folder_id>/yandexgpt/latest` |
| GigaChat | `https://api.giga.chat/v1` | ключ авторизации | обмен на access token через `ngw.devices.sberbank.ru:9443/api/v2/oauth` (scope `GIGACHAT_API_PERS`) |
| Cloud.ru Foundation Models | `https://foundation-models.api.cloud.ru/v1` | Bearer API-ключ | модели с префиксом вендора |
| AITunnel | `https://api.aitunnel.ru/v1` | Bearer `sk-aitunnel-…` | есть зеркало `ru-api.aitunnel.ru` |
| ProxyAPI | `https://api.proxyapi.ru/v1` | Bearer API-ключ | модели вида `vendor/model` |
| Polza.AI | `https://polza.ai/api/v1` | Bearer API-ключ | модели вида `vendor/model` |
| RouterAI | `https://routerai.ru/api/v1` | Bearer API-ключ | путь `/api/v1` |
| NeuralDeep | `https://api.neuraldeep.ru/v1` | Bearer `sk-…` | часть моделей обрабатывается вне РФ |

MTS Cotype (on-prem, публичного URL нет) и T-Bank AI Studio (нет публичной документации API) будут добавлены после официальных документов.

## Зарубежные провайдеры

DeepSeek, Qwen, Kimi, MiniMax, GLM, Mistral, OpenRouter, Groq, OpenAI, Gemini, Anthropic — подключаются через существующие драйверы и OpenAI-совместимые эндпоинты.

## Агентские движки

Mistral Vibe, Codex, Kimi CLI, Qwen Code, MiniMax Code, Hermes Agent, Pi Agent, Custom ACP. Авторизация и подписки используются только официально поддерживаемым способом.

## Живая проверка

Матрица «авторизация → генерация → стриминг → вызов инструментов → ошибки (401/429/5xx)» заполняется с реальными ключами. Без ключей проверяются только локальные фикстуры и модульные тесты.
