import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
const require = createRequire(process.cwd() + "/package.json");
const jsdomRequire = createRequire(require.resolve("jest-environment-jsdom"));
const { JSDOM } = jsdomRequire("jsdom");
const dom = new JSDOM('<body><div id="root"></div></body>', {
  url: "http://localhost",
});
for (const key of [
  "window",
  "document",
  "HTMLElement",
  "HTMLInputElement",
  "File",
  "Event",
  "MutationObserver",
])
  globalThis[key] = dom.window[key];
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
const { act, createElement: h } = await import(
  pathToFileURL(require.resolve("react")).href
);
const { createRoot } = await import(
  pathToFileURL(require.resolve("react-dom/client")).href
);
const { useStreamRuntime } = await import(
  pathToFileURL(require.resolve("@assistant-ui/react-langchain")).href
);
const { AssistantRuntimeProvider, ComposerPrimitive } = await import(
  pathToFileURL(require.resolve("@assistant-ui/react")).href
);
let runtime;
const commands = [];
const transport = {
  threadId: "remote-a",
  setThreadId(id) {
    this.threadId = id;
  },
  async open() {},
  async close() {},
  async *events() {},
  async getState() {
    return { values: { messages: [] }, next: [], tasks: [] };
  },
  async getHistory() {
    return [];
  },
  async send(cmd) {
    commands.push(cmd);
    return {
      id: cmd.id,
      error: { code: "test_stop", message: "transport capture" },
    };
  },
};
const additions = [];
const attachments = {
  accept: "*",
  async add({ file }) {
    additions.push(file.name);
    return {
      id: "attachment-1",
      type: "document",
      name: file.name,
      file,
      contentType: file.type,
      status: { type: "requires-action", reason: "composer-send" },
    };
  },
  async send(a) {
    return {
      ...a,
      status: { type: "complete" },
      content: [
        {
          type: "file",
          sourceType: "id",
          data: a.id,
          filename: a.name,
          mimeType: a.contentType,
        },
      ],
    };
  },
};
const threadList = {
  async list() {
    return { threads: [] };
  },
  async initialize(id) {
    return { remoteId: id, externalId: "remote-a" };
  },
  async rename() {},
  async archive() {},
  async unarchive() {},
  async delete() {},
  async fetch(id) {
    return { remoteId: id, externalId: id, status: "regular" };
  },
  async generateTitle() {
    return new ReadableStream({
      start(c) {
        c.close();
      },
    });
  },
};
function App() {
  runtime = useStreamRuntime({
    transport,
    adapters: { attachments },
    unstable_threadListAdapter: threadList,
  });
  return h(
    AssistantRuntimeProvider,
    { runtime },
    h(ComposerPrimitive.AddAttachment, null, "Add"),
  );
}
const root = createRoot(document.getElementById("root"));
await act(async () => {
  root.render(h(App));
});
const capability = runtime.thread.getState().capabilities.attachments;
await act(async () => {
  await runtime.thread.composer.addAttachment(
    new File(["hello"], "说明.pdf", { type: "application/pdf" }),
  );
});
const pendingCount = runtime.thread.composer.getState().attachments.length;
await act(async () => {
  await runtime.thread.append({
    role: "user",
    content: [],
    attachments: await Promise.all(
      runtime.thread.composer
        .getState()
        .attachments.map((a) => attachments.send(a)),
    ),
    startRun: false,
  });
});
const messages = runtime.thread.getState().messages;
await act(async () => runtime.thread.getMessageByIndex(0).composer.beginEdit());
const edit = runtime.thread.getMessageByIndex(0).composer.getState();
console.log(JSON.stringify({ capability, pendingCount, messages, edit }));
await act(async () => root.unmount());
process.exit(0);
