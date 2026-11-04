import { act, render, screen, fireEvent } from "@testing-library/react";
import { Toaster, toast } from "@/components/ui/toast";

afterEach(async () => {
  await act(async () => toast.close());
  jest.useRealTimers();
  jest.restoreAllMocks();
});
it("operation_feedback_updates_same_id_and_preserves_other_targets", () => {
  render(<Toaster />);
  act(() => {
    toast.add({ id: "install-one", title: "安装一中", type: "loading" });
    toast.add({ id: "install-two", title: "安装二中", type: "loading" });
  });
  act(() =>
    toast.update("install-one", { title: "安装一完成", type: "success" }),
  );
  expect(screen.queryByText("安装一中")).not.toBeInTheDocument();
  expect(screen.getByText("安装一完成")).toBeInTheDocument();
  expect(screen.getByText("安装二中")).toBeInTheDocument();
  expect(
    document.querySelectorAll('[data-operation-id="install-one"]'),
  ).toHaveLength(1);
});
it("loading_does_not_expire_before_owner_confirmation", () => {
  jest.useFakeTimers();
  jest.spyOn(document, "hasFocus").mockReturnValue(true);
  render(<Toaster />);
  fireEvent.focus(window);
  act(() =>
    toast.add({ id: "pending", title: "等待 Host 确认", type: "loading" }),
  );
  act(() => jest.advanceTimersByTime(60000));
  expect(
    screen.getByText("等待 Host 确认").closest('[data-slot="toast"]'),
  ).not.toHaveAttribute("data-ending-style");
});
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
it("dialog_select_portal_uses_the_dialog_menu_layer", () => {
  render(
    <Dialog open>
      <DialogContent>
        <DialogTitle>设置</DialogTitle>
        <Select defaultOpen defaultValue="one">
          <SelectTrigger>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="one">选项一</SelectItem>
          </SelectContent>
        </Select>
      </DialogContent>
    </Dialog>,
  );
  const popup = document.querySelector('[data-slot="select-content"]');
  expect(popup).not.toBeNull();
  expect(popup?.parentElement).toHaveStyle({
    zIndex: "var(--layer-dialog-menu)",
  });
});
