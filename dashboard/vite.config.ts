import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import type { Plugin } from "vite";

// In the demo build the panel sits on the project site next to the overview, the recorded run and the
// user study; the site's shared navigator (web/site/nav.js) links them and carries page transitions.
const face = (family: string, weight: number, file: string) => ["latin", "latin-ext"].map((r) =>
  `@font-face{font-family:"${family}";font-weight:${weight};font-display:swap;src:url(../fonts/${file}-${r}-${weight}-normal.woff2) format("woff2")${r === "latin" ? "" : ";unicode-range:U+0100-02AF"}}`).join("\n");
const FACES = [face("Manrope", 400, "manrope"), face("Manrope", 500, "manrope"), face("Manrope", 600, "manrope"), face("Manrope", 700, "manrope"),
  face("Shoulders", 800, "big-shoulders-display"), face("Plex Mono", 400, "ibm-plex-mono"), face("Plex Mono", 500, "ibm-plex-mono")].join("\n");
// the site's bar is fixed at the top (52px): the panel's own sticky bar and side menu start below it
// only when that bar is drawn: inside the user study the panel sits in a frame and has no site bar above it
const BAR = "html.kn-on .top{top:52px}html.kn-on .side{top:52px;height:calc(100vh - 52px)}"
  + "@media (max-width:860px){html.kn-on .side{bottom:0;height:auto}html.kn-on .scrim{top:52px}}\n";

const siteNav = (): Plugin => ({
  name: "kalkan-site-nav",
  transformIndexHtml: (html) => html
    .replace("</head>", "    <style>@view-transition { navigation: auto; }\n" + FACES + BAR + "</style>\n  </head>")
    .replace("<body>", '<body>\n    <script src="../nav.js" data-page="panel" data-root="../"></script>'),
});

// `npm run dev` proxies the API to a gateway on :8080; the built files are served by the gateway
// itself at /dashboard (gateway/server.py). `npm run build:demo` builds a stand-alone copy that
// runs against an in-browser simulation (src/demo.ts) for GitHub Pages.
export default defineConfig(({ mode }) => ({
  base: mode === "demo" ? "./" : "/dashboard/",
  plugins: mode === "demo" ? [react(), siteNav()] : [react()],
  server: { proxy: { "/api": "http://127.0.0.1:8080", "/health": "http://127.0.0.1:8080" } },
  build: { sourcemap: false, chunkSizeWarningLimit: 600 },
}));
