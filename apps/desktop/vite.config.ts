import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: [
      {
        find: "@",
        replacement: fileURLToPath(new URL("./src", import.meta.url)),
      },
    ],
  },
  test: {
    environment: "jsdom",
    include: ["src/**/__tests__/**/*.{test,spec}.{ts,tsx}"],
    exclude: ["Legacy-src/**", "tests/e2e/**"],
    setupFiles: ["./src/testing/setup.ts"],
    server: {
      deps: {
        inline: ["@assistant-ui/react-langchain", "react-shiki"],
      },
    },
  },
});
