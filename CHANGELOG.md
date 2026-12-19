# История изменений Open_Ru_bot

## 0.1.206-openrubot.1 — рабочее название

- Ребрендинг «Open_Ru_bot» (Open_Ru_bot): собственный знак, иконки, Electron, PWA, установщик, русская документация.
- Телеметрия, объявления, промо, закрытый Cloud, управляемый Composio-брокер и автообновления выключены по умолчанию (явный opt-in).
- Безопасная миграция данных: `~/.openrubot` с копированием из `~/.openmausbot`, сохранением резервной копии и откатом; Electron userData и companion.
- Универсальное подключение OpenAI-совместимых провайдеров: контекстное окно, вызов инструментов, ввод изображений, стриминг.
- Российские провайдеры: Yandex AI Studio, GigaChat, Cloud.ru Foundation Models, AITunnel, ProxyAPI, Polza.AI, RouterAI, NeuralDeep.
- GigaChat: обмен ключа авторизации на access token.
- MCP-коннекторы: runtime и шаблон на FastMCP, коннектор Telegram Bot API.
- Русская локализация 100 % (19 языков сохранены).
