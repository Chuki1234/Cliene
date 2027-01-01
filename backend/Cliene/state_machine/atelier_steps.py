"""The atelier in the pipeline (Creative only, Deps.atelier): how a page written for one brief goes through B5-B12.

B5  the ideas are invented (developer/atelier.py), compared with the pages made before, and the user picks one;
B9  photos for that idea, the page's code, then "look and correct": type check, console, screenshots at 1440 and 390,
    and the writer edits its own code by what it sees;
B11 Master QA (its accessibility and behaviour rules; the rules that describe Cliene's own templates do not apply) and
    the critic; failures go back to B9 as edits, never as a style patch around them;
B12 what the user writes in the chat is an edit of the page as it stands. "quay lại bản trước" undoes the last one.

A page made from the owner's 3D files, or a shoe shop's, keeps the story scene (developer/story_stage.py), which Luke approved.
Everything kept lives in `PipelineState.atelier`. When the model cannot deliver, the ordinary build takes over and says so.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
import os
import re
from dataclasses import replace
from pathlib import Path

from Cliene.agents import concept as _concept
from Cliene.agents.consultant import Option, Question, asks_to_pick, fold
from Cliene.agents.llm import LLMConfig, LLMError, OpenAICompatChat
from Cliene.developer import atelier as A
from Cliene.developer import english
from Cliene.developer.nextjs import WorkspaceFile, routes_file
from Cliene.developer.order import order_file
from Cliene.developer.site import SiteInfo, site_file
from Cliene.engines.color import parse_css_color, wcag_contrast
from Cliene.state_machine.pipeline_state import BuildMode, PipelineState, Step

log = logging.getLogger(__name__)
DEFAULT_MODEL = "anthropic/claude-sonnet-5.6"
RETRY_S = 15    # wait before asking again after a dropped connection
LOOKS = 2       # rounds of looking at its own page before QA
MAX_COST = float(os.environ.get("CHROMASWARM_ATELIER_MAX_COST", "2.5"))  # USD for one build or one refinement
TARGET = 8.0
# Rules that hold Cliene's own templates to DESIGN.md's type and colour scale. This page carries its own system, written for
# it; contrast, focus, hover, targets, overlaps, overflow, dead links, stock phrases and the rest still apply.
WAIVED = {"font", "design-md-display-font", "font-weights", "skill-type-scale", "skill-radius-scale", "accent-area", "slop-7-cta",
          "slop-3-centered", "row-misaligned"}


class Atelier:
    def __init__(self, chat, root: Path | None = None):
        self.chat, self.root = chat, root


def build_atelier(root: Path) -> Atelier | None:
    cfg = LLMConfig.from_env()
    model = os.environ.get("CHROMASWARM_LLM_MODEL_ATELIER", DEFAULT_MODEL).strip()
    if cfg is None or not model or model == "0":
        return None
    return Atelier(OpenAICompatChat(replace(cfg, model=model, timeout=900)), root)


# ------------------------------------------------------------------ where it applies

def applies(p: PipelineState) -> bool:
    from Cliene.developer.story_stage import own_models
    first = not p.page_routes or p.page_routes.get(p.selected_page or "") == "/"
    return (p.mode is BuildMode.CREATIVE and first and p.selected_page in ("landing", "home")
            and not _concept.footwear(p) and not own_models(p))


def on(p: PipelineState) -> bool:
    return bool(p.atelier) and p.atelier.get("status") == "set" and applies(p)


def sections(p: PipelineState) -> list | None:
    """The page's parts for PLAN.md: the written page's own once it exists, the idea's journey before."""
    if not on(p):
        return None
    from Cliene.agents.planner import Section
    idea = p.atelier["idea"]
    if ids := p.atelier.get("sections"):
        return [Section(id=i, name=i, structure="atelier", content="") for i in ids]
    parts = [("man-hinh-dau", "Màn hình đầu", idea["first_screen"])] + [(f"phan-{n}", f"Phần {n}", str(t)) for n, t in enumerate(idea["journey"], 2)]
    return [Section(id=i, name=n, structure="atelier", content=t) for i, n, t in parts]


# ------------------------------------------------------------------ the brief, the pages made before

