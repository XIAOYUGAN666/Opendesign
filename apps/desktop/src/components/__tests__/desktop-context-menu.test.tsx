import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { DesktopContextMenu } from "@/components/desktop-context-menu";

test("the ordinary menu selects the transcript without selecting the sidebar or editor", async () => {
  render(
    <DesktopContextMenu>
      <aside>侧栏项目</aside>
      <main aria-label="应用内容">
        <section data-slot="aui_thread-viewport">
          <div data-slot="aui_message-group">会话正文</div>
          <div
            aria-label="消息输入框"
            contentEditable
            suppressContentEditableWarning
          >
            待发草稿
          </div>
        </section>
      </main>
    </DesktopContextMenu>,
  );
  fireEvent.contextMenu(screen.getByText("会话正文"), { button: 2 });
  expect(screen.getAllByRole("menuitem")).toHaveLength(1);
  await userEvent.click(screen.getByRole("menuitem", { name: "全选" }));
  await waitFor(() =>
    expect(window.getSelection()?.toString()).toBe("会话正文"),
  );
  window.getSelection()?.removeAllRanges();
});

test("the composer menu exposes only the Chinese editing commands", async () => {
  render(
    <DesktopContextMenu>
      <div
        aria-label="消息输入框"
        contentEditable
        suppressContentEditableWarning
      >
        待发草稿
      </div>
    </DesktopContextMenu>,
  );
  fireEvent.contextMenu(screen.getByLabelText("消息输入框"), { button: 2 });
  expect(screen.getAllByRole("menuitem")).toHaveLength(4);
  expect(screen.getByRole("menuitem", { name: /剪切/ })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
  expect(screen.getByRole("menuitem", { name: /复制/ })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
  await userEvent.click(screen.getByRole("menuitem", { name: /全选/ }));
  await waitFor(() =>
    expect(window.getSelection()?.toString()).toBe("待发草稿"),
  );
  window.getSelection()?.removeAllRanges();
});
