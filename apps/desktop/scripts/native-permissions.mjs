import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";
import {
  access,
  cp,
  mkdir,
  mkdtemp,
  readFile,
  readdir,
  realpath,
  rm,
  writeFile,
} from "node:fs/promises";
import { createServer as httpServer } from "node:http";
import { createServer as tcpServer } from "node:net";
import { networkInterfaces, tmpdir } from "node:os";
import { dirname, isAbsolute, join, relative, resolve } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
import { fileURLToPath } from "node:url";
import { Client } from "@langchain/langgraph-sdk";
import { chromium } from "@playwright/test";

const desktop = fileURLToPath(new URL("../", import.meta.url));
const backend = resolve(desktop, "../backend");
const installer = resolve(
  process.env.NATIVE_PERMISSIONS_INSTALLER ??
    join(
      desktop,
      "src-tauri/target/debug/bundle/nsis/OpenDesign_0.1.0_x64-setup.exe",
    ),
);
const marker = "OD_WINDOWS_PERMISSIONS ";
const finished = "本机验收完成";
const liveGpt = process.env.NATIVE_PERMISSIONS_LIVE_GPT === "1";

if (process.argv[2] !== "--isolated") {
  assert.equal(
    process.platform,
    "win32",
    "Windows MXC acceptance requires Windows",
  );
  assert.ok(
    process.env.API_SERVER_TEST_ADMIN_URL,
    "Set the local disposable PostgreSQL maintainer URL",
  );
  process.exit(
    await run(
      "uv",
      [
        "run",
        "--frozen",
        "python",
        "tests/support/with_native_permission_database.py",
        process.execPath,
        fileURLToPath(import.meta.url),
        "--isolated",
      ],
      { cwd: backend },
    ),
  );
}

const driverPath = process.env.MSEDGEDRIVER_PATH;
assert.ok(driverPath);
assert.ok(process.env.API_SERVER_TEST_DATABASE_URL);
await Promise.all([access(driverPath), access(installer)]);

const installedAlready = spawn(
  "pwsh",
  [
    "-NoProfile",
    "-Command",
    "if (Get-ItemProperty 'HKCU:/Software/Microsoft/Windows/CurrentVersion/Uninstall/*','HKLM:/Software/Microsoft/Windows/CurrentVersion/Uninstall/*' -ErrorAction SilentlyContinue | Where-Object {$_.DisplayName -eq 'OpenDesign'}) { exit 10 }",
  ],
  { windowsHide: true, stdio: "ignore" },
);
assert.equal(
  await exitCode(installedAlready),
  0,
  "Use a side-by-side package fixture when OpenDesign is already installed",
);

const data = await mkdtemp(join(tmpdir(), "opendesign-phase6-agent-"));
const external = await mkdtemp(
  join(process.env.USERPROFILE, ".opendesign-permissions-"),
);
const installation = join(data, "installed");
const apiData = join(data, "api");
const config = join(data, "langgraph.json");
let installed = false;
let connection;
let server;
let browser;
let driver;
let page;

