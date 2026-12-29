/** Things drawn in code for a story page whose owner has no 3D file yet: each stands on y = 0, about 2 wide and 1.5 high. */
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

/** `tint`: its main colour; `at` of `of`: its place in the story (a stack goes down, a glass fills up); `mark`: words printed on it; `size`: 0..1. */
export type Prop = { kind: "made"; what: string; tint: string; accent: string; at: number; of: number; mark: string; variant: string; size: number };
export type Made = { body: THREE.Group; step?: (t: number, close: number) => void };

const TAU = Math.PI * 2;
const mat = (color: string | THREE.Color, roughness = 0.7, more: THREE.MeshPhysicalMaterialParameters = {}) => new THREE.MeshPhysicalMaterial({ color, roughness, metalness: 0, ...more });
const tone = (hex: string, l: number, s = 0) => { const c = new THREE.Color(hex), h = { h: 0, s: 0, l: 0 }; c.getHSL(h); return c.setHSL(h.h, Math.min(1, Math.max(0, h.s + s)), Math.min(1, Math.max(0, h.l + l))); };
const luma = (hex: string) => { const c = new THREE.Color(hex); return 0.3 * c.r + 0.59 * c.g + 0.11 * c.b; };
function random(seed: number) { let s = (seed * 7919 + 13) % 2147483647; return () => (s = (s * 16807) % 2147483647) / 2147483647; }
function add(g: THREE.Object3D, geo: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0) {
  const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); g.add(o); return o;
}
const slab = (w: number, h: number, d: number, r = 0.02) => new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.01, h / 2.01, d / 2.01));
function sheet(w: number, h: number, draw: (g: CanvasRenderingContext2D) => void) {
  const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d")!);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}
/** The page's own heading font, all its Vietnamese letters included, before any word is drawn on a thing. */
export const lettersReady = (words: string) => document.fonts.load(`600 48px ${face()}`, words).catch(() => []);
const face = () => getComputedStyle(document.querySelector(".stage-word") ?? document.body).fontFamily;
/** Words set as large as the box allows, on as many lines as they have words (two at most). */
function write(g: CanvasRenderingContext2D, text: string, x: number, y: number, w: number, h: number) {
  const words = text.split(" "), half = Math.ceil(words.length / 2), lines = words.length > 1 ? [words.slice(0, half).join(" "), words.slice(half).join(" ")] : words;
  let px = h / (lines.length * 1.25); g.textAlign = "center"; g.textBaseline = "middle"; g.font = `600 ${px}px ${face()}`;
  const wide = Math.max(...lines.map((l) => g.measureText(l).width)); if (wide > w) { px *= w / wide; g.font = `600 ${px}px ${face()}`; }
  lines.forEach((l, i) => g.fillText(l, x, y + (i - (lines.length - 1) / 2) * px * 1.25));
}

function papers(p: Prop): Made {
  const g = new THREE.Group(), r = random(p.at + 3), white = mat("#f3eee4", 0.95), ink = mat(p.tint, 0.6), dark = mat(tone(p.tint, -0.12), 0.6), clip = mat("#c9ccd2", 0.25, { metalness: 0.9 });
  const n = Math.max(1, Math.round(13 * (1 - p.at / Math.max(1, p.of - 0.2)))); let y = 0;
  for (let i = 0; i < n; i++) {
    const thick = 0.05 + r() * 0.07, folder = i % 3 === 0, w = 1.02 + r() * 0.06, group = new THREE.Group();
    if (folder) { add(group, slab(1.16, 0.014, 0.86), i % 2 ? dark : ink, 0, 0.007); add(group, slab(w, thick, 0.76, 0.006), white, 0, 0.014 + thick / 2); add(group, slab(1.16, 0.014, 0.86), i % 2 ? dark : ink, 0, thick + 0.021); add(group, slab(0.3, 0.016, 0.1), i % 2 ? dark : ink, 0.3, thick + 0.021, 0.46); }
    else for (let k = 0; k < 4; k++) add(group, slab(w - r() * 0.05, thick / 4, 0.74, 0.003), white, (r() - 0.5) * 0.04, thick / 8 + (k * thick) / 4, (r() - 0.5) * 0.04);
    group.position.set((r() - 0.5) * 0.12, y, (r() - 0.5) * 0.08); group.rotation.y = (r() - 0.5) * 0.24; g.add(group); y += thick + (folder ? 0.03 : 0.003);
  }
  const page = sheet(512, 370, (c) => { c.fillStyle = "#fbf8f1"; c.fillRect(0, 0, 512, 370); c.fillStyle = p.tint; c.fillRect(36, 34, 150, 16); c.fillStyle = "#c9c4b8"; for (let i = 0; i < 9; i++) c.fillRect(36, 80 + i * 28, 440 - (i % 3) * 60, 7); });
  const top = add(g, new THREE.PlaneGeometry(1.0, 0.72), new THREE.MeshStandardMaterial({ map: page, roughness: 0.95 }), 0, y + 0.004); top.rotation.x = -Math.PI / 2; top.rotation.z = 0.06;
  const pen = new THREE.Group(); add(pen, new THREE.CylinderGeometry(0.02, 0.02, 0.5, 20), ink); add(pen, new THREE.ConeGeometry(0.02, 0.07, 20), clip, 0, -0.285).rotation.x = Math.PI; add(pen, new THREE.CylinderGeometry(0.021, 0.021, 0.04, 20), clip, 0, 0.1);
  pen.rotation.set(Math.PI / 2, 0, 0.7); pen.position.set(0.12, y + 0.028, 0.06); g.add(pen); return { body: g };
}

const POTS: Record<string, [number, number][]> = {
  jug: [[0, 0], [0.28, 0], [0.3, 0.04], [0.46, 0.3], [0.54, 0.62], [0.46, 0.92], [0.24, 1.1], [0.17, 1.2], [0.19, 1.32], [0.26, 1.4], [0.23, 1.4], [0.15, 1.3], [0.13, 1.2]],
  vase: [[0, 0], [0.24, 0], [0.26, 0.05], [0.25, 0.14], [0.36, 0.5], [0.52, 0.9], [0.5, 1.1], [0.3, 1.24], [0.2, 1.3], [0.24, 1.44], [0.21, 1.44], [0.16, 1.32]],
  jar: [[0, 0], [0.42, 0], [0.45, 0.05], [0.58, 0.36], [0.62, 0.66], [0.52, 0.94], [0.36, 1.04], [0.35, 1.12], [0.4, 1.17], [0.36, 1.17], [0.31, 1.1], [0.32, 1.02]],
  free: [[0, 0], [0.34, 0], [0.5, 0.14], [0.52, 0.34], [0.3, 0.56], [0.2, 0.7], [0.36, 0.9], [0.42, 1.08], [0.26, 1.26], [0.14, 1.42], [0.11, 1.42], [0.2, 1.24]],
};
function pot(p: Prop): Made {
  const g = new THREE.Group(), shape = POTS[p.variant] ?? POTS[["jug", "vase", "jar", "free"][p.at % 4]];
  const line = new THREE.SplineCurve(shape.map(([x, y]) => new THREE.Vector2(x, y))).getPoints(110).map((v) => new THREE.Vector2(Math.max(0, v.x), Math.max(0, v.y)));
  const pale = luma(p.tint) > 0.72, blue = "#234a9c", rough = p.variant === "jar", r = random(p.at + 5);
  const skin = sheet(2048, 1024, (c) => {
    c.fillStyle = p.tint; c.fillRect(0, 0, 2048, 1024);
    for (let i = 0; i < 2600; i++) { c.fillStyle = `rgba(${r() > 0.5 ? "255,255,255" : "40,25,15"},${r() * 0.07})`; c.beginPath(); c.arc(r() * 2048, r() * 1024, 1 + r() * 7, 0, TAU); c.fill(); }
    if (pale) { // cobalt on white: bands, a scroll of leaves, a row of petals at the foot
      c.strokeStyle = c.fillStyle = blue; c.lineCap = "round";
      for (const [y, w] of [[250, 7], [270, 3], [690, 3], [710, 8], [905, 6]]) c.fillRect(0, y, 2048, w);
      c.lineWidth = 9; c.beginPath(); for (let x = 0; x <= 2048; x += 8) c.lineTo(x, 480 + Math.sin((x / 2048) * TAU * 4) * 90); c.stroke();
      for (let i = 0; i < 32; i++) { const x = i * 64 + 32, a = (x / 2048) * TAU * 4, y = 480 + Math.sin(a) * 90; c.save(); c.translate(x, y); c.rotate((i % 2 ? 1 : -1) * 1.15 + Math.cos(a) * 0.5); c.beginPath(); c.ellipse(0, i % 2 ? 46 : -46, 15, 38, 0, 0, TAU); c.fill(); c.restore(); }
      for (let i = 0; i < 4; i++) { const x = i * 512 + 128 + 256 * 0; for (let k = 0; k < 9; k++) { c.save(); c.translate(x, 500); c.rotate((k / 9) * TAU); c.beginPath(); c.ellipse(0, -44, 14, 30, 0, 0, TAU); c.fill(); c.restore(); } c.fillStyle = p.tint; c.beginPath(); c.arc(x, 500, 15, 0, TAU); c.fill(); c.fillStyle = blue; }
      c.lineWidth = 6; for (let i = 0; i < 32; i++) { c.beginPath(); c.ellipse(i * 64 + 32, 905, 26, 130, 0, Math.PI, TAU); c.stroke(); }
    } else if (rough) { c.strokeStyle = "rgba(255,235,205,.42)"; c.lineWidth = 7; for (let i = 0; i < 26; i++) { const x = i * 78.8; c.beginPath(); c.moveTo(x, 640); c.lineTo(x + 39, 400); c.lineTo(x + 78, 640); c.stroke(); } c.fillStyle = "rgba(255,235,205,.42)"; for (const y of [370, 664]) c.fillRect(0, y, 2048, 8); }
  });
  skin.wrapS = THREE.RepeatWrapping;
  add(g, new THREE.LatheGeometry(line, 128), new THREE.MeshPhysicalMaterial({ map: skin, roughness: rough ? 0.55 : 0.24, clearcoat: rough ? 0.2 : 0.9, clearcoatRoughness: 0.18, side: THREE.DoubleSide }));
  if (p.variant === "jug" || (!POTS[p.variant] && p.at % 4 === 0)) { const m = new THREE.MeshPhysicalMaterial({ color: p.tint, roughness: 0.24, clearcoat: 0.9 }); add(g, new THREE.TubeGeometry(new THREE.CatmullRomCurve3([[0.19, 1.24, 0], [0.5, 1.26, 0], [0.62, 0.98, 0], [0.5, 0.72, 0]].map((v) => new THREE.Vector3(...(v as [number, number, number])))), 40, 0.045, 14), m); }
  return { body: g };
}

function pouch(p: Prop): Made {
  const g = new THREE.Group(), W = 0.98, H = 1.42, geo = new THREE.PlaneGeometry(W, H, 40, 60), back = new THREE.PlaneGeometry(W, H, 40, 60), pale = luma(p.tint) > 0.45, ink = pale ? "#1c1410" : "#fbf3e6";
  const bulge = (q: THREE.BufferGeometry, side: number) => { const a = q.attributes.position; for (let i = 0; i < a.count; i++) { const x = a.getX(i) / (W / 2), y = a.getY(i) / H + 0.5; const deep = 0.23 * Math.pow(Math.max(0, 1 - x * x), 0.42) * Math.pow(Math.max(0, 1 - Math.pow(y, 2.6)), 0.7); a.setZ(i, side * (deep + 0.004 * Math.sin(x * 9 + y * 14) * (1 - y * 0.4))); a.setX(i, a.getX(i) * (1 - 0.03 * (1 - y))); } q.computeVertexNormals(); };
  bulge(geo, 1); bulge(back, -1); const ix = back.index!; for (let i = 0; i < ix.count; i += 3) { const a = ix.getX(i); ix.setX(i, ix.getX(i + 1)); ix.setX(i + 1, a); } back.computeVertexNormals();
  const front = sheet(1024, 1484, (c) => {
    c.fillStyle = p.tint; c.fillRect(0, 0, 1024, 1484); c.fillStyle = `#${tone(p.tint, pale ? -0.1 : 0.1).getHexString()}`;
    for (let k = 0; k < 4; k++) { c.beginPath(); c.moveTo(0, 1484); for (let x = 0; x <= 1024; x += 16) c.lineTo(x, 1010 + k * 110 + Math.sin(x / (150 + k * 40) + k * 2 + p.at) * (54 - k * 6)); c.lineTo(1024, 1484); c.globalAlpha = 0.45; c.fill(); }
    c.globalAlpha = 1; c.fillStyle = ink; write(c, p.mark, 512, 560, 800, 420); c.fillRect(112, 250, 800, 5); c.fillRect(112, 850, 800, 5); c.fillStyle = "rgba(0,0,0,.14)"; c.fillRect(0, 96, 1024, 6); c.fillRect(0, 116, 1024, 4);
  });
  add(g, geo, new THREE.MeshPhysicalMaterial({ map: front, roughness: 0.62, sheen: 0.3 }), 0, H / 2); add(g, back, mat(p.tint, 0.62), 0, H / 2); add(g, slab(W * 0.99, 0.1, 0.02), mat(tone(p.tint, -0.05), 0.55), 0, H - 0.05);
  add(g, new THREE.CylinderGeometry(0.035, 0.035, 0.012, 24), mat(tone(p.tint, -0.18), 0.5), 0, H * 0.84, 0.1).rotation.x = Math.PI / 2;
  const bean = new THREE.SphereGeometry(0.06, 20, 14), m = mat("#3a2015", 0.45, { clearcoat: 0.3 }), r = random(p.at + 9);
  for (let i = 0; i < 11; i++) { const a = r() * TAU, d = 0.52 + r() * 0.42, b = new THREE.Group(); const o = add(b, bean, m); o.scale.set(1, 0.62, 0.72); const cut = add(b, new THREE.TorusGeometry(0.052, 0.006, 6, 20, Math.PI), mat("#1a0d08", 0.9), 0, 0.012); cut.scale.y = 0.62; b.position.set(Math.cos(a) * d, 0.036, Math.sin(a) * d * 0.7 + 0.16); b.rotation.y = r() * TAU; g.add(b); }
  return { body: g };
}

function cup(p: Prop): Made {
  const g = new THREE.Group(), fill = 0.36 + 0.6 * ((p.at + 1) / p.of), H = 1.18, rad = (y: number) => 0.34 + (y / H) * 0.12, top = 0.05 + fill * (H - 0.14), r = random(p.at + 2);
  const drink = sheet(512, 512, (c) => { const a = c.createLinearGradient(0, 0, 0, 512); a.addColorStop(0, `#${tone(p.tint, 0.16).getHexString()}`); a.addColorStop(0.4, p.tint); a.addColorStop(1, `#${tone(p.tint, -0.12).getHexString()}`); c.fillStyle = a; c.fillRect(0, 0, 512, 512); c.globalAlpha = 0.28; for (let i = 0; i < 9; i++) { c.fillStyle = `#${tone(p.tint, i % 2 ? 0.2 : -0.16).getHexString()}`; c.beginPath(); c.ellipse(r() * 512, 80 + r() * 300, 26 + r() * 40, 90 + r() * 110, r() - 0.5, 0, TAU); c.fill(); } });
  add(g, new THREE.CylinderGeometry(rad(top) - 0.02, rad(0.05) - 0.02, top - 0.04, 64), new THREE.MeshPhysicalMaterial({ map: drink, roughness: 0.35 }), 0, (top + 0.04) / 2).rotation.y = Math.PI;
  add(g, new THREE.CylinderGeometry(rad(H), rad(0), H, 64, 1, true), new THREE.MeshPhysicalMaterial({ color: "#ffffff", transparent: true, opacity: 0.2, roughness: 0.05, clearcoat: 1, side: THREE.DoubleSide, depthWrite: false }), 0, H / 2).renderOrder = 3;
  const lid = mat("#ffffff", 0.1, { transparent: true, opacity: 0.42, clearcoat: 1, depthWrite: false }); add(g, new THREE.TorusGeometry(rad(H), 0.018, 14, 72), mat("#ffffff", 0.3), 0, H).rotation.x = Math.PI / 2; const dome = add(g, new THREE.SphereGeometry(rad(H), 48, 20, 0, TAU, 0, Math.PI / 2), lid, 0, H); dome.scale.y = 0.42; dome.renderOrder = 4;
  const straw = add(g, new THREE.CylinderGeometry(0.036, 0.036, 1.5, 24), mat(p.accent, 0.4, { clearcoat: 0.6 }), 0.1, 0.96, 0); straw.rotation.z = -0.16;
  const pearl = mat("#1d100c", 0.18, { clearcoat: 1 }); for (let i = 0; i < (p.variant === "pearls" ? 46 : 0); i++) { const a = r() * TAU, d = Math.sqrt(r()) * 0.05 + 0.29; add(g, new THREE.SphereGeometry(0.044, 18, 14), pearl, Math.cos(a) * d, 0.07 + r() * 0.2, Math.sin(a) * d); }
  const flesh = mat(`#${tone(p.tint, 0.1).getHexString()}`, 0.3, { clearcoat: 1 }); for (let i = 0; i < (p.variant === "fruit" ? 11 : 0); i++) { const a = (i / 11) * TAU + r() * 0.3, s = add(g, new THREE.TorusGeometry(0.075, 0.032, 14, 24, Math.PI), flesh, Math.cos(a) * 0.31, 0.1 + r() * 0.16, Math.sin(a) * 0.31); s.rotation.set(r() * 0.5, Math.PI / 2 - a, r() * 3); }
  const label = sheet(768, 384, (c) => { c.fillStyle = "#ffffff"; c.fillRect(0, 0, 768, 384); c.fillStyle = p.accent; c.fillRect(0, 0, 768, 30); c.fillStyle = "#24140f"; write(c, p.mark, 384, 208, 660, 270); });
  add(g, new THREE.CylinderGeometry(rad(0.76) + 0.006, rad(0.42) + 0.006, 0.34, 48, 1, true, -0.85, 1.7), new THREE.MeshStandardMaterial({ map: label, roughness: 0.8 }), 0, 0.59).renderOrder = 5;
  g.scale.setScalar(0.88); const w = new THREE.Group(); w.add(g); return { body: w };
}

function cloth(p: Prop): Made {
  const g = new THREE.Group(), wood = mat("#7d5b3d", 0.8), H = 1.66, W = p.variant === "trousers" ? 0.98 : 1.3, L = p.variant === "top" ? 0.98 : 1.36;
  for (const x of [-0.86, 0.86]) add(g, new THREE.CylinderGeometry(0.026, 0.034, H, 20), wood, x, H / 2); add(g, new THREE.CylinderGeometry(0.02, 0.02, 1.9, 16), wood, 0, H - 0.05).rotation.z = Math.PI / 2;
  const weave = sheet(256, 256, (c) => { c.fillStyle = "#fff"; c.fillRect(0, 0, 256, 256); for (let i = 0; i < 256; i += 2) { c.fillStyle = `rgba(90,70,50,${0.05 + (i % 6) * 0.012})`; c.fillRect(i, 0, 1, 256); c.fillRect(0, i, 256, 1); } }); weave.wrapS = weave.wrapT = THREE.RepeatWrapping; weave.repeat.set(7, 8);
  const m = new THREE.MeshPhysicalMaterial({ color: p.tint, map: weave, bumpMap: weave, bumpScale: 0.6, roughness: 0.92, sheen: 0.6, side: THREE.DoubleSide }), wide = p.variant === "trousers" ? [[-0.25, 0.48], [0.25, 0.48]] : [[0, W]], panels: { a: THREE.BufferAttribute; home: Float32Array; geo: THREE.PlaneGeometry }[] = [];
  for (const [x, w] of wide) { const geo = new THREE.PlaneGeometry(w, L, 48, 48), a = geo.attributes.position as THREE.BufferAttribute; add(g, geo, m, x, H - 0.05 - L / 2, 0.02); panels.push({ a, home: Float32Array.from(a.array), geo }); }
  for (const x of [-W / 2 + 0.08, 0, W / 2 - 0.08]) add(g, slab(0.035, 0.12, 0.05), wood, x, H - 0.05, 0.03);
  const step = (t: number) => panels.forEach(({ a, home, geo }, k) => { for (let i = 0; i < a.count; i++) { const x = home[i * 3], y = home[i * 3 + 1], free = Math.pow(Math.max(0, 0.5 - y / L), 1.35), wave = Math.sin(x * 4.6 + t * 1.9 + p.at * 1.7 + k) * 0.13 + Math.sin(x * 9 - t * 2.6 + y * 3) * 0.045; a.setZ(i, free * (0.34 + wave * 2 + Math.sin(t * 0.8 + p.at) * 0.14) + Math.sin(x * 15) * 0.02); a.setX(i, x * (1 + free * 0.09)); a.setY(i, y + free * free * 0.13); } a.needsUpdate = true; geo.computeVertexNormals(); });
  step(0.6); return { body: g, step };
}

function house(p: Prop): Made {
  const g = new THREE.Group(), r = random(p.at * 3 + 4), wall = mat(p.tint, 0.95), trim = mat(tone(p.tint, 0.14), 0.9), wood = mat("#4b3428", 0.75), iron = mat("#22201f", 0.5, { metalness: 0.5 }), floors = 2 + (p.at % 2), W = 1.0, fh = 0.66, lamp = new THREE.MeshStandardMaterial({ color: "#ffcf87", emissive: "#ffb04d", emissiveIntensity: 0.6, roughness: 0.6 }), k = 1.5 / (floors * fh + 0.14);
  add(g, slab(W, floors * fh, 0.8, 0.012), wall, 0, (floors * fh) / 2, -0.4);
  for (let f = 0; f < floors; f++) {
    const y = f * fh; if (f) add(g, slab(W + 0.06, 0.045, 0.9), trim, 0, y, -0.38);
    if (!f) { add(g, slab(0.36, 0.5, 0.05), wood, -0.24, 0.25, 0.01); add(g, slab(0.36, 0.36, 0.03), lamp, 0.23, 0.33, 0.005); for (let i = 0; i < 5; i++) add(g, slab(0.012, 0.36, 0.02), iron, 0.07 + i * 0.08, 0.33, 0.03);
      const awn = add(g, slab(1.08, 0.02, 0.4), mat(p.accent, 0.8), 0, 0.6, 0.2); awn.rotation.x = 0.34; for (let i = 0; i < 6; i++) { const s = add(g, slab(0.09, 0.022, 0.402), mat("#f5ecdc", 0.85), -0.45 + i * 0.18, 0.602, 0.2); s.rotation.x = 0.34; } }
    else { for (const x of [-0.24, 0.24]) { add(g, slab(0.28, 0.4, 0.03), r() > 0.25 ? lamp : wood, x, y + 0.32, 0.005); for (const e of [-1, 1]) { const s = add(g, slab(0.14, 0.42, 0.018), wood, x + e * 0.2, y + 0.32, 0.05); s.rotation.y = e * -0.7; } }
      add(g, slab(W + 0.02, 0.04, 0.28), trim, 0, y + 0.03, 0.13); add(g, slab(W, 0.014, 0.014), iron, 0, y + 0.25, 0.26); for (let i = 0; i < 15; i++) add(g, slab(0.01, 0.22, 0.01), iron, -W / 2 + 0.02 + i * 0.069, y + 0.14, 0.26);
      for (let i = 0; i < 2; i++) { const x = -0.36 + r() * 0.7; add(g, new THREE.CylinderGeometry(0.05, 0.038, 0.08, 16), mat("#a4532f", 0.9), x, y + 0.09, 0.19); for (let q = 0; q < 7; q++) { const leaf = add(g, new THREE.SphereGeometry(0.045, 8, 6), mat("#476b3a", 0.9), x + (r() - 0.5) * 0.11, y + 0.16 + r() * 0.09, 0.19 + (r() - 0.5) * 0.09); leaf.scale.y = 1.5; } } }
  }
  add(g, slab(W + 0.08, 0.07, 0.9), trim, 0, floors * fh + 0.02, -0.38); add(g, slab(0.24, 0.13, 0.24), mat("#9fa8a8", 0.4, { metalness: 0.6 }), 0.22, floors * fh + 0.12, -0.4);
  const w = new THREE.Group(); g.scale.setScalar(k); w.add(g); return { body: w, step: (_t, close) => { lamp.emissiveIntensity = 0.5 + close * 1.6 * ((p.at + 1) / p.of); } };
}

function gig(p: Prop): Made {
  const g = new THREE.Group(), black = mat("#17161a", 0.45), steel = mat("#b9bcc4", 0.25, { metalness: 0.9 }), body = mat(p.tint, 0.35, { clearcoat: 0.8 });
  add(g, new THREE.CylinderGeometry(1.08, 1.14, 0.12, 72), black, 0, 0.06); add(g, new THREE.TorusGeometry(1.09, 0.014, 10, 96), new THREE.MeshStandardMaterial({ color: p.tint, emissive: p.tint, emissiveIntensity: 1.6 }), 0, 0.12).rotation.x = Math.PI / 2;
  const mic = (x: number, z: number, h: number) => { add(g, new THREE.CylinderGeometry(0.14, 0.15, 0.02, 32), black, x, 0.13, z); add(g, new THREE.CylinderGeometry(0.01, 0.01, h, 12), steel, x, 0.12 + h / 2, z); const m = new THREE.Group(); add(m, new THREE.CylinderGeometry(0.026, 0.018, 0.17, 20), black); add(m, new THREE.SphereGeometry(0.045, 24, 18), steel, 0, 0.11); m.position.set(x, 0.14 + h, z); m.rotation.x = 0.7; g.add(m); };
  const guitar = (electric: boolean) => { const q = new THREE.Group(), s = new THREE.Shape(); s.moveTo(0, -0.34); s.bezierCurveTo(0.34, -0.34, 0.33, 0, 0.17, 0.06); s.bezierCurveTo(0.27, 0.13, electric ? 0.3 : 0.23, electric ? 0.36 : 0.33, electric ? 0.17 : 0, electric ? 0.36 : 0.33); if (electric) { s.lineTo(0.07, 0.22); s.lineTo(-0.07, 0.22); s.lineTo(-0.13, 0.31); } s.bezierCurveTo(electric ? -0.27 : -0.23, 0.33, -0.27, 0.13, -0.17, 0.06); s.bezierCurveTo(-0.33, 0, -0.34, -0.34, 0, -0.34);
      add(q, new THREE.ExtrudeGeometry(s, { depth: electric ? 0.05 : 0.11, bevelSize: 0.014, bevelThickness: 0.014, bevelSegments: 4, curveSegments: 40 }), body); const z = electric ? 0.075 : 0.135; if (!electric) add(q, new THREE.CircleGeometry(0.075, 40), black, 0, 0.1, z - 0.008); else for (const y of [0.0, 0.12]) add(q, slab(0.17, 0.045, 0.02), black, 0, y, z - 0.005);
      add(q, slab(0.055, 0.74, 0.03), mat("#3b241a", 0.6), 0, 0.53, z - 0.01); add(q, slab(0.09, 0.17, 0.028), body, 0, 0.96, z - 0.014); add(q, slab(0.16, 0.03, 0.03), black, 0, -0.14, z); for (let i = 0; i < 6; i++) add(q, new THREE.CylinderGeometry(0.0016, 0.0016, 1.08, 5), steel, -0.02 + i * 0.008, 0.4, z + 0.012); return q; };
  const amp = (x: number, z: number) => { add(g, slab(0.52, 0.5, 0.26, 0.03), black, x, 0.37, z); add(g, slab(0.46, 0.34, 0.02), mat("#4a4750", 1), x, 0.33, z + 0.13); for (let i = 0; i < 5; i++) add(g, new THREE.CylinderGeometry(0.014, 0.014, 0.02, 14), steel, x - 0.16 + i * 0.08, 0.56, z + 0.135).rotation.x = Math.PI / 2; };
  if (p.variant === "keys") { add(g, slab(1.2, 0.12, 0.36, 0.03), body, 0, 0.78, 0); for (let i = 0; i < 24; i++) add(g, slab(0.043, 0.03, 0.22, 0.004), mat("#f6f3ec", 0.3), -0.54 + i * 0.047, 0.85, 0.05); for (let i = 0; i < 24; i++) if (![2, 6].includes(i % 7)) add(g, slab(0.026, 0.035, 0.13, 0.004), black, -0.516 + i * 0.047, 0.876, 0.0); for (const e of [-1, 1]) for (const f of [-1, 1]) { const l = add(g, new THREE.CylinderGeometry(0.018, 0.018, 0.82, 12), steel, e * 0.3, 0.44, 0); l.rotation.z = f * 0.72; } mic(0, 0.34, 0.92); }
  else if (p.variant === "drums") { const kick = add(g, new THREE.CylinderGeometry(0.31, 0.31, 0.34, 48), body, 0, 0.44, 0); kick.rotation.x = Math.PI / 2; add(g, new THREE.CircleGeometry(0.29, 48), mat("#f3eee4", 0.7), 0, 0.44, 0.175); for (const [x, y, z, s] of [[-0.25, 0.86, 0, 0.17], [0.2, 0.87, 0, 0.17], [0.56, 0.52, 0.12, 0.22], [-0.56, 0.6, 0.18, 0.19]]) { add(g, new THREE.CylinderGeometry(s, s, 0.2, 40), body, x, y, z).rotation.x = 0.2; const t = add(g, new THREE.CylinderGeometry(s * 1.01, s * 1.01, 0.018, 40), mat("#f3eee4", 0.7), x, y + 0.1, z + 0.02); t.rotation.x = 0.2; } for (const [x, y] of [[-0.72, 1.18], [0.7, 1.24]]) { add(g, new THREE.CylinderGeometry(0.01, 0.01, y - 0.12, 10), steel, x, (y + 0.12) / 2, -0.1); add(g, new THREE.CylinderGeometry(0.24, 0.24, 0.008, 48), mat("#d3a441", 0.25, { metalness: 0.9 }), x, y, -0.1).rotation.z = x * 0.25; } }
  else { const electric = p.variant === "electric" || (p.variant !== "acoustic" && p.at % 2 === 1), q = guitar(electric); q.scale.setScalar(1.08); q.position.set(-0.24, 0.5, 0.12); q.rotation.set(-0.16, 0.2, 0.1); g.add(q); amp(0.44, -0.2); mic(0.36, 0.42, 1.02); }
  return { body: g };
}
/** The light over a gig: beams that sweep slowly, off in the opening, where they would cross the big word. */
function beams(g: THREE.Group, p: Prop) {
  const list: THREE.Mesh[] = []; for (let i = 0; i < 3; i++) { const geo = new THREE.ConeGeometry(0.72, 3.6, 48, 1, true); geo.translate(0, -1.8, 0); const b = new THREE.Mesh(geo, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { c: { value: new THREE.Color(i === 1 ? p.tint : p.accent) }, o: { value: 0 } }, vertexShader: "varying vec2 q; void main(){ q = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }", fragmentShader: "varying vec2 q; uniform vec3 c; uniform float o; void main(){ gl_FragColor = vec4(c, o * pow(q.y, 1.7) * .5); }" })); b.position.set((i - 1) * 1.15, 3.45, -0.5); b.renderOrder = 2; g.add(b); list.push(b); }
  return (t: number, close: number) => list.forEach((b, i) => { b.rotation.z = (i - 1) * -0.3 + Math.sin(t * 0.5 + i * 2) * 0.12; (b.material as THREE.ShaderMaterial).uniforms.o.value = close; });
}

