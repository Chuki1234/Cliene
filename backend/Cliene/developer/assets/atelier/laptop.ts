/** A thin aluminium laptop drawn in code, lit like a studio product shot. It carries no maker's logo and is an illustration:
 * the page decides pose, crop, finish and what the screen shows. Units are centimetres; the hinge is at the origin. */
import * as THREE from "three";

export type Pose = {
  open?: number; // lid angle in degrees: 0 closed, 110 in use
  turn?: number; // around the vertical axis, degrees; 0 faces the viewer, 180 shows the back of the lid
  tilt?: number; // camera height, degrees: 0 level with the table, 90 straight above
  zoom?: number; // 1 = the open laptop fills about 60% of the box; 3 = a detail
  x?: number; y?: number; // where the machine sits in the box, -1..1 (0 = centre)
  look?: "body" | "keyboard" | "screen" | "edge" | "hinge"; // what stays in the middle while zooming
};
export type Laptop = {
  pose(p: Pose, seconds?: number): void; // moves there; 0 = at once (use 0 when a scroll or a drag drives it)
  finish(hex: string): void; // colour of the metal
  screen(draw: (ctx: CanvasRenderingContext2D, w: number, h: number) => void): void; // 1600 x 1040 picture on the display
  light(level: number): void; // 0 dark room (only the display glows) .. 1 studio
  dispose(): void;
};


function slab(w: number, d: number, h: number, r: number, bevel: number) {
  const s = new THREE.Shape(), x = w / 2 - bevel, y = d / 2 - bevel, c = r - bevel;
  s.moveTo(-x + c, -y); s.lineTo(x - c, -y); s.absarc(x - c, -y + c, c, -Math.PI / 2, 0, false);
  s.lineTo(x, y - c); s.absarc(x - c, y - c, c, 0, Math.PI / 2, false);
  s.lineTo(-x + c, y); s.absarc(-x + c, y - c, c, Math.PI / 2, Math.PI, false);
  s.lineTo(-x, -y + c); s.absarc(-x + c, -y + c, c, Math.PI, Math.PI * 1.5, false);
  const g = new THREE.ExtrudeGeometry(s, { depth: h - bevel * 2, bevelEnabled: true, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 5, curveSegments: 20 });
  g.translate(0, 0, bevel); g.rotateX(-Math.PI / 2); // lies on y = 0, h tall
  return g;
}
function sheet(w: number, h: number, r: number) {
  const s = new THREE.Shape(), x = w / 2, y = h / 2;
  s.moveTo(-x + r, -y); s.lineTo(x - r, -y); s.absarc(x - r, -y + r, r, -Math.PI / 2, 0, false); s.lineTo(x, y - r);
  s.absarc(x - r, y - r, r, 0, Math.PI / 2, false); s.lineTo(-x + r, y); s.absarc(-x + r, y - r, r, Math.PI / 2, Math.PI, false);
  s.lineTo(-x, -y + r); s.absarc(-x + r, -y + r, r, Math.PI, Math.PI * 1.5, false);
  const g = new THREE.ShapeGeometry(s, 16), p = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) / w + 0.5, p.getY(i) / h + 0.5);
  return g;
}

/** Softboxes in a dark room: long clean highlights along the metal's edges. */
function studio(renderer: THREE.WebGLRenderer) {
  const room = new THREE.Scene(); room.background = new THREE.Color(0x6a6d73);
  const box = (w: number, h: number, x: number, y: number, z: number, power: number) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(power, power, power), side: THREE.DoubleSide }));
    m.position.set(x, y, z); m.lookAt(0, 0, 0); room.add(m);
  };
  box(9, 5, 0, 7, 1, 5); box(2, 8, -8, 3, 2, 7); box(1.2, 8, 8, 2.5, -2, 9); box(10, 1.2, 0, 2.2, -9, 6); box(14, 5, -3, 5, 9, 1.7); box(5, 9, 7, 1, 8, 0.7); box(26, 9, 0, -4, 6, 1.5); box(26, 14, 0, -6, 0, 0.8);
  const maker = new THREE.PMREMGenerator(renderer), made = maker.fromScene(room, 0.03);
  room.traverse((o) => { if (o instanceof THREE.Mesh) { o.geometry.dispose(); (o.material as THREE.Material).dispose(); } });
  maker.dispose();
  return made;
}