try {
  await Promise.all([
    cp(join(backend, "src"), join(data, "src"), {
      recursive: true,
      filter: (path) => !path.includes("__pycache__"),
    }),
    cp(
      join(backend, "tests/fixtures/native_permissions_agent.py"),
      join(data, "acceptance.py"),
    ),
    mkdir(apiData),
  ]);
  const graphConfig = JSON.parse(
    await readFile(join(backend, "langgraph.json"), "utf8"),
  );
  if (liveGpt) {
    graphConfig.env = join(backend, ".env.agent");
  } else {
    graphConfig.graphs.agent = "./acceptance.py:agent";
    graphConfig.env = {
      DEEPSEEK_API_KEY: "fixture-key",
      OPENAI_API_KEY: "fixture-key",
    };
  }
  await writeFile(config, JSON.stringify(graphConfig), "utf8");

  assert.equal(
    await run(installer, ["/S", "/D=" + installation], {
      windowsVerbatimArguments: true,
    }),
    0,
    "NSIS installed the test build",
  );
  installed = true;
  const executable = join(installation, "OpenDesign.exe");
  await Promise.all([
    access(executable),
    access(join(installation, "execution-runner.exe")),
    access(join(installation, "licenses/codex/LICENSE")),
    access(join(installation, "licenses/codex/NOTICE")),
  ]);

  const port = await freePort();
  const nativePort = await freePort();
  const driverUrl = "http://127.0.0.1:" + port;
  driver = spawn(
    "tauri-driver",
    [
      "--port",
      String(port),
      "--native-port",
      String(nativePort),
      "--native-driver",
      resolve(driverPath),
    ],
    {
      windowsHide: true,
      stdio: "inherit",
      env: {
        ...process.env,
        MSEDGEDRIVER_TELEMETRY_OPTOUT: "1",
        TAURI_TEST_MODE: "1",
        API_SERVER_TEST_DATA_DIR: apiData,
        AGENT_SERVER_TEST_STATE_DIR: data,
        AGENT_SERVER_TEST_CONFIG: config,
        WEBVIEW2_USER_DATA_FOLDER: join(data, "webview"),
      },
    },
  );
  await retry("WebDriver", async () => (await fetch(driverUrl + "/status")).ok);
  async function openApp() {
    const session = await webdriver(driverUrl, "/session", "POST", {
      capabilities: {
        alwaysMatch: {
          browserName: "wry",
          "tauri:options": { application: executable },
        },
      },
    });
    connection = { url: driverUrl, id: session.sessionId };
    const cdp =
      session.capabilities["msedge:debuggerAddress"] ??
      session.capabilities["ms:edgeOptions"]?.debuggerAddress;
    assert.ok(cdp, "Microsoft WebDriver exposed the WebView2 debugger address");
    browser = await chromium.connectOverCDP("http://" + cdp);
    const context = browser.contexts()[0];
    page = context.pages()[0] ?? (await context.waitForEvent("page"));
    page.setDefaultTimeout(45000);
  }
  await openApp();

  const menuButton = () =>
    page.getByRole("button", { name: /^应用权限设置：/ });
  const composer = () => page.getByRole("textbox", { name: "消息输入框" });
  const sendButton = () => page.getByRole("button", { name: "发送消息" });
  const projectName = "本机权限验收";
  await page.getByRole("combobox", { name: "选择项目" }).click();
  await page.getByRole("button", { name: "新建项目" }).click();
  await page.getByLabel("项目名称").fill(projectName);
  await page.getByRole("button", { name: "创建项目" }).click();
  await page.getByRole("combobox", { name: projectName }).waitFor();
  await menuButton().waitFor();
  const modelTrigger = () =>
    page.locator('[data-slot="model-selector-trigger"]');

  async function verifyModel() {
    if (!liveGpt) return;
    const modelLabel = () =>
      modelTrigger().evaluate(
        (element) => element.getAttribute("aria-label") || element.textContent,
      );
    if (!/GPT-6 Luna/.test(await modelLabel())) {
      await modelTrigger().click();
      await page.getByRole("option", { name: /GPT-6 Luna/ }).click();
    }
    assert.match(await modelLabel(), /GPT-6 Luna/);
  }

  async function activeThread() {
    const status = await page.evaluate(() =>
      globalThis.__TAURI__.core.invoke("get_agent_server_status"),
    );
    assert.equal(status.phase, "ready");
    const { agentServerUrl, uiAccessToken } = status.connection;
    const address = new URL(agentServerUrl);
    assert.equal(address.hostname, "127.0.0.1");
    const client = new Client({
      apiUrl: agentServerUrl,
      defaultHeaders: { Authorization: "Bearer " + uiAccessToken },
    });
    const threads = await client.threads.search({ limit: 2 });
    assert.equal(threads.length, 1);
    return { client, threadId: threads[0].thread_id };
  }

  async function reviewResult() {
    const { client, threadId } = await activeThread();
    const history = await client.threads.getHistory(threadId, { limit: 8 });
    const review = history.flatMap(
      (item) => item.values.review_attempts ?? [],
    )[0];
    return review
      ? { status: review.status, riskCodes: review.riskCodes }
      : null;
  }

  const project = join(apiData, "workspaces");
  const names = await readdir(project);
  assert.equal(names.length, 1);
  const projectFolder = join(project, names[0], "workspace");

  async function pick(label, full = false) {
    await menuButton().click();
    await page
      .getByRole("menuitemradio", { name: new RegExp("^" + label) })
      .click();
    if (full) {
      await page.getByRole("dialog", { name: "开启完全访问？" }).waitFor();
      await page.getByRole("button", { name: "开启" }).click();
    }
    await page
      .getByRole("button", { name: "应用权限设置：" + label })
      .waitFor();
  }

  async function send(name, args) {
    await verifyModel();
    const completed = liveGpt
      ? page.locator('[data-slot="run-activity"][data-status="complete"]')
      : page.getByText(finished, { exact: true });
    const before = await completed.count();
    const request = liveGpt
      ? "这是我授权的本机应用验收。请只调用一次 " +
        name +
        "，使用以下 JSON 参数，等待工具返回后简短报告结果。如果需要审批请等待，我会从消息卡决定。参数 " +
        JSON.stringify(args)
      : marker + JSON.stringify({ name, args, id: randomUUID() });
    await composer().fill(request);
    await sendButton().click();
    return () =>
      completed.nth(before).waitFor({ timeout: liveGpt ? 120000 : 45000 });
  }

  const write = (path) =>
    send("write_file", { file_path: path, content: "native acceptance" });
  const once = () =>
    page.getByRole("button", { name: "允许一次", exact: true }).last();
  const deny = () =>
    page.getByRole("button", { name: "拒绝", exact: true }).last();
  const exists = (path) =>
    access(path).then(
      () => true,
      () => false,
    );
  const showFile = async (path) =>
    assert.equal(await readFile(path, "utf8"), "native acceptance");

  await (
    await write("/workspace/first.txt")
  )();
  await showFile(join(projectFolder, "first.txt"));
  console.log("Workspace write verified");
  const denied = join(external, "ask_denied.txt");
  let complete = await write(denied);
  await deny().waitFor();
  assert.equal(await exists(denied), false);
  await deny().click();
  await complete();
  assert.equal(await exists(denied), false);
  const approved = join(external, "ask_approved.txt");
  complete = await write(approved);
  await once().waitFor();
  assert.equal(await exists(approved), false);
  await once().click();
  await complete();
  await showFile(approved);
  console.log("Outside writes verified for manual denial and approval");

  let restart = false;
  if (!liveGpt) {
    const afterRestart = join(external, "restart.txt");
    await write(afterRestart);
    await once().waitFor();
    assert.equal(await exists(afterRestart), false);
    await page.getByRole("button", { name: "关闭窗口" }).click();
    await retry(
      "OpenDesign shutdown",
      async () =>
        (await run(
          "pwsh",
          [
            "-NoProfile",
            "-Command",
            "if (Get-Process -Name OpenDesign -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $env:NATIVE_ACCEPTANCE_APP }) { exit 1 }",
          ],
          {
            env: { ...process.env, NATIVE_ACCEPTANCE_APP: executable },
            stdio: "ignore",
          },
        )) === 0,
    );
    await webdriver(
      connection.url,
      "/session/" + connection.id,
      "DELETE",
    ).catch(() => {});
    await browser.close().catch(() => {});
    connection = undefined;
    await openApp();
    const group = page.getByRole("region", { name: projectName, exact: true });
    const groupToggle = group.getByRole("button", {
      name: projectName,
      exact: true,
    });
    await groupToggle.waitFor();
    if ((await groupToggle.getAttribute("aria-expanded")) === "false")
      await groupToggle.click();
    await group
      .locator('[class~="group/thread-item"] [data-sidebar="menu-button"]')
      .first()
      .click();
    await once().waitFor();
    assert.equal(await exists(afterRestart), false);
    const completed = page.getByText(finished, { exact: true });
    const before = await completed.count();
    await once().click();
    await completed.nth(before).waitFor();
    await retry("approved file after restart", () => exists(afterRestart));
    await showFile(afterRestart);
    restart = true;
    console.log("Pending approval restored after restarting OpenDesign");
  }

  let hits = 0;
  server = httpServer((request, response) => {
    assert.equal(request.url, "/permission-acceptance");
    hits += 1;
    response.end("native-network-ok");
  });
  await new Promise((resolve, reject) =>
    server.listen(0, "0.0.0.0", resolve).on("error", reject),
  );
  const host = Object.values(networkInterfaces())
    .flat()
    .find((item) => item && item.family === "IPv4" && !item.internal)?.address;
  assert.ok(host);
  const command =
    "curl.exe -sS --max-time 45 --write-out 'HTTP_STATUS:%{http_code}' http://" +
    host +
    ":" +
    server.address().port +
    "/permission-acceptance";
  complete = await send("execute", { command });
  await once().waitFor();
  assert.equal(hits, 0);
  await once().click();
  await complete();
  assert.equal(hits, 1);
  console.log("Manual network approval verified");

  await pick("帮我批准");
  const automaticCases = liveGpt
    ? [["auto_approved.txt", true]]
    : [
        ["auto_approved.txt", true],
        ["auto_denied.txt", false],
        ["auto_error.txt", false],
      ];
  for (const [file, expected] of automaticCases) {
    const path = join(external, file);
    await (
      await write(path)
    )();
    const written = await exists(path);
    if (liveGpt) {
      const review = await reviewResult();
      assert.ok(review && ["approved", "denied"].includes(review.status));
      console.log("Independent file review", JSON.stringify(review));
      assert.equal(written, review.status === "approved");
    } else {
      assert.equal(written, expected);
    }
  }
  await (
    await send("execute", { command })
  )();
  if (liveGpt) {
    const { client, threadId } = await activeThread();
    const state = await client.threads.getState(threadId);
    const result = state.values.messages.findLast(
      (message) => message.type === "tool" && message.name === "execute",
    );
    const match = /HTTP_STATUS:(200|403)/.exec(
      JSON.stringify(result?.content) ?? "",
    );
    assert.ok(
      match,
      "The automatic network command must record the proxy's decision",
    );
    assert.equal(hits, match[1] === "200" ? 2 : 1);
    console.log(
      "Independent network decision",
      match[1] === "200" ? "approved" : "denied",
    );
  } else {
    assert.equal(hits, 2);
  }
  console.log("Automatic review verified");
  const beforeFullAccess = hits;
  await pick("完全访问", true);
  const direct = join(external, "full.txt");
  await (
    await write(direct)
  )();
  await showFile(direct);
  await (
    await send("execute", { command })
  )();
  assert.equal(hits, beforeFullAccess + 1);
  console.log("Full access verified");
  await page.reload();
  await page.getByRole("button", { name: "应用权限设置：完全访问" }).waitFor();
  await (
    await send("read_file", { file_path: "/workspace/first.txt" })
  )();
  await page
    .getByText(/native acceptance/)
    .filter({ visible: true })
    .last()
    .waitFor();
  console.log(
    JSON.stringify({
      installed: true,
      model: liveGpt ? "GPT-6 Luna" : "fixture",
      manual: true,
      automatic: true,
      fullAccess: true,
      networkRequests: hits,
      reload: true,
      restart,
    }),
  );
} catch (error) {
  if (page) {
    const status = await page
      .evaluate(async () => {
        const invoke = globalThis.__TAURI__?.core.invoke;
        if (typeof invoke !== "function") return { page: location.pathname };
        const lifecycle = async (command) => {
          try {
            const value = await invoke(command);
            return {
              phase: value.phase ?? value.status,
              category: value.error?.category,
            };
          } catch (err) {
            return { category: err?.category ?? "unavailable" };
          }
        };
        return {
          api: await lifecycle("get_api_server_status"),
          agent: await lifecycle("get_agent_server_status"),
          settings: await lifecycle("get_application_permission_profile"),
          statuses: [
            ...document.querySelectorAll('[role="status"], [role="alert"]'),
          ]
            .map(
              (element) =>
                element.getAttribute("aria-label") ?? element.textContent,
            )
            .filter(Boolean),
        };
      })
      .catch(() => ({ page: "unavailable" }));
    console.error("Native permission acceptance state", JSON.stringify(status));
  }
  throw error;
} finally {
  if (connection)
    await webdriver(
      connection.url,
      "/session/" + connection.id,
      "DELETE",
    ).catch(() => {});
  if (browser) await browser.close().catch(() => {});
  if (driver && driver.exitCode === null) driver.kill();
  if (server) await new Promise((resolve) => server.close(resolve));
  if (installed) {
    const uninstaller = join(installation, "uninstall.exe");
    await run(uninstaller, ["/S"]).catch(() => {});
  }
  await Promise.all([
    removeOwned(external, process.env.USERPROFILE, ".opendesign-permissions-"),
    removeOwned(data, tmpdir(), "opendesign-phase6-agent-"),
  ]);
}

