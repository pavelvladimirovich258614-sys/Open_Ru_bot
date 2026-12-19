import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { migrateUserDataDir, rollbackUserDataDir, USERDATA_MIGRATION_FILE } from "./userdata-migration.mjs";

function sandbox() {
  const root = mkdtempSync(join(tmpdir(), "omb-userdata-"));
  const appData = join(root, "appdata");
  mkdirSync(appData, { recursive: true });
  return { root, appData, cleanup: () => rmSync(root, { recursive: true, force: true }) };
}

test("copies the inherited userData folder into the branded one and keeps the original", () => {
  const s = sandbox();
  try {
    const legacy = join(s.appData, "OpenMausBot");
    mkdirSync(legacy, { recursive: true });
    writeFileSync(join(legacy, "desktop-prefs.json"), JSON.stringify({ language: "ru", analytics: false }));
    const target = join(s.appData, "Open_Ru_bot");
    const result = migrateUserDataDir({ appData: s.appData, target, legacyDirs: ["OpenMausBot"], now: () => "2026-12-19T00:00:00.000Z" });
    assert.equal(result.migrated, true);
    assert.equal(result.reason, "copied");
    assert.equal(readFileSync(join(target, "desktop-prefs.json"), "utf8"), JSON.stringify({ language: "ru", analytics: false }));
    assert.equal(existsSync(join(legacy, "desktop-prefs.json")), true, "the source folder is untouched");
    const marker = JSON.parse(readFileSync(join(target, USERDATA_MIGRATION_FILE), "utf8"));
    assert.deepEqual(marker, { from: legacy, to: target, at: "2026-12-19T00:00:00.000Z", mode: "copy", sourceKept: true });
  } finally { s.cleanup(); }
});

test("never overwrites an existing branded folder, so a second launch is a no-op", () => {
  const s = sandbox();
  try {
    const legacy = join(s.appData, "OpenMausBot");
    const target = join(s.appData, "Open_Ru_bot");
    mkdirSync(legacy, { recursive: true });
    mkdirSync(target, { recursive: true });
    writeFileSync(join(legacy, "desktop-prefs.json"), "old");
    writeFileSync(join(target, "desktop-prefs.json"), "new");
    const result = migrateUserDataDir({ appData: s.appData, target, legacyDirs: ["OpenMausBot"] });
    assert.equal(result.migrated, false);
    assert.equal(result.reason, "already-in-use");
    assert.equal(readFileSync(join(target, "desktop-prefs.json"), "utf8"), "new");
  } finally { s.cleanup(); }
});

test("does nothing when there is no legacy folder to copy", () => {
  const s = sandbox();
  try {
    const result = migrateUserDataDir({ appData: s.appData, target: join(s.appData, "Open_Ru_bot"), legacyDirs: ["OpenMausBot"] });
    assert.equal(result.migrated, false);
    assert.equal(result.reason, "nothing-to-migrate");
  } finally { s.cleanup(); }
});

test("a failed copy reports the failure and leaves the original in place", () => {
  const s = sandbox();
  try {
    const legacy = join(s.appData, "OpenMausBot");
    mkdirSync(legacy, { recursive: true });
    writeFileSync(join(legacy, "desktop-prefs.json"), "data");
    const result = migrateUserDataDir({
      appData: s.appData, target: join(s.appData, "Open_Ru_bot"), legacyDirs: ["OpenMausBot"],
      copy: () => { throw new Error("disk full"); },
    });
    assert.equal(result.migrated, false);
    assert.equal(result.reason, "failed");
    assert.match(result.error, /disk full/);
    assert.equal(readFileSync(join(legacy, "desktop-prefs.json"), "utf8"), "data");
  } finally { s.cleanup(); }
});

test("rollback removes only a folder this migration created and leaves the source readable", () => {
  const s = sandbox();
  try {
    const legacy = join(s.appData, "OpenMausBot");
    const target = join(s.appData, "Open_Ru_bot");
    mkdirSync(legacy, { recursive: true });
    writeFileSync(join(legacy, "desktop-prefs.json"), "keep");
    migrateUserDataDir({ appData: s.appData, target, legacyDirs: ["OpenMausBot"] });
    assert.equal(rollbackUserDataDir({ target }).rolledBack, true);
    assert.equal(existsSync(target), false);
    assert.equal(readFileSync(join(legacy, "desktop-prefs.json"), "utf8"), "keep");
    assert.equal(rollbackUserDataDir({ target }).rolledBack, false, "a folder without the marker is never removed");
  } finally { s.cleanup(); }
});
