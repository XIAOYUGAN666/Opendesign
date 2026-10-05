import { expect, test, type Page } from "@playwright/test";

async function start(page: Page, prompt: string) {
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page.getByRole("option", { name: "浏览器项目", exact: true }).click();
  await page.getByRole("textbox", { name: "消息输入框" }).fill(prompt);
  await page.getByRole("button", { name: "发送消息" }).click();
}

test("persists one completed tool timeline and keeps the answer outside", async ({
  page,
}) => {
  await start(page, "验证工具活动");
  const timeline = page.locator('[data-slot="tool-timeline"]');
  await expect(timeline).toHaveCount(1);
  await expect(
    timeline.getByRole("button", { name: /正在/u }),
  ).toBeVisible();
  await expect(
    page.locator('[data-slot="aui_assistant-thinking-status"]'),
  ).toContainText(/正在运行/u);
  await expect(timeline.getByRole("button", { name: /已完成/u })).toBeVisible({
    timeout: 15_000,
  });
  await timeline.getByRole("button", { name: /已完成/u }).click();
  await expect(timeline.getByText("fixture_tool_1")).toBeVisible();
  await expect(timeline.getByText("fixture_tool_2")).toBeVisible();
  await expect(
    page.getByText(
      "OpenDesign deterministic streamed answer for chat verification.",
      { exact: true },
    ),
  ).toBeVisible();
  expect(
    await page
      .getByText(
        "OpenDesign deterministic streamed answer for chat verification.",
        { exact: true },
      )
      .evaluate((node) => node.closest('[data-slot="tool-timeline"]')),
  ).toBeNull();
  const label = await timeline
    .getByRole("button", { name: /已完成/u })
    .innerText();
  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: /验证工具活动/u })
    .click();
  expect(
    await page
      .locator('[data-slot="tool-timeline"]')
      .getByRole("button", { name: /已完成/u })
      .innerText(),
  ).toBe(label);
});

test("uses only the standalone approval card for a pending tool", async ({
  page,
}) => {
  const responses: unknown[] = [];
  page.on("request", (request) => {
    if (
      request.url().endsWith("/commands") &&
      request.postDataJSON()?.method === "input.respond"
    )
      responses.push(request.postDataJSON());
  });
  await start(page, "phase6 工具审批");
  await expect(page.getByRole("button", { name: /等待审批/u })).toBeVisible();
  await expect(page.locator('[data-slot="approval-card"]')).toHaveCount(1);
  const timeline = page.locator('[data-slot="tool-timeline"]');
  await expect(
    timeline.getByRole("button", { name: /拒绝|允许/u }),
  ).toHaveCount(0);
  await expect(
    page.locator('[data-slot="aui_assistant-thinking-status"]'),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "拒绝", exact: true }).click();
  await expect(page.locator('[data-slot="approval-card"]')).toHaveCount(0);
  expect(responses).toHaveLength(1);
  await expect(timeline.getByRole("button", { name: /已完成/u })).toBeVisible({
    timeout: 15_000,
  });
  await timeline.getByRole("button", { name: /已完成/u }).click();
  await expect(timeline.getByText("fixture_tool_1")).toBeVisible();
});

test("does not fabricate a completed status after cancellation", async ({
  page,
}) => {
  await start(page, "验证工具活动 取消");
  await expect(page.getByRole("button", { name: /正在/u })).toBeVisible();
  await page.getByRole("button", { name: "停止生成" }).click();
  await expect(page.getByRole("button", { name: /已完成/u })).toHaveCount(0);
  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: /验证工具活动 取消/u })
    .click();
  await expect(page.getByRole("button", { name: /已完成/u })).toHaveCount(0);
});
