import { expect, test } from "@playwright/test";

test.describe("Workbench MVP", () => {
  test("completes the text conversation and shell recovery path", async ({
    page,
  }) => {
    let streamFaultEnabled = false;
    let faultedStreamRequestCount = 0;
    let fixtureRouteFaultApplied = false;
    let runStartRequestCount = 0;
    page.on("request", (request) => {
      if (
        request.method() === "POST" &&
        request.url().includes("/threads/") &&
        request.url().endsWith("/commands")
      ) {
        runStartRequestCount += 1;
      }
    });
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");

    const composer = page.getByRole("textbox", { name: "发送消息" });
    const history = page.getByRole("navigation", { name: "对话历史" });
    const conversation = page.getByRole("region", { name: "当前对话" });
    const artifactPane = page.getByRole("complementary", {
      name: "产物区域",
    });

    await expect(page.getByRole("main", { name: "工作台" })).toBeVisible();
    await expect(page.getByRole("button", { name: "新对话" })).toBeVisible();
    await expect(history).toBeVisible();
    await expect(composer).toBeEnabled();
    await expect(artifactPane).toBeVisible();
    await expect(artifactPane).toContainText("相关产物将在这里打开");
    for (const unsupportedLabel of [
      "设置",
      "插件",
      "项目",
      "模型",
      "附件",
      "审批",
    ]) {
      await expect(
        page.getByText(unsupportedLabel, { exact: true }),
      ).toHaveCount(0);
    }

    const firstMessage = "第一线程消息";
    await composer.fill(firstMessage);
    await composer.press("Enter");
    const stopButton = page.getByRole("button", { name: "停止生成" });
    await expect(stopButton).toBeVisible();
    await expect(conversation).toContainText("OpenD");
    await expect(
      conversation.getByText(firstMessage, { exact: true }),
    ).toBeVisible();
    await expect(
      conversation.getByText(
        "OpenDesign deterministic streamed answer for Workbench verification.",
        { exact: true },
      ),
    ).toBeVisible();
    await expect(composer).toHaveValue("");

    await page.getByRole("button", { name: "新对话" }).click();
    const secondMessage = "第二线程消息";
    await composer.fill(secondMessage);
    await composer.press("Enter");
    await expect(
      conversation.getByText(secondMessage, { exact: true }),
    ).toBeVisible();
    await expect(
      conversation.getByText(
        "OpenDesign deterministic streamed answer for Workbench verification.",
        { exact: true },
      ),
    ).toBeVisible();
    await expect(
      history.getByRole("button", { name: firstMessage }),
    ).toBeVisible();
    await expect(
      history.getByRole("button", { name: secondMessage }),
    ).toBeVisible();
    await history.getByRole("button", { name: firstMessage }).click();
    await expect(
      conversation.getByText(firstMessage, { exact: true }),
    ).toBeVisible();
    await expect(
      conversation.getByText(secondMessage, { exact: true }),
    ).toHaveCount(0);

    await page.reload();
    await expect(
      history.getByRole("button", { name: firstMessage }),
    ).toBeVisible();
    await expect(
      conversation.getByText(firstMessage, { exact: true }),
    ).toBeVisible();
    await expect(
      conversation.getByText(
        "OpenDesign deterministic streamed answer for Workbench verification.",
        { exact: true },
      ),
    ).toBeVisible();
    await expect(
      history.getByRole("button", { name: secondMessage }),
    ).toBeVisible();
    await history.getByRole("button", { name: secondMessage }).click();

    await page.getByRole("button", { name: "新对话" }).click();
    await composer.fill("停止中的长回答");
    await composer.press("Enter");
    await expect(stopButton).toBeVisible();
    await stopButton.click();
    await expect(stopButton).toHaveCount(0);

    await page.getByRole("button", { name: "收起产物区域" }).click();
    await expect(artifactPane).toHaveCount(0);
    await page.getByRole("button", { name: "打开产物区域" }).click();
    await expect(artifactPane).toBeVisible();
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

    await page.setViewportSize({ width: 1024, height: 720 });
    await page.reload();
    await expect(page.getByRole("main", { name: "工作台" })).toBeVisible();
    await expect(
      page.getByRole("button", { name: "打开产物区域" }),
    ).toBeVisible();
    await expect(artifactPane).toHaveCount(0);
    const center = page.getByRole("region", { name: "当前对话" });
    const centerBox = await center.boundingBox();
    expect(centerBox?.width ?? 0).toBeGreaterThanOrEqual(560);

    await page.getByRole("button", { name: "新对话" }).click();
    const abortedMessage = "保留中断文本";
    await page.route("**/threads/*/stream/events", async (route) => {
      if (streamFaultEnabled && route.request().method() === "POST") {
        faultedStreamRequestCount += 1;
        // The deterministic graph owns the one-shot stream failure. Keep its
        // first response intact so the product can render the partial answer
        // before the SDK's transport retry; record that the controlled route
        // was reached without replacing the official stream.
        fixtureRouteFaultApplied = true;
      }
      await route.continue();
    });
    streamFaultEnabled = true;
    await composer.fill(abortedMessage);
    await composer.press("Enter");
    await expect(
      conversation.getByText(abortedMessage, { exact: true }),
    ).toBeVisible();
    await expect(
      page.getByText("本次回答失败，请重试。", { exact: true }),
    ).toBeVisible();
    await expect(conversation).toContainText("OpenD");
    await expect(
      conversation.getByText(
        "OpenDesign deterministic streamed answer for Workbench verification.",
        { exact: true },
      ),
    ).toHaveCount(0);
    await expect(composer).toBeDisabled();
    expect(faultedStreamRequestCount).toBeGreaterThan(0);
    expect(fixtureRouteFaultApplied).toBe(true);
    const runStartsBeforeRetry = runStartRequestCount;

    streamFaultEnabled = false;
    await page.getByRole("button", { name: "重试连接" }).click();
    await expect(composer).toBeEnabled();
    expect(runStartRequestCount).toBe(runStartsBeforeRetry);
    await expect(
      conversation.getByText(abortedMessage, { exact: true }),
    ).toHaveCount(1);
    await expect(conversation).toContainText(
      "OpenDesign partial answer retained before transport failure.",
    );
  });
});
