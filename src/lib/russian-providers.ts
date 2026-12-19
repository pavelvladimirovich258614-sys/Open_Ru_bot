import type { LocaleKey } from "@/locales";

/** Russian providers verified as OpenAI-compatible (POST {api}/chat/completions).
 * GigaChat takes an authorization key exchanged for a short-lived access token (auth: "gigachat").
 * MTS Cotype is customer-hosted and T-Bank AI Studio publishes no verifiable public API yet. */
export interface RussianProviderPreset {
  readonly id: string;
  readonly label: string;
  readonly api: string;
  readonly docs: string;
  readonly hintKey: LocaleKey;
  /** GigaChat wants an authorization key exchanged for a short-lived access token. */
  readonly auth?: "gigachat";
}

export const RUSSIAN_PROVIDER_PRESETS: readonly RussianProviderPreset[] = [
  { id: "yandex-ai-studio", label: "Yandex AI Studio", api: "https://ai.api.cloud.yandex.net/v1", docs: "https://aistudio.yandex.ru/docs/ai-studio/quickstart/", hintKey: "apiInstances.presetHintYandex" },
  { id: "gigachat", label: "GigaChat", api: "https://api.giga.chat/v1", docs: "https://developers.sber.ru/docs/ru/gigachat/guides/compatible-openai", hintKey: "apiInstances.presetHintGigaChat", auth: "gigachat" },
  { id: "cloud-ru", label: "Cloud.ru Foundation Models", api: "https://foundation-models.api.cloud.ru/v1", docs: "https://cloud.ru/docs/foundation-models/ug/topics/api-ref__specs", hintKey: "apiInstances.presetHint" },
  { id: "aitunnel", label: "AITunnel", api: "https://api.aitunnel.ru/v1", docs: "https://aitunnel.ru/docs", hintKey: "apiInstances.presetHint" },
  { id: "proxyapi", label: "ProxyAPI", api: "https://api.proxyapi.ru/v1", docs: "https://proxyapi.ru/docs", hintKey: "apiInstances.presetHint" },
  { id: "polza-ai", label: "Polza.AI", api: "https://polza.ai/api/v1", docs: "https://polza.ai/docs/api-reference/introduction", hintKey: "apiInstances.presetHint" },
  { id: "routerai", label: "RouterAI", api: "https://routerai.ru/api/v1", docs: "https://routerai.ru/docs/guides/overview/quickstart", hintKey: "apiInstances.presetHint" },
  { id: "neuraldeep", label: "NeuralDeep", api: "https://api.neuraldeep.ru/v1", docs: "https://neuraldeep.ru/docs", hintKey: "apiInstances.presetHint" },
];
