#!/usr/bin/env python3
"""/effort in the TUI: alias for the built-in /reasoning. Idempotent; --revert removes it."""
import sys
from pathlib import Path

TARGET = Path.home() / ".hermes/hermes-agent/ui-tui/src/app/slash/commands/session.ts"
OLD = "    name: 'reasoning',\n    run:"
NEW = "    name: 'reasoning',\n    aliases: ['effort'],\n    run:"

text = TARGET.read_text(encoding="utf-8")
if "--revert" in sys.argv:
    TARGET.write_text(text.replace(NEW, OLD), encoding="utf-8")
    print("reverted")
elif NEW in text:
    print("already patched")
elif OLD in text:
    TARGET.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
    print("patched")
else:
    sys.exit("target code not found (hermes updated?) — patch needs review")
