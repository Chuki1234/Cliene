"""Every Creative site is published in English, whatever language its owner chats in (Luke, 2026-12-31).

The pipeline underneath still reads and writes Vietnamese (the owner's words, the rules, the templates); the site's files are
turned into English where they are written, so no template, sample or form can be forgotten:

- `enable(p, deps)` (graph B8) gives the session's workspace a table of words: UI strings known in advance, then what this
  site has needed so far (`artifacts/english.json`).
- `Workspace.write` passes every .ts / .tsx through `render`: whole strings and JSX texts found in the table are replaced.
- `fill(ws)` (after a section is written) collects what is still Vietnamese in the app, asks the text model once, keeps only
  answers with the same placeholders, and writes the files again.

A page written by the atelier is written in English by its author; only its form and the pages around it pass through here.
Names of people, places and brands keep their accents. The conversation in the Studio stays in the owner's language, and a Clone
keeps its reference's language. `Deps.english` None (tests, no model) or CHROMASWARM_PAGE_LANG=vi = Vietnamese sites as before.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from collections import Counter
from pathlib import Path

from Cliene.agents.llm import LLMConfig, LLMError, OpenAICompatChat
from Cliene.state_machine.pipeline_state import BuildMode, PipelineState

log = logging.getLogger(__name__)
ACCENTS = "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
VIET = re.compile(f"[{ACCENTS}{ACCENTS.upper()}]")
# Vietnamese typed without a single accent ("Xem nhanh", "Giao trong ngay")
_PLAIN = re.compile(r"^(?=[A-Z])(?=.*\s).*\b(?:xem|nhanh|giao|theo|xong|trong|sang|cao|trang|mua|hai|khi)\b", re.IGNORECASE)
# Words that only running Vietnamese has: a name such as "Hồ Tây" has none of them
RUNNING = re.compile(r"(?<!\w)(?:của|và|không|được|những|một|với|để|này|các|khi|người|bạn|ngày|buổi|phút|đọc|đặt|mỗi|chọn|từ|đến|thứ|giờ)(?!\w)", re.IGNORECASE)
_PRICE = re.compile(r"\b(\d{1,3}(?:\.\d{3})+|\d+)\s?[₫đ](?!\w)")
PATHS = (("chinh-sach", "policies"), ("quan-ly-don", "manage-orders"), ("#dat-hang", "#order"))
WRITTEN = "components/atelier/"  # the atelier's own page: already English, and its author's words are final

# One token of generated code: a comment (skipped), "string", `template`, or the text of a JSX element with simple {values} in it.
_TOKEN = re.compile(r"""(?P<skip>/\*.*?\*/|(?m:^)\s*//[^\n]*|(?<=[;,{}(\s])//\s[^\n]*)|"(?P<s>(?:[^"\\\n]|\\.)*)"|`(?P<b>[^`]*)`"""
                    r"""|(?<=>)(?P<t>(?:[^<>{}"`]|\{[^{}<>"`]*\})+)(?=<)|(?<=[>}])(?P<u>[^<>{}"`]+)(?=[<{])""", re.DOTALL)
_HOLE = re.compile(r"\$?\{[^{}]*\}")
_NEST = re.compile(r'\$\{[^{}]*"[^{}]*\}')

SYSTEM = """You are a native English copywriter localising a small business's website. Each numbered text is Vietnamese text from that
site. Write what a good English site would say in that place: natural, specific, calm, about the same length, never word for word.
- Names of people, brands, streets and places stay as they are, with their accents (Hồ Tây, Cầu Đất, KEEP). Titles, dishes, services and
  products are put into English; a dish known abroad keeps its name (phở, bánh mì).
- The same term is always translated the same way. Buttons are short verbs. No hype, no exclamation marks, no em-dashes.
- Facts stay exact: never convert money or change a number. 185.000đ is 185,000₫; 5h30 is 5:30 AM, 19h is 7 PM, thứ Ba is Tuesday.
- Everything in {braces} or ${...} is code: copy it exactly, each once, where the sentence needs it. Keep \\n and leading or trailing punctuation.
- Never use the characters " ` < > in an answer. Use curly quotes.
- A text that is already English or only a name comes back unchanged.
JSON only: {"1": "...", "2": "..."} with every number."""


def money(text: str) -> str:
    text = _PRICE.sub(lambda m: m[1].replace(".", ",") + "₫", text)
    return re.sub(r"^(\s*)Từ (?=(?:US)?[$€£]?\s?\d)", r"\1From ", text)


def needs(text: str) -> bool:
    text = money(text)
    return bool(VIET.search(_HOLE.sub("", text)) or _PLAIN.search(text.strip()))


def _pieces(code: str):
    for m in _TOKEN.finditer(code):
        kind = next((k for k in "sbtu" if m.group(k) is not None), None)
        if kind and not (kind == "b" and _NEST.search(m[kind])):  # words inside ${a ? "x" : "y"}: left for the string pass
            yield m, kind


def left(code: str, words: dict[str, str]) -> list[str]:
    """Texts of this file that are still Vietnamese and not in the table."""
    out = [m[k].strip() for m, k in _pieces(code) if needs(m[k]) and m[k].strip() not in words]
    out += [s for m in _TOKEN.finditer(code) if m.group("b") and _NEST.search(m["b"]) for s in re.findall(r'"([^"\n]*)"', m["b"]) if needs(s) and s not in words]
    return list(dict.fromkeys(out))


