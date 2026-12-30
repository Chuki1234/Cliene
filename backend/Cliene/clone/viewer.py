"""A permanent link to every Clone session's built page.

The build's own dev server (localhost:3001…) lives only while that session's build runtime holds it: the next
session takes the port and a backend restart ends it. The link Cliene sends in the chat therefore points at the
backend — `<public>/sessions/<id>/page` — which redirects to a dev server for that session's app
(`workspaces/<id>/app`): the build's own one while it is running, otherwise one started on demand. Ten viewers
are kept warm (about 0.5 GB each) so a library opened side by side stays: a stopped one frees its port, and the tab
still open on it would show the next page. The least recently opened is stopped beyond that.
"""

from __future__ import annotations

import asyncio
import os
import re
from collections import OrderedDict
from pathlib import Path

from Cliene.developer.workspace import DevServer, Workspace
from Cliene.state_machine.pipeline_state import Step

SAFE_SESSION = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def public_base() -> str:
    return os.environ.get("CHROMASWARM_PUBLIC_URL", "http://localhost:8100").rstrip("/")


def page_link(session_id: str) -> str:
    return f"{public_base()}/sessions/{session_id}/page"


def session_dirs(root: Path, session_id: str) -> list[Path]:
    """The session's folder here, then in the other git worktrees of this repository: the history is shared, the
    built files stay where the backend that built them ran. The same session worked on in two of them: the newest."""
    if not SAFE_SESSION.match(session_id):
        return []
    others = [d for d in (root.parent / ".claude" / "worktrees").glob(f"*/workspaces/{session_id}") if d.is_dir()]
    others.sort(key=lambda d: d.stat().st_mtime, reverse=True)
    here = root / session_id
    return [here, *others] if here.is_dir() else others


def app_dir(root: Path, session_id: str) -> Path | None:
    """The session's built app, when there is one that can run (scaffold + installed packages)."""
    for folder in session_dirs(root, session_id):
        app = folder / "app"
        if (app / "package.json").exists() and (app / "node_modules").is_dir():
            return app
    return None


class PageViewer:
    def __init__(self, root: Path, runtime=None, keep: int = 10):
        self.root, self.runtime, self.keep = root, runtime, keep
        self._servers: OrderedDict[str, DevServer] = OrderedDict()
        self._locks: dict[str, asyncio.Lock] = {}

    def _live(self, session_id: str) -> str | None:
        """The build's own dev server, while it still runs."""
        s = getattr(self.runtime, "_sessions", {}).get(session_id) if self.runtime else None
        server = getattr(s, "server", None)
        proc = getattr(server, "proc", None)
        return server.url if server is not None and proc is not None and proc.returncode is None else None

    async def url(self, session_id: str) -> str | None:
        if live := self._live(session_id):
            return live
        app = app_dir(self.root, session_id)
        if app is None:
            return None
        async with self._locks.setdefault(session_id, asyncio.Lock()):
            server = self._servers.get(session_id)
            if server and server.proc and server.proc.returncode is None:
                self._servers.move_to_end(session_id)
                return server.url
            server = DevServer(Workspace(app))
            await server.start(Step.B10_INTEGRATE, timeout=120)  # a viewer only runs the app the build wrote
            self._servers[session_id] = server
            while len(self._servers) > self.keep:
                _, old = self._servers.popitem(last=False)
                await old.stop()
            return server.url

    async def release(self, session_id: str) -> None:
        """Two `next dev` cannot share one app: stop the viewer before a build works in it."""
        async with self._locks.setdefault(session_id, asyncio.Lock()):
            if server := self._servers.pop(session_id, None):
                await server.stop()

    async def stop_all(self) -> None:
        for s in list(self._servers.values()):
            await s.stop()
        self._servers.clear()
