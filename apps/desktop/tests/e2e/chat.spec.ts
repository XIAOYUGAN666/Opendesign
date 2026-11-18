import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";

const FULL_ANSWER =
  "OpenDesign deterministic streamed answer for chat verification.";

async function selectTheme(page: Page, label: string) {
  await page.getByRole("button", { name: "切换主题" }).click();
  await page.getByRole("menuitem", { name: label, exact: true }).click();
}

async function selectBrowserWorkspace(page: Page) {
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page
    .locator('[role="option"]')
    .filter({ has: page.getByText("浏览器项目", { exact: true }) })
    .click();
}

test.describe("Next.js App Router chat", () => {
  test("selects English reasoning levels in a separate menu", async ({
    page,
  }, testInfo) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.goto("/");
    const selector = page.locator('[data-slot="model-selector-trigger"]');
    await selector.click();
    await page.getByRole("option", { name: "GPT-6 Luna" }).click();
    await selector.click();

    const effortTrigger = page.getByRole("button", { name: /思考强度/u });
    const terra = page.getByRole("option", { name: "GPT-6.1 Terra" });
    await terra.hover();
    const highlight = await terra.evaluate(
      (item) => getComputedStyle(item).backgroundColor,
    );
    await expect(effortTrigger).toContainText("Med");
    await expect(page.getByRole("menuitemradio")).toHaveCount(0);
    await effortTrigger.click();
    await expect(terra).toHaveAttribute("data-selected", "false");
    await expect(effortTrigger).toHaveCSS("background-color", highlight);
    await expect(
      page.locator('[data-slot="model-selector-effort-content"]'),
    ).toHaveAttribute("data-side", "right");
    await expect
      .poll(async () => {
        const parent = (await page
          .locator('[data-slot="model-selector-content"]')
          .boundingBox())!;
        const child = (await page
          .locator('[data-slot="model-selector-effort-content"]')
          .boundingBox())!;
        const gap = child.x - (parent.x + parent.width);
        return gap >= 3 && gap <= 5;
      })
      .toBe(true);
    await page.screenshot({ path: testInfo.outputPath("reasoning-menu.png") });
    await expect(
      page.getByRole("menuitemradio", { name: "Med", exact: true }),
    ).toHaveAttribute("aria-checked", "true");
    await expect(
      page.getByRole("option", { name: "GPT-6 Luna" }),
    ).toBeVisible();
    await page.getByRole("menuitemradio", { name: "Max", exact: true }).click();
    await expect(effortTrigger).toContainText("Max");
    await expect(selector).toContainText("GPT-6 Luna");
    await expect(selector).toContainText("Max");
    await expect(page.getByRole("menuitemradio")).toHaveCount(0);

    await effortTrigger.focus();
    await page.keyboard.press("Enter");
    await expect(
      page.getByRole("menuitemradio", { name: "Max", exact: true }),
    ).toBeVisible();
    await expect(effortTrigger).toHaveAttribute("aria-expanded", "true");
    await page.keyboard.press("Home");
    await expect(
      page.getByRole("menuitemradio", { name: "Low", exact: true }),
    ).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(effortTrigger).toContainText("Low");
    await expect(selector).toContainText("Low");
    await effortTrigger.click();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("menuitemradio")).toHaveCount(0);
    await expect(effortTrigger).toBeFocused();
    await expect(
      page.getByRole("option", { name: "GPT-6 Luna" }),
    ).toBeVisible();

    for (const width of [1440, 640, 320]) {
      await page.setViewportSize({ width, height: 900 });
      await effortTrigger.click();
      const menu = page.locator('[data-slot="model-selector-effort-content"]');
      await expect(menu).toBeVisible();
      const bounds = await menu.boundingBox();
      expect(bounds).not.toBeNull();
      expect(bounds!.x).toBeGreaterThanOrEqual(0);
      expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(width);
      await page.keyboard.press("Escape");
      await expect(page.getByRole("menuitemradio")).toHaveCount(0);
    }
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.keyboard.press("Escape");
    await expect(
      page.locator('[data-slot="model-selector-content"]'),
    ).toHaveCount(0);
    await selector.click();
    await page.getByRole("option", { name: "DeepSeek Flash" }).click();
    await selector.click();
    await expect(effortTrigger).toContainText("High");
    await effortTrigger.click();
    await expect(
      page.getByRole("menuitemradio", { name: "XHigh", exact: true }),
    ).toHaveCount(0);
    await page.keyboard.press("Escape");
    await page.keyboard.press("Escape");
    await selectTheme(page, "深色");
    await selector.click();
    await effortTrigger.click();
    await expect(
      page.getByRole("menuitemradio", { name: "High", exact: true }),
    ).toHaveAttribute("aria-checked", "true");
    await page.screenshot({
      path: testInfo.outputPath("reasoning-menu-dark.png"),
    });
    expect(errors).toEqual([]);
  });

  test("shows the official empty state with a centered responsive composer on cold start", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");

    const appContent = page.getByRole("main", { name: "应用内容" });
    const chat = page.getByRole("region", { name: "对话区域" });
    const chatViewport = chat.locator('[data-slot="aui_thread-viewport"]');
    const composer = page.getByRole("textbox", { name: "消息输入框" });
    const sendButton = page.getByRole("button", { name: "发送消息" });

    await expect(chat.locator('[data-slot="empty-state"]')).toBeVisible();
    await expect(chat.locator('[data-slot="empty-state-greeting"]')).toHaveText(
      "今天我能帮你做什么？",
    );
    await expect(
      chat.locator('[data-slot="empty-state-suggestions"]'),
    ).toHaveCount(0);
    await expect(composer).toHaveAttribute("aria-placeholder", "请输入消息…");
    await expect(sendButton).toBeDisabled();
    await expect(page.getByRole("button", { name: "添加附件" })).toBeVisible();
    await expect(
      page.getByRole("button", { name: "开始语音输入" }),
    ).toHaveCount(0);
    await expect
      .poll(
        async () =>
          (await composer.boundingBox())?.height ?? Number.POSITIVE_INFINITY,
      )
      .toBeLessThanOrEqual(48);

    const composerBar = composer.locator("xpath=ancestor::form");
    const wideComposerBox = await composerBar.boundingBox();
    const wideChatBox = await chatViewport.boundingBox();

    expect(wideComposerBox).not.toBeNull();
    expect(wideChatBox).not.toBeNull();
    expect(wideComposerBox!.width).toBeGreaterThanOrEqual(700);
    expect(wideComposerBox!.width).toBeLessThanOrEqual(768);
    expect(
      Math.abs(
        wideComposerBox!.x +
          wideComposerBox!.width / 2 -
          (wideChatBox!.x + wideChatBox!.width / 2),
      ),
    ).toBeLessThanOrEqual(2);

    await page.setViewportSize({ width: 1024, height: 768 });

    await expect
      .poll(async () => (await composerBar.boundingBox())?.width ?? 0)
      .toBeGreaterThanOrEqual(320);

    const narrowComposerBox = await composerBar.boundingBox();
    const narrowChatBox = await chatViewport.boundingBox();
    expect(narrowComposerBox).not.toBeNull();
    expect(narrowChatBox).not.toBeNull();
    expect(narrowComposerBox!.width).toBeLessThan(wideComposerBox!.width);
    expect(narrowComposerBox!.width).toBeLessThanOrEqual(narrowChatBox!.width);
    expect(
      Math.abs(
        narrowComposerBox!.x +
          narrowComposerBox!.width / 2 -
          (narrowChatBox!.x + narrowChatBox!.width / 2),
      ),
    ).toBeLessThanOrEqual(2);

    await page.setViewportSize({ width: 1440, height: 900 });

    await expect(
      page.getByRole("complementary", { name: "子智能体会话" }),
    ).toHaveCount(0);
    await expect(
      page.getByRole("separator", { name: "调整对话与右侧栏宽度" }),
    ).toHaveCount(0);

    const appContentBox = await appContent.boundingBox();
    const chatBox = await chat.boundingBox();
    expect(appContentBox).not.toBeNull();
    expect(chatBox).not.toBeNull();
    expect(Math.abs(chatBox!.x - appContentBox!.x)).toBeLessThanOrEqual(2);
    expect(Math.abs(chatBox!.width - appContentBox!.width)).toBeLessThanOrEqual(
      2,
    );
  });

  test("caps a long draft inside the composer and keeps the overflow scrollable", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/");

    const composer = page.getByRole("textbox", { name: "消息输入框" });
    const longDraft = Array.from(
      { length: 32 },
      (_, index) => `第 ${index + 1} 行长输入内容`,
    ).join("\n");

    await composer.fill(longDraft);

    await expect
      .poll(
        async () =>
          (await composer.locator("..").boundingBox())?.height ?? Infinity,
      )
      .toBeLessThanOrEqual(300);
    await expect
      .poll(async () => {
        return composer.locator("..").evaluate((textarea) => {
          textarea.scrollTop = textarea.scrollHeight;
          return (
            textarea.scrollHeight > textarea.clientHeight &&
            textarea.scrollTop > 0
          );
        });
      })
      .toBe(true);
  });

  test("sends GPT-6.1 Terra with its default reasoning effort", async ({
    page,
  }) => {
    const commandConfigs: Array<Record<string, unknown> | undefined> = [];
    page.on("request", (request) => {
      if (
        request.method() === "POST" &&
        /\/threads\/[^/]+\/commands$/u.test(request.url())
      ) {
        const body = request.postDataJSON() as {
          params?: { config?: { configurable?: Record<string, unknown> } };
        };
        commandConfigs.push(body.params?.config?.configurable);
      }
    });

    await page.goto("/");
    await selectBrowserWorkspace(page);
    const modelSelector = page.locator('[data-slot="model-selector-trigger"]');
    await modelSelector.click();
    await expect(
      page.getByRole("option", { name: "GPT-6 Luna" }),
    ).toBeVisible();
    await page.getByRole("option", { name: "GPT-6.1 Terra" }).click();
    await expect(modelSelector).toContainText("GPT-6.1 Terra");
    await expect(modelSelector).toContainText("Med");

    await page
      .getByRole("textbox", { name: "消息输入框" })
      .fill("Terra 模型验证");
    await page.getByRole("button", { name: "发送消息" }).click();
    await expect.poll(() => commandConfigs).toHaveLength(1);
    expect(commandConfigs[0]).toMatchObject({
      model: "openai:gpt-6.1-terra",
      reasoning_effort: "medium",
    });
  });

  test("places the model selector left of send and applies a changed selection to the next run", async ({
    page,
  }) => {
    const commandConfigs: Array<Record<string, unknown> | undefined> = [];
    page.on("request", (request) => {
      if (
        request.method() === "POST" &&
        /\/threads\/[^/]+\/commands$/u.test(request.url())
      ) {
        const body = request.postDataJSON() as {
          params?: {
            config?: { configurable?: Record<string, unknown> };
          };
        };
        commandConfigs.push(body.params?.config?.configurable);
      }
    });

    await page.goto("/");
    await selectBrowserWorkspace(page);

    const composer = page.getByRole("textbox", { name: "消息输入框" });
    const sendButton = page.getByRole("button", { name: "发送消息" });
    const stopButton = page.getByRole("button", { name: "停止生成" });
    const modelSelector = page.locator('[data-slot="model-selector-trigger"]');

    await expect(modelSelector).toContainText("DeepSeek Flash");
    await expect(modelSelector).toContainText("High");
    expect(
      await modelSelector.evaluate((trigger) =>
        trigger.nextElementSibling?.getAttribute("aria-label"),
      ),
    ).toBe("发送消息");

    await modelSelector.click();
    await expect(
      page.locator('[data-slot="model-selector-search"]'),
    ).toHaveCount(0);
    await expect(page.getByText(/context window/i)).toHaveCount(0);
    await page.getByRole("option", { name: "GPT-6 Luna" }).click();
    await expect(modelSelector).toContainText("GPT-6 Luna");
    await expect(modelSelector).toContainText("Med");

    await composer.fill("模型配置第一条消息");
    await sendButton.click();
    await expect(stopButton).toBeVisible();
    await expect.poll(() => commandConfigs).toHaveLength(1);
    expect(commandConfigs[0]).toMatchObject({
      model: "openai:gpt-6-luna",
      reasoning_effort: "medium",
    });

    await expect(modelSelector).toBeEnabled();
    await modelSelector.click();
    await page.getByRole("option", { name: "DeepSeek Flash" }).click();
    await expect(modelSelector).toContainText("DeepSeek Flash");
    await expect(modelSelector).toContainText("High");
    await expect(stopButton).toBeVisible();

    await stopButton.click();
    await composer.fill("模型配置第二条消息");
    await sendButton.click();
    await expect.poll(() => commandConfigs).toHaveLength(2);
    expect(commandConfigs[1]).toMatchObject({
      model: "deepseek:deepseek-flash",
      reasoning_effort: "high",
    });
  });

  test("renders the shell, streams a chat, and keeps both named slots usable", async ({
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

    const appContent = page.getByRole("main", { name: "应用内容" });
    const chat = page.getByRole("region", { name: "对话区域" });
    const composer = page.getByRole("textbox", { name: "消息输入框" });
    const sendButton = page.getByRole("button", { name: "发送消息" });
    const stopButton = page.getByRole("button", { name: "停止生成" });
    const sidepanel = page.getByRole("complementary", { name: "子智能体会话" });
    const separator = page.getByRole("separator", {
      name: "调整对话与右侧栏宽度",
    });

    await expect(
      page.getByRole("banner", { name: "窗口标题栏" }),
    ).toBeVisible();
    await expect(
      page.getByRole("navigation", { name: "主导航" }),
    ).toBeVisible();
    await expect(appContent).toBeVisible();
    await expect(chat).toBeVisible();
    await expect(sidepanel).toHaveCount(0);
    await expect(separator).toHaveCount(0);
    await expect(composer).toBeEnabled();
    await expect(sendButton).toBeDisabled();
    await selectBrowserWorkspace(page);

    await composer.fill("请生成一个可以被取消的回答");
    await composer.press("Shift+Enter");
    await composer.pressSequentially("第二行");
    await expect(composer).toHaveText("请生成一个可以被取消的回答\n第二行", {
      useInnerText: true,
    });
    await expect(sendButton).toBeEnabled();
    await composer.press("Enter");
    await expect(chat.locator('[data-slot="empty-state"]')).toHaveCount(0);
    await expect(stopButton).toBeVisible();
    const activity = chat.locator('[data-slot="run-activity"]');
    await expect(activity).toHaveAttribute("data-status", "running");
    await expect(
      activity.locator('[data-slot="run-activity-heading"]'),
    ).toContainText("已处理");
    await expect(activity.getByRole("button", { name: /已处理/ })).toHaveCount(
      0,
    );
    await expect(activity.getByText("OpenD", { exact: true })).toBeVisible();
    await expect(chat.locator('[data-slot="streaming-text"]')).toHaveCount(0);
    expect(runStartRequestCount).toBe(1);
    await stopButton.click();
    await expect(stopButton).toHaveCount(0);
    await expect(composer).toBeEnabled();

    await page.getByRole("button", { name: "打开右侧栏" }).click();
    await expect(sidepanel).toBeVisible();
    await expect(sidepanel).toContainText("尚未选择子智能体");
    await expect(separator).toBeVisible();

    const widthBefore = (await sidepanel.boundingBox())?.width;
    expect(widthBefore).toBeDefined();
    await separator.focus();
    await page.keyboard.press("ArrowLeft");
    await expect
      .poll(async () => (await sidepanel.boundingBox())?.width)
      .not.toBe(widthBefore);

    await composer.fill("取消后再次发送");
    await sendButton.click();
    await expect(
      chat.getByText("取消后再次发送", { exact: true }),
    ).toBeVisible();
    await expect(chat.getByText(FULL_ANSWER, { exact: true })).toBeVisible();
    await expect(activity).toHaveCount(2);
    await expect(activity.first()).not.toHaveAttribute(
      "data-status",
      "complete",
    );
    await expect(activity.last()).toHaveAttribute("data-status", "complete");
    await expect(composer).toHaveText("");
    await expect.poll(() => runStartRequestCount).toBe(2);
  });

  test("persists Light, Dark, and System theme choices through the browser-visible class", async ({
    page,
  }) => {
    await page.emulateMedia({ colorScheme: "light" });
    await page.goto("/");

    await selectTheme(page, "深色");
    await expect(page.locator("html")).toHaveClass(/\bdark\b/u);
    await page.reload();
    await expect(page.locator("html")).toHaveClass(/\bdark\b/u);

    await page.emulateMedia({ colorScheme: "dark" });
    await selectTheme(page, "跟随系统");
    await expect(page.locator("html")).toHaveClass(/\bdark\b/u);

    await page.emulateMedia({ colorScheme: "light" });
    await expect(page.locator("html")).not.toHaveClass(/\bdark\b/u);

    await selectTheme(page, "浅色");
    await expect(page.locator("html")).not.toHaveClass(/\bdark\b/u);
    await page.reload();
    await expect(page.locator("html")).not.toHaveClass(/\bdark\b/u);
  });

  test("shows only the copy action when an assistant message is hovered or focused", async ({
    page,
    context,
  }) => {
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
    await page.goto("/");
    await selectBrowserWorkspace(page);

    const chat = page.getByRole("region", { name: "对话区域" });
    const composer = page.getByRole("textbox", { name: "消息输入框" });
    const sendButton = page.getByRole("button", { name: "发送消息" });

    await composer.fill("复制动作第一轮");
    await sendButton.click();
    await expect(
      chat.getByText(FULL_ANSWER, { exact: true }).last(),
    ).toBeVisible();

    await composer.fill("复制动作第二轮");
    await sendButton.click();
    await expect(chat.getByText(FULL_ANSWER, { exact: true })).toHaveCount(2);

    const messages = chat.locator('[data-slot="aui_assistant-message-root"]');
    await expect(messages).toHaveCount(2);

    for (const message of await messages.all()) {
      const actionBar = message.locator(".aui-assistant-action-bar-root");
      await expect(actionBar.locator("button")).toHaveCount(1);
      await expect(actionBar).toHaveCSS("opacity", "0");
    }

    const firstMessage = messages.first();
    const firstActionBar = firstMessage.locator(
      ".aui-assistant-action-bar-root",
    );
    await firstMessage.hover();
    await expect(firstActionBar).toHaveCSS("opacity", "1");
    await page.mouse.move(0, 0);
    await expect(firstActionBar).toHaveCSS("opacity", "0");

    const lastMessage = messages.last();
    const lastActionBar = lastMessage.locator(".aui-assistant-action-bar-root");
    const copyButton = lastActionBar.getByRole("button", { name: "复制" });

    await lastMessage.hover();
    await expect(lastActionBar).toHaveCSS("opacity", "1");
    await expect(lastActionBar.locator("button")).toHaveCount(1);
    await copyButton.click();
    await expect(copyButton).toHaveAttribute("data-copied", "true");
    await expect
      .poll(() => page.evaluate(() => navigator.clipboard.readText()))
      .toBe(FULL_ANSWER);

    await page.mouse.move(0, 0);
    await copyButton.focus();
    await expect(lastActionBar).toHaveCSS("opacity", "1");
    await copyButton.press("Enter");
    await expect(copyButton).toHaveAttribute("data-copied", "true");
  });

  test("copies the sent message beside the Chinese edit action", async ({
    page,
    context,
  }) => {
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto("/");
    await selectBrowserWorkspace(page);
    await page
      .getByRole("textbox", { name: "消息输入框" })
      .fill("复制这条消息");
    await page.getByRole("button", { name: "发送消息" }).click();
    await expect(page.getByText(FULL_ANSWER, { exact: true })).toBeVisible();
    const userMessage = page.locator('[data-slot="aui_user-message-root"]');
    await userMessage.hover();
    const userActions = userMessage.locator(".aui-user-action-bar-root");
    const editUser = userActions.getByRole("button").first();
    await expect(editUser).toHaveAccessibleName("编辑");
    await editUser.hover();
    await expect(
      page
        .locator('[data-slot="tooltip-content"]')
        .filter({ hasText: /^编辑$/ }),
    ).toBeVisible();
    const copyUser = userActions.getByRole("button", {
      name: "复制",
      exact: true,
    });
    await copyUser.click();
    await expect(copyUser).toHaveAttribute("data-copied", "true");
    await expect
      .poll(() => page.evaluate(() => navigator.clipboard.readText()))
      .toBe("复制这条消息");
  });

  test("creates a new thread and restores a history item", async ({ page }) => {
    await page.goto("/");
    await selectBrowserWorkspace(page);

    const chat = page.getByRole("region", { name: "对话区域" });
    const composer = page.getByRole("textbox", { name: "消息输入框" });
    const sendButton = page.getByRole("button", { name: "发送消息" });
    const navigation = page.getByRole("navigation", { name: "主导航" });
    const sidepanel = page.getByRole("complementary", { name: "子智能体会话" });
    const separator = page.getByRole("separator", {
      name: "调整对话与右侧栏宽度",
    });

    await composer.fill("侧边栏恢复测试");
    await sendButton.click();
    await expect(
      chat
        .locator('[data-slot="aui_user-message-root"]')
        .getByText("侧边栏恢复测试", { exact: true }),
    ).toBeVisible();
    await expect(chat.getByText(FULL_ANSWER, { exact: true })).toBeVisible();

    const historyItem = navigation.getByRole("button", {
      name: /侧边栏恢复测试/u,
    });
    await expect(historyItem).toBeVisible();

    await navigation
      .getByRole("button", { name: "新对话", exact: true })
      .and(navigation.locator('[data-slot="sidebar-menu-button"]'))
      .click();
    await expect(
      chat
        .locator('[data-slot="aui_user-message-root"]')
        .getByText("侧边栏恢复测试", { exact: true }),
    ).toHaveCount(0);
    await expect(chat.locator('[data-slot="empty-state"]')).toBeVisible();
    await expect(sidepanel).toHaveCount(0);
    await expect(separator).toHaveCount(0);
    await expect
      .poll(
        async () =>
          (await composer.boundingBox())?.height ?? Number.POSITIVE_INFINITY,
      )
      .toBeLessThanOrEqual(48);

    await historyItem.click();
    await expect(chat.locator('[data-slot="empty-state"]')).toHaveCount(0);
    await expect(
      chat
        .locator('[data-slot="aui_user-message-root"]')
        .getByText("侧边栏恢复测试", { exact: true }),
    ).toBeVisible();
    await expect(sidepanel).toHaveCount(0);
    await expect(separator).toHaveCount(0);

    await page.reload();
    await expect(
      navigation.getByRole("button", { name: /侧边栏恢复测试/u }),
    ).toBeVisible();
    await historyItem.click();
    await expect(
      chat
        .locator('[data-slot="aui_user-message-root"]')
        .getByText("侧边栏恢复测试", { exact: true }),
    ).toBeVisible();
    await expect(chat.getByText(FULL_ANSWER, { exact: true })).toBeVisible();
  });

  test("uses one failure page for an unreadable history and retries only the read", async ({
    page,
  }) => {
    await page.goto("/");
    await selectBrowserWorkspace(page);

    const chat = page.getByRole("region", { name: "对话区域" });
    const navigation = page.getByRole("navigation", { name: "主导航" });
    const composer = page.getByRole("textbox", { name: "消息输入框" });
    await composer.fill("缺失状态测试");
    await page.getByRole("button", { name: "发送消息" }).click();
    await expect(chat.getByText(FULL_ANSWER, { exact: true })).toBeVisible();
    const historyItem = navigation.getByRole("button", {
      name: /缺失状态测试/u,
    });
    await expect(historyItem).toBeVisible();
    await navigation
      .getByRole("button", { name: "新对话", exact: true })
      .and(navigation.locator('[data-slot="sidebar-menu-button"]'))
      .click();

    let suppressedStates = 0;
    await page.route("**/threads/*/state", async (route) => {
      suppressedStates += 1;
      await route.fulfill({
        status: 404,
        json: { detail: "Thread unavailable" },
      });
    });
    await page.reload();
    await historyItem.click();
    await expect(
      chat.getByRole("alert").getByText("对话加载失败"),
    ).toBeVisible();
    expect(suppressedStates).toBeGreaterThan(0);
    await expect(composer).not.toBeVisible();

    await page.unroute("**/threads/*/state");
    await chat.getByRole("button", { name: "重新加载" }).click();
    await expect(chat.getByText(FULL_ANSWER, { exact: true })).toBeVisible();
  });

  test("shows a navigable chat map only for a wide Thread container", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1920, height: 900 });
    await page.goto("/");
    await selectBrowserWorkspace(page);

    const chat = page.getByRole("region", { name: "对话区域" });
    const threadViewport = chat.locator('[data-slot="aui_thread-viewport"]');
    const composer = page.getByRole("textbox", { name: "消息输入框" });
    const sendButton = page.getByRole("button", { name: "发送消息" });
    const firstTurnTitle = "导航地图第一轮";
    const firstTurn = [
      firstTurnTitle,
      ...Array.from(
        { length: 240 },
        (_, index) => `地图滚动验证内容 ${index + 1}`,
      ),
    ].join("\n");
    const secondTurn = "导航地图第二轮";

    await composer.fill(firstTurn);
    await sendButton.click();
    await expect(
      chat.getByText(FULL_ANSWER, { exact: true }).last(),
    ).toBeVisible();

    await composer.fill(secondTurn);
    await sendButton.click();
    await expect(
      chat.getByText(FULL_ANSWER, { exact: true }).last(),
    ).toBeVisible();

    const map = chat.getByRole("navigation", {
      name: "对话导航",
    });
    const ticks = map.getByRole("button");

    await expect(map).toBeVisible();
    await expect(ticks).toHaveCount(2);
    await expect(ticks.first()).toHaveAccessibleName(firstTurnTitle);
    await expect(ticks.last()).toHaveAccessibleName(secondTurn);

    await expect
      .poll(async () =>
        threadViewport.evaluate(
          (viewport) => viewport.scrollHeight > viewport.clientHeight,
        ),
      )
      .toBe(true);
    expect(
      await threadViewport.evaluate((viewport) => viewport.scrollTop),
    ).toBeGreaterThan(0);
    await ticks.first().click();
    await expect
      .poll(async () =>
        threadViewport.evaluate((viewport) => viewport.scrollTop),
      )
      .toBeLessThan(50);
    await expect(ticks.first()).toHaveAttribute("aria-current", "true");
    await ticks.first().focus();
    await page.keyboard.press("End");
    await expect(ticks.last()).toBeFocused();

    await page.setViewportSize({ width: 1024, height: 768 });
    await expect(map).toBeHidden();
  });
});
