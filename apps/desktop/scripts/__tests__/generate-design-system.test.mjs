import test from "node:test";
import assert from "node:assert/strict";
import {
  readFile,
  mkdtemp,
  rm,
  mkdir,
  writeFile,
  copyFile,
  symlink,
} from "node:fs/promises";
import { execFileSync, spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import { createHash } from "node:crypto";
import { tmpdir } from "node:os";
import path from "node:path";
import * as prettier from "prettier";

const desktop = path.resolve(import.meta.dirname, "../..");
const source = JSON.parse(
  await readFile(path.join(desktop, "design-system/source.json"), "utf8"),
);
const annotations = JSON.parse(
  await readFile(path.join(desktop, "design-system/tokens.zh-CN.json"), "utf8"),
);
const doc =
  "<!-- BEGIN GENERATED TOKEN REFERENCE -->\n<!-- END GENERATED TOKEN REFERENCE -->\n";
const dir = await mkdtemp(path.join(tmpdir(), "ads-token-test-"));
execFileSync("tar", [
  "-xzf",
  path.join(desktop, source.archive.path),
  "-C",
  dir,
]);
test.after(async () => rm(dir, { recursive: true, force: true }));
const releaseDir = path.join(dir, "package");
// The synthetic annotations exercise generation independently of the separately
// checked production translations; they are never written to the application.
const require = createRequire(path.join(releaseDir, "package.json"));
const names = require(
  path.join(releaseDir, "dist/cjs/artifacts/token-names.js"),
).default;
const metadata = new Map(
  require(
    path.join(releaseDir, "dist/cjs/entry-points/token-metadata.codegen.js"),
  ).tokens.map((entry) => [entry.name, entry]),
);
const raw = new Map();
for (const theme of [
  "light",
  "dark",
  "spacing",
  "shape",
  "typography",
  "motion",
]) {
  for (const entry of require(
    path.join(
      releaseDir,
      `dist/cjs/artifacts/tokens-raw/atlassian-${theme}.js`,
    ),
  ).default) {
    if (!raw.has(entry.cleanName)) raw.set(entry.cleanName, entry.attributes);
  }
}
const fixtureAnnotations = Object.fromEntries(
  Object.keys(names).map((name) => [
    name,
    {
      usage: `测试说明 ${name}`,
      guidance: `测试指导 ${name}`,
      sourceDigest: createHash("sha256")
        .update(
          `${metadata.get(name)?.description || raw.get(name)?.description || ""}\n${metadata.get(name)?.usageGuidelines?.usage || ""}`,
        )
        .digest("hex"),
    },
  ]),
);
const build = async (overrides = {}) =>
  (await import("../generate-design-system.mjs")).buildArtifacts({
    releaseDir,
    source,
    annotations: fixtureAnnotations,
    foundationsMarkdown: doc,
    ...overrides,
  });

test("reads_metadata_and_actual_theme_values", async () => {
  const artifacts = await build();
  const ref = JSON.parse(
    artifacts.get("design-system/token-reference.generated.json"),
  );
  const selected = ref.tokens.find(
    (token) => token.name === "color.background.selected",
  );
  assert.equal(selected.cssVariable, "--ds-background-selected");
  assert.equal(selected.values.light, "#E9F2FE");
  assert.equal(selected.values.dark, "#1C2B42");
  assert.deepEqual(selected.sourceIds, [
    "color.background.selected.[default].[default]",
  ]);
  const css = artifacts.get("src/styles/foundations.generated.css");
  assert.match(css, /\.dark\s*\{/);
  assert.match(css, /@keyframes ScaleIn80to100/);
  assert.doesNotMatch(css, /--ds-rovo-background-brand-bold:/);
  assert.doesNotMatch(css, /--ds-font-family-brand-heading:/);
  assert.doesNotMatch(css, /--ds-space-gap-large:/);
});

test("generated_css_json_and_markdown_follow_project_prettier_config", async () => {
  const artifacts = await build();
  for (const name of [
    "src/styles/foundations.generated.css",
    "design-system/token-reference.generated.json",
    "docs/design-system-foundations.md",
  ]) {
    const filepath = path.join(desktop, name);
    const options = await prettier.resolveConfig(filepath);
    assert.equal(
      await prettier.check(artifacts.get(name), { ...options, filepath }),
      true,
      name,
    );
  }
  // Prettier may change whitespace and hex letter case; all actual token
  // declarations must otherwise retain the corresponding official value.
  const normalize = (value) =>
    value
      .replace(/\s/gu, "")
      .replace(/#[a-f\d]+/giu, (hex) => hex.toLowerCase());
  const declarations = (block) =>
    Object.fromEntries(
      [...block.matchAll(/(--ds-[\w-]+):\s*([^;]+);/gsu)].map((match) => [
        match[1],
        normalize(match[2]),
      ]),
    );
  const css = artifacts.get("src/styles/foundations.generated.css");
  const light = declarations(css.match(/:root\s*\{([^}]*)\}/su)[1]);
  const dark = declarations(css.match(/\.dark\s*\{([^}]*)\}/su)[1]);
  const reference = JSON.parse(
    artifacts.get("design-system/token-reference.generated.json"),
  );
  for (const token of reference.tokens.filter(
    (entry) => entry.foundationAvailable,
  )) {
    for (const [theme, value] of Object.entries(token.values)) {
      assert.equal(
        (theme === "dark" ? dark : light)[token.cssVariable],
        normalize(value),
        `${token.name} / ${theme}`,
      );
    }
  }
});

test("distributes_official_license_and_token_reference_anchor", async () => {
  const artifacts = await build();
  const license = artifacts.get("public/design-system/LICENSE.atlaskit-tokens");
  const original = await readFile(path.join(releaseDir, "LICENSE"), "utf8");
  const canonical = await readFile(
    path.join(desktop, source.apacheLicense.path),
    "utf8",
  );
  assert.match(license, /@atlaskit\/tokens 20\.9\.0/);
  assert.ok(license.includes(original), "upstream notice must be preserved");
  assert.ok(
    license.endsWith(canonical),
    "full Apache license must be preserved",
  );
  assert.match(
    artifacts.get("src/styles/foundations.generated.css"),
    /\/design-system\/LICENSE\.atlaskit-tokens/,
  );
  const withExistingAnchor = `<a id="token-reference"></a>\n${doc}`;
  const preserved = (
    await build({ foundationsMarkdown: withExistingAnchor })
  ).get("docs/design-system-foundations.md");
  assert.equal((preserved.match(/id="token-reference"/g) || []).length, 1);
});

test("rejects_source_hash_or_version_mismatch", async () => {
  await assert.rejects(
    build({ source: { ...source, version: "0.0.0" } }),
    /version/i,
  );
  await assert.rejects(
    build({ source: { ...source, license: "MIT" } }),
    /license/i,
  );
  await assert.rejects(
    build({
      source: {
        ...source,
        apacheLicense: { ...source.apacheLicense, sha256: "0".repeat(64) },
      },
    }),
    /Apache.*SHA-256/i,
  );
});

test("requires_each_public_token_usage_annotation", async () => {
  const broken = structuredClone(fixtureAnnotations);
  delete broken["color.background.selected"];
  await assert.rejects(
    build({ annotations: broken }),
    /color\.background\.selected/,
  );
  broken["color.background.selected"] = { usage: "待补充" };
  await assert.rejects(
    build({ annotations: broken }),
    /color\.background\.selected/,
  );
  broken["color.background.selected"] = {
    ...fixtureAnnotations["color.background.selected"],
    sourceDigest: "0".repeat(64),
  };
  await assert.rejects(
    build({ annotations: broken }),
    /color\.background\.selected.*source changed/,
  );
});

test("production_annotations_cover_each_public_token", async () => {
  await build({ annotations });
});

test("does_not_promote_exampleValue_to_theme_value", async () => {
  const fixture = await mkdtemp(path.join(tmpdir(), "ads-example-test-"));
  try {
    execFileSync("tar", [
      "-xzf",
      path.join(desktop, source.archive.path),
      "-C",
      fixture,
    ]);
    const metadataPath = path.join(
      fixture,
      "package/dist/cjs/entry-points/token-metadata.codegen.js",
    );
    const original = await readFile(metadataPath, "utf8");
    await writeFile(
      metadataPath,
      original.replace("exampleValue: '150ms", "exampleValue: '999ms"),
    );
    const ref = JSON.parse(
      (await build({ releaseDir: path.join(fixture, "package") })).get(
        "design-system/token-reference.generated.json",
      ),
    );
    assert.doesNotMatch(
      ref.tokens.find((token) => token.name === "motion.avatar.enter").values
        .motion,
      /999ms/,
    );
  } finally {
    await rm(fixture, { recursive: true, force: true });
  }
});

test("rejects_mutated_theme_value_with_token_name", async () => {
  const fixture = await mkdtemp(path.join(tmpdir(), "ads-value-test-"));
  try {
    execFileSync("tar", [
      "-xzf",
      path.join(desktop, source.archive.path),
      "-C",
      fixture,
    ]);
    const themePath = path.join(
      fixture,
      "package/dist/cjs/artifacts/themes/atlassian-light.js",
    );
    const original = await readFile(themePath, "utf8");
    const altered = original.replace(
      "--ds-background-selected: #E9F2FE;",
      "--ds-background-selected: #000000;",
    );
    assert.notEqual(altered, original);
    await writeFile(themePath, altered);
    await assert.rejects(
      build({ releaseDir: path.join(fixture, "package") }),
      /color\.background\.selected.*theme value mismatch/,
    );
  } finally {
    await rm(fixture, { recursive: true, force: true });
  }
});

test("rejects_mutated_classification_with_token_name", async () => {
  const fixture = await mkdtemp(path.join(tmpdir(), "ads-state-test-"));
  try {
    execFileSync("tar", [
      "-xzf",
      path.join(desktop, source.archive.path),
      "-C",
      fixture,
    ]);
    const mappingPath = path.join(
      fixture,
      "package/dist/cjs/artifacts/replacement-mapping.js",
    );
    const original = await readFile(mappingPath, "utf8");
    const altered = original.replace(
      '"path": "space.gap.large",\n  "state": "experimental"',
      '"path": "space.gap.large",\n  "state": "active"',
    );
    assert.notEqual(altered, original);
    await writeFile(mappingPath, altered);
    await assert.rejects(
      build({ releaseDir: path.join(fixture, "package") }),
      /space\.gap\.large.*classification mismatch/,
    );
  } finally {
    await rm(fixture, { recursive: true, force: true });
  }
});

test("preserves_alias_deprecated_and_experimental_classification", async () => {
  const artifacts = await build();
  const ref = JSON.parse(
    artifacts.get("design-system/token-reference.generated.json"),
  );
  assert.equal(
    ref.tokens.find((token) => token.name === "space.gap.large").state,
    "experimental",
  );
  assert.equal(
    ref.tokens.find((token) => token.name === "space.gap.large").replacement,
    "space.150",
  );
  const fixture = await mkdtemp(path.join(tmpdir(), "ads-deprecated-test-"));
  try {
    execFileSync("tar", [
      "-xzf",
      path.join(desktop, source.archive.path),
      "-C",
      fixture,
    ]);
    const rawPath = path.join(
      fixture,
      "package/dist/cjs/artifacts/tokens-raw/atlassian-spacing.js",
    );
    const original = await readFile(rawPath, "utf8");
    const altered = original.replace(
      '"group": "spacing",\n    "state": "active",',
      '"group": "spacing",\n    "state": "deprecated",\n    "replacement": "space.025",',
    );
    assert.notEqual(altered, original);
    await writeFile(rawPath, altered);
    const changed = JSON.parse(
      (await build({ releaseDir: path.join(fixture, "package") })).get(
        "design-system/token-reference.generated.json",
      ),
    );
    const token = changed.tokens.find((entry) => entry.name === "space.0");
    assert.equal(token.state, "deprecated");
    assert.equal(token.replacement, "space.025");
    assert.equal(token.foundationAvailable, false);
  } finally {
    await rm(fixture, { recursive: true, force: true });
  }
});

test("check_mode_detects_css_and_doc_drift", async () => {
  const root = await mkdtemp(path.join(tmpdir(), "ads-cli-test-"));
  try {
    for (const folder of ["scripts", "design-system/vendor", "docs"])
      await mkdir(path.join(root, folder), { recursive: true });
    await symlink(
      path.join(desktop, "node_modules"),
      path.join(root, "node_modules"),
      "junction",
    );
    await copyFile(
      path.join(desktop, ".prettierrc.json"),
      path.join(root, ".prettierrc.json"),
    );
    await copyFile(
      path.join(desktop, "scripts/generate-design-system.mjs"),
      path.join(root, "scripts/generate-design-system.mjs"),
    );
    await copyFile(
      path.join(desktop, source.archive.path),
      path.join(root, source.archive.path),
    );
    await copyFile(
      path.join(desktop, source.apacheLicense.path),
      path.join(root, source.apacheLicense.path),
    );
    await writeFile(
      path.join(root, "design-system/source.json"),
      JSON.stringify(source),
    );
    await writeFile(
      path.join(root, "design-system/tokens.zh-CN.json"),
      JSON.stringify(fixtureAnnotations),
    );
    await writeFile(path.join(root, "docs/design-system-foundations.md"), doc);
    const run = (...args) =>
      spawnSync(
        process.execPath,
        [path.join(root, "scripts/generate-design-system.mjs"), ...args],
        { encoding: "utf8" },
      );
    assert.equal(run().status, 0);
    assert.equal(run("--check").status, 0);
    const distributedLicense = path.join(
      root,
      "public/design-system/LICENSE.atlaskit-tokens",
    );
    await rm(distributedLicense);
    assert.match(run("--check").stderr, /LICENSE\.atlaskit-tokens is stale/);
    assert.equal(run().status, 0);
    await writeFile(distributedLicense, "corrupted license");
    assert.match(run("--check").stderr, /LICENSE\.atlaskit-tokens is stale/);
    assert.equal(run().status, 0);
    await writeFile(
      path.join(root, source.apacheLicense.path),
      "corrupted canonical source",
    );
    assert.match(run("--check").stderr, /Apache license SHA-256 mismatch/);
    await copyFile(
      path.join(desktop, source.apacheLicense.path),
      path.join(root, source.apacheLicense.path),
    );
    await writeFile(
      path.join(root, "design-system/source.json"),
      JSON.stringify({
        ...source,
        archive: { ...source.archive, sha256: "0".repeat(64) },
      }),
    );
    assert.match(run("--check").stderr, /SHA-256 mismatch/);
    await writeFile(
      path.join(root, "design-system/source.json"),
      JSON.stringify(source),
    );
    await writeFile(
      path.join(root, "src/styles/foundations.generated.css"),
      "changed",
    );
    assert.match(run("--check").stderr, /foundations\.generated\.css is stale/);
    assert.equal(run().status, 0);
    const original = await readFile(
      path.join(root, "docs/design-system-foundations.md"),
      "utf8",
    );
    await writeFile(
      path.join(root, "docs/design-system-foundations.md"),
      original + "\nchanged in prose\n",
    );
    // Changes outside the generated block are intentionally preserved.
    assert.equal(run("--check").status, 0);
    const content = await readFile(
      path.join(root, "docs/design-system-foundations.md"),
      "utf8",
    );
    await writeFile(
      path.join(root, "docs/design-system-foundations.md"),
      content.replace("<!-- END GENERATED", "tampered\n<!-- END GENERATED"),
    );
    assert.match(
      run("--check").stderr,
      /design-system-foundations\.md is stale/,
    );
  } finally {
    await rm(root, { recursive: true, force: true });
  }
});
