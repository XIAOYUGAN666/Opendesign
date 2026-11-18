import { expect, test } from "@playwright/test";
import type { Locator, Page } from "@playwright/test";

async function selectBrowserWorkspace(page: Page) {
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page
    .locator('[role="option"]')
    .filter({ has: page.getByText("浏览器项目", { exact: true }) })
    .click();
}

async function expectHoverReading(
  title: Locator,
  container: Locator,
  page: Page,
  width: string,
) {
  await container.evaluate((element, size) => {
    element.style.width = size;
  }, width);
  await expect(title).toHaveCSS("white-space", "nowrap");
  await expect(title).toHaveCSS("text-overflow", "ellipsis");
  expect(
    await title.evaluate(
      (element) => element.scrollWidth > element.clientWidth,
    ),
  ).toBe(true);
  await title.hover();
  await expect(title).toHaveCSS("text-overflow", "clip");
  await expect
    .poll(() =>
      title.evaluate((element) => {
        const translation = new DOMMatrixReadOnly(
          getComputedStyle(element).transform,
        ).m41;
        return element.scrollWidth - element.clientWidth + translation;
      }),
    )
    .toBeLessThanOrEqual(1);
  await page.mouse.move(0, 0);
  await expect(title).toHaveCSS("transform", "none");
  await expect(title).toHaveCSS("text-overflow", "ellipsis");
  await container.evaluate((element) => element.style.removeProperty("width"));
}

test("streams the plan and restores it through thread switching and page reload", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1315, height: 900 });
  await page.goto("/");
  await selectBrowserWorkspace(page);
  const composer = page.getByRole("textbox", { name: "消息输入框" });
  const trigger = page.getByRole("button", { name: /^(查看|收起)任务列表/u });
  const list = page.getByRole("list", { name: "任务列表" });
  await expect(trigger).toHaveCount(0);
  await composer.fill("验证任务列表 A");
  await page.getByRole("button", { name: "发送消息" }).click();
  await expect(trigger).toHaveAccessibleName("收起任务列表，1/3 项已完成");
  await expect(list.getByRole("listitem")).toHaveCount(3);
  await expect(list.locator('[aria-current="step"]')).toContainText(
    "检查荷载组合",
  );
  await trigger.click();
  await expect(trigger).toHaveText(/检查荷载组合/u);
  const summary = await trigger.evaluate((button) => {
    const titleId = button.getAttribute("aria-describedby");
    const title = titleId ? document.getElementById(titleId) : null;
    if (!title) throw new Error("Missing current task summary");
    button.style.width = "120px";
    const style = getComputedStyle(title);
    const result = {
      whiteSpace: style.whiteSpace,
      textOverflow: style.textOverflow,
      clipped: title.scrollWidth > title.clientWidth,
    };
    button.style.removeProperty("width");
    return result;
  });
  expect(summary).toEqual({
    whiteSpace: "nowrap",
    textOverflow: "ellipsis",
    clipped: true,
  });
  await expect(trigger.locator('[data-slot="spinner"]')).toBeVisible();
  await expect(trigger).toHaveAccessibleName("查看任务列表，3/3 项已完成", {
    timeout: 15000,
  });
  await expect(trigger.locator('[data-slot="spinner"]')).toHaveCount(0);

  await trigger.focus();
  await page.keyboard.press("Enter");
  await expect(list).toBeVisible();
  await expect(list.getByText("复核结果", { exact: true })).toHaveCSS(
    "text-decoration-line",
    "none",
  );
  await expect(list).not.toContainText("rev");
  await page.keyboard.press("Escape");
  await expect(list).toBeHidden();
  await expect(trigger).toBeFocused();

  const navigation = page.getByRole("navigation", { name: "主导航" });
  await trigger.click();
  await navigation
    .getByRole("button", { name: "新对话", exact: true })
    .and(navigation.locator('[data-slot="sidebar-menu-button"]'))
    .click();
  await expect(trigger).toHaveCount(0);
  await expect(list).toHaveCount(0);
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
  await expect(trigger).toHaveAccessibleName("收起任务列表，3/3 项已完成");
  await expect(list).toBeVisible();

  await page.reload();
  await navigation.getByRole("button", { name: /验证任务列表 A/u }).click();
  await expect(trigger).toHaveAccessibleName("收起任务列表，3/3 项已完成");
  await expect(list.getByRole("listitem")).toHaveCount(3);
});

