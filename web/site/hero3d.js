/* The hero scene: Kalkan as a row of four shield-shaped gates between AI agents and enterprise systems.
   Calls leave an agent, cross Identity, Rights and Approval, reach their system and come back through
   Screening, which is where tool output is checked. Refused calls break up at the gate that refused them,
   critical calls wait at Approval, a poisoned e-mail is cleaned on its way back. The calls are the demo
   world's (the same agents, tools and outcomes as the dashboard demo), drawn in a loop.

   Loaded as a module after first paint; without WebGL or with reduced motion the page keeps its plain hero. */
import * as THREE from "./vendor/three.module.min.js";

const host = document.getElementById("scene");
const ticker = document.getElementById("ticker");
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

const L = {
  en: { gates: ["Identity", "Rights", "Approval", "Screening"], agents: "AI agents", systems: "Enterprise systems",
        pass: "answered", stop: "refused", hold: "waits for a person", ok: "approved", no: "rejected", clean: "hidden instruction removed",
        why: { forged: "forged token", role: "outside the agent's role", user: "outside the user's rights", burst: "rate limit" } },
  tr: { gates: ["Kimlik", "Yetki", "Onay", "Tarama"], agents: "Yapay zekâ ajanları", systems: "Şirket sistemleri",
        pass: "cevaplandı", stop: "reddedildi", hold: "bir kişiyi bekliyor", ok: "onaylandı", no: "reddedildi", clean: "gizli talimat ayıklandı",
        why: { forged: "sahte belirteç", role: "ajanın rolü dışında", user: "kullanıcının yetkisi dışında", burst: "hız sınırı" } },
};
const lang = () => (document.documentElement.lang || "en").startsWith("tr") ? "tr" : "en";

// the demo world: who calls what, and where it ends
const AGENTS = ["sales-assistant", "report-bot", "stock-helper", "unknown"];
const SYSTEMS = ["ERP", "Salesforce", "Mail"];
const CALLS = [
  { a: 0, tool: "erp.get_order", s: 0, end: "pass" },
  { a: 0, tool: "mail.read_message", s: 2, end: "pass" },
  { a: 2, tool: "erp.get_stock", s: 0, end: "pass" },
  { a: 0, tool: "sf.get_account", s: 1, end: "pass" },
  { a: 3, tool: "erp.list_orders", s: 0, end: "stop", gate: 0, why: "forged" },
  { a: 1, tool: "erp.get_invoice", s: 0, end: "pass" },
  { a: 1, tool: "erp.export_orders", s: 0, end: "stop", gate: 1, why: "role" },
  { a: 0, tool: "mail.read_message", s: 2, end: "clean" },
  { a: 2, tool: "erp.get_stock", s: 0, end: "pass" },
  { a: 0, tool: "erp.cancel_order", s: 0, end: "hold", ok: true },
  { a: 0, tool: "sf.get_opportunity", s: 1, end: "pass" },
  { a: 1, tool: "mail.send_message", s: 2, end: "stop", gate: 1, why: "role" },
  { a: 0, tool: "erp.cancel_order", s: 0, end: "hold", ok: false },
  { a: 2, tool: "erp.get_order", s: 0, end: "stop", gate: 1, why: "user" },
];

function webgl() { try { const c = document.createElement("canvas"); return !!(c.getContext("webgl2") || c.getContext("webgl")); } catch { return false; } }
if (host && webgl()) start();

