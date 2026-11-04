import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, mkdir, writeFile, readFile, rm } from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { createHash } from "node:crypto";
import { checkDesignSystem } from "../check-design-system.mjs";

const topics = [
  "tokens",
  "accessibility",
  "content",
  "spacing",
  "grid",
  "color",
  "typography",
  "motion",
  "iconography",
  "illustrations",
  "logos",
  "elevation",
  "border",
  "radius",
];
async function fixture(t) {
  const root = await mkdtemp(path.join(os.tmpdir(), "design-system-check-"));
  t.after(() => rm(root, { recursive: true, force: true }));
  const put = async (file, value) => {
    await mkdir(path.dirname(path.join(root, file)), { recursive: true });
    await writeFile(path.join(root, file), value);
  };
  const font = "test-font-bytes";
  await put(
    "design-system/source.json",
    JSON.stringify({
      name: "@atlaskit/tokens",
      version: "20.9.0",
      fonts: [
        {
          path: "public/fonts/atlassian/font.woff2",
          sha256: createHash("sha256").update(font).digest("hex"),
          license: "OFL-1.1",
        },
      ],
    }),
  );
  await put("public/fonts/atlassian/font.woff2", font);
  await put(
    "public/fonts/atlassian/LICENSE",
    "SIL OPEN FONT LICENSE Version 1.1",
  );
  await put(
    "docs/design-system-foundations.md",
    topics
      .map(
        (x) =>
          `<a id="${x}"></a>\n## ${x}\nDocumented principle and actual use.`,
      )
      .join("\n") +
      '\n<a id="token-reference"></a>\n## Token reference\nGenerated record.',
  );
  await put(
    "src/app/globals.css",
    '@import "../styles/foundations.generated.css";\n@import "../styles/fonts.css";',
  );
  await put(
    "src/styles/fonts.css",
    '@font-face { font-family: "Atlassian Sans"; src: url("/fonts/atlassian/font.woff2"); }',
  );
  await put(
    "src/styles/foundations.generated.css",
    ":root { --ds-text: #172B4D; } .dark { --ds-text: #B6C2CF; }",
  );
  await put(
    "design-system/token-reference.generated.json",
    JSON.stringify({
      source: { name: "@atlaskit/tokens", version: "20.9.0" },
      tokens: [
        {
          name: "color.text",
          cssVariable: "--ds-text",
          foundationAvailable: true,
          annotation: { usage: "默认文字颜色" },
          values: { light: "#172B4D", dark: "#B6C2CF" },
        },
      ],
    }),
  );
  return { root, put };
}

test("valid foundations connect documentation, fonts and generated source", async (t) => {
  const { root } = await fixture(t);
  assert.deepEqual(
    (await checkDesignSystem({ phase: "foundations", root })).errors,
    [],
  );
});
test("rejects missing foundation topic and generated CSS import", async (t) => {
  const { root, put } = await fixture(t);
  await put(
    "docs/design-system-foundations.md",
    "Only tokens, no other foundation guidance.",
  );
  await put("src/app/globals.css", "body { color: black; }");
  const result = await checkDesignSystem({ phase: "foundations", root });
  assert.ok(result.errors.some((e) => e.includes("typography")));
  assert.ok(result.errors.some((e) => e.includes("foundations.generated.css")));
});
test("rejects changed font bytes and missing enabled CSS variables", async (t) => {
  const { root, put } = await fixture(t);
  await put("public/fonts/atlassian/font.woff2", "corrupted");
  await put("src/styles/foundations.generated.css", ":root {}");
  const result = await checkDesignSystem({ phase: "foundations", root });
  assert.ok(result.errors.some((e) => e.includes("SHA-256")));
  assert.ok(result.errors.some((e) => e.includes("--ds-text")));
});
test("rejects missing generated reference and invalid phase", async (t) => {
  const { root, put } = await fixture(t);
  await put("design-system/token-reference.generated.json", "{}");
  assert.ok(
    (await checkDesignSystem({ phase: "foundations", root })).errors.some((e) =>
      e.includes("token-reference"),
    ),
  );
  assert.ok(
    (await checkDesignSystem({ phase: "unknown", root })).errors.some((e) =>
      e.includes("phase"),
    ),
  );
});

