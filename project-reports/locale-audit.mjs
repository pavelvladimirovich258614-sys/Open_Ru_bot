import { readFileSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
const en = JSON.parse(readFileSync("src/locales/en.json", "utf8"));
const ru = JSON.parse(readFileSync("src/locales/ru.json", "utf8"));
const hashes = JSON.parse(readFileSync("src/locales/source-hashes.json", "utf8"));
const enKeys = Object.keys(en);
const ruKeys = Object.keys(ru);
const missing = enKeys.filter(k => !(k in ru));
const extra = ruKeys.filter(k => !(k in en));
const ph = v => [...String(v).matchAll(/\{(\w+)\}/g)].map(m => m[1]).sort().join(",");
const phMismatch = ruKeys.filter(k => k in en && ph(en[k]) !== ph(ru[k]));
const identical = ruKeys.filter(k => k in en && typeof ru[k] === "string" && ru[k].trim() === String(en[k]).trim());
const hash = v => createHash("sha256").update(String(v)).digest("hex");
const ruHashes = (hashes.locales ?? {})["ru"] ?? {};
const stale = ruKeys.filter(k => k in en && ruHashes[k] && ruHashes[k] !== hash(en[k]));
const empty = ruKeys.filter(k => typeof ru[k] === "string" && ru[k].trim() === "");
const nonString = ruKeys.filter(k => typeof ru[k] !== "string");
const byPrefix = {};
for (const k of missing) { const p = k.includes(".") ? k.split(".")[0] : "(root)"; byPrefix[p] = (byPrefix[p] ?? 0) + 1; }
const enByPrefix = {};
for (const k of enKeys) { const p = k.includes(".") ? k.split(".")[0] : "(root)"; enByPrefix[p] = (enByPrefix[p] ?? 0) + 1; }
const ruByPrefix = {};
for (const k of ruKeys) { const p = k.includes(".") ? k.split(".")[0] : "(root)"; ruByPrefix[p] = (ruByPrefix[p] ?? 0) + 1; }
const prefixRows = Object.keys(enByPrefix).sort().map(p => ({ prefix: p, en: enByPrefix[p], ru: ruByPrefix[p] ?? 0, missing: byPrefix[p] ?? 0, pct: Math.round(((ruByPrefix[p] ?? 0) / enByPrefix[p]) * 1000) / 10 }));
const result = {
  enKeys: enKeys.length, ruKeys: ruKeys.length, coveragePct: Math.round((ruKeys.length / enKeys.length) * 1000) / 10,
  missingCount: missing.length, extraCount: extra.length, extraSample: extra.slice(0, 10),
  placeholderMismatchCount: phMismatch.length, placeholderMismatchSample: phMismatch.slice(0, 10),
  identicalToEnglishCount: identical.length, identicalSample: identical.slice(0, 40),
  staleCount: stale.length, staleSample: stale.slice(0, 20),
  hashEntriesForRu: Object.keys(ruHashes).length,
  emptyCount: empty.length, nonStringCount: nonString.length,
  byPrefix: prefixRows,
  missingSample: missing.slice(0, 30),
};
writeFileSync("project-reports/logs/locale-audit.json", JSON.stringify(result, null, 2));
console.log(JSON.stringify({ ...result, byPrefix: undefined, missingSample: undefined }, null, 2));
console.log("TOP PREFIXES BY MISSING:");
for (const r of prefixRows.sort((a, b) => b.missing - a.missing).slice(0, 25)) console.log(`${r.prefix.padEnd(28)} en=${String(r.en).padStart(5)} ru=${String(r.ru).padStart(5)} missing=${String(r.missing).padStart(5)} ${r.pct}%`);
