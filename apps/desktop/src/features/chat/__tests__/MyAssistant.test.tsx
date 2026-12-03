import { useEffect } from "react";
import {
  act,
  fireEvent,
  render,
  renderHook,
  screen,
  waitFor,
} from "@testing-library/react";

import {
  useComposerReferenceItems,
  MyAssistant,
  MyAssistantProvider,
  useThreadListStatus,
  ThreadLoadingRuntime,
  useAgentWebAccess,
  useAgentModelSelection,
  cancelActiveAgentRun,
} from "@/features/chat/MyAssistant";
import { useAgentServerRuntime } from "@/lib/backend/lifecycle/agent-runtime";
import { ThreadLoadBoundary } from "@/features/chat/components/thread-load-view";
import { useThreadLoading } from "@/features/chat/components/thread-loading-context";
import { getAgentServerFetch } from "@/lib/backend/transport/http-transport";
import type { AssistantRuntime } from "@assistant-ui/react";
import { STREAM_CONTROLLER } from "@langchain/react";
jest.mock(
  "@/components/assistant-ui/elements/tool-ui/web-read-tool-ui",
  () => ({ WebReadToolUI: () => null }),
);
import { hasSuccessfulThreadRefetch } from "@/features/chat/hooks/use-thread-refetch";

const connection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent" as const,
  uiAccessToken: "agent-ui-access-token",
};

describe("authoritative cancellation after approval resume", () => {
  const threadId = "00000000-0000-4000-8000-000000000001";
  const runId = "00000000-0000-4000-8000-000000000002";
  const row = {
    thread_id: threadId,
    run_id: runId,
    status: "running" as const,
    assistant_id: "agent",
    created_at: "2026-11-07T00:00:00Z",
    updated_at: "2026-11-07T00:00:00Z",
    metadata: {},
    multitask_strategy: "enqueue" as const,
  };
  it("cancels the running server Run rather than a stale local pre-interrupt ID", async () => {
    const list = jest.fn().mockResolvedValue([row]);
    const cancel = jest.fn().mockResolvedValue(undefined);
    const signal = new AbortController().signal;
    await cancelActiveAgentRun({ list, cancel }, threadId, signal);
    expect(list).toHaveBeenCalledWith(threadId, {
      status: "running",
      limit: 2,
      signal,
    });
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(cancel).toHaveBeenCalledWith(threadId, runId, true, "interrupt", {
      signal,
    });
  });
  it("can cancel one queued run before it begins", async () => {
    const list = jest
      .fn()
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([{ ...row, status: "pending" }]);
    const cancel = jest.fn().mockResolvedValue(undefined);
    await cancelActiveAgentRun(
      { list, cancel },
      threadId,
      new AbortController().signal,
    );
    expect(cancel).toHaveBeenCalledTimes(1);
  });
  it("does not send a cancellation after the caller leaves the thread", async () => {
    const abort = new AbortController();
    const list = jest.fn(async () => {
      abort.abort();
      return [row];
    });
    const cancel = jest.fn();
    await expect(
      cancelActiveAgentRun({ list, cancel }, threadId, abort.signal),
    ).rejects.toBeDefined();
    expect(cancel).not.toHaveBeenCalled();
  });
  it("keeps server rejection visible to the caller", async () => {
    const list = jest.fn().mockResolvedValue([row]);
    const cancel = jest.fn().mockRejectedValue(new Error("not confirmed"));
    await expect(
      cancelActiveAgentRun(
        { list, cancel },
        threadId,
        new AbortController().signal,
      ),
    ).rejects.toThrow("not confirmed");
  });
  it.each([
    [row, row],
    [{ ...row, thread_id: runId }],
    [{ ...row, run_id: "not-a-run" }],
    [{ ...row, status: "success" }],
  ])(
    "never cancels an ambiguous or mismatched server response %j",
    async (...rows) => {
      const list = jest.fn().mockResolvedValue(rows);
      const cancel = jest.fn();
      await expect(
        cancelActiveAgentRun(
          { list, cancel },
          threadId,
          new AbortController().signal,
        ),
      ).rejects.toThrow();
      expect(cancel).not.toHaveBeenCalled();
    },
  );
});
const retry = jest.fn(async () => undefined);
const reload = jest.fn(async () => undefined);
const mockReloadMainThread = jest.fn(async () => undefined);
const mockEndTask = jest.fn();
const mockReadEndTask = jest.fn();
let mockRenderApproval = false;
let mockHydration: Promise<void> | undefined;
let mockStreamController: unknown;
let mockStreamThreadId: string | undefined = "remote-thread";
const mockSwitch = jest.fn(async (id: string) => {
  void id;
});
let mockApprovalInterrupts: { id: string; value: unknown }[] = [];
const generateTitle = jest.fn(async () => undefined);
const runtime = {
  threads: {
    getState: () => ({
      threadIds: [],
      archivedThreadIds: [],
      mainThreadId: "new-thread",
    }),
    subscribe: () => () => {},
    getItemById: (id: string) => ({
      generateTitle,
      getState: () => ({ id, title: id, remoteId: id }),
    }),
    reload,
    reloadMainThread: mockReloadMainThread,
  },
  thread: {
    getState: () => ({ isRunning: false, messages: [] }),
    composer: { getState: () => ({ text: "", attachments: [], queue: [] }) },
  },
};
const threadListAdapter = { adapter: "remote-thread-list" };
const setRunConfig = jest.fn();
const mockGetThread = jest.fn();
const mockThreadProps = jest.fn();
const mockRunDisclosure = { isOpen: () => false, setOpen: jest.fn() };
const mockStreamClient = { threads: { get: mockGetThread } };
let mockAuiState: Record<string, unknown>;
const mockUseAuiState = jest.fn(
  (selector: (state: Record<string, unknown>) => unknown) =>
    selector({ composer: { isEmpty: true }, ...mockAuiState }),
);
const mockUseAgentServerLifecycle = jest.fn(() => ({
  state: { phase: "ready" as const, connection },
  retry,
}));
const apiConnection = {
  apiServerUrl: "http://127.0.0.1:8124",
  publicAccessToken: "d".repeat(64),
};
const mockUseApiServerLifecycle = jest.fn(() => ({
  state: { phase: "ready" as const, connection: apiConnection },
  retry: jest.fn(async () => undefined),
}));
const emptyWorkspaceCatalog = {
  status: "ready" as const,
  workspaces: [],
  activeWorkspaces: [],
  listedWorkspaces: [],
  archivedWorkspaces: [],
  byId: new Map(),
  error: undefined,
  reload: jest.fn(async () => undefined),
};
const mockUseWorkspaceCatalog = jest.fn(() => emptyWorkspaceCatalog);
const mockUseStreamRuntime = jest.fn((options?: unknown) => {
  void options;
  return runtime;
});
const mockCreateRemoteThreadListAdapter = jest.fn((options?: unknown) => {
  void options;
  return threadListAdapter;
});

