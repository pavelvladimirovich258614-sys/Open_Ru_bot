import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import type { StdioMcpSpec } from "./contracts.ts";

export interface BuiltinMcpConnectorSpec {
  /** Python module under openrubot_mcp. */
  readonly module: string;
  /** Environment variables this connector accepts; values are secrets and never listed back. */
  readonly env: readonly string[];
  readonly required: readonly string[];
}

export const BUILTIN_MCP_CONNECTORS: Readonly<Record<string, BuiltinMcpConnectorSpec>> = {
  telegram: { module: "telegram", env: ["TELEGRAM_BOT_TOKEN", "TELEGRAM_API_BASE"], required: ["TELEGRAM_BOT_TOKEN"] },
  max: { module: "max", env: ["MAX_BOT_TOKEN", "MAX_API_BASE"], required: ["MAX_BOT_TOKEN"] },
  vk: { module: "vk", env: ["VK_ACCESS_TOKEN", "VK_API_VERSION", "VK_API_BASE"], required: ["VK_ACCESS_TOKEN"] },
  bitrix24: { module: "bitrix24", env: ["BITRIX24_WEBHOOK_URL"], required: ["BITRIX24_WEBHOOK_URL"] },
  moysklad: { module: "moysklad", env: ["MOYSKLAD_TOKEN", "MOYSKLAD_API_BASE"], required: ["MOYSKLAD_TOKEN"] },
  amocrm: { module: "amocrm", env: ["AMOCRM_BASE_URL", "AMOCRM_ACCESS_TOKEN"], required: ["AMOCRM_BASE_URL", "AMOCRM_ACCESS_TOKEN"] },
  yandex_tracker: { module: "yandex_tracker", env: ["YANDEX_TRACKER_TOKEN", "YANDEX_TRACKER_ORG_ID", "YANDEX_TRACKER_ORG_HEADER", "YANDEX_TRACKER_AUTH_SCHEME", "YANDEX_TRACKER_API_BASE"], required: ["YANDEX_TRACKER_TOKEN", "YANDEX_TRACKER_ORG_ID"] },
  yandex_disk: { module: "yandex_disk", env: ["YANDEX_DISK_TOKEN", "YANDEX_DISK_API_BASE"], required: ["YANDEX_DISK_TOKEN"] },
  yandex_metrica: { module: "yandex_metrica", env: ["YANDEX_METRICA_TOKEN", "YANDEX_METRICA_API_BASE"], required: ["YANDEX_METRICA_TOKEN"] },
  yookassa: { module: "yookassa", env: ["YOOKASSA_SHOP_ID", "YOOKASSA_SECRET_KEY", "YOOKASSA_API_BASE"], required: ["YOOKASSA_SHOP_ID", "YOOKASSA_SECRET_KEY"] },
  yclients: { module: "yclients", env: ["YCLIENTS_PARTNER_TOKEN", "YCLIENTS_USER_TOKEN", "YCLIENTS_API_BASE"], required: ["YCLIENTS_PARTNER_TOKEN"] },
};

export const builtinConnectorName = (id: string) => `openrubot-${id}`;

/** Bundled resource folder names inside Electron's Resources (electron-builder.yml win.extraResources). */
export const BUNDLED_CONNECTORS_DIR = "mcp-connectors";
export const BUNDLED_PYTHON_DIR = "mcp-python";

export interface BuiltinConnectorServerOptions {
  env?: NodeJS.ProcessEnv;
  python?: string;
  /** Electron's process.resourcesPath, injectable for tests; defaults to process.resourcesPath. */
  resourcesPath?: string;
  platform?: NodeJS.Platform;
}

type ProcessWithResources = NodeJS.Process & { resourcesPath?: unknown };

/** The desktop build's Resources directory: OMB_RESOURCES_PATH (set by Electron main), or Electron's process.resourcesPath. */
export function packagedResourcesDir(env: NodeJS.ProcessEnv = process.env, resourcesPath?: string): string | null {
  const explicit = env.OMB_RESOURCES_PATH?.trim();
  if (explicit) return explicit;
  const candidate = resourcesPath ?? (process as ProcessWithResources).resourcesPath;
  return typeof candidate === "string" && candidate.trim() ? candidate.trim() : null;
}

function hasConnectorsSource(directory: string): boolean {
  return existsSync(join(directory, "openrubot_mcp"));
}

export function pythonExecutableName(platform: NodeJS.Platform = process.platform): string {
  return platform === "win32" ? "python.exe" : "python3";
}