function track(p: Prop): Made {
  const g = new THREE.Group(), run = mat("#b5482f", 0.95), white = mat("#f7f3ea", 0.8), post = mat("#1d1f22", 0.5), geo = slab(2.3, 0.04, 3.4, 0.012); add(g, geo, run, 0, 0.02, -0.3);
  for (let i = 0; i < 5; i++) add(g, slab(0.028, 0.006, 3.4, 0.003), white, -1 + i * 0.5, 0.043, -0.3); for (let i = 0; i < 20; i++) for (let k = 0; k < 2; k++) if ((i + k) % 2) add(g, slab(0.1, 0.006, 0.1, 0.002), white, -0.95 + i * 0.1, 0.044, 0.1 + k * 0.1);
  for (const x of [-1, 1]) { add(g, slab(0.09, 1.16, 0.09, 0.02), post, x, 0.6, 0); add(g, slab(0.26, 0.05, 0.4, 0.02), post, x, 0.05, 0); }
  const pale = luma(p.tint) > 0.5, sign = sheet(1536, 384, (c) => { c.fillStyle = p.tint; c.fillRect(0, 0, 1536, 384); c.fillStyle = pale ? "#14160f" : "#ffffff"; write(c, p.mark, 768, 200, 1300, 300); c.fillStyle = pale ? "#14160f" : "#ffffff"; for (let i = 0; i < 52; i++) if (i % 2) c.fillRect(i * 30, 0, 30, 22); });
  add(g, slab(2.12, 0.46, 0.08, 0.02), mat(tone(p.tint, -0.08), 0.6), 0, 1.26, 0); for (const e of [1, -1]) { const f = add(g, new THREE.PlaneGeometry(2.1, 0.44), new THREE.MeshStandardMaterial({ map: sign, roughness: 0.7 }), 0, 1.26, e * 0.043); if (e < 0) f.rotation.y = Math.PI; }
  for (let i = 0; i < 4; i++) for (const x of [-1.05, 1.05]) { const z = 1.1 - i * 0.75; add(g, new THREE.ConeGeometry(0.07, 0.2, 24), mat(p.accent, 0.6), x, 0.14, z); add(g, slab(0.18, 0.02, 0.18, 0.008), mat(p.accent, 0.6), x, 0.05, z); }
  g.scale.setScalar(0.8); // the words stand beside it
  const w = new THREE.Group(); w.add(g); return { body: w };
}

