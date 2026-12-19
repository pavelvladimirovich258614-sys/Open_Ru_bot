import { mkdirSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";

import { BUILTIN_MCP_CONNECTORS, builtinConnectorName, builtinConnectorServer, connectorsSrcDir } from "./mcp-builtin-connectors.ts";

const dirs: string[] = [];
afterEach(() => { for (const dir of dirs.splice(0)) rmSync(dir, { recursive: true, force: true }); });

function fakeSrc() {
  const dir = mkdtempSync(join(tmpdir(), "omb-mcp-src-"));
  dirs.push(dir);
  mkdirSync(join(dir, "agentsfera_mcp"));
  return dir;
}

describe("builtin MCP connectors", () => {
  it("builds a stdio server for a known connector with only its own env keys and the connectors source path", () => {
    const src = fakeSrc();
    const built = builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: "  123:abc  ", TELEGRAM_API_BASE: "", SECRET_LEAK: "nope" }, { env: { OMB_MCP_CONNECTORS_SRC: src, OMB_MCP_PYTHON: "python-test" } });
    expect(built).toEqual({
      ok: true,
      name: "agentsfera-telegram",
      server: { command: "python-test", args: ["-m", "agentsfera_mcp.telegram"], env: { TELEGRAM_BOT_TOKEN: "123:abc", PYTHONPATH: src } },
    });
  });

  it("rejects unknown connectors and missing required fields", () => {
    const src = fakeSrc();
    expect(builtinConnectorServer("unknown", {}, { env: { OMB_MCP_CONNECTORS_SRC: src } })).toMatchObject({ ok: false, error: expect.stringContaining("Неизвестный") });
    expect(builtinConnectorServer("telegram", {}, { env: { OMB_MCP_CONNECTORS_SRC: src } })).toMatchObject({ ok: false, error: expect.stringContaining("TELEGRAM_BOT_TOKEN") });
    expect(builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: 42 }, { env: { OMB_MCP_CONNECTORS_SRC: src } })).toMatchObject({ ok: false, error: expect.stringContaining("строкой") });
    expect(builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: "x" }, { env: { OMB_MCP_CONNECTORS_SRC: join(src, "missing") } })).toMatchObject({ ok: false, error: expect.stringContaining("OMB_MCP_CONNECTORS_SRC") });
  });

  it("names every built-in server agentsfera-<id> and finds the source by override", () => {
    const src = fakeSrc();
    for (const id of Object.keys(BUILTIN_MCP_CONNECTORS)) expect(builtinConnectorName(id)).toBe(`agentsfera-${id}`);
    expect(connectorsSrcDir({ OMB_MCP_CONNECTORS_SRC: src })).toBe(src);
  });
});
