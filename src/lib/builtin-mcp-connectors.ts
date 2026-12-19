import { Building2, CalendarDays, ChartColumn, CreditCard, Handshake, HardDrive, ListChecks, MessageCircle, Package, Send, Users, type LucideIcon } from "lucide-react";

import type { LocaleKey } from "@/locales";

export interface BuiltinMcpField {
  readonly env: string;
  readonly label: LocaleKey;
  readonly placeholder?: string;
  readonly kind?: "password" | "url";
  /** Default true. */
  readonly required?: boolean;
}

export interface BuiltinMcpConnector {
  readonly id: string;
  readonly label: string;
  readonly description: LocaleKey;
  readonly docs: string;
  readonly icon: LucideIcon;
  readonly fields: readonly BuiltinMcpField[];
}

/** Ready-made Russian service connectors shipped in packages/mcp-connectors (Python + FastMCP).
 * Adding one here and in server/mcp-builtin-connectors.ts makes it a one-click card in the MCP panel. */
export const BUILTIN_MCP_CONNECTORS: readonly BuiltinMcpConnector[] = [
  {
    id: "telegram",
    label: "Telegram",
    description: "builtinMcp.telegram.desc",
    docs: "https://core.telegram.org/bots/api",
    icon: MessageCircle,
    fields: [{ env: "TELEGRAM_BOT_TOKEN", label: "builtinMcp.field.telegramToken", placeholder: "123456789:AA…" }],
  },
  {
    id: "max",
    label: "MAX",
    description: "builtinMcp.max.desc",
    docs: "https://dev.max.ru/docs-api/",
    icon: Send,
    fields: [{ env: "MAX_BOT_TOKEN", label: "builtinMcp.field.maxToken" }],
  },
  {
    id: "vk",
    label: "VK",
    description: "builtinMcp.vk.desc",
    docs: "https://dev.vk.ru/ru/api/api-requests",
    icon: Users,
    fields: [{ env: "VK_ACCESS_TOKEN", label: "builtinMcp.field.vkToken" }],
  },
  {
    id: "bitrix24",
    label: "Битрикс24",
    description: "builtinMcp.bitrix24.desc",
    docs: "https://apidocs.bitrix24.com/",
    icon: Building2,
    fields: [{ env: "BITRIX24_WEBHOOK_URL", label: "builtinMcp.field.bitrix24Webhook", placeholder: "https://portal.example/rest/1/secret/", kind: "url" }],
  },
  {
    id: "moysklad",
    label: "МойСклад",
    description: "builtinMcp.moysklad.desc",
    docs: "https://dev.moysklad.ru/doc/api/remap/1.2/",
    icon: Package,
    fields: [{ env: "MOYSKLAD_TOKEN", label: "builtinMcp.field.moyskladToken" }],
  },
  {
    id: "amocrm",
    label: "amoCRM",
    description: "builtinMcp.amocrm.desc",
    docs: "https://www.amocrm.ru/developers/",
    icon: Handshake,
    fields: [
      { env: "AMOCRM_BASE_URL", label: "builtinMcp.field.amocrmBaseUrl", placeholder: "https://example.amocrm.ru", kind: "url" },
      { env: "AMOCRM_ACCESS_TOKEN", label: "builtinMcp.field.amocrmToken" },
    ],
  },
  {
    id: "yandex_tracker",
    label: "Яндекс Трекер",
    description: "builtinMcp.yandexTracker.desc",
    docs: "https://yandex.ru/dev/tracker/",
    icon: ListChecks,
    fields: [
      { env: "YANDEX_TRACKER_TOKEN", label: "builtinMcp.field.yandexTrackerToken" },
      { env: "YANDEX_TRACKER_ORG_ID", label: "builtinMcp.field.yandexTrackerOrg" },
      { env: "YANDEX_TRACKER_ORG_HEADER", label: "builtinMcp.field.yandexTrackerOrgHeader", placeholder: "X-Org-ID", required: false },
    ],
  },
  {
    id: "yandex_disk",
    label: "Яндекс Диск",
    description: "builtinMcp.yandexDisk.desc",
    docs: "https://yandex.ru/dev/disk-api/doc/ru/",
    icon: HardDrive,
    fields: [{ env: "YANDEX_DISK_TOKEN", label: "builtinMcp.field.yandexDiskToken" }],
  },
  {
    id: "yandex_metrica",
    label: "Яндекс Метрика",
    description: "builtinMcp.yandexMetrica.desc",
    docs: "https://yandex.ru/dev/metrika/",
    icon: ChartColumn,
    fields: [{ env: "YANDEX_METRICA_TOKEN", label: "builtinMcp.field.yandexMetricaToken" }],
  },
  {
    id: "yookassa",
    label: "ЮKassa",
    description: "builtinMcp.yookassa.desc",
    docs: "https://yookassa.ru/developers/api",
    icon: CreditCard,
    fields: [
      { env: "YOOKASSA_SHOP_ID", label: "builtinMcp.field.yookassaShopId" },
      { env: "YOOKASSA_SECRET_KEY", label: "builtinMcp.field.yookassaSecret" },
    ],
  },
  {
    id: "yclients",
    label: "YCLIENTS",
    description: "builtinMcp.yclients.desc",
    docs: "https://developers.yclients.com/ru/",
    icon: CalendarDays,
    fields: [
      { env: "YCLIENTS_PARTNER_TOKEN", label: "builtinMcp.field.yclientsPartnerToken" },
      { env: "YCLIENTS_USER_TOKEN", label: "builtinMcp.field.yclientsUserToken", required: false },
    ],
  },
];

export const builtinConnectorServerName = (id: string) => `agentsfera-${id}`;

export const builtinConnectorRequired = (connector: BuiltinMcpConnector, values: Record<string, string> | undefined): boolean =>
  connector.fields.every((field) => field.required === false || Boolean(values?.[field.env]?.trim()));
