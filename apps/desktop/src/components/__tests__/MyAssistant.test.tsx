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
  useAgentServerRuntime,
  useThreadListStatus,
} from "@/components/MyAssistant";

const connection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent" as const,
  uiAccessToken: "agent-ui-access-token",
};
const retry = jest.fn(async () => undefined);
const reload = jest.fn(async () => undefined);
const mockReloadMainThread = jest.fn(async () => undefined);
const mockEndTask = jest.fn();
const mockReadEndTask = jest.fn();
let mockRenderApproval = false;
let mockApprovalInterrupts: { id: string; value: unknown }[] = [];
const generateTitle = jest.fn(async () => undefined);
const runtime = {
  threads: {
    subscribe: () => () => {},
    getItemById: () => ({ generateTitle }),
    reload,
    reloadMainThread: mockReloadMainThread,
  },
};
const threadListAdapter = { adapter: "remote-thread-list" };
const setRunConfig = jest.fn();
const mockGetThread = jest.fn();
const mockThreadProps = jest.fn();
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
  }: {
    components?: {
      ComposerFooter?: React.ComponentType;
      ViewportFooterInteraction?: React.ComponentType<React.PropsWithChildren>;
    };
  }) => {
    mockThreadProps({ components });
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

jest.mock("@/components/chat/run-activity-presentation", () => ({
  RootAssistantMessage: () => null,
  RunActivityHost: ({ children }: React.PropsWithChildren) => children,
  useRunActivityDisclosure: () => ({ isOpen: () => false, setOpen: jest.fn() }),
}));
jest.mock("@/components/chat/source-presentation", () => ({
  SourceTextPart: () => null,
  SourceDataUI: () => null,
}));
jest.mock("@/components/chat/workspace-preflight-bar", () => {
  const React = jest.requireActual<typeof import("react")>("react");
  return {
    WorkspacePreflightBar: () => {
      const [open, setOpen] = React.useState(false);
      return (
        <button type="button" onClick={() => setOpen(true)}>
          {open ? "项目卡片已打开" : "选择项目"}
        </button>
      );
    },
  };
});

jest.mock("@/hooks/use-agent-server-lifecycle", () => ({
  useAgentServerLifecycle: () => mockUseAgentServerLifecycle(),
}));

jest.mock("@/components/api-server-provider", () => ({
  useApiServerRuntime: () => mockUseApiServerLifecycle(),
}));

jest.mock("@/hooks/use-workspace-catalog", () => ({
  useWorkspaceCatalog: () => mockUseWorkspaceCatalog(),
}));

jest.mock("@/lib/agent-server/thread-list-adapter", () => ({
  createRemoteThreadListAdapter: (options: unknown) =>
    mockCreateRemoteThreadListAdapter(options),
  hasThreadTitle: (title: unknown) =>
    typeof title === "string" && title.trim().length > 0 && title !== "新对话…",
}));

jest.mock("@assistant-ui/react-langchain", () => ({
  useStreamRuntime: (options: unknown) => mockUseStreamRuntime(options),
  useLangChainStream: () => ({
    threadId: "remote-thread",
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
  makeAssistantDataUI: () => () => null,
  AssistantRuntimeProvider: ({ children }: React.PropsWithChildren) => (
    <div data-testid="official-runtime-provider">{children}</div>
  ),
  useAuiState: (selector: (state: unknown) => unknown) =>
    mockUseAuiState(selector as (state: Record<string, unknown>) => unknown),
  useAui: () => ({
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
    expect(threadComponents.TaskGroup).toBeUndefined();
    expect(mockUseStreamRuntime).toHaveBeenCalledWith({
      apiUrl: connection.agentServerUrl,
      assistantId: connection.assistantId,
      defaultHeaders: {
        Authorization: `Bearer ${connection.uiAccessToken}`,
      },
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
    await waitFor(() =>
      expect(setRunConfig).toHaveBeenLastCalledWith({
        custom: {
          model: "deepseek:deepseek-v4-flash",
          reasoning_effort: "high",
        },
      }),
    );
  });

  it("delegates end read-back to the same public Runtime without replacing its adapters", async () => {
    mockRenderApproval = true;
    mockAuiState = {
      ...newThreadAuiState,
      threadListItem: { id: "local-thread", remoteId: "remote-thread" },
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
    const endButton = await screen.findByRole("button", { name: "结束任务" });
    await act(async () => fireEvent.click(endButton));
    expect(mockReadEndTask).toHaveBeenCalledTimes(1);
    expect(mockReadEndTask).toHaveBeenCalledWith("remote-thread");
    expect(mockEndTask).toHaveBeenCalledWith(
      expect.objectContaining({
        threadId: "remote-thread",
        checkpointId: "cp-runtime",
        interruptIds: ["i-runtime"],
      }),
    );
    expect(mockReloadMainThread).toHaveBeenCalledTimes(1);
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

    fireEvent.click(screen.getByRole("button", { name: "选择项目" }));
    expect(
      screen.getByRole("button", { name: "项目卡片已打开" }),
    ).toBeInTheDocument();

    view.rerender(
      <MyAssistantProvider>
        <MyAssistant />
      </MyAssistantProvider>,
    );

    expect(
      screen.getByRole("button", { name: "项目卡片已打开" }),
    ).toBeInTheDocument();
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
    installState: string;
    synced: boolean;
    enabled: boolean;
  }>,
  phase: "ready",
  agentPhase: "ready",
  refresh: mockSkillRefresh,
};
const mockPluginRefresh = jest.fn(async () => {});
let mockPluginState: import("@/hooks/use-plugin-lifecycle").PluginLifecycleState =
  { phase: "ready", plugins: [] };
const mockGetTools = jest.fn();
jest.mock("@/hooks/use-skill-catalog", () => ({
  useSkillCatalog: () => mockSkills,
}));
jest.mock("@/components/plugins/plugins/plugin-runtime-provider", () => ({
  usePluginRuntime: () => ({
    state: mockPluginState,
    refresh: mockPluginRefresh,
  }),
}));
jest.mock("@/lib/plugins/agent-client", () => ({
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
  const catalog = jest.requireActual("@/lib/plugins/browser-fixture")
    .browserPluginCatalog as import("@/lib/plugins/generated/host-contract.v3").PluginViewV2[];
  const plugin = (generation: number) => ({
    ...catalog[1]!,
    revision: generation,
    enabled: true,
  });
  beforeEach(() => {
    mockSkills = { ...mockSkills, entries: [] };
    mockGetTools.mockReset();
    mockPluginState = { phase: "ready", plugins: [] };
  });
  it("offers only installed synced enabled skills and usable plugin tools", async () => {
    mockSkills.entries = [true, false].map((enabled, i) => ({
      id: `skill-${i}`,
      name: `Skill ${i}`,
      description: "test",
      installState: "installed",
      synced: true,
      enabled,
    }));
    mockSkills.entries.push(
      {
        ...mockSkills.entries[0]!,
        id: "uninstalled",
        installState: "available",
      },
      { ...mockSkills.entries[0]!, id: "unsynced", synced: false },
    );
    mockPluginState = { phase: "ready", plugins: [plugin(1)] };
    mockGetTools.mockResolvedValue({
      tools: [],
    });
    const { result, rerender } = renderHook(() =>
      useComposerReferenceItems(connection),
    );
    await waitFor(() => expect(result.current.pluginsLoading).toBe(false));
    expect(result.current.skillItems?.map((item) => item.id)).toEqual([
      "skill-0",
    ]);
    expect(result.current.pluginItems).toEqual([]);
    const calls = mockGetTools.mock.calls.length;
    rerender();
    expect(mockGetTools).toHaveBeenCalledTimes(calls);
  });
  it("discards late old-generation tools immediately on replacement", async () => {
    let resolveOld!: (value: unknown) => void;
    mockGetTools
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            resolveOld = resolve;
          }),
      )
      .mockResolvedValue({ tools: [] });
    mockPluginState = { phase: "ready", plugins: [plugin(1)] };
    const { result, rerender } = renderHook(() =>
      useComposerReferenceItems(connection),
    );
    await waitFor(() => expect(mockGetTools).toHaveBeenCalledTimes(1));
    mockPluginState = { phase: "ready", plugins: [plugin(2)] };
    rerender();
    expect(result.current.pluginItems).toEqual([]);
    await waitFor(() => expect(result.current.pluginsLoading).toBe(false));
    await act(async () =>
      resolveOld({
        tools: [{ name: "inspect", semanticFingerprint: "fingerprint" }],
      }),
    );
    expect(result.current.pluginItems).toEqual([]);
  });
  it("one failed plugin does not remove another usable plugin", async () => {
    mockPluginState = {
      phase: "ready",
      plugins: [
        plugin(1),
        {
          ...catalog[0]!,
          enabled: true,
        },
      ],
    };
    mockGetTools
      .mockResolvedValueOnce({
        tools: [{ name: "inspect", semanticFingerprint: "fingerprint" }],
      })
      .mockRejectedValueOnce(new Error("unavailable"));
    const { result } = renderHook(() => useComposerReferenceItems(connection));
    await waitFor(() => expect(result.current.pluginsLoading).toBe(false));
    expect(result.current.pluginItems?.map((item) => item.id)).toEqual([
      "rhino",
    ]);
    expect(result.current.pluginsError).toContain("部分插件目录暂不可用");
  });
});
