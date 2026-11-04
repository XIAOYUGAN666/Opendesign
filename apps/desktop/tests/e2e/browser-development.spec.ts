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
    navigation.getByRole("button", { name: "新对话", exact: true }),
  ).toHaveAttribute("data-active");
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
  await expect(
    navigation.getByRole("button", { name: "新对话", exact: true }),
  ).not.toHaveAttribute("data-active");
  await page.reload();
  await expect(historyItem).toBeVisible();
});

test("new conversation is selected only on the fresh conversation page", async ({
  page,
}, testInfo) => {
  test.setTimeout(90_000);
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  const navigation = page.getByRole("navigation", { name: "主导航" });
  const newConversation = navigation.getByRole("button", {
    name: "新对话",
    exact: true,
  });
  await expect(newConversation).toBeEnabled();
  await expect(newConversation).toHaveAttribute("data-active");

  for (const name of ["知识库", "插件"]) {
    await navigation.getByRole("link", { name, exact: true }).click();
    await expect(page).toHaveURL(
      name === "知识库" ? /\/knowledge/ : /\/plugins/,
      {
        timeout: 30_000,
      },
    );
    await expect(
      navigation.getByRole("link", { name, exact: true }),
    ).toHaveAttribute("data-active");
    await expect(newConversation).not.toHaveAttribute("data-active");
    await expect(newConversation).not.toHaveAttribute("aria-current");
    await page.mouse.move(800, 400);
    await page.screenshot({ path: testInfo.outputPath(`${name}.png`) });
    await newConversation.click();
    await expect(page).toHaveURL(/\/$/);
    await expect(newConversation).toHaveAttribute("data-active");
    await expect(newConversation).toHaveAttribute("aria-current");
  }
  expect(errors).toEqual([]);
});
