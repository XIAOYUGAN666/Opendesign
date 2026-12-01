import {
  assertWorkspaceId,
  parseWorkspaceList,
  parseWorkspaceSummary,
  type WorkspaceSummary,
} from "./workspace-contract";
import { parseApiServerConnection } from "@/lib/backend/lifecycle/api-server-contract";

export type WorkspacesClientErrorCategory =
  | "apiUnavailable"
  | "requestTimeout"
  | "unauthorized"
  | "forbidden"
  | "workspaceNotFound"
  | "workspaceArchived"
  | "workspaceUnavailable"
  | "validationRejected"
  | "contractViolation";

export class WorkspacesClientError extends Error {
  readonly category: WorkspacesClientErrorCategory;
  readonly retryable: boolean;
  readonly existingWorkspaceId?: string;

  constructor(
    category: WorkspacesClientErrorCategory,
    retryable = category === "apiUnavailable" || category === "requestTimeout",
    existingWorkspaceId?: string,
  ) {
    super("Workspace service request failed");
    this.name = "WorkspacesClientError";
    this.category = category;
    this.retryable = retryable;
    this.existingWorkspaceId = existingWorkspaceId;
  }
}

export type WorkspacesClientOptions = {
  readonly apiServerUrl: string;
  readonly publicAccessToken: string;
  readonly fetchImpl?: typeof fetch;
  readonly timeoutMs?: number;
};

type CreateManagedWorkspaceRequest = { readonly name: string };
type CreateLinkedWorkspaceRequest = {
  readonly folderIntentId: string;
};

const MAX_RESPONSE_BYTES = 1024 * 1024;

function categoryForStatus(status: number): WorkspacesClientErrorCategory {
  switch (status) {
    case 401:
      return "unauthorized";
    case 403:
      return "forbidden";
    case 404:
      return "workspaceNotFound";
    case 409:
      return "validationRejected";
    case 422:
      return "validationRejected";
    case 408:
    case 429:
    case 500:
    case 502:
    case 503:
    case 504:
      return "apiUnavailable";
    default:
      return "contractViolation";
  }
}

function isAbortError(error: unknown) {
  return error instanceof DOMException && error.name === "AbortError";
}

function existingWorkspaceIdFromErrorPayload(
  value: unknown,
): string | undefined {
  if (!value || typeof value !== "object" || Array.isArray(value))
    return undefined;
  const details = (value as { details?: unknown }).details;
  if (!details || typeof details !== "object" || Array.isArray(details)) {
    return undefined;
  }
  const existingWorkspaceId = (details as { existingWorkspaceId?: unknown })
    .existingWorkspaceId;
  try {
    return typeof existingWorkspaceId === "string"
      ? assertWorkspaceId(existingWorkspaceId)
      : undefined;
  } catch {
    return undefined;
  }
}

export class WorkspacesClient {
  private readonly apiServerUrl: string;
  private readonly publicAccessToken: string;
  private readonly fetchImpl: typeof fetch;
  private readonly timeoutMs: number;

  constructor(options: WorkspacesClientOptions) {
    const connection = parseApiServerConnection({
      apiServerUrl: options.apiServerUrl,
      publicAccessToken: options.publicAccessToken,
    });
    this.apiServerUrl = connection.apiServerUrl;
    this.publicAccessToken = connection.publicAccessToken;
    this.fetchImpl = options.fetchImpl ?? globalThis.fetch.bind(globalThis);
    this.timeoutMs = options.timeoutMs ?? 5_000;
  }

  async listWorkspaces(
    options: { includeArchived?: boolean; includeUnlisted?: boolean } = {},
  ) {
    const includeArchived = options.includeArchived === true;
    const params = new URLSearchParams();
    if (includeArchived) params.set("includeArchived", "true");
    if (options.includeUnlisted) params.set("includeUnlisted", "true");
    const query = params.size ? `?${params}` : "";
    return this.request(`/api/v1/workspaces${query}`, {
      method: "GET",
      parse: parseWorkspaceList,
    });
  }

