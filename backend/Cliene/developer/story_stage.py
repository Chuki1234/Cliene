"""A shop page built on one idea (owner: Creative; the idea itself: agents/concept.py).

Instead of hero + cards, the page opens on one stage that stays while the visitor scrolls: one screen per product,
the sky, the light and the ground changing with the idea (dawn, noon, rain, dusk, night, a colour each, a spotlight).

- the products are 3D when there are models: the shop's own `.glb` files (matched by file name, then in order), or,
  for footwear, the bundled sample shoe (marked as a sample, its credit on the page); otherwise each product's photo
  stands on the same changing sky, and no 3D library is loaded;
- `buy-picker`: every product as a large name, its picture, sizes, and for footwear the foot-length slider;
- `street-photos` and `size-guide`: footwear only (bundled CC0 street photos; how to measure a foot at home).

LOOKS below is the one table of colours and light: written to `components/looks.ts`, checked for contrast by
tests/test_concept.py. `install()` is called by the build runtime when the stage is written (files + assets).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from Cliene.agents import concept as _concept
from Cliene.agents.consultant import fold
from Cliene.agents.planner import Section
from Cliene.developer import icons
from Cliene.developer import nextjs as _nx
from Cliene.developer.content import PageCopy
from Cliene.developer.photos import NO_PHOTO
from Cliene.state_machine.pipeline_state import PipelineState

ASSETS = Path(__file__).parent / "assets"
SHOE_CREDIT = "Mô hình giày mẫu: “Materials Variants Shoe” © 2021 Shopify, CC BY 4.0, đã đổi màu."
STREET_CREDIT = "Ảnh đường phố mẫu: Brooke Cagle, Julien Sister, Ryan McGuire (CC0)."
FOOT_SIZES = [str(n) for n in range(36, 44)]

INK, CREAM = [28, 20, 16], [250, 243, 232]


def _look(top, low, sun, x, y, r, o, ink, floor, foot, lamp, **light) -> dict:
    return {"top": top, "low": low, "sun": sun, "x": x, "y": y, "r": r, "o": o, "ink": ink, "floor": floor, "foot": foot,
            "light": {"sun": lamp, "sunColor": "#ffffff", "wet": 0, "paint": 1, "rim": 0.6, "expo": 1.05, "ground": "#%02x%02x%02x" % tuple(floor), **light}}


# top / low: the sky and its horizon; sun: its colour, place (%), size (vmin) and strength; ink: the words on the sky;
# floor / foot: the ground and the words on it; paint: how strong the zebra crossing is (faint where words lie on it); light: the 3D scene's sun, ground and exposure.
LOOKS: dict[str, dict] = {
    "dawn": _look([255, 150, 72], [255, 203, 150], [255, 240, 214], 50, 50, 66, 1, INK, [107, 64, 49], CREAM,
                  lamp=[-3.5, 2.6, -6], sunColor="#ffb070", sunPower=5, env=0.62, rim=0.8, expo=1.1),
    "noon": _look([255, 209, 84], [255, 238, 190], [255, 250, 232], 70, 27, 44, 1, INK, [185, 166, 136], INK,
                  lamp=[3, 7, 4], paint=0.5, sunColor="#fff1d6", sunPower=4.2, env=0.6, rim=0.4, expo=1.02),
    "rain": _look([52, 70, 88], [84, 103, 120], [150, 172, 190], 28, 24, 40, 0.35, CREAM, [44, 58, 71], CREAM,
                  lamp=[-2, 7, 2], paint=0.4, sunColor="#c9dcf0", sunPower=1.6, env=0.62, wet=1, rim=1.3),
    "dusk": _look([222, 130, 58], [244, 196, 104], [255, 232, 160], 76, 44, 52, 1, INK, [181, 134, 63], INK,
                  lamp=[-6, 2.2, 1.5], paint=0.42, sunColor="#ffc46b", sunPower=5, env=0.5, expo=1.08),
    "night": _look([12, 9, 12], [58, 30, 20], [255, 122, 31], 27, 41, 50, 1, CREAM, [14, 11, 10], CREAM,
                   lamp=[4, 4, -3.5], paint=0.3, sunColor="#ff7a1f", sunPower=5, env=0.34, wet=0.55, rim=2.6, expo=1.15),
    "stage": _look([14, 14, 18], [34, 33, 40], [92, 88, 100], 50, 40, 70, 0.6, CREAM, [20, 19, 23], CREAM,
                   lamp=[0.6, 7, 2.4], sunColor="#fff4e2", sunPower=6.5, env=0.2, rim=1.8, expo=1.1),
}
# "studio": a colour of its own for each product, after a quiet opening
for _n, (_top, _low, _floor) in enumerate([
        ([240, 232, 219], [249, 245, 238], [214, 203, 186]), ([255, 205, 92], [255, 229, 160], [232, 178, 66]),
        ([134, 190, 232], [196, 224, 244], [104, 162, 206]), ([255, 152, 122], [255, 200, 180], [230, 122, 92]),
        ([136, 208, 168], [200, 236, 212], [104, 178, 138]), ([192, 174, 236], [226, 216, 249], [160, 140, 210])]):
    LOOKS[f"studio-{_n}"] = _look(_top, _low, [255, 255, 255], 72, 42, 58, 0.45, INK, _floor, INK,
                                  lamp=[3, 7, 4], sunPower=3.6, env=0.75, rim=0.5)


# ---------------------------------------------------------------- what the page shows

def sizes_for(p: PipelineState) -> list[str]:
    if given := (p.real_content or {}).get("sizes"):
        return list(given)
    return list(FOOT_SIZES) if _concept.active(p) and _concept.footwear(p) else []


def own_models(p: PipelineState) -> list[dict]:
    return [a for a in p.attachments if str(a.get("filename") or a.get("name") or "").lower().endswith(".glb")]


def has_models(p: PipelineState) -> bool:
    return bool(own_models(p)) or _concept.footwear(p)


def _match_models(p: PipelineState, names: list[str]) -> list[str]:
    """The shop's .glb of each product: the file whose name says the product's, then the files left, in order."""
    left = own_models(p)
    out = [""] * len(names)
    words = lambda s: set(re.findall(r"\w+", fold(s)))  # noqa: E731
    for n, name in enumerate(names):
        others = set().union(*[words(x) for x in names if x != name]) if len(names) > 1 else set()
        mine = words(name) - others or words(name)
        hit = next((a for a in left if mine & words(re.sub(r"[_\-.]", " ", str(a.get("name") or "")))), None)
        if hit:
            out[n] = f"/media/{hit['filename']}"
            left.remove(hit)
    for n in range(len(names)):
        if not out[n] and left:
            out[n] = f"/media/{left.pop(0)['filename']}"
    return out


SKIN_WORDS = {"nang": r"\btrang\b|\bkem\b|\bbe\b|white|cream", "dem": r"\bden\b|black", "chay": r"\breu\b|xanh la|green",
              "mua": r"xanh|\bxam\b|\bthep\b|blue|grey"}
SKIN_LOOK = {"noon": "nang", "dawn": "nang", "rain": "mua", "dusk": "chay", "night": "dem"}


def _skins(moments: list, notes: dict[str, str]) -> list[str]:
    """The sample shoe's colours: the one the owner's words name, then the one that suits the light, never two alike."""
    free = ["nang", "mua", "chay", "dem"]
    out = []
    for m in moments:
        said = fold(f"{m.item} {notes.get(m.item, '')}")
        want = [k for k, w in SKIN_WORDS.items() if re.search(w, said)] + [SKIN_LOOK.get(m.look, "")]
        pick = next((k for k in want if k in free), None) or (free[0] if free else "nang")
        if pick in free:
            free.remove(pick)
        out.append(pick)
    return out


def _short(names: list[str]) -> list[str]:
    """Large on the screen without a model number ("Phố Nắng 02" -> "Phố Nắng"), when they stay apart."""
    cut = [re.sub(r"\s+(?:no\.?\s*)?\d{1,3}$", "", n, flags=re.I) for n in names]
    return cut if len(set(cut)) == len(names) and all(len(c) > 1 for c in cut) else names


def stage(p: PipelineState, copy: PageCopy) -> dict | None:
    """Everything the stage and the picker draw, from the idea and the page's own list. None = an ordinary page."""
    c = _concept.active(p)
    if not c or not copy.items:
        return None
    items = {i.name: i for i in copy.items}
    if not c.moments or any(m.item not in items for m in c.moments):  # no list yet: the samples take the places
        c = _concept.place(c, [i for i in copy.items], p.raw_prompt or "")
    ms = c.moments
    notes = {n: i.note for n, i in items.items()}
    models = _match_models(p, [m.item for m in ms])
    shoe = _concept.footwear(p)
    skins = _skins(ms, notes)
    looks, colour = [], 0
    for m in ms:
        if m.look == "studio":
            colour += 1
            looks.append(f"studio-{(colour - 1) % 5 + 1}")
        else:
            looks.append(m.look)
    first = c.looks[0] if c.looks else ms[0].look
    pics = [items[m.item].image for m in ms]
    rows = []
    for n, (m, short) in enumerate(zip(ms, _short([m.item for m in ms]))):
        i = items[m.item]
        model = {"kind": "glb", "src": models[n]} if models[n] else {"kind": "shoe", "skin": skins[n]} if shoe else None
        pic = f"/shoe/hero-{skins[n]}.webp" if model and model["kind"] == "shoe" else pics[n]
        rows.append({"id": f"mon-{n + 1}", "item": i.name, "name": short, "label": m.label, "line": m.line or _sentence(i.note),
                     "price": i.price, "look": looks[n], "pose": m.pose, "side": 1 if n % 2 == 0 else -1, "model": model,
                     "pic": "" if pic == NO_PHOTO else pic, "icon": icons.item_mark(i.name) or icons.mark_for(p.raw_prompt or "") or "tag"})
    is3d = any(r["model"] for r in rows)
    low = _lowest([r["price"] for r in rows])
    lead = _what(p, copy, len(rows)) + (f" Từ {low}." if low and copy.lang == "vi" else "")
    return {"word": c.word or copy.brand, "lead": lead, "opening": "studio-0" if first == "studio" else first, "ground": c.ground,
            "is3d": is3d, "moments": rows, "sizes": sizes_for(p), "foot": shoe, "sampleShoe": any((r["model"] or {}).get("kind") == "shoe" for r in rows)}


