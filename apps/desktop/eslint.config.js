import { defineConfig, globalIgnores } from "eslint/config";
import prettier from "eslint-config-prettier";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTypescript from "eslint-config-next/typescript";

const restrictedPathZones = [
  {
    target: "./src/features",
    from: "./src/app",
    message: "Feature code must not import the application composition layer.",
  },
  {
    target: ["./src/components", "./src/config", "./src/lib", "./src/testing"],
    from: ["./src/app", "./src/features"],
    message: "Shared code must not depend on app or feature code.",
  },
  {
    target: "./src/features/tasks",
    from: "./src/features",
    except: ["./tasks"],
    message: "Features must not import another feature directly.",
  },
];

export default defineConfig([
  ...nextVitals,
  ...nextTypescript,
  {
    files: ["src/**/*.{ts,tsx}"],
    rules: {
      "@typescript-eslint/no-explicit-any": "error",
      "import/no-cycle": "error",
      "import/no-relative-parent-imports": "off",
      "import/no-restricted-paths": ["error", { zones: restrictedPathZones }],
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["../*"],
              message: "Use the @/ alias instead of parent-relative imports.",
            },
          ],
        },
      ],
    },
  },
  prettier,
  globalIgnores([
    ".next/**",
    "coverage/**",
    "dist/**",
    "Legacy-src/**",
    "node_modules/**",
    "out/**",
    "src-tauri/target/**",
    ".playwright-cli/**",
    "storybook-static/**",
    // assistant-ui registry output is upstream-owned and stays byte-aligned
    // with the official CLI rather than the OpenDesign lint profile.
    "src/components/assistant-ui/elements/**",
    "src/components/ui/**",
    "src/hooks/use-attachment-src.ts",
    "src/hooks/use-copy-to-clipboard.ts",
  ]),
]);
