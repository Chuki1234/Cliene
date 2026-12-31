"""What a page built on one idea is about, beyond shops: its list, its things, its main action (Creative only).

`agents/concept.py` places a list of things in the lights of one idea. A shop's list is its products. Other sites
have one too, only not with prices: a museum's rooms, a festival's artists, a magazine's stories, a club's runs, a
planet each. This module reads, without a model and only from the user's own words:

- `listed(text)`: "1. Nghệ sĩ: Mây Lang Thang, 17h30, guitar mộc. …" -> the list's name, its entries, the ticket
  prices and the terms written after it;
- `subject(p)`: which of the things drawn in code (developer/assets/story/props.ts) the list is about; "" = none
  fits, and the page keeps its ordinary form: a wrong object is worse than none;
- `prop(...)`: one entry's object: its colour, shape and printed words;
- `action(p)`: what the main button does here: buy, book a ticket, ask for advice, get a code, read, explore.
"""

from __future__ import annotations

import re
import unicodedata

from Cliene.agents.consultant import extract_cta, fold
from Cliene.developer.real_content import RealContent, RealItem
from Cliene.state_machine.pipeline_state import Domain, PipelineState

# ---------------------------------------------------------------- the list and what is written after it

HEAD = re.compile(r"(?:^|\n|[.;]\s+|\d[.)]\s+)([^\W\d][^:.;\n]{1,30}):\s+(?=[^\W\d_])")
NOT_AN_ENTRY = re.compile(r"^(?:ap dung|mo cua|mien phi|phi|ve|gia|moi|tat ca|giao|dong cua|nghi|lien he|dia chi|size|tranh|khong)\b")
PER = re.compile(r"^\s*(?:mỗi|một|/)\s*(tháng|năm|buổi|giờ|người|kg|gói)\b", re.I)


def listed(text: str) -> tuple[str, list[RealItem], list[RealItem], list[str]]:
    """(name of the list, entries, tickets, terms); ("", [], [], []) when the text has no list of three or more."""
    from Cliene.agents.prompt_facts import PRICE, items, sentences  # local: that module reads this one
    for m in HEAD.finditer(text or ""):
        entries: list[RealItem] = []
        after: list[str] = []
        for s in sentences(text[m.end():]):
            if re.match(r"\d+[.)]\s", s) or len(after) == 4:
                break
            parts = [x.strip() for x in re.split(r",\s+", s) if x.strip()]
            name = parts[0] if parts else ""
            if (after or len(parts) < 2 or ":" in s or not name[:1].isupper() or len(name) > 60 or len(name.split()) > 10
                    or PRICE.search(name) or NOT_AN_ENTRY.search(fold(name)) or len(entries) == 8):
                after.append(s)
                continue
            price, notes = "", []
            for x in parts[1:]:
                if not price and (got := PRICE.match(x)):
                    rest = x[got.end():]
                    per = PER.match(rest)
                    price = " ".join(got.group(0).split()) + (f"/{per.group(1).lower()}" if per else "")
                    rest = (rest[per.end():] if per else rest).strip()
                    notes += [rest] if rest else []
                else:
                    notes.append(x)
            entries.append(RealItem(name=name, price=price, note=", ".join(notes)[:120]))
        if len(entries) >= 3:
            tickets = [t for s in after if re.search(r"\bvé\b|\bhạng\b|\bcombo\b", s, re.I) for t in items(s)]
            terms = [s for s in after if not items(s) and not re.match(r"(?:size|cỡ)\b", s, re.I)]
            return m.group(1).strip().capitalize(), entries, tickets, terms[:3]
    return "", [], [], []


# ---------------------------------------------------------------- words, with or without diacritics

def accented(text: str) -> bool:
    return any(unicodedata.combining(c) for c in unicodedata.normalize("NFD", text)) or "đ" in text.lower()


def says(pattern: str, text: str) -> list[str]:
    """Matches of an accented pattern; the pattern loses its accents only for text typed without any ("quận" is not
    "quần", "mua" is not "mưa")."""
    return re.findall(pattern, text.lower()) if accented(text) else re.findall(fold(pattern), fold(text))


# ---------------------------------------------------------------- what the list is about

SUBJECTS: dict[str, str] = {
    "planet": r"hành tinh|hệ mặt trời|vũ trụ|sao (?:thủy|kim|hỏa|mộc|thổ)|trái đất",
    "gig": r"đêm nhạc|âm nhạc|\bnhạc\b|concert|nghệ sĩ|sân khấu|ban nhạc|festival|guitar",
    "track": r"chạy bộ|chạy thử|marathon|đường chạy|buổi chạy|\d\s?km\b",
    "pot": r"\bgốm\b|\bbình\b|\bmen\b|hiện vật|đồ sứ",
    "cup": r"trà sữa|\bly\b|sinh tố|nước ép|matcha|trân châu",
    "pouch": r"cà phê|hạt rang|\bgói\b|trà khô",
    "cloth": r"\bváy\b|\báo\b|\bquần\b|linen|\bvải\b|\bđầm\b|\blụa\b",
    "house": r"\bhẻm\b|phố cổ|căn nhà|ngôi nhà|nhà phố|homestay|căn hộ|bất động sản",
    "shelf": r"kệ hàng|tồn kho|hàng tồn|kiểm kho|kho hàng|tạp hóa",
    "papers": r"kế toán|hồ sơ|sổ sách|\bthuế\b|giấy tờ|pháp lý|\bluật\b|hợp đồng",
    "book": r"\bsách\b|khóa học|thư viện|lớp học|xuất bản|giáo trình",
    "phone": r"phần mềm|ứng dụng|\bapp\b",
}


