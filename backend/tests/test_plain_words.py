"""Creative without a model: everyday words, "chọn giúp mình" and "… là gì?" are understood by the rules."""

import asyncio

from chromaswarm.agents.brief import BriefReader
from chromaswarm.agents.chat import RuleChat
from chromaswarm.agents.consultant import (
    RuleBasedConsultant,
    asks_to_pick,
    extract_cta,
    interpret_surface,
)
from chromaswarm.agents.layout_library import explain
from chromaswarm.engines.palette import Mode, generate_palette
from chromaswarm.state_machine.graph import Deps, PipelineRunner
from chromaswarm.state_machine.pipeline_state import Step

GENTLE = "nhẹ nhàng nữ tính, hồng pastel, nền sáng, cho khách thấy bảng giá ngay"


def drive(runner, sid, answers, start=True):
    async def go():
        snap = await runner.start(sid) if start else None
        for a in answers:
            snap = await runner.answer(sid, a)
        return snap
    return asyncio.run(go())


# ------------------------------------------------------------------ synonyms
def test_everyday_words_map_onto_the_pillars():
    r = RuleBasedConsultant()
    assert r.interpret("theme", GENTLE) == "warm-organic"
    assert r.interpret("layout", GENTLE) == "catalog"  # prices up front
    assert r.interpret("color", GENTLE) == "light #e48aa8"  # "hồng pastel" before "hồng"
    assert r.interpret("margins", GENTLE) is None  # not said: asked, never guessed
    assert r.interpret("theme", "thanh lịch, tinh tế") == "editorial-luxury"
    assert r.interpret("color", "nền tối") == "dark"
    assert r.interpret("color", "nen sang, mau hong phan") == "light #e07a9c"  # typed without diacritics
    assert r.interpret("theme", "nhẹ nhàng mà sang trọng") is None  # two feels at once: asked again


def test_pastel_tints_still_give_a_readable_palette():
    for hex_ in ("#e48aa8", "#e07a9c", "#a98bd6", "#3fae8c", "#7aa9d6"):
        generate_palette(hex_, Mode.LIGHT, exact=True)


# ------------------------------------------------------------------ "chọn giúp mình"
def test_handing_the_choice_back_is_recognised():
    for text in ("chọn giúp mình", "Tuỳ bạn nhé", "tùy Chroma", "sao cũng được", "chon giup minh", "mình không biết chọn"):
        assert asks_to_pick(text), text
    for text in ("tông tối", "muốn khách bấm Chọn mua", "chọn size phù hợp"):
        assert not asks_to_pick(text), text
    assert extract_cta("chọn giúp mình") is None  # not a button called "giúp mình"
    assert extract_cta("muốn họ bấm Đặt lịch") == "Đặt lịch"
    assert interpret_surface("chọn giúp mình") == "flat"


def test_pick_for_me_fills_one_pillar_with_the_industry_default(tmp_path):
    runner = PipelineRunner(Deps(artifacts_root=tmp_path))
    snap = drive(runner, "pick", ["creative", "Làm web bán bánh kem cho tiệm nhà mình", "landing", "chọn giúp mình"])
    p = snap["pipeline"]
    assert p.pillars.theme == "warm-organic"  # bakery: warm and friendly
    assert snap["question"]["key"] == "surface" and "chọn giúp" in (snap["question"]["note"] or "")
    snap = drive(runner, "pick", ["tuỳ bạn"], start=False)
    assert snap["pipeline"].pillars.surface == "flat"
    snap = drive(runner, "pick", ["mình không biết chọn"], start=False)
    assert snap["pipeline"].pillars.layout == "catalog"  # ecommerce
    snap = drive(runner, "pick", ["chọn giúp mình"], start=False)
    assert snap["pipeline"].pillars.color == "warm-paper"  # bakery: cream paper
    assert snap["question"]["key"] == "margins"