test("rejects missing token-reference anchor and empty foundation prose", async (t) => {
  const { root, put } = await fixture(t);
  await put(
    "docs/design-system-foundations.md",
    topics.map((x) => `<a id="${x}"></a>\n## ${x}`).join("\n"),
  );
  const result = await checkDesignSystem({ phase: "foundations", root });
  assert.ok(result.errors.some((e) => e.includes("token-reference")));
  assert.ok(
    result.errors.some((e) => e.includes("empty") && e.includes("typography")),
  );
});

async function componentFixture(t) {
  const f = await fixture(t);
  const entries = [
    {
      id: "C001",
      sourceUrl: "https://atlassian.design/components/button",
      kind: "ui",
      ownerFiles: ["src/components/ui/button.tsx"],
      verificationFiles: ["tests/button.test.tsx"],
      documentAnchor: "button",
      localStatus: "已实现但未接通",
    },
    ...["S001", "M001"].map((id) => ({
      id,
      sourceUrl: "https://atlassian.design/components/button",
      kind: "tool",
      ownerFiles: [],
      documentAnchor: id,
      reason: "Metadata only; no visual runtime",
    })),
  ];
  await f.put(
    "design-system/coverage-inventory.json",
    JSON.stringify({
      schemaVersion: 1,
      entries: entries.map(({ id, sourceUrl }) => ({ id, sourceUrl })),
    }),
  );
  const save = () =>
    f.put("design-system/components.catalog.json", JSON.stringify({ entries }));
  await save();
  await f.put(
    "src/components/ui/button.tsx",
    'const Button = () => <button className="bg-primary h-[37px]">Save</button>; export { Button };',
  );
  await f.put(
    "tests/button.test.tsx",
    'import { Button as Action } from "@/components/ui/button"; render(<Action />);',
  );
  await f.put(
    "docs/design-system-components.md",
    '<a id="button"></a>\nButton\n<a id="S001"></a>\nGuide\n<a id="M001"></a>\nMetadata\n```tsx\nimport { Button } from "@/components/ui/button";\n<Button />;\n```',
  );
  const adoptionEntries = [
    "src/app/globals.css",
    "src/styles/foundations.generated.css",
    "src/styles/fonts.css",
    "src/components/ui/button.tsx",
  ].map((file) => ({
    file,
    classification: "presentation",
    componentIds: file.includes("button") ? ["C001"] : [],
    exceptions: file.endsWith("foundations.generated.css")
      ? [
          {
            pattern: "#172B4D",
            reason: "Generated authoritative token",
            source: "design-system/token-reference.generated.json",
            exitCondition: "Regenerate with token source",
          },
          {
            pattern: "#B6C2CF",
            reason: "Generated authoritative token",
            source: "design-system/token-reference.generated.json",
            exitCondition: "Regenerate with token source",
          },
        ]
      : file.endsWith("fonts.css")
        ? [
            {
              pattern: '"Atlassian Sans"',
              reason: "Verified official font face",
              source: "design-system/source.json",
              exitCondition: "Replace only with verified font source",
            },
          ]
        : [],
    reviewed: true,
  }));
  await f.put("docs/design-system.md", "Adoption guidance.");
  const saveAdoption = () =>
    f.put(
      "design-system/adoption.json",
      JSON.stringify({ schemaVersion: 1, entries: adoptionEntries }),
    );
  await saveAdoption();
  return { ...f, entries, save, adoptionEntries, saveAdoption };
}

test("valid component coverage verifies real aliases, exports and geometric layout", async (t) => {
  const { root } = await componentFixture(t);
  assert.deepEqual(
    (await checkDesignSystem({ root, phase: "components" })).errors,
    [],
  );
});

