"""The atelier: ideas with different forms, safe model code, true numbers, edits, and the B5 / B9 / B11 / B12 steps."""

import asyncio
import json

import pytest

from Cliene.agents.llm import Completion
from Cliene.agents.planner import page_sections
from Cliene.developer import atelier as A
from Cliene.qa.master import QaFailure, QaReport, QaTest
from Cliene.state_machine import atelier_steps as S
from Cliene.state_machine.pipeline_state import BuildMode, Domain, PipelineState, Step

PAGE = '''"use client";
import { useState } from "react";
import { openOrder } from "@/components/OrderDialog";
import "./page.css";
export default function Page() {
  const [n, setN] = useState(0);
  return (<main className="at" data-swarm-page="home">
    <header data-swarm-section="dau"><h1>Hẻm</h1></header>
    <section data-swarm-section="giua"><button data-swarm-id="a" onClick={() => setN(n + 1)}>Mở {n}</button></section>
    <footer data-swarm-section="cuoi"><button data-swarm-id="b" onClick={() => openOrder()}>Nhận số mới</button></footer>
  </main>);
}
'''
FILES = {A.TSX: PAGE, A.CSS: ".at { color: #111; }\n"}


def idea(name="Con hẻm", layout="newspaper-columns", lead="type", move="read"):
    return {"name": name, "thing": "tờ báo", "layout": layout, "lead": lead, "move": move, "first_screen": "Tên báo rất lớn ở mép trái màn hình.",
            "journey": ["Bài một", "Bài hai"], "interaction": "Người đọc cuộn để đi sâu vào con hẻm.", "why_only_here": "Vì là hẻm.",
            "type": {"display": "Playfair Display", "text": "Be Vietnam Pro"}, "colour": {"ground": "#f5efe6", "ink": "#1b1a17", "accent": "#a63d24"}}


def answer(files):
    return "\n".join(f"```{'tsx' if k == A.TSX else 'css'} {k}\n{v}```" for k, v in files.items())


class Chat:
    def __init__(self, *texts):
        self.texts, self.asked = list(texts), []

    def complete(self, system, user, **kw):
        self.asked.append((system, user, kw))
        return Completion(text=self.texts.pop(0), usage={"cost": 0.1})


def state(**kw):
    return PipelineState(**{"session_id": "s", "mode": BuildMode.CREATIVE, "domain": Domain.OTHER, "selected_page": "home", "step": Step.B5_DESIGN_MD,
                            "raw_prompt": "Trang chủ cho Hẻm, tạp chí về Sài Gòn. Bài mì đêm, đọc 8 phút.", **kw})


class Deps:
    photo_bot = None

    def __init__(self, chat, root, build=None):
        self.atelier, self.artifacts_root, self.build = S.Atelier(chat), root, build


# ---------------------------------------------------------------- pieces

def test_same_form_is_refused_and_the_next_idea_is_taken():
    ideas = json.dumps({"ideas": [idea(), idea("Bản đồ", "map", "map-drawing", "pan-zoom")]})
    got, every, _ = A.invent(Chat(ideas), "x", [(("newspaper-columns", "photograph", "scan"), "Báo cũ")])
    assert got.name == "Bản đồ" and len(every) == 2
    assert A.too_close(("map", "type", "read"), ("game", "type", "read")) and not A.too_close(("map", "type", "read"), ("game", "type", "scan"))


@pytest.mark.parametrize("bad", ['import fs from "fs";', 'fetch("/x");', 'eval("1");', "localStorage.x = 1;", 'const m = import("child_process");',
                                 'el.innerHTML = "x";', 'const u = "https://evil.example/x.png";', "const q = window.location.href = x;", "const m = import(name);"])
def test_unsafe_code_is_refused(bad):
    assert A.check({**FILES, A.TSX: PAGE.replace("export default", bad + "\nexport default")})


def test_good_code_passes_and_photos_are_the_only_addresses():
    assert A.check(FILES) == []
    photo = "https://images.example/a.jpg"
    page = {**FILES, A.TSX: PAGE.replace("<h1>", f'<img src="{photo}" alt="" /><h1>')}
    assert A.check(page) and A.check(page, [photo]) == []
    assert A.check({**FILES, A.CSS: "@import url('https://evil.example/f.css');"})
    assert A.check({A.TSX: PAGE})  # half an answer


def test_files_are_read_with_or_without_the_path_line():
    text = f"```tsx\n{A.TSX}\n{PAGE}```\n```css\n/* {A.CSS} */\n.at {{ color: red; }}\n```"
    got = A.parse_files(text)
    assert got[A.TSX].startswith('"use client"') and got[A.CSS].startswith(".at")


