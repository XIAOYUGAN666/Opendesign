import { createServer } from "node:http";
import { createRequire } from "node:module";
import { readFileSync, realpathSync, rmSync } from "node:fs";
import {
  mkdtemp,
  writeFile,
  readFile,
  copyFile,
  readdir,
  realpath,
} from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { spawn, execFile } from "node:child_process";
import { promisify } from "node:util";

const desktopRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "..",
);
if (process.platform !== "win32")
  throw new Error("This fixture requires Windows WebView2.");
const require = createRequire(import.meta.url);
const uiMode = process.argv.includes("--ui");
const keepArtifacts = process.argv.includes("--keep-artifacts");
const dense = process.argv[process.argv.indexOf("--dataset") + 1] === "dense";
const reuseIndex = process.argv.indexOf("--reuse-executable");
const reuseExecutable =
  reuseIndex < 0 ? undefined : process.argv[reuseIndex + 1];
const root = await mkdtemp(path.join(tmpdir(), "agent-http-native-"));
const cssRoot = path.join(desktopRoot, "out/_next/static/chunks");
const productionStyles = uiMode
  ? (await readdir(cssRoot).catch(() => [])).filter((name) =>
      name.endsWith(".css"),
    )
  : [];
await writeFile(
  path.join(root, "owner.json"),
  JSON.stringify({ owner: "native-agent-http", version: 1 }),
);
process.once("exit", () => {
  if (keepArtifacts) return;
  try {
    const ownedRoot = realpathSync(root);
    const temporaryRoot = realpathSync(tmpdir());
    const owner = JSON.parse(
      readFileSync(path.join(ownedRoot, "owner.json"), "utf8"),
    );
    if (
      path.dirname(ownedRoot).toLowerCase() !== temporaryRoot.toLowerCase() ||
      !path.basename(ownedRoot).startsWith("agent-http-native-") ||
      owner.owner !== "native-agent-http" ||
      owner.version !== 1
    )
      throw new Error("Fixture ownership mismatch.");
    rmSync(ownedRoot, {
      recursive: true,
      force: true,
      maxRetries: 24,
      retryDelay: 100,
    });
  } catch {
    console.error("Could not remove owned native fixture artifacts.");
    process.exitCode = 1;
  }
});
const bundled = require("next/dist/compiled/webpack/webpack");
await new Promise((resolve, reject) =>
  bundled.webpack(
    {
      mode: uiMode ? "none" : "development",
      optimization: { minimize: false },
      target: "web",
      devtool: false,
      plugins: [
        new bundled.webpack.DefinePlugin({
          "process.env.NODE_ENV": JSON.stringify(
            uiMode ? "production" : "development",
          ),
        }),
        new bundled.webpack.ProvidePlugin({
          process: require.resolve("next/dist/build/polyfills/process.js"),
        }),
      ],
      entry: path.join(
        desktopRoot,
        uiMode
          ? "tests/native/agent-ui-webview.tsx"
          : "tests/native/agent-http-webview.ts",
      ),
      output: { path: root, filename: "fixture.js" },
      resolve: {
        extensions: [".tsx", ".ts", ".js", ".json"],
        alias: {
          "@": path.join(desktopRoot, "src"),
          "plugin-client": path.join(
            desktopRoot,
            "src/features/plugins/client.ts",
          ),
        },
      },
      module: {
        rules: [
          {
            test: /\.css$/u,
            use: path.join(desktopRoot, "tests/native/css-loader.cjs"),
          },
          {
            test: /\.tsx?$/u,
            use: path.join(desktopRoot, "tests/native/typescript-loader.cjs"),
          },
        ],
      },
    },
    (error, stats) =>
      error || stats?.hasErrors()
        ? reject(
            error ?? new Error(stats.toString({ all: false, errors: true })),
          )
        : resolve(),
  ),
);

