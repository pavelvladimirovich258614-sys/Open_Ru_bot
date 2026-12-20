import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";

import {
  BUILTIN_MCP_CONNECTORS,
  builtinConnectorName,
  builtinConnectorServer,
  bundledPythonPath,
  connectorsSrcDir,
  packagedResourcesDir,
} from "./mcp-builtin-connectors.ts";

const dirs: string[] = [];
const originalResourcesPath = Object.getOwnPropertyDescriptor(process, "resourcesPath");
afterEach(() => {
  for (const dir of dirs.splice(0)) rmSync(dir, { recursive: true, force: true });
  if (originalResourcesPath) Object.defineProperty(process, "resourcesPath", originalResourcesPath);
  else Reflect.deleteProperty(process, "resourcesPath");
});

function fakeSrc() {
  const dir = mkdtempSync(join(tmpdir(), "omb-mcp-src-"));
  dirs.push(dir);
  mkdirSync(join(dir, "openrubot_mcp"));
  return dir;
}

/** A packaged Electron Resources layout: mcp-connectors/openrubot_mcp and mcp-python/python.exe. */
function fakePackaged({ connectors = true, python = true }: { connectors?: boolean; python?: boolean } = {}) {
  const resources = mkdtempSync(join(tmpdir(), "omb-mcp-resources-"));
  dirs.push(resources);
  if (connectors) mkdirSync(join(resources, "mcp-connectors", "openrubot_mcp"), { recursive: true });
  if (python) {
    mkdirSync(join(resources, "mcp-python"), { recursive: true });
    writeFileSync(join(resources, "mcp-python", "python.exe"), "");
  }
  return resources;
}

