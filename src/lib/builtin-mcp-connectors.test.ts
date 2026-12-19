import { describe, expect, it } from "vitest";

import { BUILTIN_MCP_CONNECTORS as SERVER_CONNECTORS } from "../../server/mcp-builtin-connectors.ts";
import { BUILTIN_MCP_CONNECTORS, builtinConnectorRequired, builtinConnectorServerName } from "./builtin-mcp-connectors";

describe("builtin MCP connector catalog", () => {
  it("matches the server's known connectors and their environment keys", () => {
    expect(BUILTIN_MCP_CONNECTORS.map((connector) => connector.id).sort()).toEqual(Object.keys(SERVER_CONNECTORS).sort());
    for (const connector of BUILTIN_MCP_CONNECTORS) {
      const spec = SERVER_CONNECTORS[connector.id]!;
      expect(connector.fields.map((field) => field.env)).toEqual([...spec.env].filter((key) => connector.fields.some((field) => field.env === key)));
      expect(connector.fields.every((field) => spec.env.includes(field.env)), connector.id).toBe(true);
      for (const required of spec.required) expect(connector.fields.some((field) => field.env === required && field.required !== false), `${connector.id}:${required}`).toBe(true);
      expect(connector.docs, connector.id).toMatch(/^https:\/\//);
      expect(builtinConnectorServerName(connector.id)).toBe(`agentsfera-${connector.id}`);
    }
  });

  it("requires every required field before connecting", () => {
    const telegram = BUILTIN_MCP_CONNECTORS.find((connector) => connector.id === "telegram")!;
    expect(builtinConnectorRequired(telegram, {})).toBe(false);
    expect(builtinConnectorRequired(telegram, { TELEGRAM_BOT_TOKEN: "  " })).toBe(false);
    expect(builtinConnectorRequired(telegram, { TELEGRAM_BOT_TOKEN: "123" })).toBe(true);
    const tracker = BUILTIN_MCP_CONNECTORS.find((connector) => connector.id === "yandex_tracker")!;
    expect(builtinConnectorRequired(tracker, { YANDEX_TRACKER_TOKEN: "token" })).toBe(false);
    expect(builtinConnectorRequired(tracker, { YANDEX_TRACKER_TOKEN: "token", YANDEX_TRACKER_ORG_ID: "org" })).toBe(true);
  });
});
