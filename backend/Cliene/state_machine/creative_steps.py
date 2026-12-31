"""Creative B3 steps (pillars): the grouped question, revising a pillar, reading the grouped answer.

Kept out of state_machine/graph.py, which Clone shares; graph.py imports these names last and calls them only on
Creative paths. Graph helpers are reached through the module (`_g`) at call time, so the import order is free.
"""

from __future__ import annotations

import re

from Cliene.agents.consultant import (
    COLOR_NAMES,
    DENSITY_WORDS,
    LAYOUT_WORDS,
    MODE_WORDS,
    PILLAR_QUESTIONS,
    THEME_WORDS,
    Question,
    RuleBasedConsultant,
    asks_to_pick,
    extract_cta,
    interpret_surface,
    surface_question,
)
from Cliene.agents import concept as _concept
from Cliene.agents.concept import prepare as prepare_concept  # noqa: F401  (graph.b5)
from Cliene.agents.layout_library import layout_options, style_in_text
from Cliene.agents.missing import approval_text  # noqa: F401  (graph.b7)
from Cliene.agents.prompt_facts import PARTS, facts, section_wishes
from Cliene.agents.prompt_facts import merge as merge_real  # noqa: F401  (graph.b4)
from Cliene.state_machine import atelier_steps as _atelier
from Cliene.state_machine import graph as _g

GROUP_LABELS = {"theme": "Phong cách", "layout": "Bố cục", "color": "Tông màu nền", "margins": "Độ thoáng",
                "scope": "Khách hàng & nút chính", "surface": "Chất liệu (không bắt buộc)"}


# "Chọn giúp mình": the user hands a pillar back, so it is filled with what suits their kind of site (an answer they
# gave, not a guess: decision 8 still holds for everything they did not hand back). Scope is never picked: who the
# customers are and what they should press are the owner's own facts.
_T, _L, _M, _D = "theme", "layout", "color", "margins"
DEFAULTS_BY_DOMAIN: dict[str, dict[str, str]] = {
    "ecommerce": {_T: "warm-organic", _L: "catalog", _M: "light", _D: "balanced"},
    "saas": {_T: "precision-tech", _L: "narrative", _M: "light", _D: "balanced"},
    "booking": {_T: "warm-organic", _L: "visual-first", _M: "warm-paper", _D: "airy"},
    "edtech": {_T: "warm-organic", _L: "narrative", _M: "light", _D: "balanced"},
    "portfolio": {_T: "editorial-luxury", _L: "visual-first", _M: "light", _D: "airy"},
    "other": {_T: "warm-organic", _L: "narrative", _M: "light", _D: "balanced"},
}
# Within a kind of site, the industry the prompt names (developer/industry.py pack labels) adjusts the feel.
DEFAULTS_BY_INDUSTRY: dict[str, dict[str, str]] = {
    "tiệm bánh": {_T: "warm-organic", _M: "warm-paper"},
    "đồ ăn, thực phẩm": {_T: "warm-organic", _M: "warm-paper"},
    "thời trang": {_T: "editorial-luxury", _L: "visual-first"},
    "mỹ phẩm": {_T: "editorial-luxury", _L: "visual-first"},
    "nội thất": {_T: "editorial-luxury", _L: "visual-first", _M: "warm-paper", _D: "airy"},
    "spa, massage": {_T: "warm-organic", _M: "warm-paper"},
    "tiệm nail": {_T: "warm-organic", _M: "light"},
    "tiệm tóc": {_T: "warm-organic", _M: "light"},
    "quán cà phê": {_T: "warm-organic", _M: "warm-paper"},
    "nhà hàng, quán ăn": {_T: "editorial-luxury", _M: "warm-paper"},
    "phòng khám": {_T: "precision-tech", _L: "narrative", _M: "light", _D: "balanced"},
    "khách sạn, homestay": {_T: "editorial-luxury", _M: "warm-paper"},
    "bất động sản": {_T: "editorial-luxury", _L: "visual-first"},
    "công ty dịch vụ": {_T: "precision-tech", _L: "narrative", _D: "balanced"},
    "trung tâm ngoại ngữ": {_T: "warm-organic", _L: "narrative"},
    "studio chụp ảnh": {_T: "editorial-luxury", _L: "visual-first", _D: "airy"},
}


