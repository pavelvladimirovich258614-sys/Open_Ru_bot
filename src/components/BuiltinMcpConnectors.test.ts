import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { BUILTIN_MCP_CONNECTORS } from "@/lib/builtin-mcp-connectors";
import { BuiltinMcpConnectors } from "./BuiltinMcpConnectors";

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
      servers: [{ name: "agentsfera-telegram", command: "python", args: [], envKeys: ["TELEGRAM_BOT_TOKEN"], enabled: true } as never],
      onServers: () => {},
    }));
    expect(html).toContain('data-builtin-connector="telegram"');
    expect(html).toContain("Connected");
  });
});
