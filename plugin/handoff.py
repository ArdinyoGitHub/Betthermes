"""Hermes "handoff" plugin.

/handoff_context [focus]
    1. Reads the session's conversation (from the last handoff on, if there was one).
    2. Asks the current model, through ctx.llm, for a handoff document in Markdown.
    3. Writes it to $HERMES_HOME/sessions/<session id>/handoff.md (and an archive copy under
       $HERMES_HOME/handoffs/).
    4. Injects it into the chat as a user message that carries a marker, so it stays
       in the transcript.

An ``llm_request`` middleware then trims every provider request of that session: the
system prompt is kept, everything before the newest marker message is dropped, and the
marker message plus everything after it is sent. The stored transcript is never changed,
so the old messages are still there to scroll, search, export or /branch from.
"""
from __future__ import annotations

import json
import logging
import re
import time
import uuid
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger("hermes_plugins.ardins_hermes_toolkit.handoff")

MARKER_RE = re.compile(r"\[\[hermes-handoff:[0-9a-f]{12}\]\]")
_KEEP_ROLES = {"system", "developer"}
# Request keys that hold the conversation, per API mode:
#   chat_completions / anthropic_messages -> "messages", codex_responses -> "input",
#   native Gemini -> "contents".
_LIST_KEYS = ("messages", "input", "contents")

SUMMARY_SYSTEM = """You write a HANDOFF document for an AI coding/assistant session.
A fresh copy of the assistant will continue the work reading ONLY this document plus the
messages that follow it, so it must be self-contained. Write it in the same language the
user mostly used in the conversation. Output Markdown only, no preamble, using exactly
these sections:

# Handoff
## Goal
What the user is trying to achieve overall.
## Done so far
Concrete results: files created/changed (full paths), commands that worked, decisions made.
## Current state
Where things stand right now, what works, what is broken or untested.
## Key facts & constraints
User preferences, rules, names, versions, paths, gotchas discovered. Quote exact values.
## Open questions
Anything unresolved or waiting on the user.
## Next steps
An ordered list of what to do next.

Be dense and specific; prefer exact file paths, identifiers and numbers over prose.
Do not invent anything that is not in the transcript."""


# --------------------------------------------------------------------------- helpers

