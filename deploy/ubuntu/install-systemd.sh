#!/usr/bin/env bash
# Install Open_Ru_bot as a systemd service on Ubuntu 22.04/24.04 without Electron.
#
# Builds the web UI (dist/) and server bundle (dist-server/) from this checkout,
# stages an immutable release under /opt/open-rubot/releases/<id> with the
# /opt/open-rubot/current symlink, creates the non-root openrubot account and
# data folder /var/lib/open-ru-bot/data (HOME=/var/lib/open-ru-bot), installs a
# Python 3.12 venv with the built-in MCP connectors (packages/mcp-connectors),
# and enables open-ru-bot.service. Nothing listens publicly: put Nginx or Caddy
# in front of 127.0.0.1:8799/8800 (see docs/deployment-ubuntu.md).
#
# Usage: sudo deploy/ubuntu/install-systemd.sh [--source DIR] [--skip-build]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/ubuntu/lib.sh
. "$SCRIPT_DIR/lib.sh"

SOURCE="$(cd "$SCRIPT_DIR/../.." && pwd)"
SKIP_BUILD=0

usage() {
  cat <<EOF
Install Open_Ru_bot as a systemd service (Ubuntu 22.04/24.04, no Electron).

Usage: sudo $0 [options]

Options:
  --source DIR   repository checkout to build from (default: $SOURCE)
  --skip-build   use existing dist/ and dist-server/ in the checkout
  -h, --help     show this help

Layout:
  /opt/open-rubot/releases/<id>   immutable release (code, web UI, venv)
  /opt/open-rubot/current         symlink to the active release
  /opt/open-rubot/bin             backup.sh, restore.sh, update.sh, lib.sh
  /var/lib/open-ru-bot/data       data folder (OMB_DATA_DIR), HOME=/var/lib/open-ru-bot
  /etc/open-rubot/server.env      settings (OMB_PUBLIC_URL, sign-in, ...)
  /etc/systemd/system/open-ru-bot.service
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --source) [ $# -ge 2 ] || die "--source needs a directory"; SOURCE="$2"; shift 2 ;;
    --skip-build) SKIP_BUILD=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown option: $1 (see --help)" ;;
  esac
done

require_root
require_cmd systemctl
for tool in tar gzip sha256sum curl install; do require_cmd "$tool"; done

if [ -r /etc/os-release ]; then
  # shellcheck disable=SC1091
  . /etc/os-release
  case "${ID:-} ${VERSION_ID:-}" in
    "ubuntu 22.04"|"ubuntu 24.04"|"debian 12") ;;
    *)
      if [ "${OMB_INSTALL_FORCE:-0}" != 1 ]; then
        die "This installer targets Ubuntu 22.04/24.04 (found ${PRETTY_NAME:-unknown}). Set OMB_INSTALL_FORCE=1 to try anyway."
      fi
      warn "Untested OS: ${PRETTY_NAME:-unknown}; continuing because OMB_INSTALL_FORCE=1."
      ;;
  esac
else
  die "Cannot read /etc/os-release; this installer is for Ubuntu 22.04/24.04."
fi

[ -d "$SOURCE" ] || die "Source checkout not found: $SOURCE"
SOURCE="$(cd "$SOURCE" && pwd)"
[ -f "$SOURCE/package.json" ] || die "$SOURCE does not look like an Open_Ru_bot checkout (no package.json)."

# Node.js 24+ (only installed when missing or older).
if ! command -v node >/dev/null 2>&1 || [ "$(node -p 'parseInt(process.versions.node, 10)' 2>/dev/null || echo 0)" -lt 24 ]; then
  if [ "$SKIP_BUILD" = 1 ]; then
    die "Node.js 24+ is required to run the server and there are no installed releases yet."
  fi
  say "Installing Node.js 24 from NodeSource..."
  export DEBIAN_FRONTEND=noninteractive
  apt-get update
  apt-get install -y ca-certificates curl gnupg
  curl -fsSL https://deb.nodesource.com/setup_24.x | bash -
  apt-get install -y nodejs
fi
require_node24
NODE_BIN="$(command -v node)"

# Python 3.12+ with venv for the built-in MCP connectors.
require_python312

if [ "$SKIP_BUILD" = 0 ]; then
  build_source "$SOURCE"
