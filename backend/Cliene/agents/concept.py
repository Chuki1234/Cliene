"""The page's one idea ("ý tưởng chung"), asked for before anything is designed (Creative only).

A page assembled section by section looks like a template whatever its colours are: nothing in it belongs to this
business. A page built from one idea does not: "một ngày ngoài phố" decides the order of the page, what each
product stands in, the light, the first words and what moves. So before DESIGN.md is written Cliene:

1. reads the idea the user already wrote ("Ý tưởng chung: …"), with its order (sáng, trưa, mưa, chiều, đêm);
2. otherwise proposes three, made from this shop's own products, plus the ordinary page, and asks;
3. gives every product its place in the idea: a *look* from a closed set (LOOKS), a pose, one line of text.

What is closed: the looks, the poses, the ground (developer/story_stage.py can draw exactly those). What a model
may write: the ideas' titles and lines, and one short line per product, checked against the owner's own facts
(real_content.unbacked, qa/ai_tells); without a model, or when it fails, the rules below write them.

State: `PipelineState.concept` = Concept dump + "status": "offered" (waiting for the user's choice, with "options"),
"set" or "plain" (an ordinary page). Nothing is ever chosen silently: a stated idea is told back in the notice.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Literal

from pydantic import BaseModel

from Cliene.agents.consultant import Option, Question, asks_to_pick, fold
from Cliene.agents.llm import JSONChat, LLMConfig, OpenAICompatChat
from Cliene.agents import story_subject
from Cliene.agents.prompt_facts import avoid, avoids_cards, opening_word, said, section_wishes, sentences
from Cliene.developer.motion_js import wants_3d
from Cliene.developer.real_content import RealContent, unbacked
from Cliene.qa.ai_tells import find as ai_tells
from Cliene.state_machine.pipeline_state import BuildMode, Domain, PipelineState

log = logging.getLogger(__name__)

Look = Literal["dawn", "morning", "noon", "rain", "dusk", "twilight", "night", "studio", "stage", "space"]
Pose = Literal["stand", "float", "stride"]

# look -> (name in a sentence, small label over the product's name, words that name it: accent-folded)
LOOKS: dict[str, tuple[str, str, str]] = {
    "dawn": ("sáng sớm", "Sáng sớm", r"sang som|binh minh|buoi sang|som mai|\bsang\b|sunrise|dawn"),
    "morning": ("nắng lên", "Nắng lên", r"nang len|mid-morning"),
    "noon": ("trưa nắng", "Trưa nắng", r"\btrua\b|\bnang\b(?! len)|giua ngay|noon|sunny"),
    "rain": ("trời mưa", "Trời mưa", r"\bmua\b|chong nuoc|rain|waterproof"),
    "dusk": ("chiều muộn", "Chiều muộn", r"\bchieu\b|hoang hon|sunset|dusk"),
    "twilight": ("chạng vạng", "Chạng vạng", r"chang vang|nha nhem|twilight"),
    "night": ("buổi tối", "Buổi tối", r"\bdem\b|\btoi\b|khuya|night"),
    "studio": ("nền màu riêng", "", r"mot mau|mau rieng|colou?r"),
    "stage": ("sân khấu tối", "", r"san khau|spotlight|den roi|(?:tat|bat) den|stage"),
    "space": ("khoảng không vũ trụ", "", r"vu tru|outer space"),
}
DAY = ("dawn", "noon", "rain", "dusk", "night")
DARK = {"rain", "twilight", "night", "stage", "space"}  # light text on these
STATED = re.compile(r"(?:ý tưởng(?:\s+(?:chung|chính|chủ đạo|xuyên suốt))?|concept|chủ đề(?:\s+(?:chung|xuyên suốt|của trang))?)\s*(?:là|:|của trang là)\s*"
                    r"[\"“]?([^\"”.\n;]{4,80})", re.I)
STREET = re.compile(r"\b(?:pho|duong|street|via he|vach qua duong|ngoai troi)\b")
SOLE = re.compile(r"mat de|de giay|\bde em\b|\bchay\b|\brun")
LIGHT = re.compile(r"\bnhe\b|\bem ai\b|\blight\b|\bbay\b")
FOOTWEAR = r"\bgiày\b|\bsneakers?\b|\bshoes?\b"  # read with its accents: "giấy" is paper
MAX_MOMENTS = 5


class Moment(BaseModel):
    item: str
    look: Look
    pose: Pose = "stand"
    label: str = ""  # small line over the name: "Trưa nắng"
    line: str = ""   # one sentence; "" = the owner's own note


class Concept(BaseModel):
    title: str
    line: str
    looks: list[Look]  # in page order; the first one opens the page
    word: str = ""     # large on the first screen; "" = the brand
    ground: Literal["street", "floor"] = "floor"
    moments: list[Moment] = []
    source: Literal["prompt", "choice", "own", "picked"] = "choice"


# ---------------------------------------------------------------- where it applies

def products(p: PipelineState) -> list:
    return RealContent.model_validate(p.real_content or {}).items


def names(p: PipelineState) -> list[str]:
    """The products the page will show: the owner's, else the names in the brief (samples are placed at build time)."""
    return [i.name for i in products(p)] or list((p.brief or {}).get("products") or [])


