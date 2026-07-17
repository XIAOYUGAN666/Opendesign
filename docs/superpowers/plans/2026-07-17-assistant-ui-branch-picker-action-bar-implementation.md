# assistant-ui BranchPicker 与 ActionBar 官方架构对齐实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 使用 assistant-ui 官方 primitive 完成 User/Assistant 消息 ActionBar，并用公开 runtime 状态证明普通流式回答不会产生幽灵 BranchPicker。

**Architecture:** Desktop Host 继续使用 `useStreamRuntime` 和 assistant-ui `MessageRepository` 作为唯一消息与分支事实源。生产代码只在 `MessagePrimitive.Root` 内重新组合 `ActionBarPrimitive`、`BranchPickerPrimitive` 和 Footer 样式；动作状态、禁用、复制计时、编辑、重新生成、导出和分支切换均由官方 primitive/runtime 负责。分支问题通过真实 `useStreamRuntime` 加可控 `@langchain/react/useStream` 测试替身进行身份合同诊断，不增加本地 branch store、消息 ID 映射或 CSS 计数掩盖。

**Tech Stack:** React、TypeScript、`@assistant-ui/react` 0.14.x、`@assistant-ui/react-langchain` 0.0.x、`@langchain/react` 1.0.x、Vitest、Testing Library、Tailwind CSS 4、Tauri WebView。

**Design source:** `docs/superpowers/specs/2026-07-17-assistant-ui-branch-picker-action-bar-design.md`

## Global Constraints

- `useStreamRuntime` 和 assistant-ui `MessageRepository` 继续是唯一 runtime 与分支事实源。
- `BranchPickerPrimitive.Root` 必须保留 `hideWhenSingleBranch`；不得用 CSS、`AuiIf` 或自定义 `branchCount` 隐藏错误数据。
- Thread 运行期间 ActionBar 使用 `hideWhenRunning` 整体隐藏；真实多分支 BranchPicker 保持可见，Previous/Next 由官方 runtime 禁用。
- Assistant 动作顺序固定为 Copy、Reload、ExportMarkdown；User 动作顺序固定为 Copy、Edit；两者之后才是 BranchPicker。
- 两类 ActionBar Root 都使用 `autohide="not-last"` 和 `autohideFloat="always"`。
- Copy 使用 `copiedDuration={2000}`；本地只根据官方 `data-copied`/`message.isCopied` 切换图标。
- 不给 Copy、Reload、Edit、ExportMarkdown 添加自定义 `onClick`、本地 pending 状态、Clipboard 实现、重新生成实现、编辑状态机或导出实现。
- 不 patch、复制或 fork assistant-ui `MessageRepository`，不新增前端 Agent 状态机、第二条流连接或后端 BranchPicker 协议。
- 当前依赖声明和 lockfile 不在预定修改范围。只有 Task 1 的稳定 ID/乐观占位回归失败并且官方支持版本通过同一测试时，才另行修订本计划并整体更新依赖组合。
- Python、Agent Server、Tauri 和 MCP provider 不属于本实施范围。
- Desktop Host 使用 Node.js `>=20`；验证入口为 `npm test` 和 `npm run build`。
- 实施代码完成后运行 `graphify update .`，保持项目知识图谱与源码同步。

## File Structure

- Create: `apps/desktop-host/src/test/useStreamRuntimeBranches.test.tsx`
  - 使用公开 `useStreamRuntime`、`AssistantRuntimeProvider` 和 `useAui` 记录普通流式、乐观占位、非乐观 ID 更换、Reload/Edit fork、取消、错误和新 runtime 隔离的分支状态。
- Create: `apps/desktop-host/src/test/threadMessageActions.test.tsx`
  - 使用官方 `useLocalRuntime` 作为 test-only primitive harness，验证真实按钮、动作、Footer 顺序、浮动、运行中关闭和 BranchPicker 根据 runtime capability 的可用性。
- Modify: `apps/desktop-host/vite.config.ts`
  - 让 Vitest 内联转换 `@assistant-ui/react-langchain`，使其传递依赖 `@langchain/react/useStream` 可以由 runtime 合同测试稳定替身。
- Modify: `apps/desktop-host/src/test/setup.ts`
  - 为 jsdom 提供 `ResizeObserver` 和 `HTMLElement.scrollTo`，供实际 `ThreadPrimitive.Viewport` 测试使用。
- Modify: `apps/desktop-host/src/components/assistant-ui/thread.tsx:24-52,328-485`
  - 移除 More 菜单；重组 Assistant/User Footer；增加 User Copy；增加官方 Root 配置和已批准样式。
- Modify: `docs/current-architecture.md:5,24-25`
  - 记录已经落地的消息 ActionBar/BranchPicker 官方职责边界。
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md:60-71`
  - 补充消息动作、分支事实源和运行中行为。
- Modify: `docs/DEVELOPMENT_TESTING.md:129-135,400-430`
  - 增加 focused tests 和本次实际验证记录，区分自动化、桌面联调与外部阻塞。

---

### Task 1: 锁定 `useStreamRuntime` 消息身份与分支合同

**Files:**
- Create: `apps/desktop-host/src/test/useStreamRuntimeBranches.test.tsx`

**Interfaces:**
- Consumes: `useStreamRuntime(options)`、`AssistantRuntimeProvider`、`useAui()`、`@langchain/react/useStream` 的公开快照形态。
- Produces: `createMockStream()`、`renderAui()` 和八个分支身份回归用例；后续任务以这些用例作为禁止本地 BranchPicker workaround 的证据门槛。

本任务是 characterization/diagnostic gate：稳定 ID、乐观占位回收、Reload/Edit fork、取消、错误和 fresh runtime 用例在当前官方组合上应直接 PASS；非乐观 ID 更换用例应证明官方 repository 将两个 ID 解释为两个真实分支。它不是通过修改生产代码制造 RED/GREEN。

- [x] **Step 1: 创建真实 `useStreamRuntime` 测试 harness 和身份用例**

创建 `apps/desktop-host/src/test/useStreamRuntimeBranches.test.tsx`：

```tsx
import { act, renderHook, waitFor } from "@testing-library/react";
import {
  AssistantRuntimeProvider,
  type RemoteThreadListAdapter,
  useAui,
} from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

