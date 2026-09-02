import { expect, test } from "@playwright/test";

const FULL_ANSWER =
  "OpenDesign deterministic streamed answer for Workbench verification.";

test.describe("Next.js Workbench chat", () => {
  test("streams, cancels, sends again, and keeps the Artifact pane usable", async ({
    page,
  }) => {
    let runStartRequestCount = 0;

    page.on("request", (request) => {
      if (
        request.method() === "POST" &&
        /\/threads\/[^/]+\/commands$/u.test(request.url())
      ) {
        runStartRequestCount += 1;
      }
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");

    const workbench = page.getByRole("main", { name: "工作台" });
    const chat = page.getByRole("region", { name: "Chat" });
    const composer = page.getByRole("textbox", { name: "Message input" });
    const sendButton = page.getByRole("button", { name: "Send message" });
    const stopButton = page.getByRole("button", { name: "Stop generating" });
    const artifactPane = page.getByRole("complementary", {
      name: "产物区域",
    });

    await expect(workbench).toBeVisible();
    await expect(chat).toBeVisible();
    await expect(composer).toBeEnabled();
    await expect(sendButton).toBeVisible();
    await expect(page.getByText("Chat", { exact: true })).toHaveCount(2);

    await composer.fill("请生成一个可以被取消的回答");
    await sendButton.click();
    await expect(stopButton).toBeVisible();
    await expect
      .poll(async () => {
        const text = (await chat.textContent()) ?? "";
        return text.includes("OpenD") && !text.includes(FULL_ANSWER);
      })
      .toBe(true);
    expect(runStartRequestCount).toBe(1);

    await stopButton.click();
    await expect(stopButton).toHaveCount(0);
    await expect(composer).toBeEnabled();

    await composer.fill("取消后再次发送");
    await sendButton.click();
    await expect(
      chat.getByText("取消后再次发送", { exact: true }),
    ).toBeVisible();
    await expect(chat.getByText(FULL_ANSWER, { exact: true })).toBeVisible();
    await expect(composer).toHaveValue("");
    await expect.poll(() => runStartRequestCount).toBe(2);

    await expect(artifactPane).toBeVisible();
    await expect(
      page.getByRole("button", { name: "收起产物区域" }),
    ).toBeVisible();
    await expect(artifactPane).toContainText("相关产物将在这里打开");

    const separator = page.getByRole("separator", {
      name: "调整产物区域宽度",
    });
    const widthBefore = (await artifactPane.boundingBox())?.width;
    await separator.focus();
    await page.keyboard.press("ArrowLeft");
    const widthAfter = (await artifactPane.boundingBox())?.width;
    expect(widthBefore).toBeDefined();
    expect(widthAfter).toBeDefined();
    expect(widthAfter).not.toBe(widthBefore);

    const rememberedWidth = await artifactPane.evaluate((element) =>
      element.parentElement?.getAttribute("data-remembered-width"),
    );
    await page.getByRole("button", { name: "收起产物区域" }).click();
    await expect(artifactPane).toHaveCount(0);
    await page.getByRole("button", { name: "打开产物区域" }).click();
    await expect(artifactPane).toBeVisible();
    await expect(
      artifactPane.evaluate((element) =>
        element.parentElement?.getAttribute("data-remembered-width"),
      ),
    ).resolves.toBe(rememberedWidth);
  });
});
