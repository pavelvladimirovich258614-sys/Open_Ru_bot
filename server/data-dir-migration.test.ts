import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";

import { DATA_DIR_MIGRATION_FILE, migrateDataDir, rollbackDataDir } from "./data-dir-migration.ts";

const scratch: string[] = [];
const home = () => {
  const dir = mkdtempSync(join(tmpdir(), "omb-data-migration-"));
  scratch.push(dir);
  return dir;
};
afterEach(() => { for (const dir of scratch.splice(0)) rmSync(dir, { recursive: true, force: true }); });

describe("brand data-folder migration", () => {
  it("copies the inherited folder into the branded one, keeps the original and records the backup", () => {
    const root = home();
    const from = join(root, ".openmausbot");
    mkdirSync(join(from, "bots"), { recursive: true });
    writeFileSync(join(from, "config.json"), JSON.stringify({ language: "ru" }));
    writeFileSync(join(from, "bots", "a.json"), "bot");
    const to = join(root, ".agentsfera");
    const result = migrateDataDir({ target: to, legacyDirs: [join(root, ".opengrokbot"), from], now: () => "2026-12-19T00:00:00.000Z" });
    expect(result).toEqual({ migrated: true, from, to, reason: "copied" });
    expect(readFileSync(join(to, "config.json"), "utf8")).toBe(JSON.stringify({ language: "ru" }));
    expect(readFileSync(join(to, "bots", "a.json"), "utf8")).toBe("bot");
    expect(readFileSync(join(from, "config.json"), "utf8"), "the inherited folder is the backup").toBe(JSON.stringify({ language: "ru" }));
    expect(JSON.parse(readFileSync(join(to, DATA_DIR_MIGRATION_FILE), "utf8"))).toEqual({ from, to, at: "2026-12-19T00:00:00.000Z", mode: "copy", sourceKept: true });
  });

  it("is a no-op once the branded folder has data, so a second launch never overwrites it", () => {
    const root = home();
    const from = join(root, ".openmausbot");
    const to = join(root, ".agentsfera");
    mkdirSync(from, { recursive: true });
    mkdirSync(to, { recursive: true });
    writeFileSync(join(from, "config.json"), "old");
    writeFileSync(join(to, "config.json"), "new");
    expect(migrateDataDir({ target: to, legacyDirs: [from] })).toMatchObject({ migrated: false, reason: "already-in-use" });
    expect(readFileSync(join(to, "config.json"), "utf8")).toBe("new");
  });

  it("copies the older folder when the newer inherited one has no files", () => {
    const root = home();
    const empty = join(root, ".openmausbot");
    const older = join(root, ".opengrokbot");
    mkdirSync(empty, { recursive: true });
    mkdirSync(older, { recursive: true });
    writeFileSync(join(older, "config.json"), "older");
    const to = join(root, ".agentsfera");
    expect(migrateDataDir({ target: to, legacyDirs: [empty, older] })).toMatchObject({ migrated: true, from: older });
    expect(readFileSync(join(to, "config.json"), "utf8")).toBe("older");
  });

  it("does nothing when no inherited folder exists", () => {
    const root = home();
    expect(migrateDataDir({ target: join(root, ".agentsfera"), legacyDirs: [join(root, ".openmausbot")] })).toMatchObject({ migrated: false, reason: "nothing-to-migrate" });
  });

  it("a failed copy leaves no partial target behind and the source untouched", () => {
    const root = home();
    const from = join(root, ".openmausbot");
    mkdirSync(from, { recursive: true });
    writeFileSync(join(from, "config.json"), "keep");
    const to = join(root, ".agentsfera");
    const result = migrateDataDir({ target: to, legacyDirs: [from], copy: () => { throw new Error("disk full"); } });
    expect(result).toMatchObject({ migrated: false, reason: "failed" });
    expect(result.error).toMatch(/disk full/);
    expect(existsSync(to)).toBe(false);
    expect(existsSync(`${to}.migrating`)).toBe(false);
    expect(readFileSync(join(from, "config.json"), "utf8")).toBe("keep");
  });

  it("rolls back only a folder the migration created, leaving the inherited data readable", () => {
    const root = home();
    const from = join(root, ".openmausbot");
    mkdirSync(from, { recursive: true });
    writeFileSync(join(from, "config.json"), "keep");
    const to = join(root, ".agentsfera");
    migrateDataDir({ target: to, legacyDirs: [from] });
    expect(rollbackDataDir({ target: to })).toEqual({ rolledBack: true, reason: "removed-copy" });
    expect(existsSync(to)).toBe(false);
    expect(readFileSync(join(from, "config.json"), "utf8")).toBe("keep");
    const other = join(root, ".not-migrated");
    mkdirSync(other);
    expect(rollbackDataDir({ target: other })).toEqual({ rolledBack: false, reason: "no-migration" });
    expect(existsSync(other)).toBe(true);
  });
});