def default_pillar(p, pillar: str) -> str | None:
    """What suits this kind of site for one pillar (theme, layout, color, margins, surface); None for scope."""
    if pillar == "surface":
        return "flat"
    if pillar not in DEFAULTS_BY_DOMAIN["other"]:
        return None
    from Cliene.developer.industry import (
        pack_for,  # local: keeps the graph import-light
    )
    domain = getattr(p.domain, "value", None) or "other"
    picks = DEFAULTS_BY_DOMAIN.get(domain, DEFAULTS_BY_DOMAIN["other"]) | DEFAULTS_BY_INDUSTRY.get((pack_for(p) or {}).get("label", ""), {})
    value = picks[pillar]
    accent = (p.brief or {}).get("accent")
    return f"{value} {accent}" if pillar == "color" and accent else value  # a colour named in the prompt stays


def _label(pillar: str, value: str) -> str:
    labels = {o.value: o.label for o in PILLAR_QUESTIONS.get(pillar, ("", []))[1]}
    return labels.get(value.split()[0], value)


def pick_defaults(p, pillars: list[str]) -> list[str]:
    """Fill `pillars` (those still empty) with the defaults for this site; returns "label “choice”" lines."""
    picked = []
    for key in pillars:
        if getattr(p.pillars, key, None) or (value := default_pillar(p, key)) is None:
            continue
        if key == "layout":
            _g.set_layout(p, value)
        else:
            setattr(p.pillars, key, value)
        picked.append(f"{GROUP_LABELS[key].lower()} “{_label(key, value)}”")
    return picked


def _picked_notice(picked: list[str], left: list[str]) -> str:
    text = f"Mình chọn giúp theo loại trang của bạn: {', '.join(picked)}. Bạn đổi được ở bước duyệt kế hoạch."
    return text + (f" Còn thiếu: {', '.join(GROUP_LABELS[k].lower() for k in left)}." if left else "")


def _without(text: str, table: dict) -> str:
    """`text` with the words that answered one pillar taken out ("ấm áp" is a feel, not also a warm background)."""
    # also the words that only look like a tone: "tối giản" (minimal) is not "tối" (dark)
    words = sorted([*(w for ws in table.values() for w in ws), "tối giản", "tối ưu", "tối đa", "tối thiểu"], key=len, reverse=True)
    for w in words:
        text = re.sub(rf"\b{re.escape(w)}\b", " ", text, flags=re.IGNORECASE)
    return text


_TABLES = {"theme": THEME_WORDS, "layout": LAYOUT_WORDS, "color": {**MODE_WORDS, "seed": list(COLOR_NAMES)},
           "margins": DENSITY_WORDS}


