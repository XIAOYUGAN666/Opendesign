import type {
  LangChainMessage,
  LangGraphSendMessageConfig,
  LangGraphStreamCallback,
} from "@assistant-ui/react-langgraph";
import type { Checkpoint, Client, Config, StreamMode } from "@langchain/langgraph-sdk";
import { getApprovalModeSnapshot } from "./approvalMode";

const DEFAULT_STREAM_MODE = ["messages", "updates", "custom"] as const;
const DEFAULT_ON_DISCONNECT = "cancel";

type LangGraphStreamClient = {
  runs: Pick<Client["runs"], "stream">;
};

type BuildPayloadConfig = LangGraphSendMessageConfig & {
  abortSignal: AbortSignal;
};

type LangGraphRunPayload = {
  input: { messages: LangChainMessage[] } | null;
  streamMode: StreamMode | StreamMode[];
  signal: AbortSignal;
  onDisconnect: typeof DEFAULT_ON_DISCONNECT;
  command?: LangGraphSendMessageConfig["command"];
  checkpoint?: Omit<Checkpoint, "thread_id">;
  config?: Config;
  context?: unknown;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function extractContext(runConfig: unknown) {
  if (!isRecord(runConfig) || !isRecord(runConfig.custom)) return undefined;
  return runConfig.custom.context;
}

function stripContextFromConfig(runConfig: unknown): Config | undefined {
  if (!isRecord(runConfig)) return undefined;

  const nextConfig: Config = {};
  if (
    Array.isArray(runConfig.tags) &&
    runConfig.tags.every((tag) => typeof tag === "string")
  ) {
    nextConfig.tags = runConfig.tags;
  }
  if (typeof runConfig.recursion_limit === "number") {
    nextConfig.recursion_limit = runConfig.recursion_limit;
  }
  if (isRecord(runConfig.configurable)) {
    nextConfig.configurable = runConfig.configurable;
  }

  return Object.keys(nextConfig).length > 0 ? nextConfig : undefined;
}

export function buildLangGraphRunPayload(
  messages: LangChainMessage[],
  config: BuildPayloadConfig,
  options: {
    streamMode?: StreamMode | StreamMode[];
    onDisconnect?: typeof DEFAULT_ON_DISCONNECT;
  } = {},
): LangGraphRunPayload {
  const extractedContext = extractContext(config.runConfig);
  const context = {
    ...(isRecord(extractedContext) ? extractedContext : {}),
    approvalModeSnapshot: getApprovalModeSnapshot(),
  };
  const runConfig = stripContextFromConfig(config.runConfig);

  return {
    input: messages.length > 0 ? { messages } : null,
    streamMode: options.streamMode ?? [...DEFAULT_STREAM_MODE],
    signal: config.abortSignal,
    onDisconnect: options.onDisconnect ?? DEFAULT_ON_DISCONNECT,
    ...(config.command !== undefined ? { command: config.command } : {}),
    ...(config.checkpointId !== undefined
      ? {
          checkpoint: {
            checkpoint_id: config.checkpointId,
            checkpoint_map: null,
            checkpoint_ns: "",
          },
        }
      : {}),
    ...(runConfig !== undefined ? { config: runConfig } : {}),
    context,
  };
}

export function createAgentLangGraphStream({
  assistantId,
  client,
  streamMode,
}: {
  assistantId: string;
  client: LangGraphStreamClient;
  streamMode?: StreamMode | StreamMode[];
}): LangGraphStreamCallback<LangChainMessage> {
  return async (messages, config) => {
    const { externalId } = await config.initialize();
    if (!externalId) {
      throw new Error("Thread has not been initialized.");
    }

    return client.runs.stream(
      externalId,
      assistantId,
      buildLangGraphRunPayload(messages, config, { streamMode }),
    );
  };
}