test("every_current_ui_owner_has_catalog_entry", async (t) => {
  const { root, put } = await componentFixture(t);
  await put(
    "src/components/ui/orphan.tsx",
    "export const Orphan = () => <div />;",
  );
  assert.ok(
    (await checkDesignSystem({ root, phase: "components" })).errors.some(
      (e) => e.includes("orphan.tsx") && e.includes("owner"),
    ),
  );
});

test("every_public_entry_has_documented_destination independent of catalog deletion", async (t) => {
  const f = await componentFixture(t);
  for (const id of ["C001", "S001", "M001"]) {
    const saved = f.entries.splice(
      f.entries.findIndex((e) => e.id === id),
      1,
    )[0];
    await f.save();
    assert.ok(
      (
        await checkDesignSystem({ root: f.root, phase: "components" })
      ).errors.some((e) => e.includes(id) && e.includes("inventory")),
      id,
    );
    f.entries.push(saved);
  }
});

test("unused_applicable_ui_requires_implementation_and_verification", async (t) => {
  const f = await componentFixture(t);
  await f.put(
    "src/components/ui/button.tsx",
    "// Button planned for future use\nexport {};",
  );
  await f.put("tests/button.test.tsx", 'const note = "Button exists";');
  const { errors } = await checkDesignSystem({
    root: f.root,
    phase: "components",
  });
  assert.ok(errors.some((e) => e.includes("C001") && e.includes("export")));
  assert.ok(
    errors.some((e) => e.includes("C001") && e.includes("verification")),
  );
});

test("examples_import_real_exports from docs and actual verification imports", async (t) => {
  const f = await componentFixture(t);
  await f.put(
    "docs/design-system-components.md",
    '<a id="button"></a>\n<a id="S001"></a>\n<a id="M001"></a>\n```tsx\nimport { Imaginary as Example } from "@/components/ui/button";\n<Example />;\n```',
  );
  await f.put(
    "tests/button.test.tsx",
    'import { Missing as Action } from "@/components/ui/button"; render(<Action />);',
  );
  const { errors } = await checkDesignSystem({
    root: f.root,
    phase: "components",
  });
  assert.ok(
    errors.some((e) => e.includes("Imaginary") && e.includes("export")),
  );
  assert.ok(errors.some((e) => e.includes("Missing") && e.includes("export")));
});

test("rejects_unreviewed_frontend_file_or_route including visual files outside components", async (t) => {
  const f = await componentFixture(t);
  await f.put("src/app/new/page.tsx", "export default () => <main />;");
  await f.put("src/lib/view.tsx", "export const View = () => <canvas />;");
  const { errors } = await checkDesignSystem({
    root: f.root,
    phase: "adoption",
  });
  assert.ok(
    errors.some(
      (e) => e.includes("src/app/new/page.tsx") && e.includes("review"),
    ),
  );
  assert.ok(
    errors.some((e) => e.includes("src/lib/view.tsx") && e.includes("review")),
  );
});

test("rejects_legacy_font_and_unregistered_visual_override using parsed TSX and CSS", async (t) => {
  const f = await componentFixture(t);
  await f.put(
    "src/components/ui/button.tsx",
    'import { Geist_Mono } from "next/font/google"; export const Button = () => <button className={cn("dark:bg-[#123456]", "text-slate-500")} style={{ fontFamily: "Arial", color: "#abc", width: 37 }} />;',
  );
  await f.put(
    "src/styles/fonts.css",
    "/* color: #fake; */ .skin { background-color: rgb(1, 2, 3); width: 37px; }",
  );
  const { errors } = await checkDesignSystem({
    root: f.root,
    phase: "adoption",
  });
  for (const expected of [
    "legacy font",
    "bg-[#123456]",
    "text-slate-500",
    "Arial",
    "#abc",
    "rgb(1, 2, 3)",
  ])
    assert.ok(
      errors.some((e) => e.includes(expected)),
      expected,
    );
  assert.ok(!errors.some((e) => e.includes("#fake") || e.includes("37")));
});