SELLS = re.compile(r"(?<!\w)(?:chuyên\s+)?bán\s+((?!hàng|chạy|online)[^.,;:\n]{2,40}?)(?=\s+(?:cho|ở|tại|với|dành|giá|online)(?!\w)|[.,;:\n]|$)", re.I)


def _what(p: PipelineState, copy: PageCopy, n: int) -> str:
    """What is sold, under a big word that does not say it: the copywriter's checked headline, else the owner's words."""
    if not (p.page_copy or {}).get("headline") and copy.lang == "vi" and (m := SELLS.search(p.raw_prompt or "")):
        what = m.group(1).strip()
        return f"{what[:1].upper()}{what[1:]}, {n} mẫu để chọn."
    return copy.headline.rstrip(".") + "."


def _sentence(note: str) -> str:
    note = note.strip().rstrip(".")
    return note[:1].upper() + note[1:] + "." if note else ""


def _lowest(prices: list[str]) -> str:
    from Cliene.developer.app_pages import _amount
    known = [(a, x) for x in prices if (a := _amount(x))]
    return min(known)[1] if known else ""


# ---------------------------------------------------------------- the plan

def _i(id_: str, role: str, behavior: str):
    from Cliene.agents.planner import Interactive
    return Interactive(id=id_, role=role, behavior=behavior)


