import { spawnSync } from "node:child_process";
import { copyFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const tauri = fileURLToPath(new URL("../src-tauri/", import.meta.url));
const release = process.argv.includes("--release");
const rustc = spawnSync("rustc", ["-vV"], { encoding: "utf8" });
const target =
  process.env.TAURI_ENV_TARGET_TRIPLE ??
  /^host: (\S+)$/m.exec(rustc.stdout ?? "")?.[1];

if (!target?.endsWith("-pc-windows-msvc")) {
  throw new Error("The execution runner requires the Windows MSVC target");
}

const build = spawnSync(
  "cargo",
  [
    "build",
    "--locked",
    "-p",
    "execution-runner",
    "--target",
    target,
    ...(release ? ["--release"] : []),
  ],
  { cwd: tauri, stdio: "inherit" },
);
if (build.status !== 0) process.exit(build.status ?? 1);

const targetDir = process.env.CARGO_TARGET_DIR ?? join(tauri, "target");
const mode = release ? "release" : "debug";
const binary = join(targetDir, target, mode, "execution-runner.exe");
const sidecar = join(tauri, "binaries", `execution-runner-${target}.exe`);
mkdirSync(dirname(sidecar), { recursive: true });
copyFileSync(binary, sidecar);