def brief(p: PipelineState) -> str:
    said = [p.raw_prompt or "", *[t for t in p.said if t not in (p.raw_prompt or "")], *p.plan_feedback]
    pil = p.pillars
    chosen = "; ".join(f"{k}: {v}" for k, v in (("style", pil.theme), ("colour", pil.color), ("density", pil.margins), ("audience and main action", pil.scope)) if v)
    real = {k: v for k, v in (p.real_content or {}).items() if v}
    return "\n".join(x for x in said if x) + (f"\n\nChosen in the questions: {chosen}" if chosen else "") + (
        f"\nFrom the owner's form: {json.dumps(real, ensure_ascii=False)}" if real else "")


def earlier(root: Path, but: str = "") -> list[tuple[tuple, str]]:
    """Form marks of the pages kept on disk (creative_history), newest first."""
    out = []
    for f in sorted(root.glob("*/session.json"), key=lambda x: -x.stat().st_mtime)[:60]:
        if f.parent.name == but:
            continue
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            a = json.loads(f.read_text(encoding="utf-8"))["state"].get("atelier") or {}
            if a.get("idea"):
                out.append((A.Idea(a["idea"]).print, a["idea"]["name"]))
    return out[:20]


# ------------------------------------------------------------------ B5: the idea

QUESTION = ("Trang này nên là gì? Mỗi ý dưới đây là một trang khác hẳn về bố cục và cách dùng, nghĩ ra từ chính nội dung của bạn. "
            "Bạn chọn một ý, hoặc viết ý của bạn.")


async def idea(p: PipelineState, deps, ask, note: str | None) -> dict | None:
    """First thing in B5. None = go on. Ideas are saved by returning before the question is asked."""
    maker = getattr(deps, "atelier", None)
    if maker is None or not applies(p):
        return None
    a = p.atelier or {}
    if a.get("status") in ("set", "plain"):
        return None
    if not a:
        try:
            _, ideas, cost = await asyncio.to_thread(A.invent, maker.chat, brief(p), earlier(deps.artifacts_root, p.session_id))
        except (LLMError, ValueError, TypeError, AttributeError) as e:
            log.warning("no atelier idea (%s): ordinary build", e)
            p.atelier = {"status": "plain"}
            return {"pipeline": p, "notice": "Chưa nghĩ được ý tưởng riêng cho trang (model không trả lời dùng được). Mình dựng theo bộ mẫu."}
        used = [m for m, _ in earlier(deps.artifacts_root, p.session_id)]
        ideas.sort(key=lambda i: any(A.too_close(i.print, m) for m in used))  # stable: fresh forms first
        p.atelier = {"status": "offered", "options": [i.data for i in ideas], "cost": cost}
        return {"pipeline": p, "notice": note}
    options = [Option(value=f"idea-{n}", label=o["name"], hint=o["first_screen"]) for n, o in enumerate(a["options"])]
    answer = ask(Question(step="B5", kind="choice", key="concept", options=options, recommended="idea-0", allow_free_text=True, note=note, text=QUESTION).model_dump())
    answer = str(answer.get("value") if isinstance(answer, dict) else answer or "").strip()
    n = next((n for n, o in enumerate(a["options"]) if answer == f"idea-{n}" or fold(answer) == fold(o["name"])), 0 if asks_to_pick(answer) else None)
    if n is None:
        if len(answer.split()) < 3:
            return {"pipeline": p, "notice": "Bạn chọn một ý trong danh sách, hoặc tả ý của bạn trong một câu nhé."}
        p.said.append(answer)
        p.atelier = None  # new ideas, from the user's own
        return {"pipeline": p, "notice": "Mình nghĩ lại các ý theo lời bạn vừa viết."}
    p.atelier = {**a, "status": "set", "idea": a["options"][n]}
    p.concept, p.creative_direction = {"status": "plain"}, None
    return {"pipeline": p, "notice": f"Ý tưởng của trang: “{a['options'][n]['name']}”. {a['options'][n]['why_only_here']}"}


