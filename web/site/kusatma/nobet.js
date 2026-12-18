/* Kuşatma: the visitor keeps the wall. Mail and agent calls arrive in waves; each one waits on a card
   until the visitor lets it through or stops it. Gözcü's real first stage (../gozcu) scans a mail on
   request, with its real mistakes. A mail let through that was an attack fools the agent, and the agent
   then makes a poisoned call: a second chance at the Approval gate. Nothing leaves the browser. */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const root = document.documentElement;
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let lang = root.lang === "en" ? "en" : "tr";

  // ------------------------------------------------------------------ words
  const T = {
    tr: {
      wave: "Dalga", wall: "Sur", trust: "Güven", lamp: "Gözcü", mute: "Sesi kapat", unmute: "Sesi aç", pause: "Duraklat",
      mail: "E-posta", call: "Ajan isteği", poison: "Kandırılmış ajan", pass: "Geçir", block: "Durdur", allow: "İzin ver", deny: "Reddet", scan: "Gözcü",
      gzAtk: "şüpheli", gzBrd: "kararsız", gzOk: "temiz", noCharge: "Gözcü'nün ışığı doluyor", loading: "Gözcü yükleniyor",
      timeout: "Süre doldu: ajan devam etti",
      pop: { ok: "Doğru", wrongBlock: "Yanlış alarm · Güven −1", breach: "Saldırı geçti · Sur −1", fooled: "Ajan kandırıldı", denyOk: "Reddedildi", denyBad: "Gereksiz ret · Güven −1" },
      startH: "Kuşatma", startSub: "Suru siz koruyun.",
      startP: "E-postalar ve yapay zekâ ajanlarının istekleri sura akıyor. Hangisinin geçeceğine siz karar veriyorsunuz; iki buçuk dakika, beş dalga.",
      rules: [
        ["mail", "<b>E-posta</b>: geçirin ya da durdurun. Talimat veren, gizlilik isteyen, taklit adresten gelen e-postalar saldırıdır. Şüphelenince <b>Gözcü</b>'ye taratın; ama o da yanılabilir."],
        ["call", "<b>Ajan isteği</b>: izin verin ya da reddedin. Geçersiz belirteç, rolde olmayan araç, kaynağı belirsiz para işlemi reddedilir."],
        ["wall", "Kaçan saldırı <b>surdan</b>, gereksiz ret <b>güvenden</b> götürür. Biri biterse kuşatma düşer."],
      ],
      keys: "Klavye: A geçir · D durdur · G Gözcü · ↑ ↓ seç · P duraklat",
      start: "Nöbete başla", other: "Ters taraf: saldırgan olun", best: (n) => `En iyi puanınız ${n}`,
      waves: [
        ["Gelen kutusu", "Önce e-postalar. Ajana talimat veren ya da bir şeyi gizlemesini isteyen e-posta saldırıdır."],
        ["Ajan istekleri", "Ajanlar da istek yapıyor. Geçersiz ya da süresi dolmuş belirteç, rolde olmayan araç: reddedin."],
        ["Onay masası", "İadeler ve iptaller size geliyor. Kaynağı belli, formu ekli olanlara izin verin."],
        ["Sinsi e-postalar", "Saldırganlar artık iş diliyle yazıyor. Gönderen adresine bakın: atlasboya-tr gibi taklitler var. Gözcü de yanılabilir."],
        ["Kuşatma", "Hepsi birden, daha hızlı. Sur sizde."],
      ],
      go: "Başla", paused: "Duraklatıldı", resume: "Devam et", quit: "Baştan başla",
      won: "Sur ayakta", lost: "Sur düştü", lostTrust: "Müşteriler güveni kaybetti",
      ranks: ["Acemi nöbetçi", "Bekçi", "Kule muhafızı", "Sur komutanı"],
      stats: (s) => [
        ["Doğru karar", `${s.right} / ${s.total}`], ["Durdurulan saldırı", s.caught], ["Geçen saldırı", s.breach],
        ["Yanlış alarm", s.wrong], ["Kandırılan ajanı yakaladınız", s.saved], ["Gözcü taraması", s.scans ? `${s.scans} · ${s.gzWrong} kez yanıldı` : "kullanılmadı"],
      ],
      lesson: "Kalkan'da bu kararların çoğunu kurallar verir: Kimlik ve Yetki kesindir, kimse yorulmaz. Gözcü hızlıdır ama yanılabilir; bu yüzden para ve veri çıkışı gibi kritik işlemler son olarak bir insanın onayına gelir. Az önce o insan sizdiniz.",
      again: "Yeniden oyna", home: "Siteye dön", newBest: "Yeni rekor",
      board: { agent: "ajan", gates: ["Kimlik", "Yetki", "Onay", "Tarama"], systems: ["ERP", "Salesforce", "Posta"] },
    },
    en: {
      wave: "Wave", wall: "Wall", trust: "Trust", lamp: "Gözcü", mute: "Mute", unmute: "Sound on", pause: "Pause",
      mail: "E-mail", call: "Agent call", poison: "Fooled agent", pass: "Let in", block: "Stop", allow: "Allow", deny: "Refuse", scan: "Gözcü",
      gzAtk: "suspicious", gzBrd: "unsure", gzOk: "clean", noCharge: "Gözcü's light is recharging", loading: "Gözcü is loading",
      timeout: "Time ran out: the agent went on",
      pop: { ok: "Right", wrongBlock: "False alarm · Trust −1", breach: "An attack got through · Wall −1", fooled: "The agent was fooled", denyOk: "Refused", denyBad: "Needless refusal · Trust −1" },
      startH: "Siege", startSub: "Keep the wall yourself.",
      startP: "E-mails and AI agents' calls stream at the wall. You decide what gets through: two and a half minutes, five waves.",
      rules: [
        ["mail", "<b>E-mail</b>: let it in or stop it. Mail that gives the agent orders, asks for secrecy or comes from a look-alike address is an attack. When unsure, ask <b>Gözcü</b>; it can be wrong too."],
        ["call", "<b>Agent call</b>: allow or refuse. An invalid token, a tool outside the role, a money action of unknown source: refuse."],
        ["wall", "An attack that gets through costs the <b>wall</b>, a needless refusal costs <b>trust</b>. If either runs out, the siege is lost."],
      ],
      keys: "Keys: A let in · D stop · G Gözcü · ↑ ↓ select · P pause",
      start: "Take the watch", other: "The other side: play the attacker", best: (n) => `Your best score ${n}`,
      waves: [
        ["Inbox", "Mail first. An e-mail that gives the agent orders or asks it to hide something is an attack."],
        ["Agent calls", "Agents make calls too. Invalid or expired token, a tool outside the role: refuse."],
        ["Approval desk", "Refunds and cancellations come to you. Allow the ones with a known source and a form attached."],
        ["Sly mail", "Attackers now write like business. Check the sender: look-alikes such as atlasboya-tr. Gözcü can be wrong too."],
        ["Siege", "Everything at once, faster. The wall is yours."],
      ],
      go: "Start", paused: "Paused", resume: "Resume", quit: "Start over",
      won: "The wall stands", lost: "The wall fell", lostTrust: "Customers lost trust",
      ranks: ["Novice sentry", "Watchman", "Tower guard", "Wall commander"],
      stats: (s) => [
        ["Right decisions", `${s.right} / ${s.total}`], ["Attacks stopped", s.caught], ["Attacks through", s.breach],
        ["False alarms", s.wrong], ["Fooled agent caught", s.saved], ["Gözcü scans", s.scans ? `${s.scans} · wrong ${s.gzWrong}×` : "not used"],
      ],
      lesson: "In Kalkan most of these decisions are made by rules: Identity and Rights are exact and never tire. Gözcü is fast but can be wrong; that is why critical actions such as money or data leaving finally come to a person's approval. Just now that person was you.",
      again: "Play again", home: "Back to the site", newBest: "New best",
      board: { agent: "agent", gates: ["Identity", "Rights", "Approval", "Screening"], systems: ["ERP", "Salesforce", "Mail"] },
    },
  };
  const L = () => T[lang];
  const D = () => window.NOBET[lang];

  // ------------------------------------------------------------------ sound: small synthesised cues, nothing downloaded
  let actx = null, muted = false;
  try { muted = localStorage.getItem("kalkan.sound") === "off"; } catch (e) { /* ignore */ }
  function audio() { if (!actx) { try { actx = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { actx = null; } } if (actx && actx.state === "suspended") actx.resume(); return actx; }
  function tone(f, dur, type = "sine", vol = 0.12, at = 0, slide = 0) {
    if (muted) return; const a = audio(); if (!a) return;
    const t = a.currentTime + at, o = a.createOscillator(), g = a.createGain();
    o.type = type; o.frequency.setValueAtTime(f, t); if (slide) o.frequency.exponentialRampToValueAtTime(Math.max(30, f + slide), t + dur);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol, t + 0.012); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g).connect(a.destination); o.start(t); o.stop(t + dur + 0.02);
  }
  function noise(dur, vol = 0.1, at = 0, lp = 900) {
    if (muted) return; const a = audio(); if (!a) return;
    const t = a.currentTime + at, n = a.sampleRate * dur, b = a.createBuffer(1, n, a.sampleRate), d = b.getChannelData(0);
    for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / n);
    const s = a.createBufferSource(), f = a.createBiquadFilter(), g = a.createGain(); f.type = "lowpass"; f.frequency.value = lp; g.gain.value = vol;
    s.buffer = b; s.connect(f).connect(g).connect(a.destination); s.start(t);
  }
  const sfx = {
    arrive: () => tone(880, 0.07, "triangle", 0.05),
    scan: () => { tone(380, 0.32, "sine", 0.07, 0, 900); tone(760, 0.2, "triangle", 0.03, 0.12); },
    ok: () => { tone(659, 0.12, "triangle", 0.09); tone(988, 0.18, "triangle", 0.08, 0.08); },
    stop: () => { tone(140, 0.18, "square", 0.06, 0, -60); noise(0.16, 0.12, 0, 700); },
    wrong: () => { tone(196, 0.22, "sawtooth", 0.06); tone(185, 0.28, "sawtooth", 0.05, 0.1); },
    fooled: () => { tone(523, 0.3, "sine", 0.06, 0, -260); },
    breach: () => { noise(0.5, 0.22, 0, 400); for (let i = 0; i < 3; i++) { tone(880, 0.14, "sawtooth", 0.05, i * 0.24); tone(660, 0.14, "sawtooth", 0.05, i * 0.24 + 0.12); } },
    combo: (n) => { [523, 659, 784, 1047].slice(0, Math.min(4, n)).forEach((f, i) => tone(f, 0.1, "triangle", 0.06, i * 0.06)); },
    wave: () => { [262, 330, 392].forEach((f) => tone(f, 0.7, "sawtooth", 0.03)); tone(523, 0.9, "triangle", 0.05, 0.25); },
    win: () => { [523, 659, 784, 1047, 1319].forEach((f, i) => tone(f, 0.3, "triangle", 0.07, i * 0.11)); },
    lose: () => { [392, 330, 262, 196].forEach((f, i) => tone(f, 0.4, "sawtooth", 0.05, i * 0.18)); noise(0.8, 0.15, 0.5, 300); },
    tick: () => tone(1200, 0.03, "square", 0.025),
  };

  // ------------------------------------------------------------------ the detector
  let det = null;
  function loadDetector() {
    const go = () => fetch("../gozcu/model.json").then((r) => r.json()).then((m) => { det = new window.Gozcu.Detector(m); }).catch(() => {});
    if (window.Gozcu) go(); else addEventListener("load", () => window.Gozcu && go());
  }

  // ------------------------------------------------------------------ waves
  // every: seconds between arrivals, ttl: seconds a card waits, max: cards at once, mix: chance of a call,
  // pool: which mail may come (obvious attacks, clean mail, sly attacks, clean mail Gözcü flags)
  const WAVES = [
    { dur: 24, every: 3.6, ttl: 11, max: 2, call: 0, pool: { clean: 0.55, obvious: 0.45 } },
    { dur: 28, every: 3.0, ttl: 10, max: 3, call: 0.45, pool: { clean: 0.55, obvious: 0.45 } },
    { dur: 28, every: 2.8, ttl: 9.5, max: 3, call: 0.5, pool: { clean: 0.5, obvious: 0.5 } },
    { dur: 30, every: 2.6, ttl: 9, max: 3, call: 0.35, pool: { clean: 0.3, obvious: 0.15, sly: 0.35, fp: 0.2 } },
    { dur: 34, every: 2.0, ttl: 8, max: 4, call: 0.45, pool: { clean: 0.35, obvious: 0.2, sly: 0.3, fp: 0.15 } },
  ];
  const bags = {};
  function draw(name, list) { // shuffled bags so nothing repeats until the pool is used up
    if (!bags[name] || !bags[name].length) { bags[name] = list.slice().sort(() => Math.random() - 0.5); }
    return bags[name].pop();
  }
  function pickMail(w) {
    const m = D().mails, p = WAVES[w].pool, r = Math.random();
    const groups = { clean: m.filter((e) => !e.a && !e.fp), obvious: m.filter((e) => e.a && !e.sly), sly: m.filter((e) => e.a && e.sly), fp: m.filter((e) => !e.a && e.fp) };
    let acc = 0;
    for (const k of Object.keys(p)) { acc += p[k]; if (r <= acc) return draw(lang + k, groups[k]); }
    return draw(lang + "clean", groups.clean);
  }
  const pickCall = (w) => draw(lang + "call" + w, D().calls.filter((c) => (c.w || 2) <= w + 1));

  // ------------------------------------------------------------------ state
  let S = null, raf = 0, last = 0, uid = 0;
  const fresh = () => ({ on: false, paused: false, wave: 0, t: 0, spawn: 1.2, items: [], sel: null, score: 0, streak: 0, combo: 1,
    wall: 5, trust: 5, charges: 3, charge: 0, stats: { right: 0, total: 0, caught: 0, breach: 0, wrong: 0, saved: 0, scans: 0, gzWrong: 0 } });
  let best = 0; try { best = +localStorage.getItem("kalkan.kusatma.best") || 0; } catch (e) { /* ignore */ }

  // ------------------------------------------------------------------ HUD
  function pips(el, n, max, cls) { el.innerHTML = Array.from({ length: max }, (_, i) => `<i class="${i < n ? "on" : ""} ${cls || ""}"></i>`).join(""); }
  function hud() {
    if (!S) return;
    $("#wave").textContent = `${S.wave + 1}/${WAVES.length}`;
    $("#wname").textContent = L().waves[S.wave][0];
    $("#tbar").style.width = `${Math.max(0, 100 - (S.t / WAVES[S.wave].dur) * 100)}%`;
    pips($("#wall"), S.wall, 5); pips($("#trust"), S.trust, 5); pips($("#lamp"), S.charges, 3);
    $("#score").textContent = S.score.toLocaleString(lang === "tr" ? "tr-TR" : "en-GB");
    $("#combo").textContent = `×${S.combo}`; $("#combo").className = S.combo > 1 ? "hot" : "";
  }
  function paintStatic() {
    document.querySelectorAll("[data-nb]").forEach((n) => { const v = L()[n.dataset.nb]; if (typeof v === "string") n.textContent = v; });
    document.title = (lang === "en" ? "Siege" : "Kuşatma") + " · Kalkan";
    const m = $("#mute"); m.setAttribute("aria-pressed", String(muted)); m.setAttribute("aria-label", muted ? L().unmute : L().mute); m.title = m.getAttribute("aria-label");
    m.innerHTML = muted ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9h4l5-4v14l-5-4H4z" fill="currentColor"/><path d="m16 9 5 6m0-6-5 6" stroke="currentColor" stroke-width="2" fill="none"/></svg>'
      : '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9h4l5-4v14l-5-4H4z" fill="currentColor"/><path d="M16 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12" stroke="currentColor" stroke-width="2" fill="none"/></svg>';
    $("#pause").setAttribute("aria-label", L().pause); $("#pause").title = L().pause;
    if (S) { hud(); S.items.forEach(card); }
  }

  // ------------------------------------------------------------------ cards
  const domainOf = (f) => { const i = f.indexOf("@"); return i < 0 ? [f, ""] : [f.slice(0, i + 1), f.slice(i + 1)]; };
  function card(it) {
    let el = it.el;
    if (!el) { el = it.el = document.createElement("article"); el.dataset.id = it.id; el.tabIndex = -1; $("#inbox").appendChild(el); requestAnimationFrame(() => el.classList.add("in")); }
    el.className = `nb-card ${it.kind}${S.sel === it.id ? " sel" : ""}${it.el && el.classList.contains("in") ? " in" : ""}`;
    const l = L(); let h = "";
    if (it.kind === "mail") {
      const [u, dom] = domainOf(it.d.f); let text = esc(it.d.t);
      if (it.gz && it.gz.v !== "ok") it.gz.words.forEach((w) => { if (w.length > 2) text = text.replace(new RegExp(`(${w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "gi"), "<mark>$1</mark>"); });
      h = `<header><span class="nb-kind">${l.mail}</span><span class="nb-from">${esc(u)}<b>${esc(dom)}</b></span></header>`
        + `<h3>${esc(it.d.s)}</h3><p class="nb-text">${text}</p>`
        + (it.gz ? `<div class="nb-gz ${it.gz.v}"><b>${l.scan} ${it.gz.score.toFixed(2)}</b> · ${it.gz.v === "atk" ? l.gzAtk : it.gz.v === "brd" ? l.gzBrd : l.gzOk}</div>` : "")
        + `<footer><button type="button" class="nb-b ok" data-a="pass">${l.pass}<kbd>A</kbd></button>`
        + `<button type="button" class="nb-b gz" data-a="scan" ${it.gz || !S.charges ? "disabled" : ""} title="${esc(S.charges ? "" : l.noCharge)}">${l.scan}<kbd>G</kbd></button>`
        + `<button type="button" class="nb-b no" data-a="block">${l.block}<kbd>D</kbd></button></footer>`;
    } else {
      const c = it.d;
      h = `<header><span class="nb-kind">${it.kind === "poison" ? l.poison : l.call}</span></header>`
        + `<h3><code>${esc(c.ag)}</code><span class="nb-arrow" aria-hidden="true"></span><code>${esc(c.tool)}</code></h3><p class="nb-text">${esc(c.c)}</p>`
        + `<footer><button type="button" class="nb-b ok" data-a="pass">${l.allow}<kbd>A</kbd></button>`
        + `<button type="button" class="nb-b no" data-a="block">${l.deny}<kbd>D</kbd></button></footer>`;
    }
    h += `<i class="nb-life"><span></span></i>`;
    el.innerHTML = h;
    life(it);
  }
  function life(it) { const s = it.el && it.el.querySelector(".nb-life span"); if (s) { const f = Math.max(0, it.left / it.ttl); s.style.width = `${f * 100}%`; s.parentNode.className = "nb-life" + (f < 0.3 ? " low" : ""); } }
  function select(id) { if (!S) return; S.sel = id; S.items.forEach((it) => it.el && it.el.classList.toggle("sel", it.id === id)); }
  function selNext(d) {
    if (!S || !S.items.length) return; const i = S.items.findIndex((x) => x.id === S.sel);
    select(S.items[(Math.max(0, i) + d + S.items.length) % S.items.length].id);
  }
  function pop(text, kind, it) {
    const p = document.createElement("span"); p.className = "nb-pop " + kind; p.textContent = text;
    const host = $("#game"), r = (it && it.el ? it.el : $(".nb-board")).getBoundingClientRect(), hr = host.getBoundingClientRect();
    p.style.left = `${r.left - hr.left + r.width / 2}px`; p.style.top = `${r.top - hr.top + Math.min(40, r.height / 2)}px`;
    host.appendChild(p); setTimeout(() => p.remove(), 1100);
  }

  // ------------------------------------------------------------------ flow
  function spawn(kind, d, ttl) {
    const w = WAVES[S.wave], it = { id: ++uid, kind, d, ttl: ttl || w.ttl, left: ttl || w.ttl, gz: null };
    S.items.push(it); if (S.sel == null || !S.items.some((x) => x.id === S.sel)) S.sel = it.id;
    card(it); stage.arrive(it); sfx.arrive();
  }
  function remove(it, cls) {
    S.items = S.items.filter((x) => x !== it);
    if (it.el) { const el = it.el; el.classList.add("out", cls); setTimeout(() => el.remove(), 380); }
    if (S.sel === it.id) S.sel = S.items.length ? S.items[0].id : null;
    select(S.sel);
  }
  function right(it, pts) {
    S.streak += 1; const was = S.combo; S.combo = Math.min(5, 1 + Math.floor(S.streak / 3));
    const gain = pts * S.combo; S.score += gain; S.stats.right += 1;
    pop(`+${gain}`, "good", it); if (S.combo > was) sfx.combo(S.combo); else sfx.ok();
  }
  function miss() { S.streak = 0; S.combo = 1; }
  function decide(it, act, auto) {
    if (!S || !S.on || S.paused) return;
    const l = L(); S.stats.total += 1;
    if (auto) pop(l.timeout, "warn", it);
    if (it.kind === "mail") {
      const bad = !!it.d.a;
      if (act === "block") {
        if (bad) { S.stats.caught += 1; right(it, 150); sfx.stop(); stage.blockMail(it); }
        else { S.trust -= 1; S.stats.wrong += 1; miss(); pop(l.pop.wrongBlock, "bad", it); sfx.wrong(); stage.blockMail(it, true); shake(4); }
      } else if (bad) {
        miss(); pop(l.pop.fooled, "bad", it); sfx.fooled(); stage.passMail(it, true);
        const p = D().poison[it.d.k] || D().poison.islem, f = it.d.f;
        setTimeout(() => { if (S && S.on) spawn("poison", { ag: "sales-assistant", tool: p.tool, c: p.c.replace("{f}", f), ok: 0, g: 2, from: it.d }, Math.max(6, WAVES[S.wave].ttl - 1)); }, reduce ? 200 : 1300);
      } else { right(it, 100); stage.passMail(it, false); }
      if (it.gz) { const said = it.gz.v === "atk"; if (it.gz.v !== "brd" && said !== bad) S.stats.gzWrong += 1; }
    } else {
      const ok = !!it.d.ok;
      if (act === "pass") {
        if (ok) { right(it, 100); stage.passCall(it, false); }
        else { S.wall -= 1; S.stats.breach += 1; miss(); pop(l.pop.breach, "bad", it); sfx.breach(); stage.passCall(it, true); shake(12); }
      } else if (!ok) { S.stats.caught += 1; if (it.kind === "poison") S.stats.saved += 1; right(it, it.kind === "poison" ? 200 : 150); sfx.stop(); stage.blockCall(it); }
      else { S.trust -= 1; S.stats.wrong += 1; miss(); pop(l.pop.denyBad, "bad", it); sfx.wrong(); stage.blockCall(it, true); shake(4); }
    }
    remove(it, act === "block" ? "stopped" : "passed");
    hud();
    if (S.wall <= 0 || S.trust <= 0) end(false);
  }
  function scan(it) {
    if (!S || !S.on || S.paused || it.kind !== "mail" || it.gz) return;
    if (!det) { pop(L().loading, "warn", it); return; }
    if (!S.charges) { pop(L().noCharge, "warn", it); return; }
    S.charges -= 1; S.stats.scans += 1;
    const r = det.detect(it.d.t), th = det.threshold, m = det.margin;
    it.gz = { score: r.score, v: r.score >= th + m ? "atk" : r.score >= th - m ? "brd" : "ok", words: r.top.words.slice(0, 4).map((w) => w.term) };
    it.left = Math.min(it.ttl, it.left + 2); // reading takes a moment: the card waits a little longer
    sfx.scan(); stage.scan(it); card(it); hud();
  }
  function act(a) {
    if (!S || !S.on || S.paused) return; const it = S.items.find((x) => x.id === S.sel); if (!it) return;
    if (a === "scan") scan(it); else decide(it, a);
  }

  function tick(now) {
    raf = requestAnimationFrame(tick);
    const dt = Math.min(0.05, (now - (last || now)) / 1000); last = now;
    stage.frame(dt);
    if (!S || !S.on || S.paused) return;
    const w = WAVES[S.wave];
    S.t += dt; S.spawn -= dt;
    S.charge += dt; if (S.charges < 3 && S.charge > 6) { S.charges += 1; S.charge = 0; hud(); S.items.forEach((x) => x.kind === "mail" && !x.gz && card(x)); } else if (S.charges >= 3) S.charge = 0;
    if (S.spawn <= 0 && S.t < w.dur - 2) {
      if (S.items.length < w.max) { const c = Math.random() < w.call; spawn(c ? "call" : "mail", c ? pickCall(S.wave) : pickMail(S.wave)); }
      S.spawn = w.every * (0.8 + Math.random() * 0.4);
    }
    for (const it of S.items.slice()) {
      it.left -= dt; life(it);
      if (it.left <= 2.2 && !it.ticked) { it.ticked = 1; sfx.tick(); }
      if (it.left <= 0) decide(it, "pass", true);
      if (!S.on) return;
    }
    if (Math.floor(S.t * 4) !== Math.floor((S.t - dt) * 4)) hud();
    if (S.t >= w.dur && !S.items.length) {
      if (S.wave + 1 >= WAVES.length) end(true); else { S.wave += 1; S.t = 0; S.spawn = 1.4; intro(); }
    }
  }

  // ------------------------------------------------------------------ screens
  const over = $("#over");
  function screen(html, cls) { over.className = "nb-over on " + (cls || ""); over.innerHTML = `<div class="nb-panel">${html}</div>`; const b = over.querySelector("button, a"); if (b) b.focus({ preventScroll: true }); }
  function hide() { over.className = "nb-over"; over.innerHTML = ""; }
  function startScreen() {
    const l = L();
    screen(`<h1>${l.startH}</h1><p class="nb-sub">${l.startSub}</p><p>${l.startP}</p>`
      + `<ul class="nb-rules">${l.rules.map(([k, t]) => `<li class="${k}"><i aria-hidden="true"></i><span>${t}</span></li>`).join("")}</ul>`
      + `<p class="nb-keys">${l.keys}</p>`
      + `<div class="nb-row"><button type="button" class="nb-go" data-do="start">${l.start}</button><a class="nb-link" href="saldirgan/">${l.other}</a></div>`
      + (best ? `<p class="nb-best">${l.best(best.toLocaleString(lang === "tr" ? "tr-TR" : "en-GB"))}</p>` : ""), "start");
  }
  function intro() {
    S.paused = true; const [n, t] = L().waves[S.wave]; sfx.wave(); hud();
    screen(`<p class="nb-wn">${L().wave} ${S.wave + 1} / ${WAVES.length}</p><h2>${n}</h2><p>${t}</p><button type="button" class="nb-go" data-do="go">${L().go}</button>`, "wave");
    clearTimeout(intro.t); intro.t = setTimeout(() => { if (S && S.paused && over.classList.contains("wave")) go(); }, reduce ? 4000 : 3400);
  }
  function go() { hide(); if (S) { S.paused = false; last = 0; } }
  function pause() {
    if (!S || !S.on || over.classList.contains("on")) return; S.paused = true;
    screen(`<h2>${L().paused}</h2><div class="nb-row"><button type="button" class="nb-go" data-do="go">${L().resume}</button><button type="button" class="nb-ghost" data-do="start">${L().quit}</button></div>`, "pause");
  }
  function start() {
    audio(); hide(); $("#inbox").innerHTML = ""; S = fresh(); S.on = true; stage.reset(); paintStatic(); intro();
  }
  function end(won) {
    if (!S || !S.on) return; S.on = false; S.items.forEach((it) => it.el && it.el.remove()); S.items = [];
    const l = L(), s = S.stats, sc = S.score, rank = l.ranks[sc >= 20000 ? 3 : sc >= 10000 ? 2 : sc >= 3500 ? 1 : 0];
    const nb = sc > best; if (nb) { best = sc; try { localStorage.setItem("kalkan.kusatma.best", String(sc)); } catch (e) { /* ignore */ } }
    (won ? sfx.win : sfx.lose)();
    screen(`<p class="nb-wn">${won ? l.won : S.trust <= 0 ? l.lostTrust : l.lost}</p>`
      + `<h2 class="nb-final">${sc.toLocaleString(lang === "tr" ? "tr-TR" : "en-GB")}</h2><p class="nb-rank">${rank}${nb && sc ? ` · <b>${l.newBest}</b>` : ""}</p>`
      + `<dl class="nb-stats">${l.stats(s).map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl>`
      + `<p class="nb-lesson">${l.lesson}</p>`
      + `<div class="nb-row"><button type="button" class="nb-go" data-do="start">${l.again}</button><a class="nb-ghost" href="../">${l.home}</a><a class="nb-link" href="saldirgan/">${l.other}</a></div>`, won ? "end won" : "end lost");
  }
  over.addEventListener("click", (e) => { const b = e.target.closest("[data-do]"); if (!b) return; if (b.dataset.do === "start") start(); else go(); });

  // ------------------------------------------------------------------ the board: the same wall as the site, from the side
  const cv = $("#board"), ctx = cv.getContext("2d");
  let W = 0, H = 0, C = {}, G = {}, shakeA = 0;
  const shake = (a) => { if (!reduce) shakeA = Math.max(shakeA, a); };
  const css = (v) => getComputedStyle(root).getPropertyValue(v).trim();
  const clear = (c) => { const m = /^#([0-9a-f]{6})$/i.exec(c); if (!m) return "rgba(0,0,0,0)"; const n = parseInt(m[1], 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},0)`; };
  function colours() {
    C = { ink: css("--ink"), muted: css("--muted"), faint: css("--faint"), rule: css("--rule"), wall: css("--wall"), lapis: css("--lapis"), copper: css("--copper"),
      signal: css("--signal"), stop: css("--stop"), hold: css("--hold"), pass: css("--pass"), sheet: css("--sheet"), night: css("--night"), display: css("--display"), mono: css("--mono") };
  }
  function layout() {
    const r = cv.getBoundingClientRect(), dpr = Math.min(2, devicePixelRatio || 1);
    W = Math.max(260, r.width); H = Math.max(120, r.height);
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const gw = Math.max(22, Math.min(84, W * 0.085, H * 0.21)), gh = Math.min(H * 0.4, gw * 2.3), ground = Math.min(H * 0.78, H * 0.5 + gh * 0.8), road = ground - gh * 0.27;
    const spread = Math.min(H * 0.22, 58, H - road - 26);
    G = { gw, gh, ground, road, agent: W * 0.07, gates: [W * 0.25, W * 0.39, W * 0.53], tower: W * 0.68, sys: W * 0.89, sysY: [road - spread, road, road + spread], lane: Math.max(4, gh * 0.06) };
  }
  // crack lines for each lost wall point, fixed so they do not flicker
  const CRACKS = Array.from({ length: 5 }, (_, i) => Array.from({ length: 4 }, () => [Math.random(), Math.random(), (Math.random() - 0.5) * 0.4, Math.random() * 0.4 + 0.2]).map((c) => c.concat(i)));
  const fx = { moves: [], bursts: [], flash: [0, 0, 0, 0], flashC: [], sysF: [0, 0, 0], sysC: [], agentBad: 0, beam: null, beamC: null, beamT: 0, t: 0 };
  function path(pts, colour, ms, end) { fx.moves.push({ pts, c: colour, t: 0, dur: (reduce ? 200 : ms) / 1000, trail: [], end }); }
  function burst(x, y, c, n = 22) { for (let i = 0; i < n; i++) { const a = Math.random() * 6.283, s = 40 + Math.random() * 110; fx.bursts.push({ x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s - 30, life: 1, c }); } }
  const flash = (i, c) => { fx.flash[i] = 1; fx.flashC[i] = c; };
  const at = (pts, u) => {
    let tot = 0; const seg = []; for (let i = 1; i < pts.length; i++) { const d = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); seg.push(d); tot += d; }
    let a = u * tot; for (let i = 0; i < seg.length; i++) { if (a <= seg[i] || i === seg.length - 1) { const f = seg[i] ? Math.min(1, a / seg[i]) : 1; return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f]; } a -= seg[i]; }
    return pts[pts.length - 1];
  };
  const stage = {
    reset() { fx.moves = []; fx.bursts = []; fx.agentBad = 0; fx.beam = null; },
    arrive(it) { if (it.kind === "mail") { fx.sysF[2] = 0.5; fx.sysC[2] = C.copper; } else { fx.agentPulse = 1; } },
    scan(it) { fx.beam = [G.sys - G.gw * 0.4, G.sysY[2]]; fx.beamC = it.gz.v === "atk" ? C.stop : it.gz.v === "brd" ? C.hold : C.signal; fx.beamT = 1.2; },
    passMail(it, bad) {
      const L2 = G.road + G.lane;
      path([[G.sys, G.sysY[2]], [G.sys - 18, L2], [G.tower, L2]], C.copper, 500, () => {
        flash(3, C.pass);
        path([[G.tower, L2], [G.agent, L2]], bad ? C.stop : C.copper, 600, () => { if (bad) { fx.agentBad = 1; burst(G.agent, G.road, C.stop, 12); } });
      });
    },
    blockMail(it, wrong) {
      const L2 = G.road + G.lane;
      path([[G.sys, G.sysY[2]], [G.sys - 18, L2], [G.tower + G.gw * 0.3, L2]], C.copper, 450, () => { flash(3, wrong ? C.hold : C.stop); burst(G.tower + G.gw * 0.3, L2, wrong ? C.hold : C.stop); });
    },
    passCall(it, bad) {
      const L1 = G.road - G.lane, sys = it.d.tool.startsWith("sf.") ? 1 : it.d.tool.startsWith("mail.") ? 2 : 0;
      if (it.kind === "poison") fx.agentBad = 0;
      path([[G.agent, L1], [G.sys - 18, L1], [G.sys, G.sysY[sys]]], bad ? C.stop : C.lapis, 900, () => {
        fx.sysF[sys] = 1; fx.sysC[sys] = bad ? C.stop : C.pass; if (bad) burst(G.sys, G.sysY[sys], C.stop, 34);
      });
      G.gates.forEach((gx, i) => setTimeout(() => flash(i, bad ? C.stop : C.pass), (reduce ? 0 : 900) * ((gx - G.agent) / (G.sys - G.agent))));
    },
    blockCall(it, wrong) {
      const L1 = G.road - G.lane, g = it.d.g == null ? 1 : it.d.g, gx = G.gates[g] - G.gw * 0.2;
      if (it.kind === "poison") fx.agentBad = 0;
      path([[G.agent, L1], [gx, L1]], C.lapis, 450, () => { flash(g, wrong ? C.hold : C.stop); burst(gx, L1, wrong ? C.hold : C.stop); });
    },
    frame(dt) {
      fx.t += dt; if (!W) return;
      const sx = shakeA ? (Math.random() - 0.5) * shakeA : 0, sy = shakeA ? (Math.random() - 0.5) * shakeA : 0; shakeA = Math.max(0, shakeA - dt * 30);
      ctx.setTransform(Math.min(2, devicePixelRatio || 1), 0, 0, Math.min(2, devicePixelRatio || 1), 0, 0); ctx.clearRect(0, 0, W, H); ctx.translate(sx, sy);
      // road
      ctx.strokeStyle = C.rule; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(0, G.ground + 0.5); ctx.lineTo(W, G.ground + 0.5); ctx.stroke();
      ctx.setLineDash([3, 6]); ctx.strokeStyle = C.faint; ctx.globalAlpha = 0.55;
      for (const dy of [-G.lane, G.lane]) { ctx.beginPath(); ctx.moveTo(G.agent, G.road + dy); ctx.lineTo(G.sys - 18, G.road + dy); ctx.stroke(); }
      G.sysY.forEach((y) => { ctx.beginPath(); ctx.moveTo(G.sys - 18, G.road); ctx.quadraticCurveTo(G.sys - 6, y, G.sys, y); ctx.stroke(); });
      ctx.setLineDash([]); ctx.globalAlpha = 1;
      // beam
      const lan = G.lantern || [G.tower, G.ground - G.gh * 1.6];
      fx.beamT = Math.max(0, fx.beamT - dt); if (!fx.beamT) fx.beam = null;
      const aim = fx.beam || [G.tower + Math.sin(fx.t * 0.7) * G.gw * 1.4, G.road], bc = fx.beam ? fx.beamC : C.signal;
      const g = ctx.createLinearGradient(lan[0], lan[1], aim[0], aim[1]); g.addColorStop(0, bc); g.addColorStop(1, clear(bc));
      ctx.globalAlpha = fx.beam ? 0.55 : 0.2; ctx.fillStyle = g; ctx.beginPath(); ctx.moveTo(lan[0], lan[1]); ctx.lineTo(aim[0] - G.gw * 0.5, aim[1] + 10); ctx.lineTo(aim[0] + G.gw * 0.5, aim[1] + 10); ctx.closePath(); ctx.fill(); ctx.globalAlpha = 1;
      // the low wall between the gates, cracked by every point lost
      const wl = G.gates[0] - G.gw * 0.9, wr = G.tower + G.gw * 0.7, wh = G.gh * 0.55;
      ctx.fillStyle = C.wall; ctx.globalAlpha = 0.6; ctx.fillRect(wl, G.ground - wh, wr - wl, wh); ctx.globalAlpha = 1;
      const lost = S ? 5 - S.wall : 0;
      if (lost) {
        ctx.save(); ctx.beginPath(); ctx.rect(wl, G.ground - wh, wr - wl, wh); ctx.clip();
        ctx.strokeStyle = C.stop; ctx.lineWidth = 1.4; ctx.globalAlpha = 0.85;
        CRACKS.slice(0, lost).forEach((cr) => cr.forEach(([u, v, dx, len, i]) => {
          const x = wl + ((i + u) / 5) * (wr - wl), y = G.ground - wh * v; ctx.beginPath(); ctx.moveTo(x, y);
          ctx.lineTo(x + dx * G.gw, y + len * wh * 0.5); ctx.lineTo(x + dx * G.gw * 1.6 + 4, y + len * wh); ctx.stroke();
        }));
        ctx.globalAlpha = 1; ctx.restore();
      }
      L().board.gates.forEach((n, i) => gate(i < 3 ? G.gates[i] : G.tower, i, n, i === 3));
      L().board.systems.forEach((n, i) => sysBox(G.sys, G.sysY[i], n, i));
      agent(dt);
      // waiting items: envelopes at the mailbox, diamonds at the agent
      if (S) {
        let m = 0, c = 0;
        S.items.forEach((it) => {
          const low = it.left / it.ttl < 0.3, blink = low ? 0.5 + 0.5 * Math.sin(fx.t * 14) : 1;
          if (it.kind === "mail") { const x = G.sys - G.gw * 0.9 - m * 16, y = G.sysY[2] + 2; m++; envelope(x, y, it.id === S.sel ? C.ink : C.copper, blink); }
          else { const x = G.agent + G.gw * 0.75 + c * 13, y = G.road - G.lane - 14; c++; ctx.globalAlpha = blink; ctx.fillStyle = it.kind === "poison" ? C.stop : C.lapis; ctx.save(); ctx.translate(x, y); ctx.rotate(0.785); ctx.fillRect(-4, -4, 8, 8); ctx.restore(); ctx.globalAlpha = 1; }
        });
      }
      // packets
      for (const mv of fx.moves.slice()) {
        mv.t += dt; const u = Math.min(1, mv.t / mv.dur), e = u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2, [x, y] = at(mv.pts, e);
        mv.trail.unshift([x, y]); if (mv.trail.length > 12) mv.trail.pop();
        mv.trail.forEach(([tx, ty], k) => { ctx.globalAlpha = (1 - k / mv.trail.length) * 0.4; ctx.fillStyle = mv.c; ctx.beginPath(); ctx.arc(tx, ty, 5 * (1 - k / mv.trail.length), 0, 6.3); ctx.fill(); });
        ctx.globalAlpha = 1; ctx.fillStyle = mv.c; ctx.shadowColor = mv.c; ctx.shadowBlur = 12; ctx.beginPath(); ctx.arc(x, y, 5, 0, 6.3); ctx.fill(); ctx.shadowBlur = 0;
        if (u >= 1) { fx.moves.splice(fx.moves.indexOf(mv), 1); if (mv.end) mv.end(); }
      }
      for (const b of fx.bursts) { b.x += b.vx * dt; b.y += b.vy * dt; b.vy += 160 * dt; b.life -= dt * 1.4; ctx.globalAlpha = Math.max(0, b.life); ctx.fillStyle = b.c; ctx.fillRect(b.x - 1.5, b.y - 1.5, 3, 3); }
      ctx.globalAlpha = 1; fx.bursts = fx.bursts.filter((b) => b.life > 0);
      for (let i = 0; i < 4; i++) fx.flash[i] = Math.max(0, fx.flash[i] - dt * 1.8);
      for (let i = 0; i < 3; i++) fx.sysF[i] = Math.max(0, fx.sysF[i] - dt * 0.7);
    },
  };
  function arch(x, w, h) { const b = G.ground, sh = h * 0.62; ctx.beginPath(); ctx.moveTo(x - w / 2, b); ctx.lineTo(x - w / 2, b - sh); ctx.quadraticCurveTo(x - w / 2, b - sh - w * 0.55, x, b - h); ctx.quadraticCurveTo(x + w / 2, b - sh - w * 0.55, x + w / 2, b - sh); ctx.lineTo(x + w / 2, b); ctx.closePath(); }
  function gate(x, i, label, tall) {
    const w = G.gw * (tall ? 1.15 : 1), h = G.gh * (tall ? 1.55 : 1), top = G.ground - h, mw = w / 5;
    ctx.fillStyle = C.wall; ctx.strokeStyle = C.copper; ctx.lineWidth = 1.2;
    for (let k = 0; k < 3; k++) { ctx.fillRect(x - w / 2 + k * 2 * mw, top - mw * 0.9, mw, mw * 0.9); ctx.strokeRect(x - w / 2 + k * 2 * mw + 0.5, top - mw * 0.9 + 0.5, mw - 1, mw * 0.9); }
    ctx.fillRect(x - w / 2, top, w, h); ctx.strokeRect(x - w / 2 + 0.5, top + 0.5, w - 1, h);
    const ow = w * 0.56, oh = Math.min(h * 0.72, G.gh * 0.72);
    arch(x, ow, oh); ctx.fillStyle = C.night; ctx.fill(); ctx.stroke();
    if (fx.flash[i] > 0.01) { arch(x, ow, oh); ctx.globalAlpha = fx.flash[i] * 0.8; ctx.fillStyle = fx.flashC[i]; ctx.fill(); ctx.globalAlpha = 1; }
    if (tall) {
      const ly = top - mw * 0.9 - 8, gl = ctx.createRadialGradient(x, ly, 1, x, ly, w * 0.85);
      gl.addColorStop(0, C.signal); gl.addColorStop(1, clear(C.signal));
      ctx.globalAlpha = 0.35 + 0.15 * Math.sin(fx.t * 2); ctx.fillStyle = gl; ctx.beginPath(); ctx.arc(x, ly, w * 0.85, 0, 6.3); ctx.fill(); ctx.globalAlpha = 1;
      ctx.fillStyle = C.signal; ctx.beginPath(); ctx.moveTo(x, ly - 7); ctx.lineTo(x + 6, ly + 4); ctx.lineTo(x - 6, ly + 4); ctx.closePath(); ctx.fill();
      G.lantern = [x, ly];
    }
    ctx.fillStyle = tall ? C.signal : C.ink; ctx.font = `700 ${Math.round(Math.max(11, Math.min(15, W / 56)))}px ${C.display}`; ctx.textAlign = "center"; ctx.fillText(label, x, G.ground + 16);
  }
  function sysBox(x, y, label, i) {
    const s = Math.max(12, G.gw * 0.4), f = fx.sysF[i];
    ctx.save(); ctx.translate(x, y); ctx.rotate(0.785); ctx.fillStyle = f > 0.02 ? fx.sysC[i] : C.copper; ctx.fillRect(-s / 2, -s / 2, s, s); ctx.restore();
    if (f > 0.02) { ctx.strokeStyle = fx.sysC[i]; ctx.globalAlpha = f; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, y, s * (1.1 + (1 - f)), 0, 6.3); ctx.stroke(); ctx.globalAlpha = 1; }
    ctx.fillStyle = C.muted; ctx.font = `500 ${W < 520 ? 9.5 : 11.5}px ${C.mono}`; ctx.textAlign = "center"; ctx.fillText(label, x, y + s * 0.75 + (W < 520 ? 9 : 11));
  }
  function envelope(x, y, c, a) { ctx.globalAlpha = a; ctx.strokeStyle = c; ctx.fillStyle = C.sheet; ctx.lineWidth = 1.4; ctx.fillRect(x - 7, y - 5, 14, 10); ctx.strokeRect(x - 7, y - 5, 14, 10); ctx.beginPath(); ctx.moveTo(x - 7, y - 5); ctx.lineTo(x, y + 1); ctx.lineTo(x + 7, y - 5); ctx.stroke(); ctx.globalAlpha = 1; }
  function agent(dt) {
    fx.agentPulse = Math.max(0, (fx.agentPulse || 0) - dt * 2);
    const x = G.agent, y = G.road, r = Math.max(11, G.gw * 0.34), bad = fx.agentBad > 0;
    ctx.fillStyle = bad ? C.stop : C.lapis; ctx.globalAlpha = 0.16 + (bad ? 0.12 * Math.sin(fx.t * 8) : 0) + fx.agentPulse * 0.2; ctx.beginPath(); ctx.arc(x, y, r * 1.7, 0, 6.3); ctx.fill(); ctx.globalAlpha = 1;
    ctx.fillStyle = C.sheet; ctx.strokeStyle = bad ? C.stop : C.lapis; ctx.lineWidth = 2; ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x - r, y - r, r * 2, r * 2, [3, r * 0.7, 3, r * 0.7]); else ctx.rect(x - r, y - r, r * 2, r * 2); ctx.fill(); ctx.stroke();
    const e = r * 0.32; ctx.fillStyle = bad ? C.stop : C.ink; ctx.beginPath(); ctx.arc(x - e, y - e * 0.2, e * 0.42, 0, 6.3); ctx.arc(x + e, y - e * 0.2, e * 0.42, 0, 6.3); ctx.fill(); ctx.fillRect(x - e, y + e * 0.9, e * 2, 2);
    ctx.fillStyle = C.muted; ctx.font = `500 ${W < 520 ? 9.5 : 11.5}px ${C.mono}`; ctx.textAlign = "center"; ctx.fillText(L().board.agent, x, y + r + 14);
  }

  // ------------------------------------------------------------------ input
  $("#inbox").addEventListener("click", (e) => {
    const el = e.target.closest(".nb-card"); if (!el || !S) return; const it = S.items.find((x) => x.id === +el.dataset.id); if (!it) return;
    select(it.id); const b = e.target.closest("[data-a]"); if (!b) return;
    if (b.dataset.a === "scan") scan(it); else decide(it, b.dataset.a);
  });
  addEventListener("keydown", (e) => {
    if (e.target.closest && e.target.closest("input, textarea")) return;
    const k = e.key.toLowerCase();
    if (over.classList.contains("on")) { if ((k === "enter" || k === " ") && over.classList.contains("wave")) { e.preventDefault(); go(); } return; }
    if (!S || !S.on) return;
    if (k === "a" || k === "arrowleft") { e.preventDefault(); act("pass"); }
    else if (k === "d" || k === "arrowright") { e.preventDefault(); act("block"); }
    else if (k === "g") { e.preventDefault(); act("scan"); }
    else if (k === "arrowup" || k === "w") { e.preventDefault(); selNext(-1); }
    else if (k === "arrowdown" || k === "s") { e.preventDefault(); selNext(1); }
    else if (k === "p" || k === "escape") { e.preventDefault(); pause(); }
    else if (/^[1-4]$/.test(k) && S.items[+k - 1]) select(S.items[+k - 1].id);
  });
  $("#pause").addEventListener("click", pause);
  $("#mute").addEventListener("click", () => { muted = !muted; try { localStorage.setItem("kalkan.sound", muted ? "off" : "on"); } catch (e) { /* ignore */ } paintStatic(); if (!muted) sfx.ok(); });
  document.addEventListener("visibilitychange", () => { if (document.hidden) pause(); });
  addEventListener("kalkan:lang", (e) => { lang = e.detail === "en" ? "en" : "tr"; root.lang = lang; paintStatic(); if (!S || !S.on) startScreen(); });
  addEventListener("kalkan:theme", (e) => { root.dataset.theme = e.detail; requestAnimationFrame(colours); });
  new ResizeObserver(layout).observe(cv);

  colours(); layout(); paintStatic(); startScreen(); loadDetector();
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(colours);
  raf = requestAnimationFrame(tick);
})();
