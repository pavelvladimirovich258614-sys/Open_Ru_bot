# Разбор обновлений upstream OpenMausBot (v0.1.212 → v0.1.213)

Дата: 2026-12-20. Наша база: OpenMausBot 0.1.206 + ребрендинг/локализация Open_Ru_bot (ветка `main`).
Автоматический workflow `openrubot-upstream-watch.yml` уже создал pre-release `upstream-v0.1.213` и issue #3 (а также `upstream-v0.1.212` / issue #1).

## Масштаб

- `v0.1.206...v0.1.213`: 390 коммитов, 300 изменённых файлов.
- `v0.1.212...v0.1.213`: 44 коммита.
- Слепое слияние недопустимо: меняются бренд, локали, privacy-дефолты, схема данных и тесты. Перенос — только выборочными патчами с адаптацией под Open_Ru_bot.

## Кандидаты на приоритетный перенос (безопасность/устойчивость)

| Коммит upstream | Что меняет | Почему важно для Open_Ru_bot |
|---|---|---|
| `21871bc4` | fence untrusted attachment and external research tool output | защита от prompt injection через вложения и внешние инструменты |
| `7e5155b2` | refuse symlinks and non-regular targets on attachment reads and named saves | запрет чтения/записи через символические ссылки |
| `d7b088b0` | keep reading a substitution past a case pattern's `)` | корректность разбора shell-подстановок для правил безопасности/allowlist |
| `b16dcfda` | follow `stdbuf`, `setsid`, `ionice`, `chrt`, `taskset`, `caffeinate` | обход allowlist через обёртки команд |
| `c7c0de81` | Full access prompt waits for the go on steps that cannot be undone | подтверждения для необратимых действий |
| `1cf49176` | protect unreadable bot and group rosters during startup/recovery | сохранность данных при повреждённых файлах |
| `552c9df1` | hand-edited Caddyfiles updating, switched-off platform journals recoverable | устойчивость серверного обновления/восстановления |
| `09a37774` | keep managed connected apps usable after a restart | устойчивость подключённых apps (у нас managed-брокер по умолчанию выключен) |

## Прочие направления v0.1.213 (не обязательны к переносу сейчас)

- Продуктовые функции: Kling AI hosted MCP cards, turn-scoped approvals, память Hindsight, голос/диктовка, улучшения комнат/чатов/инбокса, Windows Codex update command.
- Cloud/Team/релейные изменения (Slack, Teams, hosted MCP): у нас закрытые облачные сервисы upstream отключены по умолчанию; переносить только независимые исправления.
- Локализация: добавлен `nl`; наш каталог 19 языков и русский 100 %.

## Порядок контролируемого переноса

1. Для каждого выбранного коммита сделать отдельный небольшой патч (git show upstream → адаптация под Open_Ru_bot, без замены бренда/приватности).
2. Добавить/обновить тесты на риск (symlink, обёртки команд, prompt-injection ограждения).
3. Прогнать `pnpm lint`, `typecheck`, `vitest` затронутых модулей, `check:electron`, `build`, `build:server`.
4. Зафиксировать коммит и отметку в issue #3; только после проверки закрывать issue синхронизации.

Статус: 5 патчей перенесены контролируемо (de822f0a, b6cb8f34, f5ba9ab9, 5f23f1e7, 1cc35f30), тесты зелёные; issue #3 остаётся открытым до остальных кандидатов.
