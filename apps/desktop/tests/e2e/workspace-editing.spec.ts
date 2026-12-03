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
  await expect(page.getByRole("menuitem")).toHaveText([
    "置顶",
    "打开文件夹",
    "重命名",
    "删除项目",
  ]);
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

test("organizes project chats through the sidebar and permanently deletes a fixture chat", async ({
  page,
}, testInfo) => {
  const source = "侧栏归组起点";
  const target = "侧栏归组目标";
  const title = "侧栏整理验收会话";
  await page.goto("/");
  const projects = page.getByRole("region", { name: "项目", exact: true });
  const projectsToggle = page.getByRole("button", {
    name: "项目",
    exact: true,
  });
  const pinnedToggle = page.getByRole("button", { name: "置顶", exact: true });
  const pinned = page.getByRole("region", { name: "置顶", exact: true });
  await expect(projectsToggle).toBeVisible();
  await expect(pinnedToggle).toHaveCount(0);

  for (const [current, name] of [
    ["选择项目", source],
    [source, target],
  ] as const) {
    await page.getByRole("combobox", { name: current, exact: true }).click();
    await page.getByRole("button", { name: "新建项目" }).click();
    await page.getByLabel("项目名称").fill(name);
    await page.getByRole("button", { name: "创建项目", exact: true }).click();
    await expect(
      projects.getByRole("region", { name, exact: true }),
    ).toBeVisible();
  }

  const sourceFolder = projects.getByRole("region", {
    name: source,
    exact: true,
  });
  const sourceMenu = sourceFolder.getByRole("button", {
    name: `${source}的更多操作`,
  });
  const newChat = sourceFolder.getByRole("button", {
    name: `在${source}中新对话`,
  });
  const newChatBox = (await newChat.boundingBox())!;
  const menuBox = (await sourceMenu.boundingBox())!;
  expect(newChatBox.y).toBe(menuBox.y);
  expect(newChatBox.x + newChatBox.width).toBeLessThan(menuBox.x);
  await sourceFolder.getByRole("button", { name: source, exact: true }).hover();
  await expect(newChat).toHaveCSS("opacity", "1");
  await newChat.click();
  await expect(
    page.getByRole("combobox", { name: source, exact: true }),
  ).toBeVisible();
  await page.getByRole("textbox", { name: "消息输入框" }).fill(title);
  await page.getByRole("button", { name: "发送消息" }).click();
  await expect(
    page.getByRole("heading", { name: title, exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "停止生成" })).toHaveCount(0);
  await expect(sourceFolder.getByRole("button", { name: title })).toBeVisible();

  const openThreadMenu = async (region: typeof sourceFolder) => {
    const chat = region.getByRole("button", { name: title, exact: true });
    await chat.hover();
    await chat
      .locator("xpath=ancestor::li")
      .getByRole("button", { name: "更多操作", exact: true })
      .click();
  };
  const menuItem = (name: string) =>
    page.getByRole("menuitem", { name, exact: true });
  await openThreadMenu(sourceFolder);
  await expect(page.getByRole("menuitem")).toHaveText([
    "置顶",
    "重命名",
    "标记未读",
    "项目",
    "打开文件夹",
    "永久删除",
  ]);
  await menuItem("标记未读").click();
  await expect(
    sourceFolder.getByRole("button", { name: title }),
  ).toHaveAttribute("aria-description", "未读");
  await openThreadMenu(sourceFolder);
  await menuItem("置顶").click();
  await expect(pinned.getByRole("button", { name: title })).toBeVisible();
  await expect(projects.getByRole("button", { name: title })).toHaveCount(0);
  await page
    .getByRole("navigation", { name: "主导航" })
    .screenshot({ path: testInfo.outputPath("sidebar-pinned.png") });

  const toggleWidth = (await projectsToggle.boundingBox())!.width;
  expect(toggleWidth).toBeGreaterThan(180);
  await projectsToggle.click({ position: { x: toggleWidth - 8, y: 12 } });
  await expect(projectsToggle).toHaveAttribute("aria-expanded", "false");
  await expect(pinnedToggle).toHaveAttribute("aria-expanded", "true");
  await pinnedToggle.click();
  await page.reload();
  await expect(pinnedToggle).toHaveAttribute("aria-expanded", "false");
  await expect(projectsToggle).toHaveAttribute("aria-expanded", "false");
  await pinnedToggle.click();
  await projectsToggle.click();
  await expect(pinned.getByRole("button", { name: title })).toHaveAttribute(
    "aria-description",
    "未读",
  );
  await pinned.getByRole("button", { name: title }).click();
  await expect(pinned.getByRole("button", { name: title })).not.toHaveAttribute(
    "aria-description",
  );

  await sourceFolder.getByRole("button", { name: source, exact: true }).hover();
  await sourceMenu.click();
  await menuItem("置顶").click();
  const pinnedSource = pinned.getByRole("region", {
    name: source,
    exact: true,
  });
  await expect(pinnedSource).toBeVisible();
  await expect(sourceFolder).toHaveCount(0);
  await pinnedSource.getByRole("button", { name: source, exact: true }).hover();
  await pinnedSource
    .getByRole("button", { name: `${source}的更多操作` })
    .click();
  await menuItem("取消置顶").click();

  await openThreadMenu(pinned);
  await menuItem("项目").hover();
  await menuItem(target).click();
  await openThreadMenu(pinned);
  await menuItem("取消置顶").click();
  await expect(pinnedToggle).toHaveCount(0);
  const targetFolder = projects.getByRole("region", {
    name: target,
    exact: true,
  });
  const targetToggle = targetFolder.getByRole("button", {
    name: target,
    exact: true,
  });
  if ((await targetToggle.getAttribute("aria-expanded")) === "false")
    await targetToggle.click();
  await expect(targetFolder.getByRole("button", { name: title })).toBeVisible();

  await openThreadMenu(targetFolder);
  await menuItem("项目").press("ArrowRight");
  await menuItem("移出项目").click();
  const ungrouped = projects.getByRole("region", {
    name: "未分组",
    exact: true,
  });
  await expect(ungrouped.getByRole("button", { name: title })).toBeVisible();
  await openThreadMenu(ungrouped);
  await menuItem("永久删除").click();
  const confirm = page.getByRole("alertdialog", { name: "永久删除对话" });
  const deleted = page.waitForResponse(
    (response) =>
      response.request().method() === "DELETE" &&
      /\/threads\/[^/]+$/u.test(new URL(response.url()).pathname),
  );
  await confirm.getByRole("button", { name: "确认删除" }).click();
  expect((await deleted).ok()).toBe(true);
  await expect(confirm).toHaveCount(0);
  await page.reload();
  await expect(projectsToggle).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "今天我能帮你做什么？" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: title, exact: true }),
  ).toHaveCount(0);
});
