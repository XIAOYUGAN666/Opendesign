import type { Config } from "jest";
import nextJest from "next/jest.js";

const createJestConfig = nextJest({
  dir: "./",
});

const config: Config = {
  coverageProvider: "v8",
  moduleNameMapper: {
    "^@/(.*)$": "<rootDir>/src/$1",
  },
  setupFilesAfterEnv: ["<rootDir>/jest.setup.ts"],
  testEnvironment: "./jest.environment.mjs",
  testMatch: ["<rootDir>/src/**/__tests__/**/*.{test,spec}.{ts,tsx}"],
  testPathIgnorePatterns: ["<rootDir>/Legacy-src/"],
};

// Exercise the real Markdown renderer in jsdom. These published ESM modules
// need the existing Next/SWC transform rather than Jest's CJS loader.
const markdownModules = [
  "@assistant-ui[+/]react-markdown",
  "react-markdown",
  "remark-[^/]+",
  "unified",
  "micromark[^/]*",
  "mdast-util-[^/]+",
  "hast-util-[^/]+",
  "unist-util-[^/]+",
  "vfile[^/]*",
  "estree-util-[^/]+",
  "escape-string-regexp",
  "markdown-table",
  "longest-streak",
  "bail",
  "devlop",
  "trough",
  "is-plain-obj",
  "zwitch",
  "trim-lines",
  "decode-named-character-reference",
  "character-entities[^/]*",
  "ccount",
  "comma-separated-tokens",
  "space-separated-tokens",
  "property-information",
  "html-url-attributes",
  "web-namespaces",
].join("|");
const markdownPath = `/node_modules/(?:\\.pnpm/)?(?:${markdownModules})(?:[/@])`;
const resolveJestConfig = createJestConfig(config);
const resolveConfig = async () => {
  const resolved = await resolveJestConfig();
  return {
    ...resolved,
    transformIgnorePatterns: resolved.transformIgnorePatterns?.map((pattern) =>
      pattern.includes("node_modules")
        ? `(?!.*${markdownPath})${pattern}`
        : pattern,
    ),
  };
};
export default resolveConfig;
