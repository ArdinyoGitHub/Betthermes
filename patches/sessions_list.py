#!/usr/bin/env python3
"""/sessions: hide empty launch-stub rows (0 messages, no title) so titled sessions fill the list.
Idempotent. --revert restores the backup."""
import shutil, sys
from pathlib import Path
F = Path.home() / ".hermes/hermes-agent/hermes_cli/cli_session_mixin.py"
BAK = F.with_suffix(".py.orig-sessions")
MARK = "# [sessions-list-patch]"
OLD = '''            return query_session_listing(
                self._session_db, source="cli", current_session_id=self.session_id,
                include_all_sources=False, include_unnamed=True, limit=limit,
                exclude_sources=list(INTERNAL_LISTING_SOURCES))'''
NEW = '''            rows = query_session_listing(  ''' + MARK + '''
                self._session_db, source="cli", current_session_id=self.session_id,
                include_all_sources=False, include_unnamed=True, limit=limit * 5,
                exclude_sources=list(INTERNAL_LISTING_SOURCES))
            rows = [r for r in rows if r.get("title") or (r.get("message_count") or 0) > 0]
            return rows[:limit]'''
if "--revert" in sys.argv:
    if BAK.exists(): shutil.copy2(BAK, F); print("reverted")
    else: print("no backup")
    sys.exit()
s = F.read_text()
if MARK in s: print("already patched"); sys.exit()
if OLD not in s: sys.exit("target code not found (hermes updated?) — patch needs review")
if not BAK.exists(): shutil.copy2(F, BAK)
F.write_text(s.replace(OLD, NEW, 1)); print("patched")
