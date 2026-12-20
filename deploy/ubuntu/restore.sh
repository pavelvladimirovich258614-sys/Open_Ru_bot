#!/usr/bin/env bash
# Restore an Open_Ru_bot data archive made by backup.sh (or update.sh).
#
# Verifies the archive before touching live data: SHA-256 sidecar (when present),
# gzip/tar integrity, a data/ folder and SQLite integrity_check on messages.db.
# The live data folder is then moved aside as <data>.before-restore-<UTC> (a
# safety copy), the archive's data takes its place, the service is started and
# /api/health is checked. If the restored server does not come up, the safety
# copy is put back automatically.
#
# Usage: sudo deploy/ubuntu/restore.sh ARCHIVE [--data-dir DIR] [--yes] [--no-start]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/ubuntu/lib.sh
. "$SCRIPT_DIR/lib.sh"

ARCHIVE=""
ASSUME_YES=0
START_SERVICE=1

usage() {
  cat <<EOF
Restore an Open_Ru_bot data archive (made by backup.sh).

Usage: sudo $0 ARCHIVE [options]

Options:
  --data-dir DIR   target data folder (default: $DATA_DIR)
  --yes            do not ask for confirmation
  --no-start       restore the files but leave $SERVICE stopped
  -h, --help       show this help
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --data-dir) [ $# -ge 2 ] || die "--data-dir needs a directory"; DATA_DIR="$2"; shift 2 ;;
    --yes) ASSUME_YES=1; shift ;;
    --no-start) START_SERVICE=0; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) die "Unknown option: $1 (see --help)" ;;
    *)
      [ -z "$ARCHIVE" ] || die "Only one archive can be restored at a time."
      ARCHIVE="$1"
      shift
      ;;
  esac
done

[ -n "$ARCHIVE" ] || { usage >&2; die "Name the archive to restore."; }
require_root
for tool in tar gzip sha256sum curl; do require_cmd "$tool"; done
[ -f "$ARCHIVE" ] || die "Archive not found: $ARCHIVE"
ARCHIVE="$(cd "$(dirname "$ARCHIVE")" && pwd)/$(basename "$ARCHIVE")"
DATA_DIR="${DATA_DIR%/}"
[ -n "$DATA_DIR" ] || die "Refusing to restore into the filesystem root."

if [ "$ASSUME_YES" != 1 ]; then
  printf 'Restore data from %s into %s?\nThe current data is kept as a safety copy; everything written since the backup will be replaced. [y/N] ' "$ARCHIVE" "$DATA_DIR"
  read -r answer || answer=""
  case "$answer" in
    y|Y|yes|YES) ;;
    *) die "Cancelled. Nothing was changed." ;;
  esac
fi

parent="$(dirname "$DATA_DIR")"
install -d -m 700 "$parent"
if id -u "$SERVICE_USER" >/dev/null 2>&1; then
  chown "$SERVICE_USER:$SERVICE_USER" "$parent"
fi
tmp="$parent/.restore-$$"
cleanup_tmp() { rm -rf "$tmp"; }

say "Verifying $ARCHIVE ..."
if ! extract_and_verify_archive "$ARCHIVE" "$tmp"; then
  cleanup_tmp
  die "Archive failed verification; live data was not touched."
fi
say "Archive verified (checksum, tar/gzip, data/, SQLite)."

service_was_active=0
if service_active; then
  service_was_active=1
  say "Stopping $SERVICE ..."
  stop_service
fi

if ! replace_data_dir "$tmp/data" "$DATA_DIR" "restore"; then
  cleanup_tmp
  if [ "$service_was_active" = 1 ]; then start_service || true; fi
  die "Could not replace $DATA_DIR; live data was left in place."
fi
cleanup_tmp
SAFETY_COPY="$SAFETY_PATH"
say "Data restored from $(basename "$ARCHIVE")."
if [ -n "$SAFETY_COPY" ]; then
  say "Previous data kept at: $SAFETY_COPY"
fi

if [ "$START_SERVICE" != 1 ]; then
  say "Service left stopped (--no-start). Start it with: sudo systemctl start $SERVICE"
  exit 0
fi

start_service
say "Waiting for $SERVICE to answer on $HEALTH_URL ..."
if wait_health "${HEALTH_TIMEOUT:-120}" && service_active; then
  say "Restore verified: $SERVICE is healthy with the restored data."
  if [ -n "$SAFETY_COPY" ]; then
    say "Once you are satisfied, remove the old copy: sudo rm -rf $SAFETY_COPY"
  fi
  exit 0
fi

warn "Restored data did not become healthy. Recent log:"
journalctl -u "$SERVICE" -n 40 --no-pager >&2 || true
stop_service || true
if [ -n "$SAFETY_COPY" ] && [ -d "$SAFETY_COPY" ]; then
  failed="$DATA_DIR.failed-restore-$(date -u +%Y%m%dT%H%M%SZ)"
  if mv "$DATA_DIR" "$failed" && mv "$SAFETY_COPY" "$DATA_DIR"; then
    start_service
    if wait_health 90; then
      die "Restore failed; the previous data was put back and $SERVICE is healthy again. Failed copy kept at: $failed"
    fi
    die "Restore failed and the previous data did not come up either. Data copies: $failed (failed restore) and $DATA_DIR. Check: journalctl -u $SERVICE -n 100"
  fi
  die "Restore failed and the previous data could not be moved back. Copies remain at $failed and $SAFETY_COPY."
fi
die "Restore failed and there was no previous data to put back. Check: journalctl -u $SERVICE -n 100"