test("centers the inline card and scroll control above the composer", async ({
  page,
}) => {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  await page.emulateMedia({ colorScheme: "light" });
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
    name: "收起任务列表，3/3 项已完成",
  });
  await expect(trigger).toBeVisible({ timeout: 15000 });
  const viewport = page.locator('[data-slot="aui_thread-viewport"]');
  await viewport.evaluate((element) =>
    element.scrollTo({ top: 0, behavior: "instant" }),
  );
  const scroll = page.getByRole("button", { name: "回到底部" });
  await expect(scroll).toBeVisible();
  const card = page.locator('[data-slot="todo-list-card"]');
  const todoBox = (await card.boundingBox())!;
  const scrollBox = (await scroll.boundingBox())!;
  const composerBox = (await composer
    .locator("xpath=ancestor::form")
    .boundingBox())!;
  const center = (box: { x: number; width: number }) => box.x + box.width / 2;
  expect(todoBox.width / composerBox.width).toBeCloseTo(0.9, 3);
  expect(Math.abs(center(todoBox) - center(composerBox))).toBeLessThanOrEqual(
    1,
  );
  expect(Math.abs(center(scrollBox) - center(composerBox))).toBeLessThanOrEqual(
    1,
  );
  expect(scrollBox.y + scrollBox.height).toBeLessThan(todoBox.y);
  expect(composerBox.y - (todoBox.y + todoBox.height)).toBeCloseTo(4);
  await page.screenshot({
    path: "output/playwright/todo-list-wide.png",
    animations: "disabled",
  });

  await page.setViewportSize({ width: 520, height: 740 });
  await expect(trigger).toBeVisible();
  const narrowCard = (await card.boundingBox())!;
  const narrowComposer = (await composer
    .locator("xpath=ancestor::form")
    .boundingBox())!;
  expect(narrowCard.x).toBeGreaterThanOrEqual(0);
  expect(narrowCard.x + narrowCard.width).toBeLessThanOrEqual(520);
  expect(narrowCard.width / narrowComposer.width).toBeCloseTo(0.9, 3);
  expect(
    Math.abs(center(narrowCard) - center(narrowComposer)),
  ).toBeLessThanOrEqual(1);
  expect(narrowComposer.y - (narrowCard.y + narrowCard.height)).toBeCloseTo(4);
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(page.locator("html")).toHaveClass(/\bdark\b/u);
  await expect(card).toBeVisible();
  await page.screenshot({
    path: "output/playwright/todo-list-narrow.png",
    animations: "disabled",
  });
  expect(pageErrors).toEqual([]);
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
    name: /^(查看|收起)任务列表，1\/3/u,
  });
  await expect(trigger).toBeVisible();
  await page.getByRole("button", { name: "停止生成" }).click();
  await trigger.click();
  const card = page.locator('[data-slot="todo-list-card"]');
  await expect(card.getByRole("status")).toHaveText(/^(未完成|更新中断)$/u);
  await expect(trigger).toContainText("检查荷载组合");
  await expect(trigger.locator('[data-slot="spinner"]')).toHaveCount(0);
  await expectHoverReading(
    trigger.getByText("检查荷载组合", { exact: true }),
    trigger,
    page,
    "120px",
  );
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
  await expect(card.getByRole("status")).toHaveText("更新中断");
  await expect(card.getByRole("listitem")).toHaveCount(3);
});

test("shows at most six rows of a long plan and scrolls within the card", async ({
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
    name: "收起任务列表，43/43 项已完成",
  });
  await expect(trigger).toBeVisible({ timeout: 15000 });
  const region = page.getByRole("region", { name: "任务列表内容" });
  await expect(region.getByRole("listitem")).toHaveCount(43);
  const geometry = await region.evaluate((element) => ({
    height: element.clientHeight,
    scrollHeight: element.scrollHeight,
    top: element.getBoundingClientRect().top,
    bottom: element.getBoundingClientRect().bottom,
    visibleCount: [...element.querySelectorAll("li")].filter(
      (row) =>
        row.getBoundingClientRect().top >=
          element.getBoundingClientRect().top &&
        row.getBoundingClientRect().bottom <=
          element.getBoundingClientRect().bottom + 0.5,
    ).length,
  }));
  expect(geometry.scrollHeight).toBeGreaterThan(geometry.height);
  expect(geometry.top).toBeGreaterThanOrEqual(0);
  expect(geometry.bottom).toBeLessThanOrEqual(740);
  expect(geometry.visibleCount).toBe(6);
  const firstRow = region.getByRole("listitem").first();
  await expectHoverReading(
    firstRow.getByText("读取模型", { exact: true }),
    firstRow,
    page,
    "66px",
  );
  await trigger.focus();
  await page.keyboard.press("Tab");
  await expect(region).toBeFocused();
  await page.keyboard.press("End");
  await expect
    .poll(() =>
      region.evaluate(
        (element) =>
          element.scrollHeight - element.clientHeight - element.scrollTop,
      ),
    )
    .toBeLessThanOrEqual(1);
  await page.keyboard.press("Escape");
  await expect(region).toBeHidden();
  await expect(
    page.getByRole("button", { name: "查看任务列表，43/43 项已完成" }),
  ).toBeFocused();
});
