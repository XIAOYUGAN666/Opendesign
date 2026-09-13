import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { IngestionList } from "@/components/knowledge/ingestion/ingestion-list";
import type { KnowledgeIngestion } from "@/lib/api-server/knowledge-contract";

const timestamp = "2026-09-12T00:00:00Z";
const baseJob: KnowledgeIngestion = {
  id: "11111111-1111-4111-8111-111111111111",
  knowledgeBaseId: "22222222-2222-4222-8222-222222222222",
  documentId: null,
  sourceKind: "local_file",
  displayName: "safe-name.pdf",
  stage: "awaiting_confirmation",
  progress: 10,
  attempt: 1,
  segmentCount: 6,
  confirmationRequired: true,
  errorCategory: null,
  createdAt: timestamp,
  updatedAt: timestamp,
};

test("requires an explicit confirmation before an oversized segmented PDF continues", async () => {
  const user = userEvent.setup();
  const confirm = jest.fn().mockResolvedValue(undefined);
  render(
    <IngestionList jobs={[baseJob]} onConfirm={confirm} onRetry={jest.fn()} />,
  );

  await user.click(screen.getByRole("button", { name: "确认分段处理" }));
  expect(
    screen.getByRole("heading", { name: "确认处理 6 个 PDF 分段？" }),
  ).toBeInTheDocument();
  expect(confirm).not.toHaveBeenCalled();

  await user.click(screen.getByRole("button", { name: "确认并继续" }));
  expect(confirm).toHaveBeenCalledWith(baseJob.id);
});

test("renders a safe retryable category and retries only the selected job", async () => {
  const user = userEvent.setup();
  const retry = jest.fn().mockResolvedValue(undefined);
  const failed: KnowledgeIngestion = {
    ...baseJob,
    id: "33333333-3333-4333-8333-333333333333",
    displayName: "public-page",
    stage: "retryable_failed",
    progress: 45,
    segmentCount: null,
    confirmationRequired: false,
    errorCategory: "mineru_unavailable",
  };
  render(
    <IngestionList jobs={[failed]} onConfirm={jest.fn()} onRetry={retry} />,
  );

  expect(screen.getByText("MinerU 暂时不可用")).toBeInTheDocument();
  expect(screen.queryByText(/sk-/u)).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "重试" }));
  expect(retry).toHaveBeenCalledWith(failed.id);
});

test("contains a rejected retry and renders a safe command error", async () => {
  const user = userEvent.setup();
  const retry = jest
    .fn()
    .mockRejectedValue(new Error("private upstream detail"));
  const failed: KnowledgeIngestion = {
    ...baseJob,
    id: "33333333-3333-4333-8333-333333333334",
    stage: "retryable_failed",
    confirmationRequired: false,
    errorCategory: "mineru_unavailable",
  };
  render(
    <IngestionList jobs={[failed]} onConfirm={jest.fn()} onRetry={retry} />,
  );

  await user.click(screen.getByRole("button", { name: "重试" }));

  expect(
    await screen.findByText("重试未能开始，请稍后再试。"),
  ).toBeInTheDocument();
  expect(
    screen.queryByText(/private upstream detail/u),
  ).not.toBeInTheDocument();
});

test("renders every terminal outcome as an independent sibling result", () => {
  const jobs: KnowledgeIngestion[] = [
    {
      ...baseJob,
      id: "40000000-0000-4000-8000-000000000001",
      displayName: "published.pdf",
      stage: "published",
      progress: 100,
      confirmationRequired: false,
    },
    {
      ...baseJob,
      id: "40000000-0000-4000-8000-000000000002",
      displayName: "duplicate.pdf",
      stage: "duplicate",
      progress: 100,
      confirmationRequired: false,
      errorCategory: "duplicate_content",
    },
    {
      ...baseJob,
      id: "40000000-0000-4000-8000-000000000003",
      displayName: "action.pdf",
      stage: "action_required",
      confirmationRequired: false,
      errorCategory: "pdf_single_page_too_large",
    },
    {
      ...baseJob,
      id: "40000000-0000-4000-8000-000000000004",
      displayName: "retry.pdf",
      stage: "retryable_failed",
      confirmationRequired: false,
      errorCategory: "mineru_unavailable",
    },
    {
      ...baseJob,
      id: "40000000-0000-4000-8000-000000000005",
      displayName: "failed.pdf",
      stage: "terminal_failed",
      confirmationRequired: false,
      errorCategory: "mineru_parse_failed",
    },
  ];

  render(
    <IngestionList jobs={jobs} onConfirm={jest.fn()} onRetry={jest.fn()} />,
  );

  for (const label of [
    "已发布",
    "重复内容",
    "需要操作",
    "可重试失败",
    "处理失败",
  ]) {
    expect(screen.getByText(label)).toBeInTheDocument();
  }
  for (const name of jobs.map((job) => job.displayName)) {
    expect(screen.getByText(name)).toBeInTheDocument();
  }
});