const { mockUseChannel, mockUseStream, streamController } = vi.hoisted(() => ({
  mockUseChannel: vi.fn(() => []),
  mockUseStream: vi.fn(),
  streamController: Symbol("STREAM_CONTROLLER"),
}));

vi.mock("@langchain/react", () => ({
  STREAM_CONTROLLER: streamController,
  useChannel: mockUseChannel,
  useStream: mockUseStream,
}));

type LangChainMessage = {
  id: string;
  content: string;
  _getType: () => "human" | "ai";
};

type MockStream = {
  messages: LangChainMessage[];
  isLoading: boolean;
  isThreadLoading: boolean;
  values: Record<string, unknown>;
  interrupts: unknown[];
  toolCalls: unknown[];
  subagents: unknown[];
  subgraphs: unknown[];
  error: unknown;
  submit: ReturnType<typeof vi.fn>;
  respond: ReturnType<typeof vi.fn>;
  respondAll: ReturnType<typeof vi.fn>;
  interrupt: ReturnType<typeof vi.fn>;
  stop: ReturnType<typeof vi.fn>;
  client: Record<string, unknown>;
  [streamController]: {
    messageMetadataStore: {
      getSnapshot: ReturnType<typeof vi.fn>;
    };
  };
};

const message = (
  id: string,
  type: "human" | "ai",
  content: string,
): LangChainMessage => ({
  id,
  content,
  _getType: () => type,
});

const createMockStream = (
  messages: LangChainMessage[] = [],
): MockStream => ({
  messages,
  isLoading: false,
  isThreadLoading: false,
  values: {},
  interrupts: [],
  toolCalls: [],
  subagents: [],
  subgraphs: [],
  error: undefined,
  submit: vi.fn(async () => {}),
  respond: vi.fn(),
  respondAll: vi.fn(),
  interrupt: vi.fn(),
  stop: vi.fn(async () => {}),
  client: {},
  [streamController]: {
    messageMetadataStore: {
      getSnapshot: vi.fn(),
    },
  },
});

const createThreadListAdapter = (): RemoteThreadListAdapter => ({
  list: vi.fn(async () => ({ threads: [] })),
  initialize: vi.fn(async () => ({
    externalId: "thread-1",
    remoteId: "thread-1",
  })),
  fetch: vi.fn(async () => ({
    externalId: "thread-1",
    remoteId: "thread-1",
    status: "regular" as const,
  })),
  rename: vi.fn(async () => {}),
  archive: vi.fn(async () => {}),
  unarchive: vi.fn(async () => {}),
  delete: vi.fn(async () => {}),
  generateTitle: vi.fn(async () => new ReadableStream() as never),
});

const renderAui = (
  stream: MockStream,
  threadListAdapter?: RemoteThreadListAdapter,
) => {
  mockUseStream.mockReturnValue(stream);
  const runtimeHook = renderHook(() =>
    useStreamRuntime({
      apiUrl: "/api",
      assistantId: "agent",
      ...(threadListAdapter
        ? { unstable_threadListAdapter: threadListAdapter }
        : {}),
    } as never),
  );
  const Wrapper = ({ children }: { children: ReactNode }) => (
    <AssistantRuntimeProvider runtime={runtimeHook.result.current}>
      {children}
    </AssistantRuntimeProvider>
  );
  Wrapper.displayName = "StreamRuntimeTestWrapper";
  const auiHook = renderHook(() => useAui(), { wrapper: Wrapper });

  return {
    aui: () => auiHook.result.current,
    rerender: () => {
      runtimeHook.rerender();
      auiHook.rerender();
    },
    unmount: () => {
      auiHook.unmount();
      runtimeHook.unmount();
    },
  };
};

const assistantMessages = (aui: ReturnType<typeof useAui>) =>
  aui
    .thread()
    .getState()
    .messages.filter((item) => item.role === "assistant");

const lastAssistant = (aui: ReturnType<typeof useAui>) =>
  assistantMessages(aui).at(-1);

