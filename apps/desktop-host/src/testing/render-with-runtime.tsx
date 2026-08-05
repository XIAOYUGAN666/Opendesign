import {
  AssistantRuntimeProvider,
  InMemoryThreadListAdapter,
  type ChatModelAdapter,
  type RemoteThreadListAdapter,
  type ThreadMessageLike,
  useLocalRuntime,
  useRemoteThreadListRuntime,
} from "@assistant-ui/react";
import { render } from "@testing-library/react";
import {
  createContext,
  type PropsWithChildren,
  useContext,
  useMemo,
} from "react";

type RemoteThreadMetadata = Awaited<
  ReturnType<RemoteThreadListAdapter["fetch"]>
>;

export type TestThread = RemoteThreadMetadata;

export type TestRuntimeOptions = {
  readonly initialMessages?: readonly ThreadMessageLike[];
  readonly threads?: readonly RemoteThreadMetadata[];
};

type TestRuntimeSettings = {
  readonly initialMessages: readonly ThreadMessageLike[];
  readonly model: ChatModelAdapter;
};

const TestRuntimeSettingsContext = createContext<
  TestRuntimeSettings | undefined
>(undefined);

function useTestThreadRuntime() {
  const settings = useContext(TestRuntimeSettingsContext);

  if (!settings) {
    throw new Error("Test runtime settings are unavailable.");
  }

  return useLocalRuntime(settings.model, {
    initialMessages: settings.initialMessages,
  });
}

function TestRuntimeContent({
  children,
  threads,
}: PropsWithChildren<Pick<TestRuntimeOptions, "threads">>) {
  const threadListAdapter = useMemo(() => {
    const adapter = new InMemoryThreadListAdapter();

    adapter.list = async () => ({ threads: [...(threads ?? [])] });
    adapter.fetch = async (threadId) => {
      const thread = threads?.find(
        (candidate) => candidate.remoteId === threadId,
      );

      if (!thread) {
        throw new Error(`Test thread ${threadId} was not found.`);
      }

      return thread;
    };

    return adapter;
  }, [threads]);
  const runtime = useRemoteThreadListRuntime({
    adapter: threadListAdapter,
    runtimeHook: useTestThreadRuntime,
  });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      {children}
    </AssistantRuntimeProvider>
  );
}

export function TestRuntimeProvider({
  children,
  initialMessages = [],
  threads,
}: PropsWithChildren<TestRuntimeOptions>) {
  const model = useMemo<ChatModelAdapter>(
    () => ({
      async *run() {},
    }),
    [],
  );
  const settings = useMemo(
    () => ({ initialMessages, model }),
    [initialMessages, model],
  );

  return (
    <TestRuntimeSettingsContext.Provider value={settings}>
      <TestRuntimeContent threads={threads}>{children}</TestRuntimeContent>
    </TestRuntimeSettingsContext.Provider>
  );
}

export function TestSingleThreadRuntimeProvider({
  children,
  initialMessages = [],
}: PropsWithChildren<Pick<TestRuntimeOptions, "initialMessages">>) {
  const model = useMemo<ChatModelAdapter>(
    () => ({
      async *run() {},
    }),
    [],
  );
  const runtime = useLocalRuntime(model, { initialMessages });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      {children}
    </AssistantRuntimeProvider>
  );
}

export function renderWithRuntime(
  ui: React.ReactElement,
  options: TestRuntimeOptions = {},
) {
  return render(<TestRuntimeProvider {...options}>{ui}</TestRuntimeProvider>);
}