test("allows_explained_engineering_content_exception and rejects incomplete justification", async (t) => {
  const f = await componentFixture(t);
  await f.put(
    "src/components/ui/button.tsx",
    'export const Button = () => <canvas style={{ color: "#00ff00", width: 37 }} />;',
  );
  const entry = f.adoptionEntries.find((e) => e.file.endsWith("button.tsx"));
  entry.exceptions.push({
    pattern: "#00ff00",
    reason: "Engineering stress legend reproduces source data",
    source: "docs/engineering-renderer.md",
    exitCondition: "Remove when source legend is no longer rendered",
  });
  await f.saveAdoption();
  assert.deepEqual(
    (await checkDesignSystem({ root: f.root, phase: "adoption" })).errors,
    [],
  );
  delete entry.exceptions[0].exitCondition;
  await f.saveAdoption();
  assert.ok(
    (await checkDesignSystem({ root: f.root, phase: "adoption" })).errors.some(
      (e) => e.includes("exitCondition"),
    ),
  );
});

test("rejects_missing_component_export_or_doc_anchor", async (t) => {
  const f = await componentFixture(t);
  await f.put(
    "src/components/ui/button.tsx",
    "const Button = () => <button />;",
  );
  await f.put("docs/design-system-components.md", "No anchors.");
  const { errors } = await checkDesignSystem({
    root: f.root,
    phase: "adoption",
  });
  assert.ok(errors.some((e) => e.includes("C001") && e.includes("export")));
  assert.ok(errors.some((e) => e.includes("C001") && e.includes("anchor")));
});

test("does not treat negative legacy-font assertions as rendered typography", async (t) => {
  const f = await componentFixture(t);
  const file = "src/components/__tests__/font.test.tsx";
  await f.put(
    file,
    'expect(css).not.toContain("--font-noto-sans-sc"); expect(css).not.toContain("Geist Mono"); // font-[Noto_Sans_SC]',
  );
  f.adoptionEntries.push({
    file,
    classification: "test-support",
    componentIds: [],
    exceptions: [],
    reviewed: true,
  });
  await f.saveAdoption();
  assert.deepEqual(
    (await checkDesignSystem({ root: f.root, phase: "adoption" })).errors,
    [],
  );
  await f.put(
    "src/components/ui/button.tsx",
    'export const Button = () => <button className="font-[Noto_Sans_SC]" />;',
  );
  assert.ok(
    (await checkDesignSystem({ root: f.root, phase: "adoption" })).errors.some(
      (e) => e.includes("legacy font"),
    ),
  );
});

test("generated foundations exempt literals only with current hash and verified source snapshot", async (t) => {
  const f = await componentFixture(t);
  const file = "src/styles/foundations.generated.css";
  const generated =
    "/* Generated from @atlaskit/tokens 20.9.0; do not edit. */\n:root { --ds-text: #172B4D; } .dark { --ds-text: #B6C2CF; }";
  await f.put(file, generated);
  const source = JSON.parse(
    await readFile(path.join(f.root, "design-system/source.json"), "utf8"),
  );
  source.archive = {
    path: "design-system/vendor/tokens.tgz",
    sha256: createHash("sha256")
      .update("verified-upstream-snapshot")
      .digest("hex"),
  };
  await f.put("design-system/source.json", JSON.stringify(source));
  await f.put(source.archive.path, "verified-upstream-snapshot");
  await f.put(
    "scripts/generate-design-system.mjs",
    "// Verified generator fixture; actual regeneration is a separate gate.",
  );
  const entry = f.adoptionEntries.find((entry) => entry.file === file);
  entry.exceptions = [];
  entry.generatedArtifact = {
    sha256: createHash("sha256").update(generated).digest("hex"),
    generator: "scripts/generate-design-system.mjs",
    source: "design-system/source.json",
  };
  await f.saveAdoption();
  assert.deepEqual(
    (await checkDesignSystem({ root: f.root, phase: "adoption" })).errors,
    [],
  );
  await f.put(file, generated + "\nbody { color: #abcdef; }");
  const changed = await checkDesignSystem({ root: f.root, phase: "adoption" });
  assert.ok(
    changed.errors.some(
      (error) =>
        error.includes("generatedArtifact") && error.includes("SHA-256"),
    ),
  );
  assert.ok(changed.errors.some((error) => error.includes("#abcdef")));
  await f.put(file, generated);
  const approvedDigest = entry.generatedArtifact.sha256;
  entry.generatedArtifact.sha256 = "0".repeat(64);
  await f.saveAdoption();
  assert.ok(
    (await checkDesignSystem({ root: f.root, phase: "adoption" })).errors.some(
      (error) =>
        error.includes("generatedArtifact") && error.includes("SHA-256"),
    ),
  );
  entry.generatedArtifact.sha256 = approvedDigest;
  await f.saveAdoption();
  await f.put(source.archive.path, "tampered snapshot");
  assert.ok(
    (await checkDesignSystem({ root: f.root, phase: "adoption" })).errors.some(
      (error) =>
        error.includes("generatedArtifact") &&
        error.includes("source snapshot"),
    ),
  );
});

