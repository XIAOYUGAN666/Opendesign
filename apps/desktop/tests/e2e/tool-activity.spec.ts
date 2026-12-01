import { expect, test, type Page } from "@playwright/test";

async function start(page: Page, prompt: string) {
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  const option = page.getByRole("option", { name: "浏览器项目", exact: true });
  const retry = page
    .getByTestId("workspace-preflight-bar")
    .getByRole("button", { name: "重试", exact: true });
  await expect(option.or(retry)).toBeVisible();
  if (await retry.isVisible()) await retry.click();
  await page.getByRole("option", { name: "浏览器项目", exact: true }).click();
  await page.getByRole("textbox", { name: "消息输入框" }).fill(prompt);
  await page.getByRole("button", { name: "发送消息" }).click();
}
const chain = (page: Page) => page.locator('[data-slot="run-activity"]');
const trigger = (page: Page) =>
  page.locator('[data-slot="run-activity"]').getByRole("button").first();
const finalAnswer =
  "OpenDesign deterministic streamed answer for chat verification.";

test("keeps original multiline tool failure details through a reload", async ({
  page,
}) => {
  const prompt = "验证工具活动 原文错误";
  await start(page, prompt);
  const panel = chain(page).locator('[data-slot="tool-fallback-error"]');
  async function showError() {
    await expect(chain(page)).toHaveCount(1);
    const run = trigger(page);
    if ((await run.getAttribute("aria-expanded")) === "false")
      await run.click();
    const group = chain(page).locator('[data-slot="tool-group-trigger"]');
    if (
      (await group.count()) &&
      (await group.getAttribute("aria-expanded")) === "false"
    )
      await group.click();
    const row = chain(page).locator('[data-slot="tool-fallback-trigger"]');
    if ((await row.getAttribute("aria-expanded")) === "false")
      await row.click();
    await expect(panel).toBeVisible();
    expect(await panel.textContent()).toContain(
      "Upstream rejected this call.\nSecond line: <vehicle>.\nAPI key: [REDACTED]",
    );
    await expect(panel).not.toContainText("synthetic-ui-test");
  }
  await expect(page.getByText(finalAnswer, { exact: true })).toBeVisible();
  await showError();
  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: new RegExp(prompt, "u") })
    .click();
  await expect(page.getByText(finalAnswer, { exact: true })).toBeVisible();
  await showError();
});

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
  const group = chain(page).locator('[data-slot="tool-group-trigger"]');
  const groupArrow = group.locator('[data-slot="tool-group-trigger-chevron"]');
  await page.mouse.move(0, 0);
  await expect(groupArrow).toHaveCSS("opacity", "0");
  await group.hover();
  await expect(groupArrow).toHaveCSS("opacity", "1");
  await group.click();
  await page.mouse.move(0, 0);
  await expect(groupArrow).toHaveCSS("opacity", "1");
  const row = chain(page)
    .locator('[data-slot="tool-fallback-trigger"]')
    .first();
  const rowArrow = row.locator('[data-slot="tool-fallback-trigger-chevron"]');
  await expect(
    row.locator('[data-slot="tool-fallback-trigger-label"]'),
  ).toHaveCSS(
    "font-size",
    await group
      .locator('[data-slot="tool-group-trigger-label"]')
      .evaluate((label) => getComputedStyle(label).fontSize),
  );
  await expect(rowArrow).toHaveCSS("width", "12px");
  // An expanded parent must not reveal the chevrons of collapsed child tools.
  await expect(rowArrow).toHaveCSS("opacity", "0");
  await row.hover();
  await expect(rowArrow).toHaveCSS("opacity", "1");
  await row.click();
  await page.mouse.move(0, 0);
  await expect(rowArrow).toHaveCSS("opacity", "1");
  await row.click();
  await page.mouse.move(0, 0);
  await expect(rowArrow).toHaveCSS("opacity", "0");
  await page.keyboard.press("Tab");
  await row.focus();
  await expect(rowArrow).toHaveCSS("opacity", "1");
  await group.click();
  await page.mouse.move(0, 0);
  await expect(groupArrow).toHaveCSS("opacity", "0");
  await group.click();
  await expect(
    chain(page).getByText("fixture tool 1", { exact: true }),
  ).toBeVisible();
  await expect(
    chain(page).getByText("fixture tool 2", { exact: true }),
  ).toBeVisible();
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