def answer_pillar(p, agent, pillar: str, answer) -> dict | None:
    """A one-by-one B3 answer read further than the asked pillar (Creative):

    * "chọn giúp mình" hands the choice back: the user's own words first, this site's default for the rest;
    * one message that also states other pillars ("nhẹ nhàng nữ tính, hồng pastel, nền sáng, cho khách thấy bảng giá
      ngay") fills those too, by the keyword rules, so they are not asked again. Scope is never read from it.
    None when neither applies: the graph reads the answer as usual."""
    text = str(answer or "")
    if pillar == "scope" or p.mode is _g.BuildMode.CLONE or isinstance(answer, dict) or not text.strip():
        return None
    _concept.remember(p, text)  # "ấm áp, và mình muốn có 3D": the second half is not lost
    if text.split()[0] in {o.value for q in PILLAR_QUESTIONS.values() for o in q[1]}:
        return None  # a pressed option ("warm-organic", "warm-paper #8a3b12"): its value is not plain words
    rules = RuleBasedConsultant()
    rest = _without(text, _TABLES[pillar])
    more = {}  # read by the rules first: the asked pillar's model call is made only when this answer is ours
    for key in p.pillars.missing():
        if key in (pillar, "scope"):
            continue
        if v := rules.interpret(key, rest):  # the plain tables only: a named layout style is asked as itself
            more[key] = v
    pick = asks_to_pick(text)
    if not more and not pick:
        return None
    value = (style_in_text(text, answering=True) if pillar == "layout" else None) or agent.interpret(pillar, text)
    if value is not None and pillar == "color" and len(value.split()) == 1 and (p.brief or {}).get("accent"):
        value = f"{value} {p.brief['accent']}"  # tone from this answer + the colour named in the prompt
    took = {pillar: value, **more} if value is not None else more
    for key, v in took.items():
        _g.set_layout(p, v) if key == "layout" else setattr(p.pillars, key, v)
    # "chọn giúp mình" alone: this pillar; "tông tối, còn lại tuỳ bạn": every other pillar still open but scope
    picked = pick_defaults(p, [pillar] if not took else [k for k in p.pillars.missing() if k != "scope"]) if pick else []
    if p.can_advance():
        p.advance()
    said = f"Đã ghi {', '.join(GROUP_LABELS[k].lower() for k in took)} từ câu trả lời của bạn." if took else ""
    if picked:
        return {"pipeline": p, "notice": " ".join(x for x in (said, _picked_notice(picked, [])) if x)}
    if value is None:
        said += f" Mình chưa rõ {GROUP_LABELS[pillar].lower()}, bạn chọn giúp một phương án nhé."
    return {"pipeline": p, "notice": said.strip()}


def grouped_question(p, agent, missing: list[str], note: str | None) -> Question:
    """Every pillar still missing in one card: a prompt that said most things is asked the rest once."""
    groups = []
    for key in missing:
        q = agent.pillar_question(key)
        options = q.options + (layout_options(p.domain) if key == "layout" else [])
        text = (f"Mình đã có: “{p.scope_draft}”. Còn thiếu {_g.scope_gap(p.scope_draft)}." if key == "scope" and p.scope_draft else q.text)
        groups.append({"key": key, "label": GROUP_LABELS[key], "text": text, "options": [o.model_dump() for o in options],
                       "free_text": key in ("scope", "color"),
                       "placeholder": (("Ví dụ: Đặt hàng" if p.scope_draft and not extract_cta(p.scope_draft) else
                                        "Ví dụ: dân văn phòng 25-40 tuổi, xem bằng điện thoại" if p.scope_draft else
                                        "Ví dụ: dân văn phòng 25-40 tuổi, xem bằng điện thoại; nút Đặt hàng") if key == "scope"
                                       else "Màu thương hiệu nếu có, ví dụ #7a4a24 hoặc nâu đất" if key == "color" else "")})
    if "theme" in missing and not p.pillars.surface:
        sq = surface_question()
        groups.append({"key": "surface", "label": GROUP_LABELS["surface"], "text": sq.text, "options": [o.model_dump() for o in sq.options],
                       "free_text": False, "placeholder": "", "optional": True})
    names = ", ".join(GROUP_LABELS[k].lower() for k in missing)
    return Question(step="B3", kind="pillars", key="pillars", allow_free_text=True, note=note, groups=groups,
                    text=f"Còn {len(missing)} điều mình chưa biết: {names}. Bạn chọn ở từng mục bên dưới, hoặc trả lời chung một câu trong ô chat.")


def revise_pillar(p, agent, answer: dict) -> dict:
    """Creative chat: change a pillar answered earlier; the pending question stays."""
    target = answer["revise"]
    text = str(answer.get("text") or "")
    value = (style_in_text(text, answering=True) if target == "layout" else None) or agent.interpret(target, text)
    if value is None:
        return {"pipeline": p, "notice": "Mình chưa hiểu rõ điều bạn muốn đổi, bạn nói cụ thể hơn nhé."}
    if target == "layout":
        _g.set_layout(p, value)
    else:
        setattr(p.pillars, target, value)
    if p.can_advance():
        p.advance()
    return {"pipeline": p, "notice": f"Đã đổi {_g.PILLAR_LABELS.get(target, 'đối tượng & CTA')}."}


