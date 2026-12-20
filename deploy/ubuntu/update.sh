#!/usr/bin/env bash
# Build and install the next Open_Ru_bot release for the systemd service, with
# automatic rollback. Data is backed up first (backup.sh), the new release is
# staged under /opt/open-rubot/releases/<id>, /opt/open-rubot/current is switched
# atomically, and /api/health is awaited. If the new release is not healthy, the
# previous release and the pre-update data are put back automatically.
# `--rollback` repeats that rollback later (for a release that passed its health
# check but misbehaves for users).
#
# Usage:
#   sudo deploy/ubuntu/update.sh [--source DIR] [--skip-build] [--data-dir DIR]
#   sudo deploy/ubuntu/update.sh --rollback [--yes]
#   sudo deploy/ubuntu/update.sh --status
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/ubuntu/lib.sh
. "$SCRIPT_DIR/lib.sh"

MODE="update"
SOURCE=""
if [ -f "$SCRIPT_DIR/../../package.json" ] && [ -f "$SCRIPT_DIR/../../Dockerfile" ]; then
  SOURCE="$(cd "$SCRIPT_DIR/../.." && pwd)"
fi
SKIP_BUILD=0
ASSUME_YES=0

usage() {
  cat <<EOF
Update Open_Ru_bot (systemd) to the release built from a checkout, with rollback.

Usage:
  sudo $0 [--source DIR] [--skip-build] [--data-dir DIR]
  sudo $0 --rollback [--yes]
  sudo $0 --status

Options:
  --source DIR   repository checkout with the new code (default: this checkout)
  --skip-build   use existing dist/ and dist-server/ in the checkout
  --data-dir DIR data folder (default: $DATA_DIR)
  --rollback     switch back to the release and data from before the last update
  --yes          answer yes to the rollback prompt
  --status       show the current release, last update state and /api/health
  -h, --help     show this help

Environment:
  HEALTH_TIMEOUT  seconds to wait for /api/health (default: 120)
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --source) [ $# -ge 2 ] || die "--source needs a directory"; SOURCE="$2"; shift 2 ;;
    --skip-build) SKIP_BUILD=1; shift ;;
    --data-dir) [ $# -ge 2 ] || die "--data-dir needs a directory"; DATA_DIR="$2"; shift 2 ;;
    --rollback) MODE="rollback"; shift ;;
    --status) MODE="status"; shift ;;
    --yes) ASSUME_YES=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "Unknown option: $1 (see --help)" ;;
  esac
done
DATA_DIR="${DATA_DIR%/}"
[ -n "$DATA_DIR" ] || die "Refusing to use the filesystem root as the data folder."

show_status() {
  say "Service:  $SERVICE ($(systemctl is-active "$SERVICE" 2>/dev/null || echo unknown))"
  current="$(current_release)"
  say "Current:  ${current:-none}"
  if [ -n "$current" ] && [ -f "$current/RELEASE" ]; then
    sed 's/^/          /' "$current/RELEASE"
  fi
  if [ -f "$STATE_FILE" ] && [ -r "$STATE_FILE" ]; then
    say "Last update state ($STATE_FILE):"
    sed 's/^/          /' "$STATE_FILE"
  else
    say "Last update state: none recorded (or not readable without root)."
  fi
  if body="$(curl -fsS --max-time 3 "$HEALTH_URL" 2>/dev/null)"; then
    say "Health:   $body"
  else
    warn "Health endpoint did not answer: $HEALTH_URL"
    return 1
  fi
}

rollback_to() {
  # rollback_to <release-dir> <backup-archive> <label>: stops the service, restores the
  # backup (when present and verified), switches the release and checks health.
  target="$1"
  backup="$2"
  label="$3"
  say "Rolling back to $(basename "$target") and restoring data from $(basename "$backup") ..."
  stop_service
  if [ -f "$backup" ]; then
    tmp="$DATA_ROOT/.restore-$label-$$"
    if ! extract_and_verify_archive "$backup" "$tmp"; then
      rm -rf "$tmp"
      warn "Backup $backup failed verification; data was not changed."
      return 1
    fi
    if ! replace_data_dir "$tmp/data" "$DATA_DIR" "$label"; then
      rm -rf "$tmp"
      warn "Could not move the restored data into $DATA_DIR."
      return 1
    fi
    rm -rf "$tmp"
    say "Data restored; data from the failed release kept at: ${SAFETY_PATH:-none}"
  else
    warn "Pre-update backup missing ($backup); keeping the current data with the previous release."
  fi
  switch_current "$target"
  start_service
  if wait_health "${HEALTH_TIMEOUT:-120}" && service_active; then
    say "Rollback healthy: $(basename "$target")"
    return 0
  fi
  return 1
}

if [ "$MODE" = status ]; then
  show_status
  exit $?
fi

require_root