test("keeps live shimmer on a manually collapsed tool group and honors reduced motion", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await start(page, "验证工具活动 闪光");
  const group = chain(page).locator('[data-slot="tool-group-trigger"]');
  const label = group.locator('[data-slot="tool-group-trigger-label"]');
  await expect(group).toHaveAttribute("aria-expanded", "true");
  await expect(label).toHaveClass(/shimmer/);
  await expect(
    chain(page).locator('[data-slot="tool-fallback-trigger-label"]').first(),
  ).toHaveClass(/shimmer/);
  await group.click();
  await expect(group).toHaveAttribute("aria-expanded", "false");
  await expect(label).toHaveClass(/shimmer/);
  await expect(label).toHaveCSS("animation-name", "none");
  await expect(page.getByText(finalAnswer, { exact: true })).toBeVisible({
    timeout: 15000,
  });
  await trigger(page).click();
  await expect(group).toHaveAttribute("aria-expanded", "false");
  await expect(label).not.toHaveClass(/shimmer/);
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
    page.getByRole("region", { name: "待确认的操作" }),
  ).toBeVisible();
  await expect(page.locator('[data-slot="approval-card"]')).toHaveCount(1);
  await expect(
    chain(page).locator('[data-slot="tool-group-trigger"]'),
  ).toHaveAttribute("aria-expanded", "true");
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

