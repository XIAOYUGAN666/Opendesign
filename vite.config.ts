import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  clearScreen: false,
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
  },
  server: {
    port: 1420,
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/ws/agent": {
        target: "ws://127.0.0.1:8000",
        ws: true,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/ws\/agent/, "/api/agent/ws/agent"),
      },
    },
    watch: {
      ignored: ["**/src-tauri/**", "**/backend/**"],
    },
  },
});
