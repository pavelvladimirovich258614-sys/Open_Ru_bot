import { randomUUID } from "node:crypto";

/** GigaChat (Sber) OAuth: the authorization key from the account is exchanged for a short-lived access token. */
export const GIGACHAT_OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth";
export const GIGACHAT_DEFAULT_SCOPE = "GIGACHAT_API_PERS";

export interface GigaChatTokenSource {
  token(): Promise<string>;
}

export function createGigaChatTokenSource(options: {
  authorizationKey: string;
  oauthUrl?: string;
  scope?: string;
  fetchImpl?: typeof fetch;
  now?: () => number;
  rqUid?: () => string;
  timeoutMs?: number;
}): GigaChatTokenSource {
  const { authorizationKey, oauthUrl = GIGACHAT_OAUTH_URL, scope = GIGACHAT_DEFAULT_SCOPE, fetchImpl = fetch, now = Date.now, rqUid = randomUUID, timeoutMs = 15_000 } = options;
  const key = authorizationKey.trim();
  const authorization = /^basic\s+/i.test(key) ? key : `Basic ${key}`;
  let cached: { value: string; refreshAt: number } | null = null;
  let pending: Promise<string> | null = null;

  const request = async () => {
    const response = await fetchImpl(oauthUrl, {
      method: "POST",
      headers: { authorization, "content-type": "application/x-www-form-urlencoded", accept: "application/json", RqUID: rqUid() },
      body: new URLSearchParams({ scope }).toString(),
      redirect: "error",
      signal: AbortSignal.timeout(timeoutMs),
    });
    const body = await response.json().catch(() => null) as { access_token?: unknown; expires_at?: unknown; error_description?: unknown } | null;
    if (!response.ok || typeof body?.access_token !== "string" || !body.access_token) {
      const detail = typeof body?.error_description === "string" && body.error_description.trim() ? `: ${body.error_description.trim()}` : "";
      throw new Error(`GigaChat authorization failed (HTTP ${response.status})${detail}. Check the authorization key.`);
    }
    const rawExpires = Number(body.expires_at);
    const expiresAt = Number.isFinite(rawExpires) && rawExpires > 0 ? (rawExpires > 1e11 ? rawExpires : rawExpires * 1000) : now() + 25 * 60_000;
    cached = { value: body.access_token, refreshAt: expiresAt - 60_000 };
    return body.access_token;
  };

  return {
    async token() {
      if (cached && cached.refreshAt > now()) return cached.value;
      if (!pending) pending = request().finally(() => { pending = null; });
      return pending;
    },
  };
}
