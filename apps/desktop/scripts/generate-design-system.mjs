import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import { mkdtemp, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as prettier from "prettier";

const desktop = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "..",
);
const begin = "<!-- BEGIN GENERATED TOKEN REFERENCE -->";
const end = "<!-- END GENERATED TOKEN REFERENCE -->";
const json = (value) => JSON.stringify(value, null, 2) + "\n";

export async function buildArtifacts({
  releaseDir,
  source,
  annotations,
  foundationsMarkdown,
}) {
  const pkg = JSON.parse(
    await readFile(path.join(releaseDir, "package.json"), "utf8"),
  );
  if (pkg.name !== source.name || pkg.version !== source.version)
    throw new Error("source package name or version mismatch");
  if (pkg.license !== source.license || pkg.license !== "Apache-2.0")
    throw new Error("source license mismatch");
  const license = await readFile(path.join(releaseDir, "LICENSE"), "utf8");
  if (!/Apache License,?\s+Version 2\.0/u.test(license))
    throw new Error("source LICENSE text mismatch");
  const apacheBytes = await readFile(
    path.join(desktop, source.apacheLicense.path),
  );
  if (
    createHash("sha256").update(apacheBytes).digest("hex") !==
    source.apacheLicense.sha256
  )
    throw new Error("Apache license SHA-256 mismatch");
  const apacheLicense = apacheBytes.toString("utf8");
  if (!/Apache License\s+Version 2\.0, January 2004/u.test(apacheLicense))
    throw new Error("Apache license text mismatch");
  if (source.featureConditions?.["platform-dst-tokens-finesse"] !== false)
    throw new Error(
      "selected theme requires platform-dst-tokens-finesse disabled",
    );
  if (
    JSON.stringify(source.selectedThemes) !==
    JSON.stringify([
      "light",
      "dark",
      "spacing",
      "shape",
      "typography",
      "motion",
    ])
  )
    throw new Error("unsupported selected themes");
  const require = createRequire(path.join(releaseDir, "package.json"));
  const load = (p) => require(path.join(releaseDir, "dist/cjs", p));
  const metadata = new Map(
    load("entry-points/token-metadata.codegen.js").tokens.map((token) => [
      token.name,
      token,
    ]),
  );
  const names = load("artifacts/token-names.js").default;
  const lifecycle = new Map(
    load("artifacts/replacement-mapping.js").default.map((entry) => [
      entry.path,
      entry,
    ]),
  );
  for (const name of metadata.keys())
    if (!Object.hasOwn(names, name))
      throw new Error(`${name}: official metadata has no token-name mapping`);
  for (const name of Object.keys(annotations))
    if (!Object.hasOwn(names, name))
      throw new Error(`${name}: annotation has no official token`);
  const themes = {};
  const raw = {};
  for (const theme of [
    "light",
    "dark",
    "spacing",
    "shape",
    "typography",
    "motion",
  ]) {
    const css = load(`artifacts/themes/atlassian-${theme}.js`).default;
    themes[theme] = {
      css,
      values: Object.fromEntries(
        [...css.matchAll(/(--ds-[\w-]+):\s*([^;]+);/g)].map((m) => [
          m[1],
          m[2].trim(),
        ]),
      ),
    };
    raw[theme] = new Map(
      load(`artifacts/tokens-raw/atlassian-${theme}.js`).default.map(
        (entry) => [entry.cleanName, entry],
      ),
    );
  }
  for (const [name, variable] of Object.entries(names)) {
    let firstState;
    for (const [theme, entries] of Object.entries(raw)) {
      const entry = entries.get(name);
      if (!entry) continue;
      if (firstState && entry.attributes.state !== firstState)
        throw new Error(`${name}: classification mismatch in ${theme}`);
      firstState = entry.attributes.state;
      if (
        metadata.has(name) &&
        metadata.get(name).description !== entry.attributes.description
      )
        throw new Error(`${name}: description mismatch in ${theme}`);
      const state = lifecycle.get(name)?.state;
      if (state && entry.attributes.state !== state)
        throw new Error(`${name}: classification mismatch in ${theme}`);
      const actual = themes[theme].values[variable];
      if (actual === undefined)
        throw new Error(`${name}: missing theme value in ${theme}`);
      if (
        (theme === "light" || theme === "dark") &&
        actual !== undefined &&
        typeof entry.value === "string" &&
        actual !== entry.value
      )
        throw new Error(`${name}: theme value mismatch in ${theme}`);
    }
  }
  const tokens = Object.entries(names).map(([name, cssVariable]) => {
    const local = annotations[name];
    const official = metadata.get(name);
    const attrs =
      Object.values(raw)
        .map((entries) => entries.get(name)?.attributes)
        .find(Boolean) || {};
    const sourceDigest = createHash("sha256")
      .update(
        `${official?.description || attrs.description || ""}\n${official?.usageGuidelines?.usage || ""}`,
      )
      .digest("hex");
    const placeholder =
      /^(?:待补充|待整理|待完善|暂无|占位|TODO|N\/A)[。.!！]?$/iu;
    if (
      !local ||
      typeof local.usage !== "string" ||
      !local.usage.trim() ||
      !/[\u3400-\u9fff]/u.test(local.usage) ||
      placeholder.test(local.usage.trim())
    )
      throw new Error(`missing Chinese usage annotation for ${name}`);
    if (local.sourceDigest !== sourceDigest)
      throw new Error(`${name}: Chinese annotation source changed`);
    if (
      official?.usageGuidelines?.usage &&
      (typeof local.guidance !== "string" ||
        !/[\u3400-\u9fff]/u.test(local.guidance) ||
        placeholder.test(local.guidance.trim()))
    )
      throw new Error(`missing Chinese guidance annotation for ${name}`);
    const sourceIds = [
      ...new Set(
        Object.values(raw)
          .map((entries) => entries.get(name)?.name)
          .filter((id) => id && id !== name),
      ),
    ];
    const life = lifecycle.get(name) || {};
    const state = life.state || attrs.state || "unknown";
    const values = Object.fromEntries(
      Object.entries(themes)
        .filter(([, theme]) => Object.hasOwn(theme.values, cssVariable))
        .map(([name, theme]) => [name, theme.values[cssVariable]]),
    );
    const special = name.includes("UNSAFE")
      ? "unsafe"
      : name.includes(".rovo.") || name.startsWith("font.family.brand.")
        ? "brand-specific"
        : null;
    const foundationAvailable =
      state === "active" && !special && Object.keys(values).length > 0;
    return {
      name,
      cssVariable,
      category: attrs.group || name.split(".")[0],
      description: official?.description || attrs.description || null,
      usageGuidelines: official?.usageGuidelines || null,
      state,
      introduced: attrs.introduced || null,
      replacement: life.replacement || attrs.replacement || null,
      special,
      foundationAvailable,
      sourceIds,
      annotation: local,
      values,
    };
  });
  const active = new Set(
    tokens.filter((t) => t.foundationAvailable).map((t) => t.cssVariable),
  );
  const declarations = (theme) =>
    Object.entries(themes[theme].values)
      .filter(([name]) => active.has(name))
      .map(([name, value]) => `  ${name}: ${value};`)
      .join("\n");
  const motionSelectorIndex = themes.motion.css.indexOf("html[");
  if (motionSelectorIndex < 0) throw new Error("motion theme selector missing");
  const keyframes = themes.motion.css.slice(0, motionSelectorIndex).trim();
  const css = `/* Generated from @atlaskit/tokens ${pkg.version}; do not edit. License: /design-system/LICENSE.atlaskit-tokens */\n${keyframes}\n:root {\n${["light", "spacing", "shape", "typography", "motion"].map(declarations).filter(Boolean).join("\n")}\n}\n.dark {\n${declarations("dark")}\n}\n`;
  const esc = (s) =>
    String(s ?? "未提供")
      .replaceAll("|", "\\|")
      .replaceAll("\n", " ");
  const line = (t) =>
    `| \`${t.name}\` | \`${t.cssVariable}\` | ${esc(t.annotation.usage)}${t.annotation.guidance ? `<br>${esc(t.annotation.guidance)}` : "<br>官方 metadata 未提供额外 usage 指导。"}${t.usageGuidelines?.cssProperties?.length ? `<br>官方 CSS 属性：${esc(t.usageGuidelines.cssProperties.join(", "))}` : ""} | ${esc(
      Object.entries(t.values)
        .map(([k, v]) => `${k}: ${v}`)
        .join("; ") || "该主题未提供",
    )} | 官方组 ${esc(t.category)} / ${esc(t.state)} / ${esc(t.introduced)}${t.replacement ? ` / 官方建议替代 ${esc(t.replacement)}` : ""}${t.special ? ` / ${esc(t.special)}` : ""}${t.sourceIds.length ? ` / 原始内部标识 ${esc(t.sourceIds.join(", "))}` : ""} | ${t.foundationAvailable ? `基础 CSS 已定义：\`var(${t.cssVariable})\`；基础入口全局可用，组件／业务按适用语义调用，采用情况见项目规范` : "仅登记；当前基础 CSS 未启用"} |`;
  const groups = new Map();
  for (const token of tokens) {
    const parts = token.name.split(".");
    const section =
      parts[0] === "space" && /^\d/u.test(parts[1])
        ? "space"
        : parts.slice(0, Math.min(2, parts.length)).join(".");
    if (!groups.has(section)) groups.set(section, []);
    groups.get(section).push(token);
  }
  const tables = [...groups]
    .map(
      ([section, entries]) =>
        `### ${section}\n\n| 官方名称 | CSS 属性 | 中文用途与指导 | 实际主题值 | 状态 / 引入版本 / 替代 | 本地基础层调用与采用状态 |\n| --- | --- | --- | --- | --- | --- |\n${entries.map(line).join("\n")}`,
    )
    .join("\n\n");
  if (
    foundationsMarkdown.split(begin).length !== 2 ||
    foundationsMarkdown.split(end).length !== 2 ||
    foundationsMarkdown.indexOf(begin) > foundationsMarkdown.indexOf(end)
  )
    throw new Error("foundations token appendix markers missing or duplicated");
  const appendix = `${begin}\n\n以下记录由冻结的 \`@atlaskit/tokens ${pkg.version}\` 官方 metadata、名称映射和实际主题产物生成，按公开名称领域分组。版本是引入版本，阶段沿用来源原值；未标明发布阶段不推断为 GA。主题值来自对应主题 CSS，并非 metadata 的 exampleValue。原始内部标识保留来源中的 \`[default]\`，它不是额外的公开调用名称。\n\n${tables}\n\n${end}`;
  const doc =
    foundationsMarkdown.slice(0, foundationsMarkdown.indexOf(begin)) +
    appendix +
    foundationsMarkdown.slice(foundationsMarkdown.indexOf(end) + end.length);
  const format = async (name, content) => {
    const filepath = path.join(desktop, name);
    const options = await prettier.resolveConfig(filepath);
    return prettier.format(content, { ...options, filepath });
  };
  const [formattedCss, formattedReference, formattedDoc] = await Promise.all([
    format("src/styles/foundations.generated.css", css),
    format(
      "design-system/token-reference.generated.json",
      json({
        source: { name: pkg.name, version: pkg.version, license: pkg.license },
        tokens,
      }),
    ),
    format("docs/design-system-foundations.md", doc),
  ]);
  return new Map([
    ["src/styles/foundations.generated.css", formattedCss],
    [
      "public/design-system/LICENSE.atlaskit-tokens",
      `${pkg.name} ${pkg.version}\n\n${license}\n\n${apacheLicense}`,
    ],
    ["design-system/token-reference.generated.json", formattedReference],
    ["docs/design-system-foundations.md", formattedDoc],
  ]);
}

