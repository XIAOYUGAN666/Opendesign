import { TextDecoder as NodeTextDecoder } from "node:util";

import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import { createPluginAgentClient } from "@/lib/plugins/agent-client";
import type { PluginViewV1 } from "@/lib/plugins/generated/host-contract";

const connection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent" as const,
  uiAccessToken: "ui_token_1234567890",
};
const connector = `ci_${"a".repeat(32)}`;
const rawRhino = browserPluginCatalog.find(
  (plugin) => plugin.packageId === "rhino",
)!;
if (rawRhino.detail.kind !== "rhino") {
  throw new Error("Rhino browser fixture has an unexpected detail variant");
}
const rhinoDetail = rawRhino.detail;
const detachedRhino: PluginViewV1 = { ...rawRhino, detail: rhinoDetail };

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

function attachedRhino(): PluginViewV1 {
  return {
    ...detachedRhino,
    connectorInstanceId: connector,
    generation: 4,
    detail: {
      ...rhinoDetail,
      attachmentState: "attached",
      connectionState: "connected",
      providerState: "running",
      ready: true,
    },
  };
}

describe("plugin Agent client", () => {
  it("does not fetch or expose tools while the Rhino connector is detached", async () => {
    const fetchImpl = jest.fn();
    const client = createPluginAgentClient(
      connection,
      fetchImpl as typeof fetch,
    );

    await expect(client.getTools(detachedRhino)).resolves.toBeUndefined();
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it("uses only fresh tools from the real Agent connector route when attached", async () => {
    const response = {
      schemaVersion: 1,
      connectorInstanceId: connector,
      generation: 4,
      revision: 7,
      toolCatalogDigest: `sha256:${"b".repeat(64)}`,
      tools: [
        {
          name: "rhino_run_command",
          nativeToolName: "run_command",
          risk: "write",
          enabled: false,
          approval: "ask",
          title: "Run Rhino command",
          description: "Execute a Rhino command once.",
        },
      ],
    };
    const fetchImpl = jest.fn(async () => jsonResponse(response));

    await expect(
      createPluginAgentClient(connection, fetchImpl as typeof fetch).getTools(
        attachedRhino(),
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

  it("rejects invalid snapshots and malformed connector syntax before network access", async () => {
    const fetchImpl = jest.fn();
    const client = createPluginAgentClient(
      connection,
      fetchImpl as typeof fetch,
    );

    await expect(
      client.getTools({
        ...detachedRhino,
        connectorInstanceId: "../../admin",
      } as PluginViewV1),
    ).rejects.toEqual({ category: "contractViolation" });
    await expect(
      client.getTools({
        ...detachedRhino,
        detail: { ...rhinoDetail, attachmentState: "attached" },
      } as PluginViewV1),
    ).rejects.toEqual({ category: "contractViolation" });
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it("rejects a missing or invalid Agent risk classification", async () => {
    const valid = {
      schemaVersion: 1,
      connectorInstanceId: connector,
      generation: 4,
      revision: 1,
      toolCatalogDigest: `sha256:${"b".repeat(64)}`,
      tools: [
        {
          name: "rhino_run_command",
          nativeToolName: "run_command",
          enabled: true,
          approval: "ask",
          title: null,
          description: null,
        },
      ],
    };
    for (const risk of [undefined, "execute_code", "<script>"]) {
      const payload = { ...valid, tools: [{ ...valid.tools[0], risk }] };
      const client = createPluginAgentClient(
        connection,
        jest.fn(async () => jsonResponse(payload)) as typeof fetch,
      );
      await expect(client.getTools(attachedRhino())).rejects.toEqual({
        category: "contractViolation",
      });
    }
  });

  it("maps authorization and malformed responses to safe categories", async () => {
    const forbidden = createPluginAgentClient(
      connection,
      jest.fn(async () => jsonResponse({}, 403)) as typeof fetch,
    );
    await expect(forbidden.getTools(attachedRhino())).rejects.toEqual({
      category: "forbidden",
    });

    const malformed = createPluginAgentClient(
      connection,
      jest.fn(async () =>
        jsonResponse({ schemaVersion: 1, tools: [] }),
      ) as typeof fetch,
    );
    await expect(malformed.getTools(attachedRhino())).rejects.toEqual({
      category: "contractViolation",
    });
  });

  it("preserves a revision conflict for authoritative preference recovery", async () => {
    const client = createPluginAgentClient(
      connection,
      jest.fn(async () =>
        jsonResponse({ error: { category: "preferenceConflict" } }, 409),
      ) as typeof fetch,
    );
    await expect(
      client.setPreferences(connector, {
        expectedGeneration: 4,
        expectedRevision: 1,
        tools: [],
      }),
    ).rejects.toEqual({ category: "preferenceConflict" });
  });
});