test("renders and restores an MCP tool image with keyboard zoom", async ({
  page,
}) => {
  await start(page, "验证 MCP 图片预览");
  await expect(
    page.getByText(
      "OpenDesign deterministic streamed answer for chat verification.",
      { exact: true },
    ),
  ).toBeVisible({ timeout: 15_000 });
  await trigger(page).click();
  await chain(page).locator('[data-slot="tool-group-trigger"]').click();

  const capture = chain(page).getByRole("button", {
    name: /Capture viewport/,
  });
  await capture.click();
  const preview = chain(page).getByRole("img", {
    name: "MCP tool result image",
  });
  await expect(preview).toHaveAttribute("src", /^data:image\/png;base64,/);
  await expect(chain(page)).not.toContainText(_viewportBase64Marker());

  const zoomTrigger = chain(page).getByRole("button", {
    name: "放大图片",
  });
  await zoomTrigger.click();
  await expect(page.getByRole("dialog", { name: "图片预览" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog", { name: "图片预览" })).toBeHidden();
  await expect(zoomTrigger).toBeFocused();
  await zoomTrigger.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog", { name: "图片预览" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(zoomTrigger).toBeFocused();

  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: "验证 MCP 图片预览", exact: true })
    .click();
  await trigger(page).click();
  await chain(page).locator('[data-slot="tool-group-trigger"]').click();
  await chain(page)
    .getByRole("button", { name: /Capture viewport/ })
    .click();
  await expect(
    chain(page).getByRole("img", { name: "MCP tool result image" }),
  ).toHaveAttribute("src", /^data:image\/png;base64,/);
});

test("shows the failure reason alone and keeps the later tool result", async ({
  page,
}) => {
  await start(page, "验证图片交付失败后继续");
  await expect(
    page.getByText(
      "OpenDesign deterministic streamed answer for chat verification.",
      { exact: true },
    ),
  ).toBeVisible({ timeout: 15_000 });
  await trigger(page).click();
  const group = chain(page).locator('[data-slot="tool-group-trigger"]');
  if ((await group.getAttribute("aria-expanded")) === "false")
    await group.click();

  const failure = chain(page)
    .locator('[data-slot="tool-fallback-root"]')
    .filter({
      has: page.getByRole("button", { name: /Capture viewport.*失败/ }),
    });
  await expect(
    failure.locator('[data-slot="tool-fallback-error"]'),
  ).toBeVisible();
  await expect(failure).toContainText(
    "The selected model does not support images returned by tools; this image was not sent.",
  );
  await expect(failure.getByText("Viewport capture succeeded.")).toHaveCount(0);
  await expect(
    failure.getByRole("img", { name: "MCP tool result image" }),
  ).toHaveCount(0);
  await expect(
    chain(page).getByRole("button", { name: /Followup/ }),
  ).toBeVisible();
  await expect(
    page.getByText(
      "OpenDesign deterministic streamed answer for chat verification.",
      { exact: true },
    ),
  ).toBeVisible();
  await expect(page.locator("body")).not.toContainText(_viewportBase64Marker());
});

function _viewportBase64Marker() {
  return "iVBORw0KGgoAAAANSUhEUgAA";
}

for (const provider of ["deepseek", "openai"]) {
  test(`${provider} streams Responses reasoning and restores it after completion and reload`, async ({
    page,
  }) => {
    const title = `验证 Responses 流式思考 ${provider}`;
    await start(page, title);
    const reasoning = page.locator('[data-slot="reasoning-trigger"]');
    const label = reasoning.locator('[data-slot="reasoning-trigger-label"]');
    const reasoningText = page.locator('[data-slot="reasoning-text"]');
    // The wire emits another reasoning delta after 500 ms. Observe cumulative
    // reasoning in its actual region; an exact transient token can fall between
    // Playwright's polls even when it was visibly rendered in the trace.
    await expect(reasoningText).toContainText(/^Check(?:\s|$)/u, {
      timeout: 20_000,
    });
    await expect(reasoningText).toBeVisible();
    await expect(label).toHaveText("正在深度思考");
    await expect(label).toHaveClass(/shimmer/);
    await expect(page.getByText("Verified.", { exact: true })).toBeHidden();
    await expect(
      page.getByText("Check the drawing.", { exact: true }),
    ).toBeVisible();
    await expect(page.getByText("Verified.", { exact: true })).toBeVisible({
      timeout: 15_000,
    });
    await trigger(page).click();
    await expect(reasoning).toBeVisible();
    await expect(label).toHaveText("已思考");
    await expect(label).not.toHaveClass(/shimmer/);
    await expect(label).toHaveCSS("font-size", "12px");
    await expect(page.locator('[data-slot="reasoning-root"]')).toHaveCSS(
      "border-top-width",
      "0px",
    );
    const arrow = reasoning.locator('[data-slot="reasoning-trigger-chevron"]');
    await page.mouse.move(0, 0);
    await expect(arrow).toHaveCSS("opacity", "0");
    await reasoning.hover();
    await expect(arrow).toHaveCSS("opacity", "1");
    if ((await reasoning.getAttribute("aria-expanded")) !== "true")
      await reasoning.click();
    await page.mouse.move(0, 0);
    await expect(arrow).toHaveCSS("opacity", "1");
    await page.screenshot({
      path: `test-results/reasoning-simple-${provider}.png`,
    });
    await expect(
      page.getByText("Check the drawing.", { exact: true }),
    ).toBeVisible();
    await page.reload();
    await page
      .getByRole("navigation", { name: "主导航" })
      .getByRole("button", { name: title, exact: true })
      .click();
    await expect(page.getByText("Verified.", { exact: true })).toBeVisible();
    await trigger(page).click();
    await expect(reasoning).toBeVisible();
    if ((await reasoning.getAttribute("aria-expanded")) !== "true")
      await reasoning.click();
    await expect(
      page.getByText("Check the drawing.", { exact: true }),
    ).toBeVisible();
  });
}

test("keeps mixed reasoning commentary and tool groups on a consistent spacing rhythm", async ({
  page,
}) => {
  test.setTimeout(60_000);
  await page.setViewportSize({ width: 1280, height: 1000 });
  await start(page, "验证思维链");
  await expect(page.getByText("完整结论。", { exact: true })).toBeVisible({
    timeout: 25000,
  });
  await trigger(page).click();
  await page.screenshot({
    path: "test-results/activity-spacing-collapsed.png",
    animations: "disabled",
  });
  const group = chain(page).locator('[data-slot="tool-group-trigger"]').first();
  await expect(group).toHaveCSS("height", "32px");
  await expect(group).toContainText(/\d+ 个工具/);
  await group.click();
  const firstReasoning = chain(page)
    .locator('[data-slot="tool-group-root"]')
    .first()
    .locator('[data-slot="reasoning-root"]')
    .first();
  const thinking = firstReasoning.locator('[data-slot="reasoning-trigger"]');
  await expect(thinking).toHaveCSS("height", "24px");
  if ((await thinking.getAttribute("aria-expanded")) === "false")
    await thinking.click();
  await expect(
    firstReasoning.locator('[data-slot="reasoning-content"]'),
  ).toBeVisible();
  expect(
    await firstReasoning
      .locator('[data-slot="reasoning-content"]')
      .evaluate(
        (node) => getComputedStyle(node, "::before").borderInlineStartWidth,
      ),
  ).toBe("1px");
  await page.screenshot({
    path: "test-results/activity-spacing-expanded.png",
    animations: "disabled",
  });
  await chain(page)
    .locator('[data-slot="tool-fallback-trigger"]')
    .first()
    .click();
  await page.screenshot({
    path: "test-results/activity-spacing-detail.png",
    animations: "disabled",
  });
});

test("renders all classified tool details and preserves captured diff after reload", async ({
  page,
}) => {
  test.setTimeout(60_000);
  await page.setViewportSize({ width: 1280, height: 1000 });
  await start(page, "验证分类工具UI");
  await expect(page.getByText(finalAnswer, { exact: true })).toBeVisible({
    timeout: 20000,
  });
  await expect(chain(page)).toHaveAttribute("data-status", "complete");
  if ((await trigger(page).getAttribute("aria-expanded")) === "false")
    await trigger(page).click();
  await expect(trigger(page)).toHaveAttribute("aria-expanded", "true");
  for (const group of await chain(page)
    .locator('[data-slot="tool-group-trigger"]')
    .all()) {
    if ((await group.getAttribute("aria-expanded")) === "false")
      await group.click();
  }
  const firstGroup = chain(page)
    .locator('[data-slot="tool-group-root"]')
    .first();
  await expect(
    firstGroup.locator('[data-slot="tool-group-trigger"]'),
  ).toHaveCSS("height", "32px");
  const childRows = firstGroup.locator('[data-slot="tool-fallback-trigger"]');
  await expect
    .poll(() =>
      childRows.evaluateAll((rows) => {
        const first = rows[0].getBoundingClientRect();
        const second = rows[1].getBoundingClientRect();
        return [first.height, second.height, second.y - first.y];
      }),
    )
    .toEqual([32, 32, 32]);
  for (let i = 0; i < 15; i++) {
    if (i === 12) {
      const task = chain(page).locator(
        '[data-slot="delegation-call"][data-tool-call-id="ui-call-12"]',
      );
      await expect(task).toHaveCount(1);
      await expect(task).toHaveAttribute("data-task-state", "complete");
      await expect(
        task.locator('[data-slot="tool-fallback-trigger"]'),
      ).toContainText("knowledge-researcher");
      continue;
    }
    const call = chain(page).locator(
      `[data-slot="tool-fallback-root"][data-tool-call-id="ui-call-${i}"]`,
    );
    await expect(call).toHaveCount(1);
    const row = call.locator('[data-slot="tool-fallback-trigger"]');
    await expect(
      row.locator('[data-slot="tool-fallback-trigger-icon"]'),
    ).not.toHaveClass(/animate-spin/);
    await row.click();
    await expect(
      call.locator('[data-slot="tool-fallback-content"]'),
    ).toBeVisible();
    await call.screenshot({ path: `test-results/tool-ui-category-${i}.png` });
  }
  await expect(
    chain(page).locator('[data-slot="terminal-block"]'),
  ).toContainText("Model validation completed.");
  await expect(chain(page).locator('[data-slot="code-diff"]')).toContainText(
    "+1",
  );
  await expect(chain(page).locator('[data-slot="code-diff"]')).toContainText(
    "return 2",
  );
  await expect(
    chain(page).getByRole("link", { name: /Tool UI · assistant-ui/ }),
  ).toHaveAttribute("href", "https://www.assistant-ui.com/docs/tools/tool-ui");
  await page.screenshot({
    path: "test-results/tool-ui-classified-light.png",
    fullPage: true,
  });
  await page.emulateMedia({ colorScheme: "dark", reducedMotion: "reduce" });
  await page.getByRole("button", { name: "切换主题", exact: true }).click();
  await page.getByRole("menuitem", { name: "深色", exact: true }).click();
  await expect(page.locator("html")).toHaveClass(/dark/);
  await page.screenshot({
    path: "test-results/tool-ui-classified-dark.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 560, height: 900 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth,
    ),
  ).toBe(false);
  await page.screenshot({
    path: "test-results/tool-ui-classified-narrow.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: "验证分类工具UI", exact: true })
    .click();
  await expect(trigger(page)).toHaveAttribute("aria-expanded", "true");
  const groups = chain(page).locator('[data-slot="tool-group-trigger"]');
  for (const group of await groups.all())
    if ((await group.getAttribute("aria-expanded")) === "false")
      await group.click();
  const edit = chain(page).locator(
    '[data-slot="tool-fallback-root"][data-tool-call-id="ui-call-3"]',
  );
  await edit.locator('[data-slot="tool-fallback-trigger"]').click();
  await expect(edit.locator('[data-slot="code-diff"]')).toContainText(
    "return 2",
  );
});