jest.mock("@/components/assistant-ui/elements/thread.aui", () => ({
  Thread: ({
    components,
    ...options
  }: {
    components?: {
      ComposerFooter?: React.ComponentType;
      ViewportFooterInteraction?: React.ComponentType<React.PropsWithChildren>;
    };
  }) => {
    mockThreadProps({ components, ...options });
    const ComposerFooter = components?.ComposerFooter;
    const Interaction = components?.ViewportFooterInteraction;
    return (
      <>
        <div>Official Thread</div>
        {mockRenderApproval && Interaction ? (
          <Interaction>
            <textarea aria-label="seam composer" />
          </Interaction>
        ) : null}
        {ComposerFooter ? <ComposerFooter /> : null}
      </>
    );
  },
}));

jest.mock("@/features/chat/components/run-activity-presentation", () => ({
  ChatTranscript: (props: unknown) => {
    const { Thread } = jest.requireMock(
      "@/components/assistant-ui/elements/thread.aui",
    );
    return <Thread {...(props as object)} />;
  },
  RootAssistantMessage: () => null,
  RunActivityFactsProvider: ({ children }: React.PropsWithChildren) => children,
  RunActivityHost: ({ children }: React.PropsWithChildren) => children,
  useRunActivityDisclosure: () => mockRunDisclosure,
}));

jest.mock("@/lib/backend/lifecycle/use-agent-server-lifecycle", () => ({
  useAgentServerLifecycle: () => mockUseAgentServerLifecycle(),
}));

jest.mock("@/lib/backend/lifecycle/api-server-provider", () => ({
  useApiServerRuntime: () => mockUseApiServerLifecycle(),
}));

jest.mock("@/features/workspaces/hooks/use-workspace-catalog", () => ({
  useWorkspaceCatalog: () => mockUseWorkspaceCatalog(),
}));

jest.mock("@/features/chat/threads/thread-list-adapter", () => ({
  createRemoteThreadListAdapter: (options: unknown) =>
    mockCreateRemoteThreadListAdapter(options),
  hasThreadTitle: (title: unknown) =>
    typeof title === "string" && title.trim().length > 0 && title !== "新对话…",
}));

jest.mock("@assistant-ui/react-langchain", () => ({
  useStreamRuntime: (options: unknown) => mockUseStreamRuntime(options),
  useLangChainState: (_key: string, fallback: unknown) => fallback,
  useLangChainStream: () => ({
    [STREAM_CONTROLLER]: mockStreamController,
    threadId: mockStreamThreadId,
    hydrationPromise: mockHydration,
    client: {
      ...mockStreamClient,
      threads: {
        ...mockStreamClient.threads,
        getState: async () => ({
          checkpoint: { checkpoint_id: "cp-runtime" },
          tasks: [{ interrupts: mockApprovalInterrupts }],
        }),
      },
    },
  }),
  useLangChainInterrupts: () => mockApprovalInterrupts,
  useLangChainError: () => undefined,
  useLangChainRespond: () => jest.fn(),
  useLangChainRespondAll: () => jest.fn(),
}));

jest.mock("@assistant-ui/react", () => ({
  defineToolkit: jest.requireActual("@assistant-ui/react").defineToolkit,
  AuiConfig: jest.requireActual("@assistant-ui/react").AuiConfig,
  Tools: jest.requireActual("@assistant-ui/react").Tools,
  makeAssistantDataUI: () => () => null,
  AssistantRuntimeProvider: ({ children }: React.PropsWithChildren) => (
    <div data-testid="official-runtime-provider">{children}</div>
  ),
  useAuiState: (selector: (state: unknown) => unknown) =>
    mockUseAuiState(selector as (state: Record<string, unknown>) => unknown),
  useAui: () => ({
    threads: () => ({
      switchToThread: mockSwitch,
      switchToNewThread: async () => undefined,
    }),
    thread: { composer: () => ({ setRunConfig }) },
  }),
}));

