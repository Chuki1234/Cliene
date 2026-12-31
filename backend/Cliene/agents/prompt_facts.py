"""Facts and wishes read from the user's own words with exact patterns (Creative only, no model).

A complete prompt names its products, prices and sizes, what it must not look like, and extra parts. Before,
only the brand, the audience and the button were kept: prices had to be typed again in the B4 form, "tránh khung
và thẻ" was ignored, and "thêm phần hỏi đáp" in the feedback changed nothing. Everything here is literal: a line
that cannot be read is left out, never guessed.

- `items(text)`: "Phố Nắng 02, 790.000đ, trắng kem, nhẹ." -> name, price, note;
- `sizes(text)`: "size 36 đến 43", "size S, M, L";
- `avoid(text)`: the sentences that say what the page must not have;
- `opening_word(text)`: the words the user wants large on the first screen;
- `section_wishes(texts)`: parts to add or drop, the latest word wins;
- `merge(real, facts)`: the B4 form wins, field by field; what it left empty keeps the prompt's facts.
"""

from __future__ import annotations

import re

from Cliene.agents.consultant import fold
from Cliene.developer.real_content import RealContent, RealItem

PRICE = re.compile(r"\d+(?:[.,]\d+)*\s*(?:(?:tr|triệu)\s*\d{1,3}(?!\d)|₫|đồng(?!\w)|đ(?!\w)|vnđ|vnd|k(?!\w)|nghìn|ngàn|triệu|tr(?!\w))"
                   r"(?:\s*/\s*[^\W\d]+)?", re.I)
# A price with one of these before it speaks of a range or a budget, not of one product.
NOT_A_NAME = re.compile(r"^(?:gia|tu|den|khoang|tam|duoi|tren|chi|moi|tong|ngan sach|budget|phi|ship|giam|voi|la|va|hon|gan|tat ca)\b|"
                        r"\b(?:gia tu|gia|tu|khoang|tam|duoi|tren|chi|ngan sach|phi giao|phi ship|don tu|hoa don)$")
LEAD = re.compile(r"^\s*(?:\d+[.)]\s+)?(?:(?:sản phẩm|danh sách|các (?:mẫu|món|đôi|loại|dịch vụ)|bảng giá|menu|gồm(?: có)?|bán|có|là)\s*:?\s+)+", re.I)
SIZE_RANGE = re.compile(r"\b(?:size|cỡ)\s*(?:từ\s*)?(\d{2})\s*(?:đến|tới|-|–|~)\s*(\d{2})\b", re.I)
SIZE_LIST = re.compile(r"\b(?:size|cỡ)s?\s*:?\s*((?:(?:XXS|XS|XXL|XL|S|M|L|\d{2}(?:[.,]5)?)\s*(?:,|/|và|\s)\s*)+(?:XXS|XS|XXL|XL|S|M|L|\d{2}(?:[.,]5)?))(?!\w)")
AVOID = re.compile(r"^\s*(?:và\s+)?(?:tránh|đừng|không\s+(?:muốn|dùng|xếp|để|có|làm|cần|thích)|không\s+được)\b", re.I)
WORD = re.compile(r"(?:chữ|tiêu đề|headline|slogan|dòng chữ)[^\"“”.\n]{0,24}[\"“]([^\"“”\n]{2,24})[\"”]", re.I)

MAX_ITEMS = 8

# A price in another currency, on a list line of its own: "- MacBook Pro 14 inch, chip M6: từ $1,999" (one such line is enough)
FOREIGN = re.compile(r"^[ \t]*(?:[-•*]|\d+[.)])[ \t]*(?P<name>[^:|\n]{2,60}?)\s*[:|–]\s*(?P<from>(?:từ|from)\s+)?(?P<price>(?:US)?[$€£]\s?\d[\d.,]*\d|\d[\d.,]*\s?(?:USD|EUR|GBP|€|£))[ \t]*[.;]?[ \t]*$", re.I | re.M)


def foreign(text: str) -> list[RealItem]:
    return [RealItem(name=m["name"].strip(), price=("Từ " if m["from"] else "") + m["price"].strip()) for m in FOREIGN.finditer(text or "")][:MAX_ITEMS]


def sentences(text: str) -> list[str]:
    """Split at line ends, semicolons and full stops that end a sentence (never inside 790.000đ)."""
    return [s.strip(" .-•*\t") for s in re.split(r"[;\n]+|(?<!\s\d)\.(?=\s|$)", text or "") if s.strip(" .-•*\t")]


def _name(raw: str) -> str:
    raw = LEAD.sub("", raw).strip(" ,.:–-|()“”\"")
    raw = re.sub(r"\s+(?:giá|gia)$", "", raw, flags=re.I).strip(" ,:–-|")
    f = fold(raw)
    if not 2 <= len(raw) <= 44 or len(raw.split()) > 7 or NOT_A_NAME.search(f) or not re.search(r"[^\W\d]", raw):
        return ""
    return raw


ASK = re.compile(r"^(?:muon|can|nho|lam|cho|them|dung|co (?:3d|hieu ung|anh)|trang|web|giao dien|phong cach|style)\b")