def test_edits_apply_once_and_the_lost_ones_are_told():
    text = f"<<<<<<< {A.CSS}\ncolor: #111\n=======\ncolor: #222\n>>>>>>>\n<<<<<<< {A.TSX}\nkhông có\n=======\nx\n>>>>>>>"
    files, done, lost = A.apply_edits(FILES, text)
    assert done == 1 and "#222" in files[A.CSS] and files[A.TSX] == PAGE and lost == ["không có"]


def test_numbers_the_owner_never_said():
    assert A.invented("Đọc 8 phút, giá 185.000đ, giảm 30%", "bài 8 phút, 185.000đ") == ["30%"]


def test_two_first_screens_with_the_same_skeleton():
    a = "TTTTtttt...." * 8
    assert S.same_form(a, a) == 1 and S.same_form(a, "iiii....tttt" * 8) < 0.3


def test_the_form_outside_the_page_takes_its_colours():
    css = S.tokens(idea())
    assert "--accent: #a63d24" in css and "--accent-fg: #ffffff" in css and "'Playfair Display'" in css
    assert "url(" not in S.tokens({"colour": {"ground": "url(x)"}, "type": {"display": "x'; } body { color: red"}})


# ---------------------------------------------------------------- the steps

def test_b5_offers_ideas_then_keeps_the_chosen_one(tmp_path):
    chat = Chat(json.dumps({"ideas": [idea(), idea("Bản đồ", "map", "map-drawing", "pan-zoom")]}))
    p, deps = state(), Deps(chat, tmp_path)
    asked = []
    out = asyncio.run(S.idea(p, deps, None, None))
    assert out["pipeline"].atelier["status"] == "offered"
    asyncio.run(S.idea(p, deps, lambda q: asked.append(q) or "idea-1", None))
    assert [o["label"] for o in asked[0]["options"]] == ["Con hẻm", "Bản đồ"]
    assert S.on(p) and p.atelier["idea"]["name"] == "Bản đồ" and p.concept == {"status": "plain"}
    assert asyncio.run(S.idea(p, deps, None, None)) is None
    assert [s.structure for s in page_sections(p)] == ["atelier"] * 3 and "Bản đồ" in S.idea_doc(p)


def test_no_usable_idea_means_the_ordinary_build(tmp_path):
    p = state()
    asyncio.run(S.idea(p, Deps(Chat("{}", "{}"), tmp_path), None, None))
    assert p.atelier["status"] == "plain" and not S.on(p)


def test_a_shoe_shop_and_a_clone_are_left_alone(tmp_path):
    assert not S.applies(state(raw_prompt="Shop bán giày sneaker"))
    assert not S.applies(state(mode=BuildMode.CLONE))
    assert not S.applies(state(page_routes={"landing": "/", "home": "/home"}))


@pytest.fixture
def built(monkeypatch, tmp_path):
    """The step with the browser and the app faked: what `look` sees is given by the test."""
    seen: list[dict] = []
    puts: list[dict] = []
    clean = {"problems": [], "shots": ["data:x"], "text": "Đọc 8 phút", "form": "T" * 96, "sections": ["dau", "giua", "cuoi"]}

    async def look(_b, _s):
        return {**clean, **(seen.pop(0) if seen else {})}

    class Build:
        async def start_app(self, *a):
            return "http://localhost:1"

    monkeypatch.setattr(S, "look", look)
    monkeypatch.setattr(S, "put", lambda b, p, c, r: puts.append(dict(p.atelier["files"])))
    monkeypatch.setattr(S.asyncio, "sleep", lambda *_: _none())
    return seen, puts, Build(), tmp_path


async def _none():
    return None


def run_b9(p, deps):
    for _ in range(12):
        if p.step is not Step.B9_DEVELOP:
            return
        asyncio.run(S.build(p, deps, lambda p: ("Hẻm", None, [])))
    raise AssertionError("B9 never ended")


EDIT = f"<<<<<<< {A.CSS}\ncolor: #111\n=======\ncolor: #222\n>>>>>>>"


def ready(**kw):
    return state(step=Step.B9_DEVELOP, page_routes={"home": "/"}, atelier={"status": "set", "idea": idea()}, **kw)


