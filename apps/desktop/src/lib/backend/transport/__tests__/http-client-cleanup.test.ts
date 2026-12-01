import { AttachmentControlClient } from "@/features/attachments/control/attachments-client";
import { createWorkspaceRuntimeClient } from "@/features/workspaces/workspace-runtime-client";
import { createPluginAgentClient } from "@/features/plugins/agent-client";

const connection = {
  agentServerUrl: "http://127.0.0.1:2024",
  assistantId: "agent" as const,
  uiAccessToken: "test-ui-access-token",
};
const uuid = "11111111-1111-4111-8111-111111111111";
it.each(["plugin", "workspace", "attachment"])(
  "releases unread forbidden %s responses",
  async (owner) => {
    const cancel = jest.fn();
    const response = new Response(new ReadableStream({ cancel }), {
      status: 403,
    });
    const fetchImpl = jest.fn().mockResolvedValue(response);
    const operation =
      owner === "plugin"
        ? createPluginAgentClient(connection, fetchImpl).readEndTask(uuid)
        : owner === "workspace"
          ? createWorkspaceRuntimeClient({
              connection,
              fetchImpl,
            }).getReadiness(uuid, 1)
          : new AttachmentControlClient(connection, fetchImpl).capabilities(
              uuid,
              "model",
            );
    await expect(operation).rejects.toBeDefined();
    expect(cancel).toHaveBeenCalledTimes(1);
  },
);
it.each(["plugin", "workspace"])(
  "releases %s contract rejection before reading oversized bodies",
  async (owner) => {
    const cancel = jest.fn();
    const response = new Response(new ReadableStream({ cancel }), {
      status: 200,
      headers: { "content-length": "999999999" },
    });
    const fetchImpl = jest.fn().mockResolvedValue(response);
    const operation =
      owner === "plugin"
        ? createPluginAgentClient(connection, fetchImpl).readEndTask(uuid)
        : createWorkspaceRuntimeClient({ connection, fetchImpl }).getReadiness(
            uuid,
            1,
          );
    await expect(operation).rejects.toMatchObject({
      category: "contractViolation",
    });
    expect(cancel).toHaveBeenCalledTimes(1);
  },
);
