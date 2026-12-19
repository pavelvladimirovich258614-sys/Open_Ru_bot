import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import type { StdioMcpSpec } from "./contracts.ts";

export interface BuiltinMcpConnectorSpec {
  /** Python module under agentsfera_mcp. */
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

export const builtinConnectorName = (id: string) => `agentsfera-${id}`;

/** The source folder of packages/mcp-connectors/src: OMB_MCP_CONNECTORS_SRC wins, else the repository layout beside the server. */
export function connectorsSrcDir(env: NodeJS.ProcessEnv = process.env): string | null {
  const moduleDir = dirname(fileURLToPath(import.meta.url));
  const override = env.OMB_MCP_CONNECTORS_SRC?.trim();
  if (override) return existsSync(join(override, "agentsfera_mcp")) ? override : null;
  const candidates = [
    join(process.cwd(), "packages", "mcp-connectors", "src"),
    resolve(moduleDir, "..", "packages", "mcp-connectors", "src"),
    resolve(moduleDir, "..", "..", "packages", "mcp-connectors", "src"),
  ];
  for (const candidate of candidates) {
    if (typeof candidate === "string" && candidate && existsSync(join(candidate, "agentsfera_mcp"))) return candidate;
  }
  return null;
}

export function builtinConnectorServer(
  id: unknown,
  rawEnv: unknown,
  options: { env?: NodeJS.ProcessEnv; python?: string } = {},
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
  const src = connectorsSrcDir(options.env);
  if (!src) return { ok: false, error: "Не найден каталог MCP-коннекторов packages/mcp-connectors/src. Укажите OMB_MCP_CONNECTORS_SRC." };
  const python = options.python ?? options.env?.OMB_MCP_PYTHON ?? process.env.OMB_MCP_PYTHON ?? "python";
  return {
    ok: true,
    name: builtinConnectorName(id),
    server: { command: python, args: ["-m", `agentsfera_mcp.${spec.module}`], env: { ...env, PYTHONPATH: src } },
  };
}
