// The desktop app's userData folder moves with the brand. A first launch copies the inherited folder
// (`OpenMausBot`) into the new one and leaves the original untouched, so a rollback only has to drop the
// copy (or the old build reads its own folder again). Never moves, never overwrites existing data.
import { cpSync, existsSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export const USERDATA_MIGRATION_FILE = "brand-migration.json";

const hasFiles = (dir) => {
  try {
    return existsSync(dir) && statSync(dir).isDirectory() && readdirSync(dir).length > 0;
  } catch {
    return false;
  }
};

/** `{ migrated, from, to, reason, ... }`; copies only when the target is absent or empty and a legacy folder has data. */
export function migrateUserDataDir({
  appData,
  target,
  legacyDirs = [],
  now = () => new Date().toISOString(),
  copy = (from, to) => cpSync(from, to, { recursive: true, errorOnExist: false, force: false }),
} = {}) {
  if (!appData || !target) return { migrated: false, from: null, to: target ?? null, reason: "bad-args" };
  if (hasFiles(target)) return { migrated: false, from: null, to: target, reason: "already-in-use" };
  const from = legacyDirs.map((name) => join(appData, name)).find((dir) => hasFiles(dir)) ?? null;
  if (!from) return { migrated: false, from: null, to: target, reason: "nothing-to-migrate" };
  try {
    copy(from, target);
    writeFileSync(join(target, USERDATA_MIGRATION_FILE), JSON.stringify({
      from, to: target, at: now(), mode: "copy", sourceKept: true,
    }, null, 2));
    return { migrated: true, from, to: target, reason: "copied" };
  } catch (error) {
    return { migrated: false, from, to: target, reason: "failed", error: error instanceof Error ? error.message : String(error) };
  }
}

/** Drops the copy when it came from `USERDATA_MIGRATION_FILE`, leaving the source folder as it was. */
export function rollbackUserDataDir({ target, remove = (dir) => rmSync(dir, { recursive: true, force: true }) } = {}) {
  const marker = target ? join(target, USERDATA_MIGRATION_FILE) : null;
  if (!marker || !existsSync(marker)) return { rolledBack: false, reason: "no-migration" };
  remove(target);
  return { rolledBack: true, reason: "removed-copy" };
}
