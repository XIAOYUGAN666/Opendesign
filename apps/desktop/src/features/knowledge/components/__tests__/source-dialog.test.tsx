import { fireEvent, render, screen, within } from "@testing-library/react";
import { SourceDialog } from "@/features/knowledge/components/ingestion/source-dialog";
const policy = {
  formats: [
    {
      extension: ".pdf",
      mimeType: "application/pdf",
      parserRoute: "vlm" as const,
      nativeLocationKind: "page" as const,
      visualCapability: "page_and_region" as const,
    },
  ],
  maxFilesPerSelection: 20 as const,
  maxLocalSourceBytes: 2147483648,
  providerSubmissionBytes: 52428800,
  providerSubmissionPages: 600,
  pdfAutoSegmentation: true as const,
};
test("centred source dialog preserves necessary processor disclosure without retired confirmation", async () => {
  render(
    <SourceDialog
      policy={policy}
      onPickFiles={jest.fn(async () => undefined)}
      onAddUrl={jest.fn(async () => undefined)}
    />,
  );
  fireEvent.click(screen.getByRole("button", { name: "添加来源" }));
  const dialog = await screen.findByRole("dialog", { name: "添加来源" });
  expect(
    within(dialog).getByText(/百炼北京地域处理用于索引的文本与图像/),
  ).toBeInTheDocument();
  expect(
    within(dialog).getByRole("button", { name: "选择本地文件" }),
  ).toBeEnabled();
  expect(within(dialog).queryByText(/超过.*确认/)).not.toBeInTheDocument();
});
