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

async function toolDetails(
  card: import("@playwright/test").Locator,
  name: string,
) {
  const trigger = card.getByRole("button").first();
  // An official discovery record enables the scoped detail view. Assert its
  // actual tool record separately; parent completion is not transcript readiness.
  await expect(trigger).toBeEnabled({ timeout: 30_000 });
  if ((await trigger.getAttribute("aria-expanded")) === "false")
    await trigger.click();
  const entry = card.locator('[data-slot="tool-fallback-root"]').filter({
    has: card.page().getByText(name, { exact: true }),
  });
  await expect(entry).toBeVisible({ timeout: 30_000 });
  const parentCallId = await card.getAttribute("data-tool-call-id");
  const childCallId = await entry
    .locator("..")
    .getAttribute("data-tool-call-id");
  expect(parentCallId).toBeTruthy();
  expect(childCallId).toBeTruthy();
  expect(childCallId).not.toBe(parentCallId);
  const toolTrigger = entry.locator('[data-slot="tool-fallback-trigger"]');
  if ((await toolTrigger.getAttribute("aria-expanded")) === "false")
    await toolTrigger.click();
  return entry;
}

test("native task transcript, formal return and parent sources survive reload", async ({
  page,
}) => {
  test.setTimeout(60_000);
  const prompt = `知识库成功 执行过程 ${test.info().repeatEachIndex}`;
  await ask(page, prompt);
  const card = await expandTask(page);
  const taskCallId = await card.getAttribute("data-tool-call-id");
  await expect(page.locator('[data-slot="task-card"]')).toHaveCount(1);
  const search = await toolDetails(card, "search_knowledge");
  await expect(
    search.locator('[data-slot="tool-fallback-args"]'),
  ).toContainText("知识库成功 执行过程");
  await expect(page.getByRole("button", { name: "停止生成" })).toBeVisible();
  const release = await page.request.post(
    "http://127.0.0.1:8124/__fixture__/knowledge-response",
    {
      headers: { Authorization: `Bearer ${"e".repeat(64)}` },
    },
  );
  expect(release.ok()).toBe(true);
  await expect(citation(page)).toBeVisible({ timeout: 30_000 });
  await expect(
    search.locator('[data-slot="tool-fallback-result"]'),
  ).toContainText("合成跨度为 12 米", { timeout: 30_000 });
  const childCallId = await search
    .locator("..")
    .getAttribute("data-tool-call-id");
  await expect(card.locator('[data-slot="task-card-result"]')).toContainText(
    `"search_tool_call_id":"${childCallId}"`,
  );
  const draft = await toolDetails(card, "KnowledgeResearchDraft");
  await expect(draft.locator('[data-slot="tool-fallback-args"]')).toContainText(
    "cited_source_ids",
  );
  await expect(
    draft.locator('[data-slot="tool-fallback-result"]'),
  ).toContainText("validated", { timeout: 30_000 });
  await expect(card).toContainText('"outcome":"answered"');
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
    .getByRole("button", { name: prompt, exact: true })
    .click();
  await expect(citation(page)).toBeVisible();
  const restored = await expandTask(page);
  await expect(restored).toHaveAttribute("data-tool-call-id", taskCallId!);
  const restoredSearch = await toolDetails(restored, "search_knowledge");
  await expect(
    restoredSearch.locator('[data-slot="tool-fallback-args"]'),
  ).toContainText("知识库成功 执行过程");
  await expect(
    restoredSearch.locator('[data-slot="tool-fallback-result"]'),
  ).toContainText("合成跨度为 12 米", { timeout: 30_000 });
  await toolDetails(restored, "KnowledgeResearchDraft");
});

