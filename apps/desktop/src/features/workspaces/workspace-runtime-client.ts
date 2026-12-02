import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import { getAgentServerFetch } from "@/lib/backend/transport/http-transport";
import {
  parseWorkspaceExecutionReadiness,
  workspaceRuntimeReadinessUrl,
  type WorkspaceExecutionReadiness,
  type WorkspaceRuntimeClientError,
} from "./workspace-runtime-contract";

const TIMEOUT_MS = 5_000;
const MAX_RESPONSE_BYTES = 64 * 1024;

export type WorkspaceRuntimeClient = {
  getReadiness(
    workspaceId: string,
    workspaceBindingVersion: number,
    threadId?: string,
    signal?: AbortSignal,
  ): Promise<WorkspaceExecutionReadiness>;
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
  };
}
