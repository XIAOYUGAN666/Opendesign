import { TextDecoder as NodeTextDecoder } from "node:util";

import { createPluginAgentClient } from "@/lib/plugins/agent-client";

const connection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent" as const,
  uiAccessToken: "ui_token_1234567890",
};
const connector = `ci_${"a".repeat(32)}`;

beforeAll(() => {
  Object.defineProperty(globalThis, "TextDecoder", {
    configurable: true,
    value: NodeTextDecoder,
  });
});

function jsonResponse(value: unknown, status = 200): Response {
  const body = JSON.stringify(value);
  const bytes = Uint8Array.from(body, (character) => character.charCodeAt(0));
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: {
      get: (name: string) =>
        name.toLowerCase() === "content-length"
          ? String(bytes.byteLength)
          : null,
    },
    arrayBuffer: async () => bytes.buffer,
  } as Response;
}

describe("plugin Agent client", () => {
  it("uses only the fixed connector route and scoped bearer", async () => {
    const response = {
      schemaVersion: 1,
      connectorInstanceId: connector,
      generation: 4,
      revision: 7,
      tools: [
        {
          name: "dlubal_rfem_health_check",
          nativeToolName: "health_check",
          enabled: true,
          approval: "ask",
        },
      ],
    };
    const fetchImpl = jest.fn(async () => jsonResponse(response));

    await expect(
      createPluginAgentClient(connection, fetchImpl as typeof fetch).getTools(
        connector,
      ),
    ).resolves.toEqual(response);
    expect(fetchImpl).toHaveBeenCalledWith(
      `${connection.agentServerUrl}/plugin-runtime/connectors/${connector}/tools`,
      {
        cache: "no-store",
        redirect: "error",
        headers: { Authorization: `Bearer ${connection.uiAccessToken}` },
      },
    );
  });

  it("rejects caller-controlled connector syntax before network access", async () => {
    const fetchImpl = jest.fn();
    const client = createPluginAgentClient(
      connection,
      fetchImpl as typeof fetch,
    );

    await expect(client.getTools("../../admin")).rejects.toEqual({
      category: "contractViolation",
    });
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it("maps authorization and malformed responses to safe categories", async () => {
    const forbidden = createPluginAgentClient(
      connection,
      jest.fn(async () => jsonResponse({}, 403)) as typeof fetch,
    );
    await expect(forbidden.getTools(connector)).rejects.toEqual({
      category: "forbidden",
    });

    const malformed = createPluginAgentClient(
      connection,
      jest.fn(async () =>
        jsonResponse({ schemaVersion: 1, tools: [] }),
      ) as typeof fetch,
    );
    await expect(malformed.getTools(connector)).rejects.toEqual({
      category: "contractViolation",
    });
  });
});