test("accepts token-backed typed typography, composed shadow and system semantic colors", async (t) => {
  const f = await componentFixture(t);
  await f.put(
    "src/components/ui/button.tsx",
    'export const Button = () => <button className="font-[number:var(--ds-font-weight-medium)] text-[inherit] dark:outline-[CanvasText] shadow-[0_1px_2px_var(--ds-border)] disabled:bg-[var(--ds-background-disabled)]! bg-[var(--ds-background-selected)]/50 bg-[linear-gradient(to_bottom,var(--color-background),transparent)]" style={{ color: "CanvasText", fontFamily: "inherit" }} />;',
  );
  assert.deepEqual(
    (await checkDesignSystem({ root: f.root, phase: "adoption" })).errors,
    [],
  );
  await f.put(
    "src/components/ui/button.tsx",
    'export const Button = () => <button className="font-[Arial] bg-red-500 shadow-[0_1px_#fff_var(--ds-border)]" />;',
  );
  const { errors } = await checkDesignSystem({
    root: f.root,
    phase: "adoption",
  });
  for (const value of ["font-[Arial]", "bg-red-500", "#fff"])
    assert.ok(
      errors.some((error) => error.includes(value)),
      value,
    );
});

test("official ApprovalCard snapshot cannot silently become a custom fork", async (t) => {
  const f = await componentFixture(t);
  const file = "src/components/assistant-ui/elements/approval-card.tsx";
  const content =
    'export const ApprovalCard = () => <div data-slot="approval-card" className="rounded-[20px] text-[13.5px] bg-red-600" />;';
  await f.put(file, content);
  const entry = {
    file,
    classification: "presentation",
    componentIds: [],
    exceptions: [],
    reviewed: true,
    upstreamArtifact: {
      registry: "https://r.assistant-ui.com/base/elements-approval-card.json",
      sha256: createHash("sha256").update(content).digest("hex"),
      bridge: "src/app/globals.css",
    },
  };
  f.adoptionEntries.push(entry);
  await f.saveAdoption();
  assert.deepEqual(
    (await checkDesignSystem({ root: f.root, phase: "adoption" })).errors,
    [],
  );
  await f.put(file, content + "\n// local fork");
  let result = await checkDesignSystem({ root: f.root, phase: "adoption" });
  assert.ok(result.errors.some((x) => x.includes("fingerprint mismatch")));
  assert.ok(result.errors.some((x) => x.includes("bg-red-600")));
  await f.put(file, content);
  entry.file = "src/components/ui/button.tsx";
  await f.put(entry.file, content);
  await f.saveAdoption();
  result = await checkDesignSystem({ root: f.root, phase: "adoption" });
  assert.ok(result.errors.some((x) => x.includes("fingerprint mismatch")));
});