def test_b9_writes_looks_and_corrects(built):
    seen, puts, rt, root = built
    seen += [{"problems": ["console at 390px: boom"]}]
    chat = Chat(answer(FILES), EDIT, "không cần sửa")
    p = ready()
    run_b9(p, Deps(chat, root, rt))
    assert p.step is Step.B10_INTEGRATE and p.sections_planned == ["dau", "giua", "cuoi"]
    assert "#222" in p.atelier["files"][A.CSS] and "boom" in chat.asked[1][1] and chat.asked[1][2]["images"] == ["data:x"]
    assert p.atelier["cost"] == pytest.approx(0.3)


def test_unsafe_code_never_reaches_the_app(built):
    _, puts, rt, root = built
    bad = {**FILES, A.TSX: PAGE.replace("useState(0);", 'useState(0); fetch("/x");')}
    p = ready()
    run_b9(p, Deps(Chat(*[answer(bad)] * 2, *["x"] * 6), root, rt))
    assert puts == [] and p.step is Step.B8_DESIGN and p.atelier["status"] == "plain"


def report(*rules):
    return QaReport(tests=[QaTest(test=4, name="x", checked=1, failures=[QaFailure(test=4, rule=r, selector="p", detail=f"lỗi {r}") for r in rules])])


def test_b11_sends_real_failures_back_to_the_code_and_waives_the_template_rules(built):
    _, _, rt, root = built
    p = ready()
    p.atelier |= {"files": dict(FILES), "sections": ["dau"], "spent": 0.2, "round": 2}
    p.step = Step.B11_MASTER_QA
    reports = [report("contrast", "font-weights"), report("font")]

    async def qa(*a, **k):
        return reports.pop(0)
    rt.master_qa = qa
    asyncio.run(S.master(p, Deps(None, root, rt), None, lambda *a: None))
    assert p.step is Step.B8_DESIGN and len(p.atelier["todo"]) == 1 and "contrast" in p.atelier["todo"][0]
    p.step = Step.B11_MASTER_QA
    asyncio.run(S.master(p, Deps(None, root, rt), None, lambda *a: None))
    assert p.qa_passed and p.step is Step.B12_HANDOVER


def test_b12_feedback_edits_the_page_and_can_be_undone(built):
    _, _, rt, root = built
    p = ready()
    p.atelier |= {"files": dict(FILES), "sections": ["dau"], "photos": []}
    p.step = Step.B12_HANDOVER
    assert S.refine(p, "tiêu đề đậm hơn") and p.step is Step.B8_DESIGN and p.plan_feedback == ["tiêu đề đậm hơn"]
    p.step = Step.B9_DEVELOP
    chat = Chat(EDIT)
    run_b9(p, Deps(chat, root, rt))
    assert "tiêu đề đậm hơn" in chat.asked[0][1] and len(chat.asked) == 1 and "#222" in p.atelier["files"][A.CSS]
    p.step = Step.B12_HANDOVER
    S.refine(p, "quay lại bản trước đi")
    assert p.atelier["files"] == FILES
    p.step = Step.B12_HANDOVER
    assert S.refine(p, "cho mình ý tưởng khác") is None and p.atelier is None

def test_a_font_without_vietnamese_is_refused():
    assert A.check({**FILES, A.CSS: "@import url(\"https://fonts.googleapis.com/css2?family=DM+Serif+Display\");"})
    assert "Gloock" in A.WRITE_SYSTEM


def test_the_trades_own_photos_serve_when_the_search_is_refused():
    class Bot:
        search = staticmethod(lambda q: [])
        fetch = staticmethod(lambda cs: [(c, "img") for c in cs])

        class vision:
            @staticmethod
            def complete_json(*a, **k):
                return {"picks": {"runner at dawn": {"n": 2, "shows": "Người chạy buổi sáng"}, "bridge": {"n": 9}}}
    assert S.find_photos(Bot, ["runner at dawn", "bridge"], ["u1?", "u2?"]) == [{"url": "u2?", "alt": "Người chạy buổi sáng"}]
    assert S.find_photos(Bot, ["x"]) == []


def test_fonts_are_linked_from_the_page_not_imported_in_the_bundle():
    css = '@import url("https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;700&family=Anton&display=swap");\n.at { color: red; }'
    tsx, sheet, route = S.app_files({**FILES, A.CSS: css})
    assert "@import" not in sheet.content and ".at { color: red; }" in sheet.content and tsx.content == PAGE
    assert 'href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;700&family=Anton&display=swap" precedence' in route.content


