"""One picture per finished page, for the Studio's library (both modes).

The finished page is photographed at every handover (`capture`). A page built before that gets, in this order: the
full-page shot Clone's checks left, the reference's shot, B9's picture of the hero, and at last a photo taken now
from its app. Sessions built from another git worktree of this repository are found there, and their picture is
copied here so it outlives that worktree.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import shutil
from pathlib import Path

from playwright.async_api import async_playwright

from Cliene.clone.viewer import SAFE_SESSION, session_dirs

log = logging.getLogger(__name__)
LEFT_BY_BUILDS = ("sketch/built.jpg", "sketch/reference.jpg", "shots/hero-v*-desktop.jpg")
_locks: dict[str, asyncio.Lock] = {}
_one_browser = asyncio.Semaphore(1)  # a library of old pages opens one at a time


def own(root: Path, session_id: str) -> Path:
    return root / ".previews" / f"{session_id}.jpg"


def find(root: Path, session_id: str) -> Path | None:
    """The picture there is already."""
    if not SAFE_SESSION.match(session_id):
        return None
    if (kept := own(root, session_id)).is_file():
        return kept
    for folder in session_dirs(root, session_id):
        for pattern in LEFT_BY_BUILDS:
            if found := sorted((folder / "artifacts").glob(pattern)):
                if folder.parent == root:
                    return found[-1]
                kept.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(found[-1], kept)
                return kept
    return None


async def capture(root: Path, session_id: str, url: str) -> Path | None:
    """Photograph the page's first screen in a hidden browser. A failure never reaches the build."""
    path = own(root, session_id)
    try:
        async with _one_browser, async_playwright() as pw:
            browser = await pw.chromium.launch()
            try:
                page = await browser.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
                await page.goto(url, wait_until="load", timeout=60_000)
                with contextlib.suppress(Exception):
                    await page.wait_for_load_state("networkidle", timeout=5_000)
                shot = await page.screenshot(type="jpeg", quality=75)
            finally:
                await browser.close()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(shot)
        return path
    except Exception as e:  # noqa: BLE001 - a missing picture is not a build failure
        log.warning("preview of %s failed: %s", session_id, e)
        return None


async def preview(root: Path, session_id: str, page_url) -> Path | None:
    """The picture there is, else one taken now. `page_url(session_id)` serves the page (PageViewer.url)."""
    if not SAFE_SESSION.match(session_id):
        return None
    async with _locks.setdefault(session_id, asyncio.Lock()):
        if there := find(root, session_id):
            return there
        try:
            url = await page_url(session_id)
        except Exception as e:  # noqa: BLE001 - the app no longer starts
            log.warning("page of %s did not start: %s", session_id, e)
            return None
        return await capture(root, session_id, url) if url else None
