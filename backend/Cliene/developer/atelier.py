"""The atelier: a Creative page designed and written for ONE brief, instead of assembled from section templates.

Luke, 2026-12-30: ten pages for ten topics "không khác gì là cùng 1 templates rồi đổi chủ đề". Three steps:
- `invent`: several page ideas whose layout, navigation and interaction come out of the subject itself; the first one
  that does not repeat the form of a page Cliene made before is taken (`too_close`, decided in code);
- `write`: the code model writes the whole page (`components/atelier/Page.tsx` + `page.css`);
- `revise`: the same model gets its own code back with what was measured, what the art director saw in the screenshots
  or what the user said in the chat, and returns edits — the page grows over the conversation, it is not rebuilt.

Model code runs on this machine, so `check` refuses anything but the allowed imports, and every network / DOM escape.
Facts stay the owner's: every number on the page must be in the brief (`invented`).
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from dataclasses import dataclass, field

from Cliene.developer.english import VIET
from Cliene.agents.llm import LLMError, parse_json_object

TSX, CSS = "components/atelier/Page.tsx", "components/atelier/page.css"
MAX_OUTPUT = 48000

# ------------------------------------------------------------------ models ready to use

ASSETS = Path(__file__).parent / "assets" / "atelier"
# Things that are hard to draw well in one go, made once with care. The page decides pose, crop, light and purpose: a model is a
# material like a photograph, never a layout. (word in the brief, module, what the writer is told)
MODELS = [(re.compile(r"\b(?:macbooks?|laptops?|notebook computers?|máy tính xách tay)\b", re.I), "laptop", """./laptop: a photoreal thin aluminium laptop (Three.js, no maker's logo, an illustration).
  import { createLaptop, type Laptop, type Pose } from "./laptop";   call it inside an effect; it returns null without WebGL (then show type or a CSS drawing)
  const l = createLaptop(divRef.current, { kind: "air" | "pro", open: 108, turn: -24, tilt: 12, zoom: 1, finish: "#d9dadc", light: 1 });   the div needs a size; the canvas is transparent
  l.pose({ open, turn, tilt, zoom, x, y, look }, seconds)   open 0 closed..110 in use; turn degrees, 0 front, 180 back of the lid; tilt 0 level..90 from above;
    zoom 1 = about 60% of the box, 3 = a detail; x / y -1..1 shifts it; look "body" | "keyboard" | "screen" | "edge" | "hinge" stays centred. seconds 0 while a scroll or drag drives it
  l.finish("#hex")  metal colour · l.light(0..1)  0 = dark room with the display glowing · l.dispose() on unmount
  l.screen((ctx, w, h) => { ... })  paints the 1600x1040 display with canvas 2D: draw a real, detailed interface or picture there, redraw when it changes
  Several may exist, at most 3 on a page. Drive poses from ONE requestAnimationFrame-throttled scroll handler. Give its div role="img" and an aria-label,
  or role="slider" when the visitor turns it. Do not build another laptop from boxes, and do not claim it is a photograph.""")]


def models(brief: str) -> list[tuple[str, str]]:
    return [(name, told) for words, name, told in MODELS if words.search(brief)]


# ------------------------------------------------------------------ the idea

LAYOUTS = ("newspaper-columns", "poster-type", "map", "chart-instrument", "ledger-table", "timeline", "horizontal-walk", "lookbook-photos",
           "free-canvas", "live-tool", "game", "index-list", "split-screen", "catalogue-sheet", "stacked-panels", "single-object-stage")
LEADS = ("type", "photograph", "map-drawing", "diagram", "illustration", "interface", "3d-scene", "text-columns", "pattern", "numbers")
MOVES = ("read", "drag-point", "draw-line", "walk-sideways", "pan-zoom", "fill-hold", "scan", "filter-sort", "tear-peel", "tick-add",
         "expand-in-place", "compare-slider", "scrub-time", "type-answer", "hover-reveal")

IDEA_SYSTEM = f"""You are the creative director of a studio whose sites win Site of the Day on Awwwards. You decide what ONE page is.

Never start from a web layout. Start from the subject: what object, document, place, instrument or act belongs to this trade and to
nobody else? The page behaves like that thing, and using it is how the visitor learns and decides. Two clients in the same trade must
get different pages, because the idea comes from what THIS client said.

Rules:
- The idea must be buildable in one React component with CSS, SVG, canvas or Three.js, from the content given. No invented facts.
- The signature interaction must do useful work (find, compare, read, choose, understand), never decoration only.
- It must work on a phone by touch, with a keyboard, and be readable without the interaction.
- 3D only when the subject is spatial or physical AND 3D says something a drawing or photo cannot.
- Refuse the house cliché: a giant two-word title over a circle with a row of floating objects and one button at the bottom; also refuse
  hero + three cards + testimonials, dark glow gradients, bento grids, marquee strips, "scroll" hints, numbered eyebrows.
- The owner's own idea in the brief is kept: you find its strongest form, you do not replace it.

What sets award-winning sites apart (152 Sites of the Day read, December 2026):
- They take ONE fact that is true of this subject only and let it decide how one moves through the page: scrolling goes down in altitude
  and the altitude scale is the menu; a ruler of dates is the navigation; an archive opens on hundreds of covers. Never a decorated hero.
- Magazines: the content is the picture and the density; several voices of type; almost never 3D, never "headline + one button".
- Shops: the product and its price stay within reach the whole way; each brand is its own world (one sells performance, one sells heritage).
- Sports: the language of the sport itself (contours, route, bib, report), a fast and a slow tempo in one page. Black + lime is by now
  the cliché of the field.
- Usability is their weakest score: a visitor in a hurry reaches the price, the article or the sign-up in one tap.
- Events: the page looks like the event's own object (ticket, stamp, invitation) with date, place and ticket button always in sight.
  Culture: the piece first, the interface steps back. Fashion: people wearing it, a clear attitude. Offers: one message, one game, one action.
  Companies: a dry matter becomes one visual rule. Technology: the page shows the product working, not a still screenshot on a gradient.
- One product, high price (launch pages): one claim per part and each claim SHOWN by the product itself, not told; the product changes scale
  hard between parts (whole, then a crop so close that it becomes a landscape); light, dark and light again gives the rhythm; statement type of
  80-110px stands alone, details are small and grey beside it; colour choice changes the real object; price and buy stay in sight from the
  first screen to the last; every number carries its condition in a footnote; a sober comparison with the sibling model closes the sale.
  A reseller cannot out-shout the maker. It wins by what the maker will not do: help choose honestly, say who should NOT buy it, answer with numbers.
- One main effect with a job to do, everything else quiet. The material comes from the real things of the subject. The idea reaches the footer.
- Worn out, not allowed: one or two giant words with a circle behind and objects in a row; small copy bottom left and one button in the middle;
  a 3D product floating with nothing to do.
Check each idea before you give it: with logo and words removed, could a stranger still tell what it is about? Does it change scrolling,
menu or choosing, not only the first screen? Would it still fit another subject (then it is too general)? What work does every big thing do?

Answer with one JSON object:
{{"ideas": [ 4 objects, really different from each other, best first:
  {{"name": "<Vietnamese, 2-6 words>",
    "thing": "<Vietnamese: the object / document / place the page behaves like>",
    "layout": "<one of: {', '.join(LAYOUTS)}>",
    "lead": "<what dominates the first screen, one of: {', '.join(LEADS)}>",
    "move": "<the signature interaction, one of: {', '.join(MOVES)}>",
    "first_screen": "<Vietnamese, 3-5 concrete sentences: what is where, how large, what is cropped, what the visitor can do at once>",
    "journey": ["<Vietnamese: each further part of the page, with what it shows and how its composition DIFFERS from the part before>", 3-6 items],
    "interaction": "<Vietnamese: exactly what the visitor does, what responds, what they learn, how it works by touch and keyboard>",
    "navigation": "<Vietnamese: how one moves around, in the page's own language>",
    "type": {{"display": "<Google Font with Vietnamese subset>", "text": "<Google Font with Vietnamese subset>", "use": "<Vietnamese>"}},
    "colour": {{"ground": "#hex", "ink": "#hex", "accent": "#hex", "extra": ["#hex"], "why": "<Vietnamese>"}},
    "motion": "<Vietnamese: 2-3 movements that carry meaning, with duration and easing>",
    "images": ["<English search phrase for a photograph the page really needs>", 0-6 items],
    "phone": "<Vietnamese: how the composition is rethought at 375px>",
    "why_only_here": "<Vietnamese: why this page could not be another client's>"}} ]}}"""


@dataclass
class Idea:
    data: dict

    def __getattr__(self, k):
        return self.data.get(k)

    @property
    def print(self) -> tuple[str, str, str]:
        return (self.data.get("layout", ""), self.data.get("lead", ""), self.data.get("move", ""))


def too_close(a: tuple, b: tuple) -> bool:
    """The same form twice: same skeleton, or two of the three marks (skeleton, what leads, what one does) shared."""
    return bool(a[0]) and a[0] == b[0] or sum(1 for x, y in zip(a, b, strict=True) if x and x == y) >= 2


def parse_ideas(raw: dict) -> list[Idea]:
    out = []
    for d in raw.get("ideas") or []:
        if not isinstance(d, dict) or d.get("layout") not in LAYOUTS or d.get("lead") not in LEADS or d.get("move") not in MOVES:
            continue
        if all(isinstance(d.get(k), str) and len(d[k]) > 20 for k in ("first_screen", "interaction")) and isinstance(d.get("journey"), list):
            out.append(Idea(d))
    return out


def invent(chat, brief: str, used: list[tuple[tuple, str]] = (), max_tokens: int = 9000) -> tuple[Idea, list[Idea], float]:
    """The idea to build, all ideas, and the cost. `used`: the marks and names of the pages made before."""
    earlier = "\n".join(f"- {n}: layout {m[0]}, lead {m[1]}, move {m[2]}" for m, n in used) or "(none)"
    have = "".join(f"\n\n# A 3D model you may use, finished and photoreal\n{told}" for _, told in models(brief))
    ask = f"# Brief, the client's own words\n{brief}{have}\n\n# Pages this studio already made: do not repeat their form\n{earlier}"
    spent, last = 0.0, []
    for _ in range(2):
        r = chat.complete(IDEA_SYSTEM, ask, max_tokens=max_tokens, temperature=0.9)
        spent += r.usage.get("cost") or 0
        last = parse_ideas(parse_json_object(r.text))
        fresh = [i for i in last if not any(too_close(i.print, m) for m, _ in used)]
        if fresh:
            return fresh[0], last, spent
        ask += "\n\nYour last ideas all repeated the form of an earlier page, or were incomplete. Find other forms."
    if not last:
        raise LLMError("no usable idea")
    return last[0], last, spent


# ------------------------------------------------------------------ the code

# Google Fonts without a Vietnamese subset that designers reach for: the accents would fall back to another face
NO_VIETNAMESE = ("Instrument Sans", "Instrument Serif", "DM Serif Display", "DM Sans", "Bodoni Moda", "Gloock", "Sora", "Red Hat Display", "Outfit",
                 "Rubik Mono One", "Sixtyfour", "Montagu Slab", "Gantari", "Climate Crisis", "Sometype Mono")

WRITE_SYSTEM = """You are the design engineer of a studio whose sites win Site of the Day on Awwwards (judged: design 40%, usability 30%,
creativity 20%, content 10%). You write ONE complete page for one client, by hand, from the approved idea. It ships today.

Craft you are judged on:
- Composition: every part has its own layout; nothing is a centred column of stacked blocks, a grid of equal cards or a repeated
  template. Use the full window: strong scale contrast, crops, overlaps that are deliberate, alignments that carry from part to part.
- Typography does the work: real hierarchy, sizes from a scale with clamp(), tight leading on display sizes (never under 1.02 for
  Vietnamese: stacked accents get cut), text measure 45-70ch, body at least 16px, tabular numbers in data.
- Colour: the idea's palette, used with conviction (large flat areas, one accent that means something). Text contrast ≥ 4.5:1.
- The signature interaction is finished, not hinted: it responds at once, has default / hover / active / focus / empty states, starts in a
  state that already shows something useful, works by pointer, touch and keyboard, and never traps the scroll.
- Drawings (SVG / canvas) are detailed and precise: many strokes, texture, labels, real proportions. A few circles and rectangles are not a
  drawing. If you cannot draw a thing well, use type, line, pattern or the photographs given instead.
- Motion: few, meaningful, 200-900ms, custom easing; everything is readable with prefers-reduced-motion and before JS runs.
- 375px is designed, not squeezed: other composition, targets ≥ 48px and 8px apart, no sideways scroll of the page.
- Copy: natural English, as a good native copywriter writes it, also when the brief is Vietnamese (or the language named under LANGUAGE);
  names of people, places and brands keep their accents, titles and products are put into English, 5h30 is 5:30 AM, prices stay in ₫
  (185,000₫) and are never converted; specific, calm, short. No slogans, no "Khám phá", no exclamation marks,
  no emoji, no em-dashes.

Truth: use only facts, names, prices, dates and numbers that are in the brief. Never invent reviews, addresses, phone numbers, people,
statistics, articles' contents or awards. A fact the owner has not given is left out, not made up. A scale you draw yourself (a taste
position, a route outline) is labelled as an illustration in small type.

