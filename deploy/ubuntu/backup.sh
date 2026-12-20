#!/usr/bin/env bash
# Back up the Open_Ru_bot data folder into a private, verified archive.
#
# Stops open-ru-bot while the archive is made (SQLite consistency), starts it
# again right after, then verifies the archive: SHA-256 sidecar, gzip/tar
# integrity, a data/ folder and SQLite `PRAGMA integrity_check` on messages.db.
# The archive holds chats, bots, settings, keys and paired sessions: keep it
# private (created 0600 in a 0700 folder) and copy it off the server.
#
# Usage: sudo deploy/ubuntu/backup.sh [--backup-dir DIR] [--keep N] [--no-stop]
# Prints the archive path as the last line: ARCHIVE=/var/backups/open-rubot/open-rubot-data-<UTC>.tar.gz
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=deploy/ubuntu/lib.sh
. "$SCRIPT_DIR/lib.sh"

KEEP="${KEEP:-14}"
STOP_SERVICE=1

while [ $# -gt 0 ]; do
  case "$1" in
    --data-dir) [ $# -ge 2 ] || die "--data-dir needs a directory"; DATA_DIR="$2"; shift 2 ;;
    --backup-dir) [ $# -ge 2 ] || die "--backup-dir needs a directory"; BACKUP_DIR="$2"; shift 2 ;;
    --keep) [ $# -ge 2 ] || die "--keep needs a number"; KEEP="$2"; shift 2 ;;
    --no-stop) STOP_SERVICE=0; shift ;;
    -h|--help)
      sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *) die "Unknown option: $1 (see --help)" ;;
  esac
done

require_root
for tool in tar gzip sha256sum; do require_cmd "$tool"; done
case "$KEEP" in ''|*[!0-9]*) die "--keep must be a non-negative whole number" ;; esac
DATA_DIR="${DATA_DIR%/}"
BACKUP_DIR="${BACKUP_DIR%/}"
[ -d "$DATA_DIR" ] || die "Data folder not found: $DATA_DIR (set DATA_DIR or --data-dir; default $DATA_DIR)"

umask 077
install -d -m 700 "$BACKUP_DIR"

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
archive="$BACKUP_DIR/open-rubot-data-$stamp.tar.gz"
tmp="$(mktemp -d "${TMPDIR:-/tmp}/open-rubot-backup.XXXXXX")"
service_was_active=0
verified=0

restart_if_needed() {
  if [ "$service_was_active" = 1 ] && ! service_active; then
    if systemctl start "$SERVICE" 2>/dev/null; then
      say "Service $SERVICE started again."
    else
      warn "Could not start $SERVICE automatically; start it manually: sudo systemctl start $SERVICE"
    fi
  fi
}

cleanup() {
  rc=$?
  restart_if_needed || true
  if [ "$verified" != 1 ]; then
    rm -f "$archive" "$archive.sha256"
  fi
  rm -rf "$tmp"
  exit "$rc"
}
trap cleanup EXIT

if [ "$STOP_SERVICE" = 1 ] && service_active; then
  say "Stopping $SERVICE for a consistent copy..."
  service_was_active=1
  service_active && stop_service
else
  [ "$STOP_SERVICE" = 1 ] || warn "--no-stop: archiving live data; SQLite verification may fail if the server is writing."
fi

{
  printf 'format=open-rubot-backup-1\n'
  printf 'created_utc=%s\n' "$stamp"
  printf 'data_dir=%s\n' "$DATA_DIR"
  printf 'host=%s\n' "$(hostname 2>/dev/null || echo unknown)"
} > "$tmp/MANIFEST"

say "Archiving $DATA_DIR ..."
parent="$(dirname "$DATA_DIR")"
base="$(basename "$DATA_DIR")"
tar -czf "$archive" \
  -C "$tmp" MANIFEST \
  -C "$parent" --transform="s#^$base#data#" \
  --warning=no-file-ignored "$base"

restart_if_needed
service_was_active=0

( cd "$BACKUP_DIR" && sha256sum "$(basename "$archive")" > "$(basename "$archive").sha256" )

say "Verifying archive..."
extract_and_verify_archive "$archive" "$tmp/verify" || die "Backup verification failed; the archive was removed."
verified=1

if [ "$KEEP" -gt 0 ]; then
  ls -1t "$BACKUP_DIR"/open-rubot-data-*.tar.gz 2>/dev/null | tail -n +"$((KEEP + 1))" | while IFS= read -r old; do
    [ -n "$old" ] || continue
    rm -f "$old" "$old.sha256"
  done
fi

size="$(du -h "$archive" | cut -f1)"
sum="$(cut -d' ' -f1 "$archive.sha256")"
say "Backup verified: $archive ($size)"
say "SHA-256: $sum"
say "Copy it off the server and keep it private; it contains chats, keys and paired sessions."
say "ARCHIVE=$archive"