function shelf(p: Prop): Made {
  const g = new THREE.Group(), frame = mat("#d9dde2", 0.35, { metalness: 0.5 }), r = random(p.at * 11 + 6), paints = [p.tint, p.accent, "#f2c14e", "#e4572e", "#f4efe6", "#4f7cac"].map((c) => mat(c, 0.5, { clearcoat: 0.3 }));
  for (const x of [-0.92, 0.92]) for (const z of [-0.2, 0.2]) add(g, slab(0.045, 1.5, 0.045, 0.01), frame, x, 0.75, z); add(g, slab(1.84, 1.46, 0.015, 0.004), mat("#aab1ba", 0.6), 0, 0.76, -0.22);
  const full = [0.95, 0.4, 0.75, 1][p.at % 4];
  for (let f = 0; f < 4; f++) { const y = 0.08 + f * 0.38; add(g, slab(1.84, 0.03, 0.44, 0.008), frame, 0, y); add(g, slab(1.84, 0.05, 0.012, 0.004), mat(p.tint, 0.5), 0, y, 0.225); if (f === 3) continue;
    let x = -0.8; const kind = (f + p.at) % 3; while (x < 0.78) { const w = [0.13, 0.2, 0.16][kind], h = [0.24, 0.2, 0.27][kind] - r() * 0.02, m = paints[(Math.floor((x + 1) * 2.4) + f * 2) % paints.length]; if (r() < full) for (const z of [0.09, -0.09]) { if (kind === 1) add(g, slab(w * 0.94, h, 0.16, 0.012), m, x + w / 2, y + 0.015 + h / 2, z); else { add(g, new THREE.CylinderGeometry(w * 0.44, w * 0.44, h * (kind ? 0.72 : 1), 26), m, x + w / 2, y + 0.015 + (h * (kind ? 0.72 : 1)) / 2, z); if (kind) add(g, new THREE.CylinderGeometry(w * 0.16, w * 0.34, h * 0.28, 20), paints[4], x + w / 2, y + 0.015 + h * 0.86, z); else add(g, new THREE.CylinderGeometry(w * 0.445, w * 0.445, h * 0.4, 26), paints[4], x + w / 2, y + 0.015 + h * 0.5, z); } } x += w + 0.012; } }
  const ray = new THREE.Mesh(new THREE.PlaneGeometry(0.5, 1.5), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, uniforms: { c: { value: new THREE.Color(p.tint) }, o: { value: 1 } }, vertexShader: "varying vec2 q; void main(){ q = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }", fragmentShader: "varying vec2 q; uniform vec3 c; uniform float o; void main(){ gl_FragColor = vec4(c, o * (pow(q.x, 3.) * .55 + smoothstep(.97, 1., q.x))); }" })); ray.position.set(0, 0.76, 0.27); ray.renderOrder = 4; g.add(ray);
  const phone = new THREE.Group(), view = sheet(264, 550, (c) => { c.fillStyle = "#0b1514"; c.fillRect(0, 0, 264, 550); c.strokeStyle = p.tint; c.lineWidth = 9; c.lineCap = "round"; for (const [x, y, a, b] of [[34, 120, 1, 1], [230, 120, -1, 1], [34, 400, 1, -1], [230, 400, -1, -1]]) { c.beginPath(); c.moveTo(x + a * 44, y); c.lineTo(x, y); c.lineTo(x, y + b * 44); c.stroke(); } for (let i = 0; i < 9; i++) { c.fillStyle = p.tint; c.beginPath(); c.roundRect(62 + (i % 3) * 50, 160 + Math.floor(i / 3) * 74, 38, 52, 8); c.fill(); } c.beginPath(); c.arc(132, 478, 26, 0, TAU); c.fillStyle = "#ffffff"; c.fill(); }), glass = new THREE.MeshStandardMaterial({ color: "#ffffff", map: view, emissive: "#ffffff", emissiveMap: view, emissiveIntensity: 0.55, roughness: 0.2 }); add(phone, slab(0.3, 0.6, 0.03, 0.03), mat("#15171a", 0.3, { metalness: 0.4 })); add(phone, new THREE.PlaneGeometry(0.265, 0.55), glass, 0, 0, 0.017); phone.position.set(0.5, 0.62, 0.72); phone.rotation.y = 0.25; g.add(phone);
  const w = new THREE.Group(); w.add(g); return { body: w, step: (t, close) => { const x = Math.sin(t * 0.9) * 0.68; ray.position.x = x; phone.position.x = x + 0.24; (ray.material as THREE.ShaderMaterial).uniforms.o.value = 0.35 + close * 0.65; } };
}

