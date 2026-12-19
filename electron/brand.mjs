// The edition's brand, read from shared/brand.json (the one source both the app and its server use).
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

export const BRAND = Object.freeze(JSON.parse(readFileSync(fileURLToPath(new URL("../shared/brand.json", import.meta.url)), "utf8")));
export const REPOSITORY_URL = `https://github.com/${BRAND.repository.owner}/${BRAND.repository.repo}`;
