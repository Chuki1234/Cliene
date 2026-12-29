"""Pages built on one idea for ten kinds of site (tests/fixtures/topics.json): the list without prices, the object
drawn in code, the lights, the button and the form all follow the user's words."""

import asyncio
import json
from pathlib import Path

import pytest

from Cliene.agents import concept, missing, story_subject
from Cliene.agents.concept import ConceptMaker, prepare
from Cliene.agents.consultant import RuleBasedConsultant
from Cliene.agents.planner import page_sections
from Cliene.agents.prompt_facts import facts
from Cliene.developer import icons, story_stage
from Cliene.developer.content import build_copy
from Cliene.developer.creative_copy import named_brand
from Cliene.developer.nextjs import render_section
from Cliene.state_machine.pipeline_state import BuildMode, Domain, Pillars, PipelineState

TOPICS = json.loads((Path(__file__).parent / "fixtures" / "topics.json").read_text(encoding="utf-8"))


def page(name: str, domain: str | None = None) -> PipelineState:
    prompt, a = TOPICS[name]["p"], TOPICS[name]["a"]
    p = PipelineState(session_id="s", mode=BuildMode.CREATIVE, raw_prompt=prompt, domain=Domain(domain or a["domain"]), selected_page=a["page"],
                      real_content=facts(prompt).model_dump())
    p.pillars = Pillars(theme="precision-tech", layout="visual-first", color="light #ff7a1f", margins="airy", scope=a["scope"])
    asyncio.run(prepare(p, ConceptMaker(None), lambda q: q["recommended"], None))
    return p


@pytest.mark.parametrize("name,thing,looks,action,brand", [
    ("t01-business", "papers", ["night", "dawn", "morning", "noon"], "lead", "Minh Khang"),
    ("t02-culture-education", "pot", ["stage"], "ticket", "Bảo tàng Gốm Sông Hồng"),
    ("t03-ecommerce", "pouch", ["dawn", "morning", "noon", "dusk"], "shop", "Đồi Sương"),
    ("t04-events", "gig", ["dusk", "night", "stage"], "ticket", "Đêm Ven Sông"),
    ("t05-fashion", "cloth", ["dawn", "noon", "dusk", "night"], "shop", "Lụa Là"),
    ("t06-magazine-blog", "house", ["dusk", "twilight", "night"], "read", "Hẻm"),
    ("t07-promotional", "cup", ["studio"], "code", "Mây Nhỏ"),
    ("t08-sports", "track", ["night", "dawn", "morning", "noon"], "lead", "Sải Bước"),
    ("t09-technology", "shelf", ["dawn", "noon", "dusk", "night"], "lead", "Kiểm Kho AI"),
    ("t10-web-interactive", "planet", ["space"], "explore", "Quỹ Đạo"),
])
def test_each_topic_gets_its_own_thing_lights_and_action(name, thing, looks, action, brand):
    p = page(name)
    st = build_copy(p).stage
    assert {m["model"]["what"] for m in st["moments"]} == {thing}
    assert (p.concept["looks"], st["action"]) == (looks, action)
    assert named_brand(p.raw_prompt) == brand
    assert st["opening"] in {**story_stage.LOOKS, **st["own"]} and all(m["look"] in {**story_stage.LOOKS, **st["own"]} for m in st["moments"])
    kinds = [s.structure for s in page_sections(p)]
    assert kinds[1:3] == ["story-stage", "size-compare" if action == "explore" else "buy-picker"]


def test_a_list_without_prices_is_read_in_the_users_order():
    p = page("t04-events")
    st = build_copy(p).stage
    assert [(m["label"], m["item"], m["line"]) for m in st["moments"]] == [
        ("17h30", "Mây Lang Thang", "Guitar mộc."), ("19h", "Trạm Cuối", "Dream pop."),
        ("20h30", "Hà Vũ", "Giọng hát và piano."), ("22h", "The Lặng", "Post rock.")]
    assert [t["price"] for t in st["tickets"]] == ["350.000₫", "650.000₫", "1.200.000₫"]


def test_the_form_asks_what_the_button_says_whatever_the_kind_of_site():
    ticket = build_copy(page("t02-culture-education")).order
    assert [n for n, _ in ticket.items] == ["Vé người lớn", "Học sinh"] and ticket.when and ticket.qty and not ticket.delivery
    for domain in ("other", "ecommerce"):  # the model may call a drinks shop's promotion a shop
        c = build_copy(page("t07-promotional", domain))
        assert c.stage["action"] == "code" and not c.order.delivery and not c.order.qty
    assert "cửa hàng" not in json.dumps(build_copy(page("t08-sports")).order.labels, ensure_ascii=False).lower()


def test_no_button_promises_what_the_page_does_not_have():
    p = page("t06-magazine-blog")
    c = build_copy(p)
    hero = render_section(next(s for s in page_sections(p) if s.structure == "story-stage"), c)
    assert "Nhận bài này qua email" in hero.tsx if hasattr(hero, "tsx") else "Nhận bài này qua email" in str(hero)
    assert any("Nội dung đầy đủ" in what for what, _ in missing.gaps(p))
    assert any("minh họa" in now for _, now in missing.gaps(page("t02-culture-education")))