function planet(p: Prop): Made {
  const g = new THREE.Group(), R = 0.34 + 0.4 * p.size, r = random(p.at + 21), gas = p.variant === "gas" || p.variant === "ring", W = 1024, Hh = 512;
  const waves = Array.from({ length: 46 }, () => ({ a: Math.round(1 + r() * 9), b: 1 + r() * 10, c: r() * TAU, d: r() * TAU, w: 1 / (1 + r() * 5) })); const field = (u: number, v: number) => waves.reduce((s, q) => s + Math.sin(u * TAU * q.a + q.c + Math.sin(v * q.b * 2.1 + q.d) * 1.6) * Math.sin(v * q.b * 2.4 + q.d) * q.w, 0) / 9;
  const base = new THREE.Color(p.tint), lo = tone(p.tint, -0.2), hi = tone(p.tint, 0.2, -0.1), land = new THREE.Color("#5d8a45"), sand = new THREE.Color("#c2a36b"), c1 = new THREE.Color();
  const skin = sheet(W, Hh, (c) => { const im = c.createImageData(W, Hh); for (let y = 0; y < Hh; y++) for (let x = 0; x < W; x++) { const u = x / W, v = y / Hh, n = field(u, v), i = (y * W + x) * 4; if (gas) { const s = Math.sin((v + n * 0.018) * 46) * 0.5 + Math.sin((v + n * 0.03) * 17) * 0.5; c1.copy(base).lerp(s > 0 ? hi : lo, Math.abs(s) * 0.75); if (p.variant === "gas") { const e = ((u - 0.62) / 0.055) ** 2 + ((v - 0.63) / 0.045) ** 2; if (e < 1) c1.lerp(new THREE.Color("#b4472c"), (1 - e) * 0.9); } } else if (p.variant === "earth") { const pole = Math.abs(v - 0.5) * 2; c1.copy(base); if (n > 0.1) c1.copy(land).lerp(sand, Math.min(1, Math.max(0, (n - 0.2) * 3))); if (pole + n * 0.25 > 0.86) c1.set("#f4f7fa"); const cl = field(u * 1 + 0.31, v * 1.7 + 0.2); if (cl > 0.14) c1.lerp(new THREE.Color("#ffffff"), Math.min(0.85, (cl - 0.14) * 4)); } else c1.copy(base).lerp(n > 0 ? hi : lo, Math.min(1, Math.abs(n) * 2.4)); c1.convertLinearToSRGB(); im.data.set([c1.r * 255, c1.g * 255, c1.b * 255, 255], i); } c.putImageData(im, 0, 0);
    if (p.variant === "rock") for (let i = 0; i < 260; i++) { const q = 2 + r() ** 4 * 26, x = r() * W, y = 40 + r() * 430; c.fillStyle = "rgba(0,0,0,.2)"; c.beginPath(); c.arc(x, y, q, 0, TAU); c.fill(); c.strokeStyle = "rgba(255,255,255,.22)"; c.lineWidth = 1 + q * 0.1; c.beginPath(); c.arc(x, y, q, 0.6, 2.6); c.stroke(); } });
  const ball = add(g, new THREE.SphereGeometry(R, 96, 64), new THREE.MeshStandardMaterial({ map: skin, bumpMap: gas ? null : skin, bumpScale: 1.6, roughness: gas ? 0.75 : 0.92 }), 0, 0.78), tip = new THREE.Group(); tip.position.y = 0.78; tip.rotation.z = 0.41; ball.position.y = 0; tip.add(ball); g.add(tip);
  if (p.variant === "ring") { const q = sheet(1024, 8, (c) => { for (let x = 0; x < 1024; x++) { const a = x / 1024, gap = Math.abs(a - 0.66) < 0.03 ? 0.05 : 1; c.fillStyle = `rgba(${225 + Math.sin(x / 9) * 22},${200 + Math.sin(x / 7) * 20},${160 + Math.sin(x / 13) * 18},${gap * (0.35 + 0.5 * Math.abs(Math.sin(x / 31)))})`; c.fillRect(x, 0, 1, 8); } }), geo = new THREE.RingGeometry(R * 1.28, R * 2.05, 160, 1), a = geo.attributes.position, uv = geo.attributes.uv; for (let i = 0; i < a.count; i++) uv.setXY(i, (Math.hypot(a.getX(i), a.getY(i)) / R - 1.28) / 0.77, 0.5); const ring = add(tip, geo, new THREE.MeshStandardMaterial({ map: q, transparent: true, side: THREE.DoubleSide, roughness: 1 })); ring.rotation.x = Math.PI / 2 - 0.12; }
  if (p.variant === "earth") add(tip, new THREE.SphereGeometry(R * 1.05, 64, 48), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.BackSide, blending: THREE.AdditiveBlending, vertexShader: "varying vec3 n; void main(){ n = normalize(normalMatrix * normal); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }", fragmentShader: "varying vec3 n; void main(){ gl_FragColor = vec4(.35, .62, 1., pow(max(0., .62 - dot(n, vec3(0., 0., 1.)) * -.4), 3.) * 1.1); }" }));
  return { body: g, step: (t) => { ball.rotation.y = t * 0.08; } };
}