  async createManagedWorkspace(
    request: CreateManagedWorkspaceRequest,
  ): Promise<WorkspaceSummary> {
    return this.request("/api/v1/workspaces", {
      method: "POST",
      body: { kind: "managed", name: request.name },
      parse: parseWorkspaceSummary,
    });
  }

  async createLinkedWorkspace(
    request: CreateLinkedWorkspaceRequest,
  ): Promise<WorkspaceSummary> {
    return this.request("/api/v1/workspaces", {
      method: "POST",
      body: {
        kind: "linked",
        workspaceIntentId: request.folderIntentId,
      },
      parse: parseWorkspaceSummary,
    });
  }

  async renameWorkspace(
    workspaceId: string,
    name: string,
  ): Promise<WorkspaceSummary> {
    return this.request(
      `/api/v1/workspaces/${assertWorkspaceId(workspaceId)}`,
      {
        method: "PATCH",
        body: { name },
        parse: parseWorkspaceSummary,
      },
    );
  }

  async archiveWorkspace(workspaceId: string): Promise<WorkspaceSummary> {
    return this.request(
      `/api/v1/workspaces/${assertWorkspaceId(workspaceId)}`,
      {
        method: "PATCH",
        body: { archive: true },
        parse: parseWorkspaceSummary,
      },
    );
  }

  async setWorkspaceListed(
    workspaceId: string,
    isListed: boolean,
  ): Promise<WorkspaceSummary> {
    return this.request(
      `/api/v1/workspaces/${assertWorkspaceId(workspaceId)}`,
      {
        method: "PATCH",
        body: { isListed },
        parse: parseWorkspaceSummary,
      },
    );
  }

  async relinkWorkspace(
    workspaceId: string,
    folderIntentId: string,
  ): Promise<WorkspaceSummary> {
    return this.request(
      `/api/v1/workspaces/${assertWorkspaceId(workspaceId)}/relink`,
      {
        method: "POST",
        body: { workspaceIntentId: folderIntentId },
        parse: parseWorkspaceSummary,
      },
    );
  }

  private async request<T>(
    path: string,
    options: {
      readonly method: "GET" | "POST" | "PATCH";
      readonly body?: unknown;
      readonly parse: (value: unknown) => T;
    },
  ): Promise<T> {
    const controller = new AbortController();
    let timedOut = false;
    const timeout = globalThis.setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, this.timeoutMs);

    try {
      const response = await this.fetchImpl(`${this.apiServerUrl}${path}`, {
        method: options.method,
        headers: {
          Accept: "application/json",
          Authorization: `Bearer ${this.publicAccessToken}`,
          ...(options.body === undefined
            ? {}
            : { "Content-Type": "application/json" }),
        },
        ...(options.body === undefined
          ? {}
          : { body: JSON.stringify(options.body) }),
        signal: controller.signal,
      });

      if (!response.ok) {
        let errorPayload: unknown;
        try {
          errorPayload = await response.json();
        } catch {
          errorPayload = undefined;
        }
        const category = categoryForStatus(response.status);
        throw new WorkspacesClientError(
          category,
          category === "apiUnavailable" || category === "requestTimeout",
          existingWorkspaceIdFromErrorPayload(errorPayload),
        );
      }
      if (
        response.headers.get("content-length") !== null &&
        Number(response.headers.get("content-length")) > MAX_RESPONSE_BYTES
      ) {
        throw new WorkspacesClientError("contractViolation", false);
      }
      let payload: unknown;
      try {
        payload = await response.json();
      } catch {
        throw new WorkspacesClientError("contractViolation", false);
      }
      try {
        return options.parse(payload);
      } catch {
        throw new WorkspacesClientError("contractViolation", false);
      }
    } catch (error) {
      if (error instanceof WorkspacesClientError) throw error;
      if (timedOut || isAbortError(error)) {
        throw new WorkspacesClientError("requestTimeout");
      }
      throw new WorkspacesClientError("apiUnavailable");
    } finally {
      globalThis.clearTimeout(timeout);
    }
  }
}
