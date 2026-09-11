import type { AgentServerConnection } from "./agent-server-contract";
import {
  isUuid,
  parseProjectExecutionReadiness,
  projectRuntimeReadinessUrl,
  type ProjectExecutionReadiness,
  type ProjectRuntimeClientError,
} from "./project-runtime-contract";

const TIMEOUT_MS = 5_000;
const MAX_RESPONSE_BYTES = 64 * 1024;
const MAX_EXPORT_BYTES = 512 * 1024 * 1024;

export type ProjectRuntimeClient = {
  getReadiness(
    projectId: string,
    workspaceBindingVersion: number,
    signal?: AbortSignal,
  ): Promise<ProjectExecutionReadiness>;
  exportChangeSet(
    projectId: string,
    changeSetId: string,
    signal?: AbortSignal,
  ): Promise<{ readonly blob: Blob; readonly filename: string }>;
  abandonChangeSet(
    projectId: string,
    changeSetId: string,
    signal?: AbortSignal,
  ): Promise<void>;
  recoverChangeSet(
    projectId: string,
    changeSetId: string,
    signal?: AbortSignal,
  ): Promise<void>;
  recoverSession(
    projectId: string,
    workspaceBindingVersion: number,
    signal?: AbortSignal,
  ): Promise<void>;
  cleanupSession(projectId: string, signal?: AbortSignal): Promise<void>;
  abandonSession(
    projectId: string,
    workspaceBindingVersion: number,
    signal?: AbortSignal,
  ): Promise<void>;
};

export type ProjectRuntimeClientOptions = {
  readonly connection: AgentServerConnection;
  readonly fetchImpl?: typeof fetch;
};

function error(
  category: ProjectRuntimeClientError["category"],
): ProjectRuntimeClientError {
  return Object.freeze({ category });
}

function changeSetUrl(
  connection: AgentServerConnection,
  projectId: string,
  changeSetId: string,
  action: "export" | "abandon" | "recover",
): string {
  if (!isUuid(projectId) || !isUuid(changeSetId)) {
    throw error("contractViolation");
  }
  return `${connection.agentServerUrl}/project-runtime/projects/${projectId}/changesets/${changeSetId}/${action}`;
}

function sessionUrl(
  connection: AgentServerConnection,
  projectId: string,
  action: "recover" | "cleanup" | "abandon",
  workspaceBindingVersion?: number,
): string {
  if (!isUuid(projectId)) throw error("contractViolation");
  const base = `${connection.agentServerUrl}/project-runtime/projects/${projectId}/session/${action}`;
  if (action === "cleanup") return base;
  if (
    !Number.isSafeInteger(workspaceBindingVersion) ||
    (workspaceBindingVersion ?? 0) <= 0
  ) {
    throw error("contractViolation");
  }
  return `${base}?bindingVersion=${workspaceBindingVersion}`;
}

function withTimeout(signal: AbortSignal | undefined) {
  const controller = new AbortController();
  const timeout = globalThis.setTimeout(() => controller.abort(), TIMEOUT_MS);
  const abort = () => controller.abort();
  signal?.addEventListener("abort", abort, { once: true });
  return {
    signal: controller.signal,
    cleanup() {
      globalThis.clearTimeout(timeout);
      signal?.removeEventListener("abort", abort);
    },
  };
}

async function readBoundedJson(response: Response): Promise<unknown> {
  const length = response.headers.get("content-length");
  if (
    length !== null &&
    (!/^\d+$/u.test(length) || Number(length) > MAX_RESPONSE_BYTES)
  ) {
    throw error("contractViolation");
  }
  const bytes = new Uint8Array(await response.arrayBuffer());
  if (bytes.byteLength > MAX_RESPONSE_BYTES) throw error("contractViolation");
  try {
    return JSON.parse(new TextDecoder().decode(bytes));
  } catch {
    throw error("contractViolation");
  }
}

async function fetchRequest(
  fetchImpl: typeof fetch,
  input: string,
  init: RequestInit,
  signal?: AbortSignal,
): Promise<Response> {
  const timeout = withTimeout(signal);
  try {
    return await fetchImpl(input, {
      ...init,
      cache: "no-store",
      redirect: "error",
      signal: timeout.signal,
    });
  } catch {
    throw error("unavailable");
  } finally {
    timeout.cleanup();
  }
}

function filenameFromContentDisposition(value: string | null): string {
  const matched = /^attachment; filename="([^"/\\\r\n]+)"$/u.exec(value ?? "");
  if (!matched || !matched[1]) throw error("contractViolation");
  return matched[1];
}

