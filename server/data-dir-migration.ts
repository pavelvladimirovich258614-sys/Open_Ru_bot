// The server's data folder moves with the brand: a first launch copies the inherited folder into
// `~/.agentsfera` and leaves the original untouched, so a rollback only has to drop the copy (or set
// OMB_DATA_DIR to the old folder). Never moves, never overwrites existing data, never half-writes:
// the copy is staged beside the target and renamed into place once complete.
import { cpSync, existsSync, readdirSync, renameSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";

export const DATA_DIR_MIGRATION_FILE = "brand-migration.json";

const hasFiles = (dir: string) => {
  try {
    return existsSync(dir) && statSync(dir).isDirectory() && readdirSync(dir).length > 0;
  } catch {
    return false;
  }
};

export interface DataDirMigrationResult {
  migrated: boolean;
  from: string | null;
  to: string | null;
  reason: "bad-args" | "already-in-use" | "nothing-to-migrate" | "copied" | "failed";
  error?: string;
}

/** Copies the first inherited folder with data into `target`, staged beside it and renamed into place. */
export function migrateDataDir({
  target,
  legacyDirs = [],
  now = () => new Date().toISOString(),
  copy = (from, to) => cpSync(from, to, { recursive: true, errorOnExist: false, force: false, preserveTimestamps: true }),
}: { target?: string; legacyDirs?: readonly string[]; now?: () => string; copy?: (from: string, to: string) => void } = {}): DataDirMigrationResult {
  if (!target) return { migrated: false, from: null, to: target ?? null, reason: "bad-args" };
  if (hasFiles(target)) return { migrated: false, from: null, to: target, reason: "already-in-use" };
  const from = legacyDirs.find((dir) => hasFiles(dir)) ?? null;
  if (!from) return { migrated: false, from: null, to: target, reason: "nothing-to-migrate" };
  const staging = `${target}.migrating`;
  try {
    rmSync(staging, { recursive: true, force: true });
    copy(from, staging);
    writeFileSync(join(staging, DATA_DIR_MIGRATION_FILE), JSON.stringify({
      from, to: target, at: now(), mode: "copy", sourceKept: true,
    }, null, 2));
    if (existsSync(target)) {
      if (!statSync(target).isDirectory() || readdirSync(target).length > 0) {
        rmSync(staging, { recursive: true, force: true });
        return { migrated: false, from, to: target, reason: "already-in-use" };
      }
      rmSync(target, { recursive: true, force: true });
    }
    renameSync(staging, target);
    return { migrated: true, from, to: target, reason: "copied" };
  } catch (error) {
    try { rmSync(staging, { recursive: true, force: true }); } catch {}
    return { migrated: false, from, to: target, reason: "failed", error: error instanceof Error ? error.message : String(error) };
  }
}

/** Drops the copy only when this migration made it; the inherited folder stays as it was. */
export function rollbackDataDir({ target, remove = (dir: string) => rmSync(dir, { recursive: true, force: true }) } = { target: undefined as string | undefined }) {
  const marker = target ? join(target, DATA_DIR_MIGRATION_FILE) : null;
  if (!marker || !existsSync(marker)) return { rolledBack: false, reason: "no-migration" };
  remove(target as string);
  return { rolledBack: true, reason: "removed-copy" };
}