function parcel(p: Prop): Made {
  const g = new THREE.Group(), pale = luma(p.tint) > 0.45, front = sheet(1024, 900, (c) => { c.fillStyle = p.tint; c.fillRect(0, 0, 1024, 900); c.fillStyle = pale ? "#1c1410" : "#fbf3e6"; write(c, p.mark, 512, 430, 820, 440); c.fillRect(100, 740, 824, 6); }), side = mat(tone(p.tint, -0.05), 0.7), m = new THREE.MeshStandardMaterial({ map: front, roughness: 0.7 });
  add(g, new THREE.BoxGeometry(1.1, 0.98, 0.8), [side, side, side, side, m, side] as unknown as THREE.Material, 0, 0.49); add(g, slab(1.16, 0.2, 0.86, 0.01), mat(tone(p.tint, -0.1), 0.65), 0, 1.06); add(g, slab(0.12, 0.206, 0.868, 0.004), mat(p.accent, 0.5), 0.3, 1.06); return { body: g };
}

function phone(p: Prop): Made {
  const g = new THREE.Group(), q = new THREE.Group(), pale = luma(p.tint) > 0.5, ink = pale ? "#14211f" : "#ffffff", screen = sheet(640, 1360, (c) => { c.fillStyle = "#f7f5f0"; c.fillRect(0, 0, 640, 1360); c.fillStyle = p.tint; c.fillRect(0, 0, 640, 560); c.fillStyle = ink; write(c, p.mark, 320, 320, 540, 260); for (let i = 0; i < 4; i++) { const y = 620 + i * 168; c.fillStyle = "#ffffff"; c.beginPath(); c.roundRect(36, y, 568, 144, 26); c.fill(); c.fillStyle = i === p.at % 4 ? p.accent : `#${tone(p.tint, 0.1).getHexString()}`; c.beginPath(); c.arc(108, y + 72, 36, 0, TAU); c.fill(); c.fillStyle = "#cfcbc2"; c.fillRect(172, y + 44, 280 - i * 24, 18); c.fillRect(172, y + 84, 190, 12); } });
  add(q, slab(0.72, 1.46, 0.07, 0.035), mat("#17181b", 0.25, { metalness: 0.5, clearcoat: 1 })); add(q, new THREE.PlaneGeometry(0.67, 1.41), new THREE.MeshPhysicalMaterial({ map: screen, roughness: 0.25, clearcoat: 1, emissive: "#ffffff", emissiveMap: screen, emissiveIntensity: 0.25 }), 0, 0, 0.037); q.position.y = 0.74; q.rotation.x = -0.08; g.add(q); return { body: g };
}

