// Smoke-test the staged MCP Python runtime (dist-native/mcp-python/win32-x64)
// with nothing but its own interpreter: every connector module must import
// from packages/mcp-connectors/src and `python -m openrubot_mcp.telegram` must
// answer the MCP stdio handshake and list its tools.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, realpathSync } from "node:fs";
import { dirname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const CONNECTORS = [
  "telegram",
  "max",
  "vk",
  "bitrix24",
  "moysklad",
  "amocrm",
  "yandex_tracker",
  "yandex_disk",
  "yandex_metrica",
  "yookassa",
  "yclients",
];
const RUNTIME_PACKAGES = ["fastmcp", "mcp", "httpx", "pydantic"];

function fail(message, details = "") {
  console.error(`[mcp-runtime-smoke] FAIL: ${message}${details ? `\n${details}` : ""}`);
  process.exit(1);
}

/** Environment with no host Python settings or PATH: only the staged runtime and the connectors source. */
function runtimeEnv(connectorsSrc) {
  return {
    ...(process.env.SystemRoot ? { SystemRoot: process.env.SystemRoot } : {}),
    ...(process.env.SYSTEMROOT ? { SYSTEMROOT: process.env.SYSTEMROOT } : {}),
    PYTHONPATH: connectorsSrc,
    PYTHONNOUSERSITE: "1",
    PYTHONDONTWRITEBYTECODE: "1",
    PYTHONIOENCODING: "utf-8",
  };
}

function samePath(a, b) {
  const normalize = (value) => {
    const full = resolve(value);
    let real = full;
    try { real = realpathSync(full); } catch {}
    return process.platform === "win32" ? real.toLowerCase() : real;
  };
  return normalize(a) === normalize(b);
}

function isInside(directory, file) {
  const rel = relative(directory, file);
  return rel !== "" && rel !== ".." && !rel.startsWith(`..${sep}`) && !/^[A-Za-z]:/.test(rel);
}

function realOrResolved(value) {
  try { return realpathSync(value); } catch { return resolve(value); }
}

function parseArgs(args) {
  let runtime = process.env.OMB_MCP_RUNTIME_DIR?.trim() || join(root, "dist-native", "mcp-python", "win32-x64");
  for (let index = 0; index < args.length; index += 1) {
    const arg = args[index];
    if (arg === "--runtime" && args[index + 1]) runtime = args[++index];
    else if (arg.startsWith("--runtime=")) runtime = arg.slice("--runtime=".length);
    else throw new Error("Usage: node scripts/smoke-mcp-runtime.mjs [--runtime <staged-runtime-dir>]");
  }
  return { runtime: resolve(runtime) };
}

function checkImportProbe(python, runtime, connectorsSrc, env) {
  const code = `
import importlib, json, sys
mods = ${JSON.stringify(CONNECTORS)}
for name in mods:
    importlib.import_module("openrubot_mcp." + name)
libs = {}
for name in ${JSON.stringify(RUNTIME_PACKAGES)}:
    mod = importlib.import_module(name)
    libs[name] = getattr(mod, "__file__", None)
import openrubot_mcp
print(json.dumps({
    "executable": sys.executable,
    "prefix": sys.prefix,
    "basePrefix": sys.base_prefix,
    "library": openrubot_mcp.__file__,
    "libraries": libs,
    "modules": {name: sys.modules["openrubot_mcp." + name].__file__ for name in mods},
}))
`;
  const result = spawnSync(python, ["-s", "-B", "-P", "-c", code], {
    cwd: runtime,
    env,
    encoding: "utf8",
    timeout: 120_000,
  });
  if (result.error) fail(`could not start staged Python: ${result.error.message}`);
  if (result.status !== 0) fail("connector modules failed to import in the staged runtime", result.stderr || result.stdout);
  let report;
  try {
    report = JSON.parse(result.stdout);
  } catch {
    fail("import probe printed no JSON", `${result.stdout}\n${result.stderr}`);
  }
  if (!samePath(report.executable, python)) fail(`staged Python reported sys.executable=${report.executable}`);
  if (!samePath(report.prefix, runtime)) fail(`staged Python reported sys.prefix=${report.prefix}, expected ${runtime}`);
  for (const [name, file] of Object.entries(report.modules)) {
    if (!file || !isInside(realOrResolved(connectorsSrc), realOrResolved(file))) {
      fail(`openrubot_mcp.${name} was not loaded from ${connectorsSrc}: ${file}`);
    }
  }
  for (const [name, file] of Object.entries(report.libraries)) {
    if (!file || !isInside(realOrResolved(runtime), realOrResolved(file))) {
      fail(`${name} was not loaded from the staged runtime ${runtime}: ${file}`);
    }
  }
  return report;
}

async function checkStdioServer(python, env) {
  const child = spawn(python, ["-s", "-B", "-P", "-m", "openrubot_mcp.telegram"], {
    cwd: root,
    env,
    stdio: ["pipe", "pipe", "pipe"],
  });
  let stdout = "";
  let stderr = "";
  const pending = new Map();
  const waiters = [];
  const lines = [];
  child.stdout.setEncoding("utf8");
  child.stderr.setEncoding("utf8");
  child.stderr.on("data", (chunk) => { stderr += chunk; });
  child.stdout.on("data", (chunk) => {
    stdout += chunk;
    let newline = stdout.indexOf("\n");
    while (newline >= 0) {
      const line = stdout.slice(0, newline).trim();
      stdout = stdout.slice(newline + 1);
      if (line) {
        lines.push(line);
        try {
          const message = JSON.parse(line);
          if (typeof message.id === "number" && pending.has(message.id)) {
            pending.get(message.id)(message);
            pending.delete(message.id);
          }
        } catch {}
      }
      newline = stdout.indexOf("\n");
    }
  });
  let exited = false;
  child.once("exit", () => {
    exited = true;
    for (const wake of waiters.splice(0)) wake();
  });
  const waitForId = (id, timeoutMs) => new Promise((resolveMessage, reject) => {
    const timer = setTimeout(() => reject(new Error(`no MCP response for id ${id} within ${timeoutMs} ms\nstderr: ${stderr}\nstdout: ${lines.join("\n")}`)), timeoutMs);
    pending.set(id, (message) => { clearTimeout(timer); resolveMessage(message); });
    child.once("exit", () => { clearTimeout(timer); reject(new Error(`connector exited before answering id ${id}\nstderr: ${stderr}`)); });
  });
  const send = (message) => child.stdin.write(`${JSON.stringify(message)}\n`);
  try {
    const initialized = waitForId(1, 45_000);
    send({ jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "openrubot-smoke", version: "1.0" } } });
    const init = await initialized;
    const listed = waitForId(2, 20_000);
    send({ jsonrpc: "2.0", method: "notifications/initialized" });
    send({ jsonrpc: "2.0", id: 2, method: "tools/list", params: {} });
    const tools = await listed;
    if (init.error) throw new Error(`initialize failed: ${JSON.stringify(init.error)}`);
    if (tools.error) throw new Error(`tools/list failed: ${JSON.stringify(tools.error)}`);
    const names = Array.isArray(tools.result?.tools) ? tools.result.tools.map((tool) => tool.name) : [];
    for (const required of ["telegram_get_me", "telegram_send_message"]) {
      if (!names.includes(required)) throw new Error(`tools/list is missing ${required}: ${names.join(", ")}`);
    }
    return { server: init.result?.serverInfo?.name ?? null, toolCount: names.length };
  } finally {
    if (!exited) {
      child.stdin.end();
      await Promise.race([
        new Promise((wake) => waiters.push(wake)),
        new Promise((wake) => setTimeout(wake, 5_000)),
      ]);
      if (!exited) child.kill();
    }
  }
}

async function main() {
  if (process.platform !== "win32") fail("this smoke test targets the Windows x64 runtime staged for win32-x64");
  const { runtime } = parseArgs(process.argv.slice(2));
  const python = join(runtime, "python.exe");
  const connectorsSrc = join(root, "packages", "mcp-connectors", "src");
  if (!existsSync(python)) fail(`staged runtime not found: ${python}. Run \`pnpm build:mcp-runtime\` first.`);
  if (!existsSync(join(connectorsSrc, "openrubot_mcp"))) fail(`connectors source not found: ${connectorsSrc}`);
  const env = runtimeEnv(connectorsSrc);

  const report = checkImportProbe(python, runtime, connectorsSrc, env);
  console.log(`[mcp-runtime-smoke] imports ok (${CONNECTORS.length} modules, python ${report.executable})`);
  const server = await checkStdioServer(python, env);
  console.log(`[mcp-runtime-smoke] stdio server ok (${server.server}, ${server.toolCount} tools) via python -m openrubot_mcp.telegram`);
}

main().catch((error) => fail(error instanceof Error ? error.message : String(error)));