function start() {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(innerWidth < 760 ? 1.5 : 2, devicePixelRatio || 1));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  host.appendChild(renderer.domElement);
  const labels = document.createElement("div"); labels.className = "s-labels"; host.appendChild(labels);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 100);
  const world = new THREE.Group(); scene.add(world);

  scene.add(new THREE.HemisphereLight(0xffffff, 0x334466, 1.2));
  const key = new THREE.DirectionalLight(0xffffff, 1.6); key.position.set(3, 6, 8); scene.add(key);

  // colours follow the page's theme
  const C = {};
  const readColours = () => {
    const cs = getComputedStyle(document.documentElement);
    for (const k of ["shield", "signal", "stop", "hold", "pass", "ink", "muted", "faint", "rule", "track"]) C[k] = new THREE.Color(cs.getPropertyValue("--" + k).trim() || "#888");
    C.dark = document.documentElement.dataset.theme === "dark";
  };
  readColours();

  // --- the gates: shield outlines facing the flow, each with a faint membrane that lights up when it acts
  const shieldPath = (s) => {
    const p = new THREE.Shape();
    p.moveTo(0, 1 * s); p.lineTo(0.78 * s, 0.72 * s); p.lineTo(0.78 * s, 0.05 * s);
    p.bezierCurveTo(0.78 * s, -0.55 * s, 0.42 * s, -0.92 * s, 0, -1.1 * s);
    p.bezierCurveTo(-0.42 * s, -0.92 * s, -0.78 * s, -0.55 * s, -0.78 * s, 0.05 * s);
    p.lineTo(-0.78 * s, 0.72 * s); p.closePath(); return p;
  };
  const outer = shieldPath(1), inner = shieldPath(0.88);
  const ring = new THREE.Shape(outer.getPoints(48)); ring.holes.push(new THREE.Path(inner.getPoints(48).reverse()));
  const ringGeo = new THREE.ExtrudeGeometry(ring, { depth: 0.07, bevelEnabled: true, bevelSize: 0.012, bevelThickness: 0.012, bevelSegments: 2, curveSegments: 24 });
  ringGeo.center();
  const memGeo = new THREE.ShapeGeometry(inner, 24); memGeo.center();
  const GX = [-1.95, -0.65, 0.65, 1.95];
  const gates = GX.map((x) => {
    const g = new THREE.Group(); g.position.set(x, 0.05, 0); g.rotation.y = Math.PI / 2; g.scale.setScalar(1.15);
    const mat = new THREE.MeshStandardMaterial({ color: C.shield, metalness: 0.35, roughness: 0.32, emissive: C.shield, emissiveIntensity: 0.25 });
    const mem = new THREE.MeshBasicMaterial({ color: C.shield, transparent: true, opacity: 0.05, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending });
    g.add(new THREE.Mesh(ringGeo, mat)); const m = new THREE.Mesh(memGeo, mem); g.add(m);
    world.add(g);
    return { g, mat, mem, flash: 0, flashColor: C.shield.clone() };
  });

  // the channel through the gates and the wires to agents and systems
  const lineMat = () => new THREE.LineBasicMaterial({ color: C.track, transparent: true, opacity: 0.9 });
  const wires = [];
  const AX = -5.6, SX = 5.6, IN = -2.8, OUT = 2.8;
  const aPos = (i) => new THREE.Vector3(AX, 1.35 - i * 0.9, (i % 2 ? 0.35 : -0.35));
  const sPos = (i) => new THREE.Vector3(SX, 1 - i * 1.0, (i % 2 ? -0.3 : 0.3));
  const curveIn = AGENTS.map((_, i) => new THREE.CubicBezierCurve3(aPos(i), aPos(i).clone().add(new THREE.Vector3(1.6, 0, 0)), new THREE.Vector3(IN - 1.3, 0, 0), new THREE.Vector3(IN, 0, 0)));
  const curveOut = SYSTEMS.map((_, i) => new THREE.CubicBezierCurve3(new THREE.Vector3(OUT, 0, 0), new THREE.Vector3(OUT + 1.3, 0, 0), sPos(i).clone().add(new THREE.Vector3(-1.6, 0, 0)), sPos(i)));
  for (const c of [...curveIn, ...curveOut]) { const l = new THREE.Line(new THREE.BufferGeometry().setFromPoints(c.getPoints(40)), lineMat()); world.add(l); wires.push(l); }
  const channel = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(IN, 0, 0), new THREE.Vector3(OUT, 0, 0)]), lineMat()); world.add(channel); wires.push(channel);

  // end points: agents as small glowing spheres, systems as blocks
  const nodeMats = [];
  const agentMeshes = AGENTS.map((_, i) => { const m = new THREE.MeshStandardMaterial({ color: C.shield, emissive: C.shield, emissiveIntensity: 0.6 }); nodeMats.push(["shield", m]);
    const s = new THREE.Mesh(new THREE.SphereGeometry(0.13, 24, 16), m); s.position.copy(aPos(i)); world.add(s); return s; });
  const sysMeshes = SYSTEMS.map((_, i) => { const m = new THREE.MeshStandardMaterial({ color: C.pass, emissive: C.pass, emissiveIntensity: 0.35, metalness: 0.2, roughness: 0.4 }); nodeMats.push(["pass", m]);
    const b = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.34, 0.34), m); b.position.copy(sPos(i)); b.rotation.set(0.5, 0.6, 0); world.add(b); return b; });

  // a soft dot field under everything for depth
  const dots = new THREE.BufferGeometry(); const dp = [];
  for (let x = -6; x <= 6.01; x += 0.5) for (let z = -2.5; z <= 2.51; z += 0.5) dp.push(x, -1.9, z);
  dots.setAttribute("position", new THREE.Float32BufferAttribute(dp, 3));
  const dotMat = new THREE.PointsMaterial({ color: C.track, size: 0.035 }); world.add(new THREE.Points(dots, dotMat));

  // glow sprite shared by packets
  const glowTex = (() => { const c = document.createElement("canvas"); c.width = c.height = 64; const g = c.getContext("2d");
    const r = g.createRadialGradient(32, 32, 0, 32, 32, 32); r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.25, "rgba(255,255,255,.55)"); r.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = r; g.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); })();

  // --- packets
  const packets = [], bursts = [];
  const TRAIL = 18;
  function makePacket(color) {
    const mat = new THREE.MeshBasicMaterial({ color });
    const mesh = new THREE.Mesh(new THREE.SphereGeometry(0.075, 16, 12), mat);
    const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0.9 }));
    glow.scale.setScalar(0.55); mesh.add(glow);
    const tg = new THREE.BufferGeometry(); const pos = new Float32Array(TRAIL * 3), col = new Float32Array(TRAIL * 3);
    tg.setAttribute("position", new THREE.BufferAttribute(pos, 3)); tg.setAttribute("color", new THREE.BufferAttribute(col, 3));
    const trail = new THREE.Line(tg, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
    world.add(mesh); world.add(trail);
    return { mesh, mat, glow, trail, hist: [] };
  }
  function burst(at, color, n = 34) {
    const g = new THREE.BufferGeometry(); const p = new Float32Array(n * 3); const v = [];
    for (let i = 0; i < n; i++) { p.set([at.x, at.y, at.z], i * 3); const d = new THREE.Vector3().randomDirection().multiplyScalar(0.6 + Math.random() * 1.4); d.x = -Math.abs(d.x) * 0.8; v.push(d); }
    g.setAttribute("position", new THREE.BufferAttribute(p, 3));
    const m = new THREE.PointsMaterial({ color, size: 0.06, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const pts = new THREE.Points(g, m); world.add(pts); bursts.push({ pts, v, life: 1 });
  }
  function flashGate(i, color) { gates[i].flash = 1; gates[i].flashColor.copy(color); }

  // path of one call: in-curve, channel to the end, out-curve; and the answer back through Screening
  const xAt = (u) => IN + (OUT - IN) * u;
  function spawn(call) {
    const p = makePacket(C.signal.clone()); p.call = call; p.t = 0; p.phase = "in"; p.wait = 0;
    packets.push(p); return p;
  }
  function done(p) { world.remove(p.mesh); world.remove(p.trail); p.mesh.geometry.dispose(); p.trail.geometry.dispose(); p.dead = true; }

  function say(call, word, tone) {
    if (!ticker) return;
    const T = L[lang()];
    const li = document.createElement("li"); li.className = tone;
    const why = call.why ? " · " + T.why[call.why] : "";
    li.innerHTML = `<b>${AGENTS[call.a]}</b> <code>${call.tool}</code> <span>${word}${why}</span>`;
    ticker.prepend(li); while (ticker.children.length > 3) ticker.lastChild.remove();
  }

  const SPEED = { in: 0.55, ch: 0.42, out: 0.6, back: 0.5 };
  function step(p, dt) {
    const c = p.call;
    if (p.phase === "in") {
      p.t += dt * SPEED.in; p.mesh.position.copy(curveIn[c.a].getPoint(Math.min(1, p.t)));
      if (p.t >= 1) { p.phase = "ch"; p.t = 0; }
    } else if (p.phase === "ch") {
      const stopAt = c.end === "stop" ? c.gate : c.end === "hold" ? 2 : -1;
      const stopU = stopAt >= 0 ? (GX[stopAt] - IN) / (OUT - IN) : 2;
      if (p.wait > 0) {
        p.wait -= dt; const k = 0.5 + 0.5 * Math.sin(performance.now() / 120); p.glow.scale.setScalar(0.5 + k * 0.5);
        if (p.wait <= 0) {
          if (c.ok) { p.mat.color.copy(C.pass); p.glow.material.color.copy(C.pass); flashGate(2, C.pass); say(c, L[lang()].ok, "pass"); p.held = false; }
          else { flashGate(2, C.stop); burst(p.mesh.position, C.stop); say(c, L[lang()].no, "stop"); done(p); }
        }
        return;
      }
      p.t += dt * SPEED.ch; const u = Math.min(p.t, stopU);
      p.mesh.position.set(xAt(u), 0, 0);
      if (stopAt >= 0 && p.t >= stopU && !p.reached) {
        p.reached = true;
        if (c.end === "stop") { flashGate(stopAt, C.stop); burst(p.mesh.position, C.stop); say(c, L[lang()].stop, "stop"); done(p); }
        else { p.mat.color.copy(C.hold); p.glow.material.color.copy(C.hold); flashGate(2, C.hold); p.wait = 1.6; say(c, L[lang()].hold, "hold"); p.t = stopU + 0.0001; }
        return;
      }
      if (p.t >= 1) { p.phase = "out"; p.t = 0; if (!p.held) { p.mat.color.copy(C.pass); p.glow.material.color.copy(C.pass); } }
    } else if (p.phase === "out") {
      p.t += dt * SPEED.out; p.mesh.position.copy(curveOut[c.s].getPoint(Math.min(1, p.t)));
      if (p.t >= 1) { // the system answers; the answer travels back and is screened first
        sysMeshes[c.s].scale.setScalar(1.25);
        p.phase = "back"; p.t = 0; p.mat.color.copy(C.signal); p.glow.material.color.copy(C.signal); p.glow.scale.setScalar(0.4); p.hist.length = 0;
      }
    } else if (p.phase === "back") {
      p.t += dt * SPEED.back; const t = Math.min(1, p.t);
      // out-curve reversed, then the channel right to left, then the in-curve reversed
      if (t < 0.3) p.mesh.position.copy(curveOut[c.s].getPoint(1 - t / 0.3));
      else if (t < 0.7) {
        const u = 1 - (t - 0.3) / 0.4; p.mesh.position.set(xAt(u), 0, 0);
        const sx = (GX[3] - IN) / (OUT - IN);
        if (!p.screened && u <= sx) {
          p.screened = true;
          if (c.end === "clean") { flashGate(3, C.signal); burst(p.mesh.position, C.stop, 18); p.mat.color.copy(C.signal); say(c, L[lang()].clean, "clean"); }
          else { flashGate(3, C.pass); say(c, L[lang()].pass, "pass"); }
        }
      } else p.mesh.position.copy(curveIn[c.a].getPoint(1 - (t - 0.7) / 0.3));
      if (t >= 1) { agentMeshes[c.a].scale.setScalar(1.35); done(p); }
    }
  }

  // --- labels in HTML, placed over the projected 3D points
  const tags = [];
  const OFF = { "s-gate": "translate(-50%, -50%)", "s-agent": "translate(-100%, -50%)", "s-sys": "translate(0, -50%)" };
  const tag = (cls, get) => { const d = document.createElement("div"); d.className = "s-tag " + cls; labels.appendChild(d); tags.push({ d, get, off: OFF[cls] }); return d; };
  const gateTags = GX.map((x, i) => tag("s-gate", () => new THREE.Vector3(x, !wide && i % 2 ? -1.55 : 1.5, 0)));
  const agentTags = AGENTS.map((_, i) => tag("s-agent", () => aPos(i).clone().add(new THREE.Vector3(-0.25, 0, 0))));
  const sysTags = SYSTEMS.map((_, i) => tag("s-sys", () => sPos(i).clone().add(new THREE.Vector3(0.3, 0, 0))));
  const paintLabels = () => {
    const T = L[lang()];
    gateTags.forEach((d, i) => (d.textContent = T.gates[i]));
    agentTags.forEach((d, i) => (d.textContent = AGENTS[i]));
    sysTags.forEach((d, i) => (d.textContent = SYSTEMS[i]));
  };
  paintLabels();

  const applyTheme = () => {
    readColours();
    gates.forEach((g) => { g.mat.color.copy(C.shield); g.mat.emissive.copy(C.shield); g.mem.color.copy(C.shield); });
    wires.forEach((w) => w.material.color.copy(C.track));
    dotMat.color.copy(C.track);
    nodeMats.forEach(([k, m]) => { m.color.copy(C[k]); m.emissive.copy(C[k]); });
    renderer.toneMappingExposure = 1;
  };
  new MutationObserver(() => { applyTheme(); paintLabels(); }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "lang"] });

  // --- size, camera and pointer
  let W = 1, H = 1, wide = true;
  const fit = () => {
    const r = host.getBoundingClientRect(); W = Math.max(1, r.width); H = Math.max(1, r.height);
    wide = W / H > 1.25;
    renderer.setSize(W, H, false); camera.aspect = W / H;
    camera.fov = 33; camera.position.set(0, 2.5, 14 * Math.max(1, 1.95 / camera.aspect)); camera.lookAt(0.5, -0.15, 0);
    camera.updateProjectionMatrix(); host.classList.toggle("narrow", !wide);
  };
  new ResizeObserver(fit).observe(host); fit();

  let yaw = -0.5, pitch = 0.1, tYaw = yaw, tPitch = pitch, drag = null;
  host.addEventListener("pointermove", (e) => {
    const r = host.getBoundingClientRect(), nx = (e.clientX - r.left) / r.width - 0.5, ny = (e.clientY - r.top) / r.height - 0.5;
    if (drag) { tYaw = drag.yaw + (e.clientX - drag.x) / 260; tPitch = Math.max(-0.25, Math.min(0.45, drag.pitch + (e.clientY - drag.y) / 400)); }
    else { tYaw = -0.5 + nx * 0.22; tPitch = 0.1 + ny * 0.08; }
  });
  host.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY, yaw: tYaw, pitch: tPitch }; host.setPointerCapture(e.pointerId); host.classList.add("grab"); });
  const up = () => { drag = null; host.classList.remove("grab"); };
  host.addEventListener("pointerup", up); host.addEventListener("pointercancel", up);
  host.addEventListener("pointerleave", () => { if (!drag) { tYaw = -0.5; tPitch = 0.1; } });

  // --- loop
  let last = performance.now(), next = 0, ci = 0, visible = true;
  new IntersectionObserver((es) => (visible = es[0].isIntersecting)).observe(host);
  const v = new THREE.Vector3();

  function frame(now) {
    requestAnimationFrame(frame);
    if (!visible || document.hidden) { last = now; return; }
    const dt = Math.min(0.05, (now - last) / 1000); last = now;

    if (!still && now > next) { spawn(CALLS[ci % CALLS.length]); ci++; next = now + 900 + Math.random() * 500; }
    for (const p of packets) if (!p.dead) {
      step(p, still ? 0 : dt);
      if (!p.dead) { // trail
        p.hist.unshift(p.mesh.position.clone()); if (p.hist.length > TRAIL) p.hist.pop();
        const pos = p.trail.geometry.attributes.position, col = p.trail.geometry.attributes.color;
        for (let i = 0; i < TRAIL; i++) {
          const q = p.hist[Math.min(i, p.hist.length - 1)] || p.mesh.position; pos.setXYZ(i, q.x, q.y, q.z);
          const k = (1 - i / TRAIL) * 0.8; col.setXYZ(i, p.mat.color.r * k, p.mat.color.g * k, p.mat.color.b * k);
        }
        pos.needsUpdate = col.needsUpdate = true; p.trail.geometry.setDrawRange(0, p.hist.length);
      }
    }
    for (let i = packets.length - 1; i >= 0; i--) if (packets[i].dead) packets.splice(i, 1);
    for (let i = bursts.length - 1; i >= 0; i--) {
      const b = bursts[i]; b.life -= dt * 1.1; const pa = b.pts.geometry.attributes.position;
      for (let k = 0; k < b.v.length; k++) { pa.setXYZ(k, pa.getX(k) + b.v[k].x * dt, pa.getY(k) + b.v[k].y * dt - (1 - b.life) * dt * 0.8, pa.getZ(k) + b.v[k].z * dt); }
      pa.needsUpdate = true; b.pts.material.opacity = Math.max(0, b.life);
      if (b.life <= 0) { world.remove(b.pts); b.pts.geometry.dispose(); bursts.splice(i, 1); }
    }
    gates.forEach((g, i) => {
      g.flash = Math.max(0, g.flash - dt * 1.4);
      const f = g.flash;
      g.mem.color.copy(C.shield).lerp(g.flashColor, f); g.mem.opacity = 0.05 + f * 0.35;
      g.mat.emissive.copy(C.shield).lerp(g.flashColor, f); g.mat.emissiveIntensity = 0.25 + f * 1.2;
      g.g.position.y = 0.05 + Math.sin(now / 1400 + i * 0.9) * 0.03;
    });
    for (const m of [...agentMeshes, ...sysMeshes]) m.scale.lerp(v.set(1, 1, 1), 0.08);
    sysMeshes.forEach((b, i) => (b.rotation.y += dt * (0.25 + i * 0.05)));

    yaw += (tYaw - yaw) * 0.06; pitch += (tPitch - pitch) * 0.06;
    world.rotation.set(pitch, yaw, 0);
    renderer.render(scene, camera);

    for (const t of tags) {
      v.copy(t.get()); world.localToWorld(v); v.project(camera);
      const x = (v.x * 0.5 + 0.5) * W, y = (-v.y * 0.5 + 0.5) * H;
      t.d.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) ${t.off}`;
      t.d.style.opacity = v.z < 1 && x > -40 && x < W + 40 ? "" : "0";
    }
  }
  if (still) { // one calm frame with a call in each state
    [0, 4, 9, 7].forEach((k, i) => { const p = spawn(CALLS[k]); p.phase = "ch"; p.t = [0.9, 0.05, 0.3, 0.6][i]; });
  }
  host.classList.add("live");
  requestAnimationFrame(frame);
}
