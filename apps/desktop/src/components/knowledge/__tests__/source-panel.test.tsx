import { render, screen } from "@testing-library/react";

import { SourcePanel } from "@/components/knowledge/ingestion/source-panel";
import type { KnowledgeIngestionPolicy } from "@/lib/api-server/knowledge-contract";

const policy: KnowledgeIngestionPolicy = {
  acceptedExtensions: [".docx", ".pdf", ".pptx"],
  maxFilesPerSelection: 20,
  maxLocalSourceBytes: 200 * 1024 * 1024,
  providerSubmissionBytes: 50 * 1024 * 1024,
  providerSubmissionPages: 600,
  pdfAutoSegmentation: true,
  segmentConfirmationThreshold: 5,
};

test("discloses every external processor and renders the server policy without drag intake", () => {
  render(
    <SourcePanel
      policy={policy}
      onPickFiles={jest.fn()}
      onAddUrl={jest.fn()}
    />,
  );

  expect(screen.getByText(/MinerU/u)).toBeInTheDocument();
  expect(screen.getByText(/OpenAI/u)).toBeInTheDocument();
  expect(screen.getByText(/OpenRouter/u)).toBeInTheDocument();
  expect(screen.getByText(/Qdrant/u)).toBeInTheDocument();
  expect(screen.getByText(".docx、.pdf、.pptx")).toBeInTheDocument();
  expect(screen.getByText("最多 20 个文件")).toBeInTheDocument();
  expect(screen.queryByText(/拖放/u)).not.toBeInTheDocument();
});

test("keeps both intake actions closed while the base or policy is unavailable", () => {
  const { rerender } = render(
    <SourcePanel
      disabled
      policy={policy}
      onPickFiles={jest.fn()}
      onAddUrl={jest.fn()}
    />,
  );

  expect(screen.getByRole("button", { name: "选择文件" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "添加网页链接" })).toBeDisabled();

  rerender(
    <SourcePanel policy={null} onPickFiles={jest.fn()} onAddUrl={jest.fn()} />,
  );
  expect(screen.getByRole("button", { name: "选择文件" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "添加网页链接" })).toBeDisabled();
});