describe("useStreamRuntime branch identity", () => {
  it("recycles the optimistic placeholder when the first real assistant message arrives", async () => {
    const user = message("u1", "human", "question");
    const stream = createMockStream([user]);
    stream.isLoading = true;
    const view = renderAui(stream);

    await waitFor(() => {
      const optimistic = lastAssistant(view.aui());
      expect(optimistic?.metadata.isOptimistic).toBe(true);
      expect(optimistic?.branchCount).toBe(1);
    });

    stream.messages = [user, message("a1", "ai", "H")];
    view.rerender();

    await waitFor(() => {
      const assistant = lastAssistant(view.aui());
      expect(assistant?.id).toBe("a1");
      expect(assistant?.metadata.isOptimistic).not.toBe(true);
      expect(assistant?.branchCount).toBe(1);
      expect(assistantMessages(view.aui())).toHaveLength(1);
    });
  });

  it("keeps one branch while the same non-optimistic assistant id streams and completes", async () => {
    const user = message("u1", "human", "question");
    const stream = createMockStream([
      user,
      message("a1", "ai", "partial"),
    ]);
    stream.isLoading = true;
    const view = renderAui(stream);

    stream.messages = [user, message("a1", "ai", "complete answer")];
    view.rerender();

    await waitFor(() => {
      expect(lastAssistant(view.aui())?.id).toBe("a1");
      expect(lastAssistant(view.aui())?.branchCount).toBe(1);
    });

    stream.isLoading = false;
    view.rerender();

    await waitFor(() => {
      expect(lastAssistant(view.aui())?.branchCount).toBe(1);
      expect(assistantMessages(view.aui())).toHaveLength(1);
    });
  });

  it("treats a non-optimistic assistant id change as a real sibling branch", async () => {
    const user = message("u1", "human", "question");
    const stream = createMockStream([user, message("a1", "ai", "first")]);
    const view = renderAui(stream);

    stream.messages = [user, message("a2", "ai", "second id")];
    view.rerender();

    await waitFor(() => {
      expect(lastAssistant(view.aui())?.id).toBe("a2");
      expect(lastAssistant(view.aui())?.branchNumber).toBe(2);
      expect(lastAssistant(view.aui())?.branchCount).toBe(2);
    });
  });

  it("reloads through the official fork submit path and preserves both assistant branches", async () => {
    const user = message("u1", "human", "question");
    const stream = createMockStream([user, message("a1", "ai", "first")]);
    stream[streamController].messageMetadataStore.getSnapshot.mockReturnValue(
      new Map([["a1", { parentCheckpointId: "cp-u1" }]]),
    );
    const adapter = createThreadListAdapter();
    const view = renderAui(stream, adapter);

    await act(async () => {
      view.aui().thread().message({ index: 1 }).reload();
    });

    await waitFor(() => {
      expect(adapter.initialize).toHaveBeenCalledOnce();
      expect(stream.submit).toHaveBeenCalledWith(null, {
        forkFrom: "cp-u1",
      });
    });

    stream.messages = [user, message("a2", "ai", "regenerated")];
    view.rerender();
    await waitFor(() => {
      expect(lastAssistant(view.aui())?.id).toBe("a2");
      expect(lastAssistant(view.aui())?.branchCount).toBe(2);
    });
  });

  it("edits through the official fork submit path and preserves both user branches", async () => {
    const user = message("u1", "human", "question");
    const stream = createMockStream([user, message("a1", "ai", "answer")]);
    const getHistory = vi.fn(async () => [
      {
        checkpoint: { checkpoint_id: "cp-root" },
        values: { messages: [] },
      },
    ]);
    stream.client = { threads: { getHistory } };
    const adapter = createThreadListAdapter();
    const view = renderAui(stream, adapter);

    await act(async () => {
      const composer = view.aui().thread().message({ index: 0 }).composer();
      composer.beginEdit();
      composer.setText("edited question");
      composer.send();
    });

    await waitFor(() => {
      expect(adapter.initialize).toHaveBeenCalledOnce();
      expect(getHistory).toHaveBeenCalledWith("thread-1", { limit: 100 });
      expect(stream.submit).toHaveBeenCalledWith(
        {
          messages: [{ type: "human", content: "edited question" }],
        },
        { forkFrom: "cp-root" },
      );
    });

    stream.messages = [
      message("u2", "human", "edited question"),
      message("a2", "ai", "edited answer"),
    ];
    view.rerender();
    await waitFor(() => {
      const currentUser = view
        .aui()
        .thread()
        .getState()
        .messages.find((item) => item.id === "u2");
      expect(currentUser?.branchCount).toBe(2);
    });
  });

  it("removes an empty optimistic assistant when the run is cancelled", async () => {
    const stream = createMockStream([
      message("u1", "human", "question"),
    ]);
    stream.isLoading = true;
    const view = renderAui(stream);

    await waitFor(() => {
      expect(lastAssistant(view.aui())?.metadata.isOptimistic).toBe(true);
    });

    act(() => {
      view.aui().thread().cancelRun();
    });

    expect(stream.stop).toHaveBeenCalledOnce();
    await waitFor(() => {
      expect(assistantMessages(view.aui())).toHaveLength(0);
    });
  });

  it("keeps one branch when a stable assistant message enters an error state", async () => {
    const user = message("u1", "human", "question");
    const stream = createMockStream([
      user,
      message("a1", "ai", "partial answer"),
    ]);
    stream.isLoading = true;
    const view = renderAui(stream);

    stream.isLoading = false;
    stream.error = new Error("model failed");
    view.rerender();

    await waitFor(() => {
      expect(lastAssistant(view.aui())?.id).toBe("a1");
      expect(lastAssistant(view.aui())?.branchCount).toBe(1);
      expect(assistantMessages(view.aui())).toHaveLength(1);
    });
  });

  it("does not carry repository branches into a fresh runtime instance", async () => {
    const user = message("u1", "human", "question");
    const branchedStream = createMockStream([
      user,
      message("a1", "ai", "first"),
    ]);
    const first = renderAui(branchedStream);

    branchedStream.messages = [user, message("a2", "ai", "second")];
    first.rerender();
    await waitFor(() => {
      expect(lastAssistant(first.aui())?.branchCount).toBe(2);
    });
    first.unmount();

    const second = renderAui(createMockStream());
    await waitFor(() => {
      expect(second.aui().thread().getState().messages).toEqual([]);
    });
  });
});
```

- [x] **Step 2: 运行 focused characterization tests**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- useStreamRuntimeBranches.test.tsx
```

Expected:

- 8 tests PASS；
- 乐观占位到真实 `a1` 始终 `branchCount === 1`；
- 同一 `a1` 内容更新始终 `branchCount === 1`；
- `a1 -> a2` 非乐观 ID 更换明确得到 `branchCount === 2`；
- Reload/Edit 通过官方 checkpoint fork submit 路径，并在新快照到达后形成真实 Assistant/User 分支；
- 取消、错误快照和 fresh runtime 不保留幽灵助手分支。

如果前两个稳定身份用例失败，立即停止后续生产改动：保存失败输出，依据官方支持版本矩阵验证完整依赖组合，不得在 `thread.tsx` 增加 branch 过滤。如果只有非乐观 ID 更换用例得到 2，这正是预期诊断证据，继续 Task 2。

- [x] **Step 3: 提交 runtime 身份合同测试**

```powershell
git add apps/desktop-host/src/test/useStreamRuntimeBranches.test.tsx apps/desktop-host/vite.config.ts
git commit -m "test: lock stream runtime branch identity contract"
```

---

### Task 2: 用失败的 DOM/动作测试定义最终消息 Footer

**Files:**
- Create: `apps/desktop-host/src/test/threadMessageActions.test.tsx`
- Modify: `apps/desktop-host/src/components/assistant-ui/thread.tsx:24-52,328-485`