async function main() {
  const source = JSON.parse(
    await readFile(path.join(desktop, "design-system/source.json"), "utf8"),
  );
  const bytes = await readFile(path.join(desktop, source.archive.path));
  const hash = createHash("sha256").update(bytes).digest("hex");
  if (hash !== source.archive.sha256)
    throw new Error("source archive SHA-256 mismatch");
  const temp = await mkdtemp(path.join(os.tmpdir(), "opendesign-ads-"));
  try {
    execFileSync("tar", [
      "-xzf",
      path.join(desktop, source.archive.path),
      "-C",
      temp,
    ]);
    const annotations = JSON.parse(
      await readFile(
        path.join(desktop, "design-system/tokens.zh-CN.json"),
        "utf8",
      ),
    );
    const foundationsMarkdown = await readFile(
      path.join(desktop, "docs/design-system-foundations.md"),
      "utf8",
    );
    const artifacts = await buildArtifacts({
      releaseDir: path.join(temp, "package"),
      source,
      annotations,
      foundationsMarkdown,
    });
    for (const [name, content] of artifacts) {
      const target = path.join(desktop, name);
      if (process.argv.includes("--check")) {
        const current = await readFile(target, "utf8").catch(() => null);
        if (current !== content) throw new Error(`${name} is stale`);
      } else {
        await mkdir(path.dirname(target), { recursive: true });
        await writeFile(target, content);
      }
    }
  } finally {
    await rm(temp, { recursive: true, force: true });
  }
}

if (
  process.argv[1] &&
  path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)
)
  main().catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
