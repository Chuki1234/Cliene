/** The 3D scene of a story page: one ground, one light that follows the scroll, one product per screen. */
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { LOOKS } from "@/components/looks";
import { lettersReady, makeProp, type Made, type Prop } from "@/components/props";

type V3 = [number, number, number];
export type Model = { kind: "shoe"; skin: string } | { kind: "glb"; src: string } | Prop | null;
/** One screen of the story. `side`: 1 = the product on the right of the words, -1 = on the left. */
export type Shot = { look: string; pose: string; side: number; model: Model };
export type Story = { opening: string; ground: string; shots: Shot[] };
type Frame = { at: V3; yaw: number; pitch: number; reach: number; shift: [number, number]; m: { at?: V3; pitch?: number; reach: number; shift: [number, number] }; look: string };

const GAP = 8.5; // each product has its own stretch of ground
const far = (i: number): V3 => [i * GAP, 0, 0];
const FOUR: [V3, V3][] = [[[-3.1, 0, -1.3], [-0.95, 0, -4.4]], [[-0.95, 0, -2.7], [-0.8, 0, -1.4]], [[2.7, 0, -1.7], [0.95, 0, -2.9]], [[0.45, 0, 0.6], [0.3, 0, 0.8]]];
/** Planets hang in the air: on a phone they go down the screen instead of standing behind each other. */
const SKY: V3[] = [[-0.35, 1.45, -0.8], [0.85, 1, -0.8], [-0.15, 0.35, -0.8], [0.9, -0.4, -0.8], [-0.5, -1.3, -0.8]];
/** The opening: every product together before they walk apart (wide screens, phones). */
function near(i: number, n: number, phone: boolean): V3 {
  if (n === 4) return FOUR[i][phone ? 1 : 0];
  if (!phone) return [(i - (n - 1) / 2) * 2.3, 0, i % 2 ? -2.2 : -0.6];
  return n < 3 ? [(i - (n - 1) / 2) * 1.2, 0, i * -1.7] : [i % 2 ? 0.9 : -0.9, 0, 0.8 - i * 1.6];
}
function framesOf(story: Story): Frame[] {
  const n = story.shots.length, wide = [1.7, 1.7, 2.7, 3.4, 4.1, 5.6][n];
  const first: Frame = { at: [n === 4 ? -0.2 : 0, 0.35, -0.6], yaw: 0, pitch: 0.17, reach: wide, shift: [0, -0.15], m: { at: [0, 0.35, -0.8], reach: n < 2 ? 1.4 : 1.95, shift: [0, -0.07], pitch: 0.3 }, look: story.opening };
  return [first, ...story.shots.map((x, i): Frame => ({
    at: [i * GAP, x.pose === "stride" ? 0.58 : x.pose === "float" ? 0.5 : 0.42, 0], yaw: x.side * (i % 4 < 2 ? 0.4 : 0.35), pitch: x.pose === "float" ? 0.3 : x.pose === "stride" ? 0.1 : 0.15,
    reach: x.pose === "stride" ? 1.4 : 1.48, shift: [0.21 * x.side, -0.02], m: { reach: x.pose === "stride" ? 1.36 : 1.4, shift: [0, 0.2] }, look: x.look }))];
}

const lerp = THREE.MathUtils.lerp;