**Interfaces:**
- Consumes: `Thread`、官方 `useLocalRuntime` test harness、`ActionBarPrimitive`、`BranchPickerPrimitive`、`TooltipIconButton`。
- Produces: `aui_assistant-action-bar-slot`、`aui_user-message-footer`、`aui_user-action-bar-slot` 三个稳定 DOM slot；Assistant `[复制, 重新生成, 导出 Markdown, BranchPicker]` 和 User `[复制, 编辑, BranchPicker]`。

- [x] **Step 1: 写入会在当前 UI 上失败的消息动作与 Footer 测试**

创建 `apps/desktop-host/src/test/threadMessageActions.test.tsx`：

```tsx
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import {
  AssistantRuntimeProvider,
  type ChatModelAdapter,
  type ThreadMessageLike,
  useAui,
  useLocalRuntime,
} from "@assistant-ui/react";
import type { FC } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Thread } from "@/components/assistant-ui/thread";

const initialMessages: ThreadMessageLike[] = [
  {
    id: "u1",
    role: "user",
    content: [{ type: "text", text: "用户问题" }],
  },
  {
    id: "a1",
    role: "assistant",
    content: [{ type: "text", text: "助手回答" }],
    status: { type: "complete", reason: "stop" },
  },
];

const immediateAdapter: ChatModelAdapter = {
  async *run() {
    yield {
      content: [{ type: "text", text: "重新生成回答" }],
    };
  },
};

let capturedAui: ReturnType<typeof useAui> | undefined;

const CaptureAui: FC = () => {
  capturedAui = useAui();
  return null;
};

const renderThread = (
  adapter: ChatModelAdapter = immediateAdapter,
  messages: ThreadMessageLike[] = initialMessages,
) => {
  capturedAui = undefined;
  const App: FC = () => {
    const runtime = useLocalRuntime(adapter, { initialMessages: messages });
    return (
      <AssistantRuntimeProvider runtime={runtime}>
        <CaptureAui />
        <Thread />
      </AssistantRuntimeProvider>
    );
  };
  const view = render(<App />);
  return { ...view, aui: () => capturedAui! };
};

const messageRoot = (
  container: HTMLElement,
  role: "user" | "assistant",
) => {
  const root = container.querySelector<HTMLElement>(`[data-role="${role}"]`);
  expect(root).not.toBeNull();
  return root!;
};

const hoverUserMessage = async (container: HTMLElement) => {
  const root = messageRoot(container, "user");
  fireEvent.mouseEnter(root);
  await waitFor(() => {
    expect(root.querySelector(".aui-user-action-bar-root")).not.toBeNull();
  });
  return root;
};

const expectBefore = (first: Element, second: Element) => {
  expect(
    first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).not.toBe(0);
};

const readBlob = (blob: Blob) =>
  new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(String(reader.result ?? "")));
    reader.addEventListener("error", () => reject(reader.error));
    reader.readAsText(blob);
  });

beforeEach(() => {
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: { writeText: vi.fn(async () => {}) },
  });
  Object.defineProperty(URL, "createObjectURL", {
    configurable: true,
    value: vi.fn(() => "blob:assistant-message"),
  });
  Object.defineProperty(URL, "revokeObjectURL", {
    configurable: true,
    value: vi.fn(),
  });
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("message action bars", () => {
  it("renders direct role-specific actions and uses the official floating state", async () => {
    const { container } = renderThread();
    const assistant = messageRoot(container, "assistant");
    const assistantBar = assistant.querySelector<HTMLElement>(
      ".aui-assistant-action-bar-root",
    );

    expect(assistantBar).not.toBeNull();
    expect(assistantBar).not.toHaveAttribute("data-floating");
    expect(container.querySelector(".aui-branch-picker-root")).toBeNull();
    const assistantButtons = within(assistantBar!).getAllByRole("button");
    expect(
      assistantButtons.map((button) => button.textContent?.trim()),
    ).toEqual(["复制", "重新生成", "导出 Markdown"]);
    for (const button of assistantButtons) expect(button).toHaveClass("size-7");
    expect(screen.queryByRole("button", { name: "更多" })).not.toBeInTheDocument();

    const user = await hoverUserMessage(container);
    const userBar = user.querySelector<HTMLElement>(".aui-user-action-bar-root");
    expect(userBar).toHaveAttribute("data-floating", "true");
    expect(userBar).toHaveClass(
      "motion-reduce:data-[floating]:animate-none",
    );
    const userButtons = within(userBar!).getAllByRole("button");
    expect(
      userButtons.map((button) => button.textContent?.trim()),
    ).toEqual(["复制", "编辑"]);
    for (const button of userButtons) expect(button).toHaveClass("size-7");

    fireEvent.mouseLeave(user);
    await waitFor(() => {
      expect(user.querySelector(".aui-user-action-bar-root")).toBeNull();
    });
  });

  it("copies both user and assistant text and clears copied state after two seconds", async () => {
    const { container } = renderThread();
    const user = await hoverUserMessage(container);
    vi.useFakeTimers();
    const userCopy = within(user).getByRole("button", { name: "复制" });
    const assistantCopy = within(messageRoot(container, "assistant")).getByRole(
      "button",
      { name: "复制" },
    );
    const writeText = vi.mocked(navigator.clipboard.writeText);

    await act(async () => {
      fireEvent.click(userCopy);
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(writeText).toHaveBeenCalledWith("用户问题");
    expect(userCopy).toHaveAttribute("data-copied", "true");

    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(userCopy).not.toHaveAttribute("data-copied");

    await act(async () => {
      fireEvent.click(assistantCopy);
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(writeText).toHaveBeenLastCalledWith("助手回答");
    expect(assistantCopy).toHaveAttribute("data-copied", "true");
  });

  it("exports assistant text through the default Markdown download", async () => {
    const { container } = renderThread();
    const exportButton = within(messageRoot(container, "assistant")).getByRole(
      "button",
      { name: "导出 Markdown" },
    );

    fireEvent.click(exportButton);

    const createObjectURL = vi.mocked(URL.createObjectURL);
    expect(createObjectURL).toHaveBeenCalledOnce();
    const blob = createObjectURL.mock.calls[0]![0] as Blob;
    expect(blob.type).toBe("text/markdown");
    expect(await readBlob(blob)).toBe("助手回答");
    expect(HTMLAnchorElement.prototype.click).toHaveBeenCalledOnce();
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:assistant-message");
  });

  it("lets official primitives disable copy and export when text is empty", () => {
    const { container } = renderThread(immediateAdapter, [
      {
        id: "a-empty",
        role: "assistant",
        content: [],
        status: { type: "complete", reason: "stop" },
      },
    ]);
    const assistant = messageRoot(container, "assistant");

    expect(
      within(assistant).getByRole("button", { name: "复制" }),
    ).toBeDisabled();
    expect(
      within(assistant).getByRole("button", { name: "导出 Markdown" }),
    ).toBeDisabled();
  });

  it("enters and cancels the official user EditComposer", async () => {
    const { container } = renderThread();
    const user = await hoverUserMessage(container);

    fireEvent.click(within(user).getByRole("button", { name: "编辑" }));

    const editComposer = await waitFor(() => {
      const root = container.querySelector<HTMLElement>(
        ".aui-edit-composer-root",
      );
      expect(root).not.toBeNull();
      return root!;
    });
    const editor = within(editComposer).getByRole("textbox");
    expect(editor).toHaveValue("用户问题");
    fireEvent.click(screen.getByRole("button", { name: "取消" }));

    await waitFor(() => {
      expect(screen.queryByRole("button", { name: "取消" })).not.toBeInTheDocument();
      expect(messageRoot(container, "user")).toBeInTheDocument();
    });
  });

  it("creates a real assistant branch and keeps ActionBar before BranchPicker", async () => {
    const { container } = renderThread();

    fireEvent.click(screen.getByRole("button", { name: "重新生成" }));

    await waitFor(() => {
      const assistant = messageRoot(container, "assistant");
      expect(
        assistant.querySelector(".aui-branch-picker-state"),
      ).toHaveTextContent(/2\s*\/\s*2/);
    });

    const footer = container.querySelector<HTMLElement>(
      '[data-slot="aui_assistant-message-footer"]',
    )!;
    const actionSlot = footer.querySelector<HTMLElement>(
      '[data-slot="aui_assistant-action-bar-slot"]',
    )!;
    const picker = footer.querySelector<HTMLElement>(
      ".aui-branch-picker-root",
    )!;
    expect(actionSlot).toHaveClass("w-24");
    expectBefore(actionSlot, picker);
  });

  it("creates a real user edit branch and keeps Copy, Edit, BranchPicker order", async () => {
    const { container } = renderThread();
    const user = await hoverUserMessage(container);

    fireEvent.click(within(user).getByRole("button", { name: "编辑" }));
    const editComposer = await waitFor(() => {
      const root = container.querySelector<HTMLElement>(
        ".aui-edit-composer-root",
      );
      expect(root).not.toBeNull();
      return root!;
    });
    const editor = within(editComposer).getByRole("textbox");
    fireEvent.change(editor, { target: { value: "已编辑问题" } });
    fireEvent.click(screen.getByRole("button", { name: "更新" }));

    await waitFor(() => {
      expect(
        messageRoot(container, "user").querySelector(
          ".aui-branch-picker-state",
        ),
      ).toHaveTextContent(/2\s*\/\s*2/);
    });

    const editedUser = await hoverUserMessage(container);
    const footer = editedUser.querySelector<HTMLElement>(
      '[data-slot="aui_user-message-footer"]',
    )!;
    const actionSlot = footer.querySelector<HTMLElement>(
      '[data-slot="aui_user-action-bar-slot"]',
    )!;
    const picker = footer.querySelector<HTMLElement>(
      ".aui-branch-picker-root",
    )!;
    expect(actionSlot).toHaveClass("w-16");
    expectBefore(actionSlot, picker);
    expect(
      within(actionSlot).getAllByRole("button").map((button) =>
        button.textContent?.trim(),
      ),
    ).toEqual(["复制", "编辑"]);
  });

  it("hides ActionBars while running while BranchPicker follows runtime availability", async () => {
    let runCount = 0;
    let releaseSecondRun: (() => void) | undefined;
    const adapter: ChatModelAdapter = {
      async *run() {
        runCount += 1;
        if (runCount === 2) {
          await new Promise<void>((resolve) => {
            releaseSecondRun = resolve;
          });
        }
        yield {
          content: [{ type: "text", text: `回答 ${runCount}` }],
        };
      },
    };
    const { container, aui } = renderThread(adapter);

    fireEvent.click(screen.getByRole("button", { name: "重新生成" }));
    await waitFor(() => {
      expect(
        messageRoot(container, "assistant").querySelector(
          ".aui-branch-picker-root",
        ),
      ).not.toBeNull();
    });

    fireEvent.click(screen.getByRole("button", { name: "重新生成" }));
    await waitFor(() => {
      expect(aui().thread().getState().isRunning).toBe(true);
      expect(container.querySelector(".aui-assistant-action-bar-root")).toBeNull();
      expect(container.querySelector(".aui-user-action-bar-root")).toBeNull();
    });

    const assistant = messageRoot(container, "assistant");
    expect(aui().thread().getState().capabilities.switchBranchDuringRun).toBe(
      true,
    );
    expect(
      within(assistant).getByRole("button", { name: "上一个" }),
    ).toBeEnabled();

    act(() => {
      releaseSecondRun?.();
    });
    await waitFor(() => {
      expect(aui().thread().getState().isRunning).toBe(false);
      expect(
        within(messageRoot(container, "assistant")).getByRole("button", {
          name: "上一个",
        }),
      ).toBeEnabled();
    });
  });
});
```

