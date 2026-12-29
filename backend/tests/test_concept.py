"""A Creative shop page built on one idea: facts read from the prompt, the idea chosen, the stage, what is missing,
and no handover while the quality check fails."""

import asyncio
import json
import struct
from pathlib import Path

import pytest

from Cliene.agents import concept, missing
from Cliene.agents.concept import ConceptMaker, prepare
from Cliene.agents.planner import page_sections
from Cliene.agents.prompt_facts import facts
from Cliene.attachments import validate_file
from Cliene.developer import story_stage
from Cliene.developer.content import build_copy
from Cliene.developer.nextjs import render_section
from Cliene.state_machine.graph import apply_wishes, handover_options, not_ready
from Cliene.state_machine.pipeline_state import BuildMode, Domain, Pillars, PipelineState

PROMPT = (Path(__file__).parent / "fixtures" / "buoc_pho.txt").read_text(encoding="utf-8")
PLAIN_SHOP = "Làm landing page cho Mộc An, bán đồ gỗ. Sản phẩm: Bàn Sồi, 6.900.000đ. Ghế Đẩu, 890.000đ. Kệ Treo, 1.200.000đ."


def state(prompt=PROMPT, **more) -> PipelineState:
    p = PipelineState(session_id="s", mode=BuildMode.CREATIVE, raw_prompt=prompt, domain=Domain.ECOMMERCE, selected_page="landing",
                      real_content=facts(prompt).model_dump(), **more)
    p.pillars = Pillars(theme="neo-brutalist", layout="visual-first", color="light #ff7a1f", margins="airy", scope="khách 16 đến 28. Mua ngay")
    return p


def ready(prompt=PROMPT, answer=None, **more) -> PipelineState:
    p = state(prompt, **more)
    asyncio.run(prepare(p, ConceptMaker(None), None, None))
    if (p.concept or {}).get("status") == "offered":
        asyncio.run(prepare(p, ConceptMaker(None), lambda q: answer or q["recommended"], None))
    return p


def rgb_contrast(a, b) -> float:
    def lum(c):
        return sum(k * ((v / 255 / 12.92) if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4) for k, v in zip((0.2126, 0.7152, 0.0722), c))
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_the_prompt_gives_products_prices_sizes_and_what_to_avoid():
    f = facts(PROMPT)
    assert [(i.name, i.price) for i in f.items] == [("Phố Nắng 02", "790.000đ"), ("Phố Mưa 03", "950.000đ"),
                                                    ("Phố Chạy 04", "1.050.000đ"), ("Phố Đêm 01", "890.000đ")]
    assert f.sizes == [str(n) for n in range(36, 44)]
    assert any("lưới" in x for x in f.avoid)


def test_an_idea_in_the_prompt_is_used_without_asking():
    p = ready()
    assert p.concept["status"] == "set" and p.concept["source"] == "prompt"
    st = build_copy(p).stage
    assert st["word"] == "Ra phố" and st["is3d"] and st["ground"] == "street"
    assert [(m["item"], m["look"]) for m in st["moments"]] == [("Phố Nắng 02", "noon"), ("Phố Mưa 03", "rain"),
                                                                ("Phố Chạy 04", "dusk"), ("Phố Đêm 01", "night")]
    assert st["moments"][2]["pose"] == "stride"  # "Phố Chạy cho thấy mặt đế"
    assert "Shopify, CC BY 4.0" in st["credits"]


def test_without_an_idea_several_are_offered_and_the_answer_decides():
    p = state(PLAIN_SHOP)
    asyncio.run(prepare(p, ConceptMaker(None), None, None))
    q = concept.question(p.concept, None)
    assert p.concept["status"] == "offered" and len(q.options) >= 3 and q.options[-1].value == concept.PLAIN and q.allow_free_text
    assert build_copy(ready(PLAIN_SHOP, "idea-0")).stage
    plain = ready(PLAIN_SHOP, concept.PLAIN)
    assert build_copy(plain).stage is None and "story-stage" not in [s.structure for s in page_sections(plain)]


def test_story_page_has_one_screen_per_product_and_no_card_grid():
    p = ready()
    kinds = [s.structure for s in page_sections(p)]
    assert kinds[1:3] == ["story-stage", "buy-picker"] and "grid-4" not in kinds and "bento" not in kinds
    copy, words = build_copy(p), {}
    for s in page_sections(p):
        render_section(s, copy, "landing", content=words)
    assert len(words["hero"]["moments"]) == 4 and words["hero"]["word"] == "Ra phố"


def test_a_shop_without_shoes_or_models_is_shown_with_its_pictures():
    p = ready(PLAIN_SHOP, "idea-0")
    st = build_copy(p).stage
    assert not st["is3d"] and not st["foot"] and not st["sampleShoe"] and st["credits"] == ""
    code = render_section(page_sections(p)[1], build_copy(p), "landing", content={}).content
    assert "<canvas" not in code and "components/street" not in code


