import eslint from "@eslint/js";
import prettier from "eslint-config-prettier";
import importPlugin from "eslint-plugin-import";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import tseslint from "typescript-eslint";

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

export default tseslint.config(
  {
    ignores: [
      "dist/**",
      "Legacy-src/**",
      "node_modules/**",
      "src-tauri/target/**",
      ".playwright-cli/**",
      "storybook-static/**",
    ],
  },
  eslint.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["src/**/*.{ts,tsx}"],
    plugins: {
      import: importPlugin,
      "react-hooks": reactHooks,
      "react-refresh": reactRefresh,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      "@typescript-eslint/no-explicit-any": "error",
      "import/no-cycle": "error",
      "import/no-relative-parent-imports": "error",
      "import/no-restricted-paths": ["error", { zones: restrictedPathZones }],
      "react-refresh/only-export-components": [
        "warn",
        { allowConstantExport: true },
      ],
    },
  },
  prettier,
);