if [ "$MODE" = rollback ]; then
  [ -f "$STATE_FILE" ] || die "No update state at $STATE_FILE; there is nothing to roll back."
  # Root-owned state written by update.sh; values are paths under /opt and /var.
  # shellcheck disable=SC1090
  . "$STATE_FILE"
  [ -n "${PREVIOUS_RELEASE:-}" ] && [ -d "$PREVIOUS_RELEASE" ] || die "Previous release directory not found: ${PREVIOUS_RELEASE:-unset}"
  [ -n "${PREVIOUS_BACKUP:-}" ] && [ -f "$PREVIOUS_BACKUP" ] || die "Pre-update backup not found: ${PREVIOUS_BACKUP:-unset}"
  if [ "$ASSUME_YES" != 1 ]; then
    printf 'Roll back to %s and restore data from %s?\nEverything written since the update will be replaced; the current data is kept as a safety copy. [y/N] ' \
      "$(basename "$PREVIOUS_RELEASE")" "$(basename "$PREVIOUS_BACKUP")"
    read -r answer || answer=""
    case "$answer" in
      y|Y|yes|YES) ;;
      *) die "Cancelled. Nothing was changed." ;;
    esac
  fi
  if rollback_to "$PREVIOUS_RELEASE" "$PREVIOUS_BACKUP" "rollback"; then
    rm -f "$STATE_FILE"
    say "Rolled back to $(basename "$PREVIOUS_RELEASE"). Data from before the rollback kept at: ${SAFETY_PATH:-none}"
    exit 0
  fi
  die "Rollback did not become healthy. Inspect: journalctl -u $SERVICE -n 100; backup: $PREVIOUS_BACKUP"
fi

[ -n "$SOURCE" ] || die "Run this script from a checkout of the repository or pass --source DIR."
[ -d "$SOURCE" ] || die "Source checkout not found: $SOURCE"
SOURCE="$(cd "$SOURCE" && pwd)"

require_node24
require_python312
if [ "$SKIP_BUILD" = 0 ]; then
  build_source "$SOURCE"
fi
check_source_artifacts "$SOURCE"

prev="$(current_release)"
if [ -z "$prev" ] || [ ! -d "$prev" ]; then
  die "No installed release at $CURRENT_LINK. Run deploy/ubuntu/install-systemd.sh first."
fi

commit="$(git -C "$SOURCE" rev-parse --short HEAD 2>/dev/null || echo nogit)"
release_id="$(date -u +%Y%m%dT%H%M%SZ)-$commit"
create_release "$SOURCE" "$release_id" "$PYTHON_BIN"
new="$RELEASE_PATH"
say "Staged new release: $new"

say "Backing up data before the update..."
if ! backup_out="$(DATA_DIR="$DATA_DIR" BACKUP_DIR="$BACKUP_DIR" "$SCRIPT_DIR/backup.sh")"; then
  rm -rf "$new"
  die "Pre-update backup failed; nothing was switched (the staged release was removed)."
fi
printf '%s\n' "$backup_out" | sed 's/^/  /'
backup_archive="$(printf '%s\n' "$backup_out" | sed -n 's/^ARCHIVE=//p' | tail -n 1)"
if [ -z "$backup_archive" ] || [ ! -f "$backup_archive" ]; then
  rm -rf "$new"
  die "Pre-update backup failed; nothing was switched (the staged release was removed)."
fi
if [ -f "$backup_archive.sha256" ]; then
  ( cd "$(dirname "$backup_archive")" && sha256sum -c --status "$(basename "$backup_archive").sha256" ) \
    || die "Pre-update backup checksum mismatch; aborting before switching. The staged release remains at $new."
fi

say "Switching $CURRENT_LINK from $(basename "$prev") to $(basename "$new") ..."
stop_service
switch_current "$new"
start_service

if wait_health "${HEALTH_TIMEOUT:-120}" && service_active; then
  write_update_state "$prev" "$backup_archive" "$new"
  kept=0
  for dir in $(ls -1dt "$RELEASES_DIR"/*/ 2>/dev/null); do
    dir="${dir%/}"
    kept=$((kept + 1))
    case "$dir" in
      "$new"|"$prev") continue ;;
    esac
    if [ "$kept" -gt 4 ]; then rm -rf "$dir"; fi
  done
  say ""
  say "Updated to $(basename "$new") (previous: $(basename "$prev"))."
  say "Pre-update backup: $backup_archive"
  say "If the new release misbehaves later: sudo $SCRIPT_DIR/update.sh --rollback"
  exit 0
fi

warn "New release did not become healthy within ${HEALTH_TIMEOUT:-120}s. Recent log:"
journalctl -u "$SERVICE" -n 40 --no-pager >&2 || true
if rollback_to "$prev" "$backup_archive" "failed-update"; then
  die "Update failed; the previous release and its data are back."
else
  die "Update failed AND rollback did not become healthy. Nothing is answering on $HEALTH_URL. Inspect: journalctl -u $SERVICE -n 100; backup: $backup_archive; releases: $RELEASES_DIR"
fi
