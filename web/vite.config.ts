import { svelte } from "@sveltejs/vite-plugin-svelte";
import { defineConfig } from "vite";

// The Python server (garmin-dashboard) owns the data API on 127.0.0.1:8765.
// `npm run build` writes into the Python package so it can serve the UI itself;
// `npm run dev` serves the UI with hot reload and proxies /api to it.
const API = `http://127.0.0.1:${process.env.GARMIN_DASHBOARD_PORT ?? "8765"}`;

export default defineConfig({
  plugins: [svelte()],
  build: {
    outDir: "../src/garmin_mcp/dashboard/static",
    emptyOutDir: true,
    modulePreload: { polyfill: false },
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: API,
        changeOrigin: true,
        // The API only accepts its own origin; the dev server is a trusted local hop.
        configure: (proxy) => proxy.on("proxyReq", (req) => req.removeHeader("origin")),
      },
    },
  },
});
