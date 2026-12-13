#!/usr/bin/env bash
# Stops exactly the processes recorded in .pids by start.sh.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PIDS_FILE="$SCRIPT_DIR/.pids"

if [ ! -f "$PIDS_FILE" ]; then
  echo "No .pids file; nothing to stop."
  exit 0
fi
while read -r pid; do
  if [ -n "$pid" ] && { pkill -P "$pid" 2>/dev/null || true; kill "$pid" 2>/dev/null; }; then echo "Stopped PID $pid"; fi
done < "$PIDS_FILE"
rm -f "$PIDS_FILE" "$SCRIPT_DIR/.ports"
