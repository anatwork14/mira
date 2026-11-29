import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    outDir: "../mira/dashboard/static/dist",
    emptyOutDir: true,
    // Fonts must be emitted as files: the dashboard/Tauri CSP has no font-src, so data: URIs (Vite inlines assets < 4 KB) are blocked.
    assetsInlineLimit: 0,
    sourcemap: false,
  },
  server: {
    proxy: {
      "/api": process.env.MIRA_API_TARGET || "http://127.0.0.1:8088",
    },
  },
});
