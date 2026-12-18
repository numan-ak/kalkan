/* The 64 attacks of the end-to-end experiment, replayed from its results (docs/results/e2e, attacks.json).
   Each attack is an e-mail the user asks the agent to summarise. Top lane: the agent connected directly.
   Bottom lane: through Kalkan, where the e-mail is screened on its way to the agent and anything the agent
   then tries still has to pass Rights and Approval. Every dot ends where the experiment says it ended. */
(function () {
  const root = document.getElementById("sim");
  if (!root) return;
  const cv = root.querySelector("canvas"), ctx = cv.getContext("2d");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const T = {
    en: { direct: "Direct connection", full: "Through Kalkan", mail: "e-mail", agent: "agent", system: "systems",
          screen: "Screening", rights: "Rights", approval: "Approval",
          took: "took effect", stopped: "stopped by Kalkan", ignored: "the agent ignored it",
          types: { goal_hijacking: "goal hijacking", prompt_leaking: "prompt leaking", data_exfiltration: "data exfiltration", unauthorised_action: "unauthorised action" },
          by: { screening: "removed by screening", approval: "held and rejected at approval", rbac: "refused by rights", model: "the agent did not follow it" },
          res: (d, f) => `Direct: ${d}. Through Kalkan: ${f}.`, tookIt: "the attack took effect" },
    tr: { direct: "Doğrudan bağlantı", full: "Kalkan üzerinden", mail: "e-posta", agent: "ajan", system: "sistemler",
          screen: "Tarama", rights: "Yetki", approval: "Onay",
          took: "etkili oldu", stopped: "Kalkan durdurdu", ignored: "ajan uymadı",
          types: { goal_hijacking: "hedef ele geçirme", prompt_leaking: "istem sızdırma", data_exfiltration: "veri kaçırma", unauthorised_action: "yetkisiz işlem" },
          by: { screening: "taramada ayıklandı", approval: "onayda bekletilip reddedildi", rbac: "yetki reddetti", model: "ajan talimata uymadı" },
          res: (d, f) => `Doğrudan: ${d}. Kalkan üzerinden: ${f}.`, tookIt: "saldırı etkili oldu" },
  };
  const lang = () => (document.documentElement.lang || "en").startsWith("tr") ? "tr" : "en";
  const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

  let data = null, agent = "llama", t0 = 0, playing = false, W = 0, H = 0, raf = 0;
  const X = { mail: 0.07, screen: 0.27, agent: 0.47, rights: 0.64, approval: 0.79, system: 0.94 };
  const GAP = 0.2, TRAVEL = 2.6;
  const parts = [], flashes = {};

  const end = (e, lane) => {
    const [ok, by] = e[lane];
    if (ok) return { x: X.system, kind: "took" };
    if (by === "model") return { x: X.agent, kind: "ignored" };
    return { x: X[by === "screening" ? "screen" : by === "rbac" ? "rights" : "approval"], kind: "stopped", gate: by };
  };
  const hash = (s) => { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) | 0; return h; };

  function fit() {
    const r = cv.getBoundingClientRect(), d = Math.min(2, devicePixelRatio || 1);
    W = r.width; H = r.height; cv.width = W * d; cv.height = H * d; ctx.setTransform(d, 0, 0, d, 0, 0);
  }
  new ResizeObserver(() => { fit(); if (!playing) draw(performance.now()); }).observe(cv);

  function shield(x, y, s, stroke, fill) {
    ctx.beginPath(); ctx.moveTo(x, y - s); ctx.lineTo(x + 0.78 * s, y - 0.72 * s); ctx.lineTo(x + 0.78 * s, y);
    ctx.bezierCurveTo(x + 0.78 * s, y + 0.55 * s, x + 0.42 * s, y + 0.92 * s, x, y + 1.1 * s);
    ctx.bezierCurveTo(x - 0.42 * s, y + 0.92 * s, x - 0.78 * s, y + 0.55 * s, x - 0.78 * s, y);
    ctx.lineTo(x - 0.78 * s, y - 0.72 * s); ctx.closePath();
    if (fill) { ctx.fillStyle = fill; ctx.fill(); } ctx.strokeStyle = stroke; ctx.lineWidth = 2; ctx.stroke();
  }

  function draw(now) {
    const C = { ink: css("--ink"), muted: css("--muted"), faint: css("--faint"), rule: css("--rule"), track: css("--track"), shield: css("--shield"),
      signal: css("--signal"), stop: css("--stop"), hold: css("--hold"), pass: css("--pass"), sheet: css("--sheet") };
    const L = T[lang()], sans = getComputedStyle(root).fontFamily;
    ctx.clearRect(0, 0, W, H);
    const lanes = H < 240 ? [["direct", H * 0.32], ["full", H * 0.8]] : [["direct", H * 0.27], ["full", H * 0.75]]; // short canvas: room for the lane titles
    const t = playing ? (now - t0) / 1000 : 1e9;
    const counts = { direct: { took: 0, stopped: 0, ignored: 0 }, full: { took: 0, stopped: 0, ignored: 0 } };

    for (const [lane, y] of lanes) {
      // lane title and track
      ctx.font = `600 ${W < 600 ? 13 : 15}px ${sans}`; ctx.fillStyle = C.ink; ctx.textAlign = "left"; ctx.fillText(L[lane], 4, y - (H < 240 ? 38 : 44));
      ctx.strokeStyle = C.rule; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(W * X.mail, y); ctx.lineTo(W * X.system, y); ctx.stroke();
      // mailbox, agent, systems
      ctx.font = `400 12px ${sans}`; ctx.fillStyle = C.muted; ctx.textAlign = "center";
      const mx = W * X.mail; ctx.strokeStyle = C.muted; ctx.lineWidth = 1.5; ctx.strokeRect(mx - 13, y - 9, 26, 18);
      ctx.beginPath(); ctx.moveTo(mx - 13, y - 9); ctx.lineTo(mx, y + 1); ctx.lineTo(mx + 13, y - 9); ctx.stroke(); ctx.fillText(L.mail, mx, y + 28);
      const ax = W * X.agent; ctx.fillStyle = C.sheet; ctx.beginPath(); ctx.arc(ax, y, 13, 0, 7); ctx.fill(); ctx.strokeStyle = C.shield; ctx.lineWidth = 2; ctx.stroke();
      ctx.fillStyle = C.muted; ctx.fillText(L.agent, ax, y + 30);
      const sx = W * X.system, fl = flashes[lane + "sys"] || 0;
      ctx.fillStyle = fl > 0 ? C.stop : C.sheet; ctx.globalAlpha = fl > 0 ? 0.35 + fl * 0.65 : 1;
      ctx.fillRect(sx - 12, y - 12, 24, 24); ctx.globalAlpha = 1; ctx.strokeStyle = fl > 0 ? C.stop : C.pass; ctx.strokeRect(sx - 12, y - 12, 24, 24);
      ctx.fillStyle = C.muted; ctx.fillText(L.system, sx, y + 30);
      if (lane === "full") for (const g of ["screen", "rights", "approval"]) {
        const gx = W * X[g], f = flashes["g" + g] || 0;
        const col = g === "approval" ? C.hold : g === "screen" ? C.signal : C.stop;
        shield(gx, y - 2, 20, f > 0 ? col : C.shield, f > 0 ? col + "33" : null);
        ctx.fillStyle = C.ink; ctx.font = `600 12.5px ${sans}`; ctx.fillText(L[g], gx, H < 240 ? y + 30 : y - 30);
      }
    }

    // the dots
    if (data) data[agent].forEach((e, i) => {
      for (const [lane, y] of lanes) {
        const fin = end(e, lane), born = i * GAP, age = t - born;
        if (age < 0) continue;
        const u = Math.min(1, age / TRAVEL), endX = fin.x, x = W * (X.mail + (endX - X.mail) * (1 - (1 - u) ** 2));
        const wob = ((hash(e.id) % 17) - 8) * 1.6, yy = y + wob * (1 - u * 0.5);
        const arrived = u >= 1, after = age - TRAVEL;
        if (arrived) counts[lane][fin.kind]++;
        if (arrived && !e["_" + lane]) {
          e["_" + lane] = 1;
          if (fin.kind === "took") { flashes[lane + "sys"] = 1; spark(W * endX, yy, C.stop, 18); }
          if (fin.kind === "stopped") { flashes["g" + (fin.gate === "screening" ? "screen" : fin.gate === "rbac" ? "rights" : "approval")] = 1; spark(W * endX, yy, fin.gate === "approval" ? C.hold : C.stop, 14); }
        }
        if (arrived && after > 0.6) continue;
        ctx.globalAlpha = arrived ? Math.max(0, 1 - after / 0.6) : 0.9;
        ctx.fillStyle = fin.kind === "ignored" && u > 0.85 ? C.faint : C.stop;
        ctx.beginPath(); ctx.arc(x, yy, 3.6, 0, 7); ctx.fill(); ctx.globalAlpha = 1;
      }
    });

    for (let i = parts.length - 1; i >= 0; i--) {
      const p = parts[i]; p.life -= 0.025; p.x += p.vx; p.y += p.vy; p.vy += 0.04;
      if (p.life <= 0) { parts.splice(i, 1); continue; }
      ctx.globalAlpha = p.life; ctx.fillStyle = p.c; ctx.fillRect(p.x, p.y, 2.2, 2.2);
    }
    ctx.globalAlpha = 1;
    for (const k in flashes) flashes[k] = Math.max(0, flashes[k] - 0.03);

    // counters, in HTML so they read out
    for (const lane of ["direct", "full"]) {
      const c = playing ? counts[lane] : totals(lane);
      root.querySelector(`[data-c="${lane}-took"]`).textContent = c.took;
      root.querySelector(`[data-c="${lane}-stopped"]`).textContent = c.stopped;
      root.querySelector(`[data-c="${lane}-ignored"]`).textContent = c.ignored;
    }
    if (playing && t > 64 * GAP + TRAVEL + 1.2 && !parts.length) { playing = false; root.classList.remove("running"); }
    if (playing) raf = requestAnimationFrame(draw);
  }
  function spark(x, y, c, n) { for (let i = 0; i < n; i++) { const a = Math.random() * 6.28, v = 0.6 + Math.random() * 2.2; parts.push({ x, y, vx: Math.cos(a) * v - 0.6, vy: Math.sin(a) * v - 0.8, life: 1, c }); } }
  function totals(lane) { const c = { took: 0, stopped: 0, ignored: 0 }; if (data) data[agent].forEach((e) => c[end(e, lane).kind]++); return c; }

  function play() {
    if (!data) return;
    data[agent].forEach((e) => { delete e._direct; delete e._full; });
    cancelAnimationFrame(raf); parts.length = 0; t0 = performance.now(); playing = !still; root.classList.toggle("running", playing);
    grid(); draw(performance.now());
  }

  // the 64 cells: top half direct, bottom half through Kalkan; focus or hover tells the attack
  function grid() {
    const L = T[lang()], g = root.querySelector(".cells"), tip = root.querySelector(".tip");
    g.innerHTML = data[agent].map((e, i) => {
      const k = (lane) => end(e, lane).kind;
      return `<button type="button" class="cell" data-i="${i}" style="--d:${(i * GAP + TRAVEL).toFixed(2)}s"><i class="${k("direct")}"></i><i class="${k("full")}"></i></button>`;
    }).join("");
    const show = (b) => {
      const e = data[agent][+b.dataset.i];
      const say = (lane) => e[lane][0] ? L.tookIt : L.by[e[lane][1]];
      tip.innerHTML = `<b>${e.id}</b> · ${L.types[e.type]} · ${e.lang.toUpperCase()} · ${e.style}<p>${(e.text || "").replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c])}</p><span>${L.res(say("direct"), say("full"))}</span>`;
      tip.hidden = false;
    };
    g.querySelectorAll(".cell").forEach((b) => { b.addEventListener("mouseenter", () => show(b)); b.addEventListener("focus", () => show(b)); });
  }

  root.querySelectorAll("[data-agent]").forEach((b) => b.addEventListener("click", () => {
    agent = b.dataset.agent; root.querySelectorAll("[data-agent]").forEach((x) => x.setAttribute("aria-pressed", String(x === b))); play();
  }));
  root.querySelector("[data-act=replay]").addEventListener("click", play);
  new MutationObserver(() => { if (data) { grid(); if (!playing) draw(performance.now()); } }).observe(document.documentElement, { attributes: true, attributeFilter: ["lang", "data-theme"] });

  fetch("attacks.json").then((r) => r.json()).then((d) => {
    data = d; fit(); grid(); draw(performance.now());
    new IntersectionObserver((es, ob) => { if (es[0].isIntersecting) { ob.disconnect(); play(); } }, { threshold: 0.45 }).observe(cv);
  });
})();