def sections(p: PipelineState, planned: list[Section]) -> list[Section]:
    """The planned page rebuilt on the idea: the stage takes the hero's and the product grid's place; only parts
    with something to say stay after it (their real reviews, their questions). No closing band: the picker sells."""
    c = _concept.active(p)
    if not c:
        return planned
    real = p.real_content or {}
    shoe, sizes = _concept.footwear(p), sizes_for(p)
    n = len(c.moments) or 4
    look = ", ".join(_concept.LOOKS[k][0] for k in c.looks)
    hero = Section(id="hero", name=f"Sân khấu: {c.title}", structure="story-stage",
                   content=f"Màn hình đầu và {n} màn hình, mỗi màn hình một sản phẩm: một câu, giá, nút mua. Trời, ánh sáng và mặt đất đổi theo cuộn ({look})."
                           + (" Sản phẩm 3D, kéo để xoay." if has_models(p) else " Ảnh sản phẩm (chưa có file 3D)."),
                   interactive=[_i("cta-primary", "button", "open the order form"), _i("buy-1", "button", "order this product")])
    picker = Section(id="collection", name="Chọn và mua", structure="buy-picker",
                     content="Tên từng sản phẩm thật lớn, ảnh đổi theo tên đang chọn" + (", chọn size" if sizes else "")
                             + (", thước đo bàn chân" if shoe and sizes else "") + ", nút mua điền sẵn đơn",
                     interactive=[_i("pick-1", "button", "show this product"), _i("pick-buy", "button", "open the order form, filled in")])
    out = [s for s in planned if s.structure in ("announcement-bar", "sticky-bar")] + [hero, picker]
    if shoe and c.ground == "street":
        out.append(Section(id="street", name="Ngoài đường", structure="street-photos", content="Ba ảnh đường phố mẫu, một câu"))
    if shoe and all(s.isdigit() for s in sizes) and sizes:
        out.append(Section(id="size-guide", name="Đo chân ở nhà", structure="size-guide", content="Ba bước đo, bảng cm sang size"))
    told = {"testimonials": bool(real.get("reviews")), "accordion": bool(real.get("faqs") or real.get("policy")),
            "usp-strip": bool((p.brief or {}).get("usp") or real.get("different")), "alternating-z": bool(real.get("different"))}
    out += [s.model_copy(update={"surface": None}) for s in planned if told.get(s.structure) or s.structure == "uploaded-videos"]
    return out + [s for s in planned if s.structure == "footer-columns"]


# ---------------------------------------------------------------- files the runtime installs with the stage

def install(root_write, root_copy, copy: PageCopy) -> None:
    """`components/looks.ts`, the scene and the assets, only what this page uses."""
    st = copy.stage or {}
    write = lambda path, content: root_write(_nx.WorkspaceFile(path=path, content=content))  # noqa: E731
    write("components/looks.ts", (
        "/** Colours and light of each part of the story: the sky, its sun, the words on it, the ground, the 3D light. */\n"
        "export type RGB = [number, number, number];\n"
        "export type Look = { top: RGB; low: RGB; sun: RGB; x: number; y: number; r: number; o: number; ink: RGB; floor: RGB; foot: RGB;\n"
        "  light: { sun: RGB; sunColor: string; sunPower: number; env: number; ground: string; wet: number; paint: number; rim: number; expo: number } };\n"
        f"export const LOOKS: Record<string, Look> = {json.dumps(LOOKS)};\n"))
    if st.get("is3d"):
        write("components/street.ts", (ASSETS / "story" / "street.ts").read_text(encoding="utf-8"))
    if st.get("sampleShoe"):
        used = {r["model"]["skin"] for r in st["moments"] if (r["model"] or {}).get("kind") == "shoe"}
        for name in ["shoe.glb", "normal.webp", "orm.webp", *[f"{k}.webp" for k in used], *[f"hero-{k}.webp" for k in used]]:
            root_copy(ASSETS / "shoe" / name, f"public/shoe/{name}")
    if st.get("foot"):
        for f in sorted((ASSETS / "street").glob("*.webp")):
            root_copy(f, f"public/photo/{f.name}")


# ---------------------------------------------------------------- templates