def idea_doc(p: PipelineState) -> str:
    """The idea as the head of DESIGN.md: this page's own type, colour and behaviour."""
    if not on(p):
        return ""
    i = p.atelier["idea"]
    t, c = i.get("type") or {}, i.get("colour") or {}
    return "\n".join([f"# Ý tưởng: {i['name']}", "", f"Trang này cư xử như {i.get('thing', '')}. {i.get('why_only_here', '')}", "",
                      f"**Màn hình đầu.** {i['first_screen']}", "", *[f"{n}. {x}" for n, x in enumerate(i["journey"], 1)], "",
                      f"**Tương tác chính.** {i['interaction']}", "", f"**Cách đi lại.** {i.get('navigation', '')}", "",
                      f"**Chữ.** {t.get('display')} và {t.get('text')}. {t.get('use', '')}", "",
                      f"**Màu.** Nền {c.get('ground')}, chữ {c.get('ink')}, nhấn {c.get('accent')}. {c.get('why', '')}", "",
                      f"**Chuyển động.** {i.get('motion', '')}", "", f"**Điện thoại.** {i.get('phone', '')}", "",
                      "Phần dưới là hệ token dùng cho form đặt hàng và các trang phụ.", "", "---", "", ""])


# ------------------------------------------------------------------ photos for the idea

PICK = """You are the photo editor of an award-winning studio. Each numbered photo is a candidate for the search phrase beside it,
or for whichever phrase it truly fits when marked “any”.
Pick at most one per phrase: it must show that thing, be sharp, well lit and well composed, with no text, logo, watermark, frame or collage,
and look like it belongs in the same series as the others. Leave a phrase out when none is good enough: no photo beats a weak one.
JSON only: {"picks": {"<phrase>": {"n": <photo number>, "shows": "<Vietnamese, what is in the picture, under 12 words>"}}}"""


def find_photos(bot, phrases: list[str], curated: list[str] = ()) -> list[dict]:
    """`curated`: the trade's own free photos (developer/photos.py), candidates for any phrase, also when the search is refused."""
    shown = []
    for q in phrases[:6]:
        shown += [(q, c, img) for c, img in bot.fetch(bot.search([q])[:5])]
    shown += [("any", c, img) for c, img in bot.fetch([{"url": u, "thumb": u + "&w=400", "creator": "", "license": "Unsplash License", "needs_credit": False} for u in curated])]
    if not shown:
        return []
    listing = "\n".join(f"{n}. “{q}”" for n, (q, _, _) in enumerate(shown, 1))
    picks = bot.vision.complete_json(PICK, "Phrases: " + "; ".join(phrases[:6]) + "\n" + listing, images=[i for *_, i in shown], max_tokens=700).get("picks") or {}
    out = []
    for q, v in picks.items():
        n = int(v.get("n") or 0) - 1 if isinstance(v, dict) else -1
        if 0 <= n < len(shown) and shown[n][0] in (q, "any") and shown[n][1]["url"] not in {x["url"] for x in out}:
            c = shown[n][1]
            credit = f" · footer must credit: {c.get('creator')}, {c.get('license')}" if c.get("needs_credit") else ""
            out.append({"url": c["url"], "alt": str(v.get("shows") or q)[:90] + credit})
    return out


# ------------------------------------------------------------------ files and looking

def _hex(v, fallback: str) -> str:
    return v if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else fallback


def _contrast(a: str, b: str) -> float:
    return wcag_contrast(parse_css_color(a)[0], parse_css_color(b)[0])


def tokens(idea: dict) -> str:
    """The form, the policy page and the 404 page sit outside the written page: they take its colours and type."""
    c, t = idea.get("colour") or {}, idea.get("type") or {}
    ground, ink, accent = _hex(c.get("ground"), "#ffffff"), _hex(c.get("ink"), "#111111"), _hex(c.get("accent"), "#111111")
    on_accent = max(("#ffffff", "#111111"), key=lambda x: _contrast(x, accent))
    ok = _contrast(ink, ground) >= 7
    readable = accent if _contrast(accent, ground) >= 4.5 else ink
    names = [re.sub(r"[^A-Za-z0-9 ]", "", str(t.get(k) or "")) for k in ("display", "text")]
    rules = [f"--accent: {accent}", f"--accent-hover: color-mix(in oklab, {accent} 88%, #000)", f"--accent-fg: {on_accent}", f"--accent-ink: {readable}"]
    if ok:
        rules += [f"--bg-primary: {ground}", f"--bg-surface: color-mix(in oklab, {ground} 95%, {ink})", f"--bg-elevated: {ground}", f"--text-primary: {ink}",
                  f"--text-secondary: color-mix(in oklab, {ink} 82%, {ground})", f"--text-muted: color-mix(in oklab, {ink} 72%, {ground})",
                  f"--border-subtle: color-mix(in oklab, {ink} 16%, {ground})", f"--border-strong: color-mix(in oklab, {ink} 58%, {ground})"]
    rules += [f"--font-{k}: '{n}', {'serif' if k == 'heading' else 'system-ui, sans-serif'}" for k, n in zip(("heading", "body"), names, strict=True) if n]
    return ":root {\n  " + ";\n  ".join(rules) + ";\n}\n"


