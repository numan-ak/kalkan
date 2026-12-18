import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import type { Plugin } from "vite";

// In the demo build the panel sits on the project site next to the overview, the recorded run and the
// user study; the site's shared navigator (web/site/nav.js) links them and carries page transitions.
const siteNav = (): Plugin => ({
  name: "kalkan-site-nav",
  transformIndexHtml: (html) => html
    .replace("</head>", "    <style>@view-transition { navigation: auto; }</style>\n  </head>")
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
