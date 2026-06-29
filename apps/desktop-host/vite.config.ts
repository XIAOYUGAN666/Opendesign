import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: [
      {
        find: "@langchain/react-real",
        replacement: fileURLToPath(new URL("./node_modules/@langchain/react/dist/index.js", import.meta.url)),
      },
      {
        find: /^@langchain\/react$/,
        replacement: fileURLToPath(new URL("./src/assistant/langchainReactContextBridge.ts", import.meta.url)),
      },
      { find: "@", replacement: fileURLToPath(new URL("./src", import.meta.url)) },
    ],
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
  },
});
