# Проверка провайдеров и агентских движков

Живые проверки выполняются только с явно разрешёнными ключами и бесплатными лимитами; ключи не коммитятся и не пишутся в отчёты. Без ключей проверяются локальные фикстуры (`vitest` провайдеров и `pytest` MCP-коннекторов).

Матрица для каждого провайдера: **авторизация → обычная генерация → потоковый ответ → вызов инструментов → обработка ошибок (401/429/5xx/timeout)**.

## Российские провайдеры

| Провайдер | Base URL | Авторизация | Документация | Код/тесты | Живая проверка |
| --- | --- | --- | --- | --- | --- |
| Yandex AI Studio | `https://ai.api.cloud.yandex.net/v1` | API-ключ сервисного аккаунта, модель `gpt://<folder_id>/<model>/<version>` | <https://aistudio.yandex.ru/docs/ai-studio/quickstart/> | пресет в `src/lib/russian-providers.ts`; OpenAI-совместимый драйвер | ОЖИДАЕТ КЛЮЧ |
| GigaChat | `https://api.giga.chat/v1` | ключ авторизации → OAuth `https://ngw.devices.sberbank.ru:9443/api/v2/oauth` (scope `GIGACHAT_API_PERS`) | <https://developers.sber.ru/docs/ru/gigachat/guides/compatible-openai> | `auth: "gigachat"`, `server/drivers/gigachat-auth.ts`, тесты `openai-compat.test.ts` | ОЖИДАЕТ КЛЮЧ; при необходимости — доверенный корневой сертификат РФ |
| Cloud.ru Foundation Models | `https://foundation-models.api.cloud.ru/v1` | Bearer API-ключ | <https://cloud.ru/docs/foundation-models/ug/topics/api-ref__specs> | пресет | ОЖИДАЕТ КЛЮЧ |
| AITunnel | `https://api.aitunnel.ru/v1` | Bearer `sk-aitunnel-…` | <https://aitunnel.ru/docs> | пресет | ОЖИДАЕТ КЛЮЧ |
| ProxyAPI | `https://api.proxyapi.ru/v1` | Bearer API-ключ | <https://proxyapi.ru/docs> | пресет | ОЖИДАЕТ КЛЮЧ |
| Polza.AI | `https://polza.ai/api/v1` | Bearer API-ключ | <https://polza.ai/docs/api-reference/introduction> | пресет | ОЖИДАЕТ КЛЮЧ |
| RouterAI | `https://routerai.ru/api/v1` | Bearer API-ключ | <https://routerai.ru/docs/guides/overview/quickstart> | пресет | ОЖИДАЕТ КЛЮЧ |
| NeuralDeep | `https://api.neuraldeep.ru/v1` | Bearer `sk-…` | <https://neuraldeep.ru/docs> | пресет | ОЖИДАЕТ КЛЮЧ |
| MTS AI Cotype | нет публичного URL (on-prem) | токен развёртывания | <https://mts.ai/product/generative-ai-solutions/cotype-user-doc/> | не добавлялся | ИСКЛЮЧЁН до официального API |
| T-Bank AI Studio | не опубликован | — | публичной документации API не найдено | не добавлялся | ИСКЛЮЧЁН до официального API |

## Зарубежные провайдеры

DeepSeek, Qwen, Kimi, MiniMax, GLM, Mistral, OpenRouter, Groq, OpenAI, Gemini, Anthropic — через существующие драйверы/ключи и OpenAI-совместимый драйвер (Anthropic-совместимые эндпоинты зависят от драйвера). Живая проверка — по мере предоставления ключей.

## Агентские движки

В `server/drivers/builtIn.ts` уже зарегистрированы: Codex, Kimi CLI, Qwen Code, MiniMax Code, Mistral Vibe, Hermes Agent, Pi Agent, Custom ACP (а также Claude, Gemini, Grok Build, OpenCode, Cline, Copilot, Antigravity и др.). Живая проверка каждого движка — на машине с установленным CLI и разрешённой авторизацией; без ключей проверяются фейковые CLI/ACP-фикстуры.

## Лимиты расходов по провайдерам

Владелец может задать дневные и месячные лимиты в долларах и токенах для сервера, для каждого бота и для каждого экземпляра провайдера (`usageCaps.instances` в `config.json`, ключ — `instanceId`, например `openai-compat-<uuid>` или встроенный идентификатор). Лимит экземпляра суммирует все ходы всех ботов, которые работают на этом провайдере; проверка идёт перед началом хода вместе с остальными лимитами.

Точность лимитов:

- Лимиты в долларах — это оценки по журналу использования и ценам моделей; для подписки, локальных и неизвестных моделей они могут быть `$0` или отсутствовать.
- Лимиты в токенах считают свежий ввод плюс вывод.
- Проверка происходит до начала хода, поэтому ход, пересекающий лимит, завершается и может немного превысить лимит.

Проверка без живых ключей:

```bash
pnpm exec vitest run server/usage-caps.test.ts server/host/usage-cap-gate.test.ts server/routes/usage-caps.test.ts src/components/UsageCaps.test.ts
```

## Локальные проверки (без ключей)

```bash
pnpm exec vitest run server/drivers/openai-compat.test.ts server/routes/openai-compat-endpoints.test.ts src/lib/russian-providers.test.ts src/components/OpenAiCompatServers.test.ts
```

Ожидаемый результат: 131 passed. Подробности о настройке — в `wiki/Providers.md` и `docs/verification/README.md`.
