const isProd = process.env.NODE_ENV === "production";
const internalHost = process.env.TAURI_DEV_HOST || "localhost";
const pluginHostClient =
  process.env.NEXT_PUBLIC_E2E === "1"
    ? "./src/lib/plugins/e2e-client.ts"
    : "./src/lib/plugins/client.ts";

/** @type {import("next").NextConfig} */
const nextConfig = {
  distDir: process.env.NEXT_DIST_DIR || ".next",
  output: "export",
  transpilePackages: [
    "@assistant-ui/react",
    "@assistant-ui/core",
    "@assistant-ui/store",
    "@assistant-ui/tap",
    "assistant-stream",
    "assistant-cloud",
    "safe-content-frame",
    "nanoid",
  ],
  images: {
    unoptimized: true,
  },
  ...(process.env.COMPOSER_E2E_TSCONFIG
    ? { typescript: { tsconfigPath: process.env.COMPOSER_E2E_TSCONFIG } }
    : {}),
  assetPrefix:
    isProd || process.env.NEXT_PUBLIC_E2E === "1"
      ? undefined
      : `http://${internalHost}:3000`,
  turbopack: {
    resolveAlias: {
      "plugin-host-client": pluginHostClient,
    },
  },
};

export default nextConfig;