- [x] **Step 2: 运行测试并确认当前实现 RED**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- threadMessageActions.test.tsx
```

Expected: FAIL，至少明确暴露以下现状：User 缺少复制、Assistant 导出藏在 More 中、Assistant Footer 顺序为 BranchPicker 在前、User Edit 仍是绝对定位、Root 缺少 `autohideFloat="always"`。

- [x] **Step 3: 用官方 primitive 完成最小生产实现**

在 `apps/desktop-host/src/components/assistant-ui/thread.tsx` 中：

1. 从 `@assistant-ui/react` import 中删除 `ActionBarMorePrimitive`；
2. 从 `lucide-react` import 中删除 `MoreHorizontalIcon`；
3. 保留 `DownloadIcon`，因为它成为直接导出按钮；
4. 在 `AssistantMessageIndicator` 后加入共用样式常量：

```tsx
const MESSAGE_ACTION_BAR_CLASS =
  "text-muted-foreground inline-flex items-center gap-1 duration-200 " +
  "motion-safe:data-[floating]:animate-in motion-safe:data-[floating]:fade-in " +
  "motion-safe:data-[floating]:slide-in-from-bottom-1 " +
  "motion-reduce:data-[floating]:animate-none " +
  "data-[floating]:-ms-0.5 data-[floating]:rounded-lg " +
  "data-[floating]:border data-[floating]:border-border/60 " +
  "data-[floating]:bg-background/95 data-[floating]:p-0.5 " +
  "data-[floating]:shadow-sm data-[floating]:backdrop-blur-sm";

