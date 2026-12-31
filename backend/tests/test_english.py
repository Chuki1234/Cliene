"""Creative sites are published in English (developer/english.py): files are translated where they are written."""

import asyncio
from types import SimpleNamespace

from Cliene.developer import english as E
from Cliene.developer.nextjs import WorkspaceFile
from Cliene.developer.workspace import Workspace
from Cliene.state_machine.pipeline_state import BuildMode, PipelineState, Step

CODE = '''// Ghi chú cho chủ trang: giữ nguyên
import { X } from "@/content/x";
const A = "Đặt hàng"; const n = `Còn ${count} đôi`;
const t = `${en ? "Call" : "Gọi"} ${phone}`;
export const P = () => <p aria-label="Hồ Tây">Giao trong {days} ngày <b>185.000₫</b></p>;
'''


def test_every_vietnamese_text_is_found_and_replaced():
    words = {"Đặt hàng": "Order", "Còn ${count} đôi": "${count} pairs left", "Gọi": "Call", "Giao trong {days} ngày": "Delivered in {days} days", "Hồ Tây": "Hồ Tây"}
    assert set(E.left(CODE, {})) == set(words)
    out = E.render("components/X.tsx", CODE, words)
    for said in ('"Order"', "`${count} pairs left`", "Delivered in {days} days", "185,000₫", 'aria-label="Hồ Tây"', "giữ nguyên"):
        assert said in out, said
    assert E.left(out, words) == ["Hồ Tây"] or E.left(out, words) == []


def test_prices_need_no_model():
    assert E.money("Từ $1,999") == "From $1,999" and not E.needs("Từ $1,999") and E.money("Từ 185.000₫") == "From 185,000₫"


def test_an_answer_that_would_break_the_code_is_refused():
    assert E.sound("Còn ${count} đôi", "${count} pairs left")
    assert not E.sound("Còn ${count} đôi", "Pairs left")
    assert not E.sound("Đặt hàng", 'Order "now"')
    assert not E.sound("Giao trong ngày", "Giao trong ngày của bạn")


def test_only_creative_sites_and_only_with_a_model():
    p = PipelineState(session_id="s", raw_prompt="x")
    p.mode = BuildMode.CREATIVE
    assert E.on(p, SimpleNamespace(english=object())) and not E.on(p, SimpleNamespace(english=None))
    p.mode = BuildMode.CLONE
    assert not E.on(p, SimpleNamespace(english=object()))


def test_files_are_written_in_english_and_the_rest_is_filled(tmp_path):
    ws = Workspace(tmp_path / "app")
    ws.words, ws.brand, asked = dict(E.known()), "Hẻm", []
    ws.english = lambda texts, keep: asked.extend(texts) or {t: "Fresh bread" for t in texts}
    ws.write(Step.B9_DEVELOP, WorkspaceFile(path="app/chinh-sach/page.tsx", content='export const a = "Bánh mì mới ra lò"; const l = "/chinh-sach";'))
    assert asyncio.run(E.fill(ws)) == []
    page = (tmp_path / "app/app/policies/page.tsx").read_text()
    assert asked == ["Bánh mì mới ra lò"] and "Fresh bread" in page and "/policies" in page
    assert (tmp_path / "artifacts/english.json").exists()


def test_a_used_up_key_limit_is_not_called_a_bad_key():
    from Cliene.agents.llm import fatal_reason
    assert "hạn mức" in fatal_reason(Exception("Error code: 403 - Key limit exceeded (monthly limit)"))
    assert "không hợp lệ" in fatal_reason(Exception("Error code: 403 - forbidden"))
