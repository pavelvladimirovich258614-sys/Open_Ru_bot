import { describe, expect, it } from "vitest";

import type { UsageCapView } from "../host/usage-cap-gate.ts";
import type { RequestAuth } from "../request-auth.ts";
import type { UsageCapsConfig } from "../usage-caps.ts";
import { callRoute } from "./call-route.ts";
import { createUsageCapRoutes } from "./usage-caps.ts";

const owner: RequestAuth = { kind: "loopback", scopes: ["admin", "client"] };
const viewer: RequestAuth = { kind: "loopback", scopes: ["client"] };
const view = (saved: UsageCapsConfig = {}): UsageCapView => ({
  stops: saved.stops ?? "unattended", savedStops: saved.stops ?? "unattended", server: saved.server ?? {}, bots: saved.bots ?? {}, instances: saved.instances ?? {},
  env: { stops: false, server: [], values: { server: {} } }, caps: [],
});
function setup(instances = ["claude", "openai-compat-1"]) {
  let saved: UsageCapsConfig = {};
  const route = createUsageCapRoutes({
    view: () => view(saved), botExists: (id) => id === "b1", instanceExists: (id) => instances.includes(id),
    save: (caps) => { saved = caps; },
  });
  return { route, saved: () => saved };
}

describe("the usage caps route", () => {
  it("lets only the owner read or change the caps", async () => {
    const { route } = setup();
    expect(await callRoute(route, { method: "GET", path: "/api/usage/caps", auth: viewer })).toMatchObject({ status: 403 });
    expect(await callRoute(route, { method: "PUT", path: "/api/usage/caps", body: {}, auth: viewer })).toMatchObject({ status: 403 });
  });

  it("saves caps for the server, bots and AI provider instances, strips zero limits and keeps no empty instance entry", async () => {
    const { route, saved } = setup();
    const reply = await callRoute(route, { method: "PUT", path: "/api/usage/caps", auth: owner, body: {
      server: { dailyUsd: 2, monthlyTokens: 0 },
      bots: { b1: { dailyTokens: 500 } },
      instances: { claude: { dailyUsd: 1.5, monthlyUsd: 0 }, "openai-compat-1": { dailyUsd: 0 } },
    } });
    expect(reply.status).toBe(200);
    expect(saved()).toEqual({ stops: "unattended", server: { dailyUsd: 2 }, bots: { b1: { dailyTokens: 500 } }, instances: { claude: { dailyUsd: 1.5 } } });
    expect(reply.body).toMatchObject({ instances: { claude: { dailyUsd: 1.5 } } });
    // Saving without instance caps keeps none, and an empty map is left out of config.json.
    await callRoute(route, { method: "PUT", path: "/api/usage/caps", auth: owner, body: { instances: { claude: { dailyUsd: 0 } } } });
    expect(saved()).toEqual({ stops: "unattended", server: {}, bots: {} });
  });

  it("refuses unknown bots and instances and names instances in a schema error", async () => {
    const { route, saved } = setup();
    expect(await callRoute(route, { method: "PUT", path: "/api/usage/caps", auth: owner, body: { bots: { nobody: { dailyUsd: 1 } } } }))
      .toEqual({ status: 404, body: { error: "No such bot: nobody" } });
    expect(await callRoute(route, { method: "PUT", path: "/api/usage/caps", auth: owner, body: { instances: { missing: { dailyUsd: 1 } } } }))
      .toEqual({ status: 404, body: { error: "No such AI provider: missing" } });
    expect(saved()).toEqual({});
    const bad = await callRoute(route, { method: "PUT", path: "/api/usage/caps", auth: owner, body: { instances: { claude: { dailyUsd: -1 } } } });
    expect(bad.status).toBe(400);
    expect(String(bad.body.error)).toContain("instances");
  });

  it("keeps instance caps when no existence check is given", async () => {
    let saved: UsageCapsConfig = {};
    const route = createUsageCapRoutes({ view: () => view(saved), botExists: () => true, save: (caps) => { saved = caps; } });
    expect((await callRoute(route, { method: "PUT", path: "/api/usage/caps", auth: owner, body: { instances: { "openai-compat-any": { monthlyUsd: 3 } } } })).status).toBe(200);
    expect(saved).toEqual({ stops: "unattended", server: {}, bots: {}, instances: { "openai-compat-any": { monthlyUsd: 3 } } });
  });
});