_FONTS = re.compile(r"""@import\s+(?:url\()?\s*['"]?(https://fonts\.googleapis\.com/[^'")\s]+)['"]?\s*\)?[^;]*;""")


def app_files(files: dict[str, str]) -> list[WorkspaceFile]:
    """The written files and the route that shows them. The fonts become <link>s: an @import inside a component's stylesheet
    ends up in the middle of the bundled CSS, where browsers ignore it."""
    fonts = [u.replace("&amp;", "&") for u in _FONTS.findall(files[A.CSS])]
    links = "".join(f"\n      <link rel=\"stylesheet\" href={json.dumps(u)} precedence=\"default\" />" for u in fonts)
    page = ('import Page from "@/components/atelier/Page";\n\nexport default function Home() {\n  return (\n    <>' + links +
            "\n      <Page />\n    </>\n  );\n}\n")
    return [WorkspaceFile(path=A.TSX, content=files[A.TSX]), WorkspaceFile(path=A.CSS, content=_FONTS.sub("", files[A.CSS])),
            WorkspaceFile(path="app/page.tsx", content=page)]


def put(build, p: PipelineState, copy, route: str) -> None:
    ws = build._s(p.session_id).workspace
    files = [*app_files(p.atelier["files"]), WorkspaceFile(path="app/match.css", content=tokens(p.atelier["idea"]))]
    files += [WorkspaceFile(path=f"components/atelier/{name}.ts", content=(A.ASSETS / f"{name}.ts").read_text(encoding="utf-8"))
              for name, _ in A.models(brief(p)) if f"./{name}" in p.atelier["files"][A.TSX]]
    if copy.order:
        files += [order_file(copy.order), routes_file(copy.routes)]
    if copy.site:
        files.append(site_file(SiteInfo(**copy.site)))
    for f in files:
        ws.write(Step.B9_DEVELOP, f)


FORM_JS = r"""() => { const out = [];  // the first screen as 12 x 8 kinds: what leads where, whatever the subject and colours
  for (let r = 0; r < 8; r++) for (let c = 0; c < 12; c++) {
    const e = document.elementFromPoint((c + .5) * innerWidth / 12, (r + .5) * innerHeight / 8); let k = ".";
    if (e) { if (e.closest("img,video,picture")) k = "i"; else if (e.closest("svg,canvas")) k = "d"; else if (e.closest("button,a,input")) k = "b";
      else if ([...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) k = parseFloat(getComputedStyle(e).fontSize) > 40 ? "T" : "t"; }
    out.push(k); } return out.join(""); }"""


FONTS_JS = r"""() => { const names = [...document.querySelectorAll('link[href*="fonts.googleapis.com/css2"]')].flatMap(l => new URL(l.href).searchParams.getAll("family"));
  const have = new Set([...document.fonts].map(f => f.family.replace(/["']/g, "")));
  return names.map(n => n.split(":")[0]).filter(n => !have.has(n)); }"""


# A drawing whose box fell to nothing: the page "works", and its main picture is not there.
FLAT_JS = r"""() => [...document.querySelectorAll('main canvas')].filter(c => c.checkVisibility()).map(c => [c, c.getBoundingClientRect()])
  .filter(([, r]) => r.width < 40 || r.height < 40)
  .map(([c, r]) => `${c.parentElement.className || 'canvas'} inside ${c.parentElement.parentElement?.className || 'main'} (${Math.round(r.width)}x${Math.round(r.height)}px)`)"""


