import { useState } from "react";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AssistantRuntimeProvider,
  type AssistantRuntime,
  type AttachmentAdapter,
} from "@assistant-ui/react";
import {
  useLangChainRespondAll,
  useLangChainStream,
  useStreamRuntime,
} from "@assistant-ui/react-langchain";
import type { AgentServerAdapter } from "@langchain/langgraph-sdk";
import { STREAM_CONTROLLER } from "@langchain/react";
import { Thread } from "@/components/assistant-ui/elements/thread.aui";
import type { AgentModelSelection } from "@/features/chat/MyAssistant";

// Only the vendor artwork leaf is replaced. The installed model selector,
// Base UI menus, Composer primitives, runtime, and SDK remain real.
jest.mock("@lobehub/icons", () => ({ ModelIcon: () => null }));

type Transport = AgentServerAdapter;
type Command = Parameters<Transport["send"]>[0];
type NetworkMessage =
  ReturnType<Transport["events"]> extends AsyncIterable<infer Message>
    ? Message
    : never;
let runtime: AssistantRuntime;
let stream: ReturnType<typeof useLangChainStream>;
let respondAll: ReturnType<typeof useLangChainRespondAll>;
let commands: Command[];
let pendingApproval = false;
let interruptRun: () => void;
const model: AgentModelSelection = {
  model: "deepseek:deepseek-flash",
  reasoningEffort: "high",
};
const attachments: AttachmentAdapter = {
  accept: "*",
  async add({ file }) {
    return {
      id: "attachment",
      type: "file",
      name: file.name,
      file,
      status: { type: "requires-action", reason: "composer-send" },
    };
  },
  async send(attachment) {
    return { ...attachment, status: { type: "complete" }, content: [] };
  },
  async remove() {},
};

function createNetwork(acceptRuns: boolean) {
  const history = [
    {
      values: { messages: [] },
      checkpoint: { checkpoint_id: "empty-checkpoint" },
    },
  ];
  const events: NetworkMessage[] = [];
  let wake: (() => void) | undefined;
  let closed = false;
  const emit = (event: NetworkMessage) => {
    events.push(event);
    wake?.();
  };
  interruptRun = () => {
    pendingApproval = true;
    emit({
      type: "event",
      method: "input.requested",
      params: {
        namespace: [],
        timestamp: Date.now(),
        data: {
          interrupt_id: "approval",
          payload: {
            action_requests: [
              { name: "web_search", args: { query: "official" } },
            ],
          },
        },
      },
    });
    emit({
      type: "event",
      method: "lifecycle",
      params: {
        namespace: [],
        timestamp: Date.now(),
        data: { event: "interrupted" },
      },
    });
  };
  const transport: Transport = {
    threadId: "remote-a",
    setThreadId() {},
    async open() {
      closed = false;
    },
    async close() {
      closed = true;
      wake?.();
    },
    async *events() {
      while (!closed) {
        if (!events.length)
          await new Promise<void>((resolve) => {
            wake = resolve;
          });
        const event = events.shift();
        if (event) yield event;
      }
    },
    async getState<State>() {
      return {
        values: { messages: [] } as State,
        next: [],
        tasks: pendingApproval
          ? [
              {
                id: "task",
                name: "tools",
                interrupts: [
                  {
                    id: "approval",
                    value: {
                      action_requests: [
                        { name: "web_search", args: { query: "official" } },
                      ],
                    },
                  },
                ],
              },
            ]
          : [],
      };
    },
    async getHistory() {
      return history as never;
    },
    async send(command) {
      commands.push(command);
      if (acceptRuns && command.method === "run.start") {
        emit({
          type: "event",
          method: "lifecycle",
          params: {
            namespace: [],
            timestamp: Date.now(),
            data: { event: "running" },
          },
        });
        return {
          type: "success",
          id: command.id,
          result: { run_id: "synthetic-run" },
        };
      }
      if (command.method === "subscription.subscribe")
        return {
          type: "success",
          id: command.id,
          result: { subscription_id: `subscription-${command.id}` },
        };
      if (command.method === "subscription.unsubscribe")
        return { type: "success", id: command.id, result: {} };
      return {
        type: "error",
        id: command.id,
        error: "unknown_error",
        message: "Synthetic network boundary",
      };
    },
  };
  return { transport };
}

const threadList: NonNullable<
  Parameters<typeof useStreamRuntime>[0]["unstable_threadListAdapter"]
