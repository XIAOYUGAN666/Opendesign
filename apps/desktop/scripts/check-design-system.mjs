import { readFile, readdir } from "node:fs/promises";
import { createHash } from "node:crypto";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";
import ts from "typescript";

// Next owns the installed CSS parser; resolve through its package rather than a
// hoisted, undeclared dependency or a hand-written CSS regular expression.
const require = createRequire(import.meta.url);
const postcss = createRequire(require.resolve("next/package.json"))("postcss");

async function filesUnder(root, folder) {
  const result = [];
  for (const entry of await readdir(path.resolve(root, folder), {
    withFileTypes: true,
  }).catch(() => [])) {
    const file = `${folder}/${entry.name}`;
    if (entry.isDirectory()) result.push(...(await filesUnder(root, file)));
    else if (entry.isFile()) result.push(file);
  }
  return result;
}

function syntax(file, content) {
  return ts.createSourceFile(
    file,
    content,
    ts.ScriptTarget.Latest,
    true,
    file.endsWith("x") ? ts.ScriptKind.TSX : ts.ScriptKind.TS,
  );
}

function visit(node, callback) {
  callback(node);
  ts.forEachChild(node, (child) => visit(child, callback));
}

const visualProperties = new Set([
  "color",
  "background",
  "background-color",
  "border-color",
  "outline-color",
  "fill",
  "stroke",
  "font-family",
  "font-size",
  "font-weight",
  "line-height",
  "letter-spacing",
  "border-radius",
  "box-shadow",
  "text-shadow",
  "animation",
  "transition",
  "transition-duration",
  "animation-duration",
]);
const cssProperty = (name) =>
  name.replace(/[A-Z]/gu, (letter) => `-${letter.toLowerCase()}`);
const systemColor =
  /^(?:Canvas|CanvasText|LinkText|VisitedText|ActiveText|ButtonFace|ButtonText|ButtonBorder|Field|FieldText|Highlight|HighlightText|SelectedItem|SelectedItemText|Mark|MarkText|GrayText|AccentColor|AccentColorText)$/iu;
