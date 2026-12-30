"""Finished Creative sessions, kept on disk (`workspaces/<id>/session.json`).

With Supabase set up, only Clone threads are stored (clone/checkpoints.py) and Creative ones live in memory: a backend
restart lost them, and another browser never saw them. A handed-over Creative page is now saved with its state and its
chat, listed for the Studio (`GET /creative/sessions`) and put back at B12 when it is opened again: its page is served
on demand by the permanent link (clone/viewer.py), and refining or building the next page goes on from there.
Nothing here may break a build: a failed write or a damaged file is logged and skipped.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime
from pathlib import Path

from Cliene.clone.viewer import SAFE_SESSION
from Cliene.state_machine.pipeline_state import BuildMode, PipelineState, Step

log = logging.getLogger(__name__)
NAME = "session.json"


def write(root: Path, p: PipelineState, chat: list[dict], title: str | None = None) -> None:
    path = root / p.session_id / NAME
    old = _read(path) or {}
    row = {"title": title or old.get("title") or " ".join((p.raw_prompt or p.session_id).split())[:120],
           "updated_at": datetime.now(UTC).isoformat(), "chat": chat, "state": p.model_dump(mode="json")}
    part = path.with_suffix(".part")
    part.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")
    os.replace(part, path)  # never half a file


def save(root: Path, snap: dict, chat: list[dict]) -> None:
    """After an answer: keep the session when its page is handed over (or closed by the user)."""
    p = snap.get("pipeline")
    if p is None or p.mode is not BuildMode.CREATIVE or p.step is not Step.B12_HANDOVER or not p.preview_url:
        return
    if not SAFE_SESSION.match(p.session_id) or not (root / p.session_id / "app").is_dir():
        return
    try:
        write(root, p, chat)
    except OSError as e:
        log.warning("could not keep session %s: %s", p.session_id, e)


def _read(path: Path) -> dict | None:
    try:
        row = json.loads(path.read_text(encoding="utf-8"))
        return row if isinstance(row, dict) and isinstance(row.get("state"), dict) else None
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        log.warning("unreadable %s: %s", path, e)
        return None


def sessions(root: Path) -> list[dict]:
    """The kept sessions, newest first, as the Studio's sidebar and library show them."""
    rows = []
    for path in root.glob(f"*/{NAME}"):
        if SAFE_SESSION.match(path.parent.name) and (row := _read(path)):
            rows.append({"id": path.parent.name, "title": row.get("title") or path.parent.name,
                         "updated_at": row.get("updated_at") or "", "step": row["state"].get("step") or "B12",
                         "done": bool(row["state"].get("qa_passed"))})
    return sorted(rows, key=lambda r: r["updated_at"], reverse=True)


def load(root: Path, session_id: str, link: str) -> tuple[PipelineState, list[dict]] | None:
    """The state to put back and the chat. The old dev server is gone: the page's address is its permanent link."""
    if not SAFE_SESSION.match(session_id) or not (row := _read(root / session_id / NAME)):
        return None
    try:
        p = PipelineState.model_validate(row["state"])
    except ValueError as e:
        log.warning("kept state of %s no longer loads: %s", session_id, e)
        return None
    p.session_id, p.preview_url = session_id, link
    return p, [c for c in row.get("chat") or [] if isinstance(c, dict) and c.get("role") and c.get("text")]
