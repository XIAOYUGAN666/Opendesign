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
  const process = page.locator('[data-slot="aui_chain-of-thought"]').first();
  const outer = process.locator('[data-slot="aui_chain-of-thought-trigger"]');
  await expect(outer).toBeVisible({ timeout: 30_000 });
  if ((await outer.getAttribute("aria-expanded")) === "false")
    await outer.click();
  await process.locator('[data-slot="tool-group-trigger"]').click();
  return process;
}

test("real task-child stream shows a subagent card and grounded parent citation", async ({
  page,
}) => {
  await ask(page, "知识库成功");

  await expect(page.getByRole("button", { name: /查看引用 E1/u })).toBeVisible({
    timeout: 30_000,
  });
  const timeline = await expandTask(page);
  const child = timeline.locator(
    'section[aria-label="知识库研究员子代理活动"]',
  );
  await expect(child).toHaveCount(1);
  await expect(child.getByText("已完成", { exact: true })).toBeVisible();
  await expect(child.getByText("知识库研究员 · 子代理")).toBeVisible();
  await child.getByRole("button").click();
  await expect(child.getByText(/search_knowledge/u)).toBeVisible();

  const citation = page.getByRole("button", { name: /查看引用 E1/u });
  await expect(citation).toBeVisible();
  await citation.click();
  await expect(page.locator('article[aria-label^="E1 ·"]')).toBeFocused();
  expect(
    await citation.evaluate((node) =>
      node.closest('[data-slot="aui_chain-of-thought"]'),
    ),
  ).toBeNull();
  await expect(
    page.getByText(/AgentHandoff|dataBase64|physical_searches/u),
  ).toHaveCount(0);

  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: /知识库成功/u })
    .click();
  await expect(
    page.getByRole("button", { name: /查看引用 E1/u }),
  ).toBeVisible();
  await expandTask(page);
  await expect(timeline.getByText("知识库研究员 · 子代理")).toBeVisible();
  await expect(timeline.getByText("已完成", { exact: true })).toBeVisible();
});

test("partial evidence keeps its limitation and a resolvable citation", async ({
  page,
}) => {
  await ask(page, "知识库部分");
  await expect(
    page.getByText("限制：合成图片证据缺失。", { exact: false }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(
    page.getByRole("button", { name: /查看引用 E1/u }),
  ).toBeVisible();
  await expect(page.locator('article[aria-label^="E1 ·"]')).toHaveCount(1);
});

test("no-evidence task cannot turn an unsupported answer into a citation", async ({
  page,
}) => {
  await ask(page, "知识库无证据");
  await expect(
    page.getByText("知识库中未找到可引用的证据，无法给出可靠结论。", {
      exact: true,
    }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("button", { name: /查看引用 E1/u })).toHaveCount(
    0,
  );
  const timeline = await expandTask(page);
  await expect(timeline.getByText("知识库研究员 · 子代理")).toBeVisible();
  await expect(timeline.getByText("已完成", { exact: true })).toBeVisible();
});

test("stop leaves the child stopped and never invents a terminal citation", async ({
  page,
}) => {
  await ask(page, "知识库取消");
  const timeline = await expandTask(page);
  const child = timeline.locator(
    'section[aria-label="知识库研究员子代理活动"]',
  );
  await expect(child).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: "停止生成" }).click();
  await expect(child.getByText("已停止", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /查看引用 E1/u })).toHaveCount(
    0,
  );
  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: /知识库取消/u })
    .click();
  await expect(page.getByRole("button", { name: /查看引用 E1/u })).toHaveCount(
    0,
  );
  await expect(
    page.getByText("合成跨度为 12 米 [E1]。", { exact: true }),
  ).toHaveCount(0);
});

test("failed research is not presented as a successful completed child", async ({
  page,
}) => {
  await ask(page, "知识库失败");
  await expect(
    page.getByText("无法验证知识库引用，暂不提供结论。", { exact: true }),
  ).toBeVisible({ timeout: 30_000 });
  const timeline = await expandTask(page);
  const child = timeline.locator(
    'section[aria-label="知识库研究员子代理活动"]',
  );
  await expect(child.getByText("检索失败", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /查看引用 E1/u })).toHaveCount(
    0,
  );
  await expect(
    page.getByText(/qdrant_unavailable|physical_searches|dataBase64/u),
  ).toHaveCount(0);
});

test("official regenerate starts a fresh knowledge task and a new snapshot", async ({
  page,
}) => {
  await ask(page, "知识库成功 重新生成");
  const cards = page.locator('section[aria-label="知识库引用证据"]');
  await expect(cards).toHaveCount(1, { timeout: 30_000 });
  const firstSnapshot = await cards
    .first()
    .getAttribute("data-knowledge-snapshot");
  expect(firstSnapshot).toMatch(/^[0-9a-f]{64}$/u);
  await page.getByRole("button", { name: "Refresh", exact: true }).click();
  await expect
    .poll(
      async () => {
        const snapshots = await cards.evaluateAll((nodes) =>
          nodes.map((node) => node.getAttribute("data-knowledge-snapshot")),
        );
        return snapshots.filter(
          (value) => value !== firstSnapshot && value !== null,
        ).length;
      },
      { timeout: 30_000 },
    )
    .toBe(1);
  await expect(page.getByText(/dataBase64|qdrant_unavailable/u)).toHaveCount(0);
});

test("invented parent citation becomes a terminal safe failure in the live UI", async ({
  page,
}) => {
  await ask(page, "知识库错误引用");
  await expect(
    page.getByText("无法验证知识库引用，暂不提供结论。", { exact: true }),
  ).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(/合成跨度为 12 米 \[E2\]/u)).toHaveCount(0);
  await expect(page.getByRole("button", { name: /查看引用 E2/u })).toHaveCount(
    0,
  );
});

test("320px CJK query keeps the child disclosure and citation keyboard-accessible", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 760 });
  await ask(page, "知识库成功 " + "很长的工程问题ABC-123。".repeat(28));
  await expect(page.getByRole("button", { name: /查看引用 E1/u })).toBeVisible({
    timeout: 30_000,
  });
  const timeline = await expandTask(page);
  const child = timeline.locator(
    'section[aria-label="知识库研究员子代理活动"]',
  );
  const disclosure = child.getByRole("button");
  await disclosure.focus();
  await page.keyboard.press("Enter");
  await expect(disclosure).toHaveAttribute("aria-expanded", "true");
  await expect(child.getByText(/search_knowledge/u)).toBeVisible();
  await page.getByRole("button", { name: /查看引用 E1/u }).click();
  await expect(page.locator('article[aria-label^="E1 ·"]')).toBeFocused();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth + 2,
    ),
  ).toBe(true);
});

test("twelve long evidence cards stay resolvable without horizontal overflow", async ({
  page,
}) => {
  await page.setViewportSize({ width: 320, height: 760 });
  await ask(page, "知识库多证据");
  const cards = page.locator('section[aria-label="知识库引用证据"] article');
  await expect(cards).toHaveCount(12, { timeout: 30_000 });
  await page.getByRole("button", { name: /查看引用 E12/u }).click();
  await expect(cards.last()).toBeFocused();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth + 2,
    ),
  ).toBe(true);
});