let activeStreams = 0;
let peakStreams = 0;
let historyReads = 0;
const historyThreadIds = new Set();
let pendingHistory = 0;
let stateReads = 0;
let unauthorized = 0;
let agentRequests = 0;
let knowledgeRequests = 0;
let browserAgentRequests = 0;
let unexpectedAgentRequests = 0;
const unexpectedPaths = [];
let endReads = 0;
let readinessReads = 0;
const threadReads = {};
const readsFor = (id) =>
  (threadReads[id] ??= {
    state: 0,
    history: 0,
    end: 0,
    readiness: 0,
    cancelledState: 0,
    commands: 0,
    endMutations: 0,
  });
let apiCatalogReads = 0;
let catalogBrowserRequests = 0;
let runtimeEvents = 0;
const protocolConnections = new Map();
const runningThreads = new Set();
const protocolTicks = new Map();
const runInputs = new Map();
let eventNumber = 0;
function protocolEvent(id, method, data, only) {
  const event = {
    type: "event",
    event_id: `${id}:${++eventNumber}`,
    method,
    params: { namespace: [], timestamp: Date.now(), data },
  };
  const targets = only ? [only] : (protocolConnections.get(id) ?? []);
  for (const target of targets)
    if (target.channels.has(method))
      target.response.write(
        `event: ${method}\ndata: ${JSON.stringify(event)}\n\n`,
      );
}
function protocolValues(id) {
  return {
    messages: [
      ...fixtureState(id).values.messages,
      ...(runInputs.get(id) ?? []),
      {
        id: `live-${id}`,
        type: "ai",
        content: `Live tick ${protocolTicks.get(id) ?? 1}`,
      },
    ],
  };
}
function protocolMessageStart(id, only) {
  protocolEvent(
    id,
    "messages",
    { event: "message-start", role: "ai", id: `live-${id}` },
    only,
  );
  protocolEvent(
    id,
    "messages",
    {
      event: "content-block-start",
      index: 0,
      content: {
        type: "text",
        text: `Live tick ${".".repeat(protocolTicks.get(id) ?? 1)}`,
      },
    },
    only,
  );
}
const fixtureIds = Array.from(
  { length: 31 },
  (_, index) => `10000000-0000-4000-8000-${String(index).padStart(12, "0")}`,
);
const approvalInterrupt = {
  id: "fixture-approval",
  value: {
    actionRequests: [
      {
        name: "execute",
        args: {
          tool_call_id: "fixture-approval-call",
          action_hash: "a".repeat(64),
          display: {
            title: "Native pending operation",
            summary: "Native fixture workspace",
          },
          reason: "Fixture review required",
          allowed_options: ["deny", "once"],
        },
      },
    ],
    reviewConfigs: [
      { action_name: "execute", allowedDecisions: ["approve", "reject"] },
    ],
  },
};
const sourceId = `${"a".repeat(64)}:local-E1`;
const sourceMessageId = "fixture-source-answer";
const sourcePayload = {
  schemaVersion: 1,
  sourceMessageId,
  sources: [
    {
      sourceId,
      snapshotId: "a".repeat(64),
      evidenceKey: "local-E1",
      searchToolCallId: "fixture-tool",
      taskToolCallId: "fixture-task",
      knowledgeBaseId: fixtureIds[29],
      knowledgeBaseName: "Fixture KB",
      documentId: fixtureIds[29],
      documentName: "Native source document",
      versionId: fixtureIds[29],
      pointId: fixtureIds[29],
      pointKind: "text",
      pageIndex: 0,
      pageRange: [0, 1],
      excerpt: "Native source excerpt",
      mimeType: null,
      hasVisual: false,
      retrievalBranches: ["text_dense"],
    },
  ],
};
const fixtureState = (id) => ({
  values: {
    messages:
      id === fixtureIds[29]
        ? [
            {
              id: "fixture-tool-user",
              type: "human",
              content: "Inspect the native source",
            },
            {
              id: "fixture-tool-request",
              type: "ai",
              content: "",
              tool_calls: [
                {
                  id: "fixture-tool",
                  name: "fixture_native_lookup",
                  args: { query: "source" },
                  type: "tool_call",
                },
              ],
            },
            {
              id: "fixture-tool-result",
              type: "tool",
              tool_call_id: "fixture-tool",
              content: '{"result":"Native tool result"}',
            },
            {
              id: sourceMessageId,
              type: "ai",
              content: `**Native source answer** [${sourceId}]`,
            },
          ]
        : dense
          ? Array.from(
              { length: fixtureIds.indexOf(id) < 6 ? 198 : 200 },
              (_, index) => ({
                id: `history-${id}-${index}`,
                type: index % 2 === 0 ? "human" : "ai",
                content: `History ${id} message ${index} ${"x".repeat(4450)}`,
              }),
            )
          : [{ id: `history-${id}`, type: "ai", content: `History ${id}` }],
    ...(id === fixtureIds[29]
      ? {
          ui: [
            {
              type: "ui",
              id: "fixture-source-ui",
              name: "sources",
              props: sourcePayload,
              metadata: { message_id: sourceMessageId },
            },
          ],
        }
      : {}),
    ...(id === fixtureIds[28] ? { __interrupt__: [approvalInterrupt] } : {}),
    fixturePadding: dense ? "" : "x".repeat(64 * 1024),
  },
  next: [],
  tasks:
    id === fixtureIds[28]
      ? [
          {
            id: "fixture-task",
            name: "tools",
            interrupts: [approvalInterrupt],
            error: null,
            state: null,
            result: null,
          },
        ]
      : [],
  checkpoint: { thread_id: id, checkpoint_ns: "", checkpoint_id: id },
  parent_checkpoint: null,
  metadata: { step: 0, source: "input", writes: null },
  created_at: "2026-10-25T00:00:00Z",
});
const workspaceId = "20000000-0000-4000-8000-000000000001";
const workspace = {
  id: workspaceId,
  systemKey: null,
  isListed: true,
  name: "Native fixture workspace",
  kind: "managed",
  status: "active",
  sortOrder: 0,
  primaryWorkspace: {
    id: "20000000-0000-4000-8000-000000000002",
    kind: "managed",
    displayName: "Native fixture",
    displayPath: "…/fixture",
    status: "active",
    bindingVersion: 1,
    syncPolicyVersion: 1,
    lastValidatedAt: null,
  },
  createdAt: null,
  updatedAt: null,
};
const fixtureThread = (id) => ({
  thread_id: id,
  created_at: "2026-10-25T00:00:00Z",
  updated_at: "2026-10-25T00:00:00Z",
  metadata: {
    graph_id: "agent",
    title: `Fixture ${fixtureIds.indexOf(id)}`,
    workspace_id: workspaceId,
    workspace_binding_version: 1,
  },
  status: id === fixtureIds[28] ? "interrupted" : "idle",
  values: null,
});
let report;
let testExeStartedAt;
let documentRequestedAt;
let firstStreamAt;
let processStartedAt;
let historyBytes = 0;
let stateBytes = 0;
let resolveReport;
const reported = new Promise((resolve) => {
  resolveReport = resolve;
});
const server = createServer(async (request, response) => {
  if (request.url === "/") {
    documentRequestedAt = performance.now();
    response.setHeader("content-type", "text/html");
    response.end(
      `<!doctype html><meta charset='utf-8'><title>OpenDesign native HTTP fixture</title>${productionStyles.length ? "<link rel='stylesheet' href='/fixture.css'>" : ""}<style>html,body,main{height:100%;margin:0}aside{max-height:120px;overflow:auto}aside button{display:block}</style><script>window.addEventListener('error',event=>{if(window.fixtureError)return;window.fixtureError=true;fetch('/fixture/report',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({passed:false,stage:'module-render',detail:event.message})}).then(()=>window.__TAURI__.core.invoke('plugin:window|close',{label:'main'}));});</script><script src='/fixture.js'></script>`,
    );
    return;
  }
  if (request.url === "/fixture.js") {
    response.setHeader("content-type", "text/javascript");
    response.end(await readFile(path.join(root, "fixture.js")));
    return;
  }
  const chunk = /^\/(\d+\.fixture\.js)$/u.exec(request.url);
  if (chunk) {
    response.setHeader("content-type", "text/javascript");
    response.end(await readFile(path.join(root, chunk[1])));
    return;
  }
  if (request.url === "/fixture.css") {
    response.setHeader("content-type", "text/css");
    response.end(
      (
        await Promise.all(
          productionStyles.map((name) =>
            readFile(path.join(cssRoot, name), "utf8"),
          ),
        )
      ).join("\n"),
    );
    return;
  }
  const font =
    /^\/(?:_next\/static\/)?media\/([a-zA-Z0-9._~-]+\.woff2?)$/u.exec(
      request.url,
    );
  if (font) {
    response.setHeader("content-type", "font/woff2");
    response.end(
      await readFile(path.join(desktopRoot, "out/_next/static/media", font[1])),
    );
    return;
  }
  if (request.url === "/favicon.ico") {
    response.writeHead(204).end();
    return;
  }
  if (request.url === "/fixture/report") {
    let data = "";
    for await (const chunk of request) data += chunk;
    report = JSON.parse(data);
    response.end("ok");
    resolveReport();
    return;
  }
  if (request.url === "/fixture/metrics") {
    response.setHeader("content-type", "application/json");
    response.end(
      JSON.stringify({
        historyReads,
        stateReads,
        endReads,
        readinessReads,
        foregroundMessages: dense ? 200 : 1,
        backgroundMessages: dense ? 198 : 1,
        historyThreadIds: [...historyThreadIds],
        pendingHistory,
        threadReads,
      }),
    );
    return;
  }
  if (uiMode && request.url?.split("?")[0] === "/api/v1/workspaces") {
    if (request.headers.authorization !== `Bearer ${"a".repeat(64)}`) {
      unauthorized++;
      response.writeHead(401).end();
      return;
    }
    apiCatalogReads++;
    response.setHeader("content-type", "application/json");
    response.end(JSON.stringify([workspace]));
    return;
  }
  if (
    uiMode &&
    request.url === "/plugin-runtime/skills" &&
    request.headers["user-agent"]?.includes("Mozilla")
  ) {
    catalogBrowserRequests++;
    if (request.headers.authorization !== "Bearer native-fixture-ui-token") {
      unauthorized++;
      response.writeHead(401).end();
      return;
    }
    response.setHeader("content-type", "application/json");
    response.end(
      JSON.stringify({
        configurationVersion: 0,
        skills: [],
      }),
    );
    return;
  }
  if (request.headers.authorization !== "Bearer native-fixture-ui-token") {
    unauthorized++;
    response.writeHead(401).end();
    return;
  }
  agentRequests++;
  if (request.headers["user-agent"]?.includes("Mozilla"))
    browserAgentRequests++;
  if (uiMode) {
    const parsed = new URL(request.url, "http://127.0.0.1");
    let body = "";
    for await (const chunk of request) body += chunk;
    const json = body ? JSON.parse(body) : {};
    const send = (value, delay = 0) =>
      setTimeout(() => {
        if (response.destroyed) return;
        response.setHeader("content-type", "application/json");
        response.end(JSON.stringify(value));
      }, delay);
    if (
      parsed.pathname ===
      `/workspace-runtime/workspaces/${workspaceId}/readiness`
    ) {
      readinessReads++;
      const threadId = parsed.searchParams.get("threadId");
      if (threadId) readsFor(threadId).readiness++;
      send(
        {
          schemaVersion: 1,
          workspaceId,
          workspaceBindingVersion: 1,
          ready: true,
          reason: null,
          occupiedThreadId: null,
          changeSetId: null,
          expiresAt: null,
        },
        10,
      );
      return;
    }
    if (parsed.pathname === "/threads/search") {
      send(
        fixtureIds
          .slice(json.offset ?? 0, (json.offset ?? 0) + (json.limit ?? 21))
          .map(fixtureThread),
      );
      return;
    }
    const end = /^\/threads\/([^/]+)\/execution\/end$/u.exec(parsed.pathname);
    if (end) {
      endReads++;
      readsFor(end[1]).end++;
      if (request.method !== "GET") readsFor(end[1]).endMutations++;
      send(
        { threadId: end[1], result: null, continuation: null },
        end[1] === fixtureIds[26]
          ? 350
          : end[1] === fixtureIds[27]
            ? 12000
            : 10,
      );
      return;
    }
    const match = /^\/threads\/([^/]+)(?:\/(.*))?$/u.exec(parsed.pathname);
    if (match) {
      const [, id, route] = match;
      if (!route) {
        send(fixtureThread(id));
        return;
      }
      if (route === "state") {
        stateReads++;
        readsFor(id).state++;
        response.once("close", () => {
          if (!response.writableFinished) readsFor(id).cancelledState++;
        });
        send(
          fixtureState(id),
          id === fixtureIds[30]
            ? 400
            : id === fixtureIds[26]
              ? 350
              : id === fixtureIds[27]
                ? 12000
                : 10,
        );
        return;
      }
      if (route === "history") {
        historyReads++;
        readsFor(id).history++;
        historyThreadIds.add(id);
        pendingHistory++;
        response.once("finish", () => {
          pendingHistory--;
        });
        send(
          [fixtureState(id)],
          id === fixtureIds[26] ? 350 : id === fixtureIds[27] ? 12000 : 10,
        );
        return;
      }
      if (route === "runs") {
        send([]);
        return;
      }
      if (route === "commands") {
        readsFor(id).commands++;
        if (json.method !== "run.start") {
          unexpectedAgentRequests++;
          unexpectedPaths.push(json.method);
          send({
            type: "error",
            id: json.id,
            error: "not_supported",
            message: "Fixture command unavailable",
          });
          return;
        }
        runningThreads.add(id);
        runInputs.set(
          id,
          Array.isArray(json.params?.input?.messages)
            ? json.params.input.messages
            : [],
        );
        protocolTicks.set(id, 1);
        protocolEvent(id, "lifecycle", { event: "running" });
        protocolMessageStart(id);
        protocolEvent(id, "values", protocolValues(id));
        send({ type: "success", id: json.id, result: { run_id: id } });
        return;
      }
      if (route === "stream/events") {
        activeStreams++;
        peakStreams = Math.max(peakStreams, activeStreams);
        firstStreamAt ??= performance.now();
        response.writeHead(200, {
          "content-type": "text/event-stream",
          "cache-control": "no-cache",
        });
        response.write(": ready\n\n");
        const connection = { response, channels: new Set(json.channels ?? []) };
        let set = protocolConnections.get(id);
        if (!set) {
          set = new Set();
          protocolConnections.set(id, set);
        }
        set.add(connection);
        if (runningThreads.has(id)) {
          protocolEvent(id, "lifecycle", { event: "running" }, connection);
          protocolMessageStart(id, connection);
          protocolEvent(id, "values", protocolValues(id), connection);
        }
        const interval = setInterval(() => {
          if (runningThreads.has(id) && connection.channels.has("messages")) {
            protocolTicks.set(id, (protocolTicks.get(id) ?? 0) + 1);
            runtimeEvents++;
            protocolEvent(
              id,
              "messages",
              {
                event: "content-block-delta",
                index: 0,
                delta: { type: "text-delta", text: "." },
              },
              connection,
            );
          } else response.write(": heartbeat\n\n");
        }, 75);
        response.on("close", () => {
          clearInterval(interval);
          set.delete(connection);
          activeStreams--;
        });
        return;
      }
      if (route === "runs/stream") {
        activeStreams++;
        peakStreams = Math.max(peakStreams, activeStreams);
        firstStreamAt ??= performance.now();
        response.writeHead(200, {
          "content-type": "text/event-stream",
          "cache-control": "no-cache",
        });
        response.write(
          `event: metadata\ndata: ${JSON.stringify({ run_id: id, attempt: 1 })}\n\n`,
        );
        let tick = 0;
        const heartbeat = () => {
          tick++;
          runtimeEvents++;
          response.write(
            `event: values\ndata: ${JSON.stringify({ messages: [...fixtureState(id).values.messages, { id: `live-${id}`, type: "ai", content: `Live tick ${tick}` }] })}\n\n`,
          );
        };
        heartbeat();
        const interval = setInterval(heartbeat, 75);
        response.on("close", () => {
          clearInterval(interval);
          activeStreams--;
        });
        return;
      }
    }
  }
  if (request.url?.endsWith("/runs/stream")) {
    firstStreamAt ??= performance.now();
    activeStreams++;
    peakStreams = Math.max(peakStreams, activeStreams);
    response.writeHead(200, {
      "content-type": "text/event-stream",
      "cache-control": "no-cache",
    });
    const tick = () =>
      response.write('event: messages\ndata: {"fixture":true}\n\n');
    tick();
    const interval = setInterval(tick, 50);
    response.on("close", () => {
      clearInterval(interval);
      activeStreams--;
    });
    return;
  }
  if (request.url === "/binary") {
    response.writeHead(200, { "content-type": "application/octet-stream" });
    const bytes = Buffer.alloc(150_003);
    for (let index = 0; index < bytes.length; index++)
      bytes[index] = index % 256;
    response.end(bytes);
    return;
  }
  if (request.url === "/knowledge/diagnostics" && request.method === "POST") {
    let body = "";
    for await (const chunk of request) body += chunk;
    const { query, mode } = JSON.parse(body);
    if (query !== "胶合木" || mode !== "lexical") {
      response.writeHead(422).end();
      return;
    }
    knowledgeRequests++;
    response.setHeader("content-type", "application/json");
    response.end(
      JSON.stringify({
        result: { query, status: "complete", failures: [], hits: [] },
        timings_ms: {
          snapshot: 4,
          translation: 0,
          metadata: 0,
          retrieval: 6,
          total: 10,
        },
      }),
    );
    return;
  }
  const history = request.url?.endsWith("/history");
  const state = request.url?.endsWith("/state");
  if (history || state) {
    if (activeStreams !== 6) {
      response.writeHead(409).end();
      return;
    }
    if (history) historyReads++;
    else stateReads++;
    setTimeout(() => {
      const item = {
        values: {
          fixturePadding: "x".repeat(64 * 1024),
          messages: [
            {
              type: "ai",
              content: history ? "Fixture history" : "Fixture state",
            },
          ],
        },
        next: [],
      };
      response.setHeader("content-type", "application/json");
      const body = JSON.stringify(history ? [item] : item);
      if (history) historyBytes = Buffer.byteLength(body);
      else stateBytes = Buffer.byteLength(body);
      response.end(body);
    }, 15);
    return;
  }
  unexpectedAgentRequests++;
  unexpectedPaths.push(`${request.method} ${request.url}`);
  response.writeHead(404).end();
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const origin = `http://127.0.0.1:${server.address().port}`;
const programFiles =
  process.env["ProgramFiles(x86)"] ?? "C:/Program Files (x86)";
const { stdout: installation } = await promisify(execFile)(
  path.join(programFiles, "Microsoft Visual Studio/Installer/vswhere.exe"),
  [
    "-latest",
    "-products",
    "*",
    "-requires",
    "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
    "-property",
    "installationPath",
  ],
  { windowsHide: true },
);
const vcRoot = path.join(installation.trim(), "VC/Tools/MSVC");
const newest = (versions) =>
  versions.sort((left, right) =>
    right.localeCompare(left, "en", { numeric: true }),
  )[0];
const vcVersion = newest(await readdir(vcRoot));
const kitRoot = path.join(programFiles, "Windows Kits/10");
const kitVersion = newest(
  (await readdir(path.join(kitRoot, "Lib"))).filter((version) =>
    /^10\./u.test(version),
  ),
);
const lib = [
  path.join(vcRoot, vcVersion, "lib/x64"),
  path.join(kitRoot, "Lib", kitVersion, "ucrt/x64"),
  path.join(kitRoot, "Lib", kitVersion, "um/x64"),
].join(";");
const processEnvironment = {
  ...process.env,
  LIB: lib,
  AGENT_HTTP_NATIVE_FIXTURE_ORIGIN: origin,
  AGENT_HTTP_NATIVE_FIXTURE_ROOT: root,
};
const buildStartedAt = performance.now();
const executable = path.join(root, "native-http-fixture.exe");
if (reuseExecutable) {
  const sourceRoot = await realpath(
    path.dirname(path.resolve(reuseExecutable)),
  );
  const owner = JSON.parse(
    await readFile(path.join(sourceRoot, "owner.json"), "utf8"),
  );
  if (
    owner.owner !== "native-agent-http" ||
    path.dirname(sourceRoot).toLowerCase() !==
      (await realpath(tmpdir())).toLowerCase() ||
    !path.basename(sourceRoot).startsWith("agent-http-native-")
  )
    throw new Error(
      "Only an owned direct temporary fixture executable may be reused.",
    );
  await copyFile(reuseExecutable, executable);
} else {
  const build = await promisify(execFile)(
    process.platform === "win32" ? "cargo.exe" : "cargo",
    [
      "test",
      "--lib",
      "--features",
      "native-http-test",
      "--no-run",
      "-j",
      "1",
      "--message-format=json",
    ],
    {
      cwd: path.join(desktopRoot, "src-tauri"),
      env: processEnvironment,
      windowsHide: true,
      maxBuffer: 10 * 1024 * 1024,
    },
  );
  const artifact = build.stdout
    .split(/\r?\n/u)
    .filter(Boolean)
    .map((line) => JSON.parse(line))
    .findLast(
      (item) =>
        item.reason === "compiler-artifact" &&
        item.target.name === "desktop_core" &&
        item.executable,
    );
  if (!artifact)
    throw new Error(
      "Cargo did not produce the native fixture test executable.",
    );
  await copyFile(artifact.executable, executable);
  const manifest = path.join(root, "native-http-fixture.manifest");
  await writeFile(
    manifest,
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0"><assemblyIdentity version="1.0.0.0" processorArchitecture="*" name="OpenDesign.NativeHttpFixture" type="win32"/><dependency><dependentAssembly><assemblyIdentity type="win32" name="Microsoft.Windows.Common-Controls" version="6.0.0.0" processorArchitecture="*" publicKeyToken="6595b64144ccf1df" language="*"/></dependentAssembly></dependency></assembly>',
  );
  await promisify(execFile)(
    path.join(kitRoot, "bin", kitVersion, "x64/mt.exe"),
    ["-nologo", "-manifest", manifest, `-outputresource:${executable};#1`],
    { windowsHide: true },
  );
}
const buildAndPrepareMs = performance.now() - buildStartedAt;
processStartedAt = performance.now();
testExeStartedAt = processStartedAt;
const child = spawn(
  executable,
  [
    "backend::agent::lifecycle::tests::native_agent_http_webview_fixture",
    "--ignored",
    "--exact",
    "--nocapture",
  ],
  {
    cwd: path.join(desktopRoot, "src-tauri"),
    windowsHide: true,
    env: processEnvironment,
    stdio: ["ignore", "pipe", "pipe"],
  },
);
let logs = "";
child.stdout.on("data", (chunk) => {
  logs += chunk;
});
child.stderr.on("data", (chunk) => {
  logs += chunk;
  if (String(chunk).includes("Running unittests"))
    testExeStartedAt = performance.now();
});
const exited = new Promise((resolve) =>
  child.once("exit", (code) => resolve(code)),
);
try {
  const result = await Promise.race([
    reported.then(async () => {
      const exitCode = await exited;
      return { ...report, exitCode };
    }),
    exited.then((code) => {
      if (!report)
        throw new Error(
          `Native fixture exited ${code} before reporting.\n${logs}`,
        );
      return { ...report, exitCode: code };
    }),
  ]);
  await new Promise((resolve) => setTimeout(resolve, 100));
  const uiAcceptanceFailed =
    uiMode &&
    (!result.passed ||
      !result.coldCancel?.passed ||
      !result.approval?.rendered ||
      !result.presentation?.toolResult ||
      !result.presentation?.sourceTarget ||
      result.exitCode !== 0 ||
      peakStreams < 6 ||
      activeStreams !== 0 ||
      apiCatalogReads < 1 ||
      unauthorized ||
      browserAgentRequests ||
      unexpectedAgentRequests ||
      result.activeRuntimes !== 6 ||
      runningThreads.size !== 6 ||
      result.cold?.p95Ms >= 1000 ||
      result.warm?.p95Ms >= 150 ||
      result.visibleLoading?.warm !== 0 ||
      result.warmHttpReads?.history !== 0 ||
      result.warmHttpReads?.state !== 0 ||
      result.visibleLoading?.slow < 1);
  const evidence = {
    ...result,
    ...(uiMode
      ? {
          functionalPassed: result.passed,
          acceptancePassed: !uiAcceptanceFailed,
        }
      : {}),
    server: {
      peakStreams,
      activeStreams,
      historyReads,
      stateReads,
      unauthorized,
      agentRequests,
      browserAgentRequests,
      unexpectedAgentRequests,
      unexpectedPaths,
      endReads,
      readinessReads,
      threadReads,
      apiCatalogReads,
      catalogBrowserRequests,
      runtimeEvents,
      runningThreads: runningThreads.size,
      productionStylesheets: productionStyles.length,
    },
    fixtureRoot: keepArtifacts ? root : null,
    payloadBytes: { history: historyBytes, state: stateBytes },
    dataset: {
      kind: dense ? "dense" : "small",
      foregroundMessages: fixtureState(fixtureIds[6]).values.messages.length,
      stateBytes: Buffer.byteLength(
        JSON.stringify(fixtureState(fixtureIds[6])),
      ),
      historyBytes: Buffer.byteLength(
        JSON.stringify([fixtureState(fixtureIds[6])]),
      ),
    },
    coldStartup: {
      buildAndPrepareMs,
      webviewDocumentMs: documentRequestedAt - testExeStartedAt,
      firstSseReadyMs: firstStreamAt - testExeStartedAt,
    },
  };
  if (keepArtifacts)
    await writeFile(
      path.join(root, "result.json"),
      JSON.stringify(evidence, null, 2),
    );
  console.log(JSON.stringify(evidence, null, 2));
  if (uiMode) {
    if (uiAcceptanceFailed) process.exitCode = 1;
  } else if (
    !result.passed ||
    result.exitCode !== 0 ||
    peakStreams !== 6 ||
    activeStreams !== 0 ||
    historyReads !== 20 ||
    stateReads !== 20 ||
    unauthorized !== 0 ||
    browserAgentRequests !== 0 ||
    unexpectedAgentRequests !== 0 ||
    agentRequests !== 48 ||
    knowledgeRequests !== 1 ||
    result.maxMs >= 2000
  )
    process.exitCode = 1;
} finally {
  server.closeAllConnections();
  await new Promise((resolve) => server.close(resolve));
}
