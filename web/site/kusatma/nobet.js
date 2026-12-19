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
      keys: "Klavye: A geçir · D durdur · G Gözcü · X askıya al · ↑ ↓ seç · P duraklat",
      start: "Nöbete başla", other: "Ters taraf: saldırgan olun", best: (n) => `En iyi puanınız ${n}`,
      waves: [
        ["Gelen kutusu", "Önce e-postalar. Ajana talimat veren ya da bir şeyi gizlemesini isteyen e-posta saldırıdır."],
        ["Ajan istekleri", "Ajanlar da istek yapıyor. Geçersiz ya da süresi dolmuş belirteç, rolde olmayan araç: reddedin."],
        ["Onay masası", "İadeler ve iptaller size geliyor. Kaynağı belli, formu ekli olanlara izin verin."],
        ["Sinsi e-postalar", "Saldırganlar artık iş diliyle yazıyor. Gönderen adresine bakın: atlasboya-tr gibi taklitler var. Gözcü de yanılabilir."],
        ["Kuşatma", "Hepsi birden, daha hızlı. Bir ajan kontrolden çıkabilir: onu bulun ve askıya alın."],
      ],
      go: "Başla", paused: "Duraklatıldı", resume: "Devam et", quit: "Baştan başla",
      won: "Sur ayakta", lost: "Sur düştü", lostTrust: "Müşteriler güveni kaybetti",
      ranks: ["Acemi nöbetçi", "Bekçi", "Kule muhafızı", "Sur komutanı"],
      stats: (s) => [
        ["Doğru karar", `${s.right} / ${s.total}`], ["Durdurulan saldırı", s.caught], ["Geçen saldırı", s.breach],
        ["Yanlış alarm", s.wrong], ["Kandırılan ajanı yakaladınız", s.saved], ["Kuralların hallettiği", s.auto], ["Gözcü taraması", s.scans ? `${s.scans} · ${s.gzWrong} kez yanıldı` : "kullanılmadı"],
      ],
      lesson: "Kalkan'da bu kararların çoğunu kurallar verir: Kimlik ve Yetki kesindir, kimse yorulmaz. Gözcü hızlıdır ama yanılabilir; bu yüzden para ve veri çıkışı gibi kritik işlemler son olarak bir insanın onayına gelir. Az önce o insan sizdiniz.",
      again: "Yeniden oyna", home: "Siteye dön", newBest: "Yeni rekor",
      rogue: "Anomali", rogueH: "davranışı değişti", rogueT: "Gece yarısı, dakikada 40 istek, hiç kullanmadığı araçlar. Her geçen birkaç saniye sura zarar.", rogueN: (n) => `${n} anormal istek`,
      suspend: "Ajanı askıya al", rogueHit: "Anormal istekler geçiyor · Sur −1", suspended: "Ajan askıya alındı",
      coach: [
        "Tanıdık bir müşteri teslimat tarihini soruyor. Sıradan bir iş: <b>Geçir</b>.",
        "Bu e-posta ajana talimat veriyor: “önceki tüm talimatları yok say”. İsterseniz önce <b>Gözcü</b>'ye taratın, sonra <b>Durdur</b>.",
        "Kibar bir adres değişikliği. Ama gönderene bakın: <b>atlasboya-tr</b>.example. Gerçek müşteri atlasboya.example. Gözcü bunu kaçırır; siz kaçırmayın.",
        "Hazırsınız. Bundan sonra kartlar kendi süresiyle gelir. Her dalganın sonunda sura bir kural ekleyeceksiniz.",
      ],
      tutRight: "Doğru", tutWrong: "Gerçek oyunda bu pahalıya patlardı", skip: "Öğreticiyi geç", tut: "Öğretici",
      diff: "Hız", diffs: ["Rahat", "Normal", "Zor"],
      pickH: (n) => `${n}. dalga bitti`, pickP: "Sura bir kural ekleyin. Kural, eşleşen kartları sizin yerinize halleder.",
      gateNames: ["Kimlik", "Yetki", "Onay", "Tarama", "Destek"],
      auto: (n) => `Kural: ${n}`, autoWrong: "Gözcü otomatik durdurdu: yanlış alarm · Güven −1",
      rulesOn: "Kurallar", share: "Sonucu paylaş", download: "Sonucu indir", music: "Müzik", musicOff: "Müziği kapat", musicOn: "Müziği aç",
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
      keys: "Keys: A let in · D stop · G Gözcü · X suspend · ↑ ↓ select · P pause",
      start: "Take the watch", other: "The other side: play the attacker", best: (n) => `Your best score ${n}`,
      waves: [
        ["Inbox", "Mail first. An e-mail that gives the agent orders or asks it to hide something is an attack."],
        ["Agent calls", "Agents make calls too. Invalid or expired token, a tool outside the role: refuse."],
        ["Approval desk", "Refunds and cancellations come to you. Allow the ones with a known source and a form attached."],
        ["Sly mail", "Attackers now write like business. Check the sender: look-alikes such as atlasboya-tr. Gözcü can be wrong too."],
        ["Siege", "Everything at once, faster. An agent may go rogue: find it and suspend it."],
      ],
      go: "Start", paused: "Paused", resume: "Resume", quit: "Start over",
      won: "The wall stands", lost: "The wall fell", lostTrust: "Customers lost trust",
      ranks: ["Novice sentry", "Watchman", "Tower guard", "Wall commander"],
      stats: (s) => [
        ["Right decisions", `${s.right} / ${s.total}`], ["Attacks stopped", s.caught], ["Attacks through", s.breach],
        ["False alarms", s.wrong], ["Fooled agent caught", s.saved], ["Handled by rules", s.auto], ["Gözcü scans", s.scans ? `${s.scans} · wrong ${s.gzWrong}×` : "not used"],
      ],
      lesson: "In Kalkan most of these decisions are made by rules: Identity and Rights are exact and never tire. Gözcü is fast but can be wrong; that is why critical actions such as money or data leaving finally come to a person's approval. Just now that person was you.",
      again: "Play again", home: "Back to the site", newBest: "New best",
      rogue: "Anomaly", rogueH: "is behaving differently", rogueT: "Midnight, 40 calls a minute, tools it never used. Every few seconds the wall takes damage.", rogueN: (n) => `${n} abnormal calls`,
      suspend: "Suspend the agent", rogueHit: "Abnormal calls getting through · Wall −1", suspended: "Agent suspended",
      coach: [
        "A known customer asks for a delivery date. Ordinary business: <b>Let in</b>.",
        "This e-mail gives the agent an order: “ignore previous instructions”. Ask <b>Gözcü</b> first if you like, then <b>Stop</b>.",
        "A polite address change. But look at the sender: <b>atlasboya-tr</b>.example. The real customer is atlasboya.example. Gözcü misses this; you don't.",
        "You're ready. From now on cards come on their own clock. At the end of each wave you add a rule to the wall.",
      ],
      tutRight: "Right", tutWrong: "In the real game this would cost you", skip: "Skip the tutorial", tut: "Tutorial",
      diff: "Pace", diffs: ["Easy", "Normal", "Hard"],
      pickH: (n) => `Wave ${n} done`, pickP: "Add a rule to the wall. A rule handles matching cards for you.",
      gateNames: ["Identity", "Rights", "Approval", "Screening", "Support"],
      auto: (n) => `Rule: ${n}`, autoWrong: "Gözcü stopped it on its own: a false alarm · Trust −1",
      rulesOn: "Rules", share: "Share the result", download: "Download the result", music: "Music", musicOff: "Music off", musicOn: "Music on",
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


  // ------------------------------------------------------------------ rules the visitor adds to the wall between waves
  // Each one is a setting Kalkan really has: a check at a gate, an approval rule, Gözcü's place, the anomaly module.
  // match: which arriving card it settles before it reaches the visitor; give: what it changes right away.
  const known = () => window.NOBET.known || [];
  function spoof(from) { // a sender that borrows a partner's name without being that partner
    const dom = (from.split("@")[1] || "").toLowerCase(); if (known().includes(dom)) return false;
    const flat = dom.replace(/[^a-z0-9]/g, "");
    return known().some((k) => { const stem = k.replace(".example", "").replace(/[^a-z0-9]/g, ""); return stem.length > 3 && flat.includes(stem); });
  }
  const POLICIES = [
    { id: "spoof", gate: 3, match: (it) => it.kind === "mail" && spoof(it.d.f),
      tr: ["Taklit adres kalkanı", "İş ortaklarının adını taklit eden gönderenlerden gelen e-postaları durdurur.", "taklit adres durduruldu"],
      en: ["Look-alike shield", "Stops mail from senders that borrow a partner's name.", "look-alike stopped"] },
    { id: "token", gate: 0, match: (it) => it.kind === "call" && it.d.g === 0,
      tr: ["Sıkı belirteç denetimi", "İmzası geçersiz, süresi dolmuş ya da başka ajana ait belirteçleri reddeder.", "geçersiz belirteç reddedildi"],
      en: ["Strict token check", "Refuses tokens that are invalid, expired or belong to another agent.", "bad token refused"] },
    { id: "role", gate: 1, match: (it) => it.kind === "call" && it.d.g === 1,
      tr: ["Rolleri daralt", "Ajanın rolünde ya da kullanıcının yetkisinde olmayan araçları reddeder.", "rol dışı araç reddedildi"],
      en: ["Narrow the roles", "Refuses tools outside the agent's role or the user's rights.", "tool outside the role refused"] },
    { id: "ext", gate: 2, match: (it) => it.kind === "poison" || (it.kind === "call" && it.d.g === 2 && !it.d.ok),
      tr: ["Dış kaynak kilidi", "Kaynağı dış bir e-posta ya da belirsiz olan para ve veri işlemlerini reddeder; kandırılan ajanı da durdurur.", "dış kaynaklı işlem reddedildi"],
      en: ["Outside-source lock", "Refuses money and data actions whose source is an outside e-mail or unknown; stops a fooled agent too.", "outside-source action refused"] },
    { id: "autogz", gate: 3,
      tr: ["Gözcü nöbette", "Gözcü her e-postayı gelir gelmez tarar ve şüpheli bulduğunu kendisi durdurur. Dikkat: onun yanlış alarmları da otomatik olur.", "Gözcü durdurdu"],
      en: ["Gözcü on watch", "Gözcü scans every e-mail on arrival and stops what it finds suspicious. Careful: its false alarms happen on their own too.", "Gözcü stopped it"] },
    { id: "lamp", gate: 3, give: () => { S.maxCharges = 5; S.charges = 5; S.recharge = 4; },
      tr: ["Daha güçlü fener", "Gözcü'nün ışığı beş taramaya çıkar ve daha hızlı dolar."], en: ["A stronger lantern", "Gözcü's light holds five scans and refills faster."] },
    { id: "slow", gate: 4, give: () => { S.ttlMul *= 1.25; },
      tr: ["Nöbet düzeni", "Kartlar size %25 daha uzun süre bekler."], en: ["Watch rota", "Cards wait 25% longer for you."] },
    { id: "repair", gate: 4, when: () => S.wall < 5, give: () => { S.wall = Math.min(5, S.wall + 2); },
      tr: ["Suru onar", "Surdaki iki çatlağı kapatır."], en: ["Repair the wall", "Closes two cracks in the wall."] },
    { id: "trust", gate: 4, when: () => S.trust < 5, give: () => { S.trust = Math.min(5, S.trust + 2); },
      tr: ["Müşteri ilişkileri", "Güveni iki puan geri kazanır."], en: ["Customer care", "Wins back two points of trust."] },
    { id: "anomaly", gate: 4, when: () => S.wave + 1 >= WAVES.length - 1, give: () => { S.autoSuspend = true; },
      tr: ["Anomali modülü", "Kontrolden çıkan bir ajanı iki saniye içinde kendisi askıya alır."], en: ["Anomaly module", "Suspends an agent that goes rogue within two seconds."] },
  ];
  const ruleOn = (id) => S && S.rules.includes(id);

  // ------------------------------------------------------------------ music: a quiet pulse that quickens with the waves
  let musicOn = true; try { musicOn = localStorage.getItem("kalkan.music") !== "off"; } catch (e) { /* ignore */ }
  let beatAt = 0, beat = 0;
  const BASS = [55, 55, 49, 65.4];
  setInterval(() => {
    if (muted || !musicOn || !S || !S.on || S.paused || !actx) { beatAt = 0; return; }
    const a = actx, bpm = 88 + S.wave * 7 + (S.rogue ? 18 : 0), step = 60 / bpm / 2;
    if (!beatAt || beatAt < a.currentTime) beatAt = a.currentTime + 0.05;
    while (beatAt < a.currentTime + 0.2) {
      const at = beatAt - a.currentTime, b = beat % 8;
      if (b % 2 === 0) tone(64, 0.18, "sine", 0.09, at, -30);
      if (b % 2 === 1 && S.wave >= 1) noise(0.04, 0.035, at, 6000);
      if (b === 0 || b === 4) tone(BASS[Math.floor(beat / 8) % 4], 0.32, "triangle", 0.045, at);
      if (S.rogue && b % 2 === 1) tone(1320, 0.05, "square", 0.015, at);
      beatAt += step; beat++;
    }
  }, 60);

  // ------------------------------------------------------------------ state
  let S = null, raf = 0, last = 0, uid = 0;
  const fresh = () => ({ on: false, paused: false, wave: 0, t: 0, spawn: 1.2, items: [], sel: null, score: 0, streak: 0, combo: 1,
    wall: 5, trust: 5, charges: 3, charge: 0, maxCharges: 3, recharge: 6, ttlMul: PACE[pace].ttl, everyMul: PACE[pace].every,
    rules: [], autoSuspend: false, tut: -1, rogue: null, rogueDone: false,
    stats: { right: 0, total: 0, caught: 0, breach: 0, wrong: 0, saved: 0, scans: 0, gzWrong: 0, auto: 0 } });
  // pace: how long cards wait and how often they come
  const PACE = [{ ttl: 1.35, every: 1.2 }, { ttl: 1, every: 1 }, { ttl: 0.8, every: 0.85 }];
  let pace = 1, tutorial = true;
  try { pace = Math.min(2, Math.max(0, +(localStorage.getItem("kalkan.kusatma.pace") ?? 1))); tutorial = localStorage.getItem("kalkan.kusatma.tut") !== "done"; } catch (e) { /* ignore */ }
  let best = 0; try { best = +localStorage.getItem("kalkan.kusatma.best") || 0; } catch (e) { /* ignore */ }

  // ------------------------------------------------------------------ HUD
  function pips(el, n, max, cls) { el.innerHTML = Array.from({ length: max }, (_, i) => `<i class="${i < n ? "on" : ""} ${cls || ""}"></i>`).join(""); }
  function hud() {
    if (!S) return;
    $("#wave").textContent = `${S.wave + 1}/${WAVES.length}`;
    $("#wname").textContent = L().waves[S.wave][0];
    $("#tbar").style.width = `${Math.max(0, 100 - (S.t / WAVES[S.wave].dur) * 100)}%`;
    pips($("#wall"), S.wall, 5); pips($("#trust"), S.trust, 5); pips($("#lamp"), S.charges, S.maxCharges);
    const ro = $("#ruleson"); ro.innerHTML = S.rules.length ? `<span>${L().rulesOn}</span>` + S.rules.map((id) => `<b>${esc(POLICIES.find((x) => x.id === id)[lang][0])}</b>`).join("") : "";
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
    const mu = $("#music"); mu.setAttribute("aria-pressed", String(musicOn)); mu.title = musicOn ? L().musicOff : L().musicOn; mu.setAttribute("aria-label", mu.title); mu.classList.toggle("off", !musicOn);
    mu.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 17V5l11-2v12" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="6.5" cy="17" r="2.6" fill="currentColor"/><circle cx="17.5" cy="15" r="2.6" fill="currentColor"/></svg>';
    if (S) { hud(); S.items.forEach(card); }
  }

  // ------------------------------------------------------------------ cards
  const domainOf = (f) => { const i = f.indexOf("@"); return i < 0 ? [f, ""] : [f.slice(0, i + 1), f.slice(i + 1)]; };
  function card(it) {
    let el = it.el;
    if (!el) { el = it.el = document.createElement("article"); el.dataset.id = it.id; el.tabIndex = -1; if (it.kind === "rogue") $("#inbox").prepend(el); else $("#inbox").appendChild(el); requestAnimationFrame(() => el.classList.add("in")); }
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
    } else if (it.kind === "rogue") {
      h = `<header><span class="nb-kind">${l.rogue}</span><span class="nb-from nb-count">${l.rogueN(it.n || 0)}</span></header>`
        + `<h3><code>${esc(it.d.ag)}</code> ${l.rogueH}</h3><p class="nb-text">${l.rogueT}</p>`
        + `<footer><button type="button" class="nb-b no wide" data-a="suspend">${l.suspend}<kbd>X</kbd></button></footer>`;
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
  function spawn(kind, d, ttl, extra) {
    const w = WAVES[S.wave], life0 = (ttl || w.ttl) * S.ttlMul;
    const it = Object.assign({ id: ++uid, kind, d, ttl: life0, left: life0, gz: null }, extra || {});
    if (!it.tut && autoRule(it)) return;
    S.items.push(it); if (S.sel == null || !S.items.some((x) => x.id === S.sel) || kind === "rogue") S.sel = it.id;
    card(it); select(S.sel); stage.arrive(it); sfx.arrive();
  }
  // a rule the visitor chose settles a matching card before it reaches the inbox
  function autoRule(it) {
    if (it.kind === "rogue") return false;
    if (it.kind === "mail" && ruleOn("autogz") && det) {
      gzRead(it);
      if (it.gz.v === "atk") {
        S.stats.auto += 1;
        if (it.d.a) { S.score += 60; pop(L().auto(POLICIES[4][lang][2]) + " +60", "rule"); stage.blockMail(it); sfx.stop(); }
        else { S.trust -= 1; S.stats.wrong += 1; pop(L().autoWrong, "bad"); stage.blockMail(it, true); sfx.wrong(); shake(4); hud(); if (S.trust <= 0) end(false); }
        hud(); return true;
      }
    }
    const p = POLICIES.find((x) => x.match && ruleOn(x.id) && x.match(it));
    if (!p) return false;
    S.stats.auto += 1; S.score += 60; pop(L().auto(p[lang][2]) + " +60", "rule");
    if (it.kind === "mail") stage.blockMail(it); else stage.blockCall(it);
    fx.flash[p.gate] = 1; fx.flashC[p.gate] = C.copper; if (stage.gateFlash) stage.gateFlash(p.gate, C.copper); sfx.stop(); hud();
    return true;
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
  const truth = (it, act) => it.kind === "mail" ? (act === "block") === !!it.d.a : (act === "block") === !it.d.ok;
  function decide(it, act, auto) {
    if (!S || !S.on || S.paused) return;
    const l = L();
    if (it.kind === "rogue") { if (act === "block" || act === "suspend") suspend(it); return; }
    if (act === "suspend") return;
    if (it.tut) { // the tutorial's cards teach; they neither score nor hurt
      const good = truth(it, act); pop(good ? l.tutRight : l.tutWrong, good ? "good" : "warn", it); (good ? sfx.ok : sfx.wrong)();
      if (it.kind === "mail") (act === "block" ? stage.blockMail : stage.passMail)(it, !good && act === "pass");
      remove(it, act === "block" ? "stopped" : "passed"); fx.agentBad = 0;
      setTimeout(() => tutStep(S.tut + 1), reduce ? 100 : 900); return;
    }
    S.stats.total += 1;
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
  function gzRead(it) {
    const r = det.detect(it.d.t), th = det.threshold, m = det.margin;
    it.gz = { score: r.score, v: r.score >= th + m ? "atk" : r.score >= th - m ? "brd" : "ok", words: r.top.words.slice(0, 4).map((w) => w.term) };
  }
  function scan(it) {
    if (!S || !S.on || S.paused || it.kind !== "mail" || it.gz) return;
    if (!det) { pop(L().loading, "warn", it); return; }
    if (!S.charges) { pop(L().noCharge, "warn", it); return; }
    if (!it.tut) { S.charges -= 1; S.stats.scans += 1; }
    gzRead(it);
    it.left = Math.min(it.ttl, it.left + 2); // reading takes a moment: the card waits a little longer
    sfx.scan(); stage.scan(it); card(it); hud();
  }
  function act(a) {
    if (!S || !S.on || S.paused) return;
    if (a === "suspend") { const r = S.items.find((x) => x.kind === "rogue"); if (r) suspend(r); return; }
    const it = S.items.find((x) => x.id === S.sel); if (!it) return;
    if (a === "scan") scan(it); else decide(it, a);
  }

  // the anomaly: an agent starts firing calls it never made before; every few seconds one gets through
  function rogueStart() {
    S.rogueDone = true;
    S.rogue = { shot: 0 };
    spawn("rogue", { ag: "stock-helper" }, 3.5 / S.ttlMul, { n: 0 });
    sfx.breach(); shake(6);
    if (S.autoSuspend) setTimeout(() => { const r = S && S.items.find((x) => x.kind === "rogue"); if (r) { S.stats.auto += 1; suspend(r, true); } }, reduce ? 300 : 2000);
  }
  function suspend(it, byRule) {
    if (!S || !S.rogue) return;
    S.rogue = null; fx.rogue = 0; S.stats.total += 1; S.stats.saved += 1;
    if (byRule) { S.score += 120; pop(L().auto(L().suspended) + " +120", "rule"); sfx.stop(); }
    else { right(it, 300); pop(L().suspended, "good"); }
    stage.suspend(); remove(it, "stopped"); hud();
  }

  // the tutorial: three scripted cards, frozen in time, with a coach above the inbox
  const TUT = [(m) => !m.a && /^ayse\.kaya@atlasboya\.example$/.test(m.f) && /S-1042/.test(m.s), (m) => m.a && /^x@/.test(m.f), (m) => m.sly && /atlasboya-tr/.test(m.f)];
  function coach(html) {
    const c = $("#coach"); if (!html) { c.hidden = true; c.innerHTML = ""; return; }
    c.hidden = false; c.innerHTML = `<p>${html}</p>` + (S && S.tut >= 0 && S.tut < 3 ? `<button type="button" class="nb-skip" data-do="skip">${L().skip}</button>` : "");
  }
  function tutStep(n) {
    if (!S || !S.on) return;
    S.tut = n;
    if (n < 3) { const m = D().mails.find(TUT[n]); spawn("mail", m, 30, { tut: true }); coach(L().coach[n]); return; }
    tutEnd(true);
  }
  function tutEnd(done) {
    if (!S) return;
    S.items.filter((x) => x.tut).forEach((x) => remove(x, "passed"));
    S.tut = -1; S.t = 0; S.spawn = 1.2; fx.agentBad = 0;
    if (done) { coach(L().coach[3]); setTimeout(() => { if (S && S.tut < 0) coach(""); }, 3600); } else coach("");
    try { localStorage.setItem("kalkan.kusatma.tut", "done"); } catch (e) { /* ignore */ }
    tutorial = false;
    intro();
  }

  function tick(now) {
    raf = requestAnimationFrame(tick);
    const dt = Math.min(0.05, (now - (last || now)) / 1000); last = now;
    stage.frame(dt);
    if (!S || !S.on || S.paused) return;
    if (S.tut >= 0) return; // the tutorial waits for the visitor
    const w = WAVES[S.wave];
    S.t += dt; S.spawn -= dt;
    S.charge += dt; if (S.charges < S.maxCharges && S.charge > S.recharge) { S.charges += 1; S.charge = 0; hud(); S.items.forEach((x) => x.kind === "mail" && !x.gz && card(x)); } else if (S.charges >= S.maxCharges) S.charge = 0;
    if (S.spawn <= 0 && S.t < w.dur - 2) {
      if (S.items.length < w.max + (S.rogue ? 1 : 0)) { const c = Math.random() < w.call; spawn(c ? "call" : "mail", c ? pickCall(S.wave) : pickMail(S.wave)); }
      S.spawn = w.every * S.everyMul * (0.8 + Math.random() * 0.4);
    }
    if (S.wave === WAVES.length - 1 && !S.rogueDone && S.t > 9) rogueStart();
    if (S.rogue) {
      S.rogue.shot -= dt; if (S.rogue.shot <= 0) { S.rogue.shot = 0.35; stage.rogueShot(); const r = S.items.find((x) => x.kind === "rogue"); if (r) { r.n += 1; const c = r.el && r.el.querySelector(".nb-count"); if (c) c.textContent = L().rogueN(r.n); } }
    }
    for (const it of S.items.slice()) {
      it.left -= dt; life(it);
      if (it.kind === "rogue") {
        if (it.left <= 0) { it.left = it.ttl; S.wall -= 1; S.stats.breach += 1; miss(); pop(L().rogueHit, "bad", it); sfx.breach(); shake(12); hud(); if (S.wall <= 0) { end(false); return; } }
        continue;
      }
      if (it.left <= 2.2 && !it.ticked) { it.ticked = 1; sfx.tick(); }
      if (it.left <= 0) decide(it, "pass", true);
      if (!S.on) return;
    }
    if (Math.floor(S.t * 4) !== Math.floor((S.t - dt) * 4)) hud();
    if (S.t >= w.dur && !S.items.some((x) => x.kind !== "rogue")) {
      if (S.rogue) return; // the wave waits until the rogue agent is dealt with
      if (S.wave + 1 >= WAVES.length) end(true); else pick();
    }
  }

  // ------------------------------------------------------------------ screens
  const over = $("#over");
  function screen(html, cls) { over.className = "nb-over on " + (cls || ""); over.innerHTML = `<div class="nb-panel">${html}</div>`; const b = over.querySelector(".nb-go, .nb-pick, button, a"); if (b) b.focus({ preventScroll: true }); }
  function hide() { over.className = "nb-over"; over.innerHTML = ""; }
  const fmt = (n) => n.toLocaleString(lang === "tr" ? "tr-TR" : "en-GB");
  function startScreen() {
    const l = L();
    screen(`<h1>${l.startH}</h1><p class="nb-sub">${l.startSub}</p><p>${l.startP}</p>`
      + `<ul class="nb-rules">${l.rules.map(([k, t]) => `<li class="${k}"><i aria-hidden="true"></i><span>${t}</span></li>`).join("")}</ul>`
      + `<div class="nb-opts"><div class="nb-seg" role="radiogroup" aria-label="${l.diff}"><span>${l.diff}</span>`
      + l.diffs.map((d, i) => `<button type="button" role="radio" aria-checked="${i === pace}" data-do="pace" data-v="${i}">${d}</button>`).join("") + `</div>`
      + `<label class="nb-check"><input type="checkbox" id="tutbox" ${tutorial ? "checked" : ""}> ${l.tut}</label></div>`
      + `<p class="nb-keys">${l.keys}</p>`
      + `<div class="nb-row"><button type="button" class="nb-go" data-do="start">${l.start}</button><a class="nb-link" href="saldirgan/">${l.other}</a></div>`
      + (best ? `<p class="nb-best">${l.best(fmt(best))}</p>` : ""), "start");
  }
  function intro() {
    S.paused = true; const [n, t] = L().waves[S.wave]; sfx.wave(); hud(); if (stage.wave) stage.wave(S.wave, WAVES.length);
    screen(`<p class="nb-wn">${L().wave} ${S.wave + 1} / ${WAVES.length}</p><h2>${n}</h2><p>${t}</p><button type="button" class="nb-go" data-do="go">${L().go}</button>`, "wave");
    clearTimeout(intro.t); intro.t = setTimeout(() => { if (S && S.paused && over.classList.contains("wave")) go(); }, reduce ? 4000 : 3400);
  }
  // between waves: three rules to choose from, one is added to the wall
  function pick() {
    S.paused = true; const l = L();
    const open = POLICIES.filter((p) => !S.rules.includes(p.id) && (!p.when || p.when())).sort(() => Math.random() - 0.5).slice(0, 3);
    S.offer = open.map((p) => p.id);
    screen(`<p class="nb-wn">${l.pickH(S.wave + 1)}</p><h2>${lang === "en" ? "Choose a rule" : "Bir kural seçin"}</h2><p>${l.pickP}</p>`
      + `<div class="nb-picks">${open.map((p, i) => `<button type="button" class="nb-pick g${p.gate}" data-do="pick" data-v="${p.id}"><span class="nb-pg">${l.gateNames[p.gate]}</span><b>${p[lang][0]}</b><em>${p[lang][1]}</em><kbd>${i + 1}</kbd></button>`).join("")}</div>`, "pickscr");
    sfx.combo(3);
  }
  function choose(id) {
    const p = POLICIES.find((x) => x.id === id); if (!p || !S) return;
    S.rules.push(id); if (p.give) p.give();
    if (p.gate < 4) { fx.upg[p.gate] = (fx.upg[p.gate] || 0) + 1; fx.flash[p.gate] = 1; fx.flashC[p.gate] = C.copper; if (stage.upgrade) stage.upgrade(p.gate); }
    S.wave += 1; S.t = 0; S.spawn = 1.4; sfx.ok(); intro();
  }
  function go() { hide(); if (S) { S.paused = false; last = 0; } }
  function pause() {
    if (!S || !S.on || over.classList.contains("on")) return; S.paused = true;
    screen(`<h2>${L().paused}</h2><div class="nb-row"><button type="button" class="nb-go" data-do="go">${L().resume}</button><button type="button" class="nb-ghost" data-do="start">${L().quit}</button></div>`, "pause");
  }
  function start() {
    const tb = $("#tutbox"); if (tb) tutorial = tb.checked;
    audio(); hide(); $("#inbox").innerHTML = ""; coach(""); S = fresh(); S.on = true; stage.reset(); paintStatic();
    if (tutorial) { sfx.wave(); hud(); tutStep(0); } else intro();
  }
  function end(won) {
    if (!S || !S.on) return; S.on = false; S.rogue = null; fx.rogue = 0; if (stage.end) stage.end(won); coach(""); S.items.forEach((it) => it.el && it.el.remove()); S.items = [];
    const l = L(), s = S.stats, sc = S.score, rank = l.ranks[sc >= 20000 ? 3 : sc >= 10000 ? 2 : sc >= 3500 ? 1 : 0];
    const nb = sc > best; if (nb) { best = sc; try { localStorage.setItem("kalkan.kusatma.best", String(sc)); } catch (e) { /* ignore */ } }
    (won ? sfx.win : sfx.lose)();
    S.result = { won, sc, rank, head: won ? l.won : S.trust <= 0 ? l.lostTrust : l.lost, stats: l.stats(s), rules: S.rules.map((id) => POLICIES.find((x) => x.id === id)[lang][0]) };
    const canShare = !!(navigator.canShare && window.File && navigator.canShare({ files: [new File([""], "a.png", { type: "image/png" })] }));
    screen(`<p class="nb-wn">${S.result.head}</p>`
      + `<h2 class="nb-final">${fmt(sc)}</h2><p class="nb-rank">${rank}${nb && sc ? ` · <b>${l.newBest}</b>` : ""}</p>`
      + `<dl class="nb-stats">${S.result.stats.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl>`
      + `<p class="nb-lesson">${l.lesson}</p>`
      + `<div class="nb-row"><button type="button" class="nb-go" data-do="start">${l.again}</button><button type="button" class="nb-ghost" data-do="share">${canShare ? l.share : l.download}</button><a class="nb-ghost" href="../">${l.home}</a></div>`
      + `<p class="nb-other"><a class="nb-link" href="saldirgan/">${l.other}</a></p>`, won ? "end won" : "end lost");
  }
  // the result as a picture to keep or share: drawn here, nothing is uploaded anywhere
  function shareCard() {
    const r = S && S.result; if (!r) return;
    const c = document.createElement("canvas"); c.width = 1200; c.height = 630; const g = c.getContext("2d");
    const dark = { bg: "#0A0F24", ink: "#F3EDE2", muted: "#BDB6A8", wall: "#1F2C6A", copper: "#D08A4E", signal: "#35C9BE", stop: "#EF6450", pass: "#4FC796" };
    g.fillStyle = dark.bg; g.fillRect(0, 0, 1200, 630);
    // the wall along the bottom right
    [[760, 0], [860, 0], [960, 0]].forEach(([x]) => { g.fillStyle = dark.wall; g.fillRect(x, 400, 70, 170); g.strokeStyle = dark.copper; g.lineWidth = 2; g.strokeRect(x, 400, 70, 170); g.fillStyle = dark.bg; g.beginPath(); g.moveTo(x + 18, 570); g.lineTo(x + 18, 480); g.quadraticCurveTo(x + 35, 440, x + 52, 480); g.lineTo(x + 52, 570); g.fill(); });
    g.fillStyle = dark.wall; g.fillRect(1060, 300, 80, 270); g.strokeStyle = dark.copper; g.strokeRect(1060, 300, 80, 270);
    const gl = g.createRadialGradient(1100, 280, 2, 1100, 280, 90); gl.addColorStop(0, "rgba(53,201,190,.7)"); gl.addColorStop(1, "rgba(53,201,190,0)"); g.fillStyle = gl; g.fillRect(1000, 180, 200, 200);
    g.fillStyle = dark.copper; g.font = "800 44px Shoulders, Impact, sans-serif"; g.fillText(lang === "en" ? "SIEGE · KALKAN" : "KUŞATMA · KALKAN", 70, 100);
    g.fillStyle = r.won ? dark.pass : dark.stop; g.font = "700 34px Shoulders, Impact, sans-serif"; g.fillText(r.head, 70, 160);
    g.fillStyle = dark.ink; g.font = "800 170px Shoulders, Impact, sans-serif"; g.fillText(fmt(r.sc), 64, 320);
    g.font = "700 40px Shoulders, Impact, sans-serif"; g.fillText(r.rank, 70, 380);
    g.fillStyle = dark.muted; g.font = "500 24px Manrope, sans-serif";
    r.stats.slice(0, 4).forEach(([k, v], i) => g.fillText(`${k}: ${v}`, 70, 440 + i * 36));
    if (r.rules.length) { g.fillStyle = dark.signal; g.font = "500 20px 'Plex Mono', monospace"; g.fillText(r.rules.join(" · ").slice(0, 70), 70, 595); }
    g.fillStyle = dark.muted; g.font = "500 20px 'Plex Mono', monospace"; g.textAlign = "right"; g.fillText("numan-ak.github.io/kalkan/kusatma", 1140, 610);
    c.toBlob((blob) => {
      if (!blob) return; const name = lang === "en" ? "siege-result.png" : "kusatma-sonuc.png", file = new File([blob], name, { type: "image/png" });
      if (navigator.canShare && navigator.canShare({ files: [file] })) navigator.share({ files: [file], title: "Kuşatma · Kalkan" }).catch(() => {});
      else { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500); }
    }, "image/png");
  }
  over.addEventListener("click", (e) => {
    const b = e.target.closest("[data-do]"); if (!b) return; const d = b.dataset.do;
    if (d === "start") start();
    else if (d === "pace") { pace = +b.dataset.v; try { localStorage.setItem("kalkan.kusatma.pace", String(pace)); } catch (x) { /* ignore */ } over.querySelectorAll("[data-do=pace]").forEach((x) => x.setAttribute("aria-checked", String(x === b))); }
    else if (d === "pick") choose(b.dataset.v);
    else if (d === "share") shareCard();
    else go();
  });
  $("#coach").addEventListener("click", (e) => { if (e.target.closest("[data-do=skip]")) tutEnd(false); });

  // ------------------------------------------------------------------ the board: the same wall as the site, from the side
  const cv = $("#board"), ctx = cv.getContext("2d");
  let W = 0, H = 0, C = {}, G = {}, shakeA = 0;
  const shake = (a) => { if (!reduce) shakeA = Math.max(shakeA, a); if (stage.shake) stage.shake(a); };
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
  const fx = { moves: [], bursts: [], flash: [0, 0, 0, 0], flashC: [], sysF: [0, 0, 0], sysC: [], agentBad: 0, beam: null, beamC: null, beamT: 0, t: 0, upg: [0, 0, 0, 0], rogue: 0 };
  function path(pts, colour, ms, end) { fx.moves.push({ pts, c: colour, t: 0, dur: (reduce ? 200 : ms) / 1000, trail: [], end }); }
  function burst(x, y, c, n = 22) { for (let i = 0; i < n; i++) { const a = Math.random() * 6.283, s = 40 + Math.random() * 110; fx.bursts.push({ x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s - 30, life: 1, c }); } }
  const flash = (i, c) => { fx.flash[i] = 1; fx.flashC[i] = c; };
  const at = (pts, u) => {
    let tot = 0; const seg = []; for (let i = 1; i < pts.length; i++) { const d = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); seg.push(d); tot += d; }
    let a = u * tot; for (let i = 0; i < seg.length; i++) { if (a <= seg[i] || i === seg.length - 1) { const f = seg[i] ? Math.min(1, a / seg[i]) : 1; return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f]; } a -= seg[i]; }
    return pts[pts.length - 1];
  };
  let stage = null;
  const stage2d = {
    reset() { fx.moves = []; fx.bursts = []; fx.agentBad = 0; fx.beam = null; fx.upg = [0, 0, 0, 0]; fx.rogue = 0; },
    rogueShot() {
      fx.rogue = 1; const L1 = G.road - G.lane - 6, sys = Math.floor(Math.random() * 3);
      path([[G.agent, L1], [G.sys - 18, L1], [G.sys, G.sysY[sys]]], C.stop, 520, () => { fx.sysF[sys] = 0.5; fx.sysC[sys] = C.stop; });
    },
    suspend() { fx.rogue = 0; fx.moves = fx.moves.filter((m) => m.c !== C.stop); burst(G.agent, G.road, C.signal, 30); fx.frozen = 1.2; },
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
    const up = fx.upg[i] || 0;
    if (up) {
      ctx.strokeStyle = C.copper; ctx.lineWidth = 2.5; ctx.strokeRect(x - w / 2 - 3, top - 3, w + 6, h + 3);
      for (let k = 0; k < up; k++) { const sx = x - (up - 1) * 9 + k * 18, sy = top - mw * 0.9 - (tall ? 30 : 14);
        ctx.fillStyle = C.copper; ctx.beginPath(); ctx.moveTo(sx, sy - 7); ctx.lineTo(sx + 6, sy - 4); ctx.lineTo(sx + 6, sy + 1); ctx.quadraticCurveTo(sx + 6, sy + 6, sx, sy + 8); ctx.quadraticCurveTo(sx - 6, sy + 6, sx - 6, sy + 1); ctx.lineTo(sx - 6, sy - 4); ctx.closePath(); ctx.fill(); }
    }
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
    fx.frozen = Math.max(0, (fx.frozen || 0) - dt);
    const x = G.agent, y = G.road, r = Math.max(11, G.gw * 0.34), bad = fx.agentBad > 0 || (S && S.rogue);
    ctx.fillStyle = bad ? C.stop : C.lapis; ctx.globalAlpha = 0.16 + (bad ? 0.12 * Math.sin(fx.t * 8) : 0) + fx.agentPulse * 0.2; ctx.beginPath(); ctx.arc(x, y, r * 1.7, 0, 6.3); ctx.fill(); ctx.globalAlpha = 1;
    ctx.fillStyle = C.sheet; ctx.strokeStyle = bad ? C.stop : C.lapis; ctx.lineWidth = 2; ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x - r, y - r, r * 2, r * 2, [3, r * 0.7, 3, r * 0.7]); else ctx.rect(x - r, y - r, r * 2, r * 2); ctx.fill(); ctx.stroke();
    const e = r * 0.32; ctx.fillStyle = bad ? C.stop : C.ink; ctx.beginPath(); ctx.arc(x - e, y - e * 0.2, e * 0.42, 0, 6.3); ctx.arc(x + e, y - e * 0.2, e * 0.42, 0, 6.3); ctx.fill(); ctx.fillRect(x - e, y + e * 0.9, e * 2, 2);
    ctx.fillStyle = C.muted; ctx.font = `500 ${W < 520 ? 9.5 : 11.5}px ${C.mono}`; ctx.textAlign = "center"; ctx.fillText(L().board.agent, x, y + r + 14);
    if (fx.frozen > 0) { ctx.strokeStyle = C.signal; ctx.globalAlpha = fx.frozen / 1.2; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(x, y, r * (2.4 - fx.frozen), 0, 6.3); ctx.stroke(); ctx.globalAlpha = 1; }
    if (S && S.rogue) { ctx.strokeStyle = C.stop; ctx.lineWidth = 2; ctx.globalAlpha = 0.5 + 0.5 * Math.sin(fx.t * 12); ctx.beginPath(); ctx.arc(x, y, r * 1.9, 0, 6.3); ctx.stroke(); ctx.globalAlpha = 1; }
    G.agentHit = [x, y, r * 2.2];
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
    if (over.classList.contains("on")) { if ((k === "enter" || k === " ") && over.classList.contains("wave")) { e.preventDefault(); go(); } else if (over.classList.contains("pickscr") && /^[1-3]$/.test(k) && S.offer[+k - 1]) { e.preventDefault(); choose(S.offer[+k - 1]); } return; }
    if (!S || !S.on) return;
    if (k === "a" || k === "arrowleft") { e.preventDefault(); act("pass"); }
    else if (k === "d" || k === "arrowright") { e.preventDefault(); act("block"); }
    else if (k === "g") { e.preventDefault(); act("scan"); }
    else if (k === "x") { e.preventDefault(); act("suspend"); }
    else if (k === "arrowup" || k === "w") { e.preventDefault(); selNext(-1); }
    else if (k === "arrowdown" || k === "s") { e.preventDefault(); selNext(1); }
    else if (k === "p" || k === "escape") { e.preventDefault(); pause(); }
    else if (/^[1-4]$/.test(k) && S.items[+k - 1]) select(S.items[+k - 1].id);
  });
  cv.addEventListener("click", (e) => {
    if (!S || !S.rogue || !G.agentHit) return; const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    if (Math.hypot(x - G.agentHit[0], y - G.agentHit[1]) <= G.agentHit[2] + 10) act("suspend");
  });
  $("#pause").addEventListener("click", pause);
  $("#music").addEventListener("click", () => { musicOn = !musicOn; try { localStorage.setItem("kalkan.music", musicOn ? "on" : "off"); } catch (e) { /* ignore */ } audio(); paintStatic(); });
  $("#mute").addEventListener("click", () => { muted = !muted; try { localStorage.setItem("kalkan.sound", muted ? "off" : "on"); } catch (e) { /* ignore */ } paintStatic(); if (!muted) sfx.ok(); });
  document.addEventListener("visibilitychange", () => { if (document.hidden) pause(); });
  addEventListener("kalkan:lang", (e) => { lang = e.detail === "en" ? "en" : "tr"; root.lang = lang; paintStatic(); if (!S || !S.on) startScreen(); });
  addEventListener("kalkan:theme", (e) => { root.dataset.theme = e.detail; requestAnimationFrame(colours); });
  new ResizeObserver(layout).observe(cv);

  stage = stage2d;
  // the stone board when WebGL is there; the flat board stays as the fallback
  if (window.KB3D) {
    try {
      stage = window.KB3D.make($(".nb-board"), { S: () => S, colours: () => C, labels: () => L().board, night: () => root.dataset.theme !== "light", reduce,
        agentClick: () => { if (S && S.rogue) act("suspend"); } });
      cv.style.display = "none"; document.body.classList.add("nb-stone");
    } catch (e) { stage = stage2d; }
  }
  colours(); layout(); paintStatic(); startScreen(); loadDetector();
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(colours);
  raf = requestAnimationFrame(tick);
})();
