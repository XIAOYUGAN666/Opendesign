import { expect, test, type Page } from "@playwright/test";
async function ask(page: Page, prompt: string) {
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page.getByRole("option", { name: "浏览器项目", exact: true }).click();
  await page.getByRole("textbox", { name: "消息输入框" }).fill(prompt);
  await page.getByRole("button", { name: "发送消息" }).click();
}
async function choose(page: Page, index = 0) {
  await page.getByRole("button", { name: /个子智能体$/u }).click();
  const list = page.getByRole("list", { name: "子智能体调用" });
  await list.getByRole("button").nth(index).click();
  return page.getByRole("complementary", { name: "子智能体会话" });
}
test("readonly shared child transcript, unique entry and history reload", async ({
  page,
}) => {
  test.setTimeout(60000);
  await page.setViewportSize({ width: 1440, height: 900 });
  const prompt = "知识库成功 执行过程 侧栏";
  await ask(page, prompt);
  const sidebar = await choose(page);
  await expect(sidebar.getByText("只读", { exact: true })).toHaveCount(0);
  await expect(
    sidebar.locator('[data-slot="aui_thread-viewport"]'),
  ).toBeVisible({ timeout: 30000 });
  await expect(sidebar.getByRole("textbox")).toHaveCount(0);
  await expect(
    sidebar.getByRole("button", {
      name: /发送|停止生成|重新生成|批准|拒绝|模型/u,
    }),
  ).toHaveCount(0);
  await expect(
    sidebar.getByRole("tab", { name: "子智能体", selected: true }),
  ).toBeVisible();
  await expect(
    sidebar.getByRole("button", { name: /个子智能体/u }),
  ).toHaveCount(0);
  const mainTask = page
    .getByRole("region", { name: "对话区域" })
    .locator('[data-slot="delegation-call"]');
  await expect(mainTask).toHaveAttribute("data-task-state", "running");
  await expect(
    mainTask.locator('xpath=ancestor::*[@data-slot="run-activity"]'),
  ).toHaveCount(1);
  await expect(
    mainTask
      .locator('xpath=ancestor::*[@data-slot="tool-group-root"]')
      .getByRole("button", { name: /子智能体 · 1 个任务/ }),
  ).toBeVisible();
  await expect(mainTask).not.toContainText("调用子智能体 ·");
  await expect(
    sidebar.locator('[data-slot="tool-group-trigger"]').first(),
  ).toBeVisible();
  const taskId = await mainTask.getAttribute("data-tool-call-id");
  expect(taskId).toBeTruthy();
  const release = await page.request.post(
    "http://127.0.0.1:8124/__fixture__/knowledge-response",
    { headers: { Authorization: `Bearer ${"e".repeat(64)}` } },
  );
  expect(release.ok()).toBe(true);
  await expect(
    page
      .getByRole("region", { name: "对话区域" })
      .getByRole("button", { name: "停止生成" }),
  ).toHaveCount(0, { timeout: 30000 });
  await expect(mainTask).toHaveCount(1);
  await expect(mainTask).toHaveAttribute("data-tool-call-id", taskId!);
  await expect(mainTask).toHaveAttribute("data-task-state", "complete");
  await expect(sidebar).toContainText("12 米", { timeout: 30000 });
  const layout = await sidebar.evaluate((panel) => {
    const content = panel.querySelector('[data-slot="aui_thread-content"]');
    const outer = panel.getBoundingClientRect();
    const inner = content?.getBoundingClientRect();
    return (
      !!inner && inner.left >= outer.left - 1 && inner.right <= outer.right + 1
    );
  });
  expect(layout).toBe(true);
  await expect(sidebar.locator('[data-slot="run-activity"]')).toBeVisible();
  const settledActivity = sidebar.locator('[data-slot="run-activity"]');
  const activityToggle = settledActivity.getByRole("button", { name: /用时/ });
  await expect(activityToggle).toHaveAttribute("aria-expanded", "false");
  await activityToggle.click();
  await expect(settledActivity.getByText(/使用了工具/)).toBeVisible();
  await activityToggle.click();
  await page.getByRole("button", { name: "关闭子智能体标签" }).click();
  await expect(sidebar).toHaveCount(0);
  await choose(page);
  await expect(sidebar).toContainText("12 米");
  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: prompt, exact: true })
    .click();
  await expect(page.getByRole("button", { name: "1 个子智能体" })).toBeVisible({
    timeout: 30000,
  });
  await choose(page);
  await expect(
    page
      .getByRole("region", { name: "对话区域" })
      .getByRole("button", { name: "停止生成" }),
  ).toHaveCount(0, { timeout: 30000 });
  await expect(sidebar).toContainText("12 米", { timeout: 30000 });
  await page.screenshot({
    path: test.info().outputPath("subagent-sidebar-wide.png"),
    fullPage: true,
    animations: "disabled",
  });
  await page.setViewportSize({ width: 1024, height: 768 });
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.screenshot({
    path: test.info().outputPath("subagent-sidebar-narrow.png"),
    fullPage: true,
    animations: "disabled",
  });
  await page.getByRole("button", { name: "关闭子智能体标签" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ colorScheme: "dark" });
  await choose(page);
  await expect(page.getByRole("dialog")).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: test.info().outputPath("subagent-sidebar-mobile-dark.png"),
    fullPage: true,
    animations: "disabled",
  });
  await page.getByRole("button", { name: "关闭子智能体标签" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
});
test("three concurrent calls and later turns stay separate", async ({
  page,
}) => {
  test.setTimeout(60000);
  await page.setViewportSize({ width: 1920, height: 1080 });
  await ask(page, "知识库并发");
  await expect(page.getByRole("button", { name: "3 个子智能体" })).toBeVisible({
    timeout: 30000,
  });
  await page.request.post(
    "http://127.0.0.1:8124/__fixture__/knowledge-response",
    { headers: { Authorization: `Bearer ${"e".repeat(64)}` } },
  );
  for (let i = 0; i < 3; i++) {
    const sidebar = await choose(page, i);
    await expect(
      page
        .getByRole("region", { name: "对话区域" })
        .getByRole("button", { name: "停止生成" }),
    ).toHaveCount(0, { timeout: 30000 });
    await expect(sidebar).toContainText("12 米", { timeout: 30000 });
    await page.getByRole("button", { name: "关闭子智能体标签" }).click();
  }
  await page.getByRole("textbox", { name: "消息输入框" }).fill("通用检查任务");
  await page.getByRole("button", { name: "发送消息" }).click();
  await expect(page.getByRole("button", { name: "4 个子智能体" })).toBeVisible({
    timeout: 30000,
  });
  const sidebar = await choose(page, 3);
  await expect(sidebar).toContainText("通用检查已完成", { timeout: 30000 });
  await expect(sidebar).not.toContainText("12 米");
  await page.getByRole("button", { name: "关闭子智能体标签" }).click();
  await choose(page, 0);
  await expect(sidebar).toContainText("12 米", { timeout: 30000 });
  await expect(sidebar).not.toContainText("通用检查已完成");
  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: "知识库并发", exact: true })
    .click();
  await expect(page.getByRole("button", { name: "4 个子智能体" })).toBeVisible({
    timeout: 30000,
  });
  await choose(page, 0);
  await expect(sidebar).toContainText("12 米", { timeout: 30000 });
  await expect(sidebar).not.toContainText("通用检查已完成");
});

test("parent cancellation stops presentation clocks without a child write control", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await ask(page, "知识库成功 取消");
  await expect(page.getByRole("button", { name: "1 个子智能体" })).toBeVisible({
    timeout: 30000,
  });
  const sidebar = await choose(page);
  await expect(sidebar.getByRole("button", { name: "停止生成" })).toHaveCount(
    0,
  );
  await page
    .getByRole("region", { name: "对话区域" })
    .getByRole("button", { name: "停止生成" })
    .click();
  await expect(page.getByRole("button", { name: "停止生成" })).toHaveCount(0);
  await page.getByRole("button", { name: "关闭子智能体标签" }).click();
  await page.getByRole("button", { name: "1 个子智能体" }).click();
  await expect(
    page.getByRole("list", { name: "子智能体调用" }),
  ).not.toContainText("运行中");
});