def answer_pillars(p, agent, reader, missing: list[str], answer) -> dict:
    """The grouped question's answer: picks per pillar ({"pillars": {...}}) or one free message read for all of them.
    What is unclear stays missing and is asked again (decision 8); nothing is guessed."""
    took: list[str] = []
    _concept.remember(p, answer)
    if isinstance(answer, dict) and isinstance(answer.get("pillars"), dict):
        given = {k: str(v).strip() for k, v in answer["pillars"].items() if str(v or "").strip()}
        if (s := given.get("surface")) and (v := interpret_surface(s)):
            p.pillars.surface = v
        for key in missing:
            raw = given.get(key)
            if not raw:
                continue
            if key != "scope" and asks_to_pick(raw) and agent.interpret(key, raw) is None:
                took += [x.split(" “")[0] for x in pick_defaults(p, [key])]
                continue
            if key == "scope":
                raw = "; ".join(x for x in (p.scope_draft, raw) if x)
            value = (style_in_text(raw, answering=True) if key == "layout" else None) or agent.interpret(key, raw)
            if value is None:
                if key == "scope":
                    p.scope_draft = raw
                continue
            if key == "layout":
                _g.set_layout(p, value)
            else:
                setattr(p.pillars, key, value)
            if key == "scope":
                p.scope_draft = None
            took.append(GROUP_LABELS[key].lower())
    elif isinstance(answer, str) and answer.strip():
        text = answer.strip()
        before = {k: getattr(p.pillars, k) for k in missing}
        brief = reader(text) if reader else None
        if brief is not None:
            _g.prefill_from_brief(p, brief, text)
            if not p.pillars.scope and (brief.audience or brief.primary_cta):
                p.scope_draft = "; ".join(x for x in (p.scope_draft, brief.audience or f"Hành động quan trọng nhất: {brief.primary_cta}") if x)
                if (v := agent.interpret("scope", p.scope_draft)) is not None:
                    p.pillars.scope, p.scope_draft = v, None
        if brief is None or getattr(reader, "chat", True) is None:
            # no prompt reader, or one without a model (rules only read hex codes, fonts, the CTA): each pillar
            # still missing is read from the same words by the consultant's keyword rules
            for key in missing:
                if key == "scope" or getattr(p.pillars, key):
                    continue
                value = (style_in_text(text, answering=True) if key == "layout" else None) or agent.interpret(key, text)
                if value is not None:
                    _g.set_layout(p, value) if key == "layout" else setattr(p.pillars, key, value)
        took = [GROUP_LABELS[k].lower() for k in missing if getattr(p.pillars, k) and getattr(p.pillars, k) != before[k]]
        if asks_to_pick(text):  # "nền sáng, còn lại chọn giúp mình": the rest gets this site's defaults
            picked = pick_defaults(p, [k for k in missing if k != "scope"])
            if picked:
                left = p.pillars.missing()
                if p.can_advance():
                    p.advance()
                said = f"Đã ghi {', '.join(took)}. " if took else ""
                return {"pipeline": p, "notice": said + _picked_notice(picked, left)}
    left = p.pillars.missing()
    if p.can_advance():
        p.advance()
    if not took:
        return {"pipeline": p, "notice": "Mình chưa đọc ra mục nào từ câu trả lời — bạn chọn ở từng mục hoặc nói cụ thể hơn nhé."}
    return {"pipeline": p, "notice": f"Đã ghi {', '.join(took)}." + (f" Còn thiếu: {', '.join(GROUP_LABELS[k].lower() for k in left)}." if left else "")}


# ---------------------------------------------------------------- what the user already said, and asks for later

def keep_prompt_facts(p) -> None:
    """B2: the products, prices, sizes and forbidden things written in the first message."""
    known = facts(p.raw_prompt or "")
    if known.items or known.sizes or known.avoid:
        p.real_content = known.model_dump()