def footwear(p: PipelineState) -> bool:
    return bool(story_subject.says(FOOTWEAR, f"{p.raw_prompt or ''} {' '.join(names(p))}"))


def applies(p: PipelineState) -> bool:
    """A shop's first page, and the first page of any site whose list is about something Cliene can draw
    (agents/story_subject.py). Others keep a stated idea as direction (see `direction`)."""
    first = not p.page_routes or p.page_routes.get(p.selected_page or "") == "/"
    return p.mode is BuildMode.CREATIVE and first and p.selected_page in ("landing", "home") and (
        p.domain is Domain.ECOMMERCE or bool(story_subject.made(p)))


def active(p: PipelineState) -> Concept | None:
    c = p.concept or {}
    if c.get("status") != "set" or not applies(p):
        return None
    return Concept.model_validate({k: v for k, v in c.items() if k in Concept.model_fields})


# ---------------------------------------------------------------- reading an idea

HOMOGRAPHS = re.compile(r"\b(?:tới|tôi|sang|mua|đếm|đem|chiếu|nặng|năng|nàng)\b", re.I)
LIGHTENS, DARKENS = ["night", "dawn", "morning", "noon"], ["dusk", "twilight", "night"]


def journey(text: str, looks: list[str]) -> list[str]:
    """The lights of the whole page: the ones the idea names; with fewer than three, the way the light is said to
    change ("trời sáng dần", "từ tối sang sáng", "tối dần"), or the hours between its two ends."""
    if len(looks) >= 3:
        return looks
    if looks == ["dawn", "night"]:
        return ["dawn", "noon", "dusk", "night"]
    if looks and looks[0] in ("studio", "stage"):
        return looks
    if story_subject.says(r"(?:trời|ánh sáng)[^.\n]{0,24}(?:sáng dần|từ tối sang sáng)", text):
        return LIGHTENS
    if story_subject.says(r"(?:trời|ánh sáng|đèn)[^.\n]{0,24}(?:tối dần|theo tối|càng tối)", text):
        return DARKENS
    return looks


def looks_in(text: str) -> list[str]:
    """Looks named in the text, in the order they are named."""
    text = text or ""
    if story_subject.accented(text):  # without their accents these would read as a light: tới/tối, mua/mưa, đếm/đêm…
        text = HOMOGRAPHS.sub(" ", text)
    t = fold(text)
    found = {k: m.start() for k, (_, _, words) in LOOKS.items() if (m := re.search(words, t))}
    return sorted(found, key=found.get)


