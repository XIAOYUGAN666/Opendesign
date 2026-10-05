import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ApprovalCard } from "../approval-card";

it("renders only available actions and supports keyboard choices", async () => {
  const onDeny = jest.fn(); const onAllowOnce = jest.fn();
  render(<ApprovalCard state="request" command="安全摘要" title="操作" subtitle="确认" onDeny={onDeny} onAllowOnce={onAllowOnce} labels={{ deny: "拒绝", once: "允许一次" }} />);
  expect(screen.getAllByRole("button")).toHaveLength(2);
  const user = userEvent.setup(); await user.tab(); await user.keyboard("{Enter}");
  expect(onDeny).toHaveBeenCalledTimes(1);
  await user.tab(); await user.keyboard("{Enter}"); expect(onAllowOnce).toHaveBeenCalledTimes(1);
});

it("disables every action and announces selected state without claiming execution", () => {
  const onDeny = jest.fn();
  render(<ApprovalCard state="request" command={"安全摘要".repeat(100)} title="操作" subtitle="确认" onDeny={onDeny} disabled selectedOption="deny" />);
  const button = screen.getByRole("button"); expect(button).toBeDisabled();
  expect(button).toHaveAttribute("aria-pressed", "true"); fireEvent.click(button);
  expect(onDeny).not.toHaveBeenCalled(); expect(screen.queryByText(/Finished/)).not.toBeInTheDocument();
});
