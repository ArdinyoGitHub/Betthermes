#!/usr/bin/env python3
"""/se in the TUI: extra alias for /sessions (/resume is already a built-in alias). Idempotent; --revert removes it."""
import sys
from pathlib import Path

TARGET = Path.home() / ".hermes/hermes-agent/ui-tui/src/app/slash/commands/session.ts"
OLD = "aliases: ['switch', 'session', 'resume'],"
NEW = "aliases: ['switch', 'session', 'resume', 'se'],"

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
