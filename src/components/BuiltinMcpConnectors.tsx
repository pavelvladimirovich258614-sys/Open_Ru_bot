import { useState } from "react";
import { Check, ExternalLink, Loader2 } from "lucide-react";

import { openExternalLink } from "@/lib/app-links";
import { BUILTIN_MCP_CONNECTORS, builtinConnectorRequired, builtinConnectorServerName, type BuiltinMcpConnector } from "@/lib/builtin-mcp-connectors";
import { cn } from "@/lib/cn";
import { t } from "@/lib/i18n";
import { api } from "@/state/store";
import type { McpServerListing } from "./mcp-draft";

const INPUT = "h-8 w-full min-w-0 rounded-lg bg-inset px-2.5 text-[13px] text-ink placeholder:text-ink-secondary focus:outline-none focus:ring-1 focus:ring-accent/50 disabled:opacity-50";

const PROBE_FAILURE_HINTS: readonly (readonly [RegExp, string])[] = [
  [/could not start this command/i, "не удалось запустить Python. Проверьте встроенный Python или переменную OMB_MCP_PYTHON."],
  [/stopped before the mcp handshake/i, "Python-сервер коннектора завершился при запуске. Проверьте встроенный Python и пакет MCP-коннекторов или задайте OMB_MCP_PYTHON."],
  [/did not return a valid mcp tools list/i, "Python-сервер коннектора не вернул список инструментов. Проверьте встроенный Python и пакет MCP-коннекторов или задайте OMB_MCP_PYTHON."],
];

/** Russian hint for the MCP probe's English failure kinds; already descriptive errors pass through unchanged. */
export function builtinConnectorFailureReason(reason: string): string {
  for (const [pattern, hint] of PROBE_FAILURE_HINTS) if (pattern.test(reason)) return hint;
  return reason;
}