export async function makeStreet(canvas: HTMLCanvasElement, story: Story) {
  await lettersReady(story.shots.map((x) => (x.model?.kind === "made" ? x.model.mark : "")).join(" "));
  const frames = framesOf(story), count = story.shots.length, crossing = story.ground === "street", street = crossing || story.ground === "road", space = story.ground === "space";
  const small = Math.min(window.innerWidth, window.innerHeight) < 700;
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, small ? 1.75 : 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  const camera = new THREE.PerspectiveCamera(26, 1, 0.1, 80);
  const sun = new THREE.DirectionalLight(0xffffff, 3);
  sun.castShadow = story.ground !== "space"; sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 5; sun.shadow.normalBias = 0.02;
  Object.assign(sun.shadow.camera, { left: -3, right: 3, top: 3, bottom: -3, near: 0.5, far: 24 });
  scene.add(sun, sun.target);
  const rim = new THREE.DirectionalLight(0xbfd8ff, 1); scene.add(rim, rim.target);

  const tl = new THREE.TextureLoader();
  const tex = async (n: string, colour = false) => {
    const t = await tl.loadAsync(`/shoe/${n}.webp`);
    t.flipY = false; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8;
    if (colour) t.colorSpace = THREE.SRGBColorSpace;
    return t;
  };
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const skins = [...new Set(story.shots.flatMap((x) => (x.model?.kind === "shoe" ? [x.model.skin] : [])))];
  const files = [...new Set(story.shots.flatMap((x) => (x.model?.kind === "glb" ? [x.model.src] : [])))];
  let geo: THREE.BufferGeometry | null = null; const mats: Record<string, THREE.Material> = {}, used: THREE.Texture[] = [];
  if (skins.length) {
    const [gltf, normal, orm, ...maps] = await Promise.all([loader.loadAsync("/shoe/shoe.glb"), tex("normal"), tex("orm"), ...skins.map((n) => tex(n, true))]);
    gltf.scene.traverse((o) => { if ((o as THREE.Mesh).isMesh) geo = (o as THREE.Mesh).geometry; });
    skins.forEach((n, i) => { mats[n] = new THREE.MeshStandardMaterial({ map: maps[i], normalMap: normal, roughnessMap: orm, metalnessMap: orm, aoMap: orm, metalness: 1, roughness: 1 }); });
    used.push(normal, orm, ...maps);
  }
  const own: Record<string, THREE.Object3D> = {};
  await Promise.all(files.map(async (src) => { // the shop's own model: any size, set on the ground at one size
    const o = (await loader.loadAsync(src)).scene; const box = new THREE.Box3().setFromObject(o), dim = box.getSize(new THREE.Vector3()), mid = box.getCenter(new THREE.Vector3());
    const k = Math.min(2 / Math.max(dim.x, dim.z, 1e-6), 1.45 / Math.max(dim.y, 1e-6)); const g = new THREE.Group();
    o.position.set(o.position.x - mid.x, o.position.y - box.min.y, o.position.z - mid.z); g.add(o); g.scale.setScalar(k); own[src] = g;
  }));

  const pairs: { rig: THREE.Group; front: THREE.Group; ghost: THREE.Group; turn: number; x: number }[] = [];
  const ghosts = new THREE.Group(); scene.add(ghosts); const moving: { step: NonNullable<Made["step"]>; k: number }[] = [];
  story.shots.forEach((shot, i) => {
    const turn = shot.model?.kind === "made" ? shot.side * (i % 4 < 2 ? 0.2 : 0.15) : shot.pose === "float" ? -0.75 : shot.pose === "stride" ? -0.6 : i % 2 ? -0.25 : -0.5; // things with words on them face the visitor
    const build = (shadow: boolean) => {
      const rig = new THREE.Group(); let front = new THREE.Group(), x0 = 0;
      if (shot.model?.kind === "shoe" && geo) {
        for (const [mirror, x, z, tilt] of [[false, 0.12, 0.47, 0], [true, -0.12, -0.47, 0.1]] as const) {
          const g = new THREE.Group(); const m = new THREE.Mesh(geo, mats[shot.model.skin]);
          m.scale.z = mirror ? -1 : 1; m.position.y = 0.514; m.castShadow = m.receiveShadow = shadow;
          g.add(m); g.position.set(x, 0, z); g.rotation.y = tilt; rig.add(g); if (!mirror) { front = g; x0 = x; }
        }
      } else if (shot.model?.kind === "glb") {
        const o = own[shot.model.src].clone(); o.traverse((c) => { c.castShadow = c.receiveShadow = shadow; }); front.add(o); rig.add(front);
      } else if (shot.model?.kind === "made") { const o = makeProp(shot.model, shadow); front.add(o.body); rig.add(front); if (o.step) moving.push({ step: o.step, k: i }); }
      else rig.add(front);
      return { rig, front, x: x0 };
    };
    const a = build(true); scene.add(a.rig);
    const b = build(false); const flip = new THREE.Group(); flip.scale.y = -1; flip.add(b.rig); ghosts.add(flip); // the reflection on wet asphalt
    pairs.push({ ...a, ghost: b.rig, turn });
  });

  // asphalt: grain painted once, the zebra crossing on top, both melting into the sky with distance
  const paint = (w: number, h: number, draw: (g: CanvasRenderingContext2D) => void, colour = true) => {
    const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d")!);
    const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; if (colour) t.colorSpace = THREE.SRGBColorSpace; return t;
  };
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const grain = paint(512, 512, (g) => {
    g.fillStyle = "#c9c9c9"; g.fillRect(0, 0, 512, 512);
    for (let i = 0; i < 26000; i++) { const v = 120 + rnd() * 135; g.fillStyle = `rgba(${v},${v},${v},${0.25 + rnd() * 0.5})`; g.fillRect(rnd() * 512, rnd() * 512, 1 + rnd() * 2, 1 + rnd() * 2); }
  });
  grain.repeat.set(61, 26);
  const middle = ((count - 1) * GAP) / 2;
  const fade = (m: THREE.MeshStandardMaterial, from: number, to: number) => {
    m.onBeforeCompile = (s) => {
      s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying float vFar;").replace("#include <project_vertex>", "#include <project_vertex>\nvFar = -mvPosition.z;");
      s.uniforms.uFade = fadeRange; s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying float vFar; uniform vec2 uFade;")
        .replace("#include <dithering_fragment>", `#include <dithering_fragment>\ngl_FragColor.a *= 1. - smoothstep(uFade.x * ${from.toFixed(2)}, uFade.y * ${to.toFixed(2)}, vFar); gl_FragColor.rgb *= 1. - smoothstep(uFade.x * ${from.toFixed(2)}, uFade.y * ${to.toFixed(2)}, vFar);`);
    };
    m.premultipliedAlpha = true; m.transparent = true;
  };
  const fadeRange = { value: new THREE.Vector2(10, 20) };
  const groundMat = new THREE.MeshStandardMaterial(street ? { map: grain, bumpMap: grain, bumpScale: 1.2, roughness: 0.95, metalness: 0 } : { roughness: 0.9, metalness: 0 }); fade(groundMat, 1, 1);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(140, 60), groundMat); ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; ground.position.x = middle; ground.visible = !space; scene.add(ground);
  const deepMat = new THREE.MeshStandardMaterial({ roughness: 1 }); fade(deepMat, 1, 1); // what the wet street reflects: closed off below, so the sky never shows through
  const deep = new THREE.Mesh(new THREE.PlaneGeometry(140, 60), deepMat); deep.rotation.x = -Math.PI / 2; deep.position.set(middle, -1.9, 0); scene.add(deep);
  const stripe = paint(256, 1024, (g) => {
    g.fillStyle = "#f4efe6"; g.fillRect(6, 6, 244, 1012); g.globalCompositeOperation = "destination-out";
    for (let i = 0; i < 5200; i++) { g.fillStyle = `rgba(0,0,0,${rnd() * 0.55})`; g.fillRect(rnd() * 256, rnd() * 1024, 1 + rnd() * 3, 1 + rnd() * 3); }
  });
  const stripeMat = new THREE.MeshStandardMaterial({ map: stripe, roughness: 0.8, polygonOffset: true, polygonOffsetFactor: -2, depthWrite: false }); fade(stripeMat, 1, 1);
  const stripes = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.95, 9.5), stripeMat, 33); stripes.receiveShadow = true;
  stripes.renderOrder = 1; // both are see-through at the horizon: without an order the ground can be painted over the crossing
  const mx = new THREE.Matrix4(); const flat = new THREE.Quaternion().setFromEuler(new THREE.Euler(-Math.PI / 2, 0, 0)); const one = new THREE.Vector3(1, 1, 1);
  for (let i = 0; i < 33; i++) stripes.setMatrixAt(i, mx.compose(new THREE.Vector3((i - 9) * 1.9, 0.004, -1.6), flat, one));
  if (crossing) scene.add(stripes);
  const starMat = new THREE.PointsMaterial({ color: 0xffffff, size: small ? 1.6 : 2.2, sizeAttenuation: false, transparent: true, opacity: 0.85, fog: false }), starGeo = new THREE.BufferGeometry(), sky = new Float32Array(2700);
  for (let i = 0; i < 900; i++) { const u = rnd() * Math.PI * 2, v = rnd() * 2 - 1, q = Math.sqrt(1 - v * v) * 60; sky.set([Math.cos(u) * q, v * 60, Math.sin(u) * q], i * 3); }
  starGeo.setAttribute("position", new THREE.BufferAttribute(sky, 3)); const stars = new THREE.Points(starGeo, starMat); stars.frustumCulled = false; if (space) scene.add(stars);

  // rain: two stacked sheets of streaks falling through each other, plus rings where drops land
  const drops = small ? 500 : 900; const pos = new Float32Array(drops * 6);
  for (let i = 0; i < drops; i++) { const x = (rnd() - 0.5) * 9, y = rnd() * 7, z = (rnd() - 0.5) * 8, l = 0.16 + rnd() * 0.3; pos.set([x, y, z, x - l * 0.12, y + l, z], i * 6); }
  const rainGeo = new THREE.BufferGeometry(); rainGeo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  const rainMat = new THREE.LineBasicMaterial({ color: 0xdcecfb, transparent: true, opacity: 0, depthWrite: false });
  const rain = new THREE.Group(); const r1 = new THREE.LineSegments(rainGeo, rainMat), r2 = new THREE.LineSegments(rainGeo, rainMat); r2.position.y = 7; rain.add(r1, r2);
  scene.add(rain);
  const ringMat = new THREE.MeshBasicMaterial({ color: 0xdcecfb, transparent: true, opacity: 0, depthWrite: false });
  const RINGS = 46; const rings = new THREE.InstancedMesh(new THREE.RingGeometry(0.9, 1, 28), ringMat, RINGS); rings.frustumCulled = false; scene.add(rings);
  const spot = Array.from({ length: RINGS }, () => ({ x: (rnd() - 0.5) * 7, z: (rnd() - 0.5) * 6, t: rnd() }));

  const look = new THREE.Vector3(), col = new THREE.Color(), col2 = new THREE.Color();
  const wetAt = frames.flatMap((x, i) => (x.look === "rain" ? [i] : []));
  let W = 1, H = 1;
  return {
    renderer, pairs,
    size(w: number, h: number) { W = w; H = h; renderer.setSize(w, h, false); camera.aspect = w / h; },
    /** Draws the scene at screen `s` (0 = the opening, n = the nth product), `t` seconds, with the visitor's own turn of the shoes. */
    draw(s: number, t: number, turn: number) {
      const i = Math.min(Math.floor(s), frames.length - 2), f = s - i, P = frames[i], Q = frames[i + 1], a = LOOKS[P.look].light, b = LOOKS[Q.look].light;
      const phone = W / H < 0.85; const pick = (d: Frame) => (phone ? { at: d.at, yaw: d.yaw, pitch: d.pitch, ...d.m } : d); const A = pick(P), B = pick(Q);
      const n = (x: number, y: number) => lerp(x, y, f);
      const yaw = n(A.yaw, B.yaw), pitch = n(A.pitch, B.pitch) + Math.sin(f * Math.PI) * 0.16, reach = n(A.reach, B.reach) + Math.sin(f * Math.PI) * 0.5;
      look.set(n(A.at[0], B.at[0]), n(A.at[1], B.at[1]), n(A.at[2], B.at[2]));
      const half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)); const room = phone ? 0.94 : n(Math.abs(A.shift[0]) > 0.1 ? 0.56 : 0.98, Math.abs(B.shift[0]) > 0.1 ? 0.56 : 0.98);
      const d = Math.max(reach / (half * camera.aspect * room), (reach * 0.62) / (half * 0.8));
      camera.position.set(look.x + Math.sin(yaw) * Math.cos(pitch) * d, look.y + Math.sin(pitch) * d, look.z + Math.cos(yaw) * Math.cos(pitch) * d); camera.lookAt(look);
      camera.setViewOffset(W, H, -n(A.shift[0], B.shift[0]) * W, n(A.shift[1], B.shift[1]) * H, W, H);
      fadeRange.value.set(d + 1.5, d + 9); stars.position.copy(camera.position);

      sun.position.set(look.x + n(a.sun[0], b.sun[0]), n(a.sun[1], b.sun[1]), look.z + n(a.sun[2], b.sun[2])); sun.target.position.copy(look);
      const box = reach * 1.7; Object.assign(sun.shadow.camera, { left: -box, right: box, top: box, bottom: -box }); sun.shadow.camera.updateProjectionMatrix();
      sun.color.copy(col.set(a.sunColor).lerp(col2.set(b.sunColor), f)); sun.intensity = n(a.sunPower, b.sunPower);
      rim.position.set(look.x - sun.position.x + look.x, 3, look.z + 5); rim.target.position.copy(look); rim.intensity = n(a.rim, b.rim);
      scene.environmentIntensity = n(a.env, b.env); renderer.toneMappingExposure = n(a.expo, b.expo);
      const wet = n(a.wet, b.wet);
      groundMat.color.copy(col.set(a.ground).lerp(col2.set(b.ground), f)); groundMat.roughness = 0.95 - wet * 0.45; groundMat.opacity = 1 - wet * 0.26; stripeMat.opacity = n(a.paint, b.paint); deepMat.color.copy(groundMat.color); deep.visible = wet > 0.02;
      ghosts.visible = wet > 0.02;

      // each product does what its screen asks: one strides and shows its sole, one floats, the others stand
      const small4 = phone && count > 2; const apart = Math.min(1, s) ** 2 * (3 - 2 * Math.min(1, s));
      pairs.forEach((p, k) => {
        const close = Math.max(0, 1 - Math.abs(s - k - 1)), pose = story.shots[k].pose, u = p.front;
        const run = pose === "stride" ? close : 0, lift = pose === "float" ? close : 0;
        u.rotation.z = run * 0.46 + lift * 0.2; u.rotation.x = lift * -0.14; u.position.x = p.x + run * 0.28; u.position.y = run * 0.2 + lift * (0.34 + Math.sin(t * 1.3) * 0.04);
        const sky = phone && story.ground === "space" && count > 2; const from = sky ? SKY[k % 5] : near(k, count, phone), to = far(k);
        p.rig.position.set(lerp(from[0], to[0], apart), lerp(from[1], 0, apart), lerp(from[2], to[2], apart)); p.rig.rotation.y = p.turn + turn;
        p.rig.visible = s > 0.98 || !small4 || sky || k < 4; // four fit a phone's first screen
        p.ghost.position.copy(p.rig.position); p.ghost.rotation.y = p.rig.rotation.y;
        const g = p.ghost.children[0]; g.position.copy(u.position); g.rotation.copy(u.rotation);
      });

      moving.forEach((m) => { const close = Math.max(0, 1 - Math.abs(s - m.k - 1)); if (close > 0 || s < 1) m.step(t, close); });

      const at = wetAt.reduce((m, k) => (Math.abs(s - k) < Math.abs(s - m) ? k : m), wetAt[0] ?? -9);
      const wetRain = Math.max(0, 1 - Math.abs(s - at) * 1.7), rx = look.x; rain.visible = rings.visible = wetRain > 0.01;
      if (rain.visible) {
        rain.position.set(rx, 0, 0);
        rainMat.opacity = wetRain * 0.5; ringMat.opacity = wetRain * 0.34; const fall = (t * 8.5) % 7; r1.position.y = -fall; r2.position.y = 7 - fall;
        spot.forEach((p, k) => { const q = (t * 1.5 + p.t) % 1; const w = 0.015 + q * 0.13 * (1 - q * 0.35); one.set(w, w, w); mx.compose(new THREE.Vector3(rx + p.x, 0.008, p.z), flat, one); if (q > 0.86) mx.makeScale(0, 0, 0); rings.setMatrixAt(k, mx); });
        rings.instanceMatrix.needsUpdate = true;
      }
      renderer.render(scene, camera);
    },
    /** Pictures of the things drawn in code, on nothing, for the parts of the page after the stage. */
    portraits(): string[] {
      if (!story.shots.some((x) => x.model?.kind === "made")) return [];
      const was = [W, H, renderer.getPixelRatio()], hide = [ground, deep, stripes, rain, rings, ghosts, stars], seen = hide.map((o) => o.visible), out: string[] = [];
      renderer.setPixelRatio(1); this.size(960, 720); const box = new THREE.Box3(), mid = new THREE.Vector3(), dim = new THREE.Vector3();
      story.shots.forEach((_, i) => {
        this.draw(i + 1, 1.2, 0); hide.forEach((o) => { o.visible = false; });
        box.setFromObject(pairs[i].front); box.getCenter(mid); box.getSize(dim); const tall = Math.min(dim.y, 1.9), d = Math.max(tall / 0.8, (dim.x * 0.94 + dim.z * 0.34) / 1.12) / (2 * Math.tan(THREE.MathUtils.degToRad(13))) + dim.z / 2;
        camera.clearViewOffset(); look.set(mid.x, box.min.y + tall / 2, mid.z); camera.position.set(look.x + Math.sin(0.35) * d, look.y + d * 0.16, look.z + Math.cos(0.35) * d); camera.lookAt(look);
        scene.environmentIntensity = 0.7; renderer.toneMappingExposure = 1.05; sun.color.set("#ffffff"); sun.intensity = 3; renderer.render(scene, camera); out.push(canvas.toDataURL("image/webp", 0.9)); hide.forEach((o, k) => { o.visible = seen[k]; });
      });
      renderer.setPixelRatio(was[2]); this.size(was[0], was[1]); return out;
    },
    /** For a machine that cannot keep up: fewer pixels, softer shadows. */
    light() { renderer.setPixelRatio(1); renderer.setSize(W, H, false); sun.shadow.mapSize.set(1024, 1024); sun.shadow.map?.dispose(); sun.shadow.map = null; },
    dispose() { scene.traverse((o) => { const m = o as THREE.Mesh; m.geometry?.dispose(); for (const x of [m.material].flat()) x?.dispose?.(); }); [grain, stripe, ...used].forEach((x) => x.dispose()); pmrem.dispose(); renderer.dispose(); },
  };
}
