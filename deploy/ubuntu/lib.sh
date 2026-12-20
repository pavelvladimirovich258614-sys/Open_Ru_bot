#!/usr/bin/env bash
# Shared helpers for the Open_Ru_bot Ubuntu/systemd deployment scripts.
# Sourced by install-systemd.sh, backup.sh, restore.sh and update.sh; not run directly.
# shellcheck shell=bash

APP_DIR="${APP_DIR:-/opt/open-rubot}"
RELEASES_DIR="$APP_DIR/releases"
CURRENT_LINK="$APP_DIR/current"
BIN_DIR="$APP_DIR/bin"
SERVICE="${SERVICE_NAME:-open-ru-bot}"
SERVICE_USER="${SERVICE_USER:-openrubot}"
DATA_ROOT="${DATA_ROOT:-/var/lib/open-ru-bot}"
DATA_DIR="${DATA_DIR:-$DATA_ROOT/data}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/open-rubot}"
ETC_DIR="${ETC_DIR:-/etc/open-rubot}"
ENV_FILE="${ENV_FILE:-$ETC_DIR/server.env}"
# Root-owned: the service user must never be able to point a rollback at another path.
STATE_DIR="${STATE_DIR:-/var/lib/open-rubot-update}"
STATE_FILE="$STATE_DIR/update-state.env"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:8799/api/health}"
# The internal app id /api/health returns (kept for wire compatibility, not the visible brand).
HEALTH_APP_ID="openmausbot"
REPO_URL="https://github.com/pavelvladimirovich258614-sys/Open_Ru_bot"

say() { printf '%s\n' "$*"; }
warn() { printf 'WARNING: %s\n' "$*" >&2; }
die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

require_root() {
  [ "$(id -u)" -eq 0 ] || die "Run as root (sudo)."
}

require_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "Required command not found: $1"
}

service_active() {
  systemctl is-active --quiet "$SERVICE" 2>/dev/null
}

stop_service() {
  if service_active; then
    systemctl stop "$SERVICE"
    i=0
    while service_active && [ "$i" -lt 20 ]; do
      sleep 1
      i=$((i + 1))
    done
    service_active && die "Service $SERVICE did not stop within 20 seconds."
  fi
  return 0
}

start_service() {
  systemctl start "$SERVICE"
}

wait_health() {
  # wait_health [timeout-seconds]: true once /api/health answers as Open_Ru_bot.
  timeout="${1:-120}"
  elapsed=0
  while [ "$elapsed" -lt "$timeout" ]; do
    if curl -fsS --max-time 3 "$HEALTH_URL" 2>/dev/null | grep -q "$HEALTH_APP_ID"; then
      return 0
    fi
    sleep 2
    elapsed=$((elapsed + 2))
  done
  return 1
}

find_python312() {
  for candidate in python3.12 python3 python; do
    if command -v "$candidate" >/dev/null 2>&1; then
      if "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)' 2>/dev/null; then
        command -v "$candidate"
        return 0
      fi
    fi
  done
  return 1
}

require_node24() {
  require_cmd node
  major="$(node -p 'parseInt(process.versions.node, 10)' 2>/dev/null || echo 0)"
  [ "$major" -ge 24 ] || die "Node.js 24+ is required (found $(node --version 2>/dev/null || echo none))."
}

require_python312() {
  # require_python312: sets PYTHON_BIN to a Python >= 3.12 with working venv/ensurepip, or explains how to install one.
  PYTHON_BIN="$(find_python312 || true)"
  if [ -z "$PYTHON_BIN" ]; then
    die "Python 3.12+ is required for the built-in MCP connectors (packages/mcp-connectors).
  Ubuntu 24.04: sudo apt-get install -y python3.12 python3.12-venv
  Ubuntu 22.04: sudo add-apt-repository -y ppa:deadsnakes/ppa && sudo apt-get update && sudo apt-get install -y python3.12 python3.12-venv"
  fi
  if ! "$PYTHON_BIN" -c 'import ensurepip' >/dev/null 2>&1; then
    die "$PYTHON_BIN exists but its venv module is missing. Install the matching venv package first (for example: sudo apt-get install -y python3.12-venv)."
  fi
}

