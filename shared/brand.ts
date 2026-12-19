import raw from "./brand.json" with { type: "json" };

export interface BrandIdentity {
  /** The product's display name in the edition's default language (Russian). */
  name: string;
  /** The product's Latin name used in English copy and technical titles. */
  latinName: string;
  /** Technical identifier: package name, protocol-free slug, file prefixes. */
  id: string;
  appId: string;
  desktopName: string;
  protocol: string;
  legacyProtocols: readonly string[];
  /** Server data folder under the home directory. */
  dataDir: string;
  legacyDataDirs: readonly string[];
  /** Electron's userData folder name under the OS app-data directory. */
  userDataDir: string;
  legacyUserDataDirs: readonly string[];
  repository: { owner: string; repo: string };
  updateChannel: { provider: "github"; owner: string; repo: string };
}

export const BRAND: BrandIdentity = { ...raw, updateChannel: { ...raw.updateChannel, provider: "github" } };
export const BRAND_REPOSITORY_URL = `https://github.com/${BRAND.repository.owner}/${BRAND.repository.repo}`;
