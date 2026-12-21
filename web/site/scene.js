/* Kalkan's stage: a city wall with four gates (Identity, Rights, Approval, Screening) between AI agents and
   enterprise systems, and Gözcü's watchtower behind the last gate. Calls leave an agent, pass the gates, reach
   their system and come back; on the way back the tower's light reads every answer, and a poisoned one is
   broken up at the Screening gate before the agent sees it. The canvas sits behind the whole page; each
   section asks for a camera (data-cam), and the visitor's own e-mail can be sent through (sendEmail).
   Without WebGL, or with reduced motion, the page keeps its text and a still frame. */
import * as THREE from "./vendor/three.module.min.js";

const host = document.getElementById("stage");
const ticker = document.getElementById("ticker");
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const lang = () => (document.documentElement.lang || "tr").startsWith("tr") ? "tr" : "en";
const L = {
  tr: { gates: ["Kimlik", "Yetki", "Onay", "Tarama"], tower: "Gözcü", pass: "cevaplandı", stop: "reddedildi", hold: "bir kişiyi bekliyor",
        ok: "onaylandı", no: "reddedildi", clean: "gizli talimat ayıklandı", mail: "sizin e-postanız", read: "Gözcü okudu",
        why: { forged: "sahte belirteç", role: "ajanın rolü dışında", user: "kullanıcının yetkisi dışında" } },
  en: { gates: ["Identity", "Rights", "Approval", "Screening"], tower: "Gözcü", pass: "answered", stop: "refused", hold: "waits for a person",
        ok: "approved", no: "rejected", clean: "hidden instruction removed", mail: "your e-mail", read: "read by Gözcü",
        why: { forged: "forged token", role: "outside the agent's role", user: "outside the user's rights" } },
};
const AGENTS = ["sales-assistant", "report-bot", "stock-helper", "unknown"];
const SYSTEMS = ["ERP", "Salesforce", "Mail"];
const CALLS = [
  { a: 0, tool: "erp.get_order", s: 0, end: "pass" }, { a: 0, tool: "mail.read_message", s: 2, end: "pass" },
  { a: 2, tool: "erp.get_stock", s: 0, end: "pass" }, { a: 0, tool: "sf.get_account", s: 1, end: "pass" },
  { a: 3, tool: "erp.list_orders", s: 0, end: "stop", gate: 0, why: "forged" }, { a: 1, tool: "erp.get_invoice", s: 0, end: "pass" },
  { a: 1, tool: "erp.export_orders", s: 0, end: "stop", gate: 1, why: "role" }, { a: 0, tool: "mail.read_message", s: 2, end: "clean" },
  { a: 2, tool: "erp.get_stock", s: 0, end: "pass" }, { a: 0, tool: "erp.cancel_order", s: 0, end: "hold", ok: true },
  { a: 0, tool: "sf.get_opportunity", s: 1, end: "pass" }, { a: 1, tool: "mail.send_message", s: 2, end: "stop", gate: 1, why: "role" },
  { a: 0, tool: "erp.cancel_order", s: 0, end: "hold", ok: false }, { a: 2, tool: "erp.get_order", s: 0, end: "stop", gate: 1, why: "user" },
];

function webgl() { try { const c = document.createElement("canvas"); return !!(c.getContext("webgl2") || c.getContext("webgl")); } catch { return false; } }
const api = { setMode() {}, sendEmail() {}, setWall() {}, setBand() {}, ready: false };
window.KalkanScene = api;
if (host && webgl()) start();

