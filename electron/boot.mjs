// The desktop app's entry (package.json "main"): the brand's userData folder first (migrating a copy of the
// inherited folder when one exists), then Node's compile cache for this process, then the app itself.
import module from "node:module";
import { join } from "node:path";
import { app } from "electron";

import { BRAND } from "./brand.mjs";
import { migrateUserDataDir } from "./userdata-migration.mjs";
import { mainCompileCacheDir, settleCompileCache } from "./main-compile-cache.mjs";

app.setName(BRAND.name);
try {
  const appData = app.getPath("appData");
  const target = join(appData, BRAND.userDataDir);
  const moved = migrateUserDataDir({ appData, target, legacyDirs: BRAND.legacyUserDataDirs });
  if (moved.migrated) console.warn(`[desktop] copied user data from ${moved.from} to ${moved.to}`);
  else if (moved.reason === "failed") console.warn(`[desktop] user data migration failed: ${moved.error ?? "unknown"}`);
  app.setPath("userData", target);
} catch (error) {
  console.warn(`[desktop] could not prepare the user data folder: ${error instanceof Error ? error.message : String(error)}`);
}

const root = mainCompileCacheDir({ packaged: app.isPackaged, userData: app.getPath("userData"), resourcesPath: process.resourcesPath });
let enabled = false;
if (root) {
  try {
    enabled = module.enableCompileCache(root).status === module.constants.compileCacheStatus.ENABLED;
  } catch {
  }
}

await import("./main.mjs");

if (enabled) setTimeout(() => settleCompileCache({ module, root }), 10_000).unref();