const MESSAGE_ACTION_BUTTON_CLASS = "size-7 p-1.5";
const MESSAGE_ACTION_ICON_CLASS = "size-4";
```

5. 将 Assistant Footer 和 `AssistantActionBar` 完整替换为：

```tsx
      <div
        data-slot="aui_assistant-message-footer"
        className={cn("ms-2 flex items-center", ACTION_BAR_HEIGHT)}
      >
        <div
          data-slot="aui_assistant-action-bar-slot"
          className="w-24 shrink-0"
        >
          <AssistantActionBar />
        </div>
        <BranchPicker />
      </div>
    </MessagePrimitive.Root>
  );
};

const AssistantActionBar: FC = () => {
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      autohide="not-last"
      autohideFloat="always"
      className={cn("aui-assistant-action-bar-root", MESSAGE_ACTION_BAR_CLASS)}
    >
      <ActionBarPrimitive.Copy
        copiedDuration={2000}
        render={
          <TooltipIconButton
            tooltip="复制"
            className={MESSAGE_ACTION_BUTTON_CLASS}
          />
        }
      >
        <AuiIf condition={(s) => s.message.isCopied}>
          <CheckIcon
            className={cn(
              MESSAGE_ACTION_ICON_CLASS,
              "animate-in fade-in zoom-in-50 duration-200 ease-out",
            )}
          />
        </AuiIf>
        <AuiIf condition={(s) => !s.message.isCopied}>
          <ClipboardIcon
            className={cn(
              MESSAGE_ACTION_ICON_CLASS,
              "animate-in fade-in zoom-in-75 duration-150",
            )}
          />
        </AuiIf>
      </ActionBarPrimitive.Copy>
      <ActionBarPrimitive.Reload
        render={
          <TooltipIconButton
            tooltip="重新生成"
            className={MESSAGE_ACTION_BUTTON_CLASS}
          />
        }
      >
        <RefreshCwIcon className={MESSAGE_ACTION_ICON_CLASS} />
      </ActionBarPrimitive.Reload>
      <ActionBarPrimitive.ExportMarkdown
        render={
          <TooltipIconButton
            tooltip="导出 Markdown"
            className={MESSAGE_ACTION_BUTTON_CLASS}
          />
        }
      >
        <DownloadIcon className={MESSAGE_ACTION_ICON_CLASS} />
      </ActionBarPrimitive.ExportMarkdown>
    </ActionBarPrimitive.Root>
  );
};
```

6. 将 `UserMessage` 与 `UserActionBar` 完整替换为：

```tsx
const UserMessage: FC = () => {
  return (
    <MessagePrimitive.Root
      data-slot="aui_user-message-root"
      className="fade-in slide-in-from-bottom-1 animate-in grid auto-rows-auto grid-cols-[minmax(72px,1fr)_auto] content-start gap-y-2 px-2 duration-150 [contain-intrinsic-size:auto_60px] [content-visibility:auto] [&:where(>*)]:col-start-2"
      data-role="user"
    >
      <UserMessageAttachments />

      <div className="aui-user-message-content-wrapper relative col-start-2 min-w-0">
        <div className="aui-user-message-content bg-muted text-foreground rounded-xl px-4 py-2 wrap-break-word empty:hidden">
          <MessagePrimitive.Parts />
        </div>
      </div>

      <div
        data-slot="aui_user-message-footer"
        className="col-span-full col-start-1 row-start-3 -me-1 flex min-h-8 items-center justify-end"
      >
        <div
          data-slot="aui_user-action-bar-slot"
          className="w-16 shrink-0"
        >
          <UserActionBar />
        </div>
        <BranchPicker
          data-slot="aui_user-branch-picker"
          className="justify-end"
        />
      </div>
    </MessagePrimitive.Root>
  );
};

const UserActionBar: FC = () => {
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      autohide="not-last"
      autohideFloat="always"
      className={cn("aui-user-action-bar-root", MESSAGE_ACTION_BAR_CLASS)}
    >
      <ActionBarPrimitive.Copy
        copiedDuration={2000}
        render={
          <TooltipIconButton
            tooltip="复制"
            className={MESSAGE_ACTION_BUTTON_CLASS}
          />
        }
      >
        <AuiIf condition={(s) => s.message.isCopied}>
          <CheckIcon
            className={cn(
              MESSAGE_ACTION_ICON_CLASS,
              "animate-in fade-in zoom-in-50 duration-200 ease-out",
            )}
          />
        </AuiIf>
        <AuiIf condition={(s) => !s.message.isCopied}>
          <ClipboardIcon
            className={cn(
              MESSAGE_ACTION_ICON_CLASS,
              "animate-in fade-in zoom-in-75 duration-150",
            )}
          />
        </AuiIf>
      </ActionBarPrimitive.Copy>
      <ActionBarPrimitive.Edit
        render={
          <TooltipIconButton
            tooltip="编辑"
            className={cn(
              "aui-user-action-edit",
              MESSAGE_ACTION_BUTTON_CLASS,
            )}
          />
        }
      >
        <PencilIcon className={MESSAGE_ACTION_ICON_CLASS} />
      </ActionBarPrimitive.Edit>
    </ActionBarPrimitive.Root>
  );
};
```

不得给上述 primitive 增加 `onClick`、`disabled`、`onExport` 或本地 action state。`AuiIf` 仅用于 copied 图标切换。

- [x] **Step 4: 运行 focused tests 并修正测试环境差异**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- threadMessageActions.test.tsx threadCopy.test.ts
```