export function createProjectRuntimeClient({
  connection,
  fetchImpl,
}: ProjectRuntimeClientOptions): ProjectRuntimeClient {
  const activeFetch: typeof fetch =
    fetchImpl ??
    ((...args) => {
      if (typeof globalThis.fetch !== "function") {
        return Promise.reject(error("unavailable"));
      }
      return globalThis.fetch(...args);
    });
  const headers = { Authorization: `Bearer ${connection.uiAccessToken}` };
  return {
    async getReadiness(projectId, workspaceBindingVersion, signal) {
      let url: string;
      try {
        url = projectRuntimeReadinessUrl(
          connection,
          projectId,
          workspaceBindingVersion,
        );
      } catch {
        throw error("contractViolation");
      }
      const response = await fetchRequest(
        activeFetch,
        url,
        { headers },
        signal,
      );
      if (response.status === 401 || response.status === 403)
        throw error("forbidden");
      if (!response.ok) throw error("unavailable");
      const readiness = parseProjectExecutionReadiness(
        await readBoundedJson(response),
      );
      if (
        readiness.projectId !== projectId ||
        readiness.workspaceBindingVersion !== workspaceBindingVersion
      ) {
        throw error("contractViolation");
      }
      return readiness;
    },
    async exportChangeSet(projectId, changeSetId, signal) {
      let url: string;
      try {
        url = changeSetUrl(connection, projectId, changeSetId, "export");
      } catch (caught) {
        throw caught;
      }
      const response = await fetchRequest(
        activeFetch,
        url,
        { headers },
        signal,
      );
      if (response.status === 401 || response.status === 403)
        throw error("forbidden");
      if (!response.ok) throw error("unavailable");
      const length = response.headers.get("content-length");
      if (
        length === null ||
        !/^\d+$/u.test(length) ||
        Number(length) > MAX_EXPORT_BYTES
      ) {
        throw error("contractViolation");
      }
      const blob = await response.blob();
      if (blob.size !== Number(length) || blob.size > MAX_EXPORT_BYTES) {
        throw error("contractViolation");
      }
      return {
        blob,
        filename: filenameFromContentDisposition(
          response.headers.get("content-disposition"),
        ),
      };
    },
    async abandonChangeSet(projectId, changeSetId, signal) {
      await mutation(
        activeFetch,
        connection,
        headers,
        projectId,
        changeSetId,
        "abandon",
        signal,
      );
    },
    async recoverChangeSet(projectId, changeSetId, signal) {
      await mutation(
        activeFetch,
        connection,
        headers,
        projectId,
        changeSetId,
        "recover",
        signal,
      );
    },
    async recoverSession(projectId, workspaceBindingVersion, signal) {
      await sessionMutation(
        activeFetch,
        connection,
        headers,
        projectId,
        "recover",
        workspaceBindingVersion,
        signal,
      );
    },
    async cleanupSession(projectId, signal) {
      await sessionMutation(
        activeFetch,
        connection,
        headers,
        projectId,
        "cleanup",
        undefined,
        signal,
      );
    },
    async abandonSession(projectId, workspaceBindingVersion, signal) {
      await sessionMutation(
        activeFetch,
        connection,
        headers,
        projectId,
        "abandon",
        workspaceBindingVersion,
        signal,
      );
    },
  };
}

async function sessionMutation(
  fetchImpl: typeof fetch,
  connection: AgentServerConnection,
  headers: Record<string, string>,
  projectId: string,
  action: "recover" | "cleanup" | "abandon",
  workspaceBindingVersion: number | undefined,
  signal?: AbortSignal,
): Promise<void> {
  let url: string;
  try {
    url = sessionUrl(connection, projectId, action, workspaceBindingVersion);
  } catch (caught) {
    throw caught;
  }
  const response = await fetchRequest(
    fetchImpl,
    url,
    { method: "POST", headers },
    signal,
  );
  if (response.status === 401 || response.status === 403)
    throw error("forbidden");
  if (response.status !== 204) throw error("unavailable");
}

async function mutation(
  fetchImpl: typeof fetch,
  connection: AgentServerConnection,
  headers: Record<string, string>,
  projectId: string,
  changeSetId: string,
  action: "abandon" | "recover",
  signal?: AbortSignal,
): Promise<void> {
  let url: string;
  try {
    url = changeSetUrl(connection, projectId, changeSetId, action);
  } catch (caught) {
    throw caught;
  }
  const response = await fetchRequest(
    fetchImpl,
    url,
    { method: "POST", headers },
    signal,
  );
  if (response.status === 401 || response.status === 403)
    throw error("forbidden");
  if (response.status !== 204) throw error("unavailable");
}
