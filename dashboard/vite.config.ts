import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// `npm run dev` proxies the API to a gateway on :8080; the built files are served by the gateway
// itself at /dashboard (gateway/server.py). `npm run build:demo` builds a stand-alone copy that
// runs against an in-browser simulation (src/demo.ts) for GitHub Pages.
export default defineConfig(({ mode }) => ({
  base: mode === "demo" ? "./" : "/dashboard/",
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:8080", "/health": "http://127.0.0.1:8080" } },
  build: { sourcemap: false, chunkSizeWarningLimit: 600 },
}));