> = {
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
      start(controller) {
        controller.close();
      },
    });
  },
};

function Options() {
  const [enabled, setEnabled] = useState(false);
  const [selection, setSelection] = useState(model);
  stream = useLangChainStream();
  respondAll = useLangChainRespondAll();
  return (
    <Thread
      autoFocus={false}
      modelSelection={{ selection, setSelection }}
      webAccess={{ enabled, setEnabled }}
    />
  );
}
function Harness({
  supportsAttachments = true,
  acceptRuns = false,
}: {
  supportsAttachments?: boolean;
  acceptRuns?: boolean;
}) {
  const [network] = useState(() => createNetwork(acceptRuns));
  runtime = useStreamRuntime({
    ...network,
    unstable_threadListAdapter: threadList,
    adapters: supportsAttachments ? { attachments } : undefined,
  });
  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <Options />
    </AssistantRuntimeProvider>
  );
}
async function openMenu() {
  await act(async () => {});
  const user = userEvent.setup();
  const trigger = screen.getByRole("button", { name: "添加附件和功能" });
  await user.click(trigger);
  await screen.findByRole("menu");
  return user;
}
function runStarts() {
  return commands.filter((command) => command.method === "run.start");
}
function configurable(command: Command) {
  return (
    command.params as { config?: { configurable?: Record<string, unknown> } }
  ).config?.configurable;
}
beforeAll(() => {
  // jsdom omits PointerEvent; Base UI dispatches one when restoring menu focus.
  class TestPointerEvent extends MouseEvent {
    readonly pointerType: string;
    readonly pointerId: number;
    readonly isPrimary: boolean;
    constructor(type: string, options: PointerEventInit = {}) {
      super(type, options);
      this.pointerType = options.pointerType ?? "mouse";
      this.pointerId = options.pointerId ?? 1;
      this.isPrimary = options.isPrimary ?? true;
    }
  }
  Object.defineProperty(window, "PointerEvent", {
    configurable: true,
    value: TestPointerEvent,
  });
});
beforeEach(() => {
  commands = [];
  pendingApproval = false;
  localStorage.clear();
  sessionStorage.clear();
});
afterEach(() => {
  jest.restoreAllMocks();
});