const ROWS: [string, number][][] = [
  [["esc", 1.5], ...Array.from({ length: 12 }, (_, i): [string, number] => [`F${i + 1}`, 1]), ["", 1]],
  [..."`1234567890-=".split("").map((k): [string, number] => [k, 1]), ["delete", 1.5]],
  [["tab", 1.5], ..."QWERTYUIOP[]\\".split("").map((k): [string, number] => [k, 1])],
  [["caps", 1.75], ..."ASDFGHJKL;'".split("").map((k): [string, number] => [k, 1]), ["return", 1.75]],
  [["shift", 2.25], ..."ZXCVBNM,./".split("").map((k): [string, number] => [k, 1]), ["shift", 2.25]],
  [["fn", 1], ["ctrl", 1], ["alt", 1], ["cmd", 1.25], ["", 5], ["cmd", 1.25], ["alt", 1], ["", 1], ["", 1], ["", 1]],
];

export function createLaptop(host: HTMLElement, first: Pose & { finish?: string; light?: number; kind?: "air" | "pro" } = {}): Laptop | null {
  const pro = first.kind === "pro"; // thicker, squarer, speakers beside the keys, HDMI and card slot
  const W = pro ? 31.26 : 30.4, D = pro ? 22.12 : 21.5, BASE = pro ? 1.08 : 0.72, LID = pro ? 0.42 : 0.36, R = 1.15;
  const canvas = document.createElement("canvas");
  let renderer: THREE.WebGLRenderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true, powerPreference: "high-performance" }); } catch { return null; }
  canvas.setAttribute("aria-hidden", "true"); canvas.style.cssText = "display:block;width:100%;height:100%";
  host.appendChild(canvas);
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  const scene = new THREE.Scene(), env = studio(renderer); scene.environment = env.texture;
  const camera = new THREE.PerspectiveCamera(24, 1, 1, 600);
  const key = new THREE.DirectionalLight(0xffffff, 1.1); key.position.set(-20, 40, 26); scene.add(key);

  const metal = new THREE.MeshPhysicalMaterial({ color: first.finish || "#d9dadc", metalness: 1, roughness: 0.36, clearcoat: 0.12, clearcoatRoughness: 0.5 });
  const inset = new THREE.MeshPhysicalMaterial({ color: first.finish || "#d9dadc", metalness: 1, roughness: 0.33 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x0b0c0e, roughness: 0.62, metalness: 0.1 });
  const keycap = new THREE.MeshStandardMaterial({ color: 0x17181b, roughness: 0.55 });
  const glass = new THREE.MeshPhysicalMaterial({ color: 0x050506, roughness: 0.22, clearcoat: 0.25, clearcoatRoughness: 0.05, envMapIntensity: 0.3 });
  const add = (g: THREE.BufferGeometry, m: THREE.Material, to: THREE.Object3D, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); to.add(o); return o; };

  const body = new THREE.Group(); scene.add(body);
  const base = new THREE.Group(); base.position.z = D / 2; body.add(base); // hinge at z = 0, front edge at z = D
  add(slab(W, D, BASE, R, 0.13), metal, base);
  const flat = (w: number, h: number, r: number, m: THREE.Material, x: number, y: number, z: number) => { const o = add(sheet(w, h, r), m, base, x, y, z); o.rotation.x = -Math.PI / 2; return o; };
  // keyboard: a dark well, real key caps, legends printed on one sheet above them
  const U = pro ? 1.9 : 1.93, KW = U * 14.5, well = { w: KW + 0.25, h: 11.1, z: -3.55 };
  flat(well.w, well.h, 0.5, dark, 0, BASE + 0.004, well.z);
  const print = document.createElement("canvas"); print.width = 2048; print.height = Math.round((2048 * well.h) / well.w);
  const pen = print.getContext("2d")!; pen.fillStyle = "#e8e9ec"; pen.textAlign = "center"; pen.textBaseline = "middle";
  const px = 2048 / well.w; let z = well.z - well.h / 2 + 0.15;
  ROWS.forEach((row, r) => {
    const deep = r === 0 ? 1.2 : U, total = row.reduce((a, [, w]) => a + w, 0); let x = -KW / 2;
    for (const [word, units] of row) {
      const w = (units / total) * KW, arrows = r === 5 && word === "" && units === 1;
      add(slab(w - 0.24, deep - 0.22, 0.12, 0.2, 0.035), keycap, base, x + w / 2, BASE + 0.004, z + deep / 2);
      pen.font = `500 ${word.length > 1 ? 21 : 38}px system-ui, sans-serif`;
      const label = arrows ? ["◀", "▲", "▶"][Math.round((KW / 2 - x) / w) === 3 ? 0 : Math.round((KW / 2 - x) / w) === 2 ? 1 : 2] : word;
      pen.fillText(label, (x + w / 2 + well.w / 2) * px, (z + deep / 2 - well.z + well.h / 2) * px); x += w;
    }
    z += deep;
  });
  const ink = new THREE.CanvasTexture(print); ink.colorSpace = THREE.SRGBColorSpace; ink.anisotropy = 8;
  const legends = flat(well.w, well.h, 0.01, new THREE.MeshBasicMaterial({ map: ink, transparent: true, depthWrite: false, opacity: 0.85 }), 0, BASE + 0.13, well.z);
  flat(12.4, 7.7, 0.55, dark, 0, BASE + 0.006, 6.05); flat(12.32, 7.62, 0.52, inset, 0, BASE + 0.014, 6.05); // trackpad with its seam
  flat(4.4, 0.02, 0.01, dark, 0, BASE + 0.002, D / 2 - 0.2);
  const holes: [number, number, number][] = pro ? [[-1, -8.7, 1.5], [-1, -6.3, 0.85], [-1, -4.6, 0.85], [-1, -2.9, 0.38], [1, -8.5, 1.45], [1, -6.2, 0.85], [1, -3.6, 2.4]]
    : [[-1, -8.6, 1.5], [-1, -6.3, 0.85], [-1, -4.6, 0.85], [1, -8.4, 0.38]];
  if (pro) { // speaker grilles: rows of fine holes either side of the keys
    const dot = new THREE.InstancedMesh(new THREE.CircleGeometry(0.035, 8), dark, 2 * 7 * 74), m = new THREE.Matrix4(), flatly = new THREE.Matrix4().makeRotationX(-Math.PI / 2); let n = 0;
    for (const s of [-1, 1]) for (let c = 0; c < 7; c++) for (let r = 0; r < 74; r++) dot.setMatrixAt(n++, m.makeTranslation(s * (well.w / 2 + 0.3 + c * 0.13), BASE + 0.008, well.z - 5.3 + r * 0.145).multiply(flatly));
    base.add(dot);
  }
  for (const [side, at, w] of holes) { // ports
    const o = add(sheet(w, w < 0.5 ? 0.36 : 0.27, w < 0.5 ? 0.17 : 0.13), dark, base, side * (W / 2 + 0.004), BASE / 2, at); o.rotation.y = side * Math.PI / 2;
  }
  // lid: turns around the hinge
  const lid = new THREE.Group(); lid.position.y = BASE + 0.02; body.add(lid);
  add(slab(W, D, LID, R, 0.11), metal, lid, 0, 0, D / 2);
  const inner = new THREE.Group(); inner.position.set(0, -0.006, D / 2); inner.rotation.x = Math.PI / 2; lid.add(inner); // faces the keyboard; its up is the lid's free edge
  add(sheet(W - 0.12, D - 0.12, R - 0.06), glass, inner).rotation.z = Math.PI;
  const face = document.createElement("canvas"); face.width = 1600; face.height = 1040;
  const ctx = face.getContext("2d")!, shown = new THREE.CanvasTexture(face); shown.colorSpace = THREE.SRGBColorSpace; shown.anisotropy = 16;
  const wallpaper = (c: CanvasRenderingContext2D, w: number, h: number) => { const g = c.createLinearGradient(0, h, w, 0); g.addColorStop(0, "#16324f"); g.addColorStop(0.55, "#7fa6c9"); g.addColorStop(1, "#f3dfc8"); c.fillStyle = g; c.fillRect(0, 0, w, h); };
  wallpaper(ctx, 1600, 1040);
  const SH = 19.05, display = add(sheet(29.3, SH, 0.5), new THREE.MeshBasicMaterial({ map: shown, toneMapped: false }), inner, 0, 0.35, 0.006);
  add(sheet(3.3, 0.72, 0.22), new THREE.MeshBasicMaterial({ color: 0x050506 }), inner, 0, 0.35 + SH / 2 - 0.3, 0.009);
  add(new THREE.CircleGeometry(0.13, 24), new THREE.MeshPhysicalMaterial({ color: 0x18223a, roughness: 0.1 }), inner, 0, 0.35 + SH / 2 - 0.32, 0.012);
  const hinge = add(new THREE.CylinderGeometry(0.3, 0.3, W - 7, 24), dark, body, 0, BASE - 0.12, 0.12); hinge.rotation.z = Math.PI / 2;
  // soft shadow on the table
  const dim = document.createElement("canvas"); dim.width = dim.height = 256; const sh = dim.getContext("2d")!;
  sh.filter = "blur(18px)"; sh.fillStyle = "rgba(0,0,0,.62)"; sh.fillRect(46, 62, 164, 132);
  const shade = new THREE.Mesh(new THREE.PlaneGeometry(W * 1.56, D * 1.94), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(dim), transparent: true, depthWrite: false }));
  shade.rotation.x = -Math.PI / 2; shade.position.set(0, -0.06, D / 2); body.add(shade);

  type Full = Required<Omit<Pose, "look">> & { cx: number; cy: number; cz: number };
  const target = (p: Pose, from: Full): Full => {
    const open = p.open ?? from.open, a = (open * Math.PI) / 180, look = p.look;
    const at = look === "keyboard" ? [0, BASE, D * 0.42] : look === "screen" ? [0, Math.sin(a) * D * 0.52, Math.cos(a) * D * 0.52] : look === "edge" ? [-W * 0.36, BASE, D * 0.5]
      : look === "hinge" ? [W * 0.3, BASE, 0] : look === "body" || p.open !== undefined || from.cy === -99 ? [0, Math.sin(a) * D * 0.36, D * 0.5 * (1 - Math.sin(a) * 0.25)] : [from.cx, from.cy, from.cz];
    return { open, turn: p.turn ?? from.turn, tilt: p.tilt ?? from.tilt, zoom: p.zoom ?? from.zoom, x: p.x ?? from.x, y: p.y ?? from.y, cx: at[0], cy: at[1], cz: at[2] };
  };
  let now = target(first, { open: 108, turn: -24, tilt: 12, zoom: 1, x: 0, y: 0, cx: 0, cy: -99, cz: 0 });
  let from = now, to = now, began = 0, lasts = 0, frame = 0, seen = true, level = first.light ?? 1;
  const draw = () => {
    const w = host.clientWidth, h = host.clientHeight; if (!w || !h) return;
    const ratio = renderer.getPixelRatio();
    if (canvas.width !== Math.floor(w * ratio) || canvas.height !== Math.floor(h * ratio)) renderer.setSize(w, h, false);
    lid.rotation.x = -(now.open * Math.PI) / 180; lid.visible = true; display.visible = now.open > 1.5; legends.visible = now.open > 4;
    body.rotation.y = (now.turn * Math.PI) / 180;
    const t = (now.tilt * Math.PI) / 180, aspect = w / h, far = Math.max(W / 0.6 / aspect, 33) / (2 * Math.tan((12 * Math.PI) / 180)) / Math.max(0.2, now.zoom);
    const c = new THREE.Vector3(now.cx, now.cy, now.cz).applyAxisAngle(new THREE.Vector3(0, 1, 0), body.rotation.y);
    camera.aspect = aspect; camera.near = far * 0.25; camera.far = far * 3 + 80; camera.up.set(0, now.tilt > 85 ? 0 : 1, now.tilt > 85 ? -1 : 0);
    camera.position.set(c.x, c.y + Math.sin(t) * far, c.z + Math.cos(t) * far); camera.lookAt(c);
    camera.setViewOffset(w, h, (-now.x * w) / 2, (now.y * h) / 2, w, h);
    scene.environmentIntensity = 0.04 + level * 0.96; key.intensity = 1.1 * level; (shade.material as THREE.MeshBasicMaterial).opacity = 0.35 + 0.65 * level;
    renderer.render(scene, camera);
  };
  const tick = () => {
    frame = 0; const k = lasts ? Math.min(1, (performance.now() - began) / lasts) : 1, e = 1 - Math.pow(1 - k, 4);
    now = Object.fromEntries(Object.keys(to).map((n) => [n, from[n as keyof Full] + (to[n as keyof Full] - from[n as keyof Full]) * e])) as Full;
    if (seen) draw();
    if (k < 1) ask();
  };
  const ask = () => { if (!frame) frame = requestAnimationFrame(tick); };
  const size = new ResizeObserver(ask); size.observe(host);
  const view = new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) ask(); }, { rootMargin: "20%" }); view.observe(host);
  ask();
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  return {
    pose(p, seconds = 0) { from = now; to = target(p, to); began = performance.now(); lasts = calm.matches ? 0 : seconds * 1000; ask(); },
    finish(hex) { metal.color.set(hex); inset.color.set(hex); ask(); },
    screen(paint) { ctx.save(); ctx.clearRect(0, 0, 1600, 1040); paint(ctx, 1600, 1040); ctx.restore(); shown.needsUpdate = true; ask(); },
    light(v) { level = Math.max(0, Math.min(1, v)); ask(); },
    dispose() {
      cancelAnimationFrame(frame); size.disconnect(); view.disconnect(); env.dispose(); shown.dispose(); ink.dispose();
      scene.traverse((o) => { if (o instanceof THREE.Mesh) { o.geometry.dispose(); (o.material as THREE.Material).dispose(); } }); renderer.dispose(); canvas.remove();
    },
  };
}
