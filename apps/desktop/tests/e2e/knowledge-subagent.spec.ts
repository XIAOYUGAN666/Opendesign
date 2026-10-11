import { expect, test } from "@playwright/test";

async function ask(page: import("@playwright/test").Page, prompt: string) {
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page.getByRole("option", { name: "浏览器项目", exact: true }).click();
  await page.getByRole("textbox", { name: "消息输入框" }).fill(prompt);
  await page.getByRole("button", { name: "发送消息" }).click();
}

async function expandTask(page: import("@playwright/test").Page) {
  const process = page.locator('[data-slot="run-activity"]').first();
  const outer = process.getByRole("button").first();
  await expect(outer).toBeVisible({ timeout: 30_000 });
  if ((await outer.getAttribute("aria-expanded")) === "false")
    await outer.click();
  const card = process.locator('[data-slot="task-card"]').first();
  await expect(card).toBeVisible();
  return card;
}
const citation = (page: import("@playwright/test").Page) =>
  page.getByRole("button", { name: /查看来源 · /u });
const sources = (page: import("@playwright/test").Page) =>
  page.locator('section[aria-label="来源"] article');

test("native task transcript, formal return and parent sources survive reload", async ({
  page,
}) => {
  await ask(page, "知识库成功");
  await expect(citation(page)).toBeVisible({ timeout: 30_000 });
  const card = await expandTask(page);
  await expect(page.locator('[data-slot="task-card"]')).toHaveCount(1);
  await card.getByRole("button").first().click();
  await card
    .getByRole("button", { name: /1 tool call/u })
    .first()
    .click();
  await expect(
    card.getByText("search_knowledge", { exact: true }),
  ).toBeVisible();
  await citation(page).click();
  await expect(sources(page).first()).toBeFocused();
  expect(
    await citation(page).evaluate((node) =>
      node.closest('[data-slot="run-activity"]'),
    ),
  ).toBeNull();
  await expect(page.getByText(/dataBase64|physical_searches/u)).toHaveCount(0);
  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: /知识库成功/u })
    .click();
  await expect(citation(page)).toBeVisible();
  await expandTask(page);
});

test("partial evidence retains its limitation and source", async ({ page }) => {
  await ask(page, "知识库部分");
  await expect(
    page.getByText("限制：合成图片证据缺失。", { exact: false }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(citation(page)).toBeVisible();
  await expect(sources(page)).toHaveCount(1);
});

test("no evidence is a business result with no invented sources", async ({
  page,
}) => {
  await ask(page, "知识库无证据");
  await expect(
    page.getByText("知识库中未找到可引用的证据，无法给出可靠结论。", {
      exact: true,
    }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(citation(page)).toHaveCount(0);
  await expandTask(page);
});

test("cancellation never invents a completed root or terminal source", async ({
  page,
}) => {
  await ask(page, "知识库取消");
  await expandTask(page);
  await page.getByRole("button", { name: "停止生成" }).click();
  await expect(page.locator('[data-slot="run-activity"]')).not.toHaveAttribute(
    "data-status",
    "complete",
  );
  await expect(citation(page)).toHaveCount(0);
});

test("handled service failure remains a safe business return", async ({
  page,
}) => {
  await ask(page, "知识库失败");
  await expect(
    page.getByText("无法验证知识库引用，暂不提供结论。", { exact: true }),
  ).toBeVisible({ timeout: 30_000 });
  const card = await expandTask(page);
  await expect(card.getByText(/"outcome":"failed"/u)).toBeVisible();
  await expect(citation(page)).toHaveCount(0);
  await expect(
    page.getByText(/qdrant_unavailable|physical_searches|dataBase64/u),
  ).toHaveCount(0);
});

test("rejected parent candidate never appears in the live UI", async ({
  page,
}) => {
  await ask(page, "知识库错误引用");
  await expect(
    page.getByText("无法验证知识库引用，暂不提供结论。", { exact: true }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(/:invented/u)).toHaveCount(0);
  await expect(citation(page)).toHaveCount(0);
});

test("320px source cards remain keyboard accessible without overflow", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 760 });
  await ask(page, "知识库多证据 " + "很长的工程问题ABC-123。".repeat(28));
  await expect(sources(page)).toHaveCount(12, { timeout: 30_000 });
  const last = citation(page).last();
  await last.focus();
  await page.keyboard.press("Enter");
  await expect(sources(page).last()).toBeFocused();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth + 2,
    ),
  ).toBe(true);
});

test("a nonknowledge standard child needs no frontend discovery or renderer change", async ({
  page,
}) => {
  await ask(page, "通用检查任务");
  await expect(page.getByText("通用检查已完成", { exact: true })).toBeVisible({
    timeout: 30_000,
  });
  const card = await expandTask(page);
  await card.getByRole("button").first().click();
  await card.getByRole("button", { name: /Reasoning/u }).click();
  await expect(card.getByText("公开检查过程", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("button", { name: /1 task done/u }),
  ).toBeVisible();
});
