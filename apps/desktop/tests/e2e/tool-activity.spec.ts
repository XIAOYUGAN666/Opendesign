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
    name: /Used tool: fixture_capture_viewport/,
  });
  await capture.click();
  const preview = chain(page).getByRole("img", {
    name: "MCP tool result image",
  });
  await expect(preview).toHaveAttribute("src", /^data:image\/png;base64,/);
  await expect(chain(page)).not.toContainText(_viewportBase64Marker());

  const zoomTrigger = chain(page).getByRole("button", {
    name: "Click to zoom image",
  });
  await zoomTrigger.click();
  await expect(
    page.getByRole("dialog", { name: "Zoomed image" }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog", { name: "Zoomed image" })).toBeHidden();
  await expect(zoomTrigger).toBeFocused();
  await zoomTrigger.focus();
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("dialog", { name: "Zoomed image" }),
  ).toBeVisible();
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
    .getByRole("button", { name: /Used tool: fixture_capture_viewport/ })
    .click();
  await expect(
    chain(page).getByRole("img", { name: "MCP tool result image" }),
  ).toHaveAttribute("src", /^data:image\/png;base64,/);
});

test("shows a media delivery error, the captured image, and the later tool result", async ({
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
  await chain(page).locator('[data-slot="tool-group-trigger"]').click();

  await chain(page)
    .getByRole("button", { name: /Failed tool: fixture_capture_viewport/ })
    .click();
  await expect(chain(page).getByText("Error:")).toBeVisible();
  await expect(
    chain(page).getByText(
      "The selected model does not support images returned by tools; this image was not sent.",
    ),
  ).toBeVisible();
  await expect(
    chain(page).getByText("Viewport capture succeeded."),
  ).toBeVisible();
  await expect(
    chain(page).getByRole("img", { name: "MCP tool result image" }),
  ).toHaveAttribute("src", /^data:image\/png;base64,/);
  await expect(
    chain(page).getByRole("button", { name: /Used tool: fixture_followup/ }),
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
    await expect(page.getByText("Check", { exact: true })).toBeVisible({
      timeout: 20_000,
    });
    await expect(page.getByText("Verified.", { exact: true })).toBeHidden();
    await expect(
      page.getByText("Check the drawing.", { exact: true }),
    ).toBeVisible();
    await expect(page.getByText("Verified.", { exact: true })).toBeVisible({
      timeout: 15_000,
    });
    await trigger(page).click();
    const reasoning = page.locator('[data-slot="reasoning-trigger"]');
    await expect(reasoning).toBeVisible();
    if ((await reasoning.getAttribute("aria-expanded")) !== "true")
      await reasoning.click();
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
