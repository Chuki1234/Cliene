"""Finished Creative sessions survive a backend restart (creative_history.py)."""
import asyncio
from collections import defaultdict

from Cliene import creative_history as ch
from tests.test_build import _built


def test_a_handed_over_page_is_kept_listed_and_put_back(tmp_path, monkeypatch):
    import Cliene.main as main
    from Cliene.state_machine.graph import PipelineRunner
    runner, _ = _built(tmp_path, "kept1")
    snap = asyncio.run(runner.snapshot("kept1"))
    ch.save(tmp_path, snap, [])
    assert ch.sessions(tmp_path) == []  # no built app on disk: nothing to show later
    (tmp_path / "kept1" / "app").mkdir(parents=True)
    ch.save(tmp_path, snap, [{"role": "user", "text": "làm trang"}])
    assert [r["id"] for r in ch.sessions(tmp_path)] == ["kept1"]

    fresh = PipelineRunner(runner.deps)  # the restarted backend
    monkeypatch.setattr(main, "runner", fresh)
    monkeypatch.setattr(main, "WORKSPACES", tmp_path)
    monkeypatch.setattr(main, "CHATS", main.Transcripts())
    monkeypatch.setattr(main, "LOCKS", defaultdict(asyncio.Lock))
    asyncio.run(main.restore_creative("kept1"))
    back = asyncio.run(fresh.snapshot("kept1"))
    assert back["question"]["kind"] == "handover" and back["pipeline"].raw_prompt == snap["pipeline"].raw_prompt
    assert back["pipeline"].preview_url.endswith("/sessions/kept1/page")
    assert main.CHATS["kept1"][0]["text"] == "làm trang"
    asyncio.run(main.restore_creative("unknown"))
    assert asyncio.run(fresh.snapshot("unknown"))["pipeline"] is None


def test_a_damaged_file_and_an_unsafe_name_are_skipped(tmp_path):
    (tmp_path / "bad").mkdir()
    (tmp_path / "bad" / ch.NAME).write_text("{")
    assert ch.sessions(tmp_path) == [] and ch.load(tmp_path, "bad", "x") is None and ch.load(tmp_path, "../bad", "x") is None