Technical contract:
- Return exactly two fenced files: ```tsx components/atelier/Page.tsx``` and ```css components/atelier/page.css```. Nothing else.
- Page.tsx starts with "use client"; imports "./page.css"; default export `Page` renders one <main className="at" data-swarm-page="home">.
  It owns the whole page: its own header / navigation, all parts, its own footer.
- Allowed imports: react, next/link, three (only if the idea needs it; load with a dynamic `await import("three")` inside an effect),
  gsap, gsap/ScrollTrigger, { openOrder, sendOrder } from "@/components/OrderDialog".
- `openOrder(itemName?: string)` opens the site's working order / booking / sign-up form with that item chosen (item names exactly as in
  FORM below). The page's main action calls it. Do not build your own form that pretends to send.
- Every part of the page is one direct child of main with a unique data-swarm-section="<kebab-id>" (header, parts, footer).
  Every button, link and input has a unique data-swarm-id="<kebab-id>" and data-swarm-role="button|link|input".
- All CSS classes start with "at-", all rules are scoped under .at. Global element styles exist: set what you need yourself
  (margin, font, colour, background) on your own classes. Declare the palette, scale and fonts as custom properties on .at.
- Fonts: @import from Google Fonts at the very top of page.css, families with Vietnamese glyphs only, at most 2 families (never: """ + ', '.join(NO_VIETNAMESE) + """).
- Exactly one <h1>; heading levels in order. Images: plain <img> with width, height, alt, loading; only the PHOTOS listed.
- Links go to in-page ids that exist, or ROUTES listed. Never href="#".
- No fetch, no storage, no eval, no dangerouslySetInnerHTML, no alert/confirm, no native select, native details, date input or title= attributes.
- Measured in a browser before it ships, so build it in: every button and link changes its OWN colour, background, underline or border on
  :hover (not only a child's) and has a :focus-visible outline; every button visibly changes something when clicked; one-hand targets ≥ 48x48px at
  375px with 8px between them; text stays 16px from the screen edges at 375px (pictures may bleed); nothing covers text or a control; no text
  under 13px; a disabled control has a visible line saying why; no gap taller than half a screen without words, picture or control; everything
  clickable is a <button> or <a>, draggable things are role="slider" with aria values and data-swarm-role="slider"; form fields have labels.
- With prefers-reduced-motion everything is visible and in place. Nothing important waits at opacity 0 for a scroll event.
- Server render must equal the first client render: no Date.now(), Math.random() or window reads during render.
- Clean up listeners, observers, timers, renderers. Pause animation loops off screen."""


@dataclass
class Page:
    files: dict[str, str]
    cost: float = 0.0
    notes: list[str] = field(default_factory=list)


_FENCE = re.compile(r"```([^\n`]*)\n(.*?)\n```", re.S)


def parse_files(text: str) -> dict[str, str]:
    files: dict[str, str] = {}
    for m in _FENCE.finditer(text or ""):
        lang = m[1].strip().lower()
        path = TSX if "tsx" in lang else CSS if "css" in lang else None
        body = re.sub(r"\A\s*(?://|/\*)?\s*components/atelier/\S+\s*(?:\*/)?\s*\n", "", m[2])  # the path repeated as a first line
        if path and len(body) > len(files.get(path, "")):
            files[path] = body.rstrip() + "\n"
    return files


ALLOWED = {"react", "next/link", "three", "gsap", "gsap/ScrollTrigger", "./page.css", "@/components/OrderDialog", *(f"./{name}" for _, name, _ in MODELS)}
_IMPORT = re.compile(r"""(?:^|\n)\s*import\s+(?:type\s+)?(?:[^'";]*?\s+from\s+)?["']([^"']+)["']""")
_DYNAMIC = re.compile(r"""import\s*\(\s*(?:["']([^"']+)["'])?""")
FORBIDDEN = re.compile(r"\b(require\s*\(|process\b|child_process|eval\s*\(|new\s+Function|fetch\s*\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|"
                       r"localStorage|sessionStorage|indexedDB|document\.cookie|__dirname|innerHTML|outerHTML|insertAdjacentHTML|document\.write|"
                       r"dangerouslySetInnerHTML|globalThis|postMessage|serviceWorker|window\.open|"
                       r"location\s*(?:\.\s*href\s*)?=|location\.(?:assign|replace))|<(?:script|iframe|object|embed|select|details)\b")


def check(files: dict[str, str], photos: list[str] = ()) -> list[str]:
    """Why this code may not run here, or breaks the page's contract. Empty = fine."""
    tsx, css, bad = files.get(TSX, ""), files.get(CSS, ""), []
    if not tsx or not css:
        return ["the answer must hold both files, complete (was it cut off?)"]
    if extra := sorted({m for m in _IMPORT.findall(tsx) + _DYNAMIC.findall(tsx) if m not in ALLOWED}):
        bad.append(f"imports not allowed: {', '.join(x or '(computed)' for x in extra)}")
    code = re.sub(r"/\*.*?\*/|(?<![:\"'])//[^\n]*", "", tsx, flags=re.S)
    if hit := sorted({m[0].strip() for m in FORBIDDEN.finditer(code)}):
        bad.append(f"code not allowed in the page: {', '.join(hit)}")
    for u in set(re.findall(r"""(?:https?:)?//[^\s"'`)<>]+""", code)):
        if not any(u.startswith(p) or p.startswith(u) for p in photos) and "www.w3.org" not in u:
            bad.append(f"address not in PHOTOS: {u[:90]}")
    for u in re.findall(r"""@import\s+(?:url\()?\s*['"]?([^'")\s]+)|url\(\s*['"]?([^'")]+)""", css):
        u = u[0] or u[1]
        if not (u.startswith(("https://fonts.googleapis.com/", "data:image/svg+xml", "#")) or u in photos):
            bad.append(f"address not allowed in the stylesheet: {u[:90]}")
    if VIET.search(tsx) and (poor := [f for f in NO_VIETNAMESE if f in css.replace("+", " ")]):
        bad.append(f"no Vietnamese glyphs in {', '.join(poor)}: choose another family")
    if '"use client"' not in tsx[:200] and "'use client'" not in tsx[:200]:
        bad.append('Page.tsx must start with "use client"')
    if 'data-swarm-page="home"' not in tsx:
        bad.append('main needs data-swarm-page="home"')
    if len(re.findall(r'data-swarm-section="', tsx)) < 3:
        bad.append("every part needs data-swarm-section")
    if re.search(r'href="#"', tsx):
        bad.append('href="#" leads nowhere')
    return bad


def _fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").replace("đ", "d").lower()


_MONEY = re.compile(r"\d[\d.,]*\s?(?:₫|đ|vnd|%|km\b|phút|ngày|năm|tuổi|người|buổi|gói|g\b|min(?:ute)?s?\b|hours?\b|days?\b|years?\b|people\b|sessions?\b|members?\b|kg\b)", re.I)


def invented(shown: str, brief: str) -> list[str]:
    """Numbers with a unit that the page shows and the owner never said."""
    said = {re.sub(r"\D", "", n) for n in re.findall(r"\d[\d.,]*", brief)}
    # a share worked out live from the owner's own figures is fine when the brief asks for it and the page calls it an estimate
    worked_out = re.search(r"ước tính|estimate", brief, re.I) and re.search(r"ước tính|estimate", shown, re.I)
    return sorted({m[0] for m in _MONEY.finditer(shown) if re.sub(r"\D", "", m[0]) not in said and not (worked_out and m[0].rstrip().endswith("%"))})


def brief_block(brief: str, idea: Idea, form: list[str], photos: list[dict], routes: dict[str, str] | None = None, action: str = "", lang: str = "English") -> str:
    shots = "\n".join(f"- {p['url']} · {p.get('w', '?')}x{p.get('h', '?')} · {p.get('alt') or p.get('shows') or ''}" for p in photos) or "(none: use type, line and drawing)"
    return (f"# LANGUAGE of every word on the page, alt texts and aria-labels included: {lang}\n\n# Brief, the client's own words\n{brief}\n\n# The approved idea\n{json.dumps(idea.data, ensure_ascii=False, indent=1)}\n\n"
            f"# FORM items for openOrder\n{', '.join(form) or '(no items: call openOrder())'}\nMain action label: {action or 'as in the brief'}\n\n"
            + "".join(f"# MODEL, ready to import\n{told}\n\n" for _, told in models(brief))
            + f"# PHOTOS (free licence, checked)\n{shots}\n\n# ROUTES\n{json.dumps(routes or {'privacy policy': '/chinh-sach'}, ensure_ascii=False)}")


def write(chat, block: str, photos: list[str] = (), max_tokens: int = MAX_OUTPUT, effort: str | None = None) -> Page:
    extra = {"reasoning": {"effort": effort}} if effort else None
    r = chat.complete(WRITE_SYSTEM, block, max_tokens=max_tokens, temperature=0.7, extra_body=extra)
    page = Page(parse_files(r.text), r.usage.get("cost") or 0)
    page.notes = check(page.files, photos)
    return page


# ------------------------------------------------------------------ revising

REVISE = """You wrote this page. Below is what was measured in a real browser, what the art director saw in the screenshots (attached: the page
as it is now) and, first of all, what the client said. Fix the causes, not the symptoms, and keep what already works.
Then look at the screenshots yourself: if the composition is weaker than the idea deserves, make the bold change.

Return ONLY edits, in this form, as many as needed (each SEARCH must be copied exactly from the file and occur once):
<<<<<<< components/atelier/page.css
exact old text
=======
new text
>>>>>>>
To rewrite a whole file, return it as a fenced file as before. No explanations."""
_EDIT = re.compile(r"<{5,}\s*(\S+)\s*\n(.*?)\n={5,}[ \t]*\n(.*?)\n?>{5,}", re.S)


def apply_edits(files: dict[str, str], text: str) -> tuple[dict[str, str], int, list[str]]:
    """The files with the edits applied, how many were, and the ones that did not fit."""
    out, done, lost = {**files, **parse_files(text)}, 0, []
    done += sum(1 for p in files if out[p] != files[p])
    for m in _EDIT.finditer(text or ""):
        path = TSX if m[1].endswith(".tsx") else CSS if m[1].endswith(".css") else ""
        if path and out[path].count(m[2]) == 1:
            out[path] = out[path].replace(m[2], m[3])
            done += 1
        else:
            lost.append(m[2][:80])
    return out, done, lost


def revise(chat, block: str, files: dict[str, str], said: str, measured: list[str], seen: list[str], shots: list[str],
           photos: list[str] = (), max_tokens: int = MAX_OUTPUT, effort: str | None = None) -> Page:
    code = "\n\n".join(f"```{'tsx' if p == TSX else 'css'} {p}\n{c}```" for p, c in files.items())
    ask = (f"{block}\n\n# Your files now\n{code}\n\n# {REVISE}\n\n## The client said\n{said or '(nothing new)'}\n\n## Measured\n"
           + ("\n".join(f"- {x}" for x in measured) or "- (all passed)") + "\n\n## The art director saw\n" + ("\n".join(f"- {x}" for x in seen) or "- (nothing)"))
    extra = {"reasoning": {"effort": effort}} if effort else None
    r = chat.complete(WRITE_SYSTEM, ask, images=shots or None, max_tokens=max_tokens, temperature=0.4, extra_body=extra)
    new, done, lost = apply_edits(files, r.text)
    page = Page(new, r.usage.get("cost") or 0, check(new, photos))
    if not done:
        page.notes.append("no edit could be applied")
    page.notes += [f"edit not found: {x}" for x in lost[:3]] if not done else []
    return page
