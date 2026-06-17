export type OpenDesignMcpStorageDocument = {
  servers: Array<Record<string, unknown>>;
};

export function createOpenDesignMcpStorage(input: {
  threadId: string;
  fetchImpl?: typeof fetch;
}) {
  const endpoint = `/api/threads/${encodeURIComponent(input.threadId)}/mcp/storage`;
  const fetchImpl = input.fetchImpl ?? fetch;
  return {
    async load(): Promise<OpenDesignMcpStorageDocument> {
      const response = await fetchImpl(endpoint);
      if (!response.ok) {
        throw new Error(`MCP storage load failed: ${response.status}`);
      }
      return response.json() as Promise<OpenDesignMcpStorageDocument>;
    },
    async save(document: OpenDesignMcpStorageDocument): Promise<OpenDesignMcpStorageDocument> {
      const response = await fetchImpl(endpoint, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(document),
      });
      if (!response.ok) {
        throw new Error(`MCP storage save failed: ${response.status}`);
      }
      return response.json() as Promise<OpenDesignMcpStorageDocument>;
    },
  };
}
