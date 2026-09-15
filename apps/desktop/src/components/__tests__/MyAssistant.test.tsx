import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import {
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
const generateTitle = jest.fn(async () => undefined);
const runtime = {
  threads: {
    getItemById: () => ({ generateTitle }),
    reload,
  },
};
const threadListAdapter = { adapter: "remote-thread-list" };
const setRunConfig = jest.fn();
let mockAuiState: Record<string, unknown>;
const mockUseAuiState = jest.fn(
  (selector: (state: Record<string, unknown>) => unknown) =>
    selector(mockAuiState),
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
const emptyProjectCatalog = {
  status: "ready" as const,
  projects: [],
  activeProjects: [],
  archivedProjects: [],
  byId: new Map(),
  error: undefined,
  reload: jest.fn(async () => undefined),
};
const mockUseProjectCatalog = jest.fn(() => emptyProjectCatalog);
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
    components?: { ComposerFooter?: React.ComponentType };
  }) => {
    const ComposerFooter = components?.ComposerFooter;
    return (
      <>
        <div>Official Thread</div>
        {ComposerFooter ? <ComposerFooter /> : null}
      </>
    );
  },
}));

jest.mock("@/components/chat/tool-call-presentation", () => ({
  ProjectToolCallPresentation: () => null,
}));

jest.mock("@/components/chat/turn-activity-presentation", () => ({
  ProjectAssistantMessage: () => null,
}));

jest.mock("@/components/chat/project-preflight-bar", () => {
  const React = jest.requireActual<typeof import("react")>("react");
  return {
    ProjectPreflightBar: () => {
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

jest.mock("@/hooks/use-project-catalog", () => ({
  useProjectCatalog: () => mockUseProjectCatalog(),
}));

jest.mock("@/lib/agent-server/thread-list-adapter", () => ({
  createRemoteThreadListAdapter: (options: unknown) =>
    mockCreateRemoteThreadListAdapter(options),
  hasThreadTitle: (title: unknown) =>
    typeof title === "string" && title.trim().length > 0 && title !== "新对话…",
}));

jest.mock("@assistant-ui/react-langchain", () => ({
  useStreamRuntime: (options: unknown) => mockUseStreamRuntime(options),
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
    thread: { isEmpty: true, isLoading: false },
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
    retry.mockClear();
    reload.mockClear();
    mockUseAgentServerLifecycle.mockClear();
    mockUseApiServerLifecycle.mockClear();
    mockUseProjectCatalog.mockClear();
    mockUseStreamRuntime.mockClear();
    mockCreateRemoteThreadListAdapter.mockClear();
    mockUseAuiState.mockClear();
    generateTitle.mockClear();
    setRunConfig.mockClear();
    mockAuiState = newThreadAuiState;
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
    expect(mockUseStreamRuntime).toHaveBeenCalledWith({
      apiUrl: connection.agentServerUrl,
      assistantId: connection.assistantId,
      defaultHeaders: {
        Authorization: `Bearer ${connection.uiAccessToken}`,
      },
      unstable_threadListAdapter: threadListAdapter,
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

  it("keeps the project picker mounted across background status refreshes", () => {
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
