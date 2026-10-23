import { expect, test } from "@playwright/test";

const FULL_ANSWER =
  "OpenDesign deterministic streamed answer for chat verification.";

test("browser development mode loads history and streams through the explicit Agent Server", async ({
  page,
}) => {
  await page.goto("/");

  const conversation = page.getByRole("region", { name: "对话区域" });
  const composer = page.getByRole("textbox", { name: "消息输入框" });
  const sendButton = page.getByRole("button", { name: "发送消息" });
  const navigation = page.getByRole("navigation", { name: "主导航" });

  await expect(composer).toBeEnabled();
  await expect(
    page.getByText("Desktop 收到了无效的 Agent Server lifecycle 响应。"),
  ).toHaveCount(0);

  await expect(page.getByRole("combobox", { name: "选择项目" })).toBeVisible();
  await page.getByRole("combobox", { name: "选择项目" }).click();
  await page
    .locator('[role="option"]')
    .filter({ has: page.getByText("浏览器项目", { exact: true }) })
    .click();
  await composer.fill("浏览器模式历史验证");
  await expect(sendButton).toBeEnabled();

  await sendButton.click();

  await expect(
    conversation
      .locator(".aui-user-message-content")
      .getByText("浏览器模式历史验证", { exact: true }),
  ).toBeVisible();
  await expect(
    conversation.getByText(FULL_ANSWER, { exact: true }),
  ).toBeVisible();

  const historyItem = navigation.getByRole("button", {
    name: /浏览器模式历史验证/u,
  });
  await expect(historyItem).toBeVisible();
  await page.reload();
  await expect(historyItem).toBeVisible();
});