def facts_summary(p) -> list[str]:
    """The same, for the B3 notice: the user sees what was read and does not type it again at B4."""
    real = p.real_content or {}
    out = []
    if items := real.get("items"):
        out.append(f"{len(items)} sản phẩm kèm giá ({', '.join(i['name'] for i in items)})")
    if sizes := real.get("sizes"):
        out.append(f"size {sizes[0]} đến {sizes[-1]}")
    if real.get("avoid"):
        out.append("điều cần tránh: " + "; ".join(real["avoid"]))
    return out


def apply_wishes(p, feedback: str) -> dict[str, list[str]]:
    """B7 / B12 feedback beyond the five pillars: the idea, 3D, parts to add or drop. The texts themselves are read
    again when the page is planned (page_needs.wished); this says what will happen, and what cannot."""
    done, cannot = [], []
    if p.mode is _g.BuildMode.CLONE:
        return {"done": done, "cannot": cannot, "clone": True}
    if _atelier.rethink(p, feedback):
        done.append("nghĩ ý tưởng khác cho trang")
    if new := _concept.refeel(p, feedback):
        done.append(new)
    if _concept.wants_3d(feedback):
        why = _concept.no_3d_reason(p)
        (cannot if why else done).append(why or "thêm cảnh 3D")
    for kind, add in section_wishes([feedback]).items():
        label = PARTS[kind][1]
        if add and (why := page_needs.lacks(kind, p)):
            cannot.append(f"phần {label}: {why}")
        else:
            done.append(("thêm phần " if add else "bỏ phần ") + label)
    if rules := _concept.avoid(feedback):
        done.append("tránh: " + "; ".join(rules))
    return {"done": done, "cannot": cannot}


def wishes_notice(wishes: dict[str, list[str]], changes: dict[str, str], notice: str) -> str:
    if not wishes["done"] and not wishes["cannot"]:
        if changes or wishes.get("clone"):
            return notice
        return ("Đã ghi góp ý vào DESIGN.md để làm theo, nhưng chưa thấy trong đó thay đổi cụ thể nào về phong cách, màu, bố cục, "
                "độ thoáng, 3D hay phần nào cần thêm, bớt. Nếu ý bạn là một trong những điều đó, bạn ghi rõ hơn giúp mình nhé.")
    head = notice.split(" Tài liệu đã được tạo lại")[0] + " " if changes else ""
    text = head + (f"Mình sẽ {'; '.join(wishes['done'])}. " if wishes["done"] else "")
    if wishes["cannot"]:
        text += "Chưa làm được: " + "; ".join(wishes["cannot"]) + ". "
    return text + "Kế hoạch đã được cập nhật, bạn xem và duyệt nhé."


def shown_in_3d(p) -> bool:
    """A page whose products all stand in the 3D scene shows no photo of them: none is searched for."""
    from Cliene.developer.story_stage import has_models
    return bool(_concept.active(p)) and has_models(p)


def not_ready(p) -> str:
    """B12 when Master QA did not pass (Creative): the page is shown, not handed over. "" = it passed."""
    if p.qa_passed or p.mode is _g.BuildMode.CLONE:
        return ""
    return (f"Trang chưa đạt để bàn giao · {p.preview_url}. Kiểm tra chất lượng còn {len(p.qa_failures)} lỗi Cliene chưa tự sửa được, "
            "danh sách ở bên dưới. Bạn vẫn mở trang để xem được, nhưng chưa nên đăng. Bạn ghi điều cần sửa để Cliene dựng lại; "
            "nếu chưa biết ghi gì, viết “sửa các lỗi kiểm tra”.")


def not_ready_options() -> list[dict]:
    """The browser bar of a page that is not ready: repair it, nothing else."""
    return [{"label": "Sửa các lỗi kiểm tra", "value": {"action": "refine"}, "feedback": True, "primary": True,
             "placeholder": "Ghi điều cần sửa, hoặc: sửa các lỗi kiểm tra", "title": "Trang chưa đạt để bàn giao",
             "lead": "Bạn xem thử được, nhưng chưa nên đăng. Danh sách lỗi nằm trong Studio.",
             "submit": "Gửi để dựng lại", "sent": "Đã nhận, bạn duyệt lại kế hoạch trong Studio."}]


from Cliene.agents import page_needs  # noqa: E402  (last: the planner reads the state machine)
