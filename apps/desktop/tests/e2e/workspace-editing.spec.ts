import { expect, test } from "@playwright/test";

test("shows older ungrouped history in batches of twenty", async ({ page }) => {
  const threads = Array.from({ length: 45 }, (_, index) => {
    const timestamp = new Date(Date.UTC(2026, 0, 1, 0, -index)).toISOString();
    return {
      thread_id: `00000000-0000-4000-8000-${String(index).padStart(12, "0")}`,
      created_at: timestamp,
      updated_at: timestamp,
      status: "idle",
      metadata: { graph_id: "agent", title: `旧会话-${index}` },
    };
  });
  const offsets: number[] = [];
  await page.route("**/threads/search", async (route) => {
    const { offset = 0, limit = 21 } = route.request().postDataJSON() as {
      offset?: number;
      limit?: number;
    };
    offsets.push(offset);
    await route.fulfill({ json: threads.slice(offset, offset + limit) });
  });
  await page.goto("/");

  const folder = page.getByRole("region", { name: "未分组", exact: true });
  const chats = folder.getByRole("button", { name: /^旧会话-\d+$/ });
  const showMore = folder.getByRole("button", { name: "展开显示" });

  await expect.poll(() => offsets).toEqual([0, 20, 40]);
  await expect(chats).toHaveCount(20);
  await showMore.click();
  await expect(chats).toHaveCount(40);
  await showMore.click();
  await expect(chats).toHaveCount(45);
  await expect(showMore).toHaveCount(0);
});

test("workspace edits retain the bound chat and survive reload", async ({
  page,
}) => {
  await page.goto("/");
  const ungrouped = page.getByRole("region", { name: "未分组", exact: true });
  const ungroupedFolder = ungrouped.getByRole("button", {
    name: "未分组",
    exact: true,
  });
  await expect(page.getByTestId("workspace-thread-tree")).toBeVisible();
  await expect(ungrouped).toHaveCount(0);
  await page.getByRole("combobox", { name: "选择项目" }).click();
  await page.getByRole("button", { name: "新建项目" }).click();
  await page.getByLabel("项目名称").fill("目录编辑验收");
  await page.getByRole("button", { name: "创建项目", exact: true }).click();
  const region = page.getByRole("region", {
    name: "目录编辑验收",
    exact: true,
  });
  await expect(region).toBeVisible();
  const action = region.getByRole("button", { name: "目录编辑验收的更多操作" });
  await page.getByRole("textbox", { name: "消息输入框" }).fill("目录编辑会话");
  await page.getByRole("button", { name: "发送消息" }).click();
  await expect(page.getByRole("button", { name: "停止生成" })).toHaveCount(0);
  await page
    .getByRole("heading", { name: "目录编辑会话", exact: true })
    .waitFor();

  await page.mouse.move(900, 100);
  // Sidebar reading is an explicit exception to always-visible object actions.
  await expect(action).toHaveCSS("opacity", "0");
  await region
    .getByRole("button", { name: "目录编辑验收", exact: true })
    .hover();
  await expect(action).toHaveCSS("opacity", "1");
  await page.mouse.move(900, 100);
  await action.focus();
  await expect(action).toHaveCSS("opacity", "1");
  await action.press("Enter");
  await expect(page.getByRole("menuitem")).toHaveCount(2);
  await page.getByRole("menuitem", { name: "重命名" }).click();
  const rename = page.getByRole("dialog", { name: "重命名项目" });
  await expect(rename.getByLabel("项目名称")).toHaveValue("目录编辑验收");
  await rename.getByLabel("项目名称").fill("  目录编辑完成  ");
  await page.route("**/api/v1/workspaces/*", async (route) => {
    if (route.request().method() === "PATCH") {
      await route.fulfill({
        status: 503,
        contentType: "application/json",
        body: "{}",
      });
    } else await route.continue();
  });
  await rename.getByRole("button", { name: "保存" }).click();
  await expect(rename.getByRole("alert")).toContainText("操作失败");
  await page.unroute("**/api/v1/workspaces/*");
  await rename.getByRole("button", { name: "保存" }).click();
  await expect(rename).toHaveCount(0);
  const renamed = page.getByRole("region", {
    name: "目录编辑完成",
    exact: true,
  });
  await renamed.getByRole("button", { name: "目录编辑完成的更多操作" }).click();
  await page.getByRole("menuitem", { name: "删除项目" }).click();
  const remove = page.getByRole("alertdialog", { name: "删除项目" });
  await expect(remove).toContainText("文件夹与会话记录会保留");
  await remove.getByRole("button", { name: "删除项目" }).click();
  await expect(renamed).toHaveCount(0);
  await expect(ungroupedFolder).toBeEnabled();
  await expect(
    ungrouped.getByRole("button", { name: "未分组的更多操作" }),
  ).toHaveCount(0);
  const movedThread = ungrouped.getByRole("button", {
    name: "目录编辑会话",
    exact: true,
  });
  await expect(movedThread).toBeVisible();
  await ungroupedFolder.click();
  await expect(ungroupedFolder).toHaveAttribute("aria-expanded", "false");
  await expect(movedThread).toHaveCount(0);
  await page.reload();
  await expect(ungroupedFolder).toHaveAttribute("aria-expanded", "false");
  await ungroupedFolder.click();
  await movedThread.click();
  await page
    .getByRole("textbox", { name: "消息输入框" })
    .fill("移除后继续对话");
  await expect(page.getByRole("button", { name: "发送消息" })).toBeEnabled();
  await page.getByRole("button", { name: "发送消息" }).click();
  await expect(
    page
      .getByRole("region", { name: "对话区域" })
      .getByText("移除后继续对话", { exact: true }),
  ).toBeVisible();
});
