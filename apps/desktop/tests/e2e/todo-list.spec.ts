import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";

async function selectBrowserWorkspace(page: Page) {
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page
    .locator('[role="option"]')
    .filter({ has: page.getByText("浏览器项目", { exact: true }) })
    .click();
}

test("streams the plan and restores it through thread switching and page reload", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1315, height: 900 });
  await page.goto("/");
  await selectBrowserWorkspace(page);
  const composer = page.getByRole("textbox", { name: "消息输入框" });
  const trigger = page.getByRole("button", { name: /^查看任务列表/u });
  const popup = page.getByRole("dialog", { name: "任务列表" });
  await expect(trigger).toHaveCount(0);
  await composer.fill("验证任务列表 A");
  await page.getByRole("button", { name: "发送消息" }).click();
  await expect(trigger).toHaveAccessibleName("查看任务列表，1/3 项已完成");
  await trigger.hover();
  await expect(popup).toBeVisible();
  await popup.getByText("检查荷载组合", { exact: true }).hover();
  await expect(popup).toBeVisible();
  await expect(popup.getByRole("listitem")).toHaveCount(3);
  await expect(trigger).toHaveAccessibleName("查看任务列表，3/3 项已完成", {
    timeout: 15000,
  });
  await expect(popup.getByText("复核结果", { exact: true })).toHaveClass(
    /line-through/u,
  );
  await expect(popup).not.toContainText("rev");

  await composer.click();
  await expect(popup).toBeHidden();
  await trigger.focus();
  await page.keyboard.press("Enter");
  await expect(popup).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(popup).toBeHidden();
  await expect(trigger).toBeFocused();

  const navigation = page.getByRole("navigation", { name: "主导航" });
  await trigger.click();
  await navigation
    .getByRole("button", { name: "新对话", exact: true })
    .and(navigation.locator('[data-slot="sidebar-menu-button"]'))
    .click();
  await expect(trigger).toHaveCount(0);
  await expect(popup).toHaveCount(0);
  await selectBrowserWorkspace(page);
  await composer.fill("普通问题 B");
  await page.getByRole("button", { name: "发送消息" }).click();
  await expect(
    page.getByText(
      "OpenDesign deterministic streamed answer for chat verification.",
      {
        exact: true,
      },
    ),
  ).toBeVisible({ timeout: 15000 });
  await expect(page.getByRole("button", { name: "停止生成" })).toHaveCount(0, {
    timeout: 15000,
  });
  await expect(trigger).toHaveCount(0);
  await navigation.getByRole("button", { name: /验证任务列表 A/u }).click();
  await expect(trigger).toHaveAccessibleName("查看任务列表，3/3 项已完成");
  await expect(popup).toHaveCount(0);

  await page.reload();
  await navigation.getByRole("button", { name: /验证任务列表 A/u }).click();
  await expect(trigger).toHaveAccessibleName("查看任务列表，3/3 项已完成");
  await trigger.click();
  await expect(popup.getByRole("listitem")).toHaveCount(3);
});

