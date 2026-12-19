import { launchVerificationServer } from "../scripts/control-omb.ts";
const s = await launchVerificationServer(process.env, undefined, undefined, undefined, undefined, undefined, [], undefined, "D:/AI/OpenMausBot-RU/dist");
try {
  const base = s.info.url;
  const r = await fetch(base + "/");
  const html = await r.text();
  console.log("GET / ->", r.status, r.headers.get("content-type"), "bytes:", html.length);
  console.log("title:", (html.match(/<title>([^<]*)<\/title>/) || [])[1]);
  const js = (html.match(/src="(\/assets\/[^"]+)"/) || [])[1];
  if (js) { const j = await fetch(base + js); console.log("asset", js, "->", j.status, j.headers.get("content-type"), "bytes:", (await j.arrayBuffer()).byteLength); }
  const cfg = await fetch(base + "/api/config", { headers: { origin: base } });
  const body = await cfg.json();
  console.log("config.language:", body.language ?? body.settings?.language ?? JSON.stringify(Object.keys(body)).slice(0, 200));
  console.log("info:", JSON.stringify(s.info));
} finally {
  await s.close();
  console.log("fixture closed");
}