verify_sqlite() {
  # verify_sqlite <path-to-messages.db>: read-only SQLite integrity_check, skipped when the file is absent.
  db="$1"
  [ -f "$db" ] || return 0
  if command -v python3 >/dev/null 2>&1; then
    python3 - "$db" <<'PY'
import sqlite3, sys
path = sys.argv[1]
uri = "file:" + path.replace("%", "%25").replace("?", "%3f").replace("#", "%23") + "?mode=ro"
conn = sqlite3.connect(uri, uri=True)
rows = conn.execute("PRAGMA integrity_check").fetchall()
result = "; ".join(str(row[0]) for row in rows)
if result != "ok":
    raise SystemExit("integrity_check failed: " + result)
PY
  elif command -v sqlite3 >/dev/null 2>&1; then
    result="$(sqlite3 "$db" 'PRAGMA integrity_check;')"
    [ "$result" = "ok" ] || { printf 'integrity_check failed: %s\n' "$result" >&2; return 1; }
  else
    printf 'No python3 or sqlite3 available to verify %s\n' "$db" >&2
    return 1
  fi
}

extract_and_verify_archive() {
  # extract_and_verify_archive <archive.tar.gz> <empty-destination-dir>
  # Checks the .sha256 sidecar when present, gzip/tar integrity, a data/ folder and SQLite health.
  archive="$1"
  dest="$2"
  [ -f "$archive" ] || { printf 'Archive not found: %s\n' "$archive" >&2; return 1; }
  if [ -f "$archive.sha256" ]; then
    ( cd "$(dirname "$archive")" && sha256sum -c --status "$(basename "$archive").sha256" ) \
      || { printf 'SHA-256 verification failed: %s\n' "$archive" >&2; return 1; }
  else
    printf 'WARNING: no .sha256 sidecar for %s; skipping checksum check.\n' "$archive" >&2
  fi
  gzip -t "$archive" || { printf 'gzip integrity check failed: %s\n' "$archive" >&2; return 1; }
  tar -tzf "$archive" >/dev/null || { printf 'tar listing failed: %s\n' "$archive" >&2; return 1; }
  rm -rf "$dest"
  mkdir -p "$dest"
  tar -xzf "$archive" -C "$dest" || { printf 'tar extraction failed: %s\n' "$archive" >&2; return 1; }
  [ -d "$dest/data" ] || { printf 'Archive has no data/ folder: %s\n' "$archive" >&2; return 1; }
  verify_sqlite "$dest/data/messages.db" || { printf 'SQLite integrity check failed: %s\n' "$archive" >&2; return 1; }
  return 0
}

replace_data_dir() {
  # replace_data_dir <verified-data-dir> <target-data-dir> <label>
  # Renames the live data aside as <target>.before-<label>-<stamp> (SAFETY_PATH) and moves
  # the verified copy into place on the same filesystem. Ownership follows the service user.
  src="$1"
  target="$2"
  label="$3"
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  parent="$(dirname "$target")"
  mkdir -p "$parent"
  SAFETY_PATH=""
  if [ -e "$target" ]; then
    SAFETY_PATH="$target.before-$label-$stamp"
    rm -rf "$SAFETY_PATH"
    mv "$target" "$SAFETY_PATH" || { SAFETY_PATH=""; return 1; }
  fi
  if ! mv "$src" "$target"; then
    [ -n "$SAFETY_PATH" ] && mv "$SAFETY_PATH" "$target"
    SAFETY_PATH=""
    return 1
  fi
  chmod 700 "$target"
  if id -u "$SERVICE_USER" >/dev/null 2>&1; then
    chown -R "$SERVICE_USER:$SERVICE_USER" "$target"
  fi
  return 0
}

