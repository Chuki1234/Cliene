"""The library's picture of every finished page."""

import asyncio
import os

from Cliene import previews


def _shot(root, sid, name, data):
    f = root / sid / "artifacts" / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data)


def test_picture_order_and_unsafe_ids(tmp_path):
    root = tmp_path / "workspaces"
    _shot(root, "s-a", "sketch/reference.jpg", b"ref")
    assert previews.find(root, "s-a").read_bytes() == b"ref"
    _shot(root, "s-a", "sketch/built.jpg", b"built")
    assert previews.find(root, "s-a").read_bytes() == b"built"
    previews.own(root, "s-a").parent.mkdir()
    previews.own(root, "s-a").write_bytes(b"handover")
    assert previews.find(root, "s-a").read_bytes() == b"handover"
    _shot(root, "s-b", "shots/hero-v0-desktop.jpg", b"hero")
    assert previews.find(root, "s-b").read_bytes() == b"hero"
    assert previews.find(root, "../s-a") is None and previews.find(root, "s-none") is None


def test_session_of_another_worktree_is_found_and_its_picture_kept(tmp_path):
    root, other = tmp_path / "workspaces", tmp_path / ".claude" / "worktrees" / "x" / "workspaces"
    root.mkdir()
    _shot(other, "s-w", "sketch/built.jpg", b"there")
    kept = previews.find(root, "s-w")
    assert kept == previews.own(root, "s-w") and kept.read_bytes() == b"there"


def test_same_session_in_two_worktrees_uses_the_newest(tmp_path):
    root, trees = tmp_path / "workspaces", tmp_path / ".claude" / "worktrees"
    _shot(trees / "a" / "workspaces", "s-w", "shots/hero-v0-desktop.jpg", b"old")
    _shot(trees / "b" / "workspaces", "s-w", "sketch/built.jpg", b"new")
    os.utime(trees / "a" / "workspaces" / "s-w", (1, 1))
    assert previews.find(root, "s-w").read_bytes() == b"new"


def test_no_picture_asks_for_the_page_once_it_can_be_served(tmp_path, monkeypatch):
    asked = []

    async def capture(root, sid, url):
        asked.append(url)
        return previews.own(root, sid)

    async def served(sid):
        return "http://localhost:3001"

    async def gone(sid):
        return None

    async def broken(sid):
        raise TimeoutError

    monkeypatch.setattr(previews, "capture", capture)
    assert asyncio.run(previews.preview(tmp_path, "s-n", served)) == previews.own(tmp_path, "s-n")
    assert asyncio.run(previews.preview(tmp_path, "s-n", gone)) is None
    assert asyncio.run(previews.preview(tmp_path, "s-n", broken)) is None
    assert asked == ["http://localhost:3001"]
