import {
  assertProjectId,
  parseProjectList,
  parseProjectSummary,
  type ProjectSummary,
} from "./project-contract";
import { parseApiServerConnection } from "./api-server-contract";

export type ProjectsClientErrorCategory =
  | "apiUnavailable"
  | "requestTimeout"
  | "unauthorized"
  | "forbidden"
  | "projectNotFound"
  | "projectArchived"
  | "projectUnavailable"
  | "validationRejected"
  | "contractViolation";

export class ProjectsClientError extends Error {
  readonly category: ProjectsClientErrorCategory;
  readonly retryable: boolean;
  readonly existingProjectId?: string;

  constructor(
    category: ProjectsClientErrorCategory,
    retryable = category === "apiUnavailable" || category === "requestTimeout",
    existingProjectId?: string,
  ) {
    super("Project service request failed");
    this.name = "ProjectsClientError";
    this.category = category;
    this.retryable = retryable;
    this.existingProjectId = existingProjectId;
  }
}

export type ProjectsClientOptions = {
  readonly apiServerUrl: string;
  readonly publicAccessToken: string;
  readonly fetchImpl?: typeof fetch;
  readonly timeoutMs?: number;
};

type CreateManagedProjectRequest = { readonly name: string };
type CreateLinkedProjectRequest = {
  readonly name: string;
  readonly folderIntentId: string;
};

const MAX_RESPONSE_BYTES = 1024 * 1024;

function categoryForStatus(status: number): ProjectsClientErrorCategory {
  switch (status) {
    case 401:
      return "unauthorized";
    case 403:
      return "forbidden";
    case 404:
      return "projectNotFound";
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

function existingProjectIdFromErrorPayload(value: unknown): string | undefined {
  if (!value || typeof value !== "object" || Array.isArray(value))
    return undefined;
  const details = (value as { details?: unknown }).details;
  if (!details || typeof details !== "object" || Array.isArray(details)) {
    return undefined;
  }
  const existingProjectId = (details as { existingProjectId?: unknown })
    .existingProjectId;
  try {
    return typeof existingProjectId === "string"
      ? assertProjectId(existingProjectId)
      : undefined;
  } catch {
    return undefined;
  }
}

export class ProjectsClient {
  private readonly apiServerUrl: string;
  private readonly publicAccessToken: string;
  private readonly fetchImpl: typeof fetch;
  private readonly timeoutMs: number;

  constructor(options: ProjectsClientOptions) {
    const connection = parseApiServerConnection({
      apiServerUrl: options.apiServerUrl,
      publicAccessToken: options.publicAccessToken,
    });
    this.apiServerUrl = connection.apiServerUrl;
    this.publicAccessToken = connection.publicAccessToken;
    this.fetchImpl = options.fetchImpl ?? globalThis.fetch.bind(globalThis);
    this.timeoutMs = options.timeoutMs ?? 5_000;
  }

  async listProjects(options: { includeArchived?: boolean } = {}) {
    const includeArchived = options.includeArchived === true;
    const query = includeArchived ? "?includeArchived=true" : "";
    return this.request(`/api/v1/projects${query}`, {
      method: "GET",
      parse: parseProjectList,
    });
  }

  async createManagedProject(
    request: CreateManagedProjectRequest,
  ): Promise<ProjectSummary> {
    return this.request("/api/v1/projects", {
      method: "POST",
      body: { kind: "managed", name: request.name },
      parse: parseProjectSummary,
    });
  }

  async createLinkedProject(
    request: CreateLinkedProjectRequest,
  ): Promise<ProjectSummary> {
    return this.request("/api/v1/projects", {
      method: "POST",
      body: {
        kind: "linked",
        name: request.name,
        workspaceIntentId: request.folderIntentId,
      },
      parse: parseProjectSummary,
    });
  }

  async renameProject(
    projectId: string,
    name: string,
  ): Promise<ProjectSummary> {
    return this.request(`/api/v1/projects/${assertProjectId(projectId)}`, {
      method: "PATCH",
      body: { name },
      parse: parseProjectSummary,
    });
  }

  async archiveProject(projectId: string): Promise<ProjectSummary> {
    return this.request(`/api/v1/projects/${assertProjectId(projectId)}`, {
      method: "PATCH",
      body: { archive: true },
      parse: parseProjectSummary,
    });
  }

  async relinkProject(
    projectId: string,
    folderIntentId: string,
  ): Promise<ProjectSummary> {
    return this.request(
      `/api/v1/projects/${assertProjectId(projectId)}/relink`,
      {
        method: "POST",
        body: { workspaceIntentId: folderIntentId },
        parse: parseProjectSummary,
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
        throw new ProjectsClientError(
          category,
          category === "apiUnavailable" || category === "requestTimeout",
          existingProjectIdFromErrorPayload(errorPayload),
        );
      }
      if (
        response.headers.get("content-length") !== null &&
        Number(response.headers.get("content-length")) > MAX_RESPONSE_BYTES
      ) {
        throw new ProjectsClientError("contractViolation", false);
      }
      let payload: unknown;
      try {
        payload = await response.json();
      } catch {
        throw new ProjectsClientError("contractViolation", false);
      }
      try {
        return options.parse(payload);
      } catch {
        throw new ProjectsClientError("contractViolation", false);
      }
    } catch (error) {
      if (error instanceof ProjectsClientError) throw error;
      if (timedOut || isAbortError(error)) {
        throw new ProjectsClientError("requestTimeout");
      }
      throw new ProjectsClientError("apiUnavailable");
    } finally {
      globalThis.clearTimeout(timeout);
    }
  }
}
