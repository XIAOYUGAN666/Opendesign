import { expect, test } from "@playwright/test";

test("immediate send feedback, locked process, approval card and settled answer form one stable turn", async ({
  page,
}, testInfo) => {
  test.setTimeout(60_000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  let release!: () => void;
  const admission = new Promise<void>((resolve) => {
    release = resolve;
  });
  let starts = 0;
  let responses = 0;
  await page.route("**/threads/*/commands", async (route) => {
    const body = route.request().postDataJSON();
    if (body?.method === "run.start") {
      starts++;
      await admission;
    }
    if (body?.method === "input.respond") responses++;
    await route.continue();
  });
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page.getByRole("option", { name: "浏览器项目", exact: true }).click();
  await page
    .getByRole("textbox", { name: "消息输入框" })
    .fill("phase6 工具审批 完整运行流程");
  await page.getByRole("button", { name: "发送消息" }).click();
  const activity = page.locator('[data-slot="run-activity"]');
  try {
    // The run request is deliberately held: feedback must not wait for the server or model.
    await expect(activity).toHaveCount(1);
    await expect(activity).toHaveAttribute("data-status", "thinking");
    await expect(activity).toContainText("正在思考");
    await expect(activity.locator(".shimmer")).toBeVisible();
    await page.waitForTimeout(2200);
    await expect(activity).toContainText("正在思考");
    await expect(activity).not.toContainText(/已处理|\d+秒/u);
    await expect(activity.getByRole("separator")).toHaveCount(1);
    await expect(activity.getByRole("button")).toHaveCount(0);
    expect(
      await activity.evaluate((element) =>
        element.previousElementSibling?.getAttribute("data-role"),
      ),
    ).toBe("user");
    await page.screenshot({ path: testInfo.outputPath("01-sent.png") });
  } finally {
    release();
  }
  await expect(
    page.getByRole("region", { name: "待确认的操作" }),
  ).toBeVisible();
  await expect(activity).toHaveAttribute("data-status", "requires-action");
  await expect(activity.locator("ol")).toBeVisible();
  // A non-modal composer pane leaves the real tool disclosure accessible.
  // Decision buttons still belong exclusively to the composer approval owner.
  await expect(
    activity.getByRole("button", { name: /等待审批/u }),
  ).toBeVisible();
  await expect(
    activity.getByRole("button", { name: /拒绝|允许/u }),
  ).toHaveCount(0);
  expect(
    await activity.evaluate((element) =>
      element.previousElementSibling?.getAttribute("data-role"),
    ),
  ).toBe("user");
  await page.screenshot({ path: testInfo.outputPath("02-human-approval.png") });
  await page.setViewportSize({ width: 1024, height: 768 });
  await page.emulateMedia({ colorScheme: "dark" });
  const dialog = page.getByRole("region", { name: "待确认的操作" });
  const bounds = await dialog.boundingBox();
  expect(bounds!.x).toBeGreaterThanOrEqual(0);
  expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(1024);
  expect(bounds!.y + bounds!.height).toBeLessThanOrEqual(768);
  await page.screenshot({
    path: testInfo.outputPath("03-narrow-dark-approval.png"),
  });
  await page.getByRole("button", { name: "允许一次", exact: true }).click();
  await expect(dialog).toHaveCount(0);
  await expect(activity).toHaveAttribute("data-status", "complete", {
    timeout: 15_000,
  });
  const disclosure = activity.getByRole("button", { name: /用时/u });
  await expect(disclosure).toHaveAttribute("aria-expanded", "false");
  const answer = page.getByText(
    "OpenDesign deterministic streamed answer for chat verification.",
    { exact: true },
  );
  await expect(answer).toBeVisible();
  expect(
    await answer.evaluate((element) =>
      element.closest('[data-slot="run-activity"]'),
    ),
  ).toBeNull();
  await expect(page.getByRole("textbox", { name: "消息输入框" })).toBeEnabled();
  expect(starts).toBe(1);
  expect(responses).toBe(1);
  expect(errors).toEqual([]);
  await page.screenshot({ path: testInfo.outputPath("04-complete.png") });
  await disclosure.click();
  await expect(activity.locator("ol")).toBeVisible();
  await expect(answer).toBeVisible();
});

test("streams the answer outside the folded process before the final classification arrives", async ({
  page,
}, testInfo) => {
  test.setTimeout(60_000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page.getByRole("option", { name: "浏览器项目", exact: true }).click();
  await page
    .getByRole("textbox", { name: "消息输入框" })
    .fill("验证工具活动 验证流式最终回答");
  await page.getByRole("button", { name: "发送消息" }).click();
  const activity = page.locator('[data-slot="run-activity"]');
  await expect(
    activity.locator('[data-slot="tool-group-trigger"]'),
  ).toBeVisible();
  await expect(activity).toHaveAttribute("data-status", "running");
  const first = page.getByText("最终回答的第一段。", { exact: true });
  await expect(first).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("最终回答的第二段。")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "停止生成" })).toBeVisible();
  await expect(activity).toHaveAttribute("data-status", "answering");
  await expect(
    activity.getByRole("button", { name: /已处理/u }),
  ).toHaveAttribute("aria-expanded", "false");
  await activity.evaluate((element) => {
    const observed: string[] = [];
    (
      element as HTMLElement & { observedStatuses?: string[] }
    ).observedStatuses = observed;
    new MutationObserver(() => {
      observed.push(element.getAttribute("data-status") ?? "");
    }).observe(element, { attributes: true, attributeFilter: ["data-status"] });
  });
  expect(
    await first.evaluate((node) => node.closest('[data-slot="run-activity"]')),
  ).toBeNull();
  await page.screenshot({
    path: testInfo.outputPath("05-answer-streaming.png"),
  });
  await expect(
    page.getByText("最终回答的第一段。最终回答的第二段。", { exact: true }),
  ).toBeVisible({ timeout: 15_000 });
  await expect(activity).toHaveAttribute("data-status", "complete");
  await expect(activity.getByRole("button", { name: /用时/u })).toHaveAttribute(
    "aria-expanded",
    "false",
  );
  const observedStatuses = await activity.evaluate(
    (element) =>
      (element as HTMLElement & { observedStatuses?: string[] })
        .observedStatuses ?? [],
  );
  expect(observedStatuses).toContain("complete");
  expect(observedStatuses).not.toContain("incomplete");
  await expect(page.getByText("状态待确认")).toHaveCount(0);
  expect(errors).toEqual([]);
});

test("keeps the final answer and elapsed time visible when an end record is missing", async ({
  page,
}) => {
  test.setTimeout(60_000);
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page.getByRole("option", { name: "浏览器项目", exact: true }).click();
  await page
    .getByRole("textbox", { name: "消息输入框" })
    .fill("验证工具活动 验证流式最终回答 无结束记录");
  await page.getByRole("button", { name: "发送消息" }).click();
  const activity = page.locator('[data-slot="run-activity"]');
  await expect(
    page.getByText("最终回答的第一段。", { exact: true }),
  ).toBeVisible({ timeout: 20_000 });
  await expect(activity).toHaveAttribute("data-status", "answering");
  await expect(
    page.getByText("最终回答的第一段。最终回答的第二段。", { exact: true }),
  ).toBeVisible({ timeout: 15_000 });
  await expect(activity).toHaveAttribute("data-status", "incomplete");
  await expect(
    activity.getByRole("button", { name: /用时.*\d+秒/u }),
  ).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByText("状态待确认")).toHaveCount(0);
});
