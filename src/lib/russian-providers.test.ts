import { describe, expect, it } from "vitest";

import { RUSSIAN_PROVIDER_PRESETS } from "./russian-providers";

describe("Russian provider presets", () => {
  it("lists the verified OpenAI-compatible providers with https endpoints and documentation", () => {
    expect(RUSSIAN_PROVIDER_PRESETS.map((preset) => preset.id)).toEqual([
      "yandex-ai-studio", "gigachat", "cloud-ru", "aitunnel", "proxyapi", "polza-ai", "routerai", "neuraldeep",
    ]);
    for (const preset of RUSSIAN_PROVIDER_PRESETS) {
      expect(preset.api, preset.id).toMatch(/^https:\/\/[^/]+/);
      expect(preset.api.endsWith("/"), preset.id).toBe(false);
      expect(preset.docs, preset.id).toMatch(/^https:\/\//);
      if (preset.id !== "gigachat") expect(preset.api, preset.id).not.toContain("giga.chat");
    }
  });

  it("marks GigaChat as the authorization-key exchange provider, never a plain Bearer-key preset", () => {
    const gigachat = RUSSIAN_PROVIDER_PRESETS.find((preset) => preset.id === "gigachat");
    expect(gigachat).toMatchObject({ label: "GigaChat", api: "https://api.giga.chat/v1", auth: "gigachat" });
    expect(RUSSIAN_PROVIDER_PRESETS.filter((preset) => preset.id !== "gigachat").every((preset) => preset.auth === undefined)).toBe(true);
  });
});
