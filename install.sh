#!/usr/bin/env bash
# Ardin's Hermes Toolkit installer.
#   ./install.sh           install plugin + TinyASR + apply core patches (safe to re-run, e.g. after `hermes update`)
#   ./install.sh --revert  revert core patches and remove the plugin
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
HH="${HERMES_HOME:-$HOME/.hermes}"
HERMES="$(command -v hermes || echo "$HH/hermes-agent/.hermes/bin/hermes")"
DEST="$HH/plugins/ardins-hermes-toolkit"

if [ "${1:-}" = "--revert" ]; then
  python3 "$HERE/patches/sessions_list.py" --revert
  python3 "$HERE/patches/tui_hermes_command.py" --revert
  python3 "$HERE/patches/tui_se_alias.py" --revert
  python3 "$HERE/patches/tui_effort_alias.py" --revert
  "$HERMES" config unset quick_commands.se || true
  "$HERMES" config unset quick_commands.effort || true
  "$HERE/tinyasr/setup.sh" --revert
  "$HERMES" plugins disable ardins-hermes-toolkit || true
  rm -rf "$DEST"
  echo "Reverted. Run: hermes gateway restart"; exit 0
fi

# Old standalone handoff plugin is superseded by the toolkit (same /handoff_context command).
if [ -d "$HH/plugins/handoff" ]; then
  "$HERMES" plugins disable handoff || true
  mkdir -p "$HH/backups"
  mv "$HH/plugins/handoff" "$HH/backups/plugin-handoff-$(date +%Y%m%d%H%M%S)"
fi

rm -rf "$DEST"; mkdir -p "$DEST"
cp "$HERE"/plugin/*.py "$HERE"/plugin/plugin.yaml "$DEST/"
"$HERMES" plugins validate "$DEST"
"$HERMES" plugins enable ardins-hermes-toolkit
"$HERMES" config set plugins.entries.ardins-hermes-toolkit.allow_gateway_injection true

python3 "$HERE/patches/sessions_list.py"
python3 "$HERE/patches/tui_hermes_command.py"
python3 "$HERE/patches/tui_se_alias.py"
python3 "$HERE/patches/tui_effort_alias.py"
"$HERMES" config set quick_commands.effort.type alias
"$HERMES" config set quick_commands.effort.target /reasoning
"$HERE/tinyasr/setup.sh"
# Classic CLI and gateway: /se via a config quick command (/resume is built in there).
"$HERMES" config set quick_commands.se.type alias
"$HERMES" config set quick_commands.se.target /sessions
echo "Done. Run: hermes gateway restart"