Expected: 两个 test files 全部 PASS；测试通过 `FileReader` 读取已经传给 `URL.createObjectURL` 的 Blob，不改变生产导出实现。

- [x] **Step 5: 运行 type/build，确认没有遗留 More import**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run build
Select-String -LiteralPath src/components/assistant-ui/thread.tsx -Pattern 'ActionBarMorePrimitive','MoreHorizontalIcon'
```

Expected: build PASS；`Select-String` 无输出。

- [x] **Step 6: 提交 Footer 与 ActionBar 实现**

```powershell
git add apps/desktop-host/src/components/assistant-ui/thread.tsx apps/desktop-host/src/test/threadMessageActions.test.tsx apps/desktop-host/src/test/setup.ts apps/desktop-host/src/test/useStreamRuntimeBranches.test.tsx
git commit -m "feat: align message action bars with assistant-ui"
```

---

### Task 3: 完成全量验证与真实桌面分支验收

**Files:**
- No production file changes expected.

**Interfaces:**
- Consumes: Task 1 的 runtime 身份回归、Task 2 的 primitive/DOM 回归、本地 Agent Server 与 Tauri Desktop Host。
- Produces: 可区分 automated、mocked runtime、真实桌面行为和外部阻塞的验证证据。

- [x] **Step 1: 运行 Desktop Host focused 与全量自动化验证**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- useStreamRuntimeBranches.test.tsx threadMessageActions.test.tsx threadCopy.test.ts
npm test
npm run build
```

Expected: focused tests PASS、完整 Vitest suite PASS、TypeScript/Vite build PASS。允许保留已有的 Vite large-chunk warning，但不得忽略新的 test failure、TypeScript error 或 unhandled rejection。

- [x] **Step 2: 运行本地 Agent Server 桌面行为验收**

在 Tauri Desktop Host 中逐项执行：

1. 新建空 thread，发送普通消息；
2. 从空助手占位、首 token、持续流式直到完成，确认没有 `1/1` 或 `2/2`；
3. 悬停历史 User 和 Assistant 消息，确认 ActionBar 浮动出现且 BranchPicker 不横向跳动；
4. 分别复制 User 与 Assistant 文本，确认 Clipboard 内容和 2 秒 copied 反馈；
5. 导出 Assistant 消息，确认下载 `.md` 且正文正确；
6. 重新生成 Assistant 消息，确认出现真实 `1/2` 或 `2/2`；
7. 重新生成运行期间确认 ActionBar 隐藏、BranchPicker 保持显示、Previous/Next 禁用；
8. 运行完成后切换两个 Assistant 分支；
9. 编辑 User 消息，确认 User 出现真实分支并可切换；
10. 在首 token 前取消一次 run，确认空乐观助手占位被移除且不出现 BranchPicker；
11. 在已有部分回答后取消一次 run，确认保留下来的消息仍只有一个分支；
12. 使用可重复触发的模型/网络错误场景，确认现有 MessageError 出现且不新增分支；
13. 若当前 Agent 流程提供 HITL interrupt，完成一次 interrupt/resume，确认同一消息身份继续且不新增分支；若该流程当前不可触发，记录为未执行的外部条件；
14. 新建另一 thread，确认不继承前一个 thread 的分支计数。

Expected: 可触发的 14 项全部符合，无法触发的错误/HITL 场景逐项记录具体外部条件。若普通流式回答仍出现 `2/2`，记录同一逻辑回答在首个非乐观快照和后续快照中的 LangChain message ID；如果 ID 从 `a1` 变为 `a2`，Task 1 已证明它会被官方 repository 解释为真实分支。此时停止，不得提交 UI 过滤；使用最小测试向 `@langchain/react` / `@assistant-ui/react-langchain` 上游报告或验证官方修复版本。

若本机 Agent Server、模型凭据或 Tauri 环境不可用，明确记录“真实桌面验收未执行”及具体外部条件；不得把 Task 1 的 mocked `useStream` 测试描述为真实 E2E。

- [x] **Step 3: 更新知识图谱**

Run:

```powershell
cd D:\AI\Opendesign
graphify update .
```

Expected: graphify 完成增量更新且不报告空图、shrink guard 或 graph health corruption。若 graphify 报环境问题，保留输出并在最终交付中说明；不得因此改写生产代码。

---

### Task 4: 同步当前架构与验证文档

