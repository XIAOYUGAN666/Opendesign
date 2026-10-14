import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import {
  copyFile,
  mkdir,
  mkdtemp,
  readFile,
  rm,
  symlink,
  writeFile,
} from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import ts from "typescript";

const desktop = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "../..",
);

test("host V3 selection generates and checks V3 without writing legacy or Agent outputs", async () => {
  const root = await mkdtemp(
    path.join(os.tmpdir(), "plugin-contract-generator-"),
  );
  const fixture = path.join(root, "apps/desktop");
  const generated = path.join(fixture, "src/lib/plugins/generated");
  const schemaPath =
    "src-tauri/resources/plugins/schemas/host-contract.v3.schema.json";
  try {
    await mkdir(path.join(fixture, "scripts"), { recursive: true });
    await mkdir(generated, { recursive: true });
    await mkdir(path.join(fixture, path.dirname(schemaPath)), {
      recursive: true,
    });
    await mkdir(path.join(fixture, "src-tauri/target"), { recursive: true });
    await symlink(
      path.join(desktop, "node_modules"),
      path.join(fixture, "node_modules"),
      "junction",
    );
    await copyFile(
      path.join(desktop, "scripts/generate-plugin-contracts.mjs"),
      path.join(fixture, "scripts/generate-plugin-contracts.mjs"),
    );
    await copyFile(
      path.join(desktop, schemaPath),
      path.join(fixture, schemaPath),
    );
    await writeFile(
      path.join(fixture, "src-tauri/target/plugin-host-contract.schema.json"),
      '{"title":"HostContractV2","type":"object"}',
    );
    const agent = path.join(root, "apps/backend/agent-server/schema");
    await mkdir(agent, { recursive: true });
    for (const name of [
      "plugin-runtime.openapi.json",
      "plugin-runtime.schema.json",
    ]) {
      await copyFile(
        path.resolve(desktop, "../backend/agent-server/schema", name),
        path.join(agent, name),
      );
    }
    const protectedNames = [
      "host-contract.ts",
      "host-contract.schema.json",
      "agent-contract.ts",
      "agent-contract.schema.json",
    ];
    for (const name of protectedNames)
      await writeFile(path.join(generated, name), `user-owned ${name}\r\n`);
    const run = (...args) =>
      spawnSync(
        process.execPath,
        [
          path.join(fixture, "scripts/generate-plugin-contracts.mjs"),
          "--host-v3-only",
          ...args,
        ],
        {
          cwd: fixture,
          encoding: "utf8",
          env: { ...process.env, PLUGIN_CONTRACT_EXPORTER: "file" },
        },
      );
    const result = run();
    assert.equal(result.status, 0, result.stderr);
    for (const name of protectedNames)
      assert.equal(
        await readFile(path.join(generated, name), "utf8"),
        `user-owned ${name}\r\n`,
        `${name} was overwritten`,
      );
    assert.match(
      await readFile(path.join(generated, "host-contract.v3.ts"), "utf8"),
      /HostContractV3/,
    );
    assert.equal(run("--check").status, 0);
    await writeFile(path.join(generated, "host-contract.v3.ts"), "stale");
    const stale = run("--check");
    assert.notEqual(stale.status, 0);
    assert.match(stale.stderr, /host-contract\.v3\.ts is stale/);
  } finally {
    await rm(root, { recursive: true, force: true });
  }
});