def real(p: PipelineState) -> RealContent:
    return RealContent.model_validate(p.real_content or {})


def subject(p: PipelineState) -> str:
    """The thing named most often in the prompt and the list; twice at least."""
    text = f"{p.raw_prompt or ''} " + " ".join(f"{i.name} {i.note}" for i in real(p).items)
    score = {k: len(says(words, text)) for k, words in SUBJECTS.items()}
    best = max(score, key=lambda k: score[k])
    return best if score[best] >= 2 else ""


def made(p: PipelineState) -> str:
    """The object drawn in code this page shows. A shop shows it only when 3D was asked for and it sent no photo:
    its real goods come first."""
    from Cliene.agents import concept  # local: concept reads this module
    r = real(p)
    if concept.footwear(p) or len(r.items) < 2 or any(i.image for i in r.items) or any(a.get("kind") == "image" for a in p.attachments):
        return ""
    if p.domain is Domain.ECOMMERCE and not concept.asked_3d(p):
        return ""
    return subject(p)


COLOURS = [("#8fbba0", r"xanh ngọc|men ngọc"), ("#f4f1e8", r"hoa lam|vẽ lam"), ("#a8c8d8", r"xanh nhạt|xanh da trời"), ("#8a6244", r"nâu đất"),
           ("#5a3422", r"đường đen|hồng trà"), ("#f0a04b", r"\bđào\b|\bcam\b|xoài"), ("#9dbb6a", r"matcha|trà xanh|\bcốm\b"), ("#c89a6b", r"ô long|trà sữa"),
           ("#e58a94", r"\bdâu\b|\bhồng\b"), ("#a58bc4", r"khoai môn|\btím\b"), ("#3f251b", r"ca cao|socola"), ("#c98a2c", r"mật ong|\bvàng\b"),
           ("#7a4a2b", r"\bnâu\b"), ("#d9c3a0", r"\bbe\b|\bkem\b"), ("#f3efe6", r"\btrắng\b"), ("#2a2622", r"\bđen\b"), ("#b5342a", r"\bđỏ\b"),
           ("#8d9299", r"\bxám\b"), ("#5d8a45", r"xanh lá|xanh rêu"), ("#3f78b5", r"\bxanh\b")]
PLANETS = [("sao thủy", "#9a8f86", "rock"), ("sao kim", "#d9a95c", "gas"), ("trái đất", "#2f6fb5", "earth"), ("sao hỏa", "#c1552f", "rock"),
           ("sao mộc", "#c9a27a", "gas"), ("sao thổ", "#d8bf8a", "ring"), ("thiên vương", "#8fc6cf", "gas"), ("hải vương", "#3f62c4", "gas"), ("mặt trăng", "#a7a5a0", "rock")]
PALETTE = {"pot": ["#8fbba0", "#f4f1e8", "#7a4a2b", "#c4562f", "#3e5c74"], "pouch": ["#8c2f23", "#efe2cc", "#3f5a3c", "#241a16", "#c98a2c"],
           "cup": ["#c89a6b", "#f0a04b", "#9dbb6a", "#5a3422", "#e58a94"], "cloth": ["#f3efe6", "#d9c3a0", "#a8c8d8", "#8a6244", "#c98a7a"],
           "house": ["#d9b26a", "#8fb0a0", "#d98e6a", "#7b93b8", "#c98a9b"], "gig": ["#d0503a", "#3f6fd0", "#8a3fd0", "#22a39a", "#d0a03a"],
           "book": ["#2f5f8a", "#c1552f", "#3f6b52", "#d8a83c", "#7a4a6b"], "planet": ["#9a8f86", "#2f6fb5", "#c1552f", "#c9a27a", "#d8bf8a"]}
SHAPES = {"cup": [("pearls", r"trân châu"), ("fruit", r"\bmiếng\b|trái cây|hoa quả")],  # only what the entry says is in it
          "pot": [("jug", r"\bấm\b|men ngọc"), ("vase", r"\blam\b|\bbát\b|cổ cao"), ("jar", r"\bnâu\b|\bkhắc\b|\bhũ\b|\bchum\b"), ("free", r"tự do|đương đại|hiện đại")],
          "cloth": [("trousers", r"\bquần\b"), ("top", r"\báo\b"), ("dress", r"\bváy\b|\bđầm\b")],
          "gig": [("acoustic", r"mộc|acoustic|dân ca"), ("keys", r"piano|keyboard|phím"), ("drums", r"trống|post rock|\brock\b|metal"), ("electric", r"pop|điện|indie")]}
GROUND = {"planet": "space", "house": "road", "track": "road"}
DEFAULT_ACCENT = "#e4572e"


