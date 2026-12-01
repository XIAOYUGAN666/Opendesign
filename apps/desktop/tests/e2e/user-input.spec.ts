import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";

test.skip(
  process.env.USER_INPUT_E2E_FIXTURE !== "1",
  "Use the dedicated user input fixture.",
);

async function start(page: Page, text: string) {
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page.getByRole("option", { name: "浏览器项目" }).click();
  const composer = page.getByRole("textbox", { name: "消息输入框" });
  await composer.fill(text);
  await composer.press("Enter");
  return page.getByRole("region", { name: "问题" });
}

test("waiting question resumes through the official browser runtime", async ({
  page,
}) => {
  const card = await start(page, "同步提问");
  await expect(card).toBeVisible();
  const composer = page.getByRole("textbox", { name: "消息输入框" });
  const shell = page.locator('[data-slot="aui-composer-shell"]');
  await expect(composer).toBeVisible();
  await expect(shell).toHaveAttribute("data-layout", "compact");
  await composer.fill("恢复后保留的草稿");
  await composer.press("Enter");
  await expect(card).toBeVisible();
  await expect(composer).toHaveText("恢复后保留的草稿");
  await expect(page.getByRole("button", { name: "结束任务" })).toBeVisible();
  await card.getByRole("radio", { name: "轴网 A" }).click();
  await expect(card.getByRole("radio", { name: "轴网 A" })).toBeChecked();
  await card.getByRole("button", { name: "发送回答" }).click();
  await expect(card).not.toBeVisible();
  await expect(shell).toHaveAttribute("data-layout", "expanded");
  await expect(composer).toHaveText("恢复后保留的草稿");
  await expect(page.locator('[data-slot="user-input-history"]')).toContainText(
    "轴网 A",
  );
  await expect(page.getByText("会话已收到回复")).toBeVisible();
});

test("asynchronous question accepts a reply after independent work", async ({
  page,
}) => {
  const card = await start(page, "异步提问");
  await expect(card).toBeVisible();
  await expect(page.getByText("独立检查已完成")).toBeVisible();
  await card
    .getByRole("textbox", { name: "自由回答：请选择基准轴网" })
    .fill("使用现场轴网");
  await card.getByRole("button", { name: "发送回答" }).click();
  await expect(card).not.toBeVisible();
  await expect(page.getByText("会话已收到回复")).toBeVisible();
});