def _text_of(content: Any) -> str:
    """Flatten OpenAI/Anthropic-style content (str or list of blocks) to text."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                if isinstance(block.get("text"), str):
                    parts.append(block["text"])
                elif block.get("type") in ("image_url", "image", "input_image"):
                    parts.append("[image]")
        return "\n".join(parts)
    return str(content)


def _clip(text: str, limit: int) -> str:
    if limit > 0 and len(text) > limit:
        return text[:limit] + f"\n…[{len(text) - limit} chars clipped]"
    return text


def _has_marker(item: Any) -> bool:
    try:
        return bool(MARKER_RE.search(json.dumps(item, ensure_ascii=False)))
    except Exception:
        return False


def _since_last_handoff(messages: list[dict]) -> list[dict]:
    """Messages from the newest handoff marker (inclusive) on; all of them if none."""
    for i in range(len(messages) - 1, -1, -1):
        m = messages[i]
        if m.get("role") == "user" and MARKER_RE.search(_text_of(m.get("content"))):
            return messages[i:]
    return messages


def _render_transcript(messages: list[dict], tool_limit: int, total_limit: int) -> str:
    lines: list[str] = []
    for m in messages:
        role = m.get("role", "?")
        if role in _KEEP_ROLES:
            continue
        text = _text_of(m.get("content"))
        if role == "tool":
            name = m.get("name") or m.get("tool_name") or "tool"
            lines.append(f"### TOOL RESULT ({name})\n{_clip(text, tool_limit)}")
            continue
        block = f"### {role.upper()}\n{text}" if text.strip() else f"### {role.upper()}"
        for tc in m.get("tool_calls") or []:
            fn = (tc or {}).get("function") or {}
            args = fn.get("arguments")
            if not isinstance(args, str):
                args = json.dumps(args, ensure_ascii=False)
            block += f"\n→ call {fn.get('name', '?')}({_clip(args or '', tool_limit)})"
        lines.append(block)
    out = "\n\n".join(lines)
    if total_limit > 0 and len(out) > total_limit:
        # Keep the most recent part; the older part is what a previous handoff covers anyway.
        out = "…[older part of the transcript trimmed]\n\n" + out[-total_limit:]
    return out


def _read_conversation(session_id: str) -> list[dict]:
    from persistence_assembly import open_persistence_reader, profile_scope

    with open_persistence_reader(profile_scope().profile_dir) as store:
        rows = store.messages.read_conversation(session_id)
        return [r.as_openai_message() for r in rows]


def _hermes_home() -> Path:
    try:
        from hermes_constants import get_hermes_home
        return Path(get_hermes_home())
    except Exception:
        return Path.home() / ".hermes"


def _session_folder(session_id: str) -> Path:
    """Per-session folder: $HERMES_HOME/sessions/<session id>/.

    Hermes keeps no folder of its own per session, and a session's recorded cwd is usually
    empty or the home directory, so writing there made every session overwrite ~/handoff.md.
    """
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session_id) or "unknown"
    return _hermes_home() / "sessions" / safe


def _archive_dir() -> Path:
    return _hermes_home() / "handoffs"


def _setting(ctx: Any, key: str, default: Any) -> Any:
    try:
        value = ctx.get_config(key, default=default)
    except Exception:
        return default
    return default if value is None else value


# --------------------------------------------------------------------------- /handoff

def _handle_handoff(ctx: Any, raw_args: str, *, session_id: str = "", **_: Any) -> str:
    if not session_id:
        return "handoff: bu sohbetin henüz bir oturumu yok, önce bir mesaj gönder."

    focus = (raw_args or "").strip()
    try:
        messages = _read_conversation(session_id)
    except Exception as exc:
        logger.warning("handoff: could not read session %s", session_id, exc_info=True)
        return f"handoff: oturum okunamadı ({exc})."

    messages = _since_last_handoff(messages)
    if not any(m.get("role") in ("user", "assistant") for m in messages):
        return "handoff: özetlenecek mesaj yok."

    transcript = _render_transcript(
        messages,
        int(_setting(ctx, "max_tool_chars", 2000)),
        int(_setting(ctx, "max_transcript_chars", 300000)),
    )
    ask = "Write the handoff document for this session transcript.\n"
    if focus:
        ask += f"Give extra weight to: {focus}\n"
    ask += "\n<transcript>\n" + transcript + "\n</transcript>"

    try:
        result = ctx.llm.complete(
            messages=[{"role": "system", "content": SUMMARY_SYSTEM}, {"role": "user", "content": ask}],
            max_tokens=int(_setting(ctx, "summary_max_tokens", 4000)),
            purpose="handoff.summary",
        )
        md = (result.text or "").strip()
    except Exception as exc:
        logger.warning("handoff: summary call failed", exc_info=True)
        return f"handoff: özet üretilemedi ({exc}). Sohbet değişmedi."
    if not md:
        return "handoff: model boş özet döndü. Sohbet değişmedi."

    stamp = time.strftime("%Y-%m-%d %H:%M")
    filename = str(_setting(ctx, "filename", "handoff.md")) or "handoff.md"
    folder = _session_folder(session_id)
    path = folder / filename
    notes: list[str] = []
    try:
        folder.mkdir(parents=True, exist_ok=True)
        path.write_text(md + "\n", encoding="utf-8")
        notes.append(f"Yazıldı: {path}")
    except Exception as exc:
        notes.append(f"{path} yazılamadı ({exc})")
    try:
        arch = _archive_dir()
        arch.mkdir(parents=True, exist_ok=True)
        (arch / f"{time.strftime('%Y%m%d-%H%M%S')}-{session_id[:12]}.md").write_text(md + "\n", encoding="utf-8")
    except Exception:
        logger.debug("handoff: archive copy failed", exc_info=True)

    marker = f"[[hermes-handoff:{uuid.uuid4().hex[:12]}]]"
    body = (
        f"{marker}\n"
        f"HANDOFF ({stamp}). Everything before this message has been replaced by the handoff "
        f"document below (also saved as {path}). Treat it as the full context of the session so far.\n\n"
        f"{md}\n\n"
        "Reply with one short line confirming you have the handoff and naming the next step; "
        "do not start working until the user says so."
    )
    injected = False
    try:
        injected = bool(ctx.inject_message(body, role="user"))
    except Exception:
        logger.warning("handoff: inject_message failed", exc_info=True)

    if injected:
        notes.append("Handoff sohbete eklendi; model bundan sonra yalnızca bu mesajı ve sonrasını görecek.")
    else:
        notes.append(
            "Handoff sohbete EKLENEMEDİ (config.yaml → plugins.entries.ardins-hermes-toolkit.allow_gateway_injection: true "
            "gerekli olabilir). Bağlam kesilmedi."
        )
    return md + "\n\n---\n" + "\n".join(notes)


# --------------------------------------------------------------------------- middleware

def _trim(items: list) -> Optional[tuple[list, int]]:
    cut = None
    for i in range(len(items) - 1, -1, -1):
        item = items[i]
        if isinstance(item, dict) and item.get("role") == "user" and _has_marker(item):
            cut = i
            break
    if not cut:  # None (no handoff) or 0 (nothing before it)
        return None
    head = [m for m in items[:cut] if isinstance(m, dict) and m.get("role") in _KEEP_ROLES]
    dropped = cut - len(head)
    if dropped <= 0:
        return None
    return head + items[cut:], dropped


def _on_llm_request(**kwargs: Any) -> Optional[dict]:
    request = kwargs.get("request")
    if not isinstance(request, dict):
        return None
    for key in _LIST_KEYS:
        items = request.get(key)
        if not isinstance(items, list) or not items:
            continue
        trimmed = _trim(items)
        if trimmed is None:
            return None
        new_items, dropped = trimmed
        new_request = dict(request)
        new_request[key] = new_items
        return {"request": new_request, "reason": f"handoff: {dropped} earlier messages left out"}
    return None


# --------------------------------------------------------------------------- registration

def register_handoff(ctx: Any) -> None:
    def handler(raw_args: str, *, session_id: str = "", **kw: Any) -> str:
        return _handle_handoff(ctx, raw_args, session_id=session_id, **kw)

    ctx.register_command(
        "handoff_context",
        handler=handler,
        description="Summarise the session into handoff.md; the model then reads only the handoff and what follows",
        args_hint="[focus]",
    )
    ctx.register_middleware("llm_request", _on_llm_request)