fi
check_source_artifacts "$SOURCE"

# Service account and folders.
if ! id -u "$SERVICE_USER" >/dev/null 2>&1; then
  useradd --system --create-home --home-dir "$DATA_ROOT" --shell /usr/sbin/nologin "$SERVICE_USER"
fi
install -d -m 700 -o "$SERVICE_USER" -g "$SERVICE_USER" "$DATA_ROOT"
install -d -m 700 -o "$SERVICE_USER" -g "$SERVICE_USER" "$DATA_DIR"
install -d -m 755 "$APP_DIR" "$RELEASES_DIR" "$BIN_DIR"
install -d -m 700 "$BACKUP_DIR"
install -d -m 750 -o root -g "$SERVICE_USER" "$ETC_DIR"
install -d -m 700 "$STATE_DIR"

previous="$(current_release)"
commit="$(git -C "$SOURCE" rev-parse --short HEAD 2>/dev/null || echo nogit)"
release_id="$(date -u +%Y%m%dT%H%M%SZ)-$commit"
create_release "$SOURCE" "$release_id" "$PYTHON_BIN"
say "Staged release: $RELEASE_PATH"

# Unit and admin scripts.
sed "s#^ExecStart=/usr/bin/node #ExecStart=$NODE_BIN #" "$SCRIPT_DIR/open-ru-bot.service" > /etc/systemd/system/open-ru-bot.service
chmod 644 /etc/systemd/system/open-ru-bot.service
for script in lib.sh backup.sh restore.sh update.sh; do
  install -m 755 "$SCRIPT_DIR/$script" "$BIN_DIR/$script"
done
if [ ! -f "$ENV_FILE" ]; then
  install -m 640 -o root -g "$SERVICE_USER" "$SCRIPT_DIR/server.env.example" "$ENV_FILE"
  say "Created $ENV_FILE — set OMB_PUBLIC_URL to your HTTPS address."
else
  chown root:"$SERVICE_USER" "$ENV_FILE"
  chmod 640 "$ENV_FILE"
fi

systemctl daemon-reload
systemctl enable "$SERVICE" >/dev/null
if [ -n "$previous" ] && [ -d "$previous" ] && [ "$previous" != "$RELEASE_PATH" ]; then
  say "Backing up data before switching from $(basename "$previous")..."
  DATA_DIR="$DATA_DIR" BACKUP_DIR="$BACKUP_DIR" "$SCRIPT_DIR/backup.sh" >/dev/null
fi
switch_current "$RELEASE_PATH"
systemctl restart "$SERVICE"

say "Waiting for $SERVICE to answer on $HEALTH_URL ..."
if wait_health "${HEALTH_TIMEOUT:-120}" && service_active; then
  say ""
  say "Open_Ru_bot is installed and running."
  say "  release:  $RELEASE_PATH"
  say "  data:     $DATA_DIR (user $SERVICE_USER)"
  say "  settings: $ENV_FILE"
  say "  unit:     /etc/systemd/system/open-ru-bot.service"
  say ""
  say "Next steps:"
  say "  1. Point your domain's A record at this server and set OMB_PUBLIC_URL in $ENV_FILE."
  say "  2. Put Nginx or Caddy in front (deploy/ubuntu/nginx-open-ru-bot.conf or Caddyfile; docs/deployment-ubuntu.md)."
  say "  3. systemctl restart $SERVICE"
  say "  4. Pair your first device:"
  say "     sudo -u $SERVICE_USER env HOME=$DATA_ROOT OMB_DATA_DIR=$DATA_DIR $NODE_BIN $CURRENT_LINK/dist-server/openmausbot.js pair --label \"First admin\""
  exit 0
fi

warn "The new release did not become healthy. Recent log:"
journalctl -u "$SERVICE" -n 40 --no-pager >&2 || true
if [ -n "$previous" ] && [ -d "$previous" ] && [ "$previous" != "$RELEASE_PATH" ]; then
  switch_current "$previous"
  systemctl restart "$SERVICE"
  if wait_health 60; then
    die "Install failed; restored the previous release $(basename "$previous")."
  fi
  die "Install failed and the previous release is not healthy either. Check: journalctl -u $SERVICE -n 100"
fi
die "Install failed. The release is staged at $RELEASE_PATH; fix the error and run update.sh or reinstall."
