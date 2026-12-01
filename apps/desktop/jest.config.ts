import type { Config } from "jest";
import nextJest from "next/jest.js";

const createJestConfig = nextJest({
  dir: "./",
});

const config: Config = {
  coverageProvider: "v8",
  moduleNameMapper: {
    "^plugin-client$": "<rootDir>/src/features/plugins/client.ts",
    "^@/(.*)$": "<rootDir>/src/$1",
  },
  setupFilesAfterEnv: ["<rootDir>/jest.setup.ts"],
  testEnvironment: "./jest.environment.mjs",
  testMatch: ["<rootDir>/src/**/__tests__/**/*.{test,spec}.{ts,tsx}"],
  testPathIgnorePatterns: ["<rootDir>/Legacy-src/"],
};

// Exercise the real Markdown and official LangChain view modules in jsdom.
// Published ESM uses the existing Next/SWC transform rather than the CJS loader.
const esmModules = [
  "@tanstack[+/][^/]+",
  "alien-signals",
  "@assistant-ui[+/]react-langchain",
  "@assistant-ui[+/]react-lexical",
  "@lexical[+/][^/]+",
  "lexical",
  "@preact[+/]signals-core",
  "@lobehub[+/]icons",
  "@langchain[+/][^/]+",
  "langsmith",
  "p-queue",
  "p-retry",
  "p-timeout",
  "@assistant-ui[+/]react-markdown",
  "@assistant-ui[+/]react-syntax-highlighter",
  "react-syntax-highlighter",
  "refractor",
  "lowlight",
  "hastscript",
  "parse-entities",
  "character-reference-invalid",
  "is-alphanumerical",
  "is-alphabetical",
  "is-decimal",
  "is-hexadecimal",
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
const esmPath = `/node_modules/(?:\\.pnpm/)?(?:${esmModules})(?:[/@])`;
const resolveJestConfig = createJestConfig(config);
const resolveConfig = async () => {
  const resolved = await resolveJestConfig();
  return {
    ...resolved,
    transformIgnorePatterns: resolved.transformIgnorePatterns?.map((pattern) =>
      pattern.includes("node_modules") ? `(?!.*${esmPath})${pattern}` : pattern,
    ),
  };
};
export default resolveConfig;
