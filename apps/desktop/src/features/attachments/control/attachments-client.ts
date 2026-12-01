import {
  parseAgentServerConnection,
  type AgentServerConnection,
} from "@/lib/backend/lifecycle/agent-server-contract";
import type { components } from "./attachments-contract.generated";
import Ajv2020 from "ajv/dist/2020";
import schema from "./attachments.schema.generated.json";
import { getAgentServerFetch } from "@/lib/backend/transport/http-transport";
const ajv = new Ajv2020({ strict: false, validateFormats: false });
ajv.addSchema(schema, "attachment-control");
const validateCapabilities = ajv.compile<
  components["schemas"]["AttachmentCapabilities"]
>({ $ref: "attachment-control#/components/schemas/AttachmentCapabilities" });
import {
  assertAttachmentId,
  AttachmentRequestError,
  parseAttachmentView,
  readAttachmentResponse,
} from "@/features/attachments/public/attachments-client";

async function readControlResponse(response: Response) {
  try {
    return await readAttachmentResponse(response, 65536);
  } catch (error) {
    void response.body?.cancel().catch(() => {});
    throw error;
  }
}

export class AttachmentControlClient {
  private connection: AgentServerConnection;
  constructor(
    connection: AgentServerConnection,
    private fetchImpl: typeof fetch = getAgentServerFetch(connection),
  ) {
    this.connection = parseAgentServerConnection(connection);
  }
  async capabilities(threadId: string, model: string, signal?: AbortSignal) {
    assertAttachmentId(threadId);
    const query = new URLSearchParams({ threadId, model });
    try {
      const response = await this.fetchImpl(
        `${this.connection.agentServerUrl}/attachments/capabilities?${query}`,
        {
          redirect: "error",
          credentials: "omit",
          cache: "no-store",
          headers: { Authorization: `Bearer ${this.connection.uiAccessToken}` },
          signal: signal
            ? AbortSignal.any([signal, AbortSignal.timeout(10000)])
            : AbortSignal.timeout(10000),
        },
      );
      const result: unknown = JSON.parse(
        new TextDecoder().decode(await readControlResponse(response)),
      );
      if (!validateCapabilities(result))
        throw new AttachmentRequestError("contractViolation");
      return result;
    } catch (error) {
      if (error instanceof AttachmentRequestError || signal?.aborted)
        throw error;
      throw new AttachmentRequestError("unavailable");
    }
  }
  async createUpload(
    threadId: string,
    upload: components["schemas"]["UploadRequest"],
    signal?: AbortSignal,
  ) {
    assertAttachmentId(threadId);
    const body: components["schemas"]["UploadIntent"] = { threadId, upload };
    try {
      const response = await this.fetchImpl(
        `${this.connection.agentServerUrl}/attachments/uploads`,
        {
          method: "POST",
          redirect: "error",
          credentials: "omit",
          cache: "no-store",
          signal: signal
            ? AbortSignal.any([signal, AbortSignal.timeout(10000)])
            : AbortSignal.timeout(10000),
          headers: {
            Authorization: `Bearer ${this.connection.uiAccessToken}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify(body),
        },
      );
      const result = parseAttachmentView(
        JSON.parse(
          new TextDecoder().decode(await readControlResponse(response)),
        ),
      );
      if (result.scope.threadId !== threadId)
        throw new AttachmentRequestError("scopeMismatch");
      return result;
    } catch (error) {
      if (error instanceof AttachmentRequestError || signal?.aborted)
        throw error;
      throw new AttachmentRequestError("unavailable");
    }
  }
}