test("test_plus_menu_sections_and_direct_attachment", async () => {
  const picker = jest
    .spyOn(HTMLInputElement.prototype, "click")
    .mockImplementation(function (this: HTMLInputElement) {
      expect(this.type).toBe("file");
      expect(screen.getByRole("menuitem", { name: "上传和添加文件" })).toBeVisible();
      this.dispatchEvent(new Event("cancel"));
    });
  render(<Harness />);
  const user = await openMenu();
  const upload = screen.getByRole("menuitem", { name: "上传和添加文件" });
  const [beforePackages, afterPackages] = screen.getAllByRole("separator");
  const skills = screen.getByRole("menuitem", { name: "技能" });
  const connectors = screen.getByRole("menuitem", { name: "连接器" });
  const checkbox = screen.getByRole("menuitemcheckbox", { name: "联网搜索" });
  const rows = [upload, beforePackages, skills, connectors, afterPackages, checkbox];
  for (let index = 1; index < rows.length; index += 1)
    expect(
      rows[index - 1]!.compareDocumentPosition(rows[index]!) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  expect(checkbox).toHaveAttribute("aria-checked", "false");
  expect(within(upload).queryByRole("button")).not.toBeInTheDocument();
  await user.click(checkbox);
  await user.click(upload);
  expect(picker).toHaveBeenCalledTimes(1);
  await waitFor(() =>
    expect(screen.queryByRole("menu")).not.toBeInTheDocument(),
  );
  await openMenu();
  expect(
    screen.getByRole("menuitemcheckbox", { name: "联网搜索" }),
  ).toHaveAttribute("aria-checked", "true");
  expect(runStarts()).toHaveLength(0);
});

test("test_checkbox_stays_open_without_sending", async () => {
  const picker = jest.spyOn(HTMLInputElement.prototype, "click");
  render(<Harness />);
  const user = await openMenu();
  const checkbox = screen.getByRole("menuitemcheckbox", { name: "联网搜索" });
  await user.click(checkbox);
  expect(checkbox).toHaveAttribute("aria-checked", "true");
  expect(screen.getByRole("menu")).toBeVisible();
  expect(within(checkbox).queryByRole("switch")).not.toBeInTheDocument();
  expect(within(checkbox).queryByRole("button")).not.toBeInTheDocument();
  await user.keyboard("{Escape}");
  await waitFor(() =>
    expect(screen.queryByRole("menu")).not.toBeInTheDocument(),
  );
  expect(screen.getByRole("button", { name: "添加附件和功能" })).toHaveFocus();
  await user.keyboard("{ArrowDown}");
  await screen.findByRole("menu");
  await user.keyboard("{End}");
  await waitFor(() =>
    expect(
      screen.getByRole("menuitemcheckbox", { name: "联网搜索" }),
    ).toHaveFocus(),
  );
  await user.keyboard(" ");
  expect(
    screen.getByRole("menuitemcheckbox", { name: "联网搜索" }),
  ).toHaveAttribute("aria-checked", "false");
  expect(picker).not.toHaveBeenCalled();
  expect(commands).toHaveLength(0);
  expect(localStorage.length).toBe(0);
  expect(sessionStorage.length).toBe(0);
  await user.click(screen.getByRole("heading"));
  await waitFor(() =>
    expect(screen.queryByRole("menu")).not.toBeInTheDocument(),
  );
});

test("test_no_attachment_capability_keeps_web_feature", async () => {
  render(<Harness supportsAttachments={false} />);
  const user = await openMenu();
  expect(
    screen.queryByRole("menuitem", { name: "上传和添加文件" }),
  ).not.toBeInTheDocument();
  expect(screen.getAllByRole("separator")).toHaveLength(1);
  await user.click(screen.getByRole("menuitemcheckbox", { name: "联网搜索" }));
  expect(
    screen.getByRole("menuitemcheckbox", { name: "联网搜索" }),
  ).toHaveAttribute("aria-checked", "true");
});

test("test_reactivated_composer_receives_current_false_when_options_are_unchanged", async () => {
  render(<Harness />);
  await act(async () => {
    await runtime.threads
      .getItemById(runtime.threads.getState().mainThreadId)
      .initialize();
  });
  const originalId = runtime.threads.getState().mainThreadId;
  const user = await openMenu();
  await user.click(screen.getByRole("menuitemcheckbox", { name: "联网搜索" }));
  await user.keyboard("{Escape}");
  expect(runtime.thread.composer.getState().runConfig.custom).toMatchObject({
    web_access_enabled: true,
  });
  await act(async () => {
    await runtime.threads.switchToThread("remote-b");
  });
  // This fixture supplies the current option value explicitly; the production
  // MyAssistant owner separately verifies the activation reset on every render.
  await openMenu();
  await user.click(screen.getByRole("menuitemcheckbox", { name: "联网搜索" }));
  await user.keyboard("{Escape}");
  expect(runtime.thread.composer.getState().runConfig.custom).toMatchObject({
    web_access_enabled: false,
  });
  await act(async () => {
    await runtime.threads.switchToThread(originalId);
  });
  expect(runtime.thread.composer.getState().runConfig.custom).toMatchObject({
    web_access_enabled: false,
  });
  await act(async () => {
    runtime.thread.composer.setText("Fresh activation");
    await runtime.thread.composer.send();
  });
  await waitFor(() => expect(runStarts()).toHaveLength(1));
  expect(configurable(runStarts()[0]!)).toMatchObject({
    web_access_enabled: false,
  });
});

test("test_model_and_web_intent_do_not_overwrite_each_other", async () => {
  render(<Harness acceptRuns />);
  await act(async () => {
    await runtime.threads
      .getItemById(runtime.threads.getState().mainThreadId)
      .initialize();
  });
  const user = await openMenu();
  await user.click(screen.getByRole("menuitemcheckbox", { name: "联网搜索" }));
  await user.keyboard("{Escape}");
  expect(screen.getByRole("combobox")).toHaveTextContent("DeepSeek Flash");
  await user.click(screen.getByRole("combobox"));
  await user.click(await screen.findByRole("option", { name: /GPT-6 Luna/ }));
  await act(async () => {
    runtime.thread.composer.setText("Search the official sources");
    await runtime.thread.composer.send();
  });
  await waitFor(() => expect(runStarts()).toHaveLength(1));
  await waitFor(() => expect(runtime.thread.getState().isRunning).toBe(true));
  expect(configurable(runStarts()[0]!)).toEqual({
    thread_id: "remote-a",
    model: "openai:gpt-6-luna",
    reasoning_effort: "medium",
    web_access_enabled: true,
    user_time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
  });
  await openMenu();
  expect(screen.getByRole("note")).toHaveTextContent("仅影响下一次发送");
  const callsBeforeToggle = commands.length;
  await user.click(screen.getByRole("menuitemcheckbox", { name: "联网搜索" }));
  expect(commands).toHaveLength(callsBeforeToggle);
  await user.keyboard("{Escape}");
  // The official adapter keeps the admitted run's options for approval resume.
  await act(async () => {
    interruptRun();
  });
  await waitFor(() => expect(runtime.thread.getState().isRunning).toBe(false));
  await act(async () => {
    await stream![STREAM_CONTROLLER].hydrate("remote-a");
  });
  expect(stream!.interrupts).toEqual(
    expect.arrayContaining([expect.objectContaining({ id: "approval" })]),
  );
  await act(async () => {
    await expect(
      respondAll({ approval: { decisions: [{ type: "approve" }] } }),
    ).rejects.toThrow("Synthetic network boundary");
  });
  const resume = commands.find((command) => command.method === "input.respond");
  expect(resume).toBeDefined();
  // run.start adds the transport's thread_id; input.respond addresses the
  // bound thread separately and carries the original application context.
  const { thread_id: threadId, ...originalContext } = configurable(
    runStarts()[0]!,
  )!;
  expect(threadId).toBe("remote-a");
  expect(configurable(resume!)).toEqual(originalContext);
  expect(runtime.thread.composer.getState().runConfig.custom).toMatchObject({
    web_access_enabled: false,
    model: "openai:gpt-6-luna",
  });
  await act(async () => {
    runtime.thread.composer.setText("Next request");
    await runtime.thread.composer.send();
  });
  await waitFor(() => expect(runStarts()).toHaveLength(2));
  expect(configurable(runStarts()[1]!)).toMatchObject({
    model: "openai:gpt-6-luna",
    reasoning_effort: "medium",
    web_access_enabled: false,
  });
});

test("test_edit_uses_current_intent_and_model_in_actual_sdk_submission", async () => {
  render(<Harness />);
  await act(async () => {
    await runtime.thread.append({
      role: "user",
      content: [{ type: "text", text: "Original" }],
      startRun: false,
    });
  });
  const user = await openMenu();
  await user.click(screen.getByRole("menuitemcheckbox", { name: "联网搜索" }));
  await user.keyboard("{Escape}");
  // Initialize the real remote thread through its public API before editing.
  await act(async () => {
    await runtime.threads
      .getItemById(runtime.threads.getState().mainThreadId)
      .initialize();
  });
  await act(async () => {
    runtime.thread.getMessageByIndex(0).composer.beginEdit();
  });
  jest.spyOn(stream!.client.threads, "getHistory").mockResolvedValue([
    {
      values: { messages: [] },
      checkpoint: { checkpoint_id: "empty-checkpoint" },
    },
  ] as never);
  await user.click(screen.getByRole("combobox"));
  await user.click(await screen.findByRole("option", { name: /GPT-6 Luna/ }));
  await waitFor(() =>
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument(),
  );
  await user.click(screen.getByRole("combobox"));
  await user.click(await screen.findByRole("button", { name: /思考强度/ }));
  await user.click(await screen.findByRole("menuitemradio", { name: "Max" }));
  await waitFor(() =>
    expect(screen.queryByRole("menuitemradio")).not.toBeInTheDocument(),
  );
  await user.keyboard("{Escape}");
  const edit = document.querySelector<HTMLElement>(
    '[data-slot="aui_edit-composer-wrapper"]',
  )!;
  await user.click(
    within(edit).getByRole("button", { name: "添加附件和功能" }),
  );
  await screen.findByRole("menu");
  await user.click(screen.getByRole("menuitemcheckbox", { name: "联网搜索" }));
  await user.keyboard("{Escape}");
  expect(runtime.thread.composer.getState().runConfig.custom).toMatchObject({
    web_access_enabled: false,
  });
  await act(async () => {
    runtime.thread.getMessageByIndex(0).composer.setText("Edited search");
  });
  fireEvent.click(within(edit).getByRole("button", { name: "发送" }));
  await waitFor(() => expect(runStarts()).toHaveLength(1));
  expect(configurable(runStarts()[0]!)).toEqual({
    thread_id: "remote-a",
    checkpoint_id: "empty-checkpoint",
    model: "openai:gpt-6-luna",
    reasoning_effort: "max",
    web_access_enabled: false,
    user_time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
  });
});