test("partial evidence retains its limitation and source", async ({ page }) => {
  await ask(page, "知识库部分");
  await expect(
    page.getByText("限制：合成图片证据缺失。", { exact: false }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(citation(page)).toBeVisible();
  await expect(sources(page)).toHaveCount(1);
});

for (const restored of [false, true]) {
  test(`knowledge tool arguments and returns ${restored ? "after history hydration" : "after completion"}`, async ({
    page,
  }) => {
    test.setTimeout(60_000);
    const prompt = `${restored ? "知识库成功 历史恢复" : "知识库成功 完成记录"} ${test.info().repeatEachIndex}`;
    await ask(page, prompt);
    await expect(citation(page)).toBeVisible({ timeout: 30_000 });
    if (restored) {
      const original = await expandTask(page);
      const taskCallId = await original.getAttribute("data-tool-call-id");
      await page.reload();
      await page
        .getByRole("navigation", { name: "主导航" })
        .getByRole("button", { name: prompt, exact: true })
        .click();
      await expect(citation(page)).toBeVisible();
      const hydrated = await expandTask(page);
      await expect(hydrated).toHaveAttribute("data-tool-call-id", taskCallId!);
    }
    const card = await expandTask(page);
    const search = await toolDetails(card, "search_knowledge");
    await expect(
      search.locator('[data-slot="tool-fallback-args"]'),
    ).toContainText(JSON.stringify({ query: prompt }));
    await expect(
      search.locator('[data-slot="tool-fallback-result"]'),
    ).toContainText("合成跨度为 12 米", { timeout: 30_000 });
    const childCallId = await search
      .locator("..")
      .getAttribute("data-tool-call-id");
    await expect(card.locator('[data-slot="task-card-result"]')).toContainText(
      `"search_tool_call_id":"${childCallId}"`,
    );
    const draft = await toolDetails(card, "KnowledgeResearchDraft");
    await expect(
      draft.locator('[data-slot="tool-fallback-args"]'),
    ).toContainText("cited_source_ids");
    await expect(
      draft.locator('[data-slot="tool-fallback-result"]'),
    ).toContainText("validated", { timeout: 30_000 });
    await expect(card).toContainText('"outcome":"answered"');
  });
}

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
  test.setTimeout(60_000);
  await ask(page, "知识库失败");
  await expect(
    page.getByText("无法验证知识库引用，暂不提供结论。", { exact: true }),
  ).toBeVisible({ timeout: 30_000 });
  const card = await expandTask(page);
  const search = await toolDetails(card, "search_knowledge");
  await expect(
    search.locator('[data-slot="tool-fallback-args"]'),
  ).toContainText("知识库失败");
  await expect(
    search.locator('[data-slot="tool-fallback-result"]'),
  ).toContainText("暂不提供结论", { timeout: 30_000 });
  await expect(search.locator("..")).toHaveAttribute("data-tool-error", "true");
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
  test.setTimeout(60_000);
  await ask(page, "通用检查任务");
  await expect(page.getByText("通用检查已完成", { exact: true })).toBeVisible({
    timeout: 30_000,
  });
  const card = await expandTask(page);
  const inspection = await toolDetails(card, "inspect_material");
  await expect(
    inspection.locator('[data-slot="tool-fallback-result"]'),
  ).toContainText("状态正常", { timeout: 30_000 });
  await expect(card.getByText("公开检查过程", { exact: true })).toBeVisible();
  await expect(
    inspection.locator('[data-slot="tool-fallback-args"]'),
  ).toContainText("合成木材");
  await expect(
    inspection.locator('[data-slot="tool-fallback-result"]'),
  ).toContainText("状态正常", { timeout: 30_000 });
  await expect(
    page.getByRole("button", { name: /1 task done/u }),
  ).toBeVisible();
});

test("three same-name native tasks keep their actual tool records isolated", async ({
  page,
}) => {
  await ask(page, "知识库并发");
  await expect(citation(page)).toHaveCount(3, { timeout: 30_000 });
  await expandTask(page);
  const cards = page.locator('[data-slot="task-card"]');
  await expect(cards).toHaveCount(3);
  for (let index = 0; index < 3; index++) {
    const entry = await toolDetails(cards.nth(index), "search_knowledge");
    await expect(
      entry.locator('[data-slot="tool-fallback-args"]'),
    ).toContainText(`知识库并发 ${index}`);
    await expect(
      entry.locator('[data-slot="tool-fallback-result"]'),
    ).toContainText("合成跨度为 12 米", { timeout: 30_000 });
    await toolDetails(cards.nth(index), "KnowledgeResearchDraft");
  }
  await expect(
    page.getByRole("button", { name: /3 tasks done/u }),
  ).toBeVisible();
});