const rawPaint =
  /(?:#[\da-f]{3,8}\b|\b(?:oklch|oklab|rgba?|hsla?|hwb|lab|lch)\()/iu;
const semanticValue = (value) =>
  /^(?:inherit|initial|unset|revert(?:-layer)?|none|transparent|currentcolor|0(?:px|ms|s)?|normal|auto)$/iu.test(
    value.trim(),
  ) ||
  systemColor.test(value.trim()) ||
  (/^(?:var\(|calc\(|color-mix\(|(?:linear|radial|conic)-gradient\()/u.test(
    value.trim(),
  ) &&
    /var\(--/u.test(value) &&
    !rawPaint.test(value) &&
    !/\b(?:white|black|red|orange|yellow|green|blue|purple|gray|grey)\b/iu.test(
      value.replace(/var\(--[\w-]+\)/gu, ""),
    ));
const legacyFont =
  /(?:noto[-_ ]?sans[-_ ]?sc|geist[-_ ]?mono|--font-(?:noto|geist))/iu;

function classContext(node, ast) {
  for (let ancestor = node.parent; ancestor; ancestor = ancestor.parent) {
    if (ts.isJsxAttribute(ancestor))
      return ancestor.name.getText(ast) === "className";
    if (
      ts.isCallExpression(ancestor) &&
      /^(?:cn|cva|clsx|classNames|twMerge|tv)$/u.test(
        ancestor.expression.getText(ast),
      )
    )
      return true;
    if (
      (ts.isVariableDeclaration(ancestor) ||
        ts.isFunctionDeclaration(ancestor)) &&
      ancestor.name &&
      /(?:class|variant)/iu.test(ancestor.name.getText(ast))
    )
      return true;
  }
  return false;
}

function baseUtility(value) {
  let depth = 0;
  let offset = 0;
  for (let index = 0; index < value.length; index++) {
    if (value[index] === "[") depth++;
    else if (value[index] === "]") depth--;
    else if (value[index] === ":" && depth === 0) offset = index + 1;
  }
  return value.slice(offset);
}

function semanticUtility(utility) {
  const match = utility.match(
    /^([a-z-]+)-\[(.*)\](?:\/(?:\d+(?:\.\d+)?|\[[^\]]+\]))?!?$/u,
  );
  if (!match) return false;
  const body = match[2]
    .replace(/^(?:number|length|color|family-name):/u, "")
    .replaceAll("_", " ");
  return (
    semanticValue(body) ||
    /^--[a-z\d-]+$/iu.test(body) ||
    (match[1] === "shadow" && /var\(--/u.test(body) && !rawPaint.test(body))
  );
}

function visualFindings(file, content, ast) {
  const findings = [];
  const add = (value, label = "unregistered visual override") =>
    findings.push({ value, label });
  const declaration = (property, value) => {
    if (legacyFont.test(value)) add(value, "legacy font");
    if (
      (visualProperties.has(cssProperty(property)) ||
        (property.startsWith("--") &&
          /(?:#[\da-f]{3,8}\b|(?:oklch|rgba?|hsla?)\()/iu.test(value))) &&
      !semanticValue(value)
    )
      add(value);
  };
  if (file.endsWith(".css")) {
    try {
      postcss
        .parse(content, { from: file })
        .walkDecls((node) => declaration(node.prop, node.value));
    } catch (error) {
      add(error.reason ?? "invalid CSS", "CSS parse error");
    }
  } else {
    visit(ast, (node) => {
      if (
        ts.isImportDeclaration(node) &&
        node.moduleSpecifier.text.startsWith("next/font")
      )
        add(node.getText(ast), "legacy font");
      if (
        ts.isStringLiteralLike(node) ||
        ts.isTemplateHead(node) ||
        ts.isTemplateMiddle(node) ||
        ts.isTemplateTail(node)
      ) {
        if (classContext(node, ast)) {
          if (legacyFont.test(node.text)) add(node.text, "legacy font");
          for (const value of node.text.split(/\s+/u)) {
            // Geometry is deliberately excluded: e.g. h-[37px], grid columns,
            // viewport dimensions and engineering coordinates are not a skin.
            const utility = baseUtility(value);
            if (
              /^(?:bg|text|border|ring|outline|fill|stroke|shadow|decoration)-(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d/u.test(
                utility,
              ) ||
              (/^(?:bg|text|border|ring|outline|fill|stroke|shadow|font|rounded|leading|tracking|duration|ease)-\[/u.test(
                utility,
              ) &&
                !semanticUtility(utility)) ||
              /^(?:bg|text|border|ring|fill|stroke)-(?:black|white)(?:\/\d+)?$/u.test(
                utility,
              )
            )
              add(value);
          }
        }
      }
      if (
        ts.isJsxAttribute(node) &&
        node.name.getText(ast) === "style" &&
        node.initializer &&
        ts.isJsxExpression(node.initializer) &&
        node.initializer.expression &&
        ts.isObjectLiteralExpression(node.initializer.expression)
      ) {
        for (const property of node.initializer.expression.properties) {
          if (!ts.isPropertyAssignment(property)) continue;
          const name = property.name.getText(ast).replace(/^['"]|['"]$/gu, "");
          const value = property.initializer;
          if (ts.isStringLiteralLike(value) || ts.isNumericLiteral(value))
            declaration(name, value.text);
        }
      }
    });
  }
  return [
    ...new Map(
      findings.map((item) => [`${item.label}:${item.value}`, item]),
    ).values(),
  ];
}

const desktop = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "..",
);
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

/** Static provenance/coverage checks complement, rather than replace, rendered tests. */
export async function checkDesignSystem({
  phase = "foundations",
  root = desktop,
}) {
  const errors = [];
  if (!["foundations", "components", "adoption"].includes(phase))
    return { errors: [`Unknown design-system phase: ${phase}`] };
  const read = async (file) => {
    const target = path.resolve(root, file);
    if (!target.startsWith(path.resolve(root) + path.sep)) {
      errors.push(`${file}: path escapes Desktop`);
      return "";
    }
    try {
      return await readFile(target, "utf8");
    } catch {
      errors.push(`${file}: required file missing`);
      return "";
    }
  };
  const load = async (file) => {
    try {
      return JSON.parse(await read(file));
    } catch {
      errors.push(`${file}: invalid JSON`);
      return {};
    }
  };
  const sourceCache = new Map();
  const getSyntax = async (file) => {
    if (!sourceCache.has(file))
      sourceCache.set(file, syntax(file, await read(file)));
    return sourceCache.get(file);
  };
  const resolveLocal = async (importer, specifier) => {
    if (!specifier.startsWith("@/") && !specifier.startsWith(".")) return null;
    const base = specifier.startsWith("@/")
      ? `src/${specifier.slice(2)}`
      : path.posix.normalize(
          path.posix.join(path.posix.dirname(importer), specifier),
        );
    if (!base.startsWith("src/") && !base.startsWith("tests/")) return null;
    for (const candidate of [
      base,
      `${base}.tsx`,
      `${base}.ts`,
      `${base}/index.tsx`,
      `${base}/index.ts`,
    ]) {
      try {
        await readFile(path.resolve(root, candidate));
        return candidate;
      } catch {
        /* next source extension */
      }
    }
    return base;
  };
  const exportsCache = new Map();
  const actualExports = async (file, seen = new Set()) => {
    if (exportsCache.has(file)) return exportsCache.get(file);
    if (seen.has(file)) return new Set();
    seen.add(file);
    const ast = await getSyntax(file);
    const names = new Set();
    const locals = new Set();
    for (const node of ast.statements) {
      if (
        ((ts.isFunctionDeclaration(node) && node.body) ||
          ts.isClassDeclaration(node)) &&
        node.name
      )
        locals.add(node.name.text);
      if (ts.isVariableStatement(node))
        for (const item of node.declarationList.declarations)
          if (ts.isIdentifier(item.name) && item.initializer)
            locals.add(item.name.text);
      if (
        ts.isImportDeclaration(node) &&
        node.importClause &&
        !node.importClause.isTypeOnly
      ) {
        if (node.importClause.name) locals.add(node.importClause.name.text);
        const bindings = node.importClause.namedBindings;
        if (bindings && ts.isNamespaceImport(bindings))
          locals.add(bindings.name.text);
        else if (bindings)
          for (const item of bindings.elements)
            if (!item.isTypeOnly) locals.add(item.name.text);
      }
    }
    for (const node of ast.statements) {
      if (ts.isExportAssignment(node) && !node.isExportEquals)
        names.add("default");
      if (ts.isExportDeclaration(node) && !node.isTypeOnly) {
        const target = node.moduleSpecifier
          ? await resolveLocal(file, node.moduleSpecifier.text)
          : null;
        const targetNames = target ? await actualExports(target, seen) : null;
        if (node.exportClause && ts.isNamedExports(node.exportClause)) {
          for (const item of node.exportClause.elements)
            if (
              !item.isTypeOnly &&
              (targetNames ?? locals).has((item.propertyName ?? item.name).text)
            )
              names.add(item.name.text);
        } else if (targetNames)
          for (const name of targetNames)
            if (name !== "default") names.add(name);
      }
      if (
        node.modifiers?.some(
          (modifier) => modifier.kind === ts.SyntaxKind.ExportKeyword,
        ) &&
        !ts.isInterfaceDeclaration(node) &&
        !ts.isTypeAliasDeclaration(node)
      ) {
        if (
          node.modifiers.some(
            (modifier) => modifier.kind === ts.SyntaxKind.DefaultKeyword,
          )
        )
          names.add("default");
        else if (ts.isVariableStatement(node)) {
          for (const item of node.declarationList.declarations)
            if (ts.isIdentifier(item.name) && item.initializer)
              names.add(item.name.text);
        } else if (node.name && (!ts.isFunctionDeclaration(node) || node.body))
          names.add(node.name.text);
      }
    }
    exportsCache.set(file, names);
    return names;
  };
  const inspectImports = async (file, ast, seen = new Set()) => {
    if (seen.has(file)) return new Set();
    seen.add(file);
    const usedOwners = new Set();
    const identifiers = new Set();
    visit(ast, (node) => {
      // Import declarations themselves must not count as verification use.
      if (
        ts.isIdentifier(node) &&
        !ts.isImportClause(node.parent) &&
        !ts.isImportSpecifier(node.parent) &&
        !ts.isNamespaceImport(node.parent)
      )
        identifiers.add(node.text);
    });
    for (const node of ast.statements) {
      if (
        !ts.isImportDeclaration(node) ||
        !node.importClause ||
        node.importClause.isTypeOnly
      )
        continue;
      const target = await resolveLocal(file, node.moduleSpecifier.text);
      if (!target || !target.startsWith("src/components/")) continue;
      const names = await actualExports(target);
      const bindings = [];
      if (node.importClause.name)
        bindings.push(["default", node.importClause.name.text]);
      const named = node.importClause.namedBindings;
      if (named && ts.isNamedImports(named))
        for (const item of named.elements)
          if (!item.isTypeOnly)
            bindings.push([
              (item.propertyName ?? item.name).text,
              item.name.text,
            ]);
      if (named && ts.isNamespaceImport(named)) {
        visit(ast, (child) => {
          if (
            ts.isPropertyAccessExpression(child) &&
            child.expression.getText(ast) === named.name.text
          )
            bindings.push([child.name.text, named.name.text]);
        });
      }
      for (const [original, local] of bindings) {
        if (!names.has(original))
          errors.push(
            `${file}: ${original} is not an actual export of ${target}`,
          );
        else if (identifiers.has(local)) usedOwners.add(target);
      }
    }
    // A test rendering a real composition (DataTable -> Table) verifies its
    // actual dependencies too. Only traverse used, resolvable runtime imports.
    for (const owner of [...usedOwners]) {
      for (const dependency of await inspectImports(
        owner,
        await getSyntax(owner),
        seen,
      ))
        usedOwners.add(dependency);
    }
    return usedOwners;
  };
  const source = await load("design-system/source.json");
  const reference = await load("design-system/token-reference.generated.json");
  if (
    !Array.isArray(reference.tokens) ||
    !reference.tokens.length ||
    reference.source?.version !== source.version
  )
    errors.push(
      "design-system/token-reference.generated.json: missing tokens or source version mismatch",
    );
  const css = await read("src/styles/foundations.generated.css");
  for (const token of reference.tokens ?? []) {
    if (token.foundationAvailable && !css.includes(`${token.cssVariable}:`))
      errors.push(
        `src/styles/foundations.generated.css: enabled ${token.cssVariable} missing`,
      );
    if (!token.annotation?.usage?.trim())
      errors.push(
        `design-system/token-reference.generated.json: ${token.name} missing Chinese usage`,
      );
  }
  const prose = await read("docs/design-system-foundations.md");
  for (const topic of [...topics, "token-reference"]) {
    const marker = `id="${topic}"`;
    const offset = prose.indexOf(marker);
    if (offset < 0) {
      errors.push(
        `docs/design-system-foundations.md: missing ${topic} guidance anchor`,
      );
      continue;
    }
    const start = prose.indexOf("\n", offset);
    const next = prose.indexOf('<a id="', start);
    const body = prose
      .slice(start, next < 0 ? undefined : next)
      .replace(/^#{1,6}.*$/gmu, "")
      .replace(/<!--[\s\S]*?-->/gu, "")
      .trim();
    if (!body)
      errors.push(`docs/design-system-foundations.md: empty ${topic} guidance`);
  }
  const globals = await read("src/app/globals.css");
  for (const sheet of ["foundations.generated.css", "fonts.css"])
    if (!globals.includes(`../styles/${sheet}`))
      errors.push(`src/app/globals.css: missing ${sheet} import`);
  if (/--font-(?:noto-sans-sc|geist-mono)/u.test(globals))
    errors.push("src/app/globals.css: previous primary font variables remain");
  await read("src/styles/fonts.css");
  if (!Array.isArray(source.fonts) || !source.fonts.length)
    errors.push("design-system/source.json: no verified font assets");
  for (const font of source.fonts ?? []) {
    const target = path.resolve(root, font.path ?? "");
    if (!target.startsWith(path.resolve(root) + path.sep)) {
      errors.push("design-system/source.json: font path escapes Desktop");
      continue;
    }
    try {
      const bytes = await readFile(target);
      if (createHash("sha256").update(bytes).digest("hex") !== font.sha256)
        errors.push(`${font.path}: font SHA-256 mismatch`);
      if (font.license !== "OFL-1.1")
        errors.push(`${font.path}: unverified font license`);
    } catch {
      errors.push(`${font.path}: font asset missing`);
    }
  }
  const license = await read("public/fonts/atlassian/LICENSE");
  if (!license.includes("SIL OPEN FONT LICENSE Version 1.1"))
    errors.push("public/fonts/atlassian/LICENSE: OFL notice missing");
  if (phase !== "foundations") {
    const catalog = await load("design-system/components.catalog.json");
    const entries = Array.isArray(catalog) ? catalog : catalog.entries;
    if (!Array.isArray(entries) || !entries.length)
      errors.push(
        "design-system/components.catalog.json: component catalog missing",
      );
    const componentProse = await read("docs/design-system-components.md");
    const inventory = await load("design-system/coverage-inventory.json");
    if (!Array.isArray(inventory.entries) || !inventory.entries.length)
      errors.push(
        "design-system/coverage-inventory.json: approved coverage inventory missing",
      );
    const byId = new Map();
    for (const entry of entries ?? []) {
      if (byId.has(entry.id))
        errors.push(`${entry.id}: duplicate component catalog id`);
      byId.set(entry.id, entry);
    }
    for (const expected of inventory.entries ?? []) {
      const entry = byId.get(expected.id);
      if (!entry)
        errors.push(
          `${expected.id}: approved inventory entry has no documented destination`,
        );
      // Metadata exports may intentionally resolve to the current parent guide.
      else if (
        !expected.id.startsWith("M") &&
        expected.sourceUrl !== entry.sourceUrl &&
        !entry.sourceAliases?.includes(expected.sourceUrl)
      )
        errors.push(`${expected.id}: source does not match approved inventory`);
    }
    const owned = new Set(
      (entries ?? []).flatMap((item) => item.ownerFiles ?? []),
    );
    const uiFiles = await filesUnder(root, "src/components/ui");
    for (const file of uiFiles.filter(
      (file) => file.endsWith(".tsx") && !file.includes("/__tests__/"),
    ))
      if (!owned.has(file)) errors.push(`${file}: no component catalog owner`);
    const verificationUse = new Map();
    for (const entry of entries ?? []) {
      if (
        !entry.sourceUrl ||
        !entry.documentAnchor ||
        !componentProse.includes(`id="${entry.documentAnchor}"`)
      )
        errors.push(
          `${entry.id}: missing component source or documentation anchor`,
        );
      for (const file of entry.ownerFiles ?? []) await read(file);
      if (entry.kind === "ui") {
        if (!entry.ownerFiles?.length)
          errors.push(
            `${entry.id}: applicable UI has no implementation owner or exports`,
          );
        for (const file of entry.ownerFiles ?? []) {
          const names = await actualExports(file);
          // UI owner lists also include real helpers (context/layer hooks).
          // Runtime declarations and resolvable exports are the static proof;
          // rendering and component behavior remain the verification's job.
          if (!names.size)
            errors.push(
              `${entry.id}: ${file} has no actual component implementation/export`,
            );
        }
        if (!entry.verificationFiles?.length)
          errors.push(`${entry.id}: applicable UI has no verification`);
        const used = new Set();
        for (const file of entry.verificationFiles ?? []) {
          if (!verificationUse.has(file))
            verificationUse.set(
              file,
              await inspectImports(file, await getSyntax(file)),
            );
          for (const owner of verificationUse.get(file)) used.add(owner);
        }
        if (!(entry.ownerFiles ?? []).some((file) => used.has(file)))
          errors.push(
            `${entry.id}: verification does not use a real owner export`,
          );
        if (!["已实现并接通", "已实现但未接通"].includes(entry.localStatus))
          errors.push(`${entry.id}: applicable UI implementation incomplete`);
      }
      if (
        entry.kind !== "ui" &&
        !entry.ownerFiles?.length &&
        !entry.reason?.trim()
      )
        errors.push(`${entry.id}: non-UI applicability requires a reason`);
    }
    for (const match of componentProse.matchAll(
      /```(?:tsx|jsx|typescript|ts)\s*\n([\s\S]*?)```/gu,
    ))
      await inspectImports(
        "docs/design-system-components.md",
        syntax("example.tsx", match[1]),
      );
  }
  if (phase === "adoption") {
    await read("docs/design-system.md");
    const adoption = await load("design-system/adoption.json");
    if (!Array.isArray(adoption.entries) || !adoption.entries.length)
      errors.push(
        "design-system/adoption.json: frontend adoption entries missing",
      );
    if (adoption.schemaVersion !== 1)
      errors.push("design-system/adoption.json: unsupported schemaVersion");
    const catalog = await load("design-system/components.catalog.json");
    const ids = new Set(
      (Array.isArray(catalog) ? catalog : (catalog.entries ?? [])).map(
        (entry) => entry.id,
      ),
    );
    const reviewed = new Map();
    const generatedVerified = new Set();
    const upstreamVerified = new Set();
    for (const entry of adoption.entries ?? []) {
      if (reviewed.has(entry.file))
        errors.push(`${entry.file}: duplicate adoption review`);
      reviewed.set(entry.file, entry);
      if (entry.reviewed !== true)
        errors.push(`${entry.file}: frontend file has not been reviewed`);
      if (
        !["presentation", "runtime", "test-support"].includes(
          entry.classification,
        )
      )
        errors.push(`${entry.file}: invalid adoption classification`);
      if (entry.classification === "runtime" && !entry.reason?.trim())
        errors.push(
          `${entry.file}: runtime review requires a no-visual-change reason`,
        );
      if (!Array.isArray(entry.componentIds))
        errors.push(`${entry.file}: componentIds required`);
      for (const id of entry.componentIds ?? [])
        if (!ids.has(id))
          errors.push(`${entry.file}: unknown component id ${id}`);
      if (!Array.isArray(entry.exceptions))
        errors.push(`${entry.file}: exceptions must be an array`);
      for (const exception of entry.exceptions ?? []) {
        for (const field of ["pattern", "reason", "source", "exitCondition"])
          if (typeof exception[field] !== "string" || !exception[field].trim())
            errors.push(`${entry.file}: visual exception requires ${field}`);
        if (["*", ".*"].includes(exception.pattern?.trim()))
          errors.push(`${entry.file}: blanket visual exception is not allowed`);
      }
      await read(entry.file);
      if (entry.upstreamArtifact) {
        const artifact = entry.upstreamArtifact;
        const content = (await read(entry.file)).replace(/\r\n/gu, "\n").trim();
        if (
          entry.file !==
            "src/components/assistant-ui/elements/approval-card.tsx" ||
          artifact.registry !==
            "https://r.assistant-ui.com/base/elements-approval-card.json" ||
          artifact.bridge !== "src/app/globals.css" ||
          !/^[a-f\d]{64}$/u.test(artifact.sha256 ?? "") ||
          createHash("sha256").update(content).digest("hex") !== artifact.sha256
        )
          errors.push(
            `${entry.file}: official registry source fingerprint mismatch; reimport and review the ADS bridge`,
          );
        else upstreamVerified.add(entry.file);
      }
      if (entry.generatedArtifact) {
        const artifact = entry.generatedArtifact;
        let valid = true;
        const reject = (message) => {
          valid = false;
          errors.push(`${entry.file}: generatedArtifact ${message}`);
        };
        if (
          entry.file !== "src/styles/foundations.generated.css" ||
          artifact.generator !== "scripts/generate-design-system.mjs" ||
          artifact.source !== "design-system/source.json"
        )
          reject(
            "must identify the exact foundations generator and source paths",
          );
        const content = await read(entry.file);
        if (
          typeof artifact.sha256 !== "string" ||
          !/^[a-f\d]{64}$/u.test(artifact.sha256) ||
          createHash("sha256").update(content).digest("hex") !== artifact.sha256
        )
          reject("SHA-256 does not match current generated bytes");
        if (
          source.name !== "@atlaskit/tokens" ||
          reference.source?.name !== source.name ||
          reference.source?.version !== source.version ||
          !content.includes(
            `Generated from ${source.name} ${source.version}; do not edit.`,
          )
        )
          reject(
            "source snapshot identity/header does not match token provenance",
          );
        const archive = source.archive;
        try {
          const archivePath = path.resolve(root, archive?.path ?? "");
          if (
            !archivePath.startsWith(path.resolve(root) + path.sep) ||
            !/^[a-f\d]{64}$/u.test(archive?.sha256 ?? "")
          )
            throw new Error("missing verified archive");
          const bytes = await readFile(archivePath);
          if (
            createHash("sha256").update(bytes).digest("hex") !== archive.sha256
          )
            throw new Error("archive mismatch");
        } catch {
          reject("source snapshot archive SHA-256 could not be verified");
        }
        if (!(await read("scripts/generate-design-system.mjs")).trim())
          reject("generator is missing or empty");
        if (valid) generatedVerified.add(entry.file);
      }
    }
    const allSource = await filesUnder(root, "src");
    for (const file of allSource.filter((file) =>
      /\.(?:tsx|ts|css)$/u.test(file),
    )) {
      const content = await read(file);
      const ast = file.endsWith(".css") ? null : await getSyntax(file);
      let hasVisual = false;
      if (ast)
        visit(ast, (node) => {
          if (ts.isJsxElement(node) || ts.isJsxSelfClosingElement(node))
            hasVisual = true;
        });
      if (
        !file.endsWith(".css") &&
        !hasVisual &&
        !(
          file.endsWith(".tsx") &&
          /^(?:src\/app\/|src\/components\/)/u.test(file)
        )
      )
        continue;
      const entry = reviewed.get(file);
      if (!entry) errors.push(`${file}: frontend file has no adoption review`);
      if (hasVisual && entry?.classification === "runtime")
        errors.push(`${file}: visual JSX cannot be classified as runtime`);
      for (const finding of visualFindings(file, content, ast)) {
        // Preserve the user-requested official Card source. Only this exact
        // reviewed registry snapshot uses the external, rendered ADS bridge.
        if (upstreamVerified.has(file) && finding.label !== "legacy font")
          continue;
        // This is a provenance exemption for one generated artifact. It does
        // not replace the separate generator --check byte-for-byte gate.
        if (
          generatedVerified.has(file) &&
          finding.label === "unregistered visual override"
        )
          continue;
        // Legacy primary fonts are retired, even in test/fixture content.
        const explained =
          finding.label !== "legacy font" &&
          entry?.exceptions?.some(
            (exception) =>
              ["pattern", "reason", "source", "exitCondition"].every(
                (field) =>
                  typeof exception[field] === "string" &&
                  exception[field].trim(),
              ) &&
              exception.pattern !== "*" &&
              exception.pattern !== ".*" &&
              finding.value.includes(exception.pattern),
          );
        if (!explained)
          errors.push(`${file}: ${finding.label}: ${finding.value}`);
      }
      if (ast) await inspectImports(file, ast);
    }
  }
  return { errors };
}

if (
  process.argv[1] &&
  path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)
) {
  const phaseIndex = process.argv.indexOf("--phase");
  const phase = phaseIndex < 0 ? "foundations" : process.argv[phaseIndex + 1];
  const { errors } = await checkDesignSystem({ phase });
  if (errors.length) {
    for (const error of errors) console.error(error);
    process.exitCode = 1;
  } else
    console.log(
      `Design system ${phase} provenance and coverage checks passed.`,
    );
}