describe("builtin MCP connectors", () => {
  it("builds a stdio server for a known connector with only its own env keys and the connectors source path", () => {
    const src = fakeSrc();
    const built = builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: "  123:abc  ", TELEGRAM_API_BASE: "", SECRET_LEAK: "nope" }, { env: { OMB_MCP_CONNECTORS_SRC: src, OMB_MCP_PYTHON: "python-test" } });
    expect(built).toEqual({
      ok: true,
      name: "openrubot-telegram",
      server: { command: "python-test", args: ["-m", "openrubot_mcp.telegram"], env: { TELEGRAM_BOT_TOKEN: "123:abc", PYTHONPATH: src, PYTHONNOUSERSITE: "1" } },
    });
  });

  it("rejects unknown connectors and missing required fields", () => {
    const src = fakeSrc();
    expect(builtinConnectorServer("unknown", {}, { env: { OMB_MCP_CONNECTORS_SRC: src } })).toMatchObject({ ok: false, error: expect.stringContaining("Неизвестный") });
    expect(builtinConnectorServer("telegram", {}, { env: { OMB_MCP_CONNECTORS_SRC: src } })).toMatchObject({ ok: false, error: expect.stringContaining("TELEGRAM_BOT_TOKEN") });
    expect(builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: 42 }, { env: { OMB_MCP_CONNECTORS_SRC: src } })).toMatchObject({ ok: false, error: expect.stringContaining("строкой") });
    expect(builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: "x" }, { env: { OMB_MCP_CONNECTORS_SRC: join(src, "missing") } })).toMatchObject({ ok: false, error: expect.stringContaining("OMB_MCP_CONNECTORS_SRC") });
  });

  it("names every built-in server openrubot-<id> and finds the source by override", () => {
    const src = fakeSrc();
    for (const id of Object.keys(BUILTIN_MCP_CONNECTORS)) expect(builtinConnectorName(id)).toBe(`openrubot-${id}`);
    expect(connectorsSrcDir({ OMB_MCP_CONNECTORS_SRC: src })).toBe(src);
  });

  it("resolves the bundled connectors and Python runtime from packaged resources", () => {
    const resources = fakePackaged();
    const built = builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: "123:abc" }, { env: {}, resourcesPath: resources, platform: "win32" });
    expect(built).toEqual({
      ok: true,
      name: "openrubot-telegram",
      server: {
        command: join(resources, "mcp-python", "python.exe"),
        args: ["-m", "openrubot_mcp.telegram"],
        env: { TELEGRAM_BOT_TOKEN: "123:abc", PYTHONPATH: join(resources, "mcp-connectors"), PYTHONNOUSERSITE: "1" },
      },
    });
    expect(connectorsSrcDir({}, resources)).toBe(join(resources, "mcp-connectors"));
    expect(bundledPythonPath({}, { resourcesPath: resources, platform: "win32" })).toBe(join(resources, "mcp-python", "python.exe"));
  });

  it("resolves packaged resources from OMB_RESOURCES_PATH, which Electron main passes to the server child", () => {
    const resources = fakePackaged();
    const built = builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: "123:abc" }, { env: { OMB_RESOURCES_PATH: resources }, platform: "win32" });
    expect(built).toMatchObject({ ok: true, server: { command: join(resources, "mcp-python", "python.exe"), env: { PYTHONPATH: join(resources, "mcp-connectors") } } });
    expect(packagedResourcesDir({ OMB_RESOURCES_PATH: resources })).toBe(resources);
  });

  it("resolves packaged resources from Electron's process.resourcesPath when OMB_RESOURCES_PATH is absent", () => {
    const resources = fakePackaged();
    Object.defineProperty(process, "resourcesPath", { value: resources, configurable: true, writable: true });
    const built = builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: "123:abc" }, { env: {}, platform: "win32" });
    expect(built).toMatchObject({ ok: true, server: { command: join(resources, "mcp-python", "python.exe"), env: { PYTHONPATH: join(resources, "mcp-connectors") } } });
    expect(connectorsSrcDir({})).toBe(join(resources, "mcp-connectors"));
  });

  it("reports a clear Russian error when the packaged build lacks the connectors source", () => {
    const resources = fakePackaged({ connectors: false });
    expect(connectorsSrcDir({ OMB_RESOURCES_PATH: resources })).toBeNull();
    const built = builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: "123:abc" }, { env: { OMB_RESOURCES_PATH: resources }, platform: "win32" });
    expect(built.ok).toBe(false);
    if (built.ok) return;
    expect(built.error).toContain("MCP-коннекторов");
    expect(built.error).toContain("mcp-connectors");
    expect(built.error).toContain("OMB_MCP_CONNECTORS_SRC");
  });

  it("reports a clear Russian error when the packaged build lacks the bundled Python runtime", () => {
    const resources = fakePackaged({ python: false });
    const built = builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: "123:abc" }, { env: { OMB_RESOURCES_PATH: resources }, platform: "win32" });
    expect(built.ok).toBe(false);
    if (built.ok) return;
    expect(built.error).toContain("встроенный Python");
    expect(built.error).toContain("mcp-python/python.exe");
    expect(built.error).toContain("OMB_MCP_PYTHON");
  });

  it("lets OMB_MCP_PYTHON and OMB_MCP_CONNECTORS_SRC override the bundled resources", () => {
    const resources = fakePackaged();
    const src = fakeSrc();
    const explicit = builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: "123:abc" }, {
      env: { OMB_RESOURCES_PATH: resources, OMB_MCP_CONNECTORS_SRC: src, OMB_MCP_PYTHON: "C:\\custom\\python.exe" },
      platform: "win32",
    });
    expect(explicit).toMatchObject({ ok: true, server: { command: "C:\\custom\\python.exe", env: { PYTHONPATH: src } } });

    const runtimeMissing = fakePackaged({ python: false });
    const overridden = builtinConnectorServer("telegram", { TELEGRAM_BOT_TOKEN: "123:abc" }, {
      env: { OMB_RESOURCES_PATH: runtimeMissing, OMB_MCP_PYTHON: "C:\\custom\\python.exe" },
      platform: "win32",
    });
    expect(overridden).toMatchObject({ ok: true, server: { command: "C:\\custom\\python.exe", env: { PYTHONPATH: join(runtimeMissing, "mcp-connectors") } } });
  });
});