function book(p: Prop): Made {
  const g = new THREE.Group(), q = new THREE.Group(), pale = luma(p.tint) > 0.45, front = sheet(900, 1240, (c) => { c.fillStyle = p.tint; c.fillRect(0, 0, 900, 1240); c.fillStyle = pale ? "#1c1410" : "#fbf3e6"; write(c, p.mark, 450, 470, 700, 520); c.fillStyle = p.accent; c.beginPath(); c.arc(450, 960, 120, 0, TAU); c.fill(); }), cover = mat(p.tint, 0.6);
  add(q, slab(0.9, 1.26, 0.14, 0.006), mat("#f3ecdf", 0.95), 0.015); for (const e of [-1, 1]) add(q, slab(0.98, 1.34, 0.022, 0.008), cover, 0, 0, e * 0.082); add(q, slab(0.03, 1.34, 0.18, 0.012), cover, -0.49); add(q, new THREE.PlaneGeometry(0.97, 1.33), new THREE.MeshStandardMaterial({ map: front, roughness: 0.6 }), 0, 0, 0.0945); q.position.y = 0.68; q.rotation.x = -0.06; g.add(q);
  for (let i = 0; i < 2 + (p.at % 2); i++) add(g, slab(0.92, 0.12, 0.66, 0.01), mat(i % 2 ? p.accent : tone(p.tint, 0.12), 0.7), 0.1, 0.06 + i * 0.125, -0.46).rotation.y = 0.12 * (i ? -1 : 1); return { body: g };
}

const MAKE: Record<string, (p: Prop) => Made> = { papers, pot, pouch, cup, cloth, house, gig, track, shelf, planet, parcel, phone, book };

export function makeProp(p: Prop, shadow: boolean): Made {
  const made = (MAKE[p.what] ?? parcel)(p); const old = made.step;
  made.body.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { const glass = [m.material].flat().some((x) => x.transparent); m.castShadow = shadow && !glass; m.receiveShadow = shadow && !glass; } });
  if (p.what === "gig" && shadow) { const sweep = beams(made.body, p); made.step = (t, c) => { old?.(t, c); sweep(t, c); }; }
  return made;
}
