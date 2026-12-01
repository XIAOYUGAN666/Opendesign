import { render, screen } from "@testing-library/react";
import { KnowledgeStatusBadge } from "@/features/knowledge/components/shared/status-badge";

test.each([
  ["active", "可用", "success"],
  ["parsing", "处理中", "information"],
  ["parse_failed", "处理失败", "danger"],
  ["action_required", "需要操作", "warning"],
  ["canceled", "已取消", "neutral"],
])("%s uses the shared status semantics", (status, label, tone) => {
  render(<KnowledgeStatusBadge status={status} />);
  expect(screen.getByText(label)).toHaveAttribute("data-slot", "badge");
  expect(screen.getByText(label)).toHaveAttribute("data-variant", "status");
  expect(screen.getByText(label)).toHaveAttribute("data-tone", tone);
});

test("shows partial indexing without claiming full readiness", () => {
  render(<KnowledgeStatusBadge status="published" coverage="partial" />);
  expect(screen.getByText("覆盖不完整")).toBeInTheDocument();
  expect(screen.queryByText("可用")).not.toBeInTheDocument();
});
