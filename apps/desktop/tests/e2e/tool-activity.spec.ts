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
const chain = (page: Page) => page.locator('[data-slot="run-activity"]');
const trigger = (page: Page) =>
  page.locator('[data-slot="run-activity"]').getByRole("button").first();
const finalAnswer =
  "OpenDesign deterministic streamed answer for chat verification.";

test("persists official grouped tools and keeps the answer outside", async ({
  page,
}) => {
  await start(page, "验证工具活动");
  await expect(chain(page)).toHaveCount(1);
  await expect(page.getByText(finalAnswer, { exact: true })).toBeVisible({
    timeout: 15_000,
  });
  await expect(trigger(page)).toHaveAttribute("aria-expanded", "false");
  await trigger(page).click();
  await chain(page).locator('[data-slot="tool-group-trigger"]').click();
  await expect(chain(page).getByText("fixture_tool_1")).toBeVisible();
  await expect(chain(page).getByText("fixture_tool_2")).toBeVisible();
  expect(
    await page
      .getByText(finalAnswer, { exact: true })
      .evaluate((node) => node.closest('[data-slot="run-activity"]')),
  ).toBeNull();
  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: "验证工具活动", exact: true })
    .click();
  await expect(trigger(page)).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByText(finalAnswer, { exact: true })).toBeVisible();
});

test("uses only the standalone approval card and resumes the same grouped process", async ({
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
  await expect(chain(page)).toHaveAttribute("data-status", "requires-action");
  await expect(
    page.getByRole("dialog", { name: "审批工具操作" }),
  ).toBeVisible();
  await expect(page.locator('[data-slot="approval-card"]')).toHaveCount(1);
  await expect(
    chain(page).getByRole("button", { name: /拒绝|允许/u }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "拒绝", exact: true }).click();
  await expect(page.locator('[data-slot="approval-card"]')).toHaveCount(0);
  expect(responses).toHaveLength(1);
  await expect(page.getByText(finalAnswer, { exact: true })).toBeVisible({
    timeout: 15_000,
  });
  await expect(trigger(page)).toHaveAttribute("aria-expanded", "false");
});

test("does not fabricate completion after cancellation", async ({ page }) => {
  await start(page, "验证工具活动 取消");
  // Immediate feedback can precede admission. This scenario cancels an actual
  // admitted tool run, rather than a request that has not reached the server.
  await expect(
    chain(page).locator('[data-slot="tool-group-trigger"]'),
  ).toBeVisible();
  await expect(chain(page)).toHaveAttribute("data-status", "running");
  await page.getByRole("button", { name: "停止生成" }).click();
  await expect(chain(page)).not.toHaveAttribute("data-status", "complete");
  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: /验证工具活动 取消/u })
    .click();
  await expect(chain(page)).not.toHaveAttribute("data-status", "complete");
});

test("keeps the active process open and collapses it automatically on completion", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await start(page, "验证思维链");
  await expect(chain(page)).toHaveAttribute("data-status", "running");
  await expect(chain(page).getByRole("button", { name: /已处理/ })).toHaveCount(
    0,
  );
  await expect(
    chain(page).getByText("I'll check the current Rhino document state.", {
      exact: true,
    }),
  ).toBeVisible();
  await expect(page.getByText("最终回复第一段。", { exact: true })).toBeVisible(
    { timeout: 30_000 },
  );
  await expect(chain(page)).toHaveAttribute("data-status", "complete");
  await expect(trigger(page)).toHaveAttribute("aria-expanded", "false");
  expect(
    await page
      .getByText("最终回复第一段。", { exact: true })
      .evaluate((node) => node.closest('[data-slot="run-activity"]')),
  ).toBeNull();
  await trigger(page).focus();
  await page.keyboard.press("Enter");
  await expect(trigger(page)).toHaveAttribute("aria-expanded", "true");
  expect(errors).toEqual([]);
});
