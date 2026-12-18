/* Inside Kalkan: the architecture as a diagram you can click. Every box opens what that part does, where it
   lives in the code and how it was checked. The lines carry the direction of the data; a slow tour walks
   through the parts until the visitor picks one. */
(function () {
  const root = document.getElementById("arch");
  if (!root) return;
  const svg = root.querySelector("svg"), panel = root.querySelector(".arch-panel");
  const lang = () => (document.documentElement.lang || "en").startsWith("tr") ? "tr" : "en";

  // x, y, w, h in a 1000 x 560 box
  const N = {
    agent:     { b: [16, 196, 150, 96], ext: 1 },
    endpoint:  { b: [236, 196, 96, 96] },
    auth:      { b: [340, 196, 96, 96] },
    rbac:      { b: [444, 196, 96, 96] },
    approval:  { b: [548, 196, 96, 96] },
    connector: { b: [652, 196, 96, 96] },
    screen:    { b: [652, 330, 96, 70] },
    audit:     { b: [236, 430, 170, 74] },
    anomaly:   { b: [416, 430, 150, 74] },
    dashboard: { b: [576, 430, 172, 74] },
    systems:   { b: [822, 196, 162, 96], ext: 1 },
    gozcu:     { b: [822, 330, 162, 70], ext: 1 },
    admin:     { b: [822, 430, 162, 74], ext: 1 },
  };
  const E = [ // from, to, kind (req: request path, res: answer path, log: to the audit log, ctl: control)
    ["agent", "endpoint", "req"], ["endpoint", "auth", "req"], ["auth", "rbac", "req"], ["rbac", "approval", "req"], ["approval", "connector", "req"],
    ["connector", "systems", "req"], ["systems", "screen", "res"], ["screen", "gozcu", "ctl"], ["screen", "agent", "res"],
    ["auth", "audit", "log"], ["rbac", "audit", "log"], ["approval", "audit", "log"], ["screen", "audit", "log"],
    ["audit", "anomaly", "ctl"], ["anomaly", "dashboard", "ctl"], ["approval", "dashboard", "ctl"], ["dashboard", "admin", "ctl"],
  ];
  const T = {
    en: {
      kalkan: "Kalkan",
      name: { agent: "AI agent", endpoint: "MCP endpoint", auth: "Identity", rbac: "Rights", approval: "Approval", connector: "Connectors", screen: "Screening",
              audit: "Audit log", anomaly: "Anomaly module", dashboard: "Dashboard", systems: "ERP · Salesforce · Mail", gozcu: "Gözcü", admin: "Administrator" },
      sub: { agent: "MCP client", endpoint: "JSON-RPC 2.0", auth: "Ed25519 token", rbac: "agent ∩ user", approval: "a person", connector: "bulkheads", screen: "tool output",
             audit: "append only", anomaly: "IF + LSTM", dashboard: "React", systems: "enterprise systems", gozcu: "injection detector", admin: "decides" },
      text: {
        agent: "Any MCP client. It carries a token signed with Ed25519 that names the agent and the person it acts for; without one nothing happens.",
        endpoint: "One JSON-RPC 2.0 endpoint over HTTP. Messages are checked against the protocol, arguments against each tool's schema, and every agent has a call budget.",
        auth: "Verifies the token's signature, expiry, audience and issuer on every call. A token signed with any other key is refused before anything else runs.",
        rbac: "The effective right is the agent's role intersected with the person's roles, per tool, operation and object type, with record limits. Policies live in the database, every version is kept, and the editor shows what a change would change before it is saved.",
        approval: "Critical actions such as cancelling an order are held. The agent waits on a Server-Sent Events stream with progress; an administrator approves or rejects in the dashboard; undecided requests expire.",
        connector: "Each system has its own connector with a timeout and a bulkhead, so one slow system cannot stall the rest: a mock ERP, a mock mailbox and Salesforce over its REST API.",
        screen: "Every free-text string in a tool's answer goes to Gözcü before the agent sees it. A flagged field is replaced, the administrator gets an alert with the detector's reasons, and if the detector is down the gateway fails closed.",
        audit: "Every decision is written once. Personal data is masked at the single write point, and in PostgreSQL the database itself refuses updates and deletes.",
        anomaly: "Scores the log per agent and person with an Isolation Forest and an LSTM over call sequences. When both find the behaviour abnormal the pair is suspended until an administrator lifts it.",
        dashboard: "Served by the gateway with a personal log-in and a strict CSP: overview, live traffic, approvals, alerts with reasons, suspensions, the audit log and the policy editor.",
        systems: "The enterprise systems the agent works with. They never see the agent's token or anything the gateway refused.",
        gozcu: "A separate service: a TF-IDF and SVM stage over the text and its two-sentence segments, and a MiniLM stage for the texts close to the threshold. Turkish and English.",
        admin: "The person who decides on held actions, reads the alerts, lifts suspensions and edits policies.",
      },
      where: "In the code", proof: "Checked by", tour: "Touring the parts; pick one to stop.",
      code: { agent: "scripts/demo_client.py", endpoint: "gateway/server.py, gateway/jsonrpc.py", auth: "gateway/auth.py, gateway/tokens.py", rbac: "gateway/policy.py, gateway/policy_store.py", approval: "gateway/approval.py",
              connector: "connectors/", screen: "gateway/screening.py", audit: "gateway/audit.py", anomaly: "anomaly/", dashboard: "dashboard/src/", systems: "connectors/salesforce/", gozcu: "github.com/numan-ak/gozcu", admin: "scripts/add_admin.py" },
      check: { agent: "the end-to-end experiment with a real model agent", endpoint: "tests/test_mcp_endpoint.py and the load test: 15 ms p95 with 50 agents", auth: "forged and expired tokens in the penetration test (55/55 stopped)",
               rbac: "16 of 16 attempts to mail data out stopped in the experiment", approval: "16 of 16 cancellations held and rejected", connector: "tests/test_audit_and_router.py, tests/test_salesforce.py",
               screen: "61 of 64 attacks removed in the experiment", audit: "tests/test_storage.py on SQLite and PostgreSQL", anomaly: "62 of 64 abnormal scenarios caught, 0.095 false alerts per agent per day",
               dashboard: "the online usability study", systems: "tests/test_salesforce.py", gozcu: "measured in its own repository", admin: "the dashboard's approval flow" },
    },
    tr: {
      kalkan: "Kalkan",
      name: { agent: "Yapay zekâ ajanı", endpoint: "MCP uç noktası", auth: "Kimlik", rbac: "Yetki", approval: "Onay", connector: "Bağlayıcılar", screen: "Tarama",
              audit: "Denetim kaydı", anomaly: "Anomali modülü", dashboard: "Yönetim paneli", systems: "ERP · Salesforce · Posta", gozcu: "Gözcü", admin: "Yönetici" },
      sub: { agent: "MCP istemcisi", endpoint: "JSON-RPC 2.0", auth: "Ed25519 belirteci", rbac: "ajan ∩ kullanıcı", approval: "bir kişi", connector: "bölmeler", screen: "araç çıktısı",
             audit: "yalnızca ekleme", anomaly: "IF + LSTM", dashboard: "React", systems: "şirket sistemleri", gozcu: "enjeksiyon dedektörü", admin: "karar verir" },
      text: {
        agent: "Herhangi bir MCP istemcisi. Ajanı ve adına çalıştığı kişiyi belirten, Ed25519 ile imzalı bir belirteç taşır; belirteç yoksa hiçbir şey olmaz.",
        endpoint: "HTTP üzerinden tek bir JSON-RPC 2.0 uç noktası. Mesajlar protokole, argümanlar her aracın şemasına göre denetlenir, her ajanın bir çağrı bütçesi vardır.",
        auth: "Her çağrıda belirtecin imzasını, süresini, hedef kitlesini ve yayıncısını doğrular. Başka bir anahtarla imzalanmış belirteç, başka hiçbir şey çalışmadan reddedilir.",
        rbac: "Geçerli yetki, ajanın rolüyle kişinin rollerinin kesişimidir; araç, işlem ve nesne türü bazında, kayıt sınırlarıyla. Politikalar veritabanında durur, her sürüm saklanır, düzenleyici kaydetmeden önce değişikliğin neyi değiştireceğini gösterir.",
        approval: "Sipariş iptali gibi kritik işlemler bekletilir. Ajan ilerleme bildirimli bir Server-Sent Events akışında bekler, yönetici panelden onaylar ya da reddeder, karar verilmeyen istekler süresi dolunca düşer.",
        connector: "Her sistemin zaman aşımı ve bölmesi olan kendi bağlayıcısı vardır, yavaş bir sistem diğerlerini durduramaz: örnek ERP, örnek posta kutusu ve REST API üzerinden Salesforce.",
        screen: "Araç cevabındaki her serbest metin, ajan görmeden önce Gözcü'ye gider. İşaretlenen alan değiştirilir, yöneticiye dedektörün gerekçeleriyle uyarı düşer; dedektör çalışmıyorsa geçit güvenli tarafta kalır.",
        audit: "Her karar bir kez yazılır. Kişisel veriler tek yazma noktasında maskelenir, PostgreSQL'de güncelleme ve silmeyi veritabanının kendisi reddeder.",
        anomaly: "Kaydı ajan ve kişi bazında, Isolation Forest ve çağrı dizileri üzerinde bir LSTM ile puanlar. İkisi de davranışı olağan dışı bulursa ikili, yönetici kaldırana kadar askıya alınır.",
        dashboard: "Geçidin sunduğu, kişisel girişli ve sıkı CSP'li panel: genel bakış, canlı trafik, onaylar, gerekçeli uyarılar, askıya almalar, denetim kaydı ve politika düzenleyici.",
        systems: "Ajanın çalıştığı şirket sistemleri. Ajanın belirtecini ve geçidin reddettiği hiçbir şeyi görmezler.",
        gozcu: "Ayrı bir servis: metin ve ikişer cümlelik parçaları üzerinde TF-IDF ve SVM aşaması, eşiğe yakın metinler için MiniLM aşaması. Türkçe ve İngilizce.",
        admin: "Bekletilen işlemlere karar veren, uyarıları okuyan, askıları kaldıran ve politikaları düzenleyen kişi.",
      },
      where: "Kodda", proof: "Nasıl doğrulandı", tour: "Parçalar sırayla gösteriliyor; durdurmak için birini seçin.",
      code: null,
      check: { agent: "gerçek bir model ajanla uçtan uca deney", endpoint: "tests/test_mcp_endpoint.py ve yük testi: 50 ajanla p95 15 ms", auth: "sızma testinde sahte ve süresi geçmiş belirteçler (55/55 durduruldu)",
               rbac: "deneyde veri dışarı postalama girişimlerinin 16'sı 16'sı durdu", approval: "16 iptalin 16'sı bekletilip reddedildi", connector: "tests/test_audit_and_router.py, tests/test_salesforce.py",
               screen: "deneyde 64 saldırının 61'i ayıklandı", audit: "SQLite ve PostgreSQL üzerinde tests/test_storage.py", anomaly: "64 olağan dışı senaryonun 62'si yakalandı, ajan başına günde 0,095 yanlış uyarı",
               dashboard: "çevrim içi kullanılabilirlik çalışması", systems: "tests/test_salesforce.py", gozcu: "kendi deposunda ölçüldü", admin: "panelin onay akışı" },
    },
  };
  T.tr.code = T.en.code;

  const NS = "http://www.w3.org/2000/svg";
  const el = (n, a, p) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };
  const center = (k) => { const [x, y, w, h] = N[k].b; return [x + w / 2, y + h / 2]; };
  function edgePoint(k, tx, ty) { // where the line from the centre towards (tx, ty) leaves the box
    const [x, y, w, h] = N[k].b, [cx, cy] = center(k), dx = tx - cx, dy = ty - cy;
    const s = Math.min(Math.abs((w / 2) / (dx || 1e-9)), Math.abs((h / 2) / (dy || 1e-9)));
    return [cx + dx * s, cy + dy * s];
  }
  let sel = null, tour = true, tourTimer = 0;
  const order = ["agent", "endpoint", "auth", "rbac", "approval", "connector", "systems", "screen", "gozcu", "audit", "anomaly", "dashboard", "admin"];

  function build() {
    const L = T[lang()];
    svg.innerHTML = "";
    el("defs", {}, svg).innerHTML = `<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 10 5 0 10z" fill="currentColor"/></marker>`;
    const box = el("rect", { x: 212, y: 150, width: 560, height: 380, rx: 22, class: "a-kalkan" }, svg);
    const t = el("text", { x: 232, y: 180, class: "a-title" }, svg); t.textContent = L.kalkan;
    const lines = el("g", {}, svg);
    for (const [a, b, kind] of E) {
      const [ax, ay] = center(a), [bx, by] = center(b);
      let p0 = edgePoint(a, bx, by), p1 = edgePoint(b, ax, ay), d;
      if (a === "screen" && b === "agent") { // the answer goes back under the pipeline
        const [sx, sy] = [N.screen.b[0], N.screen.b[1] + 35], [gx, gy] = [N.agent.b[0] + 75, N.agent.b[1] + 96];
        d = `M${sx} ${sy} L${gx + 30} ${sy} Q${gx} ${sy} ${gx} ${gy + 6}`;
      } else if (a === "systems" && b === "screen") {
        const sx = N.systems.b[0] + 40, sy = N.systems.b[1] + 96, ex = N.screen.b[0] + 96, ey = N.screen.b[1] + 35;
        d = `M${sx} ${sy} L${sx} ${ey} L${ex + 4} ${ey}`;
      } else d = `M${p0[0]} ${p0[1]} L${p1[0]} ${p1[1]}`;
      el("path", { d, class: `a-line ${kind}`, "data-a": a, "data-b": b, "marker-end": kind === "log" ? "" : "url(#ah)" }, lines);
    }
    for (const k in N) {
      const [x, y, w, h] = N[k].b;
      const g = el("g", { class: "a-node" + (N[k].ext ? " ext" : ""), tabindex: 0, role: "button", "data-k": k, "aria-label": L.name[k] }, svg);
      el("rect", { x, y, width: w, height: h, rx: 12 }, g);
      const n = el("text", { x: x + w / 2, y: y + h / 2 - 3, class: "a-name" }, g); n.textContent = L.name[k];
      const s = el("text", { x: x + w / 2, y: y + h / 2 + 15, class: "a-sub" }, g); s.textContent = L.sub[k];
      g.addEventListener("click", () => { stopTour(); pick(k); });
      g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); stopTour(); pick(k); } });
      g.addEventListener("mouseenter", () => { if (!tour) hover(k); });
      g.addEventListener("mouseleave", () => { if (!tour) hover(sel); });
    }
    pick(sel || "screen", true);
  }
  function hover(k) {
    svg.querySelectorAll(".a-node").forEach((g) => g.classList.toggle("on", g.dataset.k === k));
    svg.querySelectorAll(".a-line").forEach((p) => p.classList.toggle("on", p.dataset.a === k || p.dataset.b === k));
  }
  function pick(k, quiet) {
    sel = k; hover(k);
    const L = T[lang()];
    panel.innerHTML = `<h3>${L.name[k]}</h3><p>${L.text[k]}</p><dl><dt>${L.where}</dt><dd><code>${L.code[k]}</code></dd><dt>${L.proof}</dt><dd>${L.check[k]}</dd></dl>`
      + (tour ? `<p class="a-tour">${L.tour}</p>` : "");
    if (!quiet) panel.animate?.([{ opacity: 0.2, transform: "translateY(6px)" }, { opacity: 1, transform: "none" }], { duration: 260, easing: "cubic-bezier(.2,.8,.2,1)" });
  }
  function stopTour() { tour = false; clearInterval(tourTimer); }
  function startTour() {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let i = order.indexOf(sel); tourTimer = setInterval(() => { i = (i + 1) % order.length; pick(order[i]); }, 4200);
  }
  build();
  new IntersectionObserver((es) => { if (es[0].isIntersecting && tour && !tourTimer) startTour(); }, { threshold: 0.4 }).observe(svg);
  new MutationObserver(() => build()).observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
})();
