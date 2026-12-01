import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import { getAgentServerFetch } from "@/lib/backend/transport/http-transport";
import {
  isUuid,
  parseWorkspaceExecutionReadiness,
  workspaceRuntimeReadinessUrl,
  type WorkspaceExecutionReadiness,
  type WorkspaceRuntimeClientError,
} from "./workspace-runtime-contract";

const TIMEOUT_MS = 5_000;
const MAX_RESPONSE_BYTES = 64 * 1024;
const MAX_EXPORT_BYTES = 512 * 1024 * 1024;

export type WorkspaceRuntimeClient = {
  getReadiness(
    workspaceId: string,
    workspaceBindingVersion: number,
    threadId?: string,
    signal?: AbortSignal,
  ): Promise<WorkspaceExecutionReadiness>;
  exportChangeSet(
    workspaceId: string,
    changeSetId: string,
    signal?: AbortSignal,
  ): Promise<{ readonly blob: Blob; readonly filename: string }>;
  abandonChangeSet(
    workspaceId: string,
    changeSetId: string,
    signal?: AbortSignal,
  ): Promise<void>;
  recoverChangeSet(
    workspaceId: string,
    changeSetId: string,
    signal?: AbortSignal,
  ): Promise<void>;
};

export type WorkspaceRuntimeClientOptions = {
  readonly connection: AgentServerConnection;
  readonly fetchImpl?: typeof fetch;
};

function error(
  category: WorkspaceRuntimeClientError["category"],
): WorkspaceRuntimeClientError {
  return Object.freeze({ category });
}

function rejectResponse(
  response: Response,
  category: WorkspaceRuntimeClientError["category"],
): never {
  void response.body?.cancel().catch(() => {});
  throw error(category);
}

function changeSetUrl(
  connection: AgentServerConnection,
  workspaceId: string,
  changeSetId: string,
  action: "export" | "abandon" | "recover",
): string {
  if (!isUuid(workspaceId) || !isUuid(changeSetId)) {
    throw error("contractViolation");
  }
  return `${connection.agentServerUrl}/workspace-runtime/workspaces/${workspaceId}/changesets/${changeSetId}/${action}`;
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
    rejectResponse(response, "contractViolation");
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

export function createWorkspaceRuntimeClient({
  connection,
  fetchImpl,
}: WorkspaceRuntimeClientOptions): WorkspaceRuntimeClient {
  const activeFetch = fetchImpl ?? getAgentServerFetch(connection);
  const headers = { Authorization: `Bearer ${connection.uiAccessToken}` };
  return {
    async getReadiness(workspaceId, workspaceBindingVersion, threadId, signal) {
      let url: string;
      try {
        url = workspaceRuntimeReadinessUrl(
          connection,
          workspaceId,
          workspaceBindingVersion,
          threadId,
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
        rejectResponse(response, "forbidden");
      if (!response.ok) rejectResponse(response, "unavailable");
      const readiness = parseWorkspaceExecutionReadiness(
        await readBoundedJson(response),
      );
      if (
        readiness.workspaceId !== workspaceId ||
        readiness.workspaceBindingVersion !== workspaceBindingVersion
      ) {
        throw error("contractViolation");
      }
      return readiness;
    },
    async exportChangeSet(workspaceId, changeSetId, signal) {
      let url: string;
      try {
        url = changeSetUrl(connection, workspaceId, changeSetId, "export");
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
        rejectResponse(response, "forbidden");
      if (!response.ok) rejectResponse(response, "unavailable");
      const length = response.headers.get("content-length");
      if (
        length === null ||
        !/^\d+$/u.test(length) ||
        Number(length) > MAX_EXPORT_BYTES
      ) {
        rejectResponse(response, "contractViolation");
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
    async abandonChangeSet(workspaceId, changeSetId, signal) {
      await mutation(
        activeFetch,
        connection,
        headers,
        workspaceId,
        changeSetId,
        "abandon",
        signal,
      );
    },
    async recoverChangeSet(workspaceId, changeSetId, signal) {
      await mutation(
        activeFetch,
        connection,
        headers,
        workspaceId,
        changeSetId,
        "recover",
        signal,
      );
    },
  };
}

async function mutation(
  fetchImpl: typeof fetch,
  connection: AgentServerConnection,
  headers: Record<string, string>,
  workspaceId: string,
  changeSetId: string,
  action: "abandon" | "recover",
  signal?: AbortSignal,
): Promise<void> {
  let url: string;
  try {
    url = changeSetUrl(connection, workspaceId, changeSetId, action);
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
    rejectResponse(response, "forbidden");
  if (response.status !== 204) rejectResponse(response, "unavailable");
}
