import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ApprovalCard } from "@/components/assistant-ui/elements/approval-card";

it("uses the official label props and renders only the supplied actions", async () => {
  const onDeny = jest.fn();
  const onAllowOnce = jest.fn();
  render(
    <ApprovalCard
      state="request"
      command="安全摘要"
      title="操作"
      subtitle="确认"
      onDeny={onDeny}
      onAllowOnce={onAllowOnce}
      denyLabel="拒绝"
      allowOnceLabel="允许一次"
    />,
  );
  expect(screen.getAllByRole("button")).toHaveLength(2);
  expect(screen.getByRole("group", { name: "操作" })).toBeInTheDocument();
  expect(
    document.querySelector('[data-slot="approval-card-always-allow"]'),
  ).toBeNull();
  const user = userEvent.setup();
  await user.tab();
  await user.keyboard("{Enter}");
  expect(onDeny).toHaveBeenCalledTimes(1);
  await user.tab();
  await user.keyboard("{Enter}");
  expect(onAllowOnce).toHaveBeenCalledTimes(1);
});

it("uses the official receipt focus when a real terminal state replaces the focused action", async () => {
  const onDeny = jest.fn();
  const props = {
    command: "安全摘要",
    title: "操作",
    subtitle: "确认",
    onDeny,
    denyLabel: "拒绝",
  };
  const view = render(
    <ApprovalCard {...props} state="request" description="已选择：拒绝" />,
  );
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  expect(
    screen.getByRole("group", { name: "操作" }),
  ).toHaveAccessibleDescription("已选择：拒绝");
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: "拒绝" }));
  expect(onDeny).toHaveBeenCalledTimes(1);
  view.rerender(
    <ApprovalCard {...props} state="denied" statusLabel="已拒绝" />,
  );
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
  expect(screen.getByRole("status")).toHaveTextContent("已拒绝");
  expect(screen.getByRole("status")).toHaveFocus();
});
