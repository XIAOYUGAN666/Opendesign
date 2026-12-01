import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";
import type { KnowledgeBaseDetail } from "@/features/knowledge/knowledge-contract";
import { KnowledgeSettings } from "@/features/knowledge/components/detail/knowledge-settings";
import { DocumentProcessingDialog } from "@/features/knowledge/components/detail/document-processing-dialog";

const base = "11111111-1111-4111-8111-111111111111";
const first = "22222222-2222-4222-8222-222222222222";
const second = "33333333-3333-4333-8333-333333333333";
const plan = { metadata_fields: { year: { kind: "integer" } } };

test("reads independent knowledge settings and saves a compilation template", async () => {
  const setCompilation = jest.fn(async () => ({
    templates: [{ kind: "mindmap" }],
  }));
  const client = {
    getEnrichment: jest.fn(async () => plan),
    getCompilation: jest.fn(async () => ({ templates: [] })),
    getIndexProfile: jest.fn(async () => ({
      active: {
        vector_input: "body",
        encoding: { model: "text-embedding-v4" },
      },
    })),
    setCompilation,
  } as unknown as KnowledgeClient;
  render(
    <KnowledgeSettings
      client={client}
      base={{ id: base } as KnowledgeBaseDetail}
      onChange={jest.fn()}
    />,
  );
  const template = await screen.findByRole("checkbox", { name: "思维导图" });
  expect(
    screen.getByRole("checkbox", { name: "文档元数据" }),
  ).not.toBeChecked();
  fireEvent.click(template);
  fireEvent.click(screen.getByRole("button", { name: "保存编译设置" }));
  await waitFor(() =>
    expect(setCompilation).toHaveBeenCalledWith(base, {
      templates: [{ kind: "mindmap" }],
    }),
  );
  expect(await screen.findByText("配置已保存。")).toBeVisible();
});

test("batch metadata writes a typed value for the selected documents and revisions", async () => {
  const patchBatchMetadata = jest.fn(async () => []);
  const client = {
    getEnrichment: jest.fn(async () => plan),
    getDocumentMetadata: jest.fn(async (_: string, documentId: string) => ({
      documentId,
      values: {},
      revision: documentId === first ? 4 : 8,
    })),
    patchBatchMetadata,
  } as unknown as KnowledgeClient;
  const onClose = jest.fn();
  render(
    <DocumentProcessingDialog
      client={client}
      baseId={base}
      documents={[first, second]}
      kind="metadata"
      onClose={onClose}
    />,
  );
  fireEvent.change(await screen.findByLabelText("字段"), {
    target: { value: "year" },
  });
  fireEvent.change(screen.getByLabelText("字段值"), {
    target: { value: "2025" },
  });
  fireEvent.click(screen.getByRole("button", { name: "保存" }));
  await waitFor(() =>
    expect(patchBatchMetadata).toHaveBeenCalledWith(base, {
      documents: [
        { documentId: first, expectedRevision: 4, values: { year: 2025 } },
        { documentId: second, expectedRevision: 8, values: { year: 2025 } },
      ],
    }),
  );
  expect(onClose).toHaveBeenCalledTimes(1);
});
