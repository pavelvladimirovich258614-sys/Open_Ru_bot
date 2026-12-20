// Stage a self-contained Windows x64 Python runtime for the built-in MCP
// connectors under dist-native/mcp-python/win32-x64: python.exe, its stdlib,
// DLLs and the exact dependency closure of packages/mcp-connectors. Built from
// an existing local CPython 3.12 install without touching the network or drive
// C. Output is deterministic: sorted inputs, fixed exclusions, no timestamps.
import { spawnSync } from "node:child_process";
import {
  copyFileSync,
  existsSync,
  mkdirSync,
  readFileSync,
  readdirSync,
  renameSync,
  rmSync,
  statSync,
  writeFileSync,
} from "node:fs";
import { dirname, isAbsolute, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
export const TARGET = "win32-x64";
export const STAGE_RELATIVE = join("dist-native", "mcp-python", TARGET);
export const DEFAULT_SOURCE = "D:\\Python312";

const STDLIB_EXCLUDED = new Set([
  "site-packages",
  "dist-packages",
  "test",
  "tests",
  "idlelib",
  "tkinter",
  "turtledemo",
  "ensurepip",
  "lib2to3",
  "venv",
  "__pycache__",
]);
const PACKAGE_EXCLUDED_PARTS = new Set(["__pycache__"]);

/** Root requirements from packages/mcp-connectors/pyproject.toml. */
export function connectorRequirements(pyprojectText) {
  const block = /^dependencies\s*=\s*\[([\s\S]*?)\]/m.exec(pyprojectText);
  if (!block) throw new Error("packages/mcp-connectors/pyproject.toml has no [project] dependencies list");
  const requirements = [...block[1].matchAll(/"([^"]+)"/g)].map((match) => match[1].trim()).filter(Boolean);
  if (requirements.length === 0) throw new Error("packages/mcp-connectors/pyproject.toml lists no dependencies");
  return requirements;
}

export function parseArgs(args) {
  let source = process.env.OMB_MCP_PYTHON_SOURCE?.trim() || null;
  for (let index = 0; index < args.length; index += 1) {
    const arg = args[index];
    if (arg === "--source" && args[index + 1]) source = args[++index];
    else if (arg.startsWith("--source=")) source = arg.slice("--source=".length);
    else throw new Error(`Usage: node scripts/prepare-mcp-runtime.mjs [--source <python-install-dir>]`);
  }
  return { source };
}

export function defaultSourcePython() {
  if (process.env.OMB_MCP_PYTHON_SOURCE?.trim()) return process.env.OMB_MCP_PYTHON_SOURCE.trim();
  const local = join(DEFAULT_SOURCE, "python.exe");
  return existsSync(local) ? DEFAULT_SOURCE : null;
}

function cleanEnvironment(extra = {}) {
  return {
    ...(process.env.SystemRoot ? { SystemRoot: process.env.SystemRoot } : {}),
    ...(process.env.SYSTEMROOT ? { SYSTEMROOT: process.env.SYSTEMROOT } : {}),
    PYTHONNOUSERSITE: "1",
    PYTHONDONTWRITEBYTECODE: "1",
    PYTHONIOENCODING: "utf-8",
    ...extra,
  };
}

const PROBE = String.raw`
import importlib.metadata as metadata
import json
import struct
import sys
import sysconfig

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

roots = sys.argv[1:]
by_name = {canonicalize_name(dist.metadata["Name"]): dist for dist in metadata.distributions()}
resolved = {}
processed_extras = {}
queue = [Requirement(spec) for spec in roots]
missing = []
conflicts = []
while queue:
    requirement = queue.pop()
    name = canonicalize_name(requirement.name)
    dist = by_name.get(name)
    if dist is None:
        missing.append(str(requirement))
        continue
    if requirement.specifier and not requirement.specifier.contains(dist.version, prereleases=True):
        conflicts.append(f"{requirement} conflicts with installed {name}=={dist.version}")
        continue
    resolved[name] = dist
    wanted_extras = {canonicalize_name(extra) for extra in requirement.extras} or {""}
    done = processed_extras.setdefault(name, set())
    fresh = wanted_extras - done
    if not fresh:
        continue
    done.update(fresh)
    for child in dist.requires or []:
        parsed = Requirement(child)
        if parsed.marker is None or any(parsed.marker.evaluate({"extra": extra}) for extra in fresh):
            queue.append(parsed)

packages = []
for name in sorted(resolved):
    dist = resolved[name]
    packages.append({
        "name": dist.metadata["Name"],
        "version": dist.version,
        "files": [str(f) for f in (dist.files or [])],
    })

print(json.dumps({
    "implementation": sys.implementation.name,
    "version": list(sys.version_info[:3]),
    "versionString": ".".join(str(part) for part in sys.version_info[:3]),
    "platform": sys.platform,
    "platformTag": sysconfig.get_platform(),
    "pointerBits": struct.calcsize("P") * 8,
    "executable": sys.executable,
    "prefix": sys.prefix,
    "purelib": sysconfig.get_path("purelib"),
    "dll": f"python{sys.version_info[0]}{sys.version_info[1]}.dll",
    "packages": packages,
    "missing": missing,
    "conflicts": conflicts,
}))
`;

function runSourcePython(sourceDir, requirements) {
  const python = join(sourceDir, "python.exe");
  if (!existsSync(python)) throw new Error(`Source Python not found: ${python}. Pass --source or set OMB_MCP_PYTHON_SOURCE.`);
  const result = spawnSync(python, ["-s", "-B", "-P", "-c", PROBE, ...requirements], {
    cwd: sourceDir,
    env: cleanEnvironment(),
    encoding: "utf8",
    maxBuffer: 64 * 1024 * 1024,
  });
  if (result.error) throw new Error(`Could not run ${python}: ${result.error.message}`);
  if (result.status !== 0) throw new Error(`Dependency probe failed in ${python}:\n${result.stderr || result.stdout}`);
  let probe;
  try {
    probe = JSON.parse(result.stdout);
  } catch {
    throw new Error(`Dependency probe in ${python} did not print JSON:\n${result.stdout}\n${result.stderr}`);
  }
  return probe;
}

function validateProbe(probe, sourceDir) {
  if (probe.implementation !== "cpython") throw new Error(`Source Python must be CPython, got ${probe.implementation}`);
  if (probe.platform !== "win32") throw new Error(`Source Python must be a Windows build, got platform ${probe.platform}`);
  if (probe.pointerBits !== 64) throw new Error(`Source Python must be 64-bit, got ${probe.pointerBits}-bit`);
  if (probe.platformTag !== "win-amd64") {
    throw new Error(`Source Python must be a win-amd64 CPython build, got ${probe.platformTag || "unknown"}`);
  }
  if (probe.version[0] !== 3 || probe.version[1] < 12) throw new Error(`Source Python must be 3.12+, got ${probe.versionString}`);
  if (probe.missing.length > 0) throw new Error(`Source Python lacks required packages: ${probe.missing.join(", ")}`);
  if (probe.conflicts.length > 0) throw new Error(`Source Python has dependency conflicts:\n${probe.conflicts.join("\n")}`);
  const purelib = resolve(sourceDir, "Lib", "site-packages");
  if (resolve(probe.purelib).toLowerCase() !== purelib.toLowerCase()) {
    throw new Error(`Source Python site-packages is ${probe.purelib}, expected ${purelib}`);
  }
}

function inside(directory, candidate) {
  const rel = relative(directory, candidate);
  return rel !== "" && rel !== ".." && !rel.startsWith(`..${sep}`) && !isAbsolute(rel);
}

function copyTree(sourceDir, targetDir, options) {
  let files = 0;
  let bytes = 0;
  function visit(currentSource, currentTarget, prefix = "") {
    mkdirSync(currentTarget, { recursive: true });
    for (const entry of readdirSync(currentSource, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      const path = prefix ? `${prefix}/${entry.name}` : entry.name;
      if (options.exclude?.(path, entry)) continue;
      const from = join(currentSource, entry.name);
      const to = join(currentTarget, entry.name);
      if (entry.isDirectory()) {
        visit(from, to, path);
      } else if (entry.isFile()) {
        copyFileSync(from, to);
        files += 1;
        bytes += statSync(from).size;
      } else {
        throw new Error(`Unsupported file type in source runtime: ${from}`);
      }
    }
  }
  visit(sourceDir, targetDir);
  return { files, bytes };
}

function normalizePackageFile(sitePackages, raw, distribution) {
  const path = raw.replaceAll("\\", "/");
  const parts = path.split("/");
  if (path.startsWith("/") || /^[A-Za-z]:/.test(path) || parts.includes("..")) return null;
  if (parts.some((part) => PACKAGE_EXCLUDED_PARTS.has(part))) return null;
  if (path.endsWith(".pyc") || path.endsWith(".pyo")) return null;
  const source = join(sitePackages, ...parts);
  if (!inside(sitePackages, source)) return null;
  if (!existsSync(source)) throw new Error(`${distribution} lists a missing file: ${path}`);
  return { path, source };
}

function copyRuntimeFiles(sourceDir, stageDir, probe) {
  const files = [
    "python.exe",
    "pythonw.exe",
    "python3.dll",
    probe.dll,
    "vcruntime140.dll",
    "vcruntime140_1.dll",
    "LICENSE.txt",
  ];
  let copied = 0;
  let bytes = 0;
  for (const name of files) {
    const from = join(sourceDir, name);
    if (!existsSync(from)) {
      if (name === "python.exe" || name === probe.dll || name === "python3.dll" || name === "LICENSE.txt") {
        throw new Error(`Source Python is missing ${name}: ${from}`);
      }
      continue;
    }
    copyFileSync(from, join(stageDir, name));
    copied += 1;
    bytes += statSync(from).size;
  }
  return { files: copied, bytes };
}

function verifyStaged(stageDir, probe) {
  const python = join(stageDir, "python.exe");
  const code = [
    "import json, sys, importlib.metadata as m",
    "import fastmcp, mcp, httpx, pydantic",
    "print(json.dumps({",
    "  'executable': sys.executable,",
    "  'prefix': sys.prefix,",
    "  'versions': {n: m.version(n) for n in ('fastmcp', 'mcp', 'httpx', 'pydantic')},",
    "}))",
  ].join("\n");
  const result = spawnSync(python, ["-s", "-B", "-P", "-c", code], {
    cwd: stageDir,
    env: cleanEnvironment(),
    encoding: "utf8",
    timeout: 120_000,
  });
  if (result.error) throw new Error(`Staged Python failed to start: ${result.error.message}`);
  if (result.status !== 0) throw new Error(`Staged Python could not import the connector packages:\n${result.stderr || result.stdout}`);
  const checked = JSON.parse(result.stdout);
  if (resolve(checked.executable).toLowerCase() !== resolve(python).toLowerCase()) {
    throw new Error(`Staged Python resolved itself to ${checked.executable}, expected ${python}`);
  }
  if (resolve(checked.prefix).toLowerCase() !== resolve(stageDir).toLowerCase()) {
    throw new Error(`Staged Python prefix is ${checked.prefix}, expected ${stageDir}`);
  }
  for (const name of ["fastmcp", "mcp", "httpx", "pydantic"]) {
    const want = probe.packages.find((pkg) => pkg.name.toLowerCase() === name);
    if (want && checked.versions[name] !== want.version) {
      throw new Error(`Staged Python reports ${name} ${checked.versions[name]}, expected ${want.version}`);
    }
  }
  return checked.versions;
}

export function stageRuntime({ sourceDir, repoRoot = root }) {
  if (process.platform !== "win32") throw new Error("prepare-mcp-runtime.mjs stages a Windows x64 runtime and must run on Windows");
  if (!sourceDir) throw new Error(`Source Python not found (looked for ${DEFAULT_SOURCE}). Pass --source or set OMB_MCP_PYTHON_SOURCE.`);
  const source = resolve(sourceDir);
  const requirements = connectorRequirements(readFileSync(join(repoRoot, "packages", "mcp-connectors", "pyproject.toml"), "utf8"));
  const probe = runSourcePython(source, requirements);
  validateProbe(probe, source);

  const sitePackagesSource = join(source, "Lib", "site-packages");
  const parent = join(repoRoot, "dist-native", "mcp-python");
  const target = join(parent, TARGET);
  const staging = join(parent, `.${TARGET}.tmp-${process.pid}`);
  rmSync(staging, { recursive: true, force: true });
  mkdirSync(join(staging, "Lib", "site-packages"), { recursive: true });

  let totals = { files: 0, bytes: 0 };
  try {
    const runtime = copyRuntimeFiles(source, staging, probe);
    const dlls = copyTree(join(source, "DLLs"), join(staging, "DLLs"), {
      exclude: (path) => STDLIB_EXCLUDED.has(path.split("/").pop()) || path.endsWith(".pyc") || path.endsWith(".pyo"),
    });
    const stdlib = copyTree(join(source, "Lib"), join(staging, "Lib"), {
      exclude: (path, entry) => (entry.isDirectory() && STDLIB_EXCLUDED.has(path.split("/").pop())) || path.endsWith(".pyc") || path.endsWith(".pyo"),
    });
    totals.files += runtime.files + dlls.files + stdlib.files;
    totals.bytes += runtime.bytes + dlls.bytes + stdlib.bytes;

    const sitePackagesTarget = join(staging, "Lib", "site-packages");
    const seen = new Set();
    let packageFiles = 0;
    let packageBytes = 0;
    for (const distribution of probe.packages) {
      for (const raw of distribution.files) {
        const file = normalizePackageFile(sitePackagesSource, raw, distribution.name);
        if (!file || seen.has(file.path)) continue;
        seen.add(file.path);
        const destination = join(sitePackagesTarget, ...file.path.split("/"));
        mkdirSync(dirname(destination), { recursive: true });
        copyFileSync(file.source, destination);
        packageFiles += 1;
        packageBytes += statSync(file.source).size;
      }
    }
    totals.files += packageFiles;
    totals.bytes += packageBytes;

    const manifest = {
      schemaVersion: 1,
      target: TARGET,
      python: probe.versionString,
      executable: "python.exe",
      packages: Object.fromEntries(probe.packages.map((pkg) => [pkg.name, pkg.version]).sort(([a], [b]) => a.localeCompare(b))),
    };
    writeFileSync(join(staging, "manifest.json"), `${JSON.stringify(manifest, null, 2)}\n`);

    const verified = verifyStaged(staging, probe);
    rmSync(target, { recursive: true, force: true });
    mkdirSync(parent, { recursive: true });
    renameSync(staging, target);
    return { target, totals, probe, verified };
  } catch (error) {
    rmSync(staging, { recursive: true, force: true });
    throw error;
  }
}

function main() {
  const { source } = parseArgs(process.argv.slice(2));
  const result = stageRuntime({ sourceDir: source ?? defaultSourcePython() });
  const megabytes = (result.totals.bytes / 1048576).toFixed(1);
  console.log(`[mcp-runtime] staged Python ${result.probe.versionString} (${result.probe.packages.length} distributions, ${result.totals.files} files, ${megabytes} MB) -> ${relative(root, result.target)}`);
  console.log(`[mcp-runtime] imports ok: ${Object.entries(result.verified).map(([name, version]) => `${name} ${version}`).join(", ")}`);
}

if (resolve(process.argv[1] ?? "") === fileURLToPath(import.meta.url)) {
  try {
    main();
  } catch (error) {
    console.error(`[mcp-runtime] ${error instanceof Error ? error.message : String(error)}`);
    process.exit(1);
  }
}