def _note(rest: str) -> str:
    """What is said about the thing after its price, up to the first wish about the page ("muốn có 3D")."""
    kept = []
    for x in rest.strip(" ,.–-|:()").split(","):
        if ASK.match(fold(x).strip()):
            break
        kept.append(" ".join(x.split()))
    return ", ".join(x for x in kept if x)[:120]


def items(text: str) -> list[RealItem]:
    """Named things with a price each; one lone price is not a list."""
    quick = (text or "") == (text or "").lower()  # typed without a capital anywhere: names get theirs
    out: list[RealItem] = []
    for s in sentences(text):
        found = list(PRICE.finditer(s))
        if not found:
            continue
        start = 0
        for n, m in enumerate(found):
            before = s[start:m.start()]
            # "A 85k, B 90k": the name is what follows the last comma or colon before the price
            parts = [p for p in re.split(r"[,:]\s+", before.strip(" ,:–-|")) if p.strip()]
            name = _name(parts[-1]) if parts else ""
            end = found[n + 1].start() if n + 1 < len(found) else len(s)
            rest = s[m.end():end] if n + 1 == len(found) else ""
            if name and name.lower() not in {i.name.lower() for i in out}:
                note = _note(rest)
                name = " ".join(w[:1].upper() + w[1:] for w in re.sub(r"^c[oó]\s+(?=\S+\s)", "", name).split()) if quick else name[:1].upper() + name[1:]
                out.append(RealItem(name=name, price=" ".join(m.group(0).split()), note=note))
            start = m.end()
    return out[:MAX_ITEMS] if len(out) >= 2 else []


def sizes(text: str) -> list[str]:
    if m := SIZE_RANGE.search(text or ""):
        a, b = int(m.group(1)), int(m.group(2))
        if a < b <= a + 14:
            return [str(v) for v in range(a, b + 1)]
    if m := SIZE_LIST.search(text or ""):
        got = [x for x in re.split(r"[\s,/]+|và", m.group(1)) if x]
        return list(dict.fromkeys(got))[:12]
    return []


def avoid(text: str) -> list[str]:
    """What the page must not have, in the user's words ("Tránh nhiều khung và thẻ")."""
    return list(dict.fromkeys(s[:120] for s in sentences(text) if AVOID.match(s)))[:6]


def avoids_cards(rules: list[str]) -> bool:
    return any(re.search(r"\b(?:khung|the|card|luoi|o vuong|grid)\b", fold(r)) for r in rules)


def opening_word(text: str) -> str:
    m = WORD.search(text or "")
    return " ".join(m.group(1).split()) if m else ""


def facts(text: str) -> RealContent:
    from Cliene.agents.story_subject import listed  # local: that module reads this one
    name, entries, tickets, terms = listed(text)  # a list under its own heading, with or without prices
    return RealContent(items=foreign(text) or entries or items(text), sizes=sizes(text), avoid=avoid(text), list_name=name, tickets=tickets, terms=terms)


def merge(real: RealContent, known: dict | None) -> RealContent:
    """The form's answer over what the prompt already said: an empty field never erases a fact."""
    if not known:
        return real
    out = dict(known)
    for key, value in real.model_dump().items():
        if value and key == "avoid":
            out[key] = list(dict.fromkeys([*(known.get(key) or []), *value]))
        elif value:
            out[key] = value
    return RealContent.model_validate(out)


# ---------------------------------------------------------------- parts to add or drop, said in the chat

PARTS: dict[str, tuple[str, str]] = {  # planner.BRIEF_SECTIONS kind -> (words, name shown to the user)
    "testimonials": (r"danh gia|loi khach|review|cam nhan|testimonial", "đánh giá của khách"),
    "faq": (r"hoi dap|cau hoi|faq", "hỏi đáp"),
    "metrics": (r"so lieu|con so|thong so", "số liệu"),
    "categories": (r"danh muc", "danh mục"),
    "story": (r"cau chuyen|ve chung toi|gioi thieu shop|quy trinh", "câu chuyện"),
    "pricing": (r"bang gia", "bảng giá"),
    "quiz": (r"goi y|trac nghiem|quiz", "gợi ý chọn sản phẩm"),
    "usp": (r"cam ket|loi ich", "cam kết"),
}
ADD = r"(?:them|bo sung|can co|can them|muon co|chen)"
DROP = r"(?:bo|xoa|khong can|bot|go|loai)"
UNIT = r"(?:phan|muc|section|khoi|doan)"


def section_wishes(texts: list[str]) -> dict[str, bool]:
    """kind -> True (add) / False (drop). Only a clear verb next to the part's name counts."""
    out: dict[str, bool] = {}
    for text in texts:
        t = fold(text or "")
        for kind, (words, _) in PARTS.items():
            verbs = [(m.start(), m.group(1) is not None) for m in re.finditer(
                rf"\b(?:({ADD})|{DROP})\s+(?:\w+\s+){{0,2}}?(?:{UNIT}\s+)?(?:\w+\s+){{0,1}}?(?:{words})\b", t)]
            if verbs:
                out[kind] = verbs[-1][1]
    return out


def said(state) -> list[str]:
    """Everything the user wrote that shapes the page, oldest first."""
    return [state.raw_prompt or "", *state.said, *state.plan_feedback]