function RuntimeConsumer() {
  const lifecycle = useAgentServerRuntime();
  const list = useThreadListStatus();

  return (
    <div>
      <span>{lifecycle.state.phase}</span>
      <span>{list.status}</span>
    </div>
  );
}

const webAccessRenders: boolean[] = [];
function ComposerOptionsConsumer() {
  const webAccess = useAgentWebAccess();
  const { setSelection } = useAgentModelSelection();
  webAccessRenders.push(webAccess.enabled);
  return (
    <>
      <output aria-label="联网意图">{String(webAccess.enabled)}</output>
      <button onClick={() => webAccess.setEnabled(true)}>启用联网</button>
      <button onClick={() => webAccess.setEnabled(false)}>关闭联网</button>
      <button
        onClick={() =>
          setSelection({
            model: "openai:gpt-6-luna",
            reasoningEffort: "medium",
          })
        }
      >
        切换模型
      </button>
    </>
  );
}

describe("MyAssistant", () => {
  const newThreadAuiState = {
    thread: { isEmpty: true, isLoading: false, messages: [] },
    threads: {
      hasMore: false,
      isLoading: false,
      isLoadingMore: false,
      mainThreadId: "new-thread",
      threadItems: [
        {
          id: "new-thread",
          isRunning: false,
          remoteId: undefined,
          status: "new",
          title: undefined,
        },
      ],
    },
  };

  beforeEach(() => {
    mockHydration = Promise.resolve();
    mockStreamController = undefined;
    mockStreamThreadId = "remote-thread";
    mockRenderApproval = false;
    mockApprovalInterrupts = [];
    mockReloadMainThread.mockClear();
    mockReadEndTask.mockClear();
    mockReadEndTask.mockImplementation(async (threadId) => ({
      threadId,
      result: null,
      continuation: null,
    }));
    mockEndTask.mockImplementation(async (request) => ({
      ...request,
      status: "ended",
    }));
    retry.mockClear();
    reload.mockClear();
    mockUseAgentServerLifecycle.mockClear();
    mockUseApiServerLifecycle.mockClear();
    mockUseWorkspaceCatalog.mockClear();
    mockUseStreamRuntime.mockClear();
    mockCreateRemoteThreadListAdapter.mockClear();
    mockUseAuiState.mockClear();
    generateTitle.mockClear();
    setRunConfig.mockClear();
    mockAuiState = newThreadAuiState;
    mockGetThread.mockResolvedValue({
      metadata: {},
    });
  });

  it("owns the single official runtime and initializes Flash/High for a new thread", async () => {
    render(
      <MyAssistantProvider>
        <RuntimeConsumer />
        <MyAssistant />
      </MyAssistantProvider>,
    );

    expect(screen.getByTestId("official-runtime-provider")).toBeInTheDocument();
    expect(screen.getByText("Official Thread")).toBeInTheDocument();
    expect(screen.getByText("ready")).toBeInTheDocument();
    expect(screen.getByText("idle")).toBeInTheDocument();
    expect(mockUseStreamRuntime).toHaveBeenCalledTimes(1);
    const threadComponents = mockThreadProps.mock.calls.at(-1)![0].components;
    expect(threadComponents.AssistantMessage).toBeDefined();
    expect(threadComponents.TranscriptFooter).toBeDefined();
    expect(threadComponents.TranscriptFooterProps).toEqual({
      disclosure: mockRunDisclosure,
    });
    expect(threadComponents.ViewportFooterInteractionProps).toBeUndefined();
    expect(threadComponents.TaskGroup).toBeUndefined();
    expect(mockUseStreamRuntime).toHaveBeenCalledWith({
      apiUrl: connection.agentServerUrl,
      assistantId: connection.assistantId,
      defaultHeaders: {
        Authorization: `Bearer ${connection.uiAccessToken}`,
      },
      client: expect.any(Object),
      fetch: expect.any(Function),
      unstable_threadListAdapter: threadListAdapter,
      adapters: {
        attachments: expect.objectContaining({
          accept: "*",
          add: expect.any(Function),
          send: expect.any(Function),
          remove: expect.any(Function),
        }),
      },
    });
    expect(mockThreadProps.mock.calls.at(-1)![0]).toMatchObject({
      modelSelection: {
        selection: {
          model: "deepseek:deepseek-flash",
          reasoningEffort: "high",
        },
      },
      webAccess: { enabled: false, setEnabled: expect.any(Function) },
    });
    // Configuration is assembled once by each actual Composer scope; the
    // real SDK main/edit submission contract is covered in composer-web-access.
    expect(setRunConfig).not.toHaveBeenCalled();
  });

  it("shares the web switch across existing and new threads until the app restarts", () => {
    const view = render(
      <MyAssistantProvider>
        <ComposerOptionsConsumer />
      </MyAssistantProvider>,
    );
    expect(screen.getByLabelText("联网意图")).toHaveTextContent("false");
    fireEvent.click(screen.getByText("启用联网"));
    fireEvent.click(screen.getByText("切换模型"));
    expect(screen.getByLabelText("联网意图")).toHaveTextContent("true");
    mockAuiState = {
      ...newThreadAuiState,
      threads: {
        ...newThreadAuiState.threads,
        threadItems: [
          { ...newThreadAuiState.threads.threadItems[0], remoteId: "remote-a" },
        ],
      },
    };
    view.rerender(
      <MyAssistantProvider>
        <ComposerOptionsConsumer />
      </MyAssistantProvider>,
    );
    expect(screen.getByLabelText("联网意图")).toHaveTextContent("true");
    for (const id of ["thread-b", "new-thread"]) {
      webAccessRenders.length = 0;
      mockAuiState = {
        ...newThreadAuiState,
        threads: {
          ...newThreadAuiState.threads,
          mainThreadId: id,
          threadItems: [{ ...newThreadAuiState.threads.threadItems[0], id }],
        },
      };
      view.rerender(
        <MyAssistantProvider>
          <ComposerOptionsConsumer />
        </MyAssistantProvider>,
      );
      expect(webAccessRenders.length).toBeGreaterThan(0);
      expect(webAccessRenders.every((enabled) => enabled)).toBe(true);
      expect(screen.getByLabelText("联网意图")).toHaveTextContent("true");
    }
    fireEvent.click(screen.getByText("关闭联网"));
    mockAuiState = {
      ...newThreadAuiState,
      threads: {
        ...newThreadAuiState.threads,
        mainThreadId: "thread-b",
        threadItems: [
          { ...newThreadAuiState.threads.threadItems[0], id: "thread-b" },
        ],
      },
    };
    view.rerender(
      <MyAssistantProvider>
        <ComposerOptionsConsumer />
      </MyAssistantProvider>,
    );
    expect(screen.getByLabelText("联网意图")).toHaveTextContent("false");
    fireEvent.click(screen.getByText("启用联网"));
    view.unmount();
    render(
      <MyAssistantProvider>
        <ComposerOptionsConsumer />
      </MyAssistantProvider>,
    );
    expect(screen.getByLabelText("联网意图")).toHaveTextContent("false");
    expect(JSON.stringify(localStorage)).not.toContain("web_access");
  });

  it("keeps approval on the same public Runtime with no extra termination control", async () => {
    mockRenderApproval = true;
    mockAuiState = {
      ...newThreadAuiState,
      threadListItem: { id: "local-thread", remoteId: "remote-thread" },
      threads: {
        ...newThreadAuiState.threads,
        mainThreadId: "local-thread",
        threadItems: [
          {
            id: "local-thread",
            remoteId: "remote-thread",
            status: "regular",
            title: "历史对话",
          },
        ],
      },
    };
    mockApprovalInterrupts = [
      {
        id: "i-runtime",
        value: {
          actionRequests: [
            {
              name: "execute",
              args: {
                tool_call_id: "call-runtime",
                action_hash: "a".repeat(64),
                display: { title: "Runtime action", summary: "summary" },
                reason: "confirm",
                allowed_options: ["deny", "once"],
              },
            },
          ],
          reviewConfigs: [
            { action_name: "execute", allowedDecisions: ["approve", "reject"] },
          ],
        },
      },
    ];
    render(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );
    const adapter = mockUseStreamRuntime.mock.calls[0]![0];
    await screen.findByText("Runtime action");
    expect(
      screen.queryByRole("button", { name: "结束任务" }),
    ).not.toBeInTheDocument();
    expect(mockReadEndTask).toHaveBeenCalledTimes(1);
    expect(mockReadEndTask).toHaveBeenCalledWith(
      "remote-thread",
      expect.any(AbortSignal),
    );
    expect(mockEndTask).not.toHaveBeenCalled();
    expect(mockReloadMainThread).not.toHaveBeenCalled();
    expect(
      mockUseStreamRuntime.mock.calls.every(([options]) => options === adapter),
    ).toBe(true);
    expect(
      screen.queryByRole("textbox", { name: "seam composer" }),
    ).not.toBeInTheDocument();
  });

  it("uses the selected native Thread without a second metadata lookup", async () => {
    mockAuiState = {
      ...newThreadAuiState,
      thread: { ...newThreadAuiState.thread, isEmpty: false },
      threads: {
        ...newThreadAuiState.threads,
        mainThreadId: "current",
        threadItems: [
          {
            id: "current",
            remoteId: "current",
            status: "regular",
            title: "当前对话",
          },
        ],
      },
    };
    render(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );
    await act(async () => {});
    expect(screen.getByText("Official Thread")).toBeInTheDocument();
    expect(mockGetThread).not.toHaveBeenCalled();
  });

  it("keeps the workspace picker mounted across background status refreshes", () => {
    const view = render(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );
    fireEvent.click(screen.getByRole("combobox", { name: "选择项目" }));
    expect(screen.getByRole("combobox", { name: "选择项目" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    view.rerender(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );
    expect(screen.getByRole("combobox", { name: "选择项目" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });

  it("keeps LangGraph client headers stable across ready-runtime rerenders", () => {
    const view = render(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );
    const firstHeaders = (
      mockUseStreamRuntime.mock.calls.at(-1)?.[0] as {
        defaultHeaders: Record<string, string>;
      }
    ).defaultHeaders;

    view.rerender(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );

    const rerenderedHeaders = (
      mockUseStreamRuntime.mock.calls.at(-1)?.[0] as {
        defaultHeaders: Record<string, string>;
      }
    ).defaultHeaders;
    expect(rerenderedHeaders).toBe(firstHeaders);
  });

  it("keeps transcript component configuration stable when composer catalog changes", () => {
    const view = render(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );
    const firstComponents = mockThreadProps.mock.calls.at(-1)![0].components;
    mockSkills = { ...mockSkills, entries: [...mockSkills.entries] };
    view.rerender(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );
    expect(mockThreadProps.mock.calls.at(-1)![0].components).toBe(
      firstComponents,
    );
  });

  it("uses the official title operation to backfill a loaded untitled thread", async () => {
    mockAuiState = {
      thread: { isEmpty: false, isLoading: false },
      threads: {
        hasMore: false,
        isLoading: false,
        isLoadingMore: false,
        mainThreadId: "existing-thread",
        threadItems: [
          {
            id: "existing-thread",
            isRunning: false,
            remoteId: "remote-existing-thread",
            status: "regular",
            title: undefined,
          },
        ],
      },
    };

    render(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );

    await waitFor(() => expect(generateTitle).toHaveBeenCalledTimes(1));
  });

  it("does not retry a failed backfill until the thread is opened again", async () => {
    generateTitle.mockRejectedValueOnce(new Error("temporary failure"));
    mockAuiState = {
      thread: { isEmpty: false, isLoading: false },
      threads: {
        hasMore: false,
        isLoading: false,
        isLoadingMore: false,
        mainThreadId: "existing-thread",
        threadItems: [
          {
            id: "existing-thread",
            isRunning: false,
            remoteId: "remote-existing-thread",
            status: "regular",
            title: undefined,
          },
        ],
      },
    };
    const view = render(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );

    await waitFor(() => expect(generateTitle).toHaveBeenCalledTimes(1));
    view.rerender(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );
    expect(generateTitle).toHaveBeenCalledTimes(1);

    mockAuiState = newThreadAuiState;
    mockGetThread.mockResolvedValue({
      metadata: {},
    });
    view.rerender(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );
    mockAuiState = {
      ...mockAuiState,
      thread: { isEmpty: false, isLoading: false },
      threads: {
        ...(mockAuiState.threads as Record<string, unknown>),
        mainThreadId: "existing-thread",
        threadItems: [
          {
            id: "existing-thread",
            isRunning: false,
            remoteId: "remote-existing-thread",
            status: "regular",
            title: undefined,
          },
        ],
      },
    };
    view.rerender(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );

    await waitFor(() => expect(generateTitle).toHaveBeenCalledTimes(2));
  });
});

const mockSkillRefresh = jest.fn(async () => {});
let mockSkills = {
  entries: [] as Array<{
    id: string;
    name: string;
    description: string;
    synced: boolean;
    enabled: boolean;
  }>,
  phase: "ready",
  agentPhase: "ready",
  refresh: mockSkillRefresh,
};
const mockPluginRefresh = jest.fn(async () => {});
let mockPluginState: import("@/features/plugins/hooks/use-plugin-lifecycle").PluginLifecycleState =
  { phase: "ready", plugins: [] };
const mockGetTools = jest.fn();
jest.mock("@/features/plugins/hooks/use-package-skill-references", () => ({
  usePackageSkillReferences: () => mockSkills,
}));
jest.mock(
  "@/features/plugins/components/plugins/plugin-runtime-provider",
  () => ({
    usePluginRuntime: () => ({
      state: mockPluginState,
      refresh: mockPluginRefresh,
    }),
  }),
);
jest.mock("@/features/plugins/agent-client", () => ({
  createPluginSessionClient: () => ({
    subscribeMcp: jest.fn(async () => undefined),
  }),
  createPluginAgentClient: () => ({
    tools: mockGetTools,
    endTask: mockEndTask,
    readEndTask: mockReadEndTask,
    preferences: async () => ({
      tools: [
        {
          nativeToolName: "inspect",
          semanticFingerprint: "fingerprint",
          permission: "ask",
        },
      ],
    }),
  }),
}));

describe("composer catalog projection", () => {
  const catalog = jest.requireActual("@/features/plugins/browser-fixture")
    .browserPluginCatalog as import("@/features/plugins/view-types").PluginViewV3[];
  const plugin = (generation: number) => ({
    ...catalog[1]!,
    revision: generation,
    installationState: "installed" as const,
    enabled: true,
  });
  beforeEach(() => {
    mockSkills = { ...mockSkills, entries: [] };
    mockGetTools.mockReset();
    mockPluginState = { phase: "ready", plugins: [] };
  });
  it("offers enabled installed plugins without discovering tools in the picker", () => {
    mockSkills.entries = [true, false].map((enabled, i) => ({
      id: `skill-${i}`,
      name: `Skill ${i}`,
      description: "test",
      synced: true,
      enabled,
    }));
    mockPluginState = {
      phase: "ready",
      plugins: [plugin(1), { ...catalog[0]!, enabled: true }],
    };
    const { result, rerender } = renderHook(() =>
      useComposerReferenceItems(connection),
    );
    expect(result.current.skillItems?.map((item) => item.id)).toEqual([
      "skill-0",
    ]);
    expect(result.current.pluginItems?.map((item) => item.id)).toEqual([
      "rhino",
    ]);
    mockPluginState = {
      phase: "ready",
      plugins: [{ ...plugin(2), enabled: false }],
    };
    rerender();
    expect(result.current.pluginItems).toEqual([]);
    expect(mockGetTools).not.toHaveBeenCalled();
  });
});

function LoadProbe() {
  const loading = useThreadLoading()!;
  const { attempt, reportApproval, state } = loading;
  const id = (mockAuiState.threads as { mainThreadId: string }).mainThreadId;
  // Models the mounted approval owner after its checkpoint read completes.
  useEffect(() => reportApproval(id, "ready"), [attempt, id, reportApproval]);
  return (
    <>
      <div data-testid="load-phase">
        {state.phase}:{state.targetId}
      </div>
      <button onClick={() => void loading.selectThread("C")}>open C</button>
      <ThreadLoadBoundary>
        <div>complete history</div>
      </ThreadLoadBoundary>
    </>
  );
}

describe("unified thread loading integration", () => {
  const selectionKey = `chat-thread-selection:${connection.agentServerUrl}:${connection.assistantId}`;
  async function readState(id: string) {
    const response = await getAgentServerFetch(connection)(
      `${connection.agentServerUrl}/threads/${id}/state`,
    );
    await response.json();
  }
  afterEach(() => {
    sessionStorage.removeItem(selectionKey);
    jest.restoreAllMocks();
  });

  function active(id = "A") {
    mockStreamThreadId = id;
    mockAuiState = {
      composer: { isEmpty: true },
      thread: { isLoading: false, isEmpty: true, messages: [] },
      threadListItem: { id, remoteId: id },
      threads: {
        mainThreadId: id,
        threadItems: [{ id, remoteId: id, title: id, status: "regular" }],
      },
    };
  }
  const taskRuntime = {
    endTask: mockEndTask,
    readEndTask: mockReadEndTask,
    refresh: mockReloadMainThread,
  };
  function fixture() {
    return (
      <ThreadLoadingRuntime
        runtime={runtime as unknown as AssistantRuntime}
        connection={connection}
        taskRuntime={taskRuntime}
      >
        <LoadProbe />
      </ThreadLoadingRuntime>
    );
  }
  beforeEach(() => {
    active();
    jest
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response("{}", { status: 200 }));
    mockStreamController = undefined;
    mockSwitch.mockReset().mockResolvedValue(undefined);
    mockHydration = Promise.resolve();
    mockReadEndTask.mockReset().mockImplementation(async (threadId) => ({
      threadId,
      result: null,
      continuation: null,
    }));
    mockReloadMainThread.mockReset().mockResolvedValue(undefined);
    mockEndTask.mockClear();
  });
  it("restores the last loaded conversation when the runtime is recreated", async () => {
    const id = "00000000-0000-4000-8000-000000000019";
    active(id);
    const view = render(fixture());
    await waitFor(() => expect(sessionStorage.getItem(selectionKey)).toBe(id));
    view.unmount();

    mockStreamThreadId = undefined;
    mockAuiState = {
      thread: { isLoading: false, isEmpty: true, messages: [] },
      threads: { mainThreadId: "draft", threadItems: [] },
    };
    const restored = render(fixture());
    expect(mockSwitch).toHaveBeenCalledWith(id, { unarchive: false });
    active(id);
    restored.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent(`ready:${id}`),
    );
  });
  it("clears a remembered conversation when the runtime replaces it with a draft", async () => {
    const id = "00000000-0000-4000-8000-000000000019";
    active(id);
    const view = render(fixture());
    await waitFor(() => expect(sessionStorage.getItem(selectionKey)).toBe(id));

    mockStreamThreadId = undefined;
    mockAuiState = {
      thread: { isLoading: false, isEmpty: true, messages: [] },
      threads: { mainThreadId: "draft", threadItems: [] },
    };
    view.rerender(fixture());
    expect(sessionStorage.getItem(selectionKey)).toBeNull();
  });
  it("keeps a repaired cached controller ready after A-B-A without rereading history", async () => {
    const originalError = new Error("initial read aborted");
    const rejected = Promise.reject(originalError);
    void rejected.catch(() => undefined);
    const snapshot = {
      threadId: "A",
      isThreadLoading: false,
      error: originalError,
    };
    const hydrate = jest.fn().mockImplementation(() => readState("A"));
    const controller = {
      hydrate,
      hydrationPromise: rejected,
      rootStore: { getSnapshot: () => snapshot, subscribe: () => () => {} },
    };
    mockHydration = rejected;
    mockStreamController = controller;
    const view = render(fixture());
    expect(await screen.findByRole("alert")).toHaveTextContent("对话加载失败");
    fireEvent.click(screen.getByRole("button", { name: "重新加载" }));
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:A"),
    );
    expect(hydrate).toHaveBeenCalledTimes(1);
    active("C");
    mockStreamController = undefined;
    mockHydration = Promise.resolve();
    view.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:C"),
    );
    active("A");
    mockStreamController = controller;
    mockHydration = rejected;
    view.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:A"),
    );
    expect(hydrate).toHaveBeenCalledTimes(1);
    expect(mockEndTask).not.toHaveBeenCalled();
    // A later real hydration error invalidates the successful refresh receipt.
    active("C");
    mockStreamController = undefined;
    mockHydration = Promise.resolve();
    view.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:C"),
    );
    snapshot.error = new Error("new actual read failure");
    active("A");
    mockStreamController = controller;
    mockHydration = rejected;
    view.rerender(fixture());
    expect(await screen.findByRole("alert")).toHaveTextContent("对话加载失败");
    expect(hydrate).toHaveBeenCalledTimes(1);
  });
  it("does not expose a historical thread before its initial hydration promise becomes available", async () => {
    mockHydration = undefined;
    const view = render(fixture());
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByTestId("load-phase")).toHaveTextContent("loading:A");
    expect(screen.getByText("complete history")).not.toBeVisible();
    mockHydration = Promise.resolve();
    view.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:A"),
    );
  });
  it("does not turn a repair state 404 into a successful receipt on the next cached revisit", async () => {
    const originalError = new Error("initial cancelled hydration");
    const rejected = Promise.reject(originalError);
    void rejected.catch(() => undefined);
    const snapshot = {
      threadId: "A",
      isThreadLoading: false,
      error: originalError,
    };
    // Mirrors SDK hydrate(): the 404 itself does not change rootStore.error.
    const hydrate = jest.fn().mockImplementation(async () => {
      await readState("A").catch(() => undefined);
    });
    const controller = {
      hydrate,
      hydrationPromise: rejected,
      rootStore: { getSnapshot: () => snapshot, subscribe: () => () => {} },
    };
    mockHydration = rejected;
    mockStreamController = controller;
    const view = render(fixture());
    expect(await screen.findByRole("alert")).toHaveTextContent("对话加载失败");
    jest
      .mocked(globalThis.fetch)
      .mockResolvedValue(new Response("{}", { status: 404 }));
    fireEvent.click(screen.getByRole("button", { name: "重新加载" }));
    await waitFor(() => expect(hydrate).toHaveBeenCalledTimes(1));
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByTestId("load-phase")).toHaveTextContent("failed:A");
    active("C");
    mockStreamController = undefined;
    mockHydration = Promise.resolve();
    view.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:C"),
    );
    active("A");
    mockStreamController = controller;
    mockHydration = rejected;
    view.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("failed:A"),
    );
    expect(
      hasSuccessfulThreadRefetch({ [STREAM_CONTROLLER]: controller } as never),
    ).toBe(false);
    expect(hydrate).toHaveBeenCalledTimes(1);
  });
  it("waits for the selected controller before repairing a cancelled cold load, then revisits without another GET", async () => {
    let rejectA!: (error: Error) => void;
    const initialA = new Promise<void>((_, reject) => {
      rejectA = reject;
    });
    void initialA.catch(() => undefined);
    const snapshotA = {
      threadId: "A",
      isThreadLoading: true,
      error: undefined as unknown,
    };
    const hydrateA = jest.fn().mockImplementation(async () => {
      await readState("A");
      snapshotA.isThreadLoading = false;
    });
    const controllerA = {
      hydrate: hydrateA,
      hydrationPromise: initialA,
      rootStore: { getSnapshot: () => snapshotA, subscribe: () => () => {} },
    };
    mockHydration = initialA;
    mockStreamController = controllerA;
    const view = render(fixture());
    fireEvent.click(screen.getByRole("button", { name: "open C" }));
    active("C");
    mockStreamController = undefined;
    mockHydration = Promise.resolve();
    view.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:C"),
    );
    await act(async () => {
      snapshotA.error = new Error("cancelled first read");
      snapshotA.isThreadLoading = false;
      rejectA(snapshotA.error as Error);
    });
    const hydrateC = jest.fn();
    const snapshotC = {
      threadId: "C",
      isThreadLoading: false,
      error: undefined,
    };
    active("A");
    mockStreamThreadId = "C";
    mockStreamController = {
      hydrate: hydrateC,
      hydrationPromise: Promise.resolve(),
      rootStore: { getSnapshot: () => snapshotC, subscribe: () => () => {} },
    };
    view.rerender(fixture());
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByTestId("load-phase")).toHaveTextContent("loading:A");
    expect(hydrateC).not.toHaveBeenCalled();
    mockStreamThreadId = "A";
    mockHydration = initialA;
    mockStreamController = controllerA;
    view.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:A"),
    );
    expect(hydrateA).toHaveBeenCalledTimes(1);
    active("C");
    mockStreamController = undefined;
    mockHydration = Promise.resolve();
    view.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:C"),
    );
    active("A");
    mockStreamController = controllerA;
    mockHydration = initialA;
    view.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:A"),
    );
    expect(hydrateA).toHaveBeenCalledTimes(1);
  });
  it("keeps reads mounted but hides content until BOTH parallel reads finish, including a valid empty thread", async () => {
    let finishHistory!: () => void;
    let finishTask!: (value: unknown) => void;
    mockHydration = new Promise<void>((resolve) => {
      finishHistory = resolve;
    });
    mockReadEndTask.mockImplementation(
      () =>
        new Promise((resolve) => {
          finishTask = resolve;
        }),
    );
    render(fixture());
    await waitFor(() => expect(mockReadEndTask).toHaveBeenCalledTimes(1));
    const transcript = screen.getByText("complete history");
    expect(transcript).not.toBeVisible();
    expect(transcript.parentElement).toHaveStyle({ visibility: "hidden" });
    expect(transcript.parentElement).not.toHaveAttribute("hidden");
    expect(transcript.parentElement).toHaveAttribute("inert");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    const status = await screen.findByRole("status", { name: "正在加载对话" });
    expect(status.textContent).toBe("");
    expect(status.querySelector('[data-slot="skeleton"]')).toBeInTheDocument();
    await act(async () => finishHistory());
    expect(screen.getByText("complete history")).not.toBeVisible();
    await act(async () =>
      finishTask({ threadId: "A", result: null, continuation: null }),
    );
    await waitFor(() =>
      expect(screen.getByText("complete history")).toBeVisible(),
    );
    expect(screen.getByText("complete history")).toBe(transcript);
    expect(transcript.parentElement).not.toHaveAttribute("inert");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
  it("shows one failure page and retries only reads", async () => {
    mockReadEndTask.mockRejectedValueOnce(new Error("private server details"));
    render(fixture());
    expect(await screen.findByRole("alert")).toHaveTextContent("对话加载失败");
    expect(
      screen.queryByText("private server details"),
    ).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "重新加载" }));
    await waitFor(() =>
      expect(screen.getByText("complete history")).toBeVisible(),
    );
    expect(mockReadEndTask).toHaveBeenCalledTimes(2);
    expect(mockEndTask).not.toHaveBeenCalled();
    expect(mockReloadMainThread).not.toHaveBeenCalled();
  });
  it("retries a failed navigation to its original target instead of the old main thread", async () => {
    mockSwitch.mockRejectedValueOnce(new Error("unavailable"));
    const view = render(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:A"),
    );
    fireEvent.click(screen.getByRole("button", { name: "open C" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("对话加载失败");
    fireEvent.click(screen.getByRole("button", { name: "重新加载" }));
    await waitFor(() => expect(mockSwitch).toHaveBeenCalledTimes(2));
    expect(mockSwitch.mock.calls.map(([id]) => id)).toEqual(["C", "C"]);
    active("C");
    view.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:C"),
    );
    expect(mockEndTask).not.toHaveBeenCalled();
  });
  it("catches a target state 404 even before the official switch commits the target as main", async () => {
    render(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:A"),
    );
    const browser = jest
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response("missing", { status: 404 }));
    try {
      fireEvent.click(screen.getByRole("button", { name: "open C" }));
      await act(async () => {
        await getAgentServerFetch(connection)(
          `${connection.agentServerUrl}/threads/C/state`,
        ).catch(() => undefined);
      });
      expect(screen.getByTestId("load-phase")).toHaveTextContent("failed:C");
      expect(screen.getByRole("alert")).toHaveTextContent("对话加载失败");
    } finally {
      browser.mockRestore();
    }
  });
  it("retains the requested target when navigation times out before main selection changes", async () => {
    jest.useFakeTimers();
    try {
      mockSwitch.mockImplementationOnce(() => new Promise(() => {}));
      render(fixture());
      await act(async () => {
        await Promise.resolve();
      });
      fireEvent.click(screen.getByRole("button", { name: "open C" }));
      await act(async () => jest.advanceTimersByTime(10_000));
      expect(screen.getByRole("alert")).toHaveTextContent("对话加载失败");
      fireEvent.click(screen.getByRole("button", { name: "重新加载" }));
      expect(mockSwitch.mock.calls.map(([id]) => id)).toEqual(["C", "C"]);
      expect(mockEndTask).not.toHaveBeenCalled();
    } finally {
      jest.useRealTimers();
    }
  });
  it("fails after the single ten second deadline while leaving task execution untouched", async () => {
    jest.useFakeTimers();
    try {
      mockHydration = new Promise(() => {});
      render(fixture());
      await act(async () => {
        await Promise.resolve();
      });
      await act(async () => jest.advanceTimersByTime(10_000));
      expect(screen.getByRole("alert")).toHaveTextContent("对话加载失败");
      expect(mockEndTask).not.toHaveBeenCalled();
    } finally {
      jest.useRealTimers();
    }
  });
  it("discards old hydration and recovery completions after selecting a new target", async () => {
    let finishA!: () => void;
    mockHydration = new Promise<void>((resolve) => {
      finishA = resolve;
    });
    const view = render(fixture());
    fireEvent.click(screen.getByRole("button", { name: "open C" }));
    expect(screen.getByTestId("load-phase")).toHaveTextContent("loading:C");
    await act(async () => finishA());
    expect(screen.getByTestId("load-phase")).toHaveTextContent("loading:C");
    active("C");
    mockHydration = Promise.resolve();
    view.rerender(fixture());
    await waitFor(() =>
      expect(screen.getByTestId("load-phase")).toHaveTextContent("ready:C"),
    );
    expect(mockEndTask).not.toHaveBeenCalled();
  });
});