def stated(text: str) -> tuple[str, list[str]] | None:
    """The idea the user wrote and the looks its own sentence and the next one name."""
    m = STATED.search(text or "")
    if not m:
        return None
    title = " ".join(m.group(1).split()).strip(" ,:–-")
    after = " ".join(sentences(text[m.start():])[:3])
    return title, looks_in(after)


def from_words(title: str, text: str, p: PipelineState, source: str, looks: list[str] | None = None) -> Concept:
    """An idea in the user's own words, drawn with the looks it names. A day has all its hours; an idea that names
    no light gets one colour per product, the most neutral of the looks."""
    looks = list(looks or looks_in(text))
    if len(looks) < 2 and (story_subject.says(r"\bngày\b", title) or not story_subject.accented(title) and re.search(r"\bday\b", title.lower())):
        looks = list(DAY)
    looks = ["space"] if story_subject.made(p) == "planet" else looks or ["studio"]
    title = title[:1].upper() + title[1:]
    where = f"{title} {text} {p.raw_prompt or ''}"
    line = describe(looks) if story_subject.action(p) == "shop" else describe(looks).replace("sản phẩm", "mục")
    return Concept(title=title, line=line, looks=looks, source=source,
                   ground="street" if STREET.search(fold(where)) and looks[0] in DAY else "floor")


def describe(looks: list[str]) -> str:
    if looks == ["studio"]:
        return "Mỗi sản phẩm một màn hình, đứng trên nền màu của riêng nó."
    if looks == ["stage"]:
        return "Nền tối, một luồng sáng chiếu vào từng sản phẩm."
    if looks == ["space"]:
        return "Nền vũ trụ tối, cuộn trang là bay từ hành tinh này sang hành tinh kia."
    if len(looks) == 1:
        return f"Mỗi sản phẩm một màn hình, trong khung cảnh {LOOKS[looks[0]][0]}."
    return ("Cuộn trang là đi qua " + ", ".join(LOOKS[k][0] for k in looks) + "; mỗi chặng là một sản phẩm.")


def proposals(p: PipelineState) -> list[Concept]:
    """Three different ideas from the rules, the most telling one for these products first."""
    out_there = footwear(p) or bool(re.search(r"\b(?:ao|quan|balo|tui|mu|non|xe|the thao)\b", fold(f"{p.raw_prompt or ''} {' '.join(names(p))}")))
    looks = list(DAY) if out_there else [k for k in DAY if k != "rain"]  # nothing sold for the home stands in the rain
    day = Concept(title="Một ngày ngoài phố" if out_there else "Một ngày cùng sản phẩm", looks=looks, line=describe(looks),
                  ground="street" if out_there else "floor")
    colour = Concept(title="Mỗi món một màu", looks=["studio"], line=describe(["studio"]))
    stage = Concept(title="Sân khấu đêm", looks=["stage"], line=describe(["stage"]))
    if p.domain is not Domain.ECOMMERCE:
        day.title = "Từ sáng tới tối"
        for c in (day, colour, stage):
            c.line = c.line.replace("sản phẩm", "mục")
    return [day, colour, stage] if out_there else [colour, day, stage]


# ---------------------------------------------------------------- placing the products

