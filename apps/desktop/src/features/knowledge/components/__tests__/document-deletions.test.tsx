import { toast } from "@/components/ui/toast";
import { notifyDocumentDeletion } from "@/features/knowledge/components/detail/document-deletions";
import { KnowledgeClient } from "@/features/knowledge/knowledge-client";

test("uses notifications for this deletion and offers retry for the failed document", async () => {
  const client = new KnowledgeClient({
    apiServerUrl: "http://127.0.0.1:8124",
    publicAccessToken: "a".repeat(64),
  });
  const onRetry = jest.fn(async () => undefined);
  const add = jest.spyOn(toast, "add");
  const close = jest.spyOn(toast, "close");
  jest.spyOn(client, "listDocumentDeletions").mockResolvedValue([
    { documentId: "old", displayName: "Historical.pdf", state: "deleted" },
    { documentId: "done", displayName: "Done.pdf", state: "deleted" },
    { documentId: "failed", displayName: "Failed.pdf", state: "delete_failed" },
  ]);
  try {
    await notifyDocumentDeletion({
      baseId: "base",
      client,
      documentIds: new Set(["done", "failed"]),
      signal: new AbortController().signal,
      onRetry,
    });
    expect(add).toHaveBeenCalledTimes(2);
    expect(add).toHaveBeenCalledWith(
      expect.objectContaining({ title: "文档已清理" }),
    );
    const failure = add.mock.calls[1][0];
    expect(failure.description).toBe("Failed.pdf");
    const action = failure.data?.actions?.[0];
    expect(action?.children).toBe("重试清理");
    type ActionClick = NonNullable<NonNullable<typeof action>["onClick"]>;
    action?.onClick?.({} as Parameters<ActionClick>[0]);
    expect(close).toHaveBeenCalledWith(failure.id);
    expect(onRetry).toHaveBeenCalledWith("failed");
  } finally {
    add.mockRestore();
    close.mockRestore();
  }
});
