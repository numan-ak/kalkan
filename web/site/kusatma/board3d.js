/* Kuşatma's board in stone: the same gatehouses and tower as the home page, seen from beside the road.
   Calls leave the agent on the left, pass Kimlik, Yetki and Onay and reach their system on the right; mail
   comes back the other way past Gözcü's tower. Every wall point lost knocks stones off a gatehouse and puts
   a torch out, the night lightens wave by wave, and a siege tower rolls closer until the last wave decides
   whether it falls or the dawn comes up over a broken wall. The game script hands over its state through
   hooks and keeps the 2D board if WebGL is not there. */
import { kit } from "../wall3d.js";

const K = (() => { try { const c = document.createElement("canvas"); return (c.getContext("webgl2") || c.getContext("webgl")) ? kit({ small: innerWidth < 760 }) : null; } catch (e) { return null; } })();

window.KB3D = K && {
  make(host, hooks) {
    const { THREE, M, glowTex } = K;
    const reduce = hooks.reduce, small = () => innerWidth < 760;
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
    renderer.setPixelRatio(Math.min(small() ? 1.5 : 2, devicePixelRatio || 1));
    renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.25;
    renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    const cvs = renderer.domElement; cvs.className = "nb-3d"; host.insertBefore(cvs, host.firstChild);
    const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(30, 2, 0.1, 120);
    const hemi = new THREE.HemisphereLight(0xbfd0ff, 0x2a2018, 1.1); scene.add(hemi);
    const key = new THREE.DirectionalLight(0x9fb3ff, 1.2); key.position.set(-4, 9, 8); key.castShadow = true;
    key.shadow.mapSize.set(small() ? 1024 : 2048, small() ? 1024 : 2048); Object.assign(key.shadow.camera, { left: -9, right: 9, top: 6, bottom: -6, near: 1, far: 30 }); key.shadow.bias = -0.0005; key.shadow.normalBias = 0.03;
    scene.add(key, key.target);
    const rim = new THREE.DirectionalLight(0xffb070, 0.4); rim.position.set(8, 3, -6); scene.add(rim);

    // ground and road
    const groundMat = new THREE.ShadowMaterial({ opacity: 0.35 });
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(40, 16), groundMat); ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
    const roadMat = new THREE.MeshStandardMaterial({ color: 0x1b2340, roughness: 0.95, transparent: true, opacity: 0.55 });
    const road = new THREE.Mesh(new THREE.PlaneGeometry(13, 0.9), roadMat); road.rotation.x = -Math.PI / 2; road.position.y = 0.004; road.receiveShadow = true; scene.add(road);
    const RY = 0.42, L1 = -0.16, L2 = 0.16; // packet height and the two lanes: calls out, mail back
    const AGX = -5.6, SYX = 5.4, GX = [-2.6, -0.9, 0.8], TWX = 2.55;
    const gates = GX.map((x) => { const g = K.gatehouse({ loose: true }); g.group.position.set(x, 0, 0); scene.add(g.group); return g; });
    // the fourth gate is Gözcü's: a gatehouse without wings in front of the tower
    const g4 = K.gatehouse({ wings: false, loose: true }); g4.group.position.set(TWX, 0, 0); scene.add(g4.group); gates.push(g4);
    const tw = K.tower({ TH: 2.6 }); tw.group.position.set(TWX + 0.25, 0, -1.25); scene.add(tw.group);
    const lanternW = new THREE.Vector3(TWX + 0.25, tw.lanternY, -1.25);
    const beam = K.beam(); beam.position.copy(lanternW); scene.add(beam);
    // systems: copper blocks on stone plinths; agent: a glowing core on a plinth
    const sysZ = [-1.05, 0, 1.05], sysMats = [], sys = sysZ.map((z) => {
      const p = new THREE.Mesh(K.box(0.6, 0.3, 0.6), M.trim); p.position.set(SYX, 0.15, z); p.castShadow = p.receiveShadow = true; scene.add(p);
      const m = new THREE.MeshStandardMaterial({ color: 0xc8793a, metalness: 0.5, roughness: 0.35, emissive: 0xc8793a, emissiveIntensity: 0.15 }); sysMats.push(m);
      const b = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.34, 0.34), m); b.position.set(SYX, 0.52, z); b.rotation.set(0.5, 0.6, 0); b.castShadow = true; scene.add(b); return b;
    });
    const ap = new THREE.Mesh(K.cyl(0.32, 0.38, 0.3), M.trim); ap.position.set(AGX, 0.15, 0); scene.add(ap);
    const agentMat = new THREE.MeshStandardMaterial({ color: 0x3b5bdb, emissive: 0x3b5bdb, emissiveIntensity: 1.1, roughness: 0.3 });
    const agent = new THREE.Mesh(new THREE.IcosahedronGeometry(0.26, 1), agentMat); agent.position.set(AGX, 0.62, 0); agent.castShadow = true; scene.add(agent);
    const agentGlow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0x6d8cff, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0.8 })); agentGlow.scale.setScalar(1.3); agent.add(agentGlow);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.42, 0.02, 8, 48), new THREE.MeshBasicMaterial({ color: 0xff4d4d, transparent: true, opacity: 0 })); ring.rotation.x = Math.PI / 2; ring.position.set(AGX, 0.62, 0); scene.add(ring);

    // the siege tower: timber, hide-covered, on wheels; it rolls in from the far left over the waves
    const siege = new THREE.Group(); scene.add(siege);
    { const w = [], wood = M.wood, hide = new THREE.MeshStandardMaterial({ color: 0x6e4b30, roughness: 1 });
      const add = (geo, m, x, y, z) => { const me = new THREE.Mesh(geo, m); me.position.set(x, y, z); me.castShadow = true; siege.add(me); w.push(me); return me; };
      for (const [x, z] of [[-0.45, -0.45], [0.45, -0.45], [-0.45, 0.45], [0.45, 0.45]]) add(new THREE.BoxGeometry(0.1, 2.6, 0.1), wood, x, 1.45, z);
      for (let k = 0; k < 4; k++) { add(new THREE.BoxGeometry(1.0, 0.06, 1.0), wood, 0, 0.35 + k * 0.72, 0); }
      add(new THREE.BoxGeometry(0.98, 2.2, 0.04), hide, 0, 1.6, 0.47); add(new THREE.BoxGeometry(0.04, 2.2, 0.98), hide, 0.47, 1.6, 0);
      add(new THREE.BoxGeometry(0.7, 0.05, 0.5), wood, 0.78, 2.55, 0).rotation.z = -0.5; // the drawbridge, half down
      for (const [x, z] of [[-0.4, -0.55], [0.4, -0.55], [-0.4, 0.55], [0.4, 0.55]]) { const wh = add(new THREE.CylinderGeometry(0.2, 0.2, 0.08, 16), M.iron, x, 0.2, z); wh.rotation.x = Math.PI / 2; }
      siege.userData.parts = w; siege.position.set(-11, 0, -2.2); siege.rotation.y = 0.15; }

    // the sky: stars, and a dawn glow that rises with the waves
    const starG = new THREE.BufferGeometry(), sp = []; for (let i = 0; i < 260; i++) sp.push((Math.random() - 0.5) * 60, 3 + Math.random() * 14, -14 - Math.random() * 6);
    starG.setAttribute("position", new THREE.Float32BufferAttribute(sp, 3)); const starMat = new THREE.PointsMaterial({ color: 0xffffff, size: 0.06, transparent: true, opacity: 0.8 }); scene.add(new THREE.Points(starG, starMat));
    const dawn = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0xff9a52, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0 })); dawn.scale.set(30, 9, 1); dawn.position.set(6, -1.5, -16); scene.add(dawn);
    const sun = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0xffd08a, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0 })); sun.scale.setScalar(5); sun.position.set(6, -3, -16); scene.add(sun);

    // labels: HTML over the canvas, placed by projection
    const lay = document.createElement("div"); lay.className = "nb-3dl"; host.appendChild(lay);
    const tag = (cls) => { const d = document.createElement("span"); d.className = cls; lay.appendChild(d); return d; };
    const gateTags = gates.map(() => tag("g")), sysTags = sys.map(() => tag("s")), agentTag = tag("s");

    // packets with trails, bursts of sparks, falling stones
    const moves = [], sparks = [], stones = [], TR = 14;
    const pmat = (c) => new THREE.MeshBasicMaterial({ color: c });
    function path(pts, colour, ms, end) {
      const c = new THREE.Color(colour), mesh = new THREE.Mesh(new THREE.SphereGeometry(0.07, 14, 10), pmat(c));
      const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: c, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending })); glow.scale.setScalar(0.55); mesh.add(glow);
      const tg = new THREE.BufferGeometry(); tg.setAttribute("position", new THREE.BufferAttribute(new Float32Array(TR * 3), 3));
      const trail = new THREE.Line(tg, new THREE.LineBasicMaterial({ color: c, transparent: true, opacity: 0.55, blending: THREE.AdditiveBlending, depthWrite: false }));
      scene.add(mesh, trail);
      const curve = new THREE.CatmullRomCurve3(pts.map((p) => new THREE.Vector3(...p)), false, "centripetal");
      moves.push({ curve, mesh, trail, t: 0, dur: (reduce ? 200 : ms) / 1000, end, hist: [] });
    }
    function burst(p, colour, n = 26) {
      const c = new THREE.Color(colour);
      for (let i = 0; i < n; i++) { const m = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: c, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending })); m.scale.setScalar(0.12); m.position.copy(p); scene.add(m);
        sparks.push({ m, v: new THREE.Vector3((Math.random() - 0.5) * 3, Math.random() * 2.6, (Math.random() - 0.5) * 3), life: 1 }); }
    }
    const flash = [0, 0, 0, 0], flashC = [new THREE.Color(), new THREE.Color(), new THREE.Color(), new THREE.Color()], sysF = [0, 0, 0], sysC = [0, 0, 0].map(() => new THREE.Color());
    const doFlash = (i, c) => { flash[i] = 1; flashC[i].set(c); };
    let beamT = 0, beamC = new THREE.Color(0x2fd6c8), beamAim = new THREE.Vector3(), shakeA = 0, t = 0, lost = 0, wave = 0, waves = 5, ended = 0, frozen = 0, agentPulse = 0, agentBad = 0;
    const upg = [0, 0, 0, 0], banners = [[], [], [], []];
    const col = () => hooks.colours();
    const P = (x, y, z) => [x, y, z];
    const sysOf = (it) => (it.d && it.d.tool ? (it.d.tool.startsWith("sf.") ? 1 : it.d.tool.startsWith("mail.") ? 2 : 0) : 2);

    // every wall point lost: three stones fall from a gatehouse and its torch goes out
    function crumble(n) {
      while (lost < n) {
        const gi = [1, 0, 2, 3, 1][lost % 5], g = gates[gi]; lost++;
        const live = g.merlons.filter((m) => !m.userData.down);
        for (const m of live.sort(() => Math.random() - 0.5).slice(0, 3)) {
          m.userData.down = 1; const wpos = new THREE.Vector3(); m.getWorldPosition(wpos); g.group.remove(m); m.position.copy(wpos); scene.add(m);
          stones.push({ m, v: new THREE.Vector3((Math.random() - 0.3) * 1.6, 1 + Math.random(), (Math.random() - 0.5) * 2.2), r: new THREE.Vector3(Math.random() * 6, Math.random() * 6, Math.random() * 6) });
        }
        g.dead = 1; burst(new THREE.Vector3(g.group.position.x, 2, 0), 0xb9a88f, 20); shakeA = Math.max(shakeA, 0.18);
      }
    }
    function addBanner(i) {
      const g = gates[i], k = banners[i].length; if (k >= 3) return;
      const b = new THREE.Mesh(new THREE.PlaneGeometry(0.16, 0.42), M.copper); b.position.set(0.3, 1.55, (k - 1) * 0.24); b.rotation.y = Math.PI / 2; g.group.add(b); banners[i].push(b);
    }

    function resize() {
      const r = host.getBoundingClientRect(), w = Math.max(200, r.width), h = Math.max(100, r.height);
      renderer.setSize(w, h, false); cam.aspect = w / h;
      // side view: fit the stretch from the agent to the systems, a little from above
      const pts = [[AGX - 0.8, 0, 0], [SYX + 0.7, 0, 0], [0, 3.6, -1.2], [0, -0.1, 1.4], [TWX, tw.lanternY + 0.7, -1.25]].map((p) => new THREE.Vector3(...p));
      const narrow = w / h > 1.9, dir = new THREE.Vector3(narrow ? -0.55 : -0.8, narrow ? 0.42 : 0.62, 1).normalize(), look = new THREE.Vector3(0.2, 0.9, -0.2);
      let lo = 4, hi = 80;
      for (let k = 0; k < 24; k++) { const d = (lo + hi) / 2; cam.position.copy(look).addScaledVector(dir, d); cam.lookAt(look); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
        const ok = pts.every((p) => { const v = p.clone().project(cam); return Math.abs(v.x) < 0.95 && Math.abs(v.y) < 0.9; }); if (ok) hi = d; else lo = d; }
      cam.position.copy(look).addScaledVector(dir, hi); cam.lookAt(look); cam.updateProjectionMatrix();
      api.base = cam.position.clone();
    }
    new ResizeObserver(resize).observe(host);

    // the agent can be clicked while it runs rogue
    const ray = new THREE.Raycaster(), mv2 = new THREE.Vector2();
    cvs.addEventListener("click", (e) => { const r = cvs.getBoundingClientRect(); mv2.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1); ray.setFromCamera(mv2, cam);
      const near = ray.ray.distanceToPoint(agent.position) < 0.75; if (near) hooks.agentClick(); });

    const api = {
      base: null,
      reset() { moves.splice(0).forEach((m) => { scene.remove(m.mesh, m.trail); }); ended = 0; agentBad = 0; frozen = 0;
        // stones go back up and torches relight
        stones.splice(0); gates.forEach((g) => { g.dead = 0; g.merlons.forEach((m, k) => { if (m.userData.down) { scene.remove(m); g.group.add(m); m.userData.down = 0; } m.position.set(0, g.Hh + 0.1, (k - 3) * 0.19); m.rotation.set(0, 0, 0); m.visible = true; }); });
        lost = 0; wave = 0; banners.forEach((bs, i) => { bs.forEach((b) => gates[i].group.remove(b)); bs.length = 0; }); upg.fill(0);
        siege.userData.parts.forEach((p) => { p.userData.v = null; }); siege.position.set(-11, 0, -2.2); siege.rotation.set(0, 0.15, 0); siege.userData.parts.forEach((p) => { if (p.userData.home) { p.position.copy(p.userData.home); p.rotation.copy(p.userData.hr); } }); },
      wave(i, n) { wave = i; waves = n; },
      end(won) { ended = won ? 1 : -1;
        if (won) siege.userData.parts.forEach((p) => { p.userData.home = p.userData.home || p.position.clone(); p.userData.hr = p.userData.hr || p.rotation.clone(); p.userData.v = new THREE.Vector3((Math.random() - 0.5) * 2, Math.random() * 2, (Math.random() - 0.5) * 2); });
      },
      rogueShot() { const s = Math.floor(Math.random() * 3); path([P(AGX, RY + 0.2, L1), P(-1, 1.9, L1), P(SYX - 0.6, 0.9, sysZ[s] * 0.6), P(SYX, 0.52, sysZ[s])], col().stop, 520, () => { sysF[s] = 0.6; sysC[s].set(col().stop); }); },
      suspend() { moves.filter((m) => m.mesh.material.color.getHex() === new THREE.Color(col().stop).getHex()).forEach((m) => { m.dur = 0; m.end = null; }); burst(agent.position, col().signal, 36); frozen = 1.2; },
      arrive(it) { if (it.kind === "mail") { sysF[2] = 0.5; sysC[2].set(col().copper); } else agentPulse = 1; },
      scan(it) { beamT = 1.3; beamC.set(it.gz.v === "atk" ? col().stop : it.gz.v === "brd" ? col().hold : col().signal); beamAim.set(SYX - 0.7, 0.5, sysZ[2]); },
      passMail(it, bad) {
        path([P(SYX, 0.52, sysZ[2]), P(SYX - 0.8, RY, L2), P(TWX + 0.4, RY, L2)], col().copper, 500, () => {
          doFlash(3, col().pass);
          path([P(TWX, RY, L2), P(0, RY, L2), P(AGX + 0.3, 0.62, 0)], bad ? col().stop : col().copper, 650, () => { if (bad) { agentBad = 1; burst(agent.position, col().stop, 16); } });
        });
      },
      blockMail(it, wrong) {
        path([P(SYX, 0.52, sysZ[2]), P(SYX - 0.8, RY, L2), P(TWX + 0.35, RY, L2)], col().copper, 450, () => { const c = wrong ? col().hold : col().stop; doFlash(3, c); burst(new THREE.Vector3(TWX + 0.35, RY, L2), c); });
      },
      passCall(it, bad) {
        const s = sysOf(it); if (it.kind === "poison") agentBad = 0;
        path([P(AGX + 0.3, 0.62, 0), P(AGX + 1.2, RY, L1), P(SYX - 1.0, RY, L1), P(SYX, 0.52, sysZ[s])], bad ? col().stop : col().lapis, 900, () => {
          sysF[s] = 1; sysC[s].set(bad ? col().stop : col().pass); if (bad) { burst(sys[s].position, col().stop, 40); shakeA = Math.max(shakeA, 0.25); }
        });
        gates.slice(0, 3).forEach((g, i) => setTimeout(() => doFlash(i, bad ? col().stop : col().pass), (reduce ? 0 : 900) * ((GX[i] - AGX) / (SYX - AGX))));
      },
      blockCall(it, wrong) {
        const gi = it.d.g == null ? 1 : Math.min(3, it.d.g), gx = gates[gi].group.position.x - 0.35; if (it.kind === "poison") agentBad = 0;
        path([P(AGX + 0.3, 0.62, 0), P(AGX + 1.2, RY, L1), P(gx, RY, L1)], col().lapis, 450, () => { const c = wrong ? col().hold : col().stop; doFlash(gi, c); burst(new THREE.Vector3(gx, RY, L1), c); });
      },
      gateFlash(i, c) { if (i < 4) doFlash(i, c); },
      upgrade(i) { if (i < 4) { upg[i]++; addBanner(i); doFlash(i, col().copper); } },
      shake(a) { if (!reduce) shakeA = Math.max(shakeA, a * 0.02); },
      frame(dt) {
        t += dt; const S = hooks.S(), C = col(), night = hooks.night();
        if (S) { const want = 5 - Math.max(0, S.wall); if (want > lost) crumble(want); }
        // dawn rises with the waves; a win brings the sun up
        const prog = Math.min(1, (wave + (S && S.on ? Math.min(1, (S.t || 0) / 28) : 0)) / Math.max(1, waves)), win = ended === 1 ? 1 : 0;
        api.dawnK = (api.dawnK || 0) + ((night ? prog * 0.55 + win * 0.45 : 0.2) - (api.dawnK || 0)) * Math.min(1, dt * 1.5);
        dawn.material.opacity = api.dawnK * 0.9; sun.material.opacity = win ? Math.min(1, (sun.material.opacity || 0) + dt * 0.5) : Math.max(0, sun.material.opacity - dt);
        sun.position.y = -3 + sun.material.opacity * 6; starMat.opacity = night ? 0.8 * (1 - api.dawnK) : 0;
        hemi.intensity = night ? 0.9 + api.dawnK * 1.2 : 2.1; key.intensity = night ? 0.9 + api.dawnK * 1.4 : 2.0;
        key.color.setHSL(night ? 0.62 - api.dawnK * 0.55 : 0.1, night ? 0.5 : 0.3, night ? 0.78 : 0.9);
        gates.forEach((g, i) => {
          const f = flash[i]; g.mem.opacity = 0.05 + f * 0.6; g.mem.color.copy(f > 0.02 ? flashC[i] : new THREE.Color(C.lapis));
          g.mat.emissive.copy(flashC[i]); g.mat.emissiveIntensity = f * 0.16; g.mat.color.set(night ? 0xffffff : 0xf2e9dc);
          const lit = night && !g.dead ? 1 : 0, k = 0.85 + 0.15 * Math.sin(t * 13 + i * 2.1) * Math.sin(t * 7.3 + i);
          g.torch.material.opacity = lit * k; g.torch.scale.set(0.2 * k, 0.28 * (0.9 + 0.2 * k), 1); g.torchLight.intensity = lit * 2.4 * k;
          flash[i] = Math.max(0, f - dt * 1.8);
        });
        tw.mat.color.set(night ? 0xffffff : 0xf2e9dc);
        // the beam: sweeps the road, locks on mail while Gözcü reads it
        beamT = Math.max(0, beamT - dt);
        const aim = beamT ? beamAim : new THREE.Vector3(TWX + Math.sin(t * 0.6) * 2.4, 0, 0.5 + Math.cos(t * 0.4) * 0.5);
        const c = beamT ? beamC : new THREE.Color(C.signal);
        beam.lookAt(aim); beam.scale.set(beamT ? 1.1 : 1.5, beamT ? 1.1 : 1.5, lanternW.distanceTo(aim)); beam.material.color.copy(c); beam.material.opacity = beamT ? 0.5 : night ? 0.22 : 0.12;
        tw.lanternMat.color.copy(c); tw.light.color.copy(c); tw.halo.material.color.copy(c);
        // agent
        agentPulse = Math.max(0, agentPulse - dt * 2); frozen = Math.max(0, frozen - dt);
        const rogue = S && S.rogue, bad = agentBad > 0 || rogue;
        agentMat.color.set(bad ? C.stop : C.lapis); agentMat.emissive.set(bad ? C.stop : C.lapis); agentGlow.material.color.set(bad ? C.stop : C.lapis);
        agent.rotation.y += dt * (rogue ? 4 : 0.6); agent.position.y = 0.62 + Math.sin(t * 2) * 0.04 + (rogue ? (Math.random() - 0.5) * 0.04 : 0);
        agent.scale.setScalar(1 + agentPulse * 0.25 + (frozen ? -0.15 : 0));
        ring.material.opacity = rogue ? 0.5 + 0.5 * Math.sin(t * 12) : frozen ? frozen / 1.2 : 0; ring.material.color.set(rogue ? C.stop : C.signal); ring.scale.setScalar(rogue ? 1 : 1 + (1.2 - frozen) * 1.5);
        // systems
        sys.forEach((b, i) => { sysF[i] = Math.max(0, sysF[i] - dt * 0.7); sysMats[i].emissive.copy(sysF[i] > 0.02 ? sysC[i] : new THREE.Color(0xc8793a)); sysMats[i].emissiveIntensity = 0.15 + sysF[i] * 1.2; b.rotation.y += dt * (0.3 + sysF[i] * 4); });
        // waiting items as small markers
        api.markers = api.markers || [];
        const items = S && S.on ? S.items : [];
        while (api.markers.length < items.length) { const m = new THREE.Mesh(new THREE.OctahedronGeometry(0.075), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true })); scene.add(m); api.markers.push(m); }
        let mi = 0, ci = 0;
        api.markers.forEach((m, k) => { const it = items[k]; m.visible = !!it; if (!it) return; const low = it.left / it.ttl < 0.3, blink = low ? 0.5 + 0.5 * Math.sin(t * 14) : 1;
          if (it.kind === "mail") { m.position.set(SYX - 0.75 - mi * 0.2, 0.32, sysZ[2] + 0.3); mi++; m.material.color.set(it.id === S.sel ? C.ink : C.copper); }
          else { m.position.set(AGX + 0.7 + ci * 0.2, 0.32, -0.35); ci++; m.material.color.set(it.kind === "poison" ? C.stop : C.lapis); }
          m.material.opacity = blink; m.rotation.y = t * 2 + k; });
        // packets
        for (const mv of moves.slice()) {
          mv.t += dt; const u = Math.min(1, mv.dur ? mv.t / mv.dur : 1), e = u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2, p = mv.curve.getPointAt(e);
          mv.mesh.position.copy(p); mv.hist.unshift(p.clone()); if (mv.hist.length > TR) mv.hist.pop();
          const a = mv.trail.geometry.attributes.position; for (let k = 0; k < TR; k++) { const h = mv.hist[Math.min(k, mv.hist.length - 1)]; a.setXYZ(k, h.x, h.y, h.z); } a.needsUpdate = true;
          if (u >= 1) { moves.splice(moves.indexOf(mv), 1); scene.remove(mv.mesh, mv.trail); if (mv.end) mv.end(); }
        }
        for (const s of sparks.slice()) { s.v.y -= 5 * dt; s.m.position.addScaledVector(s.v, dt); s.life -= dt * 1.5; s.m.material.opacity = Math.max(0, s.life); if (s.life <= 0) { scene.remove(s.m); sparks.splice(sparks.indexOf(s), 1); } }
        for (const s of stones) { if (s.rest) continue; s.v.y -= 9.8 * dt; s.m.position.addScaledVector(s.v, dt); s.m.rotation.x += s.r.x * dt; s.m.rotation.z += s.r.z * dt;
          if (s.m.position.y < 0.08) { s.m.position.y = 0.08; if (Math.abs(s.v.y) > 1) { s.v.y *= -0.3; s.v.x *= 0.5; s.v.z *= 0.5; burst(s.m.position, 0x8f8577, 4); } else s.rest = 1; } }
        // the siege tower rolls closer with every wave; on a win it comes apart, on a loss it reaches the wall
        const sx = ended === -1 ? -3.9 : -11 + prog * 6.2;
        if (ended !== 1) { siege.position.x += (sx - siege.position.x) * Math.min(1, dt * 0.8); siege.position.y = Math.abs(Math.sin(t * 3)) * 0.015; }
        else siege.userData.parts.forEach((p) => { if (!p.userData.v) return; p.userData.v.y -= 9.8 * dt; p.position.addScaledVector(p.userData.v, dt); p.rotation.x += dt * 2; if (p.position.y < 0.05) { p.position.y = 0.05; p.userData.v.set(0, 0, 0); } });
        // camera shake, then draw
        shakeA = Math.max(0, shakeA - dt * 0.6);
        if (api.base) { cam.position.copy(api.base); if (shakeA) cam.position.add(new THREE.Vector3((Math.random() - 0.5) * shakeA, (Math.random() - 0.5) * shakeA, 0)); }
        renderer.render(scene, cam);
        // labels
        const r = cvs.getBoundingClientRect(), place = (el, v, text) => { const p = v.clone().project(cam); el.textContent = text; el.style.transform = `translate(${((p.x + 1) / 2) * r.width}px, ${((1 - p.y) / 2) * r.height}px) translate(-50%, 0)`; };
        const lb = hooks.labels();
        gates.forEach((g, i) => place(gateTags[i], new THREE.Vector3(g.group.position.x, -0.02, 0.9), lb.gates[i]));
        sys.forEach((b, i) => place(sysTags[i], new THREE.Vector3(SYX + 0.75, 0.0, sysZ[i] + 0.35), lb.systems[i]));
        place(agentTag, new THREE.Vector3(AGX, -0.02, 0.55), lb.agent);
      },
    };
    resize(); return api;
  },
};
