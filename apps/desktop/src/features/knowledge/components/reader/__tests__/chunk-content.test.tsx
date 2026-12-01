import { render, screen, waitFor } from "@testing-library/react";
import { ChunkContent } from "@/features/knowledge/components/reader/chunk-content";
import { KnowledgeClient } from "@/features/knowledge/knowledge-client";
import type { KnowledgeChunkContent } from "@/features/knowledge/knowledge-contract";
const id = "11111111-1111-4111-8111-111111111111";
const client = new KnowledgeClient({
  apiServerUrl: "http://127.0.0.1:8124",
  publicAccessToken: "a".repeat(64),
  fetchImpl: jest.fn(),
});
const context = { client, baseId: id, documentId: id, versionId: id };
beforeAll(() => {
  URL.createObjectURL = jest.fn(() => "blob:qualified-image");
  URL.revokeObjectURL = jest.fn();
});

test.each(["text_chunk", "code", "auxiliary"] as const)(
  "only long %s content is shortened",
  (kind) => {
    const text = "long content ".repeat(100);
    const content: KnowledgeChunkContent =
      kind === "auxiliary"
        ? { kind, role: "page_header", text }
        : { kind, text };
    const { container, rerender } = render(
      <ChunkContent {...context} content={content} compact />,
    );
    expect(container.textContent).not.toContain(text);
    rerender(<ChunkContent {...context} content={content} />);
    expect(container.textContent).toContain(text);
  },
);
test.each(["table", "chart"] as const)(
  "%s retains complete HTML and removes active content",
  (kind) => {
    const body = "table content ".repeat(100);
    const { container } = render(
      <ChunkContent
        {...context}
        compact
        content={{
          kind,
          html: `<table><tr><td rowspan="2">${body}</td></tr></table><img src="https://example.com/tracker"><script>window.bad=true</script><a href="javascript:bad()">unsafe link</a>`,
          assetIds: [],
        }}
      />,
    );
    expect(container.textContent).toContain(body);
    expect(container.querySelector("td")).toHaveAttribute("rowspan", "2");
    expect(container.querySelector("script,img,[href],[src]")).toBeNull();
  },
);
test("formula renders mathematics without trusting external links", () => {
  const { container } = render(
    <ChunkContent
      {...context}
      compact
      content={{
        kind: "formula",
        latex: "\\href{https://example.com/secret}{x}+y^2",
        assetIds: [],
      }}
    />,
  );
  expect(container.querySelector("a,[href]")).toBeNull();
  expect(container.textContent).toContain("y");
});
test("pure image reads its own scoped original and invents no body", async () => {
  const read = jest.spyOn(client, "readKnowledgeAsset").mockResolvedValue({
    blob: async () =>
      new Blob([new Uint8Array([137, 80, 78, 71])], { type: "image/png" }),
  } as Response);
  const { container } = render(
    <ChunkContent
      {...context}
      compact
      content={{ kind: "image", assetIds: [id] }}
    />,
  );
  await waitFor(() =>
    expect(screen.getByAltText("原文图像")).toHaveAttribute(
      "src",
      "blob:qualified-image",
    ),
  );
  expect(read).toHaveBeenCalledWith(
    id,
    id,
    id,
    id,
    expect.objectContaining({ signal: expect.any(AbortSignal) }),
  );
  expect(container.textContent).toBe("");
  read.mockRestore();
});
