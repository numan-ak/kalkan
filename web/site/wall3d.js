/* The stone kit shared by the home page and Kuşatma: dressed stone with a normal map drawn from its own
   joints, gatehouses with pointed arches, turrets, a raised portcullis and a torch, and Gözcü's round tower
   with its lantern room. Everything is built in world units so the stone keeps its scale on every face. */
import * as THREE from "./vendor/three.module.min.js";

const canvas2d = (w, h) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return [c, c.getContext("2d")]; };

export function kit({ small = innerWidth < 760 } = {}) {
  let q = 11; const rnd = () => ((q = (q * 16807) % 2147483647) / 2147483647);
  // courses of blocks of varied length and tone with sunken joints; the same pattern gives the normal map
  function stoneTex(base, size, courses) {
    const [c, g] = canvas2d(size, size), [, hg] = canvas2d(size, size), ch = size / courses, hc = hg.canvas;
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
    ng.putImageData(nimg, 0, 0); void hc;
    const map = new THREE.CanvasTexture(c), nmap = new THREE.CanvasTexture(nc);
    for (const t of [map, nmap]) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 4; t.repeat.set(0.42, 0.42); }
    map.colorSpace = THREE.SRGBColorSpace; return { map, nmap };
  }
  const lapis = stoneTex({ h: 224, s: 14, l: 33, spread: 8, mortar: "#191d2b", grain: 12 }, small ? 512 : 1024, 12);
  const sand = stoneTex({ h: 35, s: 28, l: 58, spread: 8, mortar: "#5a4a36", grain: 10 }, 256, 8);
  const M = {
    stone: () => new THREE.MeshStandardMaterial({ map: lapis.map, normalMap: lapis.nmap, normalScale: new THREE.Vector2(0.9, 0.9), roughness: 0.88, metalness: 0.02, emissive: 0x000000 }),
    trim: new THREE.MeshStandardMaterial({ map: sand.map, normalMap: sand.nmap, roughness: 0.8, color: 0xd8c3a0 }),
    iron: new THREE.MeshStandardMaterial({ color: 0x3a3836, metalness: 0.6, roughness: 0.45 }),
    dark: new THREE.MeshBasicMaterial({ color: 0x05070d }),
    copper: new THREE.MeshStandardMaterial({ color: 0xc8793a, metalness: 0.45, roughness: 0.38, emissive: 0x3a1c08, emissiveIntensity: 0.4 }),
    wood: new THREE.MeshStandardMaterial({ color: 0x5b3a22, roughness: 0.9 }),
  };
  const glowTex = (() => { const [c, g] = canvas2d(64, 64); const r = g.createRadialGradient(32, 32, 0, 32, 32, 32); r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.3, "rgba(255,255,255,.5)"); r.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = r; g.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); })();
  const flameTex = (() => { const [c, g] = canvas2d(64, 64); const gr = g.createRadialGradient(32, 36, 1, 32, 36, 30); gr.addColorStop(0, "rgba(255,240,200,1)"); gr.addColorStop(0.3, "rgba(255,170,80,.9)"); gr.addColorStop(1, "rgba(255,90,20,0)"); g.fillStyle = gr; g.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); })();

  const flat = (g) => (g.index ? g.toNonIndexed() : g);
  function box(w, h, d) { const g = new THREE.BoxGeometry(w, h, d), uv = g.attributes.uv, f = [[d, h], [d, h], [w, d], [w, d], [w, h], [w, h]];
    for (let k = 0; k < 6; k++) for (let v = 0; v < 4; v++) { const i = k * 4 + v; uv.setXY(i, uv.getX(i) * f[k][0], uv.getY(i) * f[k][1]); } return flat(g); }
  function cyl(rt, rb, h, seg = 28) { const g = new THREE.CylinderGeometry(rt, rb, h, seg, 1, true), uv = g.attributes.uv, circ = Math.PI * (rt + rb);
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * circ, uv.getY(i) * h); return flat(g); }
  const at = (g, x, y, z, ry = 0) => { g = flat(g); if (ry) g.rotateY(ry); g.translate(x, y, z); return g; };
  function merge(parts) {
    const n = parts.reduce((a, g) => a + g.attributes.position.count, 0), out = new THREE.BufferGeometry(), P = new Float32Array(n * 3), N = new Float32Array(n * 3), U = new Float32Array(n * 2);
    let o = 0; for (const g of parts) { P.set(g.attributes.position.array, o * 3); N.set(g.attributes.normal.array, o * 3); if (g.attributes.uv) U.set(g.attributes.uv.array, o * 2); o += g.attributes.position.count; }
    out.setAttribute("position", new THREE.BufferAttribute(P, 3)); out.setAttribute("normal", new THREE.BufferAttribute(N, 3)); out.setAttribute("uv", new THREE.BufferAttribute(U, 2)); return out;
  }
  // a pointed (two-centred) arch outline from the left springing over the apex to the right springing
  function pointed(w, y0) { const c = 0.6 * w, R = w + c, top = Math.acos(-c / R), left = [];
    for (let i = 0; i <= 20; i++) { const f = Math.PI - (Math.PI - top) * (i / 20); left.push([c + R * Math.cos(f), y0 + R * Math.sin(f)]); }
    left[20][0] = 0; return left.concat(left.slice(0, -1).reverse().map(([x, y]) => [-x, y])); }
  const meshOf = (parts, m, into) => { const me = new THREE.Mesh(merge(parts), m); me.castShadow = me.receiveShadow = m !== M.dark; into.add(me); return me; };

  // a gatehouse across the road (the road runs along x); loose: the top merlons stay separate meshes so they can fall
  function gatehouse({ T = 0.46, Wh = 0.56, Hh = 2.0, AW = 0.3, AY = 0.8, wings = true, loose = false, glow = 0x2fd6c8 } = {}) {
    const g = new THREE.Group(), st = [], tr = [], ir = [], dk = [], cu = [], archPts = pointed(AW, AY), mat = M.stone(), merlons = [];
    const face = new THREE.Shape(); face.moveTo(-Wh, 0); face.lineTo(Wh, 0); face.lineTo(Wh, Hh); face.lineTo(-Wh, Hh); face.lineTo(-Wh, 0);
    const hole = new THREE.Path(); hole.moveTo(-AW, 0); archPts.forEach(([px, py]) => hole.lineTo(px, py)); hole.lineTo(AW, 0); hole.lineTo(-AW, 0); face.holes.push(hole);
    const fg = new THREE.ExtrudeGeometry(face, { depth: T, bevelEnabled: false, curveSegments: 24 }); fg.translate(0, 0, -T / 2); fg.rotateY(Math.PI / 2); st.push(flat(fg));
    const ow = AW + 0.09, outer = pointed(ow, AY), ring = new THREE.Shape(); ring.moveTo(-ow, AY); outer.forEach(([px, py]) => ring.lineTo(px, py)); ring.lineTo(ow, AY - 0.02); ring.lineTo(AW, AY - 0.02);
    [...archPts].reverse().forEach(([px, py]) => ring.lineTo(px, py)); ring.lineTo(-ow, AY);
    const rg = new THREE.ExtrudeGeometry(ring, { depth: T + 0.06, bevelEnabled: false, curveSegments: 24 }); rg.translate(0, 0, -(T + 0.06) / 2); rg.rotateY(Math.PI / 2); tr.push(flat(rg));
    for (const sz of [-1, 1]) tr.push(at(box(T + 0.06, AY, 0.07), 0, AY / 2, sz * (AW + 0.035)));
    tr.push(at(box(T + 0.08, 0.07, Wh * 2 + 0.06), 0, Hh - 0.3, 0));
    for (let k = -3; k <= 3; k++) {
      if (loose) { const m = new THREE.Mesh(box(T + 0.04, 0.2, 0.12), mat); m.position.set(0, Hh + 0.1, k * 0.19); m.castShadow = true; g.add(m); merlons.push(m); }
      else st.push(at(box(T + 0.04, 0.2, 0.12), 0, Hh + 0.1, k * 0.19));
    }
    st.push(at(box(T + 0.1, 0.06, Wh * 2 + 0.1), 0, Hh - 0.01, 0));
    for (const sx of [-1, 1]) for (const sz of [-0.42, 0.42]) dk.push(at(box(0.02, 0.32, 0.05), sx * (T / 2 + 0.005), 1.45, sz));
    const py0 = AY + 0.05, ph = 0.31;
    for (let k = -2; k <= 2; k++) ir.push(at(box(0.035, ph, 0.03), 0, py0 + ph / 2, k * 0.11));
    for (let k = 0; k < 3; k++) ir.push(at(box(0.03, 0.03, AW * 1.9), 0, py0 + 0.05 + k * ph * 0.33, 0));
    if (wings) for (const sz of [-1, 1]) {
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
    [[st, mat], [tr, M.trim], [ir, M.iron], [dk, M.dark], [cu, M.copper]].forEach(([parts, m]) => meshOf(parts, m, g));
    const memShape = new THREE.Shape(); memShape.moveTo(-AW, 0); archPts.forEach(([px, py]) => memShape.lineTo(px, py)); memShape.lineTo(AW, 0);
    const mem = new THREE.MeshBasicMaterial({ color: glow, transparent: true, opacity: 0.06, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending });
    const memMesh = new THREE.Mesh(new THREE.ShapeGeometry(memShape, 20), mem); memMesh.rotation.y = Math.PI / 2; g.add(memMesh);
    const torch = new THREE.Sprite(new THREE.SpriteMaterial({ map: flameTex, color: 0xffb066, transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending }));
    torch.position.set(tx, ty + 0.12, tz); torch.scale.set(0.2, 0.28, 1); g.add(torch);
    const torchLight = new THREE.PointLight(0xff9a4a, 0, 3.2, 1.6); torchLight.position.set(tx - 0.1, ty + 0.12, tz); g.add(torchLight);
    return { group: g, mat, mem, torch, torchLight, merlons, apex: AY + Math.sqrt((AW + 0.6 * AW) ** 2 - (0.6 * AW) ** 2), Hh };
  }

  // Gözcü's tower: battered round tower, corbels, crenellated parapet and a copper-roofed lantern room
  function tower({ TH = 3.2, signal = 0x2fd6c8 } = {}) {
    const g = new THREE.Group(), st = [], tr = [], cu = [], dk = [];
    st.push(at(cyl(0.58, 0.7, TH, 40), 0, TH / 2, 0)); st.push(at(cyl(0.72, 0.74, 0.25, 40), 0, 0.12, 0));
    for (let k = 0; k < 20; k++) { const a = (k / 20) * Math.PI * 2; st.push(at(box(0.1, 0.16, 0.12), Math.cos(a) * 0.62, TH - 0.04, Math.sin(a) * 0.62, -a)); }
    st.push(at(cyl(0.74, 0.7, 0.14, 40), 0, TH + 0.08, 0));
    const deck = new THREE.CircleGeometry(0.74, 40); deck.rotateX(-Math.PI / 2); st.push(at(deck, 0, TH + 0.15, 0));
    for (let k = 0; k < 12; k++) { const a = (k / 12) * Math.PI * 2; st.push(at(box(0.12, 0.24, 0.18), Math.cos(a) * 0.68, TH + 0.27, Math.sin(a) * 0.68, -a)); }
    for (let k = 0; k < 3; k++) { const a = 0.9 + k * 1.9; dk.push(at(box(0.04, 0.34, 0.07), Math.cos(a) * 0.62, 0.9 + k * 0.7, Math.sin(a) * 0.62, -a)); }
    tr.push(at(cyl(0.6, 0.62, 0.06, 40), 0, 1.6, 0));
    const LY = TH + 0.45;
    for (let k = 0; k < 8; k++) { const a = (k / 8) * Math.PI * 2; cu.push(at(box(0.04, 0.46, 0.04), Math.cos(a) * 0.32, LY + 0.1, Math.sin(a) * 0.32)); }
    cu.push(at(new THREE.ConeGeometry(0.46, 0.42, 8), 0, LY + 0.55, 0)); cu.push(at(new THREE.SphereGeometry(0.05, 12, 8), 0, LY + 0.8, 0)); cu.push(at(new THREE.CylinderGeometry(0.4, 0.4, 0.04, 8), 0, LY - 0.13, 0));
    const mat = M.stone();
    [[st, mat], [tr, M.trim], [cu, M.copper], [dk, M.dark]].forEach(([parts, m]) => meshOf(parts, m, g));
    const lanternMat = new THREE.MeshBasicMaterial({ color: signal, transparent: true, opacity: 0.92 });
    const lantern = new THREE.Mesh(new THREE.CylinderGeometry(0.29, 0.29, 0.42, 8), lanternMat); lantern.position.y = LY + 0.1; g.add(lantern);
    const light = new THREE.PointLight(signal, 4, 6, 1.6); light.position.y = LY + 0.1; g.add(light);
    const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: signal, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    halo.scale.setScalar(1.6); halo.position.y = LY + 0.1; g.add(halo);
    return { group: g, mat, lantern, lanternMat, light, halo, lanternY: LY + 0.1 };
  }

  // a soft cone of light: apex at the origin, pointing down -z after lookAt; scale.z sets its length
  function beam(color = 0x2fd6c8) {
    const [c, g] = canvas2d(4, 128); const gr = g.createLinearGradient(0, 0, 0, 128); gr.addColorStop(0, "#000"); gr.addColorStop(0.15, "#fff"); gr.addColorStop(1, "#555"); g.fillStyle = gr; g.fillRect(0, 0, 4, 128);
    const geo = new THREE.ConeGeometry(0.5, 1, 40, 1, true); geo.translate(0, -0.5, 0); geo.rotateX(-Math.PI / 2);
    const mat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.3, alphaMap: new THREE.CanvasTexture(c), side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending });
    return new THREE.Mesh(geo, mat);
  }

  return { THREE, M, glowTex, flameTex, box, cyl, at, merge, gatehouse, tower, beam };
}