def place(c: Concept, items: list, text: str, keep_order: bool = False) -> Concept:
    """Each product in the look its own name or note speaks of ("Phố Mưa", "chống nước" -> rain); the others take the
    looks left, in order. With one look more than products, the first look is the opening, with everything in it."""
    items = items[:MAX_MOMENTS]
    looks = list(c.looks)
    body = looks[1:] if len(looks) > len(items) >= 1 and len(looks) > 1 else looks
    if len(body) == 1:
        where = [body[0]] * len(items)
    elif keep_order:  # a programme, a route, an issue: the user's order is the story
        where = [looks[n * len(looks) // len(items)] if len(looks) <= len(items) else body[n] for n in range(len(items))]
        body = looks
    else:
        where, free = [""] * len(items), list(body)
        for n, i in enumerate(items):  # the name says it first, then the note
            hit = next((k for source in (i.name, i.note) for k in looks_in(source) if k in free), "")
            if hit:
                where[n] = hit
                free.remove(hit)
        for n, k in enumerate(where):
            if not k:
                where[n] = free.pop(0) if free else body[n % len(body)]
    order = list(range(len(items))) if keep_order else sorted(range(len(items)), key=lambda n: (body.index(where[n]), n))  # the page follows the idea's order
    kept = {m.item: m for m in c.moments}
    moments = []
    for n in order:
        i, look = items[n], where[n]
        about = fold(f"{i.name} {i.note} " + " ".join(s for s in sentences(text) if fold(i.name.rsplit(" ", 1)[0]) in fold(s)))
        pose = "stride" if SOLE.search(about) else "float" if LIGHT.search(about) else "stand"
        moments.append(Moment(item=i.name, look=look, pose=pose, label=LOOKS[look][1],
                              line=kept[i.name].line if i.name in kept else ""))
    return c.model_copy(update={"moments": moments})


# ---------------------------------------------------------------- the model's part

IDEAS = """Bạn là giám đốc sáng tạo. Với một cửa hàng và các sản phẩm của họ, nghĩ ra 3 ý tưởng chung thật khác nhau cho trang bán hàng.
Ý tưởng chung là một câu chuyện xuyên suốt: nó quyết định thứ tự trang và khung cảnh của từng sản phẩm. Nó phải đến từ chính
sản phẩm, tên gọi hoặc khách hàng của cửa hàng này, không dùng được cho cửa hàng khác.
Khung cảnh chỉ chọn trong: dawn (sáng sớm), noon (trưa nắng), rain (mưa), dusk (chiều muộn), night (đêm), studio (mỗi sản phẩm một
nền màu), stage (sân khấu tối, một luồng sáng). looks là các khung cảnh theo thứ tự cuộn trang, 1 đến 5 khung cảnh.
title: 2 đến 6 từ, lời thường ngày. line: một câu dưới 110 ký tự nói khách sẽ thấy gì khi cuộn.
word: 1 đến 3 từ (dưới 14 ký tự) để viết thật to ở màn hình đầu. Không bịa tính năng, giá, số liệu. Không dùng từ quảng cáo sáo rỗng.
Trả JSON: {"ideas": [{"title": "", "line": "", "looks": [""], "word": ""}]}"""

def _ok(text, limit: int, mine: str = "") -> str:
    """The text when it is short, claims nothing the owner did not say, and has no stock phrase; "" otherwise."""
    text = " ".join(text.split()) if isinstance(text, str) else ""
    if not text or len(text) > limit or "!" in text or ai_tells(text) or unbacked(text, mine):
        return ""
    return text


class ConceptMaker:
    def __init__(self, chat: JSONChat | None = None):
        self.chat = chat

    def ideas(self, p: PipelineState) -> list[Concept]:
        rules = proposals(p)
        if not self.chat:
            return rules
        payload = {"mo_ta": p.raw_prompt, "khach_hang": p.pillars.scope,
                   "san_pham": [{"ten": i.name, "ghi_chu": i.note} for i in products(p)] or names(p)}
        try:
            raw = self.chat.complete_json(IDEAS, json.dumps(payload, ensure_ascii=False), max_tokens=1200)
            rows = raw.get("ideas") or []
        except Exception as e:  # noqa: BLE001 — an idea is always offered
            log.warning("concept ideas from the rules (%s)", type(e).__name__)
            return rules
        out: list[Concept] = []
        mine = json.dumps(payload, ensure_ascii=False)
        for r in rows[:3] if isinstance(rows, list) else []:
            if not isinstance(r, dict):
                continue
            looks = list(dict.fromkeys(k for k in r.get("looks") or [] if k in LOOKS))[:5]
            title, line = _ok(r.get("title"), 44, mine), _ok(r.get("line"), 140, mine)
            if not looks or not title or fold(title) in {fold(c.title) for c in out}:
                continue
            street = bool(STREET.search(fold(f"{title} {line}"))) and looks[0] in DAY
            out.append(Concept(title=title, line=line or describe(looks), looks=looks, word=_ok(r.get("word"), 14, mine),
                               ground="street" if street else "floor"))
        used = {tuple(c.looks) for c in out}
        return (out + [c for c in rules if tuple(c.looks) not in used])[:3]


def build_concept() -> ConceptMaker:
    cfg = LLMConfig.from_env()
    return ConceptMaker(OpenAICompatChat(cfg.for_role("text")) if cfg else None)


# ---------------------------------------------------------------- the B5 step

PLAIN = "plain"


def question(c: dict, note: str | None) -> Question:
    options = [Option(value=f"idea-{n}", label=o["title"], hint=o["line"]) for n, o in enumerate(c["options"])]
    options.append(Option(value=PLAIN, label="Trang thông thường", hint="Không theo ý tưởng riêng: ảnh lớn, danh sách sản phẩm, hỏi đáp."))
    return Question(step="B5", kind="choice", key="concept", options=options, recommended="idea-0", allow_free_text=True, note=note,
                    text=("Trang này nên theo ý tưởng chung nào? Ý tưởng chung quyết định thứ tự trang và khung cảnh của từng sản phẩm, "
                          "nhờ vậy trang không giống các trang bán hàng khác. Bạn chọn một ý, hoặc viết ý của bạn "
                          "(ví dụ: “một ngày ngoài phố, từ sáng tới đêm”)."))


def _finish(p: PipelineState, c: Concept) -> str:
    """The idea set on the state, with every product placed; returns the sentence told to the user."""
    c = c.model_copy(update={"word": opening_word(" . ".join(said(p))) or c.word})
    if items := products(p):
        c = place(c, items, " . ".join(said(p)), story_subject.action(p) != "shop")  # each product keeps the owner's own note: a rewritten one promised more than they said
    p.concept = {"status": "set", **c.model_dump()}
    where = "; ".join(f"{m.item}: {LOOKS[m.look][0]}" for m in c.moments)
    return f"Ý tưởng chung: “{c.title}”. {c.line}" + (f" Mình xếp {where}. Bạn đổi được ở bước duyệt." if where else "")


async def prepare(p: PipelineState, maker: ConceptMaker | None, ask, note: str | None) -> dict | None:
    """Called first in B5. None = go on with B5. `ask` is LangGraph's interrupt: everything a model wrote is saved
    by returning before it."""
    if maker is None or not applies(p):
        return None
    c = p.concept or {}
    if c.get("status") in ("set", PLAIN):
        if c["status"] == "set" and products(p) and {m["item"] for m in c.get("moments") or []} != {i.name for i in products(p)[:MAX_MOMENTS]}:
            await asyncio.to_thread(_finish, p, Concept.model_validate({k: v for k, v in c.items() if k in Concept.model_fields}))
            return {"pipeline": p, "notice": note}  # the list changed (B4 again, feedback): every product placed again
        return None
    if not c:
        text = " . ".join(said(p))
        if idea := next((i for t in reversed(said(p)) if (i := stated(t))), None):
            named = from_words(idea[0], "", p, "prompt", journey(text, idea[1]))
            return {"pipeline": p, "notice": await asyncio.to_thread(_finish, p, named)}
        p.concept = {"status": "offered", "options": [o.model_dump() for o in await asyncio.to_thread(maker.ideas, p)], "text": text[:200]}
        return {"pipeline": p, "notice": note}
    answer = ask(question(c, note).model_dump())
    return await asyncio.to_thread(choose, p, str(answer).strip() if not isinstance(answer, dict) else str(answer.get("value") or "").strip())


def choose(p: PipelineState, answer: str) -> dict:
    options = [Concept.model_validate(o) for o in p.concept["options"]]
    if answer == PLAIN or re.search(r"\bthong thuong\b|\bkhong can y tuong\b", fold(answer)):
        p.concept = {"status": PLAIN}
        return {"pipeline": p, "notice": "Mình dựng trang bán hàng thông thường, không theo ý tưởng riêng."}
    for n, o in enumerate(options):
        if answer == f"idea-{n}" or fold(answer) == fold(o.title):
            return {"pipeline": p, "notice": _finish(p, o)}
    if asks_to_pick(answer):
        return {"pipeline": p, "notice": _finish(p, options[0].model_copy(update={"source": "picked"}))}
    if len(answer.split()) < 3:
        return {"pipeline": p, "notice": "Bạn chọn một ý trong danh sách, hoặc tả ý của bạn trong một câu nhé."}
    p.said.append(answer)
    title = re.split(r"[,.;:\n]", (stated(answer) or (answer, []))[0])[0].strip()[:60]
    return {"pipeline": p, "notice": _finish(p, from_words(title, answer, p, "own"))}


def refeel(p: PipelineState, feedback: str) -> str | None:
    """Feedback at B7 / B12 that changes the idea: a new one stated, or the page asked to be ordinary."""
    if not p.concept or not applies(p):
        return None
    if re.search(r"\b(?:bo|khong (?:can|dung|theo))\s+y tuong", fold(feedback)):
        p.concept = {"status": PLAIN}
        return "bỏ ý tưởng chung, dựng trang bán hàng thông thường"
    if idea := stated(feedback):
        c = from_words(idea[0], "", p, "own", idea[1])
        p.concept = {"status": "set", **c.model_dump()}  # products are placed again at B5
        return f"ý tưởng chung mới “{c.title}”"
    return None


def direction(p: PipelineState) -> list[str]:
    """The idea and the forbidden things as rules for DESIGN.md, the director, the stylist and the copywriter."""
    out = []
    if c := active(p):
        out.append(f"Ý tưởng chung: {c.title}. {c.line} Mọi phần của trang phải theo ý tưởng này.")
    elif p.mode is BuildMode.CREATIVE and (idea := stated(p.raw_prompt or "")):
        out.append(f"Ý tưởng chung của người dùng: {idea[0]}. Mọi phần của trang phải theo ý tưởng này.")
    return out + [f"Người dùng không muốn: {a}" for a in forbidden(p)]


def forbidden(p: PipelineState) -> list[str]:
    """From the prompt, the B4 form and the feedback, in the user's words."""
    known = RealContent.model_validate(p.real_content or {}).avoid
    return list(dict.fromkeys([*known, *[a for t in said(p)[1:] for a in avoid(t)]]))


def no_cards(p: PipelineState) -> bool:
    return avoids_cards(forbidden(p))


def no_3d_reason(p: PipelineState) -> str:
    """Why this page cannot show its products in 3D; "" when it can."""
    from Cliene.developer.story_stage import has_models  # local: the developer side reads this module
    if has_models(p) or not applies(p):
        return ""  # other pages get the scene behind the hero (planner)
    return "cảnh 3D cần file mô hình .glb của sản phẩm, bạn gửi trong khung chat; trước mắt mình dùng ảnh"


def asked_3d(p: PipelineState) -> bool:
    return any(wants_3d(t) for t in said(p))


def remember(p: PipelineState, answer) -> None:
    """An answer to another question that also says something about the page ("ấm áp, và mình muốn có 3D") is kept."""
    if isinstance(answer, str) and len(answer) <= 1000 and answer not in p.said and (
            wants_3d(answer) or section_wishes([answer]) or stated(answer) or avoid(answer)):
        p.said.append(answer)