build_source() {
  # build_source <source-checkout>: builds dist/ (web UI) and dist-server/ (server bundle).
  src="$1"
  require_node24
  if ! command -v pnpm >/dev/null 2>&1; then
    if command -v corepack >/dev/null 2>&1; then
      corepack enable >/dev/null 2>&1 || true
    fi
    command -v pnpm >/dev/null 2>&1 || npm install -g pnpm@10.33.0 --no-audit --no-fund
  fi
  say "Building Open_Ru_bot from $src (this takes several minutes)..."
  (
    cd "$src"
    ELECTRON_SKIP_BINARY_DOWNLOAD=1 pnpm install --frozen-lockfile
    NODE_OPTIONS="--max-old-space-size=${BUILD_HEAP_MB:-6144}" pnpm build
    pnpm build:server
  )
}

check_source_artifacts() {
  src="$1"
  for file in \
    dist/index.html \
    dist-server/index.js \
    dist-server/server-launcher.js \
    dist-server/openmausbot.js \
    skills \
    packages/mcp-connectors/src/openrubot_mcp/__init__.py \
    packages/mcp-connectors/pyproject.toml; do
    [ -e "$src/$file" ] || die "Missing build artifact: $src/$file (run without --skip-build, or build with pnpm build && pnpm build:server)."
  done
}

create_release() {
  # create_release <source-checkout> <release-id> [python3.12-path]
  # Stages an immutable, root-owned release under $RELEASES_DIR and sets RELEASE_PATH.
  src="$1"
  id="$2"
  python="${3:-}"
  release="$RELEASES_DIR/$id"
  [ ! -e "$release" ] || die "Release already exists: $release"
  (
    set -e
    install -d -m 755 "$release" "$release/packages/mcp-connectors"
    cp -a "$src/dist-server" "$release/dist-server"
    cp -a "$src/dist" "$release/dist"
    cp -a "$src/skills" "$release/skills"
    cp -a "$src/packages/mcp-connectors/src" "$release/packages/mcp-connectors/src"
    cp -a "$src/packages/mcp-connectors/pyproject.toml" "$src/packages/mcp-connectors/README.md" "$release/packages/mcp-connectors/"
  ) || { rm -rf "$release"; die "Could not copy release files into $release"; }
  if [ -n "$python" ]; then
    (
      set -e
      "$python" -m venv "$release/.venv"
      "$release/.venv/bin/pip" install --no-cache-dir --disable-pip-version-check "$release/packages/mcp-connectors" >/dev/null
      "$release/.venv/bin/python" -c "import fastmcp, httpx, mcp, pydantic, openrubot_mcp.runtime"
    ) || {
      rm -rf "$release"
      die "Could not build the Python MCP connectors environment in $release/.venv (check python3.12-venv and network access to PyPI)."
    }
  fi
  {
    printf 'id=%s\n' "$id"
    printf 'created_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    printf 'commit=%s\n' "$(git -C "$src" rev-parse HEAD 2>/dev/null || echo unknown)"
  } > "$release/RELEASE"
  chown -R root:root "$release"
  chmod -R a+rX,go-w "$release"
  RELEASE_PATH="$release"
}

current_release() {
  readlink -f "$CURRENT_LINK" 2>/dev/null || true
}

switch_current() {
  # switch_current <release-dir>: atomically repoints $CURRENT_LINK.
  target="$1"
  [ -d "$target" ] || die "Release directory not found: $target"
  ln -sfn "$target" "$CURRENT_LINK.new"
  mv -Tf "$CURRENT_LINK.new" "$CURRENT_LINK"
}

write_update_state() {
  # write_update_state <previous-release> <pre-update-backup> <current-release>
  install -d -m 700 "$STATE_DIR"
  (
    umask 077
    {
      printf 'PREVIOUS_RELEASE=%s\n' "$1"
      printf 'PREVIOUS_BACKUP=%s\n' "$2"
      printf 'CURRENT_RELEASE=%s\n' "$3"
      printf 'UPDATED_AT=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    } > "$STATE_FILE"
  )
  chmod 600 "$STATE_FILE"
}
