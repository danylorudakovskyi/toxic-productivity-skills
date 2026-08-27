#!/bin/bash
# make_launcher.sh - build a double-clickable .command wrapper for a migration step.
#
# Useful when whoever is driving cannot type into Terminal (some agent sandboxes
# grant click-only access to terminal apps). A .command file in Finder runs on a
# double-click and needs no typing at all.
#
# Usage: ./make_launcher.sh <output.command> <command to run...>
set -e
OUT="$1"; shift
{
  echo '#!/bin/bash'
  echo 'cd "$(dirname "$0")" || exit 1'
  printf '%s\n' "$*"
  echo 'echo'
  echo 'echo "Finished. You can close this window."'
} > "$OUT"
chmod +x "$OUT"
echo "wrote $OUT"
# Note: editing a .command later with `sed -i` recreates the file and drops the
# executable bit, which shows up as "you do not have appropriate access
# privileges" on double-click. Re-run chmod +x after any edit.