def _word_size(word: str, tall: int = 50) -> str:
    """The opening word as wide as the page allows: one line up to 13 characters, else two."""
    n = max(len(word), 4) if len(word) <= 13 else max(max(len(w) for w in word.split()), (len(word) + 1) // 2)
    return f"min({min(25, round(150 / n, 1))}vw, {tall if len(word) <= 13 else tall * 0.56:.0f}svh)"


def _name_size(rows: list[dict]) -> str:
    """One size for every product's name: its longest word fits the words' column."""
    longest = max((len(w) for r in rows for w in r["name"].split()), default=6)
    whole = max(len(r["name"]) for r in rows)
    vw = min(9.6, 62 / max(longest, 4), 90 / max(whole / 2, 4))
    return f"clamp(2.75rem, {vw:.1f}vw, 9.5rem)"


STAGE_BODY = r'''  const root = useRef<HTMLElement>(null), pin = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null);
  const [state, setState] = useState<"wait" | "ready" | "flat">(IS_3D ? "wait" : "flat");

  useEffect(() => {
    const el = root.current!, box = pin.current!, cv = canvas.current;
    const bar = document.querySelector<HTMLElement>('[data-swarm-section="site-header"]');
    const calm = matchMedia("(prefers-reduced-motion: reduce)");
    const seq = [OPENING, ...MOMENTS.map((m) => m.look)].map((k) => LOOKS[k]), last = seq.length - 1;
    const parts = [...el.querySelectorAll<HTMLElement>("[data-moment]")];
    let scene: __SCENE__ = null;
    let s = -1, turn = 0, toTurn = 0, drag: number | null = null, seen = true, gone = false, raf = 0, before = 0, late = 0, slow = false, shown = "";
    const want = () => {  // which screen the scroll is on; each one holds still for a third of its length
      const seg = parts[1].offsetTop - parts[0].offsetTop, p = Math.max(0, box.offsetHeight ? parts[0].parentElement!.getBoundingClientRect().top * -1 + 64 : 0) / seg;
      const k = Math.min(Math.floor(p), last), f = Math.min(1, Math.max(0, (p - k - HOLD) / (1 - HOLD)));
      return Math.min(last, k + (k < last ? f * f * (3 - 2 * f) : 0));
    };
    const paint = () => {
      const i = Math.min(Math.floor(s), last - 1), f = s - i, a = seq[i], b = seq[i + 1], st = el.style, phone = box.clientWidth < box.clientHeight * 0.85;
      const top = rgb(a.top, b.top, f);
      st.setProperty("--top", top); st.setProperty("--low", rgb(a.low, b.low, f)); st.setProperty("--sun", rgb(a.sun, b.sun, f)); st.setProperty("--floor", rgb(a.floor, b.floor, f));
      st.setProperty("--sx", `${mix(a.x, b.x, f)}%`); st.setProperty("--sy", `${mix(a.y, b.y, f) * (phone ? mix(i ? 0.6 : 0.86, 0.6, f) : 1)}%`);
      st.setProperty("--sr", `${mix(a.r, b.r, f)}vmin`); st.setProperty("--so", `${mix(a.o, b.o, f)}`);
      st.setProperty("--word", `${Math.max(0, 1 - s * 2.6)}`); st.setProperty("--word-seen", s * 2.6 < 1 ? "visible" : "hidden"); st.setProperty("--rise", `${s * -34}vh`);
      if (bar) { bar.style.setProperty("--sky-top", top); bar.style.setProperty("--sky-ink", rgb(seq[Math.round(s)].ink, seq[Math.round(s)].ink, 0)); bar.toggleAttribute("data-sky", seen); }
      parts.forEach((x, n) => {  // the words of one screen never cross into another sky
        const o = Math.min(1, Math.max(0, 1.15 - Math.abs(s - n) * 7)); const inner = x.firstElementChild as HTMLElement;
        inner.style.opacity = `${o}`; inner.style.visibility = o < 0.02 ? "hidden" : "visible";
      });
    };
    const frame = (t: number) => {
      raf = seen && !document.hidden ? requestAnimationFrame(frame) : 0;
      const lag = t - before, dt = Math.min(lag / 1000, 0.05); before = t; const to = calm.matches ? Math.round(want()) : want(), k = 1 - Math.exp(-dt * 9);
      s = s < 0 || calm.matches || Math.abs(to - s) < 0.0004 ? to : s + (to - s) * k; turn += (toTurn - turn) * k;
      paint();
      late = lag > 90 && lag < 2000 ? late + 1 : 0;  // a machine that cannot keep up: a lighter picture, drawn only when something moves
      if (late > 5 && scene && !slow) { slow = true; scene.light(); shown = ""; }
      const still = calm.matches || slow, now = `${s.toFixed(3)} ${turn.toFixed(3)} ${box.clientWidth} ${box.clientHeight}`;
      if (scene && (!still || now !== shown)) { shown = now; scene.draw(s, still ? 0 : t / 1000, turn + (still ? 0 : Math.sin(t / 2600) * 0.05)); }
    };
    const wake = () => { if (!raf) raf = requestAnimationFrame(frame); };
    s = want(); paint(); wake();
    const io = new IntersectionObserver(([e]) => { seen = e.isIntersecting; bar?.toggleAttribute("data-sky", seen); if (seen) wake(); }, { rootMargin: "-65px 0px 0px" }); io.observe(el);
    document.addEventListener("visibilitychange", wake);
__EFFECT__
    return () => {
      gone = true; cancelAnimationFrame(raf); io.disconnect(); document.removeEventListener("visibilitychange", wake); bar?.removeAttribute("data-sky");
__CLEAN__
    };
  }, []);
'''
EFFECT_3D = r'''    const ro = new ResizeObserver(() => { scene?.size(box.clientWidth, box.clientHeight); shown = ""; wake(); }); ro.observe(box);
    const down = (e: PointerEvent) => { if (!(e.target as HTMLElement).closest("button,a")) drag = e.clientX; };
    const move = (e: PointerEvent) => { if (drag === null) return; toTurn += (e.clientX - drag) * 0.009; drag = e.clientX; };
    const up = () => { drag = null; };
    const key = (e: KeyboardEvent) => { if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return; e.preventDefault(); toTurn += e.key === "ArrowLeft" ? -0.4 : 0.4; };
    el.addEventListener("pointerdown", down); window.addEventListener("pointermove", move); window.addEventListener("pointerup", up); window.addEventListener("pointercancel", up); cv!.addEventListener("keydown", key);
    import("@/components/street").then((m) => m.makeStreet(cv!, { opening: OPENING, ground: GROUND, shots: MOMENTS as import("@/components/street").Shot[] })).then((x) => {
      if (gone) { x.dispose(); return; }
      scene = x; x.size(box.clientWidth, box.clientHeight); setState("ready");
    }).catch(() => setState("flat"));  // no WebGL, or a model that cannot be read: the pictures take over'''
CLEAN_3D = r'''      ro.disconnect(); el.removeEventListener("pointerdown", down); window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up); cv!.removeEventListener("keydown", key); scene?.dispose();'''


def _story_stage(s: Section, c: PageCopy) -> str:
    st = c.stage
    if not st:  # the idea was dropped after planning: an ordinary hero
        return _nx.BY_STRUCTURE["split-7-5"](s, c)
    is3d = st["is3d"]
    names = ", ".join(r["item"] for r in st["moments"])
    canvas = (f'''
        <canvas ref={{canvas}} role="img" tabIndex={{0}} data-swarm-id="stage-canvas" aria-label={{{_nx._js(f"{names}, dựng 3D. Kéo ngang hoặc bấm phím mũi tên trái, phải để xoay.", "stage_alt")}}} />''' if is3d else "")
    hint = ('''
              <p className="stage-hint"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden><path d="M4 12h16M8 8l-4 4 4 4M16 8l4 4-4 4" /></svg>Kéo để xoay</p>''' if is3d else "")
    lineup = '''
            {state === "flat" && <div className="lineup" aria-hidden>{MOMENTS.slice(0, 4).map((m, i) => (m.pic ? <Art key={m.id} label="" src={m.pic} tone={i} ratio="4 / 5" sizes="25vw" /> : <Icon key={m.id} name={m.icon} className="drawn" />))}</div>}'''
    jsx = f'''<section ref={{root}} id="{s.id}" data-swarm-section="{s.id}" className={{`stage is-${{state}}`}} style={{{{ "--word-size": WORD_SIZE, "--name-size": NAME_SIZE, "--ink": tone(LOOKS[OPENING].ink), "--foot": tone(LOOKS[OPENING].foot) }} as React.CSSProperties}}>
      <div ref={{pin}} className="stage-pin">
        <div className="stage-sun" aria-hidden />
        <div className="stage-floor" aria-hidden />
        <h1 className="stage-word">{{{_nx._js(st["word"], "word")}}}</h1>{canvas}
      </div>
      <div className="moments">
        <div className="moment" data-moment>
          <div className="moment-in">{lineup}
            <div className="stage-foot">
              <p className="stage-lead">{{{_nx._js(st["lead"], "lead")}}}</p>
              <button type="button" className="btn btn-primary" data-swarm-id="cta-primary" data-swarm-role="button" onClick={{() => openOrder()}}>{{{_nx._js(c.cta)}}}</button>{hint}
            </div>
          </div>
        </div>
        {{MOMENTS.map((m, i) => (
          <div key={{m.id}} id={{m.id}} className={{m.side > 0 ? "moment" : "moment is-right"}} data-moment style={{{{ "--ink": tone(LOOKS[m.look].ink), "--paper": tone(LOOKS[m.look].low) }} as React.CSSProperties}}>
            <div className="moment-in">
              <div className="tale">
                {{m.label && <p className="tale-when">{{m.label}}</p>}}
                <h2 className="tale-name">{{m.name}}</h2>
                {{m.line && <p className="tale-line">{{m.line}}</p>}}
                <div className="tale-deal">
                  <button type="button" className="btn btn-sky" data-swarm-id={{`buy-${{i + 1}}`}} data-swarm-role="button" onClick={{() => openOrder(m.item)}}>Mua {{m.item}}</button>
                  {{m.price && <p className="tale-price">{{m.price}}</p>}}
                </div>
              </div>
              {{state === "flat" && <div className={{!m.pic ? "tale-pic is-drawn" : m.pic.startsWith("/shoe/") ? "tale-pic is-cut" : "tale-pic is-photo"}}>
                {{m.pic ? <Art label={{m.item}} src={{m.pic}} tone={{i}} ratio="{'4 / 3' if st['sampleShoe'] else '4 / 5'}" sizes="(min-width: 860px) 50vw, 100vw" /> : <Icon name={{m.icon}} className="drawn" />}}</div>}}
            </div>
          </div>
        ))}}
      </div>
    </section>'''
    prelude = f'''
const MOMENTS = {_nx._js(st["moments"], "moments")};
const OPENING = {json.dumps(st["opening"])}, GROUND = {json.dumps(st["ground"])}, IS_3D = {json.dumps(is3d)};
const WORD_SIZE = "{_word_size(st["word"], 50 if is3d else 32)}", NAME_SIZE = "{_name_size(st["moments"])}", HOLD = 0.34;
const mix = (a: number, b: number, f: number) => a + (b - a) * f;
const rgb = (a: RGB, b: RGB, f: number) => `rgb(${{a.map((v, i) => Math.round(mix(v, b[i], f))).join(" ")}})`;
const tone = (c: RGB) => `rgb(${{c.join(" ")}})`;
'''
    body = STAGE_BODY.replace("__SCENE__", 'Awaited<ReturnType<typeof import("@/components/street").makeStreet>> | null' if is3d
                              else "{ draw: (s: number, t: number, turn: number) => void; light: () => void } | null")
    body = body.replace("__EFFECT__", EFFECT_3D if is3d else "    void drag; void gone; void cv;").replace("__CLEAN__", CLEAN_3D if is3d else "")
    out = _nx._component(s, jsx, client=True, prelude=prelude, body=body)
    return out.replace('"use client";\n\n', '"use client";\n\nimport { LOOKS, type RGB } from "@/components/looks";\n', 1).replace(
        'import { useState } from "react";', 'import { useEffect, useRef, useState } from "react";', 1).replace(
        'import { useEffect, useState } from "react";', 'import { useEffect, useRef, useState } from "react";', 1)


def _buy_picker(s: Section, c: PageCopy) -> str:
    st = c.stage
    if not st:
        return _nx.BY_STRUCTURE["work-list"](s, c)
    sizes, foot = st["sizes"], st["foot"] and st["sizes"] and all(x.isdigit() for x in st["sizes"])
    title = "Bạn chọn đôi nào?" if st["foot"] else "Bạn chọn món nào?"
    if c.lang != "vi":
        title = "Which one is yours?"
    size_row = '''
            <div className="size-row" role="group" aria-label="Chọn size">
              {SIZES.map((v) => <button key={v} type="button" className="size-btn" aria-pressed={v === size} data-swarm-id={`size-${v}`} data-swarm-role="button" onClick={() => setSize(v)}>{v}</button>)}
            </div>''' if sizes else ""
    slider = '''
            <label className="foot-range"><span>Chưa rõ size? Bàn chân dài <strong>{cm.toLocaleString("vi-VN", { minimumFractionDigits: 1 })} cm</strong> thì mang size {sizeOf(cm)}.</span>
              <input type="range" min={CM[0]} max={CM[1]} step={0.5} value={cm} aria-valuetext={`${cm} cm, size ${sizeOf(cm)}`} data-swarm-id="size-range" data-swarm-role="input" onChange={(e) => { const v = Number(e.target.value); setCm(v); setSize(sizeOf(v)); }} /></label>''' if foot else ""
    buy = "Mua size {size}{shown.price && `, ${shown.price}`}" if sizes else "Mua {shown.item}{shown.price && `, ${shown.price}`}"
    inner = f'''        <div className="buy-picker">
          <h2 className="t-h1 buy-title">{{{_nx._js(title, "picker_title")}}}</h2>
          <ul className="buy-names">
            {{MOMENTS.map((m, i) => (
              <li key={{m.id}}><button type="button" className="buy-name" aria-pressed={{i === at}} data-swarm-id={{`pick-${{i + 1}}`}} data-swarm-role="button" onClick={{() => setAt(i)}}><span>{{m.name}}</span><small>{{m.price}}</small></button></li>
            ))}}
          </ul>
          <div className="buy-pic">{{shown.pic.startsWith("/shoe/")
            ? <img key={{shown.id}} src={{shown.pic}} alt={{shown.item}} width={{1600}} height={{1200}} />
            : shown.pic ? <Art key={{shown.id}} label={{shown.item}} src={{shown.pic}} tone={{at}} ratio="4 / 3" /> : <Icon name={{shown.icon}} className="drawn" />}}</div>
          <div className="buy-form">
            <p className="t-lead" aria-live="polite"><strong>{{shown.item}}</strong>{{shown.line && ` · ${{shown.line}}`}}</p>{size_row}{slider}
            <button type="button" className="btn btn-primary" data-swarm-id="pick-buy" data-swarm-role="button" onClick={{() => openOrder(shown.item{", size" if sizes else ""})}}>{buy}</button>
          </div>
        </div>'''
    prelude = f'\nconst MOMENTS = {_nx._js([{k: r[k] for k in ("id", "item", "name", "line", "price", "pic", "icon")} for r in st["moments"]], "picker")};\n'
    body = "  const [at, setAt] = useState(0);\n  const shown = MOMENTS[at];\n"
    if sizes:
        prelude += f"const SIZES = {_nx._js(sizes, 'sizes')};\n"
        body += f"  const [size, setSize] = useState(SIZES[{len(sizes) // 2}]);\n"
    if foot:
        lo, hi = int(sizes[0]), int(sizes[-1])
        cms = [round((lo / 1.5 - 1.5) * 2) / 2, round((hi / 1.5 - 1.5) * 2) / 2]
        mid = round((int(sizes[len(sizes) // 2]) / 1.5 - 1.5) * 2) / 2
        prelude += (f"const CM = [{cms[0]}, {cms[1]}];\n/** European size from the foot's length: 1.5 x (length + 1.5 cm of toe room). */\n"
                    f"const sizeOf = (cm: number) => String(Math.min({hi}, Math.max({lo}, Math.round(1.5 * (cm + 1.5)))));\n")
        body += f"  const [cm, setCm] = useState({mid});\n"
    return _nx._component(s, _nx._root(s, "s-buy", inner), client=True, prelude=prelude, body=body)


def _street_photos(s: Section, c: PageCopy) -> str:
    if c.lang != "vi":  # story pages are Creative, and Creative writes Vietnamese
        return _nx.BY_STRUCTURE["usp-strip"](s, c)
    inner = f'''        <div className="street-photos">
          <h2 className="t-h1">{{{_nx._js("Mang ra đường mới biết hợp", "street_title")}}}</h2>
          <img className="street-1" src="/photo/p17.webp" alt="Bạn nữ đi bộ dưới nắng sớm" width={{960}} height={{640}} loading="lazy" />
          <img className="street-2" src="/photo/p27.webp" alt="Đứng trên ván trượt giữa vạch kẻ đường" width={{960}} height={{680}} loading="lazy" />
          <img className="street-3" src="/photo/p25.webp" alt="Trượt ván dọc vỉa hè buổi trưa" width={{960}} height={{640}} loading="lazy" />
        </div>'''
    return _nx._component(s, _nx._root(s, "s-street", inner))


STEPS = [("Đặt chân lên tờ giấy", "Đứng thẳng, gót chạm tường, mang vớ bạn hay đi."),
         ("Vạch ở đầu ngón dài nhất", "Đo cả hai chân, lấy số của chân dài hơn."),
         ("So với thước bên dưới", "Nằm giữa hai size thì chọn size lớn hơn.")]


def _size_guide(s: Section, c: PageCopy) -> str:
    if c.lang != "vi":  # story pages are Creative, and Creative writes Vietnamese
        return _nx.BY_STRUCTURE["usp-strip"](s, c)
    sizes = (c.stage or {}).get("sizes") or FOOT_SIZES
    rule = [[v, f"{int(v) / 1.5 - 1.5:.1f}".replace(".", ",")] for v in sizes]
    inner = f'''        <div className="size-guide">
          <h2 className="t-h1">{{{_nx._js("Đo chân ở nhà", "guide_title")}}}</h2>
          <ol className="guide-steps">
            {{STEPS.map(([t, d]) => <li key={{t}}><h3 className="t-h4">{{t}}</h3><p className="t-body muted">{{d}}</p></li>)}}
          </ol>
          <table className="foot-rule">
            <caption className="t-body muted">Chiều dài bàn chân vừa với từng size, tính bằng cm. Mỗi mẫu giày có thể lệch một chút.</caption>
            <tbody>
              <tr><th scope="row">Size</th>{{RULE.map(([v]) => <td key={{v}}><strong>{{v}}</strong></td>)}}</tr>
              <tr><th scope="row">cm</th>{{RULE.map(([v, l]) => <td key={{v}}>{{l}}</td>)}}</tr>
            </tbody>
          </table>
        </div>'''
    return _nx._component(s, _nx._root(s, "s-guide", inner),
                          prelude=f"\nconst STEPS = {_nx._js(STEPS, 'steps')};\nconst RULE = {_nx._js(rule, 'rule')};\n")


RENDERERS = {"story-stage": _story_stage, "buy-picker": _buy_picker, "street-photos": _street_photos, "size-guide": _size_guide}


def credits(copy: PageCopy) -> str:
    st = copy.stage or {}
    return " ".join(x for x in (SHOE_CREDIT if st.get("sampleShoe") else "", STREET_CREDIT if st.get("foot") and st.get("ground") == "street" else "") if x)


STAGE_CSS = """
/* --- a page built on one idea: the stage, the picker, the street photos, the size guide (developer/story_stage.py) --- */
.stage { position: relative; color: var(--ink); background: linear-gradient(var(--top, #ff9648), var(--low, #ffcb96)); }
.stage-pin { position: sticky; top: 64px; height: calc(100svh - 64px); overflow: hidden; background: linear-gradient(var(--top, #ff9648), var(--low, #ffcb96) 66%); }
.stage-sun { position: absolute; left: var(--sx, 50%); top: var(--sy, 50%); width: var(--sr, 66vmin); aspect-ratio: 1; border-radius: 50%;
  background: var(--sun, #fff0d6); opacity: var(--so, 1); transform: translate(-50%, -50%); }
.stage-floor { position: absolute; inset: 68% 0 0; background: var(--floor, #6b4031); }
.is-ready .stage-floor { display: none; }
.stage-word { position: absolute; inset: 0 0 auto; top: 7svh; padding-inline: 16px; text-align: center; text-wrap: balance; font-family: var(--font-heading); font-weight: 600;
  font-size: var(--word-size); line-height: 1.12; letter-spacing: -0.04em; opacity: var(--word, 1); visibility: var(--word-seen, visible); transform: translateY(var(--rise, 0)); }
.stage canvas { position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0; transition: opacity 500ms var(--ease); }
.stage.is-ready canvas { opacity: 1; }
.stage canvas:focus-visible { outline: 3px solid var(--ink); outline-offset: -8px; }
.is-flat canvas { display: none; }
.moments { position: relative; margin-top: calc(64px - 100svh); }
.is-ready .moments { touch-action: pan-y; cursor: grab; user-select: none; }
.is-ready .moments:active { cursor: grabbing; }
.moment { height: 150svh; scroll-margin-top: 64px; }
.moment-in { position: sticky; top: 64px; height: calc(100svh - 64px); display: flex; padding: 32px clamp(20px, 5vw, 80px) 40px; max-width: 1600px; margin-inline: auto; color: var(--ink); }
.stage-foot { align-self: flex-end; width: 100%; display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 32px; color: var(--foot); }
.stage-lead { max-width: 32ch; font-size: var(--text-lead); line-height: 1.5; font-weight: 600; }
.stage-hint { justify-self: end; display: flex; gap: 8px; align-items: center; font-weight: 600; }
.lineup { position: absolute; left: 0; right: 0; bottom: 17%; display: flex; justify-content: center; align-items: flex-end; gap: clamp(8px, 2vw, 32px); padding-inline: clamp(20px, 5vw, 80px); }
.lineup:has(.drawn) { bottom: 32%; gap: 6vw; }
.lineup .art { width: auto; height: min(32svh, 26vw); object-fit: cover; }
.drawn { stroke-width: 0.7; }
.lineup .drawn { width: 18svh; height: 18svh; margin-bottom: -2.4svh; }
.tale { align-self: center; width: min(46%, 640px); }
.moment.is-right .tale { margin-left: auto; }
.moment.is-right .tale-pic { order: -1; }
.tale-when { font-size: var(--text-lead); font-weight: 600; }
.tale-name { font-family: var(--font-heading); font-weight: 600; font-size: var(--name-size); line-height: 1.08; letter-spacing: -0.035em; margin: 8px 0 24px; text-wrap: balance; }
.tale-line { font-size: var(--text-lead); line-height: 1.5; max-width: 32ch; }
.tale-deal { display: flex; flex-wrap: wrap; align-items: center; gap: 16px 24px; margin-top: 32px; }
.tale-price { font-family: var(--font-heading); font-weight: 600; font-size: var(--text-h3); white-space: nowrap; }
.tale-pic { flex: 1; align-self: center; display: flex; justify-content: center; }
.tale-pic .art { width: min(100%, 60svh); height: auto; object-fit: cover; }
.tale-pic.is-photo { position: absolute; top: 0; left: 50%; width: 50vw; height: 100%; }
.moment.is-right .tale-pic.is-photo { left: auto; right: 50%; }
.moment:has(.is-photo) .tale { width: min(42%, 600px); }
.tale-pic.is-photo .art { width: 100%; height: 100%; max-width: none; }
.tale-pic.is-drawn { align-self: flex-end; margin-bottom: calc((100svh - 64px) * 0.32 - 40px - 5.6svh); }
.tale-pic .drawn { width: 46svh; height: 46svh; }
.buy-pic { display: grid; place-items: center; } .buy-pic .drawn { width: 36svh; height: 36svh; }
.btn-sky { background: var(--ink); color: var(--paper); }
.btn-sky:hover { filter: brightness(1.25); }
.btn-sky:focus-visible { outline: 3px solid var(--ink); outline-offset: 3px; }
/* the header is part of the sky while the stage is on screen (0.999: an opaque bar over a canvas is misplaced in Chromium) */
.s-nav { transition: color 250ms var(--ease); }
/* the page ends after dark, whatever its theme: the footer reads its colours from these */
body:has(.stage) .s-footer { --bg-primary: oklch(17% 0.015 40); --bg-surface: oklch(22% 0.015 40); --bg-elevated: oklch(24% 0.015 40);
  --text-primary: oklch(96% 0.012 70); --text-secondary: oklch(80% 0.012 70); --text-muted: oklch(72% 0.012 70);
  --border-subtle: oklch(32% 0.015 40); --border-strong: oklch(62% 0.015 40); --danger: oklch(74% 0.14 27);
  background: var(--bg-primary); color: var(--text-primary); border-top: 0; }
body:has(.stage) .s-footer .footer-word::before { color: oklch(from var(--accent) max(l, 0.68) c h); }
body:has(.stage) .s-nav .container { max-width: 1600px; padding-inline: clamp(20px, 5vw, 80px); }
.s-nav[data-sky] { background: var(--sky-top); color: var(--sky-ink); border-bottom-color: transparent; backdrop-filter: none; opacity: 0.999; }
.s-nav[data-sky] .nav-link, .s-nav[data-sky] .nav-logo, .s-nav[data-sky] .icon-btn { color: inherit; }
.s-nav[data-sky] .icon-btn:hover { background: color-mix(in srgb, var(--sky-ink) 14%, transparent); }
.s-nav[data-sky] .nav-links.is-open, .s-nav[data-sky] .cart-pop { background: var(--bg-primary); color: var(--text-primary); }
@media (min-width: 1024px) { .s-nav[data-sky] .nav-links.is-open { background: none; color: inherit; } }
.buy-picker { display: grid; grid-template-columns: 5fr 7fr; column-gap: 48px; }
.buy-title { grid-column: 1 / -1; margin-bottom: 32px; }
.buy-names { grid-row: 2 / 4; margin: 0; padding: 0; list-style: none; }
.buy-name { display: flex; flex-wrap: wrap; width: 100%; min-height: 48px; align-items: baseline; justify-content: space-between; column-gap: 16px; padding: 8px 0; border: 0;
  background: none; color: var(--text-secondary); text-align: left; cursor: pointer; transition: color var(--duration) var(--ease), transform var(--duration) var(--ease); }
.buy-name span { font-family: var(--font-heading); font-weight: 600; font-size: var(--text-display); line-height: 1.12; letter-spacing: -0.03em; }
.buy-name small { font-size: var(--text-body); font-weight: 600; white-space: nowrap; }
.buy-name:hover { color: var(--text-primary); opacity: .82; }
.buy-name[aria-pressed="true"] { color: var(--text-primary); transform: translateX(16px); }
.buy-name[aria-pressed="true"] span { text-decoration: underline; text-decoration-color: var(--accent); text-decoration-thickness: 6px; text-underline-offset: 10px; }
.buy-pic img { width: 100%; max-width: min(640px, 48svh); min-width: min(100%, 400px); height: auto; margin-inline: auto; animation: buy-step 380ms var(--ease); }
@keyframes buy-step { from { transform: translateX(32px); } }
.buy-form { display: grid; gap: 16px; align-content: start; }
.buy-form > .btn { justify-self: stretch; }
.buy-form .size-row { grid-template-columns: repeat(8, minmax(0, 1fr)); }
.foot-range { display: block; }
.buy-form strong, .foot-rule strong, .foot-rule th { font-weight: 600; }
.foot-range input { width: 100%; height: 48px; margin: 0; appearance: none; background: none; cursor: pointer; }
.foot-range input::-webkit-slider-runnable-track { height: 4px; background: var(--text-primary); }
.foot-range input::-moz-range-track { height: 4px; background: var(--text-primary); }
.foot-range input::-webkit-slider-thumb { appearance: none; width: 32px; height: 32px; margin-top: -14px; border-radius: 50%; background: var(--bg-primary); border: 4px solid var(--text-primary); }
.foot-range input::-moz-range-thumb { width: 24px; height: 24px; border-radius: 50%; background: var(--bg-primary); border: 4px solid var(--text-primary); }
.foot-range input:hover { filter: brightness(.92); }
.foot-range input:hover::-webkit-slider-thumb { background: var(--accent); }
.street-photos { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 24px; }
.street-photos img { width: 100%; height: 100%; object-fit: cover; }
.street-photos h2 { grid-column: 1 / 8; align-self: end; max-width: 14ch; }
.street-1 { grid-column: 8 / 13; grid-row: 1 / 3; aspect-ratio: 4 / 5; object-position: 38% 50%; }
.street-2 { grid-column: 1 / 5; aspect-ratio: 1; object-position: 60% 40%; }
.street-photos .street-3 { grid-column: 5 / 8; aspect-ratio: 3 / 4; height: auto; align-self: start; object-position: 14% 50%; }
.size-guide { display: grid; grid-template-columns: 5fr 7fr; gap: 32px 48px; }
.guide-steps { margin: 0; padding: 0; list-style: none; display: grid; gap: 24px; }
.foot-rule { grid-column: 1 / -1; width: 100%; table-layout: fixed; border-collapse: collapse; text-align: center; font-variant-numeric: tabular-nums; }
.foot-rule caption { caption-side: bottom; text-align: left; padding-top: 16px; max-width: none; }
.foot-rule th, .foot-rule td { padding: 8px 0; }
.foot-rule tr:first-child > * { border-bottom: 4px solid var(--text-primary); }
.foot-rule tr:first-child td { position: relative; font-size: var(--text-h4); }
.foot-rule tr:first-child td::after { content: ""; position: absolute; left: 50%; bottom: 0; width: 2px; height: 12px; background: var(--text-primary); }
.foot-rule tr:first-child td { padding-bottom: 20px; }
@media (max-width: 859px) {
  .stage-word { top: 6svh; }
  .moment-in { padding: 16px 20px 24px; }
  .stage-foot { grid-template-columns: 1fr; gap: 16px; }
  .stage-hint { display: none; }
  .tale { align-self: flex-end; width: 100%; }
  .tale-name { font-size: min(calc(var(--name-size) * 1.6), 20vw); margin: 4px 0 8px; }
  .tale-deal { margin-top: 16px; } .tale-deal .btn { flex: 1; }
  .is-flat .moment-in { flex-direction: column; justify-content: flex-end; gap: 16px; }
  .is-flat .tale-pic, .moment.is-right .tale-pic { order: -1; flex: 0 1 auto; }
  .tale-pic.is-cut .art { width: auto; height: 40svh; max-width: 100%; }
  .tale-pic.is-photo, .moment.is-right .tale-pic.is-photo { left: 0; right: 0; width: 100%; height: 52svh; }
  .moment:has(.is-photo) .tale { width: 100%; }
  .tale-pic.is-drawn { align-self: center; margin-bottom: 4svh; } .tale-pic .drawn { width: 34svh; height: 34svh; }
  .lineup { bottom: 38%; } .lineup .art { height: 27vw; } .lineup .drawn { width: 20vw; height: 20vw; }
  .buy-picker, .size-guide { grid-template-columns: minmax(0, 1fr); gap: 16px; }
  .buy-names { grid-row: auto; } .buy-name[aria-pressed="true"] { transform: none; }
  .buy-title { margin-bottom: 0; } .buy-form .size-row { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .street-photos { grid-template-columns: 1fr 1fr; gap: 16px; }
  .street-photos h2, .street-1 { grid-column: 1 / -1; grid-row: auto; } .street-2 { grid-column: 1; } .street-photos .street-3 { grid-column: 2; }
  .foot-rule tr:first-child td { font-size: var(--text-body); } .foot-rule td, .foot-rule th { font-size: var(--text-caption); }
}
@media (prefers-reduced-motion: reduce) { .stage canvas, .buy-pic img { transition: none; animation: none; } }
"""

_nx.BY_STRUCTURE.update(RENDERERS)
_nx.BASE_CSS += STAGE_CSS