/** The bundled MCP Python interpreter inside a desktop build, or null when the build carries none. */
export function bundledPythonPath(
  env: NodeJS.ProcessEnv = process.env,
  options: { resourcesPath?: string; platform?: NodeJS.Platform } = {},
): string | null {
  const resources = packagedResourcesDir(env, options.resourcesPath);
  if (!resources) return null;
  const runtime = join(resources, BUNDLED_PYTHON_DIR);
  const platform = options.platform ?? process.platform;
  const candidates = platform === "win32" ? [join(runtime, "python.exe")] : [join(runtime, "bin", "python3"), join(runtime, "python3")];
  return candidates.find((candidate) => existsSync(candidate)) ?? null;
}

/** The source folder holding openrubot_mcp: OMB_MCP_CONNECTORS_SRC wins, then a desktop build's bundled copy, then the repository layout beside the server. */
export function connectorsSrcDir(env: NodeJS.ProcessEnv = process.env, resourcesPath?: string): string | null {
  const override = env.OMB_MCP_CONNECTORS_SRC?.trim();
  if (override) return hasConnectorsSource(override) ? override : null;
  const resources = packagedResourcesDir(env, resourcesPath);
  if (resources) {
    const bundled = [join(resources, BUNDLED_CONNECTORS_DIR), join(resources, BUNDLED_CONNECTORS_DIR, "src")];
    return bundled.find(hasConnectorsSource) ?? null;
  }
  const moduleDir = dirname(fileURLToPath(import.meta.url));
  const candidates = [
    join(process.cwd(), "packages", "mcp-connectors", "src"),
    resolve(moduleDir, "..", "packages", "mcp-connectors", "src"),
    resolve(moduleDir, "..", "..", "packages", "mcp-connectors", "src"),
  ];
  return candidates.find(hasConnectorsSource) ?? null;
}

export function builtinConnectorServer(
  id: unknown,
  rawEnv: unknown,
  options: BuiltinConnectorServerOptions = {},
): { ok: true; name: string; server: StdioMcpSpec } | { ok: false; error: string } {
  if (typeof id !== "string" || !Object.hasOwn(BUILTIN_MCP_CONNECTORS, id)) return { ok: false, error: "Неизвестный встроенный MCP-коннектор." };
  const spec = BUILTIN_MCP_CONNECTORS[id]!;
  const supplied = rawEnv && typeof rawEnv === "object" && !Array.isArray(rawEnv) ? rawEnv as Record<string, unknown> : {};
  const env: Record<string, string> = {};
  for (const key of spec.env) {
    const value = supplied[key];
    if (value === undefined) continue;
    if (typeof value !== "string") return { ok: false, error: `Поле ${key} должно быть строкой.` };
    const trimmed = value.trim();
    if (trimmed) env[key] = trimmed;
  }
  for (const key of spec.required) {
    if (!env[key]) return { ok: false, error: `Заполните обязательное поле ${key}.` };
  }
  const processEnv = options.env ?? process.env;
  const resources = packagedResourcesDir(processEnv, options.resourcesPath);
  const src = connectorsSrcDir(processEnv, options.resourcesPath);
  if (!src) {
    const override = processEnv.OMB_MCP_CONNECTORS_SRC?.trim();
    if (override) return { ok: false, error: `Не найден каталог MCP-коннекторов в OMB_MCP_CONNECTORS_SRC (${override}): ожидается подкаталог openrubot_mcp. Проверьте значение OMB_MCP_CONNECTORS_SRC.` };
    if (resources) return { ok: false, error: `В сборке Open_Ru_bot не найден каталог MCP-коннекторов (resources/${BUNDLED_CONNECTORS_DIR}). Переустановите приложение или укажите OMB_MCP_CONNECTORS_SRC.` };
    return { ok: false, error: "Не найден каталог MCP-коннекторов packages/mcp-connectors/src. Укажите OMB_MCP_CONNECTORS_SRC." };
  }
  const platform = options.platform ?? process.platform;
  const pythonOverride = options.python?.trim() || processEnv.OMB_MCP_PYTHON?.trim();
  const python = pythonOverride || bundledPythonPath(processEnv, { resourcesPath: options.resourcesPath, platform });
  if (!python && resources) {
    return { ok: false, error: `В сборке Open_Ru_bot не найден встроенный Python для MCP-коннекторов (resources/${BUNDLED_PYTHON_DIR}/${pythonExecutableName(platform)}). Переустановите приложение или укажите OMB_MCP_PYTHON.` };
  }
  return {
    ok: true,
    name: builtinConnectorName(id),
    server: {
      command: python || "python",
      args: ["-m", `openrubot_mcp.${spec.module}`],
      env: { ...env, PYTHONPATH: src, PYTHONNOUSERSITE: "1" },
    },
  };
}