def test_pick_for_me_never_fills_the_audience(tmp_path):
    runner = PipelineRunner(Deps(artifacts_root=tmp_path))
    snap = drive(runner, "aud", ["creative", "Làm web cho spa của mình", "home", "tông tối, còn lại tuỳ bạn"])
    p = snap["pipeline"]
    assert p.pillars.theme == "warm-organic" and p.pillars.color == "dark"  # their own words win
    assert p.pillars.layout == "visual-first" and p.pillars.margins == "airy"  # booking defaults for the rest
    assert p.pillars.scope is None and p.step is Step.B3_ELICITATION  # who the customers are is theirs to say


def test_industry_beats_the_domain_default(tmp_path):
    runner = PipelineRunner(Deps(artifacts_root=tmp_path))
    snap = drive(runner, "clinic", ["creative", "Đặt lịch khám cho phòng khám nha khoa", "home", "chọn giúp mình"])
    assert snap["pipeline"].pillars.theme == "precision-tech"


# ------------------------------------------------------------------ one message, several pillars
def test_one_answer_fills_every_pillar_it_states(tmp_path):
    runner = PipelineRunner(Deps(artifacts_root=tmp_path, brief_reader=BriefReader(None)))  # no model anywhere
    snap = drive(runner, "many", ["creative", "Làm web bán mỹ phẩm handmade", "landing", GENTLE])
    p = snap["pipeline"]
    assert (p.pillars.theme, p.pillars.layout, p.pillars.color) == ("warm-organic", "catalog", "light #e48aa8")
    assert p.pillars.margins is None and p.pillars.scope is None
    assert "bố cục" in snap["question"]["note"] and "tông màu nền" in snap["question"]["note"]


def test_a_feel_word_is_not_also_read_as_a_background(tmp_path):
    runner = PipelineRunner(Deps(artifacts_root=tmp_path))
    snap = drive(runner, "warm", ["creative", "Làm web bán đồ gốm", "landing", "thân thiện, ấm áp"])
    assert snap["pipeline"].pillars.theme == "warm-organic" and snap["pipeline"].pillars.color is None
    snap = drive(runner, "mini", ["creative", "Làm web bán đồ gốm", "landing", "sang trọng tối giản"])
    assert snap["pipeline"].pillars.color is None  # "tối giản" is minimal, not dark


def test_grouped_card_reads_plain_words_without_a_model(tmp_path):
    runner = PipelineRunner(Deps(artifacts_root=tmp_path, brief_reader=BriefReader(None)))
    # a hex next to "nền chính" fills the colour from the prompt, so the rest comes as one card
    snap = drive(runner, "grp", ["creative", "Làm landing page bán nến thơm, nền chính #fbf7f0", GENTLE])
    p = snap["pipeline"]
    assert p.pillars.theme == "warm-organic" and p.pillars.layout == "catalog"
    snap = drive(runner, "grp", ["chọn giúp mình"], start=False)  # the material, asked right after the feel
    assert snap["pipeline"].pillars.surface == "flat" and snap["question"]["kind"] == "pillars"
    snap = drive(runner, "grp", ["chọn giúp mình"], start=False)
    p = snap["pipeline"]
    assert p.pillars.margins == "balanced" and p.pillars.scope is None
    assert "chọn giúp" in (snap["question"].get("note") or "")


# ------------------------------------------------------------------ explain
def test_materials_are_explained_in_plain_words():
    clay = explain("Claymorphism là gì?")
    assert clay.startswith("Claymorphism") and "đất sét" in clay and "Chất liệu" in clay
    glass = explain("Liquid Glass nghĩa là gì")
    assert glass.startswith("Liquid Glass") and "kính mờ" in glass
    both = explain("Claymorphism khác gì Liquid Glass?")
    assert both.index("Claymorphism") < both.index("Liquid Glass")
    assert explain("kính mờ là gì?").startswith("Liquid Glass")
    assert explain("Glassmorphism là gì?").count("Glassmorphism") == 1  # the style already says it: not twice
    assert explain("làm kiểu liquid glass nhé") is None  # an answer, not a question
    assert explain("chọn giúp mình được không?") is None


def test_rule_chat_answers_a_material_question_and_keeps_the_pending_one():
    turn = RuleChat().respond("B3", {"step": "B3", "kind": "choice", "key": "surface", "options": []}, {}, "", [],
                              "Claymorphism là gì?")
    assert turn.intent == "ask" and "đất sét" in turn.reply
