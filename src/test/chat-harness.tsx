import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

import type {
  ModelCatalogResponse,
  ModelSelection,
  SelectedModel,
} from "../features/chat/components/model-selector/modelSelectorTypes";

type MockToolCall = {
  name: string;
  callId: string;
  namespace: string[];
  input: unknown;
  output: Promise<unknown>;
  status: Promise<"running" | "finished" | "error">;
  error: Promise<string | undefined>;
};

type MockInterrupt = {
  id?: string;
  namespace?: string[];
  value?: {
    kind?: string;
    tool_name?: string;
    risk_level?: string;
    args?: Record<string, unknown>;
    message?: string;
    allowed_decisions?: string[];
  };
};

type MockStreamValues = {
  messages: unknown[];
  todos?: Array<{ content: string; status: string }>;
  agent_todos?: Array<{ content: string; status: string }>;
  mcp_snapshot?: {
    enabled_mcp_servers?: string[];
    enabled_tool_groups?: string[];
  };
  model_selection?: ModelSelection;
  selected_model?: SelectedModel;
  model_trace?: unknown[];
  agent_tasks?: Array<{
    id: string;
    subject: string;
    description?: string;
    status: string;
    owner?: string | null;
    blocked_by?: string[];
    created_at?: string;
    updated_at?: string;
  }>;
  background_tasks?: unknown[];
  team_members?: unknown[];
  team_messages?: unknown[];
  team_protocols?: unknown[];
};

Object.defineProperty(HTMLElement.prototype, "scrollTo", {
  configurable: true,
  value: vi.fn(),
});

function defaultStreamValues(): MockStreamValues {
  return {
    messages: [],
    model_selection: { mode: "auto" },
    model_trace: [],
  };
}

const streamMocks = vi.hoisted(() => {
  const threadsSearch = vi.fn().mockResolvedValue([]);
  const threadsCreate = vi.fn().mockResolvedValue({ thread_id: "thread-a" });
  const threadsDelete = vi.fn().mockResolvedValue(undefined);
  const cancel = vi.fn();
  const respond = vi.fn();
  const submit = vi.fn();
  const stop = vi.fn();
  return {
    respond,
    submit,
    threadsSearch,
    threadsCreate,
    threadsDelete,
    cancel,
    stop,
    stream: {
      messages: [],
      toolCalls: [] as MockToolCall[],
      interrupts: [] as MockInterrupt[],
      interrupt: undefined as MockInterrupt | undefined,
      subagents: new Map<string, { id: string; name: string; status: string }>(),
      values: defaultStreamValues(),
      isLoading: false,
      error: null,
      threadId: "thread-a",
      client: {
        threads: { search: threadsSearch, create: threadsCreate, delete: threadsDelete },
        runs: { cancel },
      },
      respond,
      submit,
      stop,
    },
    useStreamOptions: undefined as unknown,
  };
});

const submitMock = streamMocks.submit;
const respondMock = streamMocks.respond;

vi.mock("@langchain/react", () => ({
  useStream: (options?: unknown) => {
    streamMocks.useStreamOptions = options;
    return streamMocks.stream;
  },
}));

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  streamMocks.stream.toolCalls = [];
  streamMocks.stream.interrupt = undefined;
  streamMocks.stream.interrupts = [];
  streamMocks.stream.subagents = new Map();
  streamMocks.stream.messages = [];
  streamMocks.stream.values = defaultStreamValues();
  streamMocks.stream.isLoading = false;
  streamMocks.stream.error = null;
  streamMocks.stream.threadId = "thread-a";
  streamMocks.useStreamOptions = undefined;
  submitMock.mockClear();
  respondMock.mockClear();
  streamMocks.threadsSearch.mockClear();
  streamMocks.threadsSearch.mockResolvedValue([]);
  streamMocks.threadsCreate.mockClear();
  streamMocks.threadsCreate.mockResolvedValue({ thread_id: "thread-a" });
  streamMocks.threadsDelete.mockClear();
  streamMocks.threadsDelete.mockResolvedValue(undefined);
  streamMocks.cancel.mockClear();
  streamMocks.stop.mockClear();
  attachmentCapabilitiesResponse = defaultAttachmentCapabilities;
  vi.unstubAllGlobals();
});

