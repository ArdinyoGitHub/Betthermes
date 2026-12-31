"""Ardin's Hermes Toolkit — personal Hermes Agent additions in one plugin.

Contents
  * /handoff_context [focus]  — summarise the session into handoff.md, inject it into the chat,
    and trim later requests to the handoff message and what follows (see handoff.py).
  * /sessions fix             — a core patch (patches/sessions_list.py, applied by install.sh)
    that hides empty launch-stub rows so titled sessions show. Plugins cannot reach that CLI
    listing through a public surface, so it stays a file patch; this plugin only reports whether
    it is still applied (``hermes update`` removes it).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from .handoff import register_handoff

logger = logging.getLogger("hermes_plugins.ardins_hermes_toolkit")

_SESSIONS_MARK = "# [sessions-list-patch]"


def _sessions_patch_applied() -> bool | None:
    try:
        from hermes_constants import get_hermes_home
        target = Path(get_hermes_home()) / "hermes-agent" / "hermes_cli" / "cli_session_mixin.py"
        return _SESSIONS_MARK in target.read_text(encoding="utf-8")
    except Exception:
        return None


def _tui_patch_applied() -> bool | None:
    try:
        from hermes_constants import get_hermes_home
        target = Path(get_hermes_home()) / "hermes-agent/ui-tui/src/app/slash/registry.ts"
        return "toolkitHermesCommands" in target.read_text(encoding="utf-8")
    except Exception:
        return None


def _se_patch_applied() -> bool | None:
    try:
        from hermes_constants import get_hermes_home
        target = Path(get_hermes_home()) / "hermes-agent/ui-tui/src/app/slash/commands/session.ts"
        return "'resume', 'se']" in target.read_text(encoding="utf-8")
    except Exception:
        return None


def _effort_patch_applied() -> bool | None:
    try:
        from hermes_constants import get_hermes_home
        target = Path(get_hermes_home()) / "hermes-agent/ui-tui/src/app/slash/commands/session.ts"
        return "aliases: ['effort']" in target.read_text(encoding="utf-8")
    except Exception:
        return None


def _tinyasr_ready() -> bool:
    from hermes_constants import get_hermes_home
    base = Path(get_hermes_home()) / "tinyasr"
    return (base / "src/target/release/libtinyasr.so").is_file() and (base / "transcribe.py").is_file()


def _status(raw_args: str = "", **_: Any) -> str:
    applied = _sessions_patch_applied()
    sessions = {True: "uygulanmış", False: "YOK — Betthermes install.sh çalıştır",
                None: "kontrol edilemedi"}[applied]
    return "\n".join([
        "Ardin's Hermes Toolkit",
        "  /handoff_context : yüklü",
        f"  /sessions yaması : {sessions}",
        "  /hermes (TUI) yaması : "
        + {True: "uygulanmış", False: "YOK — install.sh çalıştır", None: "kontrol edilemedi"}[_tui_patch_applied()],
        "  /se (TUI) yaması : "
        + {True: "uygulanmış", False: "YOK — install.sh çalıştır", None: "kontrol edilemedi"}[_se_patch_applied()],
        "  /effort (TUI) yaması : "
        + {True: "uygulanmış", False: "YOK — install.sh çalıştır", None: "kontrol edilemedi"}[_effort_patch_applied()],
        "  TinyASR (ses tanıma) : " + ("kurulu" if _tinyasr_ready() else "YOK — install.sh çalıştır"),
    ])


def register(ctx: Any) -> None:
    register_handoff(ctx)
    ctx.register_command(
        "toolkit",
        handler=_status,
        description="Ardin's Hermes Toolkit: show which parts are active",
    )
    if _sessions_patch_applied() is False:
        logger.warning("ardins-hermes-toolkit: /sessions patch is not applied (hermes update?) — run install.sh")