def test_a_site_whose_list_is_about_nothing_drawable_stays_an_ordinary_page():
    p = PipelineState(session_id="s", mode=BuildMode.CREATIVE, domain=Domain.OTHER, selected_page="home",
                      raw_prompt="Làm trang cho hội phụ huynh. 1. Việc cần làm: Họp lớp, tối thứ Hai. Gây quỹ, tháng ba. Dã ngoại, cuối xuân.")
    p.real_content = facts(p.raw_prompt).model_dump()
    assert not story_subject.made(p) and not concept.applies(p)


def test_paper_is_not_a_shoe():
    assert RuleBasedConsultant().classify_domain("Làm trang chủ cho Hẻm, như báo giấy hiện đại") is None
    assert icons.mark_for("lo giấy tờ thuế") != "shoe" and icons.mark_for("bán giày") == "shoe"


@pytest.mark.parametrize("name", list(TOPICS))
def test_the_words_of_every_screen_read_on_its_sky_and_ground(name):
    from Cliene.engines.color import apca_lc, parse_css_color
    css = lambda c: parse_css_color(f"rgb({c[0]}, {c[1]}, {c[2]})")[0]  # noqa: E731
    st = build_copy(page(name)).stage
    for m in st["moments"]:
        look = {**story_stage.LOOKS, **st["own"]}[m["look"]]
        assert abs(apca_lc(css(look["ink"]), css(look["floor"]))) >= 60, (m["item"], m["look"])
        assert (look["x"] - 50) * m["side"] > 0  # the light stands behind the thing, not behind the words


def test_a_cup_holds_only_what_its_line_says():
    from Cliene.agents.story_subject import prop
    from Cliene.developer.real_content import RealItem
    from Cliene.state_machine.pipeline_state import PipelineState
    items = [RealItem(name="Ô long sữa", note="thơm trà"), RealItem(name="Trà đào", note="có miếng đào"), RealItem(name="Sữa tươi", note="trân châu nóng")]
    assert [x["variant"] for x in prop(PipelineState(session_id="s"), "cup", items)] == ["", "fruit", "pearls"]


def test_the_opening_line_of_an_event_keeps_its_date_and_place_whatever_the_copywriter_wrote():
    from Cliene.developer.content import build_copy
    from Cliene.developer.story_stage import _what
    p = page("t04-events")
    p.page_copy = {"headline": "Mua vé tại Đêm Ven Sông"}
    line = _what(p, build_copy(p), 4)
    assert "14/03/2027" in line and "bến Bạch Đằng" in line


def test_the_accent_the_prompt_names_is_read_by_a_rule_even_when_the_model_misses_it():
    from Cliene.agents.brief import _literal_facts
    got = {n: _literal_facts(t["p"])["named_accent"] for n, t in TOPICS.items()}
    assert all(got.values()), got
    assert got["t01-business"] == "#1f4f9e" and got["t08-sports"] == "#c6ff3d"
    assert _literal_facts("lam trang ban giay, mau cam")["named_accent"] == "#e0661b"


def test_the_sky_takes_the_brand_colour_unless_the_brand_is_warm_or_the_idea_is_a_sunset():
    from Cliene.developer.story_stage import LOOKS, branded
    from Cliene.engines.color import parse_css_color
    hue = lambda c: parse_css_color("rgb(%d, %d, %d)" % tuple(c))[0].h  # noqa: E731
    for hour in ("dawn", "morning", "noon", "dusk", "night"):
        assert 180 <= hue(branded(hour, "#1f4f9e")["top"]) <= 272, hour  # blue, never the violet of generated pages
    assert branded("dawn", "#8a3b26") is LOOKS["dawn"]
    assert branded("dusk", "#1f4f9e", "từ hoàng hôn tới nửa đêm") is LOOKS["dusk"]
    assert branded("dawn", "#1f4f9e")["sun"] == LOOKS["dawn"]["sun"]


def test_a_page_asked_to_be_dark_draws_its_daylight_hours_deep_with_light_words():
    from Cliene.developer.story_stage import CREAM, LOOKS, branded
    from Cliene.engines.color import apca_lc, parse_css_color
    css = lambda c: parse_css_color("rgb(%d, %d, %d)" % tuple(c))[0]  # noqa: E731
    for hour in ("dawn", "morning", "noon", "dusk"):
        look = branded(hour, "#0f8f7f", "", dark=True)
        assert look["ink"] == look["foot"] == CREAM and css(look["top"]).l < 0.45
        assert all(abs(apca_lc(css(CREAM), css(look[part]))) >= 60 for part in ("top", "low", "floor")), hour
    for look in (branded("dawn", "#0f8f7f", "", dark=True), branded("night", "#1f4f9e")):  # the opening word lies across the sun
        assert abs(apca_lc(css(CREAM), css(look["sun"]))) >= 55
    assert branded("dawn", "#8a3b26", "") is LOOKS["dawn"]  # a page that is not dark keeps its day