function jsonResponse(body: unknown) {
  return {
    ok: true,
    status: 200,
    json: async () => body,
  } as Response;
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

function assembledToolCall(options: {
  name: string;
  callId: string;
  input: unknown;
  output?: unknown;
  status?: "running" | "finished" | "error";
  error?: string;
}): MockToolCall {
  return {
    name: options.name,
    callId: options.callId,
    namespace: [],
    input: options.input,
    output: Promise.resolve(options.output),
    status: Promise.resolve(options.status ?? "finished"),
    error: Promise.resolve(options.error),
  };
}

const readyKnowledgeStatus = {
  status: "ready",
  enabled_source_count: 1,
  indexed_source_count: 1,
  chunk_count: 12,
  last_indexed_at: "2026-05-28T08:30:00Z",
  latest_job: { id: "rebuild-0", status: "completed", progress: 1 },
  error: null,
};

const defaultModelCatalog: ModelCatalogResponse = {
  defaultSelection: { mode: "auto" },
  providers: [
    {
      id: "openai",
      displayName: "OpenAI",
      models: [
        {
          id: "openai:gpt-5.5",
          provider: "openai",
          model: "gpt-5.5",
          displayName: "GPT-5.5",
          tags: ["默认", "推理"],
          defaultFor: ["auto-complex"],
        },
      ],
    },
    {
      id: "deepseek",
      displayName: "DeepSeek",
      models: [
        {
          id: "deepseek:deepseek-v4-pro",
          provider: "deepseek",
          model: "deepseek-v4-pro",
          displayName: "DeepSeek V4 Pro",
          tags: ["推理", "编码"],
          defaultFor: ["auto-complex"],
        },
      ],
    },
  ],
};

const defaultAttachmentCapabilities = {
  default_model: "mock:assistant",
  models: [
    {
      name: "mock:assistant",
      image: true,
      pdf: true,
      text: true,
      max_file_bytes: 20 * 1024 * 1024,
      max_pdf_pages: 20,
      max_text_chars: 80_000,
      native_pdf: false,
    },
  ],
};

let attachmentCapabilitiesResponse: unknown = defaultAttachmentCapabilities;

type MockAttachmentCapabilityModel = {
  name: string;
  image: boolean;
  pdf: boolean;
  text: boolean;
};

function mockAttachmentCapabilityModels(
  models: MockAttachmentCapabilityModel[],
  defaultModel = "mock:assistant",
) {
  attachmentCapabilitiesResponse = {
    default_model: defaultModel,
    models: models.map((model) => ({
      ...model,
      max_file_bytes: 20 * 1024 * 1024,
      max_pdf_pages: 20,
      max_text_chars: 80_000,
      native_pdf: false,
    })),
  };
}

function mockAttachmentCapabilities(capability: {
  supports: { image: boolean; pdf: boolean; text: boolean };
  supportedModels: string[];
}) {
  const configuredNames = ["mock:assistant", ...capability.supportedModels];
  mockAttachmentCapabilityModels(
    configuredNames.map((name, index) => ({
      name,
      image: index === 0 ? capability.supports.image : true,
      pdf: index === 0 ? capability.supports.pdf : true,
      text: index === 0 ? capability.supports.text : true,
    })),
  );
}

function mockAdminFetch(
  knowledgeStatus: Record<string, unknown> | Record<string, unknown>[] = readyKnowledgeStatus,
  threadCapabilities = {
    web_search_enabled: false,
    dlubal_knowledge_enabled: false,
  },
  modelCatalog = defaultModelCatalog,
) {
  const knowledgeStatusQueue = Array.isArray(knowledgeStatus) ? [...knowledgeStatus] : [knowledgeStatus];
  let knowledgeStatusIndex = 0;
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";

    if (url.endsWith("/api/admin/knowledge/status") && method === "GET") {
      const nextStatus =
        knowledgeStatusQueue[Math.min(knowledgeStatusIndex, knowledgeStatusQueue.length - 1)];
      knowledgeStatusIndex += 1;
      return jsonResponse(nextStatus);
    }

    if (url.endsWith("/api/models") && method === "GET") {
      return jsonResponse(modelCatalog);
    }

    if (url.endsWith("/api/models/attachment-capabilities") && method === "GET") {
      return jsonResponse(attachmentCapabilitiesResponse);
    }

    if (/\/api\/threads\/[^/]+\/capabilities$/.test(url) && method === "GET") {
      return jsonResponse({
        thread_id: decodeURIComponent(url.match(/\/api\/threads\/([^/]+)\/capabilities$/)?.[1] ?? "thread-a"),
        ...threadCapabilities,
      });
    }

    if (/\/api\/threads\/[^/]+\/capabilities$/.test(url) && method === "PUT") {
      return jsonResponse({
        thread_id: decodeURIComponent(url.match(/\/api\/threads\/([^/]+)\/capabilities$/)?.[1] ?? "thread-a"),
        web_search_enabled: false,
        dlubal_knowledge_enabled: true,
      });
    }

    if (/\/api\/threads\/[^/]+\/model-selection$/.test(url) && method === "POST") {
      return jsonResponse({
        thread_id: decodeURIComponent(url.match(/\/api\/threads\/([^/]+)\/model-selection$/)?.[1] ?? "thread-a"),
        model_selection: JSON.parse(String(init?.body ?? '{"mode":"auto"}')),
      });
    }

    if (url.endsWith("/api/admin/knowledge/sources/scan") && method === "POST") {
      return jsonResponse({
        root: "D:\\AI\\Dlubal\\知识库合集",
        summary: { pdf: 1, url: 1 },
        items: [
          {
            id: "pdf-1",
            type: "pdf",
            title: "RFEM6用户手册",
            category: "软件使用手册",
            path_or_url: "D:\\AI\\Dlubal\\知识库合集\\RFEM6用户手册.pdf",
            enabled: true,
            status: "discovered",
          },
        ],
      });
    }

    if (url.endsWith("/api/admin/knowledge/sources/import") && method === "POST") {
      return jsonResponse({
        summary: { pdf: 1, url: 1 },
        items: [
          {
            id: "provided-pdf-1",
            type: "pdf",
            title: "用户提供-RFEM案例",
            category: "项目资料",
            path_or_url: "D:\\projects\\用户提供-RFEM案例.pdf",
            enabled: true,
            status: "provided",
          },
          {
            id: "provided-url-1",
            type: "url",
            title: "docs.dlubal.com/project-note",
            category: "项目资料",
            path_or_url: "https://docs.dlubal.com/project-note",
            enabled: true,
            status: "provided",
          },
        ],
      });
    }

    if (url.endsWith("/api/admin/knowledge/index/rebuild") && method === "POST") {
      return jsonResponse({
        job: {
          id: "rebuild-1",
          mode: "rebuild",
          status: "queued",
          progress: 0,
          started_at: "2026-05-27T00:00:00Z",
        },
      });
    }

    if (url.endsWith("/api/admin/knowledge/sources")) {
      return jsonResponse({
        items: [
          {
            id: "pdf-1",
            type: "pdf",
            title: "RFEM6用户手册",
            category: "软件使用手册",
            path_or_url: "D:\\AI\\Dlubal\\知识库合集\\RFEM6用户手册.pdf",
            enabled: true,
            status: "discovered",
          },
          {
            id: "url-1",
            type: "url",
            title: "Dlubal公众号文章 #1",
            category: "公众号文章等网页链接",
            path_or_url: "https://mp.weixin.qq.com/s/example-a",
            enabled: true,
            status: "registered",
          },
        ],
      });
    }

    if (url.endsWith("/api/admin/knowledge/index-jobs")) {
      return jsonResponse({
        items: [
          {
            id: "rebuild-0",
            mode: "rebuild",
            status: "completed",
            progress: 1,
            started_at: "2026-05-26T12:00:00Z",
            finished_at: "2026-05-26T12:03:00Z",
          },
        ],
      });
    }

    throw new Error(`Unexpected request: ${method} ${url}`);
  });

  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
export {
  assembledToolCall,
  defaultModelCatalog,
  deferred,
  jsonResponse,
  mockAttachmentCapabilityModels,
  mockAttachmentCapabilities,
  mockAdminFetch,
  readyKnowledgeStatus,
  respondMock,
  streamMocks,
  submitMock,
};


