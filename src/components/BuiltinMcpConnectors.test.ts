import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { BUILTIN_MCP_CONNECTORS } from "@/lib/builtin-mcp-connectors";
import { BuiltinMcpConnectors, builtinConnectorFailureReason } from "./BuiltinMcpConnectors";

describe("BuiltinMcpConnectors", () => {
  it("renders one card per ready-made Russian connector and never shows a secret value", () => {
    const html = renderToStaticMarkup(createElement(BuiltinMcpConnectors, { servers: [], onServers: () => {} }));
    for (const connector of BUILTIN_MCP_CONNECTORS) expect(html, connector.id).toContain(`data-builtin-connector="${connector.id}"`);
    expect(html).toContain("Telegram");
    expect(html).toContain("Битрикс24");
    expect(html).toContain("МойСклад");
    expect(html).not.toContain("type=\"text\"");
  });

  it("marks an already enabled connector as connected", () => {
    const html = renderToStaticMarkup(createElement(BuiltinMcpConnectors, {
      servers: [{ name: "openrubot-telegram", command: "python", args: [], envKeys: ["TELEGRAM_BOT_TOKEN"], enabled: true } as never],
      onServers: () => {},
    }));
    expect(html).toContain('data-builtin-connector="telegram"');
    expect(html).toContain("Connected");
  });

  it("turns English probe failures into Russian hints and keeps clear server errors", () => {
    expect(builtinConnectorFailureReason("Could not start this command. Check that it is installed and executable.")).toContain("OMB_MCP_PYTHON");
    expect(builtinConnectorFailureReason("Could not start this command. Check that it is installed and executable.")).toContain("Python");
    expect(builtinConnectorFailureReason("The server stopped before the MCP handshake finished.")).toContain("Python-сервер коннектора");
    expect(builtinConnectorFailureReason("The command did not return a valid MCP tools list.")).toContain("список инструментов");
    const russian = "В сборке Open_Ru_bot не найден встроенный Python для MCP-коннекторов (resources/mcp-python/python.exe). Переустановите приложение или укажите OMB_MCP_PYTHON.";
    expect(builtinConnectorFailureReason(russian)).toBe(russian);
    expect(builtinConnectorFailureReason("Заполните обязательное поле TELEGRAM_BOT_TOKEN.")).toBe("Заполните обязательное поле TELEGRAM_BOT_TOKEN.");
  });
});