test("Agent-only generates and checks Agent outputs without touching Host V2/V3 or Cargo", async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), "plugin-agent-generator-"));
  const fixture = path.join(root, "apps/desktop");
  const generated = path.join(fixture, "src/lib/plugins/generated");
  const hostV3 =
    "src-tauri/resources/plugins/schemas/host-contract.v3.schema.json";
  const hostV2 = "src-tauri/target/plugin-host-contract.schema.json";
  try {
    await mkdir(path.join(fixture, "scripts"), { recursive: true });
    await mkdir(generated, { recursive: true });
    await mkdir(path.join(fixture, path.dirname(hostV3)), { recursive: true });
    await mkdir(path.join(fixture, path.dirname(hostV2)), { recursive: true });
    await symlink(
      path.join(desktop, "node_modules"),
      path.join(fixture, "node_modules"),
      "junction",
    );
    await copyFile(
      path.join(desktop, "scripts/generate-plugin-contracts.mjs"),
      path.join(fixture, "scripts/generate-plugin-contracts.mjs"),
    );
    // Complete exported owner schemas make the legacy full generator succeed.
    // RED must be its unwanted Host write, not a missing input or Cargo error.
    await copyFile(path.join(desktop, hostV3), path.join(fixture, hostV3));
    await copyFile(
      path.join(desktop, "src/lib/plugins/generated/host-contract.schema.json"),
      path.join(fixture, hostV2),
    );
    const agent = path.join(root, "apps/backend/agent-server/schema");
    await mkdir(agent, { recursive: true });
    for (const name of [
      "plugin-runtime.openapi.json",
      "plugin-runtime.schema.json",
    ]) {
      await copyFile(
        path.resolve(desktop, "../backend/agent-server/schema", name),
        path.join(agent, name),
      );
    }
    const protectedNames = [
      "host-contract.ts",
      "host-contract.schema.json",
      "host-contract.v3.ts",
      "host-contract.v3.schema.json",
    ];
    const protectedBytes = new Map();
    for (const name of protectedNames) {
      const bytes = Buffer.from(`user-owned ${name}\r\n`, "utf8");
      protectedBytes.set(name, bytes);
      await writeFile(path.join(generated, name), bytes);
    }
    const run = (
      args = [],
      env = { ...process.env, PLUGIN_CONTRACT_EXPORTER: "file" },
    ) =>
      spawnSync(
        process.execPath,
        [
          path.join(fixture, "scripts/generate-plugin-contracts.mjs"),
          "--agent-only",
          ...args,
        ],
        { cwd: fixture, encoding: "utf8", env },
      );
    const result = run();
    assert.equal(result.status, 0, result.stderr);
    for (const name of protectedNames) {
      assert.ok(
        (await readFile(path.join(generated, name))).equals(
          protectedBytes.get(name),
        ),
        `${name} was overwritten`,
      );
    }
    const agentTypes = await readFile(
      path.join(generated, "agent-contract.ts"),
      "utf8",
    );
    assert.match(agentTypes, /export interface components/);
    assert.match(agentTypes, /ToolPreferenceV2/);
    const program = ts.createProgram(
      [path.join(generated, "agent-contract.ts")],
      {
        noEmit: true,
        strict: true,
        skipLibCheck: true,
        types: [],
        target: ts.ScriptTarget.ES2022,
      },
    );
    const diagnostics = ts.getPreEmitDiagnostics(program);
    assert.equal(
      diagnostics.length,
      0,
      diagnostics
        .map((item) => ts.flattenDiagnosticMessageText(item.messageText, "\n"))
        .join("\n"),
    );
    assert.deepEqual(
      JSON.parse(
        await readFile(
          path.join(generated, "agent-contract.schema.json"),
          "utf8",
        ),
      ),
      JSON.parse(
        await readFile(path.join(agent, "plugin-runtime.schema.json"), "utf8"),
      ),
    );
    assert.equal(run(["--check"]).status, 0);
    await writeFile(path.join(generated, "agent-contract.ts"), "stale");
    const stale = run(["--check"]);
    assert.notEqual(stale.status, 0);
    assert.match(stale.stderr, /agent-contract\.ts is stale/);
    assert.equal(run().status, 0);
    await writeFile(path.join(generated, "agent-contract.schema.json"), "{}");
    const staleSchema = run(["--check"]);
    assert.notEqual(staleSchema.status, 0);
    assert.match(staleSchema.stderr, /agent-contract\.schema\.json is stale/);
    assert.equal(run().status, 0);
    // No Host input and no executable search path: Agent-only may neither read
    // Host schemas nor start Cargo, even when the exporter defaults to Cargo.
    await rm(path.join(fixture, hostV2));
    await rm(path.join(fixture, hostV3));
    const noCargo = Object.fromEntries(
      Object.entries(process.env).filter(
        ([key]) =>
          key.toLowerCase() !== "path" && key !== "PLUGIN_CONTRACT_EXPORTER",
      ),
    );
    noCargo.PATH = path.join(root, "no-executables");
    assert.equal(run([], noCargo).status, 0);
    assert.equal(run(["--check"], noCargo).status, 0);
    for (const name of protectedNames) {
      assert.ok(
        (await readFile(path.join(generated, name))).equals(
          protectedBytes.get(name),
        ),
        `${name} was overwritten`,
      );
    }
    const conflicting = run(["--host-v3-only"], noCargo);
    assert.notEqual(conflicting.status, 0);
    assert.match(conflicting.stderr, /mutually exclusive/);
    // The existing unfiltered mode still generates every owner output.
    await copyFile(path.join(desktop, hostV3), path.join(fixture, hostV3));
    await copyFile(
      path.join(desktop, "src/lib/plugins/generated/host-contract.schema.json"),
      path.join(fixture, hostV2),
    );
    const runDefault = (...args) =>
      spawnSync(
        process.execPath,
        [path.join(fixture, "scripts/generate-plugin-contracts.mjs"), ...args],
        {
          cwd: fixture,
          encoding: "utf8",
          env: { ...process.env, PLUGIN_CONTRACT_EXPORTER: "file" },
        },
      );
    const unfiltered = runDefault();
    assert.equal(unfiltered.status, 0, unfiltered.stderr);
    for (const name of protectedNames) {
      assert.ok(
        !(await readFile(path.join(generated, name))).equals(
          protectedBytes.get(name),
        ),
        `${name} was not generated by default mode`,
      );
    }
    assert.deepEqual(
      JSON.parse(
        await readFile(
          path.join(generated, "host-contract.schema.json"),
          "utf8",
        ),
      ),
      JSON.parse(await readFile(path.join(fixture, hostV2), "utf8")),
    );
    assert.deepEqual(
      JSON.parse(
        await readFile(
          path.join(generated, "host-contract.v3.schema.json"),
          "utf8",
        ),
      ),
      JSON.parse(await readFile(path.join(fixture, hostV3), "utf8")),
    );
    assert.equal(runDefault("--check").status, 0);
  } finally {
    assert.equal(path.dirname(path.resolve(root)), path.resolve(os.tmpdir()));
    assert.ok(path.basename(root).startsWith("plugin-agent-generator-"));
    await rm(root, { recursive: true, force: true });
  }
});
