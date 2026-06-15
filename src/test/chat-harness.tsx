import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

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

const defaultAttachmentCapabilities = {
  default_model: "openai:gpt-5.4-mini",
  models: [
    {
      name: "openai:gpt-5.4-mini",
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
  defaultModel = "openai:gpt-5.4-mini",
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
  const configuredNames = ["openai:gpt-5.4-mini", ...capability.supportedModels];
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
    knowledge_enabled: false,
  },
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
        knowledge_enabled: true,
      });
    }

    if (url.endsWith("/api/admin/knowledge/files/upload") && method === "POST") {
      return jsonResponse({
        summary: { file: 1, directory: 0, url: 0 },
        items: [],
        jobs: [],
      });
    }

    if (url.endsWith("/api/admin/knowledge/files/import-paths") && method === "POST") {
      return jsonResponse({
        summary: { file: 1, directory: 0, url: 0 },
        items: [],
        jobs: [],
      });
    }

    if (url.endsWith("/api/admin/knowledge/directories") && method === "POST") {
      return jsonResponse({
        summary: { file: 1, directory: 1, url: 0 },
        items: [],
        jobs: [],
      });
    }

    if (url.endsWith("/api/admin/knowledge/urls") && method === "POST") {
      return jsonResponse({
        summary: { file: 0, directory: 0, url: 1 },
        items: [],
        jobs: [],
      });
    }

    if (url.endsWith("/api/admin/knowledge/retrieval-test") && method === "POST") {
      return jsonResponse({
        query: "支架",
        hits: [
          {
            chunk_id: "chunk-1",
            content: "柔性光伏支架需要结合索力、位移和边界条件进行复核。",
            citation: "案例2 柔性光伏支架.pdf p.1",
            combined_score: 0.88,
          },
        ],
      });
    }

    if (url.endsWith("/api/admin/knowledge/sources")) {
      return jsonResponse({
        items: [
          {
            id: "file-1",
            source_type: "file",
            display_name: "案例2 柔性光伏支架.pdf",
            uri: "D:\\AI\\知识库合集\\案例2 柔性光伏支架.pdf",
            enabled: true,
            status: "indexed",
            chunk_count: 12,
            size_bytes: 5452595,
            updated_at: "2026-05-27T17:12:00Z",
          },
          {
            id: "directory-1",
            source_type: "directory",
            display_name: "知识库合集",
            uri: "D:\\AI\\知识库合集",
            enabled: true,
            status: "indexed",
            chunk_count: 0,
            updated_at: "2026-05-27T17:34:00Z",
          },
          {
            id: "url-1",
            source_type: "url",
            display_name: "https://example.com/project-note",
            uri: "https://example.com/project-note",
            enabled: true,
            status: "pending",
            chunk_count: 0,
            updated_at: "2026-05-27T17:40:00Z",
          },
        ],
      });
    }

    if (url.endsWith("/api/admin/knowledge/jobs") || url.endsWith("/api/admin/knowledge/logs")) {
      return jsonResponse({
        items: [
          {
            id: "parse-1",
            source_id: "file-1",
            job_type: "parse",
            status: "completed",
            progress: 1,
            started_at: "2026-05-27T17:13:00Z",
            finished_at: "2026-05-27T17:14:00Z",
          },
        ],
      });
    }

    if (url.endsWith("/api/admin/knowledge/config")) {
      return jsonResponse({
        chunk_size: 1000,
        chunk_overlap: 150,
        similarity_threshold: 0.2,
        vector_weight: 0.3,
        top_k: 8,
      });
    }

    throw new Error(`Unexpected request: ${method} ${url}`);
  });

  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
export {
  assembledToolCall,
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