def accent(p: PipelineState) -> str:
    m = re.search(r"#[0-9a-fA-F]{6}\b", p.pillars.color or "")
    return str((p.brief or {}).get("accent") or (m.group(0) if m else DEFAULT_ACCENT)).lower()


def number(text: str) -> tuple[float, str, str] | None:
    """The first measure in an entry's note: "đường kính 139.820 km" -> (139820, "km", "đường kính")."""
    m = re.search(r"([^\d,.]*?)\s*(\d{1,3}(?:\.\d{3})+|\d+(?:,\d+)?)\s*(km|kg|cm|mm|m|tấn)\b", text or "")
    return (float(m.group(2).replace(".", "").replace(",", ".")), m.group(3), m.group(1).strip()) if m else None


def prop(p: PipelineState, what: str, items: list) -> list[dict]:
    """One object per entry: colour and shape from the entry's own words, else the next of the set."""
    own, sizes = accent(p), [n[0] if (n := number(i.note)) else 0 for i in items]
    free = list(PALETTE.get(what, []))
    out = []
    for n, i in enumerate(items):
        about = f"{i.name}, {i.note}"
        tint = next((c for c, words in COLOURS if what in ("pot", "pouch", "cup", "cloth") and says(words, about)), "")
        if not tint or tint in [o["tint"] for o in out]:
            tint = next((c for c in free if c not in [o["tint"] for o in out]), "") or tint or own
        shape = next((s for s, words in SHAPES.get(what, []) if says(words, about)), "")
        if what == "planet" and (star := next((x for x in PLANETS if says(x[0], i.name)), None)):
            tint, shape = star[1], star[2]
        if what == "gig" and shape == "acoustic":
            tint = "#c4854a"  # a wooden guitar is the colour of wood
        big = max(sizes) or 1
        out.append({"kind": "made", "what": what, "tint": tint, "accent": own if own != tint else DEFAULT_ACCENT, "at": n, "of": len(items),
                    "mark": i.name if len(i.name) <= 24 else " ".join(i.name.split()[:3]), "variant": shape, "size": round((sizes[n] / big) ** 0.5, 2) if sizes[n] else 0.5})
    return out


# ---------------------------------------------------------------- the main action

def cta(p: PipelineState) -> str:
    return str((p.brief or {}).get("primary_cta") or extract_cta(p.pillars.scope or "") or "")


def action(p: PipelineState) -> str:
    """shop | ticket | code | read | explore | lead"""
    said = cta(p)  # what the button says, not the kind of site: a drinks shop's promotion gives codes
    for kind, words in (("ticket", r"\bvé\b"), ("code", r"nhận mã|lấy mã|voucher"), ("read", r"\bđọc\b|nhận (?:tin|bài|số)\b"),
                        ("explore", r"\bbay\b|khám phá|\bchơi\b|\bxem\b"), ("shop", r"\bmua\b|đặt hàng")):
        if (p.domain is not Domain.ECOMMERCE or kind in ("ticket", "code", "read")) and says(words, said):
            return kind
    return "shop" if p.domain is Domain.ECOMMERCE else "lead"


def compares(p: PipelineState) -> bool:
    """The user asked to compare entries, and each has a measure to compare."""
    items = real(p).items
    return bool(says(r"so (?:sánh|kích thước|với)|để so", p.raw_prompt or "")) and len(items) >= 2 and all(number(i.note) for i in items)


def order(p: PipelineState, spec):
    """The form behind the button, when this is not a shop: what it asks, and words that do not speak of a shop."""
    r, kind, name = real(p), action(p), real(p).list_name
    if kind == "shop":
        return spec
    rows = [(i.name, i.price) for i in r.items]
    base = dict(kind="lead", item_label=name or "Mục", items=rows, item_required=True, qty=False, delivery=False, when="", time=False, party=False, sizes=[])
    if kind == "ticket":
        visit = any(says(r"mở cửa", t) for t in r.terms)
        base |= dict(kind="booking", item_label="Loại vé" if r.tickets else base["item_label"], items=[(t.name, t.price) for t in r.tickets] or rows, qty=True,
                     when="Ngày tham quan" if visit else "")
    elif kind == "code":
        base |= dict(kind="booking")
    elif kind == "read":  # a subscription: naming one article is optional
        base |= dict(item_required=False)
    elif kind == "explore" or p.domain is Domain.SAAS:  # nothing to choose: only how to reach them
        base |= dict(items=[], item_required=False)
    labels = {k: v.replace("Cửa hàng", spec.brand).replace("cửa hàng", spec.brand).replace("Mã đơn", "Mã yêu cầu").replace("Đơn đặt tại", "Gửi tới")
              .replace("nội dung đơn", "nội dung").replace("Đơn chưa", "Yêu cầu chưa").replace("trước khi làm", "với bạn") for k, v in spec.labels.items()}
    if spec.labels.get("at") == "lúc":
        labels["hint"] = f"{spec.brand} liên hệ lại với bạn qua thông tin này."
        labels["again"] = "Gửi thêm"
    return spec.model_copy(update={**base, "labels": labels})