export function BuiltinMcpConnectors({ servers, onServers, restricted = false }: {
  servers: McpServerListing[] | null;
  onServers(next: McpServerListing[]): void;
  restricted?: boolean;
}) {
  const [open, setOpen] = useState<string | null>(null);
  const [values, setValues] = useState<Record<string, Record<string, string>>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [outcome, setOutcome] = useState<Record<string, { ok: boolean; message: string }>>({});

  const setValue = (connector: BuiltinMcpConnector, env: string, value: string) =>
    setValues((current) => ({ ...current, [connector.id]: { ...current[connector.id], [env]: value } }));

  const connect = async (connector: BuiltinMcpConnector) => {
    if (busy !== null || restricted || !builtinConnectorRequired(connector, values[connector.id])) return;
    setBusy(connector.id);
    setOutcome((current) => { const next = { ...current }; delete next[connector.id]; return next; });
    const name = builtinConnectorServerName(connector.id);
    const env = Object.fromEntries(connector.fields.map((field) => [field.env, (values[connector.id]?.[field.env] ?? "").trim()]));
    try {
      const saved = await api("/api/mcp/connectors", { method: "POST", body: JSON.stringify({ id: connector.id, env }) });
      if (Array.isArray(saved?.servers)) onServers(saved.servers as McpServerListing[]);
      const tested = await api(`/api/mcp/servers/${encodeURIComponent(name)}/test`, { method: "POST" });
      if (!tested?.ok) {
        setOutcome((current) => ({ ...current, [connector.id]: { ok: false, message: t("builtinMcp.failed", { reason: builtinConnectorFailureReason(String(tested?.error ?? "")) }) } }));
        return;
      }
      const enabled = await api(`/api/mcp/servers/${encodeURIComponent(name)}`, { method: "PATCH", body: JSON.stringify({ enabled: true }) });
      if (Array.isArray(enabled?.servers)) onServers(enabled.servers as McpServerListing[]);
      const tools = Array.isArray(tested.tools) ? tested.tools.length : Number(tested.total ?? 0);
      setOutcome((current) => ({ ...current, [connector.id]: { ok: true, message: t("builtinMcp.connected", { count: String(tools) }) } }));
      setOpen(null);
      setValues((current) => ({ ...current, [connector.id]: {} }));
    } catch (cause) {
      setOutcome((current) => ({ ...current, [connector.id]: { ok: false, message: t("builtinMcp.failed", { reason: builtinConnectorFailureReason(cause instanceof Error ? cause.message : String(cause)) }) } }));
    } finally {
      setBusy(null);
    }
  };

  return (
    <section data-builtin-mcp aria-labelledby="builtin-mcp-title" className="mt-5 rounded-2xl border border-hairline/50 bg-card px-4 py-4 sm:px-5">
      <h3 id="builtin-mcp-title" className="text-[14px] font-semibold text-ink">{t("builtinMcp.title")}</h3>
      <p className="mt-1 max-w-[640px] text-[12px] leading-relaxed text-ink-secondary">{t("builtinMcp.subtitle")}</p>
      {restricted && <p role="status" className="mt-2 text-[12px] text-warning">{t("builtinMcp.restricted")}</p>}
      <div className="mt-3 grid grid-cols-1 items-start gap-2 @xl:grid-cols-2">
        {BUILTIN_MCP_CONNECTORS.map((connector) => {
          const server = servers?.find((entry) => entry.name === builtinConnectorServerName(connector.id));
          const connected = Boolean(server?.enabled);
          const isOpen = open === connector.id;
          const status = outcome[connector.id];
          const pending = busy === connector.id;
          const ready = builtinConnectorRequired(connector, values[connector.id]);
          const Icon = connector.icon;
          return (
            <div key={connector.id} data-builtin-connector={connector.id} className="rounded-xl border border-hairline/40 bg-raised/30 px-3 py-2.5">
              <div className="flex items-center gap-2.5">
                <div className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-raised text-ink-secondary"><Icon size={18} aria-hidden="true" /></div>
                <div className="min-w-0 flex-1">
                  <div className="flex min-w-0 items-center gap-1.5">
                    <span className="truncate text-[13px] font-semibold leading-5 text-ink">{connector.label}</span>
                    {connected && <Check size={13} strokeWidth={2.5} className="shrink-0 text-success" aria-label={t("apps.connected")} />}
                  </div>
                  <p className="truncate text-[12px] leading-4 text-ink-secondary" title={t(connector.description)}>{t(connector.description)}</p>
                </div>
                {connected
                  ? <span className="shrink-0 rounded-full bg-success/10 px-2 py-0.5 text-[11px] text-success">{t("builtinMcp.connectedShort")}</span>
                  : <button type="button" aria-label={`${t("builtinMcp.connect")} ${connector.label}`} disabled={busy !== null || restricted || servers === null}
                      onClick={() => setOpen(isOpen ? null : connector.id)}
                      className="inline-flex h-7 shrink-0 items-center rounded-full bg-control/80 px-3 text-[12px] font-medium leading-5 text-ink hover:bg-raised-hover disabled:opacity-40">
                      {isOpen ? t("builtinMcp.cancel") : t("builtinMcp.connect")}
                    </button>}
              </div>
              {isOpen && !connected && (
                <div className="mt-2 flex flex-col gap-1.5 ps-[46px]">
                  {connector.fields.map((field) => (
                    <label key={field.env} className="flex flex-col gap-0.5 text-[12px] leading-4 text-ink-secondary">
                      {t(field.label)}{field.required === false ? ` (${t("builtinMcp.optional")})` : ""}
                      <input
                        type={field.kind === "url" ? "url" : "password"}
                        value={values[connector.id]?.[field.env] ?? ""}
                        onChange={(event) => setValue(connector, field.env, event.target.value)}
                        placeholder={field.placeholder}
                        aria-label={`${t(field.label)} — ${connector.label}`}
                        autoComplete="off"
                        spellCheck={false}
                        disabled={busy !== null}
                        className={INPUT}
                      />
                    </label>
                  ))}
                  <div className="flex flex-wrap items-center gap-2">
                    <button type="button" onClick={() => void connect(connector)} disabled={busy !== null || restricted || !ready}
                      className="ui-button inline-flex items-center gap-1.5 disabled:opacity-40">
                      {pending && <Loader2 size={13} className="animate-spin" aria-hidden="true" />}
                      {pending ? t("builtinMcp.connecting") : t("builtinMcp.connectAction")}
                    </button>
                    <button type="button" onClick={() => void openExternalLink(connector.docs)}
                      className="inline-flex items-center gap-1 text-[12px] font-medium text-accent-text hover:underline">
                      {t("builtinMcp.docs")}
                      <ExternalLink size={11} aria-hidden="true" />
                    </button>
                  </div>
                </div>
              )}
              {status && (
                <p role={status.ok ? "status" : "alert"} className={cn("mt-1.5 ps-[46px] text-[12px] leading-4", status.ok ? "text-success" : "text-danger")}>{status.message}</p>
              )}
            </div>
          );
        })}
      </div>
      <p className="mt-3 text-[11px] leading-4 text-ink-secondary">{t("builtinMcp.secretsNote")}</p>
    </section>
  );
}