**Files:**
- Modify: `docs/current-architecture.md:5,24-25`
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md:60-71`
- Modify: `docs/DEVELOPMENT_TESTING.md:129-135,400-430`

**Interfaces:**
- Consumes: Task 3 的实际自动化和桌面验收结果。
- Produces: 与当前代码一致的正式架构事实和可重复验证入口。

- [x] **Step 1: 更新当前架构事实**

在 `docs/current-architecture.md`：

1. 将 `Last Updated` 改为 `2026-07-17`；
2. 在 Desktop renderer 完成度条目后加入：

```markdown
- Desktop renderer 的 User/Assistant 消息 Footer 使用 `MessagePrimitive.Root` 内的官方 `ActionBarPrimitive` 与 `BranchPickerPrimitive`：Assistant 直接显示复制、重新生成、导出 Markdown，User 直接显示复制、编辑，ActionBar 位于 BranchPicker 前。动作状态和可用性由 primitive/runtime 管理；`hideWhenSingleBranch` 隐藏单分支 picker，运行中 ActionBar 隐藏而真实多分支 picker 保持显示且切换按钮禁用。Desktop 不维护自定义消息动作或分支状态。
```

- [x] **Step 2: 更新 Windows Desktop 主线职责边界**

在 `docs/architecture/windows-desktop-agent-core-loop.md` 的 `assistant-ui LangChain Runtime` 小节中，在消息渲染条目后加入：

```markdown
- 消息 Footer 继续组合 assistant-ui 官方 primitive：Assistant ActionBar 为 Copy/Reload/ExportMarkdown，User ActionBar 为 Copy/Edit，二者均使用 `hideWhenRunning`、`autohide="not-last"`、`autohideFloat="always"`，并排在 `hideWhenSingleBranch` BranchPicker 前。Copy/Reload/Edit/ExportMarkdown 的执行、禁用和 copied 状态来自 runtime；前端只定义按钮、可访问名称和布局。
- assistant-ui `MessageRepository` 是分支唯一事实源。普通流式回答从第一份非乐观 Assistant 快照开始必须保持稳定 message ID；乐观占位由官方 runtime 回收，编辑和重新生成才能形成真实兄弟分支。运行期间不隐藏真实 BranchPicker，只禁用切换。
```

- [x] **Step 3: 更新开发测试入口和实际验证记录**

在 `docs/DEVELOPMENT_TESTING.md` 的 Desktop Host 命令后加入 focused 入口：

```powershell
# assistant-ui 消息动作与分支身份回归
npm test -- useStreamRuntimeBranches.test.tsx threadMessageActions.test.tsx threadCopy.test.ts
```

在实际验证记录的最新位置加入：

````markdown
2026-07-17 assistant-ui BranchPicker/ActionBar 官方架构对齐后实际执行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- useStreamRuntimeBranches.test.tsx threadMessageActions.test.tsx threadCopy.test.ts
# passed

npm test
# passed

npm run build
# passed；如仍有 Vite large-chunk warning，属于既有非阻塞警告
```

自动化分支测试使用真实 `useStreamRuntime` 和受控 `@langchain/react/useStream` 测试替身，证明乐观占位与稳定非乐观 message ID 不产生兄弟分支，并证明非乐观 ID 更换会被官方 repository 解释为真实分支。它不是本地 Agent Server E2E。
````

根据 Task 3 的结果紧接着写入以下二者之一：

```markdown
真实桌面验收已执行：普通流式阶段无 BranchPicker；Reload/Edit 产生真实分支；运行中 picker 保持显示且切换禁用；User/Assistant Copy、Edit、Reload 和 ExportMarkdown 行为符合官方 primitive 合同。
```

或：

```markdown
真实桌面验收未执行：本机 Agent Server、模型凭据或 Tauri 启动条件不可用；上述结论仅覆盖 mocked runtime、Vitest 和 build，不描述为真实 E2E。
```

- [x] **Step 4: 检查文档没有把诊断或外部阻塞写成已完成能力**

Run:

```powershell
cd D:\AI\Opendesign
Select-String -Path docs/current-architecture.md,docs/architecture/windows-desktop-agent-core-loop.md,docs/DEVELOPMENT_TESTING.md -Pattern 'BranchPicker','ActionBar','useStreamRuntimeBranches','真实桌面验收'
git diff --check
```

Expected: 命中刚添加的事实与验证记录；`git diff --check` 无 whitespace error。若真实桌面验收受阻，文档必须采用“未执行”段落。

- [x] **Step 5: 提交正式文档同步**

```powershell
git add docs/current-architecture.md docs/architecture/windows-desktop-agent-core-loop.md docs/DEVELOPMENT_TESTING.md
git commit -m "docs: record message action and branch contracts"
```

---

### Task 5: 最终审计与交付

**Files:**
- Verify: all files changed by Tasks 1-4

**Interfaces:**
- Consumes: 已提交的 runtime tests、UI tests、生产组件和正式文档。
- Produces: 可供 code review 的干净变更集合和最终验证证据。

- [x] **Step 1: 运行最终验证**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
```

Expected: 全量 tests 和 build PASS。不得复用 Task 3 的旧输出替代这次最终验证。

- [x] **Step 2: 审计禁止项和文件范围**

Run:

```powershell
cd D:\AI\Opendesign
Select-String -LiteralPath apps/desktop-host/src/components/assistant-ui/thread.tsx -Pattern 'ActionBarMorePrimitive','MoreHorizontalIcon','onExport=','onClick='
git diff HEAD~3 --name-only
git status --short
```

Expected:

- 第一条命令无输出；
- 业务变更只涉及两个新测试、`thread.tsx` 和三份正式文档；
- graphify 增量输出可以作为图谱同步变化存在，但不得误纳入业务职责；
- 不得包含 `package.json`、`package-lock.json`、Agent Server、Tauri 或 MCP provider 变更；
- 工作树中原有的无关改动不得被 stage、提交或恢复。

- [x] **Step 3: 请求代码审查**

使用 `superpowers:requesting-code-review` 对照设计 spec 和本计划检查：

- 官方 primitive/runtime 职责边界；
- User/Assistant 按钮和 Footer 顺序；
- 自动隐藏、浮动、运行中行为和真实 disabled；
- 分支身份回归是否使用真实 `useStreamRuntime`；
- 是否存在自定义动作状态、branch store、ID 重写或 CSS 计数掩盖；
- 文档是否正确区分 automated、mocked 和真实桌面证据。

执行备注：用户明确要求不使用子智能体，因此未派发 reviewer；已按同一清单进行手动代码审查，并以 focused runtime/DOM tests、全量 Vitest、TypeScript/Vite build 和禁止项检索复核。

- [x] **Step 4: 按审查结果完成最后提交或确认无需修改**

如果审查产生修改，重复 Step 1 与 Step 2，然后使用范围明确的提交：

```powershell
git add apps/desktop-host/src/components/assistant-ui/thread.tsx apps/desktop-host/src/test/useStreamRuntimeBranches.test.tsx apps/desktop-host/src/test/threadMessageActions.test.tsx docs/current-architecture.md docs/architecture/windows-desktop-agent-core-loop.md docs/DEVELOPMENT_TESTING.md
git commit -m "fix: address message action bar review"
```

如果审查无修改，不创建空提交；记录审查通过和最终命令输出即可。