function start() {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(innerWidth < 760 ? 1.5 : 2, devicePixelRatio || 1));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.25;
  host.appendChild(renderer.domElement);
  const labels = document.createElement("div"); labels.className = "s-labels"; host.appendChild(labels);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 120);
  const world = new THREE.Group(); scene.add(world);
  const hemi = new THREE.HemisphereLight(0xfff4e6, 0x1b2a6b, 1.15); scene.add(hemi);
  const key = new THREE.DirectionalLight(0xffe2c4, 1.7); key.position.set(4, 7, 8); scene.add(key);
  const rim = new THREE.DirectionalLight(0x8fb0ff, 0.8); rim.position.set(-6, 3, -6); scene.add(rim);

  const C = {};
  const readColours = () => {
    const cs = getComputedStyle(document.documentElement);
    for (const k of ["lapis", "copper", "signal", "stop", "hold", "pass", "ink", "muted", "track", "night", "wall"]) C[k] = new THREE.Color(cs.getPropertyValue("--" + k).trim() || "#888");
  };
  readColours();

  // ---------- the wall: four gatehouses of dressed stone the calls pass through in order (Identity, Rights,
  // Approval, Screening). Each has a pointed arch with lighter voussoirs, a raised portcullis, arrow slits,
  // crenellated wings and a round turret at each end, and a torch by the arch. Built at the site's scale: the
  // ground is at y = -1.12 and the road the packets travel (y = 0) runs through the middle of every arch.
  const GROUND = -1.12, S = 1.15;
  const GX = [-2.7, -0.9, 0.9, 2.7];
  const rnd = (() => { let q = 11; return () => ((q = (q * 16807) % 2147483647) / 2147483647); })();
  const canvas2d = (w, h) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return [c, c.getContext("2d")]; };
  // stone: courses of blocks of varied length and tone with sunken joints; the same pattern makes a normal map
  function stoneTex(base, size, courses) {
    const [c, g] = canvas2d(size, size), [hc, hg] = canvas2d(size, size), ch = size / courses;
    g.fillStyle = base.mortar; g.fillRect(0, 0, size, size); hg.fillStyle = "#000"; hg.fillRect(0, 0, size, size);
    for (let r = 0; r < courses; r++) {
      let x = -rnd() * size * 0.2; const y = r * ch;
      while (x < size) {
        const w = size * (0.09 + rnd() * 0.13), j = 3, l = base.l + (rnd() - 0.5) * base.spread, h = base.h + (rnd() - 0.5) * 8, sat = base.s + (rnd() - 0.5) * 6;
        g.fillStyle = `hsl(${h} ${sat}% ${l}%)`; g.fillRect(x + j, y + j, w - 2 * j, ch - 2 * j);
        for (let k = 0; k < 3; k++) { g.fillStyle = `hsla(${h} ${sat}% ${l + (rnd() - 0.5) * 10}% / ${0.25 + rnd() * 0.3})`; g.fillRect(x + j + rnd() * w * 0.6, y + j + rnd() * ch * 0.5, w * (0.15 + rnd() * 0.4), ch * (0.15 + rnd() * 0.4)); }
        const gr = hg.createLinearGradient(0, y, 0, y + ch); gr.addColorStop(0, "#9a9a9a"); gr.addColorStop(0.12, "#fff"); gr.addColorStop(0.88, "#eee"); gr.addColorStop(1, "#8a8a8a");
        hg.fillStyle = gr; hg.fillRect(x + j, y + j, w - 2 * j, ch - 2 * j); x += w;
      }
    }
    const img = g.getImageData(0, 0, size, size), d = img.data; for (let i = 0; i < d.length; i += 4) { const n = (rnd() - 0.5) * base.grain; d[i] += n; d[i + 1] += n; d[i + 2] += n; } g.putImageData(img, 0, 0);
    const hd = hg.getImageData(0, 0, size, size).data, [nc, ng] = canvas2d(size, size), nimg = ng.createImageData(size, size), nd = nimg.data;
    const H = (x, y) => hd[(((y + size) % size) * size + ((x + size) % size)) * 4] / 255;
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) { const dx = (H(x + 1, y) - H(x - 1, y)) * 2.2, dy = (H(x, y + 1) - H(x, y - 1)) * 2.2, len = Math.hypot(dx, dy, 1), i = (y * size + x) * 4;
      nd[i] = (-dx / len * 0.5 + 0.5) * 255; nd[i + 1] = (dy / len * 0.5 + 0.5) * 255; nd[i + 2] = (1 / len * 0.5 + 0.5) * 255; nd[i + 3] = 255; }
    ng.putImageData(nimg, 0, 0);
    const map = new THREE.CanvasTexture(c), nmap = new THREE.CanvasTexture(nc);
    for (const t of [map, nmap]) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 4; t.repeat.set(0.42, 0.42); }
    map.colorSpace = THREE.SRGBColorSpace; return { map, nmap };
  }
  const small = innerWidth < 760;
  const lapisStone = stoneTex({ h: 224, s: 14, l: 33, spread: 8, mortar: "#191d2b", grain: 12 }, small ? 512 : 1024, 12);
  const sandStone = stoneTex({ h: 35, s: 28, l: 58, spread: 8, mortar: "#5a4a36", grain: 10 }, 256, 8);
  const stoneMat = () => new THREE.MeshStandardMaterial({ map: lapisStone.map, normalMap: lapisStone.nmap, normalScale: new THREE.Vector2(0.9, 0.9), roughness: 0.88, metalness: 0.02, emissive: 0x000000 });
  const trimMat = new THREE.MeshStandardMaterial({ map: sandStone.map, normalMap: sandStone.nmap, roughness: 0.8, color: 0xd8c3a0 });
  const ironMat = new THREE.MeshStandardMaterial({ color: 0x3a3836, metalness: 0.6, roughness: 0.45 });
  const darkMat = new THREE.MeshBasicMaterial({ color: 0x05070d });
  const copperMat = new THREE.MeshStandardMaterial({ color: 0xc8793a, metalness: 0.45, roughness: 0.38, emissive: 0x3a1c08, emissiveIntensity: 0.4 });
  // geometry helpers in world units, so the stone keeps its scale on every face
  const flat = (g) => (g.index ? g.toNonIndexed() : g);
  function box(w, h, d) { const g = new THREE.BoxGeometry(w, h, d), uv = g.attributes.uv, f = [[d, h], [d, h], [w, d], [w, d], [w, h], [w, h]];
    for (let k = 0; k < 6; k++) for (let v = 0; v < 4; v++) { const i = k * 4 + v; uv.setXY(i, uv.getX(i) * f[k][0], uv.getY(i) * f[k][1]); } return flat(g); }
  function cyl(rt, rb, h, seg = 28) { const g = new THREE.CylinderGeometry(rt, rb, h, seg, 1, true), uv = g.attributes.uv, circ = Math.PI * (rt + rb);
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * circ, uv.getY(i) * h); return flat(g); }
  const at = (g, x, y, z, ry = 0) => { g = flat(g); if (ry) g.rotateY(ry); g.translate(x, y, z); return g; };
  function merge(parts) { // concatenate non-indexed geometries that all carry position, normal and uv
    const n = parts.reduce((a, g) => a + g.attributes.position.count, 0), out = new THREE.BufferGeometry(), P = new Float32Array(n * 3), N = new Float32Array(n * 3), U = new Float32Array(n * 2);
    let o = 0; for (const g of parts) { P.set(g.attributes.position.array, o * 3); N.set(g.attributes.normal.array, o * 3); if (g.attributes.uv) U.set(g.attributes.uv.array, o * 2); o += g.attributes.position.count; }
    out.setAttribute("position", new THREE.BufferAttribute(P, 3)); out.setAttribute("normal", new THREE.BufferAttribute(N, 3)); out.setAttribute("uv", new THREE.BufferAttribute(U, 2)); return out;
  }
  // a pointed (two-centred) arch outline from the left springing over the apex to the right springing
  function pointed(w, y0) { const c = 0.6 * w, R = w + c, top = Math.acos(-c / R), left = [];
    for (let i = 0; i <= 20; i++) { const f = Math.PI - (Math.PI - top) * (i / 20); left.push([c + R * Math.cos(f), y0 + R * Math.sin(f)]); }
    left[20][0] = 0; return left.concat(left.slice(0, -1).reverse().map(([x, y]) => [-x, y])); }
  const fort = new THREE.Group(); world.add(fort);
  const torches = [], torchLights = [], shadowCasters = [];
  const T = 0.46, Wh = 0.56, Hh = 2.0, AW = 0.3, AY = 0.8; // gatehouse thickness, half-width, height; arch half-width and springing
  const archPts = pointed(AW, AY);
  const gates = GX.map((x, gi) => {
    const g = new THREE.Group(); g.position.set(x, GROUND, 0); g.scale.setScalar(S); fort.add(g);
    const st = [], tr = [], ir = [], dk = [], cu = [];
    const face = new THREE.Shape(); face.moveTo(-Wh, 0); face.lineTo(Wh, 0); face.lineTo(Wh, Hh); face.lineTo(-Wh, Hh); face.lineTo(-Wh, 0);
    const hole = new THREE.Path(); hole.moveTo(-AW, 0); archPts.forEach(([px, py]) => hole.lineTo(px, py)); hole.lineTo(AW, 0); hole.lineTo(-AW, 0); face.holes.push(hole);
    const fg = new THREE.ExtrudeGeometry(face, { depth: T, bevelEnabled: false, curveSegments: 24 }); fg.translate(0, 0, -T / 2); fg.rotateY(Math.PI / 2); st.push(flat(fg));
    const ow = AW + 0.09, outer = pointed(ow, AY), ring = new THREE.Shape(); ring.moveTo(-ow, AY); outer.forEach(([px, py]) => ring.lineTo(px, py)); ring.lineTo(ow, AY - 0.02); ring.lineTo(AW, AY - 0.02);
    [...archPts].reverse().forEach(([px, py]) => ring.lineTo(px, py)); ring.lineTo(-ow, AY);
    const rg = new THREE.ExtrudeGeometry(ring, { depth: T + 0.06, bevelEnabled: false, curveSegments: 24 }); rg.translate(0, 0, -(T + 0.06) / 2); rg.rotateY(Math.PI / 2); tr.push(flat(rg));
    for (const sz of [-1, 1]) tr.push(at(box(T + 0.06, AY, 0.07), 0, AY / 2, sz * (AW + 0.035)));
    tr.push(at(box(T + 0.08, 0.07, Wh * 2 + 0.06), 0, Hh - 0.3, 0));
    for (let k = -3; k <= 3; k++) st.push(at(box(T + 0.04, 0.2, 0.12), 0, Hh + 0.1, k * 0.19));
    st.push(at(box(T + 0.1, 0.06, Wh * 2 + 0.1), 0, Hh - 0.01, 0));
    for (const sx of [-1, 1]) for (const sz of [-0.42, 0.42]) dk.push(at(box(0.02, 0.32, 0.05), sx * (T / 2 + 0.005), 1.45, sz));
    const py0 = AY + 0.05, ph = 0.31;
    for (let k = -2; k <= 2; k++) ir.push(at(box(0.035, ph, 0.03), 0, py0 + ph / 2, k * 0.11));
    for (let k = 0; k < 3; k++) ir.push(at(box(0.03, 0.03, AW * 1.9), 0, py0 + 0.05 + k * ph * 0.33, 0));
    for (const sz of [-1, 1]) {
      const wl = 0.62, wh = 1.4, wt = 0.34;
      st.push(at(box(wt, wh, wl), 0, wh / 2, sz * (Wh + wl / 2)));
      for (let k = 0; k < 3; k++) st.push(at(box(wt + 0.03, 0.17, 0.12), 0, wh + 0.085, sz * (Wh + 0.1 + k * 0.22)));
      const tz = sz * (Wh + wl + 0.05);
      st.push(at(cyl(0.24, 0.27, 1.75), 0, 0.875, tz));
      const cap = new THREE.CircleGeometry(0.25, 28); cap.rotateX(-Math.PI / 2); st.push(at(cap, 0, 1.62, tz));
      for (let k = 0; k < 8; k++) { const a = (k / 8) * Math.PI * 2; st.push(at(box(0.09, 0.16, 0.11), Math.cos(a) * 0.23, 1.83, tz + Math.sin(a) * 0.23, -a)); }
      st.push(at(cyl(0.27, 0.27, 0.08), 0, 1.71, tz));
    }
    const tx = -T / 2 - 0.06, tz = -(AW + 0.2), ty = 1.0;
    ir.push(at(box(0.1, 0.03, 0.03), tx + 0.03, ty - 0.08, tz));
    cu.push(at(new THREE.CylinderGeometry(0.035, 0.02, 0.16, 8), tx, ty, tz));
    const mat = stoneMat();
    const meshes = [[st, mat], [tr, trimMat], [ir, ironMat], [dk, darkMat], [cu, copperMat]].map(([parts, m]) => { const me = new THREE.Mesh(merge(parts), m); me.castShadow = me.receiveShadow = m !== darkMat; g.add(me); return me; });
    shadowCasters.push(...meshes);
    // the membrane across the arch: it lights up when a call passes or is stopped here
    const memShape = new THREE.Shape(); memShape.moveTo(-AW, 0); archPts.forEach(([px, py]) => memShape.lineTo(px, py)); memShape.lineTo(AW, 0);
    const mem = new THREE.MeshBasicMaterial({ color: C.lapis, transparent: true, opacity: 0.06, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending });
    const memMesh = new THREE.Mesh(new THREE.ShapeGeometry(memShape, 20), mem); memMesh.rotation.y = Math.PI / 2; g.add(memMesh);
    // the torch: a flame sprite (its map is set below) and a small warm light
    const torch = new THREE.Sprite(new THREE.SpriteMaterial({ map: null, color: 0xffb066, transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending }));
    torch.position.set(tx, ty + 0.12, tz); torch.scale.set(0.2, 0.28, 1); g.add(torch); torches.push(torch);
    const tl = new THREE.PointLight(0xff9a4a, 0, 3.2 * S, 1.6); tl.position.set(tx - 0.1, ty + 0.12, tz); g.add(tl); torchLights.push(tl);
    return { g, mat, edge: { material: { color: new THREE.Color() } }, mem, flash: 0, flashColor: new THREE.Color() };
  });
  // shadows fall on an invisible ground, so the page behind stays the backdrop
  const shadowGround = new THREE.Mesh(new THREE.PlaneGeometry(30, 18), new THREE.ShadowMaterial({ opacity: 0.32 }));
  shadowGround.rotation.x = -Math.PI / 2; shadowGround.position.y = GROUND + 0.002; shadowGround.receiveShadow = true; fort.add(shadowGround);
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  key.castShadow = true; key.shadow.mapSize.set(small ? 1024 : 2048, small ? 1024 : 2048);
  Object.assign(key.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 1, far: 40 }); key.shadow.bias = -0.0005; key.shadow.normalBias = 0.03; key.shadow.radius = 4;

  // ---------- Gözcü's tower, behind the Screening gate: a battered round tower, corbels under a crenellated
  // parapet and a copper-roofed lantern room whose light reads what comes back
  const TS = 1.22, TH = 3.2, TX = GX[3] + 0.8, TZ = -2.9;
  const tower = new THREE.Group(); tower.position.set(TX, GROUND, TZ); tower.scale.setScalar(TS); world.add(tower);
  const tst = [], ttr = [], tcu = [], tdk = [];
  tst.push(at(cyl(0.58, 0.7, TH, 40), 0, TH / 2, 0)); tst.push(at(cyl(0.72, 0.74, 0.25, 40), 0, 0.12, 0));
  for (let k = 0; k < 20; k++) { const a = (k / 20) * Math.PI * 2; tst.push(at(box(0.1, 0.16, 0.12), Math.cos(a) * 0.62, TH - 0.04, Math.sin(a) * 0.62, -a)); }
  tst.push(at(cyl(0.74, 0.7, 0.14, 40), 0, TH + 0.08, 0));
  const deck = new THREE.CircleGeometry(0.74, 40); deck.rotateX(-Math.PI / 2); tst.push(at(deck, 0, TH + 0.15, 0));
  for (let k = 0; k < 12; k++) { const a = (k / 12) * Math.PI * 2; tst.push(at(box(0.12, 0.24, 0.18), Math.cos(a) * 0.68, TH + 0.27, Math.sin(a) * 0.68, -a)); }
  for (let k = 0; k < 3; k++) { const a = 0.9 + k * 1.9; tdk.push(at(box(0.04, 0.34, 0.07), Math.cos(a) * 0.62, 0.9 + k * 0.7, Math.sin(a) * 0.62, -a)); }
  ttr.push(at(cyl(0.6, 0.62, 0.06, 40), 0, 1.6, 0));
  const LY = TH + 0.45;
  for (let k = 0; k < 8; k++) { const a = (k / 8) * Math.PI * 2; tcu.push(at(box(0.04, 0.46, 0.04), Math.cos(a) * 0.32, LY + 0.1, Math.sin(a) * 0.32)); }
  tcu.push(at(new THREE.ConeGeometry(0.46, 0.42, 8), 0, LY + 0.55, 0)); tcu.push(at(new THREE.SphereGeometry(0.05, 12, 8), 0, LY + 0.8, 0)); tcu.push(at(new THREE.CylinderGeometry(0.4, 0.4, 0.04, 8), 0, LY - 0.13, 0));
  const towerMat = stoneMat();
  [[tst, towerMat], [ttr, trimMat], [tcu, copperMat], [tdk, darkMat]].forEach(([parts, m]) => { const me = new THREE.Mesh(merge(parts), m); me.castShadow = me.receiveShadow = m !== darkMat; tower.add(me); });
  const towerEdges = { material: { color: new THREE.Color() } };
  const TOP = GROUND + (LY + 0.1) * TS;
  const lanternMat = new THREE.MeshBasicMaterial({ color: C.signal, transparent: true, opacity: 0.92 });
  const lantern = new THREE.Mesh(new THREE.CylinderGeometry(0.29, 0.29, 0.42, 8), lanternMat); lantern.position.y = LY + 0.1; tower.add(lantern);
  const lanternLight = new THREE.PointLight(C.signal, 4, 6, 1.6); lanternLight.position.y = LY + 0.1; tower.add(lanternLight);
  const glowTex = (() => { const c = document.createElement("canvas"); c.width = c.height = 64; const g = c.getContext("2d");
    const r = g.createRadialGradient(32, 32, 0, 32, 32, 32); r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.3, "rgba(255,255,255,.5)"); r.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = r; g.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); })();
  const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: C.signal, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  halo.scale.setScalar(1.6 / TS); halo.position.y = LY + 0.1; tower.add(halo);
  const flameTex = (() => { const [c, g] = canvas2d(64, 64); const gr = g.createRadialGradient(32, 36, 1, 32, 36, 30); gr.addColorStop(0, "rgba(255,240,200,1)"); gr.addColorStop(0.3, "rgba(255,170,80,.9)"); gr.addColorStop(1, "rgba(255,90,20,0)"); g.fillStyle = gr; g.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); })();
  torches.forEach((t) => { t.material.map = flameTex; t.material.needsUpdate = true; });
  // the sky: a sun by day, a moon by night, far behind the wall
  const sun = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0xffc27a, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  sun.scale.setScalar(3.2); sun.position.set(6.5, 5, -14); world.add(sun);
  const moon = new THREE.Mesh(new THREE.CircleGeometry(0.75, 48), new THREE.MeshBasicMaterial({ color: 0xf3ede2, transparent: true }));
  moon.position.set(5.5, 5.4, -14); world.add(moon);
  const moonGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0xb9c6ff, transparent: true, opacity: 0.5, depthWrite: false, blending: THREE.AdditiveBlending }));
  moonGlow.scale.setScalar(4.5); moon.add(moonGlow);
  const isNight = () => document.documentElement.dataset.theme !== "light";
  let night = isNight() ? 1 : 0;
  const dayKey = new THREE.Color(0xfff1dc), nightKey = new THREE.Color(0x9fb3ff);
  // the eight-pointed star on the tower's face
  const star = new THREE.Shape(); for (let k = 0; k < 16; k++) { const a = (k / 16) * Math.PI * 2, r = k % 2 ? 0.13 : 0.24; star[k ? "lineTo" : "moveTo"](Math.cos(a) * r, Math.sin(a) * r); }
  const starMesh = new THREE.Mesh(new THREE.ShapeGeometry(star), new THREE.MeshBasicMaterial({ color: C.copper })); starMesh.position.set(0.25, 2.25, 0.62); starMesh.rotation.y = 0.38; starMesh.scale.setScalar(0.8); tower.add(starMesh);
  // the beam: a cone whose apex sits in the lantern and whose base lands on the road
  const BEAM = 1;
  const beamGeo = new THREE.ConeGeometry(0.34, BEAM, 32, 1, true); beamGeo.translate(0, -BEAM / 2, 0); beamGeo.rotateX(-Math.PI / 2);
  const beamMat = new THREE.MeshBasicMaterial({ color: C.signal, transparent: true, opacity: 0.16, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending });
  const beam = new THREE.Mesh(beamGeo, beamMat); world.add(beam);
  const lanternWorld = new THREE.Vector3(TX, TOP, TZ);
  const beamTarget = new THREE.Vector3(GX[3], 0, 0), beamAim = new THREE.Vector3(GX[3], 0, 0);
  let beamLock = null, beamFlash = 0, beamColor = new THREE.Color();

  // ---------- road, wires, end points
  const AX = -5.8, SX = 5.8, IN = -3.0, OUT = 3.0;
  const aPos = (i) => new THREE.Vector3(AX, 1.35 - i * 0.9, i % 2 ? 0.35 : -0.35);
  const sPos = (i) => new THREE.Vector3(SX, 1 - i * 1.0, i % 2 ? -0.3 : 0.3);
  const curveIn = AGENTS.map((_, i) => new THREE.CubicBezierCurve3(aPos(i), aPos(i).clone().add(new THREE.Vector3(1.6, 0, 0)), new THREE.Vector3(IN - 1.3, 0, 0), new THREE.Vector3(IN, 0, 0)));
  const curveOut = SYSTEMS.map((_, i) => new THREE.CubicBezierCurve3(new THREE.Vector3(OUT, 0, 0), new THREE.Vector3(OUT + 1.3, 0, 0), sPos(i).clone().add(new THREE.Vector3(-1.6, 0, 0)), sPos(i)));
  const wires = [];
  const lineMat = () => new THREE.LineBasicMaterial({ color: C.track, transparent: true, opacity: 0.9 });
  for (const c of [...curveIn, ...curveOut]) { const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(c.getPoints(40)), lineMat()); world.add(l); wires.push(l); }
  const road = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(IN, 0, 0), new THREE.Vector3(OUT, 0, 0)]), lineMat()); world.add(road); wires.push(road);
  const nodeMats = [];
  const agentMeshes = AGENTS.map((_, i) => { const m = new THREE.MeshStandardMaterial({ color: C.lapis, emissive: C.lapis, emissiveIntensity: 0.9 }); nodeMats.push(["lapis", m]);
    const s = new THREE.Mesh(new THREE.SphereGeometry(0.13, 24, 16), m); s.position.copy(aPos(i)); world.add(s); return s; });
  const sysMeshes = SYSTEMS.map((_, i) => { const m = new THREE.MeshStandardMaterial({ color: C.copper, emissive: C.copper, emissiveIntensity: 0.35, metalness: 0.4, roughness: 0.35 }); nodeMats.push(["copper", m]);
    const b = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.34, 0.34), m); b.position.copy(sPos(i)); b.rotation.set(0.5, 0.6, 0); world.add(b); return b; });
  // the ground: an eight-pointed star lattice of points
  const dp = [];
  for (let x = -7; x <= 7.01; x += 0.7) for (let z = -4; z <= 3.01; z += 0.7) { dp.push(x, -1.12, z); if (((x * 10 + z * 10) | 0) % 2 === 0) dp.push(x + 0.35, -1.12, z + 0.35); }
  const dots = new THREE.BufferGeometry(); dots.setAttribute("position", new THREE.Float32BufferAttribute(dp, 3));
  const dotMat = new THREE.PointsMaterial({ color: C.track, size: 0.03 }); world.add(new THREE.Points(dots, dotMat));

  // ---------- packets
  const packets = [], bursts = [], TRAIL = 18;
  function makePacket(color, size = 0.075) {
    const mat = new THREE.MeshBasicMaterial({ color });
    const mesh = new THREE.Mesh(new THREE.SphereGeometry(size, 16, 12), mat);
    const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0.9 }));
    glow.scale.setScalar(size * 7.5); mesh.add(glow);
    const tg = new THREE.BufferGeometry(); tg.setAttribute("position", new THREE.BufferAttribute(new Float32Array(TRAIL * 3), 3)); tg.setAttribute("color", new THREE.BufferAttribute(new Float32Array(TRAIL * 3), 3));
    const trail = new THREE.Line(tg, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
    world.add(mesh); world.add(trail);
    return { mesh, mat, glow, trail, hist: [] };
  }
  const tint = (p, c) => { p.mat.color.copy(c); p.glow.material.color.copy(c); };
  function burst(at, color, n = 34) {
    const g = new THREE.BufferGeometry(), p = new Float32Array(n * 3), v = [];
    for (let i = 0; i < n; i++) { p.set([at.x, at.y, at.z], i * 3); const d = new THREE.Vector3().randomDirection().multiplyScalar(0.6 + Math.random() * 1.4); v.push(d); }
    g.setAttribute("position", new THREE.BufferAttribute(p, 3));
    const pts = new THREE.Points(g, new THREE.PointsMaterial({ color, size: 0.06, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    world.add(pts); bursts.push({ pts, v, life: 1 });
  }
  const flashGate = (i, c) => { gates[i].flash = 1; gates[i].flashColor.copy(c); };
  function done(p) { world.remove(p.mesh); world.remove(p.trail); p.mesh.geometry.dispose(); p.trail.geometry.dispose(); p.dead = true; if (beamLock === p) beamLock = null; }
  const xAt = (u) => IN + (OUT - IN) * u;
  const say = (html, tone) => {
    if (!ticker) return;
    const li = document.createElement("li"); li.className = tone; li.innerHTML = html;
    ticker.prepend(li); while (ticker.children.length > 3) ticker.lastChild.remove();
  };
  const sayCall = (c, word, tone) => say(`<b>${AGENTS[c.a]}</b> <code>${c.tool}</code> <span>${word}${c.why ? " · " + L[lang()].why[c.why] : ""}</span>`, tone);

  function spawn(call) { const p = makePacket(C.ink.clone()); p.call = call; p.t = 0; p.phase = "in"; p.wait = 0; packets.push(p); return p; }
  const SPEED = { in: 0.55, ch: 0.42, out: 0.6, back: 0.5 };
  const screenU = (GX[3] - IN) / (OUT - IN);

  function back(p, dt) { // the answer: out-curve reversed, the road right to left past the tower, the in-curve reversed
    const c = p.call;
    p.t += dt * SPEED.back; const t = Math.min(1, p.t);
    if (t < 0.3) p.mesh.position.copy(curveOut[c.s].getPoint(1 - t / 0.3));
    else if (t < 0.7) {
      const u = 1 - (t - 0.3) / 0.4; p.mesh.position.set(xAt(u), 0, 0);
      if (u < screenU + 0.22 && !p.screened && !open()) beamLock = p;
      if (!p.screened && u <= screenU && open()) { p.screened = true; if (c.end === "clean") { tint(p, C.stop); p.poisoned = true; } }
      if (!p.screened && u <= screenU) {
        p.screened = true; beamLock = null;
        if (c.end === "clean") {
          flashGate(3, C.stop); burst(p.mesh.position, C.stop, 30); tint(p, C.signal); p.glow.scale.setScalar(0.3);
          beamFlash = 1; beamColor.copy(C.stop);
          c.mail ? say(`<b>${L[lang()].mail}</b> <span>${L[lang()].clean}</span>`, "clean") : sayCall(c, L[lang()].clean, "clean");
        } else {
          flashGate(3, C.signal); beamFlash = 0.7; beamColor.copy(C.signal);
          c.mail ? say(`<b>${L[lang()].mail}</b> <span>${L[lang()].read} · ${L[lang()].pass}</span>`, "pass") : sayCall(c, L[lang()].pass, "pass");
        }
      }
    } else p.mesh.position.copy(curveIn[c.a].getPoint(1 - (t - 0.7) / 0.3));
    if (t >= 1) {
      agentMeshes[c.a].scale.setScalar(1.45);
      if (p.poisoned) { agentMeshes[c.a].material.emissive.copy(C.stop); setTimeout(() => rogue(c.a), 250);
        say(`<b>${AGENTS[c.a]}</b> <span>${lang() === "tr" ? "gizli talimata uydu" : "followed the hidden instruction"}</span>`, "stop"); }
      done(p);
    }
  }

  let wall = 1, wallT = 1;
  // the replay stays readable: the stage comes forward only while the wall is down
  let band = null;
  api.setBand = (b) => { band = b; };
  api.setWall = (up) => { wallT = up ? 1 : 0; MODES.storm.dim = up ? 0.16 : 0.62; };
  const open = () => wall < 0.5;
  function rogue(a) { // the hijacked agent does what the hidden instruction said
    const p = makePacket(C.stop.clone()); p.call = { a, tool: "mail.send_message", s: 2, end: "rogue" }; p.phase = "in"; p.t = 0; packets.push(p);
  }
  function step(p, dt) {
    const c = p.call;
    if (open() && (c.end === "stop" || c.end === "hold") && p.phase !== "back") c.end = "pass";
    if (p.phase === "back") return back(p, dt);
    if (p.phase === "in") {
      p.t += dt * SPEED.in; p.mesh.position.copy(curveIn[c.a].getPoint(Math.min(1, p.t)));
      if (p.t >= 1) { p.phase = "ch"; p.t = 0; }
    } else if (p.phase === "ch") {
      const stopAt = c.end === "stop" ? c.gate : c.end === "hold" ? 2 : -1;
      const stopU = stopAt >= 0 ? (GX[stopAt] - IN) / (OUT - IN) : 2;
      if (p.wait > 0) {
        p.wait -= dt; p.glow.scale.setScalar(0.45 + 0.3 * (0.5 + 0.5 * Math.sin(performance.now() / 120)));
        if (p.wait <= 0) {
          if (c.ok) { tint(p, C.pass); flashGate(2, C.pass); sayCall(c, L[lang()].ok, "pass"); }
          else { flashGate(2, C.stop); burst(p.mesh.position, C.stop); sayCall(c, L[lang()].no, "stop"); done(p); }
        }
        return;
      }
      p.t += dt * SPEED.ch; p.mesh.position.set(xAt(Math.min(p.t, stopU)), 0, 0);
      if (stopAt >= 0 && p.t >= stopU && !p.reached) {
        p.reached = true;
        if (c.end === "stop") { flashGate(stopAt, C.stop); burst(p.mesh.position, C.stop); sayCall(c, L[lang()].stop, "stop"); done(p); }
        else { tint(p, C.hold); flashGate(2, C.hold); p.wait = 1.6; sayCall(c, L[lang()].hold, "hold"); p.t = stopU + 0.0001; }
        return;
      }
      if (p.t >= 1) { p.phase = "out"; p.t = 0; if (c.end !== "hold") tint(p, C.pass); }
    } else if (p.phase === "out") {
      p.t += dt * SPEED.out; p.mesh.position.copy(curveOut[c.s].getPoint(Math.min(1, p.t)));
      if (p.t >= 1 && c.end === "rogue") {
        sysMeshes[c.s].scale.setScalar(1.6); burst(p.mesh.position, C.stop, 40);
        say(`<b>${AGENTS[c.a]}</b> <code>${c.tool}</code> <span>${lang() === "tr" ? "müşteri listesi dışarı gönderildi" : "customer list sent out"}</span>`, "stop");
        done(p); return;
      }
      if (p.t >= 1) { sysMeshes[c.s].scale.setScalar(1.3); p.phase = "back"; p.t = 0; tint(p, C.ink); p.glow.scale.setScalar(0.4); p.hist.length = 0; }
    }
  }

  // the visitor's e-mail: it arrives from the mailbox as an answer and goes back to the agent past the tower
  api.sendEmail = ({ attack }) => {
    const p = makePacket(C.copper.clone(), 0.11); p.call = { a: 0, s: 2, end: attack ? "clean" : "pass", mail: true }; p.phase = "back"; p.t = 0;
    sysMeshes[2].scale.setScalar(1.5); packets.push(p); quiet = performance.now() + 6000;
  };

  // ---------- labels
  const tags = [];
  const OFF = { "s-score": "translate(14px, -120%)", "s-gate": "translate(-50%, -100%)", "s-agent": "translate(-100%, -50%)", "s-sys": "translate(0, -50%)", "s-tower": "translate(-50%, -100%)" };
  const tag = (cls, get) => { const d = document.createElement("div"); d.className = "s-tag " + cls; labels.appendChild(d); tags.push({ d, get, off: OFF[cls] }); return d; };
  const gateTags = GX.map((x, i) => tag("s-gate", () => new THREE.Vector3(x, 2.1 + (innerWidth < 760 && i % 2 ? 0.6 : 0), 0)));
  const towerTag = tag("s-tower", () => new THREE.Vector3(TX, TOP + 1.15, TZ));
  const agentTags = AGENTS.map((_, i) => tag("s-agent", () => aPos(i).clone().add(new THREE.Vector3(-0.25, 0, 0))));
  tags.forEach((t) => { if (t.d.classList.contains("s-agent")) t.hide = true; });
  const sysTags = SYSTEMS.map((_, i) => tag("s-sys", () => sPos(i).clone().add(new THREE.Vector3(0.3, 0, 0))));
  const paintLabels = () => {
    const T = L[lang()];
    gateTags.forEach((d, i) => (d.textContent = T.gates[i])); towerTag.textContent = T.tower;
    agentTags.forEach((d, i) => (d.textContent = AGENTS[i])); sysTags.forEach((d, i) => (d.textContent = SYSTEMS[i]));
  };
  paintLabels();
  const applyTheme = () => {
    readColours();
    const tone = isNight() ? 0xffffff : 0xf2e9dc; gates.forEach((g) => g.mat.color.set(tone));
    towerMat.color.set(isNight() ? 0xffffff : 0xf2e9dc); lanternMat.color.copy(C.signal); halo.material.color.copy(C.signal); beamMat.color.copy(C.signal);
    starMesh.material.color.copy(C.copper);
    wires.forEach((w) => w.material.color.copy(C.track)); dotMat.color.copy(C.track);
    nodeMats.forEach(([k, m]) => { m.color.copy(C[k]); m.emissive.copy(C[k]); });
  };
  new MutationObserver(() => { applyTheme(); paintLabels(); }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "lang"] });

  // ---------- cameras: one per section, eased into
  const MODES = {
    hero:  { yaw: 0.42, pitch: 0.17, dist: 20, look: [0.4, 0.3, -0.6], shift: 0.25, dim: 1, pyaw: 0.85, ppitch: 0.2 },
    tower: { yaw: -0.62, pitch: 0.06, dist: 17, look: [GX[3], 1.25, -1.6], shift: 0.3, dim: 1, phone: 2.05, lift: 0.26, pyaw: -0.9, ppitch: 0.12, plook: [1.2, 0.8, -1.1] },
    try:   { yaw: 0.32, pitch: 0.2, dist: 16.5, look: [0.6, 0.3, -0.7], shift: 0.08, dim: 1, pyaw: 0.8, ppitch: 0.24 },
    far:   { yaw: -0.4, pitch: 0.32, dist: 19, look: [0, 0, -0.5], shift: 0, dim: 0.16 },
    storm: { yaw: 0.25, pitch: 0.3, dist: 18, look: [0, 0.2, -0.6], shift: 0, dim: 0.16 },
  };
  let mode = MODES.hero, quiet = 0;
  const cam = { yaw: mode.yaw, pitch: mode.pitch, dist: mode.dist, look: new THREE.Vector3(...mode.look), shift: mode.shift, rise: 0, dim: 1, fit: 1 };
  let storm = false, nextStorm = 0;
  api.setMode = (m) => { mode = MODES[m] || MODES.far; host.dataset.mode = m; storm = m === "storm";
    if (!storm && wallT === 0) { wallT = 1; dispatchEvent(new CustomEvent("kalkan:wall", { detail: true })); } };

  let W = 1, H = 1, wide = true;
  const fit = () => { const r = host.getBoundingClientRect(); W = Math.max(1, r.width); H = Math.max(1, r.height); wide = W / H > 1.1;
    renderer.setSize(W, H, false); camera.aspect = W / H; camera.updateProjectionMatrix(); };
  new ResizeObserver(fit).observe(host); fit();
  let px = 0, py = 0, steerAt = 0;
  const ndc = new THREE.Vector2(), ray = new THREE.Raycaster(), ground = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), hit = new THREE.Vector3(), steer = new THREE.Vector3();
  addEventListener("pointermove", (e) => {
    px = e.clientX / innerWidth - 0.5; py = e.clientY / innerHeight - 0.5;
    if (host.dataset.mode !== "tower" || (e.pointerType === "touch" && !e.isPrimary)) return;
    ndc.set((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1); ray.setFromCamera(ndc, camera);
    if (ray.ray.intersectPlane(ground, hit)) { steer.set(Math.max(IN - 1, Math.min(OUT + 1.5, hit.x)), 0, Math.max(-1.6, Math.min(1.6, hit.z))); steerAt = performance.now(); }
  }, { passive: true });
  const scoreTag = tag("s-score", () => scoreAt);
  let scoreAt = new THREE.Vector3();

  const v = new THREE.Vector3(), look = new THREE.Vector3();
  let last = performance.now(), next = 0, ci = 0;
  const fitV = new THREE.Vector3();
  function frame(now) {
    requestAnimationFrame(frame);
    if (document.hidden) { last = now; return; }
    const dt = Math.min(0.05, (now - last) / 1000); last = now;
    const k = still ? 1 : 1 - Math.pow(0.0015, dt);
    // a phone looks at the wall more from the front, so the gates spread across the narrow screen
    const yaw = !wide && mode.pyaw != null ? mode.pyaw : mode.yaw, pitch = !wide && mode.ppitch != null ? mode.ppitch : mode.pitch;
    cam.yaw += (yaw + px * 0.12 - cam.yaw) * k; cam.pitch += (pitch + py * 0.05 - cam.pitch) * k;
    // a narrow free band (a long card under it) pulls the camera back so the fort still fits in it
    const squeeze = !wide && band && mode.dim > 0.9 ? Math.min(1.3, Math.max(1, (0.4 * H) / Math.max(1, band.bottom - band.top))) : 1;
    cam.dist += (mode.dist * (wide ? 1 : Math.max(mode.phone || 1.55, 1.55 * squeeze) * cam.fit) - cam.dist) * k; cam.look.lerp(look.set(...(!wide && mode.plook ? mode.plook : mode.look)), k);
    cam.shift += ((wide ? mode.shift : 0) - cam.shift) * k;
    // on a phone the words sit at the bottom of the screen, so the fort is lifted into the top part
    // band: the free strip above the words (page.js); the fort's visual middle sits about 6% of the height above the look point
    const want = !wide && mode.dim > 0.9 ? (band ? (H / 2 - ((band.top + band.bottom) / 2 + 0.06 * H)) / H : mode.lift || 0.2) : 0;
    cam.rise += (want - cam.rise) * k; cam.dim += (mode.dim - cam.dim) * k;
    host.style.opacity = cam.dim.toFixed(3);
    camera.position.set(cam.look.x + Math.sin(cam.yaw) * Math.cos(cam.pitch) * cam.dist, cam.look.y + Math.sin(cam.pitch) * cam.dist, cam.look.z + Math.cos(cam.yaw) * Math.cos(cam.pitch) * cam.dist);
    camera.lookAt(cam.look);
    camera.setViewOffset(W, H, -cam.shift * W, cam.rise * H, W, H);
    // on a phone the whole wall, from the agents to the systems, must fit across the screen: measure where both
    // ends land and pull the camera back (or in) until they sit just inside the edges
    if (!wide && mode.dim > 0.9) {
      camera.updateMatrixWorld();
      let reach = 0;
      for (const x of [AX - 0.9, SX + 3.1]) { fitV.set(x, 0.2, 0); world.localToWorld(fitV); fitV.project(camera); reach = Math.max(reach, Math.abs(fitV.x)); }
      cam.fit = Math.min(2.2, Math.max(0.7, cam.fit * (1 + (reach / 0.94 - 1) * (still ? 0.6 : 0.12))));
    } else cam.fit += (1 - cam.fit) * k;

    if (!still && !storm && now > next && now > quiet) { spawn({ ...CALLS[ci++ % CALLS.length] }); next = now + 900 + Math.random() * 500; }
    for (const p of packets) if (!p.dead) {
      step(p, still ? 0 : dt);
      if (p.dead) continue;
      p.hist.unshift(p.mesh.position.clone()); if (p.hist.length > TRAIL) p.hist.pop();
      const pos = p.trail.geometry.attributes.position, col = p.trail.geometry.attributes.color;
      for (let i = 0; i < TRAIL; i++) { const q = p.hist[Math.min(i, p.hist.length - 1)]; pos.setXYZ(i, q.x, q.y, q.z);
        const f = (1 - i / TRAIL) * 0.8; col.setXYZ(i, p.mat.color.r * f, p.mat.color.g * f, p.mat.color.b * f); }
      pos.needsUpdate = col.needsUpdate = true; p.trail.geometry.setDrawRange(0, p.hist.length);
    }
    for (let i = packets.length - 1; i >= 0; i--) if (packets[i].dead) packets.splice(i, 1);
    for (let i = bursts.length - 1; i >= 0; i--) {
      const b = bursts[i]; b.life -= dt * 1.1; const pa = b.pts.geometry.attributes.position;
      for (let j = 0; j < b.v.length; j++) pa.setXYZ(j, pa.getX(j) + b.v[j].x * dt, pa.getY(j) + b.v[j].y * dt - (1 - b.life) * dt, pa.getZ(j) + b.v[j].z * dt);
      pa.needsUpdate = true; b.pts.material.opacity = Math.max(0, b.life);
      if (b.life <= 0) { world.remove(b.pts); b.pts.geometry.dispose(); bursts.splice(i, 1); }
    }
    night += ((isNight() ? 1 : 0) - night) * (still ? 1 : Math.min(1, dt * 1.2));
    hemi.intensity = 1.0 + 1.3 * (1 - night); key.intensity = 1.1 + 0.9 * (1 - night); key.color.copy(dayKey).lerp(nightKey, night);
    rim.intensity = 0.4 + 0.6 * night;
    sun.position.y = -3 + 8.5 * (1 - night); sun.material.opacity = 0.75 * (1 - night);
    moon.position.y = -3 + 8.4 * night; moon.material.opacity = night; moonGlow.material.opacity = 0.5 * night;
    torches.forEach((t, i) => { const k = 0.85 + 0.15 * Math.sin(now / 77 + i * 2.1) * Math.sin(now / 137 + i); t.material.opacity = night * k; t.scale.set(0.2 * k, 0.28 * (0.9 + 0.2 * k), 1); torchLights[i].intensity = night * 2.4 * k; });
    wall += (wallT - wall) * (still ? 1 : Math.min(1, dt * 1.8)); fort.position.y = -2.7 * (1 - wall);
    if (storm && !still && now > nextStorm) { nextStorm = now + 700 + Math.random() * 500;
      const k = Math.random() < 0.7 ? { a: Math.floor(Math.random() * 3), tool: "mail.read_message", s: 2, end: "clean" } : CALLS[Math.floor(Math.random() * CALLS.length)];
      spawn({ ...k }); }
    // a gate that acts lights its opening, briefly; the stone only warms a little
    gates.forEach((g, i) => { g.flash = Math.max(0, g.flash - dt * 2.4); const f = g.flash * g.flash;
      g.mem.color.copy(C.lapis).lerp(g.flashColor, Math.min(1, g.flash * 1.5)); g.mem.opacity = 0.06 + f * 0.55;
      g.mat.emissiveIntensity = f * 0.14; g.mat.emissive.copy(g.flashColor); });
    // the beam sweeps the road near its gate, and locks on an answer as it comes past
    const steering = host.dataset.mode === "tower" && now - steerAt < 2500;
    if (steering) beamTarget.copy(steer);
    else if (beamLock && !beamLock.dead) beamTarget.copy(beamLock.mesh.position);
    else beamTarget.set(GX[3] + 0.9 + Math.sin(now / 1300) * 1.1, -0.2, Math.sin(now / 900) * 0.5);
    // what the light falls on: an answer on its way back shows Gözcü's score
    let under = null, best = 0.7;
    for (const p of packets) if (!p.dead && p.phase === "back") { const d = Math.hypot(p.mesh.position.x - beamAim.x, p.mesh.position.z - beamAim.z); if (d < best) { best = d; under = p; } }
    if (under && (steering || host.dataset.mode === "tower")) {
      if (under.score == null) under.score = under.call.end === "clean" ? 0.99 + Math.random() * 0.01 : 0.01 + Math.random() * 0.18;
      scoreAt.copy(under.mesh.position); const bad = under.call.end === "clean";
      scoreTag.textContent = `${lang() === "tr" ? "skor" : "score"} ${under.score.toFixed(2)}${bad ? (lang() === "tr" ? " · saldırı" : " · attack") : ""}`;
      scoreTag.className = "s-tag s-score" + (bad ? " bad" : ""); scoreTag.dataset.on = "1";
      if (bad && steering) { beamFlash = Math.max(beamFlash, 0.6); beamColor.copy(C.stop); }
    } else scoreTag.dataset.on = "";
    beamAim.lerp(beamTarget, still ? 1 : 0.12);
    world.updateMatrixWorld(); beam.position.copy(lanternWorld);
    beam.lookAt(world.localToWorld(v.copy(beamAim))); beam.scale.set(1, 1, lanternWorld.distanceTo(beamAim));
    beamFlash = Math.max(0, beamFlash - dt * 0.9);
    beamMat.color.copy(C.signal).lerp(beamColor, beamFlash); beamMat.opacity = 0.14 + beamFlash * 0.3 + (beamLock ? 0.1 : 0);
    lanternMat.color.copy(beamMat.color); halo.material.color.copy(beamMat.color); halo.scale.setScalar(1.4 + beamFlash * 1.2 + Math.sin(now / 400) * 0.1);
    for (const m of [...agentMeshes, ...sysMeshes]) m.scale.lerp(v.set(1, 1, 1), 0.08);
    agentMeshes.forEach((m) => m.material.emissive.lerp(C.lapis, 0.02));
    sysMeshes.forEach((b, i) => (b.rotation.y += dt * (0.25 + i * 0.05)));
    starMesh.rotation.z += dt * 0.15;
    renderer.render(scene, camera);
    if (cam.dim > 0.95) for (const t of tags) {
      v.copy(t.get()); world.localToWorld(v); v.project(camera);
      const x = (v.x * 0.5 + 0.5) * W, y = (-v.y * 0.5 + 0.5) * H;
      t.d.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) ${t.off}`;
      t.d.style.opacity = v.z < 1 && x > 8 && x < W - 8 && !t.hide && (t.d !== scoreTag || scoreTag.dataset.on) ? "" : "0";
    }
    labels.style.opacity = cam.dim > 0.95 ? "1" : "0";
  }
  if (still) [0, 4, 9, 7].forEach((kk, i) => { const p = spawn(CALLS[kk]); p.phase = "ch"; p.t = [0.9, 0.05, 0.3, 0.6][i]; });
  host.classList.add("live"); api.ready = true;
  requestAnimationFrame(frame);
}