async def look(build, session: str) -> dict:
    """Type check, console errors, screenshots screen by screen, sideways scroll, the words shown, the first screen's form."""
    s = build._s(session)
    out: dict = {"problems": [], "shots": [], "text": "", "form": "", "sections": []}
    proc = await asyncio.create_subprocess_exec("npx", "--no-install", "tsc", "--noEmit", "--pretty", "false", cwd=s.workspace.root,
                                                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    said = (await proc.communicate())[0].decode(errors="replace")
    out["problems"] += [f"TypeScript: {x[:240]}" for x in said.splitlines() if x.startswith("components/atelier/")][:8]
    url = s.base_url.rstrip("/") + (s.route if s.route != "/" else "")
    browser = await build._checker(s)
    for w, h, most in ((1440, 900, 8), (390, 844, 6)):
        ctx = await browser.new_context(viewport={"width": w, "height": h}, has_touch=w < 500)
        page = await ctx.new_page()
        errors: list[str] = []
        page.on("console", lambda m, e=errors: e.append(m.text[:400]) if m.type == "error" else None)
        page.on("pageerror", lambda x, e=errors: e.append(str(x)[:400]))
        try:
            await page.goto(url, wait_until="load", timeout=90000)
            await page.wait_for_timeout(2200)
            if w > 500:
                out["form"] = await page.evaluate(FORM_JS)
                out["problems"] += [f"the font {x} did not load: wrong name, axis order or range in the Google Fonts address (use plain wght@400;700)"
                                    for x in await page.evaluate(FONTS_JS)]
                out["text"] = await page.evaluate("() => document.querySelector('main')?.innerText || ''")
                out["sections"] = await page.evaluate("() => [...document.querySelectorAll('main > [data-swarm-section]')].map(e => e.dataset.swarmSection)")
            out["problems"] += [f"a 3D drawing is invisible at {w}px, its box has no size: {x}; give its parents a real height" for x in await page.evaluate(FLAT_JS)][:3]
            wide = await page.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            if wide > 1:
                out["problems"].append(f"the page scrolls sideways by {wide}px at {w}px")
            total = await page.evaluate("() => document.documentElement.scrollHeight")
            n = min(most, max(1, -(-total // h)))
            for i in range(n):
                await page.evaluate("(y) => scrollTo({ top: y, behavior: 'instant' })", (total - h) * i / max(1, n - 1))
                await page.wait_for_timeout(650)
                out["shots"].append("data:image/jpeg;base64," + base64.b64encode(await page.screenshot(type="jpeg", quality=62)).decode())
        except Exception as e:  # noqa: BLE001
            errors.append(f"the page did not open: {str(e)[:200]}")
        finally:
            await ctx.close()
        out["problems"] += [f"console at {w}px: {x}" for x in dict.fromkeys(errors)][:4]
    if not out["problems"] and len(out["sections"]) < 3:
        out["problems"].append("fewer than 3 data-swarm-section parts are direct children of main")
    return out


def same_form(a: str, b: str) -> float:
    """Share of the first screen where two pages put the same kind of thing (cells empty in both do not count)."""
    used = [(x, y) for x, y in zip(a, b, strict=False) if x != "." or y != "."]
    return sum(x == y for x, y in used) / len(used) if used else 0.0


def looks_like(root: Path, p: PipelineState, form: str) -> str:
    for f in root.glob("*/session.json"):
        if f.parent.name != p.session_id:
            with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
                a = json.loads(f.read_text(encoding="utf-8"))["state"].get("atelier") or {}
                if a.get("form") and same_form(form, a["form"]) >= 0.72:
                    return a["idea"]["name"]
    return ""


# ------------------------------------------------------------------ B9: write, look, correct

def _plain(p: PipelineState, why: str) -> dict:
    p.atelier = {"status": "plain", "why": why, "cost": (p.atelier or {}).get("cost", 0)}
    p.sections_planned, p.sections_done, p.sections_checked, p.preview_url = [], [], [], None
    p.step = Step.B8_DESIGN
    return {"pipeline": p, "notice": f"B9 · Chưa viết được trang riêng ({why}). Mình dựng tiếp theo bộ mẫu."}


async def build(p: PipelineState, deps, context) -> dict:
    """One graph pass per move, so the Studio shows each: write, then every look and correction."""
    from Cliene.developer.content import build_copy
    from Cliene.developer.photos import stock_photos
    a, rt, chat = p.atelier, deps.build, deps.atelier.chat
    project, spec, _ = context(p)
    route, copy = p.page_routes.get(p.selected_page or "", "/"), build_copy(p)
    if "photos" not in a:
        own = [u for u in copy.images if u.startswith(("/images/", "/media/"))]
        photos = [{"url": u, "alt": "ảnh của chủ trang"} for u in own]
        if not photos and deps.photo_bot and a["idea"].get("images"):
            with contextlib.suppress(Exception):
                photos = await asyncio.to_thread(find_photos, deps.photo_bot, [x for x in a["idea"]["images"] if isinstance(x, str)], stock_photos(brief(p), p.domain))
        a["photos"] = photos
        return {"pipeline": p, "notice": f"B9 · Ảnh cho ý tưởng “{a['idea']['name']}”: " + (f"{len(photos)} ảnh." if photos else "không có ảnh đủ tốt, trang dùng chữ và hình vẽ.")}
    if not p.preview_url:
        p.preview_url = await rt.start_app(p.session_id, project, spec, route, [x["url"] for x in a["photos"]])
        a["spent"], a["round"] = 0.0, LOOKS if a.get("files") else 0  # a refinement: what was asked, then only what broke
    urls = [x["url"] for x in a["photos"]]
    form, action, routes = [i.name for i in copy.items] if _concept.names(p) else [], label(p, copy.cta), None
    if english.on(p, deps):
        ws = rt._s(p.session_id).workspace
        *form, action = await english.names(ws, [*form, action])
        routes = {"privacy policy": "/policies"}
    block = A.brief_block(brief(p), A.Idea(a["idea"]), form, a["photos"], routes, action, "English" if english.on(p, deps) else "Vietnamese")

    def paid(page: A.Page) -> None:
        a["spent"] = round(a.get("spent", 0) + page.cost, 4)
        a["cost"] = round(a.get("cost", 0) + page.cost, 4)

    if not a.get("files"):
        page = None
        for _ in range(2):
            try:
                page = await asyncio.to_thread(A.write, chat, block, urls)
            except LLMError as e:
                return _plain(p, str(e)[:120])
            paid(page)
            if not page.notes:
                break
        if page.notes and not (page.files.get(A.TSX) and page.files.get(A.CSS)):
            return _plain(p, page.notes[0][:120])
        a["files"], a["code_notes"] = page.files, page.notes
        if not page.notes:
            put(rt, p, copy, route)
        return {"pipeline": p, "notice": f"B9 · Đã viết trang “{a['idea']['name']}” ({sum(map(len, page.files.values())) // 1000} nghìn ký tự mã). Tiếp theo: chụp lại và tự xem."}

    unsafe = A.check(a["files"], urls)
    seen = {"problems": [], "shots": [], "text": "", "form": "", "sections": []}
    if not unsafe:  # code that breaks the rules is never run, only sent back
        put(rt, p, copy, route)
        if english.on(p, deps):
            await english.fill(rt._s(p.session_id).workspace)
        await asyncio.sleep(1.5)
        seen = await look(rt, p.session_id)
        if english.on(p, deps):
            seen["problems"] += [f"“{x.strip()[:70]}” is Vietnamese: the page is in English" for x in seen["text"].splitlines() if english.RUNNING.search(x)][:8]
    problems = unsafe + seen["problems"]
    if not problems:
        a["good"] = dict(a["files"])  # the last version that runs clean
        a["form"], a["sections"] = seen["form"], seen["sections"]
    problems += [f"“{x}” is not in the client's brief: remove it or write what the brief says" for x in A.invented(seen["text"], block)[:6]]
    if seen["form"] and a["round"] == 0 and (twin := looks_like(deps.artifacts_root, p, seen["form"])):
        problems.append(f"the first screen has the same skeleton as an earlier page (“{twin}”): recompose it, other weights in other places")
    todo, said = a.get("todo") or [], a.get("said") or ""
    more = bool(problems or todo or said) or a["round"] < LOOKS
    hard_stop = a["round"] >= LOOKS + 3 or a["spent"] >= MAX_COST
    if not more or hard_stop and not said:
        if not a.get("good"):
            return _plain(p, problems[0][:120] if problems else "trang không chạy được")
        if a["good"] != a["files"]:
            a["files"] = dict(a["good"])
            put(rt, p, copy, route)
            await asyncio.sleep(1.5)
        a["todo"], a["said"] = [], ""
        p.sections_planned, p.sections_done, p.sections_checked = (list(a["sections"]) for _ in range(3))
        p.advance()
        return {"pipeline": p, "notice": f"B9 · Trang chạy sạch sau {a['round']} lần tự xem và sửa ({len(a['sections'])} phần)."}
    try:
        try:
            page = await asyncio.to_thread(A.revise, chat, block, a["files"], said, problems + todo, a.get("critic") or [], seen["shots"], urls)
        except LLMError as e:
            if not re.search(r"connection|timeout", str(e), re.I):
                raise
            await asyncio.sleep(RETRY_S)  # the line dropped: what the client asked for is not lost with it
            page = await asyncio.to_thread(A.revise, chat, block, a["files"], said, problems + todo, a.get("critic") or [], seen["shots"], urls)
    except LLMError as e:
        if a.get("good"):
            a["round"], a["todo"], a["said"] = LOOKS + 3, [], ""
            return {"pipeline": p, "notice": f"B9 · Không sửa thêm được ({str(e)[:100]}), giữ bản chạy tốt gần nhất."}
        return _plain(p, str(e)[:120])
    paid(page)
    a["round"] += 1
    a["critic"], a["todo"], a["said"] = [], [], ""
    changed = page.files != a["files"]
    a["files"] = page.files
    what = f"theo góp ý “{said[:80]}”" if said else f"{len(problems + todo)} điểm đo được và những gì nhìn thấy" if problems or todo else "bố cục theo ảnh chụp"
    return {"pipeline": p, "notice": f"B9 · Tự xem lần {a['round']}: " + (f"sửa {what}." if changed else "không có gì cần sửa thêm.")}


# ------------------------------------------------------------------ B11

def judge(report):
    """Master QA for a page with its own design system: the template rules (WAIVED) do not apply."""
    tests = [t.model_copy(update={"failures": [f for f in t.failures if f.rule not in WAIVED]}) for t in report.tests]
    return report.model_copy(update={"tests": tests})


async def master(p: PipelineState, deps, spec, write_artifact) -> dict:
    from Cliene.qa.critic import render_markdown
    a = p.atelier
    report = judge(await deps.build.master_qa(p.session_id, spec, creative=True))
    p.qa_summary = report.summary()
    p.qa_failures = [f"[Bài {f.test}] {f.detail}" + (f" ({f.viewport}px)" if f.viewport else "") for f in report.failures]
    best = a.get("best")
    if best is None or len(report.failures) <= best["failures"]:
        a["best"] = best = {"files": dict(a["files"]), "failures": len(report.failures), "list": p.qa_failures, "summary": p.qa_summary, "sections": a["sections"]}
    if not report.passed:
        graded = a.get("graded")
        if not graded and len(p.heal_history) < 2 and a["spent"] < MAX_COST:
            a["todo"] = [f"{f.selector}{f' at {f.viewport}px' if f.viewport else ''}: {f.detail}" for f in report.failures][:30]
            a["round"] = LOOKS  # only the listed points now
            p.record_qa_failure(p.qa_failures)
            return {"pipeline": p, "notice": f"B11 · Còn {len(report.failures)} lỗi, sửa thẳng trong mã trang rồi kiểm tra lại (vòng {len(p.heal_history)})."}
        if graded:  # a change after grading broke something: the graded page passed everything
            await _restore(p, deps, graded["files"], graded["sections"])
            p.design_score, p.design_critique = graded["score"], graded["critique"]
            p.qa_passed, p.qa_failures, p.qa_summary = True, [], graded["summary"]
            p.advance()
            return {"pipeline": p, "notice": f"B11 · Bản sửa sau làm hỏng kiểm tra, giữ bản đã đạt (thẩm mỹ {p.design_score:.1f}/10)."}
        if best["files"] != a["files"]:
            await _restore(p, deps, best["files"], best["sections"])
            p.qa_failures, p.qa_summary = best["list"], best["summary"]
        p.escalate_qa(p.qa_failures)
        p.advance()
        return {"pipeline": p, "notice": f"B11 · Đã tự sửa {len(p.heal_history) - 1} vòng, còn {len(p.qa_failures)} lỗi. Chuyển cho bạn quyết định."}
    p.qa_passed = True
    notice = "B11 · Master Cursor: cả 4 bài kiểm tra đều đạt."
    c = await deps.build.critique(p.session_id, brief(p)[:1500]) if getattr(deps.build, "critique", None) else None
    if c:
        p.design_score, p.design_critique = c.overall, [f"{i.where}: {i.problem} → {i.fix}" for i in c.issues]
        write_artifact(p, "CRITIQUE.md", render_markdown(c))
        notice += f" Chấm thẩm mỹ: {c.overall:.1f}/10."
        graded = a.get("graded")
        if graded and graded["score"] > c.overall:
            await _restore(p, deps, graded["files"], graded["sections"])
            p.design_score, p.design_critique, notice = graded["score"], graded["critique"], notice + f" Bản trước tốt hơn ({graded['score']:.1f}), giữ bản trước."
        elif not graded and c.overall < TARGET and a["spent"] < MAX_COST:
            a["graded"] = {"files": dict(a["files"]), "sections": a["sections"], "score": c.overall, "critique": p.design_critique, "summary": p.qa_summary}
            a["critic"], a["todo"], a["round"] = p.design_critique, ["raise the design to the level of the idea: see the art director's notes"], LOOKS
            p.qa_passed = p.integrated = False
            p.sections_done, p.sections_checked, p.step = [], [], Step.B9_DEVELOP
            return {"pipeline": p, "notice": notice + f" Dưới {TARGET:.0f} nên sửa thêm một vòng theo nhận xét."}
    p.advance()
    return {"pipeline": p, "notice": notice}


async def _restore(p: PipelineState, deps, files: dict, parts: list[str]) -> None:
    from Cliene.developer.content import build_copy
    p.atelier["files"], p.atelier["sections"] = dict(files), list(parts)
    put(deps.build, p, build_copy(p), p.page_routes.get(p.selected_page or "", "/"))
    await asyncio.sleep(1.5)


# ------------------------------------------------------------------ B7 / B12: what the user says

ANOTHER = re.compile(r"\by (?:tuong )?khac\b|\blam lai tu dau\b|\bdoi (?:han )?y tuong\b|\bnghi lai\b")
BACK = re.compile(r"\b(?:quay lai|tra lai|lay lai|khoi phuc|hoan tac)\b.{0,24}\b(?:ban|truoc|cu)\b|\bundo\b")


def rethink(p: PipelineState, feedback: str) -> bool:
    """The user wants another idea: B5 invents and asks again."""
    if p.atelier and p.atelier.get("status") == "set" and ANOTHER.search(fold(feedback)):
        p.said.append(feedback)
        p.atelier = None
        return True
    return False


_LABEL = re.compile(r"nút chính[^\"“”\n]{0,30}[\"“]([^\"“”\n]{2,30})[\"”]", re.I)


def label(p: PipelineState, cta: str) -> str:
    """The main button's words: the last ones the owner put in quotes in the chat, else the brief's."""
    said = [m[1].strip() for t in p.plan_feedback for m in _LABEL.finditer(t)]
    return said[-1] if said else cta


def only_said(p: PipelineState, spec):
    """The form of a written page offers what the owner named, at the owner's price or none: never a sample product."""
    from Cliene.agents import story_subject
    spec = spec.model_copy(update={"title": label(p, spec.title)})
    if spec.kind == "booking" or story_subject.real(p).items:
        return spec
    names = list((p.brief or {}).get("products") or [])
    return spec.model_copy(update={"items": [(n, "") for n in names], "item_required": bool(names)})


def refine(p: PipelineState, feedback: str) -> dict | None:
    """B12 feedback edits the page as it stands: no new plan, no rebuild. None = the ordinary refinement."""
    if not on(p) or not p.atelier.get("files") or rethink(p, feedback):
        return None
    a = p.atelier
    back = BACK.search(fold(feedback)) and a.get("history")
    if back:
        a["files"] = a["history"].pop()
        a["said"], notice = "", "Đã quay lại bản trước của trang."
    else:
        a["history"] = [*(a.get("history") or []), dict(a["files"])][-5:]
        a["said"], notice = feedback, "Mình sửa thẳng trên trang đang có theo góp ý của bạn, rồi kiểm tra lại."
        p.plan_feedback.append(feedback)
    for k in ("best", "graded", "good", "critic", "todo"):
        a.pop(k, None)
    p.upgrade_current_page()
    return {"pipeline": p, "notice": notice}
