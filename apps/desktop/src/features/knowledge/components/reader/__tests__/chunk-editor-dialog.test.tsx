import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ChunkEditorDialog } from "@/features/knowledge/components/reader/chunk-editor-dialog";
import type { KnowledgeChunkView } from "@/features/knowledge/knowledge-contract";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";

jest.mock("@/features/knowledge/components/reader/chunk-content", () => ({
  KIND_LABELS: { text_chunk: "文本", image: "图片" },
  ChunkContent: () => <div>实际内容预览</div>,
}));
const id = "11111111-1111-4111-8111-111111111111";
const context = {
  client: {} as KnowledgeClient,
  baseId: id,
  documentId: id,
  versionId: id,
};
const image: KnowledgeChunkView = {
  chunkId: id,
  versionId: id,
  revision: 3,
  pointKind: "image",
  location: { kind: "page", physicalPage: 1 },
  enabled: true,
  content: { kind: "image", assetIds: [id] },
  editableFields: [],
  origin: "parsed",
  sourceLinks: [{ pageIndex: 0 }, { pageIndex: 0 }],
};

test("pure image has immutable pixels and no invented title or description", () => {
  render(
    <ChunkEditorDialog
      {...context}
      chunk={image}
      content={image.content!}
      onClose={jest.fn()}
      onSubmit={jest.fn()}
    />,
  );
  expect(
    screen.queryByRole("textbox", { name: /^(标题|说明|内容)$/ }),
  ).not.toBeInTheDocument();
  expect(screen.queryByText("选择图片")).not.toBeInTheDocument();
  expect(screen.getByDisplayValue("第 1 页")).toHaveAttribute("readonly");
  expect(screen.getByRole("button", { name: "保存" })).toBeDisabled();
});

test("failed text edit retains draft and submits only permitted fields with revision", async () => {
  const submit = jest.fn().mockRejectedValue(new Error("conflict"));
  const close = jest.fn();
  const content = { kind: "text_chunk" as const, text: "Original" };
  render(
    <ChunkEditorDialog
      {...context}
      chunk={{
        ...image,
        pointKind: "text_chunk",
        content,
        editableFields: ["text"],
      }}
      content={content}
      onClose={close}
      onSubmit={submit}
    />,
  );
  fireEvent.change(screen.getByRole("textbox", { name: "内容" }), {
    target: { value: "Retained draft" },
  });
  fireEvent.click(screen.getByRole("button", { name: "保存" }));
  await waitFor(() =>
    expect(screen.getByText(/草稿已保留/)).toBeInTheDocument(),
  );
  expect(screen.getByDisplayValue("Retained draft")).toBeInTheDocument();
  expect(screen.getByRole("textbox", { name: "内容" })).not.toHaveClass(
    "font-mono",
  );
  expect(close).not.toHaveBeenCalled();
  expect(submit).toHaveBeenCalledWith({
    action: "patch",
    patch: {
      chunkId: id,
      expectedRevision: 3,
      fields: { text: "Retained draft" },
    },
  });
});

test("manual text creation has no mandatory title or invented source association", async () => {
  const submit = jest.fn().mockResolvedValue(undefined);
  const close = jest.fn();
  render(<ChunkEditorDialog {...context} onClose={close} onSubmit={submit} />);
  expect(
    screen.queryByRole("textbox", { name: "标题" }),
  ).not.toBeInTheDocument();
  expect(screen.getByRole("switch", { name: "保存后参与检索" })).toBeChecked();
  fireEvent.change(screen.getByRole("textbox", { name: "内容" }), {
    target: { value: "Manual content" },
  });
  fireEvent.click(screen.getByRole("button", { name: "保存" }));
  await waitFor(() => expect(close).toHaveBeenCalledTimes(1));
  expect(submit.mock.calls[0][0].create).toMatchObject({
    enabled: true,
    sourceLinks: [],
    content: { kind: "text_chunk", text: "Manual content" },
  });
});