@pytest.mark.parametrize("name", list(story_stage.LOOKS))
def test_words_are_readable_in_every_light(name):
    look = story_stage.LOOKS[name]
    assert rgb_contrast(look["ink"], look["top"]) >= 4.5 and rgb_contrast(look["ink"], look["low"]) >= 4.5
    assert rgb_contrast(look["foot"], look["floor"]) >= 4.5


def test_what_only_the_owner_has_is_said_before_the_build():
    p = ready()
    told = " ".join(missing.lines(p))
    assert ".glb" in told and "đổi trả" in told and "Số điện thoại" in told and "Size" not in told
    assert "chỉ bạn có" in missing.approval_text(p, "x")
    p.mode = BuildMode.CLONE
    assert missing.approval_text(p, "x") == "x" and missing.product_md(p) == []


def test_a_page_that_failed_the_check_is_not_handed_over():
    p = ready()
    p.qa_passed, p.qa_failures = False, ["a"]
    assert "chưa đạt để bàn giao" in not_ready(p)
    assert [o["value"]["action"] for o in handover_options(p)] == ["refine"]
    p.qa_passed = True
    assert not_ready(p) == ""


def test_feedback_says_what_will_and_what_cannot_be_done():
    p = ready(PLAIN_SHOP, "idea-0")
    out = apply_wishes(p, "thêm phần đánh giá của khách")
    assert out["cannot"] and not out["done"]  # no real words from customers: never invented


def test_order_form_asks_for_the_size():
    assert build_copy(ready()).order.sizes == [str(n) for n in range(36, 44)]


def glb(doc: dict) -> bytes:
    body = json.dumps(doc).encode()
    body += b" " * (-len(body) % 4)
    return b"glTF" + struct.pack("<II", 2, 20 + len(body)) + struct.pack("<I", len(body)) + b"JSON" + body


def test_a_3d_model_can_be_attached_when_it_opens_by_itself():
    assert validate_file("giay.glb", glb({"asset": {"version": "2.0"}}))[2] == "model/gltf-binary"
    for doc in ({"extensionsRequired": ["KHR_draco_mesh_compression"]}, {"buffers": [{"uri": "a.bin"}]}):
        with pytest.raises(ValueError):
            validate_file("giay.glb", glb(doc))
    with pytest.raises(ValueError):
        validate_file("giay.glb", b"hello, this is not a model at all")


def test_a_product_is_described_in_the_owners_words_only():
    p = ready()
    assert not any(m["line"] for m in p.concept["moments"])
    lines = {r["item"]: r["line"] for r in story_stage.stage(p, build_copy(p))["moments"]}
    assert lines["Phố Mưa 03"] == "Chống nước."


@pytest.mark.parametrize("reader", [None, lambda text: None])
def test_products_in_the_first_message_are_kept_with_or_without_a_model(tmp_path, reader):
    from Cliene.agents.consultant import RuleBasedConsultant
    from Cliene.state_machine.graph import Deps, PipelineRunner

    async def run():
        r = PipelineRunner(Deps(artifacts_root=tmp_path, build=None, consultant=RuleBasedConsultant(), brief_reader=reader))
        await r.start("s")
        await r.answer("s", "creative")
        snap = await r.answer("s", PROMPT)
        while snap["pipeline"].step.value == "B2":  # which kind of site, which page
            snap = await r.answer("s", {"domain": "ecommerce"}.get(snap["question"]["key"], "landing"))
        return snap["pipeline"]

    kept = asyncio.run(run()).real_content or {}
    assert [i["name"] for i in kept.get("items", [])] == ["Phố Nắng 02", "Phố Mưa 03", "Phố Chạy 04", "Phố Đêm 01"]


def test_a_prompt_typed_fast_without_accents_shows_no_request_on_the_page():
    text = ("lam cho minh trang ban giay sneaker buoc pho nha, co pho nang 02 gia 790k, pho mua 03 gia 950k, pho chay 04 gia 1tr050, "
            "pho dem 01 gia 890k, muon co 3d xoay xoay cho xin, mau cam")
    f = facts(text)
    assert [(i.name, i.note) for i in f.items] == [("Pho Nang 02", ""), ("Pho Mua 03", ""), ("Pho Chay 04", ""), ("Pho Dem 01", "")]
    p = state(text)
    assert build_copy(p).brand == "Giay sneaker buoc pho"
    from Cliene.developer.copywriter import facts_for
    assert facts_for(p, build_copy(p))["brief_nguoi_dung"]["brand"] == "Giay sneaker buoc pho"  # never a word cut out of it
    assert ("Tên thương hiệu", "đang để tạm “Giay sneaker buoc pho”") in missing.gaps(p)
