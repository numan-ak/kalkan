/* Kalkan site navigator: one bar shared by the overview, the admin panel demo, the recorded run and the
   user study, so a visitor can always move between them. Each page loads it as the first thing in <body>:

     <script src="../nav.js" data-page="playground" data-root="../" data-controls="lang theme"></script>

   The bar keeps the same view-transition name on every page, so with cross-document view transitions the
   bar stays put and its marker slides to the new page while the content changes underneath. Language and
   theme follow <html lang> and <html data-theme>; the buttons only ask the page to switch (kalkan:lang and
   kalkan:theme events), so each page keeps owning its own text. Inside an iframe (the study embeds the
   panel) the bar is not drawn. */
(function () {
  var me = document.currentScript;
  if (window.top !== window.self || !me) return;
  var page = me.dataset.page || "home", root = me.dataset.root || "./";
  var controls = (me.dataset.controls || "").split(/\s+/);
  var H = 52;

  var T = {
    en: { home: "Overview", game: "Siege", panel: "Admin panel", playground: "Recorded run", study: "User study",
          lang: "Türkçe", theme: "Switch light or dark", nav: "Kalkan site", demo: "demo" },
    tr: { home: "Genel bakış", game: "Kuşatma", panel: "Yönetim paneli", playground: "Kayıtlı akış", study: "Kullanıcı testi",
          lang: "English", theme: "Açık ya da koyu tema", nav: "Kalkan sitesi", demo: "demo" },
  };
  var PAGES = [["home", ""], ["game", "kusatma/"], ["panel", "panel/"], ["playground", "playground/"], ["study", "study/"]];

  // the bar's own faces, so it looks the same on pages that do not load IBM Plex themselves (the panel)
  var LAT = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2212";
  var EXT = "U+0100-02AF,U+1E00-1E9F,U+20A0-20C0,U+2C60-2C7F,U+A720-A7FF";
  var faces = [["KN Sans", 500, "manrope"], ["KN Wall", 700, "big-shoulders-display"], ["Plex Mono", 500, "ibm-plex-mono"]]
    .map(function (f) {
      return [["latin", LAT], ["latin-ext", EXT]].map(function (r) {
        return '@font-face{font-family:"' + f[0] + '";font-weight:' + f[1] + ';font-display:swap;src:url(' + root + "fonts/" + f[2] + "-" + r[0] + "-" + f[1] + '-normal.woff2) format("woff2");unicode-range:' + r[1] + "}";
      }).join("\n");
    }).join("\n");
  var css = [
    faces,
    ':root{--kn-h:' + H + 'px}',
    '.kn{position:fixed;inset:0 0 auto 0;height:var(--kn-h);z-index:2147483000;display:flex;align-items:center;gap:6px;',
    ' padding:0 max(14px,calc((100vw - 1240px)/2));font:500 14px/1 "KN Sans",system-ui,-apple-system,"Segoe UI",sans-serif;',
    ' color:var(--kn-muted);background:var(--kn-bg);border-bottom:1px solid var(--kn-rule);',
    ' -webkit-backdrop-filter:saturate(1.4) blur(14px);backdrop-filter:saturate(1.4) blur(14px);view-transition-name:kalkan-nav;',
    ' --kn-bg:rgba(243,237,226,.88);--kn-ink:#121735;--kn-muted:#4B4F69;--kn-rule:#DDD2BF;--kn-shield:#1B2A6B;--kn-signal:#11867D;--kn-copper:#B4632A;--kn-hover:rgba(180,99,42,.08);--kn-solid:#F3EDE2}',
    '.kn.dark{--kn-bg:rgba(10,15,36,.84);--kn-ink:#F3EDE2;--kn-muted:#BDB6A8;--kn-rule:#26305A;--kn-shield:#5B78E6;--kn-signal:#35C9BE;--kn-copper:#D08A4E;--kn-hover:rgba(208,138,78,.1);--kn-solid:#0A0F24}',
    '.kn *{box-sizing:border-box}',
    '.kn a,.kn button{color:inherit;text-decoration:none;font:inherit}',
    '.kn .kn-mark{display:flex;align-items:center;gap:9px;color:var(--kn-ink);font:700 22px/1 "KN Wall","Arial Narrow",system-ui,sans-serif;letter-spacing:.04em;margin-right:12px;flex:none}',
    '.kn .kn-mark svg{width:22px;height:26px;view-transition-name:kalkan-shield}',
    '.kn ul{display:flex;gap:2px;margin:0;padding:0;list-style:none;overflow-x:auto;scrollbar-width:none;min-width:0}',
    '.kn ul::-webkit-scrollbar{display:none}',
    '.kn li a{position:relative;display:block;padding:10px 12px;border-radius:8px;white-space:nowrap}',
    '.kn li a:hover{color:var(--kn-ink);background:var(--kn-hover)}',
    '.kn li a[aria-current=page]{color:var(--kn-ink)}',
    '.kn .kn-ind{position:absolute;left:12px;right:12px;bottom:-9px;height:2px;border-radius:2px;background:var(--kn-copper);view-transition-name:kalkan-nav-marker}',
    '.kn .kn-tail{margin-left:auto;display:flex;gap:8px;align-items:center;flex:none;padding-left:8px}',
    '.kn .kn-btn{border:1px solid var(--kn-rule);background:transparent;border-radius:7px;height:30px;min-width:34px;padding:0 9px;cursor:pointer;',
    ' color:var(--kn-muted);font:500 12.5px/1 "Plex Mono",ui-monospace,Consolas,monospace;display:inline-flex;align-items:center;justify-content:center}',
    '.kn .kn-btn:hover{color:var(--kn-ink);border-color:var(--kn-muted)}',
    '.kn .kn-gh{padding:6px 4px;color:var(--kn-muted)} .kn .kn-gh:hover{color:var(--kn-ink)}',
    '.kn a:focus-visible,.kn button:focus-visible{outline:2px solid var(--kn-shield);outline-offset:2px}',
    'body{padding-top:var(--kn-h)} html{scroll-padding-top:calc(var(--kn-h) + 12px)}',
    '.kn .kn-menu{display:none;align-items:center;gap:6px;border:1px solid var(--kn-rule);background:transparent;color:var(--kn-ink);border-radius:7px;height:32px;padding:0 10px;font:600 13.5px/1 "KN Sans",system-ui,sans-serif;cursor:pointer}',
    '.kn .kn-menu svg{width:12px;height:12px;transition:transform .2s}',
    '.kn.open .kn-menu svg{transform:rotate(180deg)}',
    '@media (max-width:760px){.kn .kn-mark span{display:none}.kn .kn-gh{display:none}.kn li a{padding:10px 9px}}',
    '@media (max-width:640px){.kn .kn-menu{display:inline-flex}.kn ul{display:none;position:fixed;top:calc(var(--kn-h) - 1px);left:0;right:0;flex-direction:column;gap:0;padding:6px 10px 10px;background:var(--kn-solid);border-bottom:1px solid var(--kn-rule);box-shadow:0 24px 48px -16px rgba(0,0,0,.55)}',
    '.kn.open ul{display:flex}.kn li a{padding:13px 10px;font-size:15px}.kn .kn-ind{left:10px;right:auto;width:22px;bottom:4px}}',
    /* the panel is a full height app with a sticky sidebar: give it the room under the bar */
    'html.kn-panel body{box-sizing:border-box;height:100%}',
    'html.kn-panel .side{top:var(--kn-h)!important;height:calc(100vh - var(--kn-h))!important}',
    /* page changes: the bar holds still, the page underneath slides a little and fades */
    '::view-transition-old(root){animation:kn-out .22s cubic-bezier(.4,0,1,1) both}',
    '::view-transition-new(root){animation:kn-in .34s cubic-bezier(.2,.8,.2,1) both}',
    '::view-transition-group(kalkan-nav-marker){animation-duration:.42s;animation-timing-function:cubic-bezier(.2,.8,.2,1)}',
    '@keyframes kn-out{to{opacity:0;transform:translateY(-10px)}}',
    '@keyframes kn-in{from{opacity:0;transform:translateY(14px)}}',
    '@media (prefers-reduced-motion:reduce){::view-transition-group(*),::view-transition-old(*),::view-transition-new(*){animation:none!important}}',
  ].join("\n");

  var style = document.createElement("style");
  style.textContent = css;
  document.head.appendChild(style);
  if (page === "panel") document.documentElement.classList.add("kn-panel");

  var bar = document.createElement("nav");
  bar.className = "kn";
  var shield = '<svg viewBox="0 0 64 70" aria-hidden="true"><path d="M32 3 59 13v18c0 16.5-11.5 27.5-27 32C16.5 58.5 5 47.5 5 31V13Z" fill="currentColor" fill-opacity=".1" stroke="var(--kn-copper)" stroke-width="4.5" stroke-linejoin="round"/><path d="m20 33 9 9 16-18" fill="none" stroke="var(--kn-signal)" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  var gh = '<svg width="18" height="18" viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8a8 8 0 0 0 5.47 7.59c.4.07.55-.17.55-.38v-1.33c-2.23.48-2.7-1.07-2.7-1.07-.36-.92-.89-1.17-.89-1.17-.73-.5.06-.49.06-.49.8.06 1.23.83 1.23.83.72 1.22 1.87.87 2.33.67.07-.52.28-.87.5-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82a7.6 7.6 0 0 1 4 0c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.28.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48v2.2c0 .21.15.46.55.38A8 8 0 0 0 16 8c0-4.42-3.58-8-8-8"/></svg>';
  var moon = '<svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/></svg>';
  var items = PAGES.map(function (p) {
    var here = p[0] === page;
    return '<li><a href="' + root + p[1] + '" data-k="' + p[0] + '"' + (here ? ' aria-current="page"' : "") + ">" +
      '<span class="kn-t"></span>' + (here ? '<i class="kn-ind" aria-hidden="true"></i>' : "") + "</a></li>";
  }).join("");
  bar.innerHTML =
    '<a class="kn-mark" href="' + root + '">' + shield + "<span>Kalkan</span></a>" +
    '<button class="kn-menu" type="button" aria-expanded="false"><span class="kn-cur"></span><svg viewBox="0 0 12 12" aria-hidden="true"><path d="m2 4 4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></button>' +
    "<ul>" + items + "</ul>" +
    '<div class="kn-tail">' +
    (controls.indexOf("lang") >= 0 ? '<button class="kn-btn" type="button" data-act="lang"></button>' : "") +
    (controls.indexOf("theme") >= 0 ? '<button class="kn-btn" type="button" data-act="theme">' + moon + "</button>" : "") +
    '<a class="kn-gh" href="https://github.com/numan-ak/kalkan" aria-label="GitHub">' + gh + "</a></div>";
  document.body.insertBefore(bar, document.body.firstChild);
  document.documentElement.classList.add("kn-on"); // pages that stack their own bars under this one key on it (the panel demo)

  var html = document.documentElement, mq = matchMedia("(prefers-color-scheme: dark)");
  function lang() { return (html.lang || "en").slice(0, 2) === "tr" ? "tr" : "en"; }
  function dark() { var t = html.dataset.theme; return t ? t === "dark" : mq.matches; }
  function paint() {
    var t = T[lang()];
    bar.setAttribute("aria-label", t.nav);
    bar.querySelectorAll("a[data-k]").forEach(function (a) { a.querySelector(".kn-t").textContent = t[a.dataset.k]; });
    bar.querySelector(".kn-cur").textContent = t[page];
    var lb = bar.querySelector('[data-act="lang"]');
    if (lb) { lb.textContent = lang() === "tr" ? "EN" : "TR"; lb.setAttribute("aria-label", t.lang); }
    var tb = bar.querySelector('[data-act="theme"]');
    if (tb) tb.setAttribute("aria-label", t.theme);
    bar.classList.toggle("dark", dark());
  }
  paint();
  new MutationObserver(paint).observe(html, { attributes: true, attributeFilter: ["lang", "data-theme"] });
  mq.addEventListener("change", paint);

  // the phone menu closes on a tap outside it and on Escape
  function shut() { if (bar.classList.contains("open")) { bar.classList.remove("open"); var mm = bar.querySelector(".kn-menu"); if (mm) mm.setAttribute("aria-expanded", "false"); } }
  document.addEventListener("click", function (e) { if (!bar.contains(e.target)) shut(); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") shut(); });
  bar.addEventListener("click", function (e) {
    var m = e.target.closest(".kn-menu");
    if (m) { var o = bar.classList.toggle("open"); m.setAttribute("aria-expanded", String(o)); return; }
    if (e.target.closest("a[data-k]")) bar.classList.remove("open");
    var b = e.target.closest("[data-act]");
    if (!b) return;
    if (b.dataset.act === "lang") {
      var l = lang() === "tr" ? "en" : "tr";
      try { localStorage.setItem("kalkan.lang", l); } catch (x) {}
      window.dispatchEvent(new CustomEvent("kalkan:lang", { detail: l }));
    } else {
      var t = dark() ? "light" : "dark";
      try { localStorage.setItem("kalkan.theme", t); } catch (x) {}
      window.dispatchEvent(new CustomEvent("kalkan:theme", { detail: t }));
    }
  });
})();