test("anchors the plan to the left of the centered scroll control and fits a narrow viewport", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1315, height: 900 });
  await page.goto("/");
  await selectBrowserWorkspace(page);
  const composer = page.getByRole("textbox", { name: "消息输入框" });
  const longPrompt = [
    "验证任务列表 布局",
    ...Array.from({ length: 100 }, (_, i) => `布局验证 ${i}`),
  ].join("\n");
  await composer.fill(longPrompt);
  await page.getByRole("button", { name: "发送消息" }).click();
  const trigger = page.getByRole("button", {
    name: "查看任务列表，3/3 项已完成",
  });
  await expect(trigger).toBeVisible({ timeout: 15000 });
  const viewport = page.locator('[data-slot="aui_thread-viewport"]');
  await viewport.evaluate((element) =>
    element.scrollTo({ top: 0, behavior: "instant" }),
  );
  const scroll = page.getByRole("button", { name: "Scroll to bottom" });
  await expect(scroll).toBeVisible();
  const todoBox = (await trigger.boundingBox())!;
  const scrollBox = (await scroll.boundingBox())!;
  const composerBox = (await composer
    .locator("xpath=ancestor::form")
    .boundingBox())!;
  expect(todoBox.x + todoBox.width).toBeLessThan(scrollBox.x);
  expect(
    Math.abs(
      scrollBox.x +
        scrollBox.width / 2 -
        (composerBox.x + composerBox.width / 2),
    ),
  ).toBeLessThanOrEqual(2);
  await trigger.click();
  const popup = page.getByRole("dialog", { name: "任务列表" });
  await expect(popup).toBeVisible();
  await page.screenshot({
    path: "output/playwright/todo-list-wide.png",
    animations: "disabled",
  });

  await page.keyboard.press("Escape");
  await page.setViewportSize({ width: 520, height: 740 });
  await expect(trigger).toBeVisible();
  await trigger.click();
  await expect(popup).toBeVisible();
  const popupBox = (await popup.boundingBox())!;
  expect(popupBox.x).toBeGreaterThanOrEqual(0);
  expect(popupBox.x + popupBox.width).toBeLessThanOrEqual(520);
  await page.screenshot({
    path: "output/playwright/todo-list-narrow.png",
    animations: "disabled",
  });
});

test("keeps the unfinished plan visible after stop and a failed run", async ({
  page,
}) => {
  await page.goto("/");
  await selectBrowserWorkspace(page);
  const composer = page.getByRole("textbox", { name: "消息输入框" });
  await composer.fill("验证任务列表 取消");
  await page.getByRole("button", { name: "发送消息" }).click();
  const trigger = page.getByRole("button", {
    name: "查看任务列表，1/3 项已完成",
  });
  await expect(trigger).toBeVisible();
  await page.getByRole("button", { name: "停止生成" }).click();
  await trigger.click();
  const popup = page.getByRole("dialog", { name: "任务列表" });
  await expect(popup.getByRole("status")).toHaveText("未完成");
  await expect(
    popup.getByText("检查荷载组合", { exact: true }),
  ).not.toHaveClass(/line-through/u);
  await page.keyboard.press("Escape");
  await expect(popup).toBeHidden();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: "新对话", exact: true })
    .and(page.locator('[data-slot="sidebar-menu-button"]'))
    .click();
  await selectBrowserWorkspace(page);
  await composer.fill("验证任务列表 保留中断文本");
  await page.getByRole("button", { name: "发送消息" }).click();
  await expect(trigger).toBeVisible();
  await expect(page.getByRole("button", { name: "停止生成" })).toHaveCount(0, {
    timeout: 15000,
  });
  await trigger.click();
  await expect(popup.getByRole("status")).toHaveText("更新中断");
  await expect(popup.getByRole("listitem")).toHaveCount(3);
});

test("scrolls the complete long plan inside the floating window", async ({
  page,
}) => {
  await page.setViewportSize({ width: 520, height: 740 });
  await page.goto("/");
  await selectBrowserWorkspace(page);
  await page
    .getByRole("textbox", { name: "消息输入框" })
    .fill("验证任务列表 长任务列表");
  await page.getByRole("button", { name: "发送消息" }).click();
  const trigger = page.getByRole("button", {
    name: "查看任务列表，43/43 项已完成",
  });
  await expect(trigger).toBeVisible({ timeout: 15000 });
  await trigger.click();
  const popup = page.getByRole("dialog", { name: "任务列表" });
  await expect(popup.getByRole("listitem")).toHaveCount(43);
  const geometry = await popup.evaluate((element) => ({
    height: element.clientHeight,
    scrollHeight: element.scrollHeight,
    top: element.getBoundingClientRect().top,
    bottom: element.getBoundingClientRect().bottom,
  }));
  expect(geometry.scrollHeight).toBeGreaterThan(geometry.height);
  expect(geometry.top).toBeGreaterThanOrEqual(0);
  expect(geometry.bottom).toBeLessThanOrEqual(740);
  await popup
    .getByText("复核步骤 40", { exact: true })
    .scrollIntoViewIfNeeded();
  await expect(
    popup.getByText("复核步骤 40", { exact: true }),
  ).toBeInViewport();
});
