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
