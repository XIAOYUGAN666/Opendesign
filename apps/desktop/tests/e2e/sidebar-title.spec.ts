import { expect, test } from "@playwright/test";

test("sidebar titles reveal actions immediately and read once to the end", async ({
  page,
}, testInfo) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await page.getByRole("combobox", { name: "选择项目" }).click();
  await page.getByRole("button", { name: "新建项目" }).click();
  const name = "这是一个需要流动阅读的长项目标题直到最后一个字";
  await page.getByLabel("项目名称").fill(name);
  await page.getByRole("button", { name: "创建项目", exact: true }).click();
  const region = page.getByRole("region", { name, exact: true });
  const title = region.locator("[data-sidebar-title]").first();
  const action = region.getByRole("button", { name: `${name}的更多操作` });
  await page.mouse.move(900, 100);
  await expect(title).toHaveAttribute("data-overflow", "true");
  await expect(title).toHaveCSS("text-overflow", "clip");
  await expect(title).not.toHaveCSS("mask-image", "none");
  await expect(action).toHaveCSS("opacity", "0");
  await page.screenshot({ path: testInfo.outputPath("title-idle.png") });
  await title.hover();
  await expect(title).toHaveAttribute("data-phase", "reading");
  await expect(action).toHaveCSS("opacity", "1");
  await expect(title).toHaveAttribute("data-phase", "complete", {
    timeout: 20000,
  });
  await expect(action).toHaveCSS("opacity", "1");
  await page.screenshot({ path: testInfo.outputPath("title-complete.png") });
  const dimensions = await title.evaluate((element) => ({
    distance: element.firstElementChild!.scrollWidth - element.clientWidth,
    x: new DOMMatrixReadOnly(
      getComputedStyle(element.firstElementChild!).transform,
    ).m41,
  }));
  expect(dimensions.x).toBeCloseTo(-dimensions.distance, 0);
  await action.hover();
  await expect(title).toHaveAttribute("data-phase", "complete");
  await action.click();
  await expect(page.getByRole("menuitem", { name: "重命名" })).toBeVisible();
  await page.keyboard.press("Escape");
  await page.mouse.move(900, 100);
  await expect(title).toHaveAttribute("data-phase", "idle");
  await action.focus();
  await expect(action).toHaveCSS("opacity", "1");
  await page.keyboard.press("Tab");
  await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "dark" });
  await page.setViewportSize({ width: 800, height: 700 });
  await title.hover();
  await expect(title).toHaveAttribute("data-phase", "complete");
  await expect(action).toHaveCSS("opacity", "1");
  await page.screenshot({
    path: testInfo.outputPath("title-dark-reduced.png"),
  });
  await page.emulateMedia({ reducedMotion: "no-preference" });
  const conversation = "这是一个需要流动阅读的长会话标题直到最后一个字";
  await page.getByRole("textbox", { name: "消息输入框" }).fill(conversation);
  await page.getByRole("button", { name: "发送消息" }).click();
  const conversationTitle = region
    .locator("[data-sidebar-title]")
    .filter({ hasText: conversation });
  await expect(conversationTitle).toHaveAttribute("data-overflow", "true");
  const conversationAction = region.getByRole("button", {
    name: "更多操作",
    exact: true,
  });
  await page.mouse.move(700, 100);
  await page
    .getByRole("heading", { name: conversation, exact: true })
    .waitFor();
  await conversationTitle.hover();
  await expect(conversationTitle).toHaveAttribute("data-phase", "reading");
  await expect(conversationAction).toHaveCSS("opacity", "1");
  await expect(conversationTitle).toHaveAttribute("data-phase", "complete", {
    timeout: 20000,
  });
  await expect(conversationAction).toHaveCSS("opacity", "1");
  await page.screenshot({
    path: testInfo.outputPath("conversation-complete.png"),
  });
  expect(errors).toEqual([]);
});