def test_the_form_asks_what_the_button_promises():
    from Cliene.agents.prompt_facts import facts
    from Cliene.developer.content import build_copy

    def form(prompt, cta, domain):
        p = ready(raw_prompt=prompt, domain=domain, real_content=facts(prompt).model_dump())
        p.pillars.scope = f"Người đọc. Nút chính: {cta}"
        return build_copy(p).order
    mag = form("Trang chủ cho Hẻm, tạp chí online.\n1. Bài trong số mới: Người giữ lửa, chuyên mục Ăn uống, đọc 8 phút. Ban công cũ, chuyên mục Kiến trúc, đọc 6 phút.",
               "Nhận số mới", Domain.OTHER)
    assert mag.kind == "lead" and not (mag.qty or mag.delivery or mag.item_required)
    run = form("Trang cho câu lạc bộ Sải Bước.\n1. Buổi chạy: Hồ Tây, thứ Ba 5h30, 8km. Thống Nhất, thứ Năm 19h, 6km. Long Biên, thứ Bảy 6h, 12km. 2. Ý tưởng chung: một đường chạy.", "Chạy thử", Domain.BOOKING)
    assert run.kind == "lead" and not run.when and not run.time and len(run.items) == 3
    spa = form("Trang cho tiệm nail Mây.\n1. Dịch vụ: Sơn gel, 150.000đ. Đắp bột, 300.000đ.", "Đặt lịch", Domain.BOOKING)
    assert spa.when and spa.time


def test_a_ready_model_is_offered_only_to_the_trade_that_needs_it():
    assert [n for n, _ in A.models("Quảng cáo MacBook Air")] == ["laptop"] and not A.models("Quán cà phê Đồi Sương")
    block = A.brief_block("MacBook Air", A.Idea({"name": "x"}), [], [])
    assert "createLaptop" in block and "createLaptop" not in A.brief_block("Coffee", A.Idea({"name": "x"}), [], [])
    assert (A.ASSETS / "laptop.ts").exists()


def test_a_live_estimate_may_show_a_percentage_the_owner_never_typed():
    assert A.invented("Battery 62%, estimate", "Pin 24 giờ, tính lại và ghi là ước tính") == []
    assert A.invented("62% faster, estimate for 9 days", "Pin 24 giờ, ước tính") == ["9 days"]
    assert A.invented("Battery 62%", "Pin 24 giờ") == ["62%"]


def test_a_written_page_never_sells_sample_products_or_turns_dollars_into_dong():
    from Cliene.agents import prompt_facts as F
    from Cliene.developer.app_pages import _amount, format_price
    from Cliene.developer.order import OrderSpec
    got = F.facts("Sản phẩm và giá:\n- MacBook Pro 14 inch, chip M6: từ $1,999\n\nMacBook Air chip M5 từ $1,299 là đủ.").items
    assert [(i.name, i.price) for i in got] == [("MacBook Pro 14 inch, chip M6", "Từ $1,999")]
    assert format_price("Từ $1,999") == "Từ $1,999" and _amount("$1,999") is None and format_price("85k") == "85.000₫"
    p = PipelineState(session_id="s", raw_prompt="Quảng cáo laptop", brief={"products": ["Laptop A"]})
    spec = S.only_said(p, OrderSpec(kind="shop", brand="Táo", title="Order", item_label="x", items=[("Mẫu bán chạy", "390.000₫")]))
    assert spec.items == [("Laptop A", "")]
    p.plan_feedback.append('Nút chính ghi là "Order yours", không phải "Book"')
    assert S.only_said(p, spec).title == "Order yours"


def test_a_dropped_connection_does_not_lose_what_the_client_asked(built):
    from Cliene.agents.llm import LLMError
    _, _, rt, root = built
    p = ready()
    p.atelier |= {"files": dict(FILES), "sections": ["dau"], "photos": []}
    p.step = Step.B12_HANDOVER
    S.refine(p, "tiêu đề đậm hơn")
    p.step = Step.B9_DEVELOP
    chat = Chat(EDIT)
    real, calls = chat.complete, []

    def complete(*a, **k):
        calls.append(a[1])
        if len(calls) == 1:
            raise LLMError("APIConnectionError: Connection error.")
        return real(*a, **k)
    chat.complete = complete
    run_b9(p, Deps(chat, root, rt))
    assert "tiêu đề đậm hơn" in calls[1] and "#222" in p.atelier["files"][A.CSS]


def test_a_drawing_with_no_height_is_measured():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        page = pw.chromium.launch().new_page()
        page.set_content("<main><div class='art'><div class='host' style='height:0'><canvas style='width:300px;height:100%'></canvas></div></div>"
                         "<canvas style='width:300px;height:200px'></canvas><div style='display:none'><canvas></canvas></div></main>")
        assert page.evaluate(S.FLAT_JS) == ["host inside art (300x0px)"]