def render(path: str, code: str, words: dict[str, str]) -> str:
    if not path.endswith((".ts", ".tsx")) or path.startswith(WRITTEN):
        return code

    def word(raw: str) -> str:
        t = raw.strip()
        return money(raw.replace(t, words[t], 1) if t and t in words else raw)

    out, at = [], 0
    for m in _TOKEN.finditer(code):
        kind = next((k for k in "sbtu" if m.group(k) is not None), None)
        if not kind:
            continue
        a, b = m.span(kind)
        text = m[kind]
        out += [code[at:a], re.sub(r'"([^"\n]*)"', lambda q: f'"{word(q[1])}"', text) if kind == "b" and _NEST.search(text) else word(text)]
        at = b
    code = "".join(out) + code[at:]
    for a, b in PATHS:
        code = code.replace(a, b)
    return (code.replace('<html lang="vi"', '<html lang="en"').replace('"lang": "vi"', '"lang": "en"').replace('"vi-VN"', '"en-US"'))


def place(path: str) -> str:
    return path.replace("app/chinh-sach/", "app/policies/").replace("app/quan-ly-don/", "app/manage-orders/")


def known() -> dict[str, str]:
    from Cliene.developer.i18n import UI_EN
    from Cliene.developer.order import EN, VI
    return {**UI_EN, **{VI[k]: EN[k] for k in VI if k in EN}}


class English:
    def __init__(self, chat):
        self.chat = chat

    def __call__(self, texts: list[str], keep: str = "") -> dict[str, str]:
        """text -> English, for the ones the model answered well."""
        out: dict[str, str] = {}
        for _ in range(2):
            todo = [t for t in texts if t not in out]
            for i in range(0, len(todo), 40):
                part = todo[i:i + 40]
                try:
                    said = self.chat.complete_json(SYSTEM.replace("KEEP", keep or "the brand"), "\n".join(f"{n}. {t}" for n, t in enumerate(part, 1)), max_tokens=6000)
                except LLMError as e:
                    log.warning("english: %s", e)
                    continue
                for n, t in enumerate(part, 1):
                    if (v := said.get(str(n))) and isinstance(v, str) and sound(t, v):
                        out[t] = v.strip()
        return out


def sound(vi: str, en: str) -> bool:
    """Safe to put back into the code, and no longer running Vietnamese."""
    return (not re.search(r'["`<>]', en) and Counter(_HOLE.findall(vi)) == Counter(_HOLE.findall(en)) and "\n" not in en.strip()
            and not re.search(r"[{}]", _HOLE.sub("", en)) and vi.count("\\n") == en.count("\\n") and not RUNNING.search(en) and len(en) < 3 * len(vi) + 40)


def build_english(env: dict[str, str] | None = None) -> English | None:
    cfg = LLMConfig.from_env(env)
    if cfg is None or os.environ.get("CHROMASWARM_PAGE_LANG", "en") == "vi":
        return None
    return English(OpenAICompatChat(cfg.for_role("text")))


# ------------------------------------------------------------------ in the pipeline

def on(p: PipelineState, deps) -> bool:
    return p.mode is BuildMode.CREATIVE and getattr(deps, "english", None) is not None


def enable(p: PipelineState, deps) -> None:
    """B8: from here on this session's files are written in English."""
    if not on(p, deps) or not hasattr(deps.build, "_s"):
        return
    ws = deps.build._s(p.session_id).workspace
    if getattr(ws, "words", None) is None:
        kept = ws.root.parent / "artifacts" / "english.json"
        try:
            mine = json.loads(kept.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            mine = {}
        ws.words, ws.english, ws.brand = {**known(), **mine}, deps.english, str((p.brief or {}).get("brand") or "")


async def learn(ws, texts: list[str]) -> int:
    """Adds these texts to the table; how many could not be translated."""
    todo = [t for t in dict.fromkeys(x.strip() for x in texts) if t and t not in ws.words and needs(t)]
    if not todo:
        return 0
    got = await asyncio.to_thread(ws.english, todo, ws.brand)
    ws.words.update(got)
    kept: Path = ws.root.parent / "artifacts" / "english.json"
    kept.parent.mkdir(parents=True, exist_ok=True)
    base = known()
    kept.write_text(json.dumps({k: v for k, v in ws.words.items() if base.get(k) != v}, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(todo) - len(got)


async def names(ws, texts: list[str]) -> list[str]:
    """The same texts in English, as the form will show them (openOrder matches by name)."""
    if getattr(ws, "words", None) is None:
        return texts
    await learn(ws, texts)
    return [money(ws.words.get(t.strip(), t)) for t in texts]


async def fill(ws) -> list[str]:
    """Whatever is still Vietnamese in the app's own files is translated and written again. Returns what is left."""
    if getattr(ws, "words", None) is None:
        return []

    def files() -> list[tuple[Path, str, str]]:
        found = [f for d in ("app", "components", "content") for f in (ws.root / d).rglob("*.ts*")]
        rows = [(f, f.relative_to(ws.root).as_posix(), f.read_text(encoding="utf-8")) for f in found]
        return [r for r in rows if not r[1].startswith(WRITTEN)]

    rows = files()
    await learn(ws, [t for *_, code in rows for t in left(code, ws.words)])
    for f, path, code in rows:
        if (new := render(path, code, ws.words)) != code:
            f.write_text(new, encoding="utf-8")
    done = set(ws.words.values())
    return [t for *_, code in files() for t in left(code, ws.words) if t not in done]