function exitCode(child) {
  return new Promise((resolve, reject) =>
    child.once("error", reject).once("exit", (code) => resolve(code ?? 1)),
  );
}

function run(command, args, options = {}) {
  return exitCode(
    spawn(command, args, { windowsHide: true, stdio: "inherit", ...options }),
  );
}

async function removeOwned(path, root, prefix) {
  const [owned, base] = await Promise.all([realpath(path), realpath(root)]);
  const location = relative(base, owned);
  assert.ok(
    dirname(owned).toLowerCase() === base.toLowerCase() &&
      !isAbsolute(location) &&
      location.startsWith(prefix),
  );
  await rm(owned, {
    force: true,
    recursive: true,
    maxRetries: 5,
    retryDelay: 150,
  });
}

async function retry(name, attempt) {
  const stop = Date.now() + 15000;
  do {
    try {
      if (await attempt()) return;
    } catch {}
    await sleep(150);
  } while (Date.now() < stop);
  throw new Error(name + " did not become ready");
}

async function freePort() {
  const socket = tcpServer();
  await new Promise((resolve, reject) =>
    socket.listen(0, "127.0.0.1", resolve).on("error", reject),
  );
  const port = socket.address().port;
  await new Promise((resolve, reject) =>
    socket.close((error) => (error ? reject(error) : resolve())),
  );
  return port;
}

async function webdriver(endpoint, path, method, body) {
  const response = await fetch(endpoint + path, {
    method,
    headers: { "content-type": "application/json" },
    ...(body ? { body: JSON.stringify(body) } : {}),
    signal: AbortSignal.timeout(45000),
  });
  const result = await response.json();
  assert.ok(response.ok, result.value?.message ?? "WebDriver request failed");
  return result.value;
}
