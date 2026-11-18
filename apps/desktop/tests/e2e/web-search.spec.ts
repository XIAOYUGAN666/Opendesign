import { expect, test, type Page } from "@playwright/test";

test.skip(
  process.env.WEB_TOOLS_E2E !== "1",
  "Use the tracked hermetic web-tools browser runner",
);
test.setTimeout(180_000);

test.afterEach(async ({ page }) => {
  if (test.info().status !== test.info().expectedStatus && !page.isClosed())
    await page.screenshot({
      path: test.info().outputPath("web-failure.png"),
      timeout: 10_000,
      animations: "disabled",
    });
});

async function start(page: Page) {
  await page.goto("/", { waitUntil: "domcontentloaded", timeout: 60_000 });
  await expect(
    page.getByRole("combobox", {
      name: /选择项目|Web search browser workspace/,
    }),
  ).toBeVisible({ timeout: 45_000 });
  await page
    .getByRole("combobox", { name: /选择项目|Web search browser workspace/ })
    .click();
  const workspace = page.getByRole("option", {
    name: "Web search browser workspace",
    exact: true,
  });
  await expect(workspace).toBeVisible({ timeout: 15_000 });
  await workspace.click();
}

async function enable(page: Page) {
  await page.getByRole("button", { name: "添加附件和功能" }).last().click();
  const item = page.getByRole("menuitemcheckbox", { name: "联网搜索" });
  if ((await item.getAttribute("aria-checked")) !== "true") await item.click();
  await expect(item).toHaveAttribute("aria-checked", "true");
  await page.keyboard.press("Escape");
}

async function send(page: Page, prompt: string) {
  await page.getByRole("textbox", { name: "消息输入框" }).fill(prompt);
  await page.getByRole("button", { name: "发送消息", exact: true }).click();
}

async function approve(page: Page) {
  await page.getByRole("button", { name: "允许一次", exact: true }).click();
}

async function finished(page: Page) {
  await expect(
    page.getByText("Fixture web reading complete.", { exact: true }).last(),
  ).toBeVisible({ timeout: 45_000 });
}

async function revealTools(page: Page) {
  const activity = page.locator('[data-slot="run-activity"]').last();
  const trigger = activity.getByRole("button").first();
  if ((await trigger.getAttribute("aria-expanded")) === "false")
    await trigger.click();
  for (const group of await activity
    .locator('[data-slot="tool-group-trigger"]')
    .all()) {
    if ((await group.getAttribute("aria-expanded")) === "false")
      await group.click();
  }
  for (const tool of await activity
    .locator('[data-slot="tool-fallback-trigger"]')
    .all()) {
    if ((await tool.getAttribute("aria-expanded")) === "false")
      await tool.click();
  }
}

test("real grouped menu, upload activation, approval and edit submission", async ({
  page,
}) => {
  const commands: unknown[] = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && request.url().endsWith("/commands"))
      commands.push(request.postDataJSON());
  });
  await start(page);
  await page.getByRole("button", { name: "添加附件和功能" }).click();
  await expect(
    page.getByRole("menuitem", { name: "技能", exact: true }),
  ).toBeVisible();
  const checkbox = page.getByRole("menuitemcheckbox", { name: "联网搜索" });
  await expect(checkbox).toHaveAttribute("aria-checked", "false");
  await checkbox.click();
  await expect(checkbox).toBeVisible();
  await expect(checkbox).toHaveAttribute("aria-checked", "true");
  const upload = page.getByRole("menuitem", { name: "上传和添加文件" });
  if (await upload.count()) {
    const picker = page.waitForEvent("filechooser");
    await upload.click();
    await picker;
    await expect(checkbox).not.toBeVisible();
  } else await page.keyboard.press("Escape");
  await send(page, "web:fetch browser main");
  await approve(page);
  await finished(page);
  await page.locator('[data-slot="aui_user-message-root"]').last().hover();
  await page.getByRole("button", { name: "编辑", exact: true }).last().click();
  await page
    .getByRole("textbox", { name: "编辑消息", exact: true })
    .fill("web:fetch browser edit");
  await page.getByRole("button", { name: "发送", exact: true }).click();
  await approve(page);
  await expect(
    page.getByText("Fixture browser edit complete.", { exact: true }),
  ).toBeVisible({ timeout: 45_000 });
  await expect(page.locator(".aui-branch-picker-root")).toHaveCount(0);
  expect(JSON.stringify(commands)).toContain("input.respond");
  await page.getByRole("button", { name: "新对话", exact: true }).click();
  await page.getByRole("button", { name: "添加附件和功能" }).click();
  await expect(
    page.getByRole("menuitemcheckbox", { name: "联网搜索" }),
  ).toHaveAttribute("aria-checked", "false");
  await page.keyboard.press("Escape");
});

test("real artifact sources and inert Markdown in light/dark narrow layouts", async ({
  page,
}) => {
  const external: string[] = [];
  await page.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    const allowed = new Set([
      new URL(test.info().project.use.baseURL!).origin,
      new URL(process.env.NEXT_PUBLIC_E2E_AGENT_SERVER_URL!).origin,
      new URL(process.env.NEXT_PUBLIC_E2E_API_SERVER_URL!).origin,
    ]);
    if (
      ["http:", "https:"].includes(url.protocol) &&
      !allowed.has(url.origin)
    ) {
      external.push(url.hostname);
      await route.abort();
    } else await route.continue();
  });
  await start(page);
  await enable(page);
  await send(page, "fixture web browser roundtrip");
  await approve(page);
  await approve(page);
  await finished(page);
  await revealTools(page);
  await expect(
    page.getByRole("link", { name: "Official fixture page" }).last(),
  ).toHaveAttribute("href", "https://example.com/official-reference");
  await expect(
    page
      .locator("pre code")
      .filter({ hasText: "print('safe example')" })
      .last(),
  ).toBeVisible();
  const sources = page.getByRole("region", { name: "搜索来源" }).last();
  const sourceCopy = sources.getByRole("button", { name: "复制网址" });
  await expect(sourceCopy).toHaveCSS("opacity", "0");
  await sources
    .getByRole("link", { name: "Official fixture reference" })
    .hover();
  await expect(sourceCopy).toHaveCSS("opacity", "1");

  const body = page.getByRole("region", { name: "网页正文" }).last();
  const bodyCopy = page.getByRole("button", { name: "复制正文" }).last();
  await expect(bodyCopy).toHaveCSS("opacity", "0");
  await body.hover();
  await expect(bodyCopy).toHaveCSS("opacity", "1");
  const size = await body.evaluate((element) => ({
    height: element.clientHeight,
    maxHeight: Math.min(280, innerHeight * 0.35),
    content: element.scrollHeight,
  }));
  expect(size.height).toBeLessThanOrEqual(Math.ceil(size.maxHeight));
  expect(size.content).toBeGreaterThan(size.height);
  await page.mouse.wheel(0, 140);
  await expect
    .poll(() => body.evaluate((element) => element.scrollTop))
    .toBeGreaterThan(0);
  expect(external).not.toContain("untrusted.example");
  await page.screenshot({
    path: test.info().outputPath("web-sources-desktop.png"),
    animations: "disabled",
  });
  for (const theme of ["light", "dark"]) {
    await page.emulateMedia({ colorScheme: theme as "light" | "dark" });
    await page.evaluate((value) => {
      document.documentElement.classList.toggle("dark", value === "dark");
    }, theme);
    await page.setViewportSize({ width: 820, height: 620 });
    await page.getByRole("button", { name: "添加附件和功能" }).last().click();
    await expect(
      page.getByRole("menuitemcheckbox", { name: "联网搜索" }),
    ).toBeVisible();
    await page.screenshot({
      path: test.info().outputPath(`web-menu-${theme}.png`),
      animations: "disabled",
    });
    await page.keyboard.press("Escape");
  }
});

test("real upstream error and cancellation preserve error/unknown outcomes", async ({
  page,
}) => {
  await start(page);
  await enable(page);
  await send(page, "web:fetch browser denied");
  await page.getByRole("button", { name: "拒绝", exact: true }).click();
  await expect(
    page
      .getByText("Fixture run finished after denial or error.", {
        exact: true,
      })
      .last(),
  ).toBeVisible({ timeout: 45_000 });
  await send(page, "web:fetch web:rate-limit browser");
  await approve(page);
  await expect(
    page.getByText("Fixture browser rate-limit complete.", {
      exact: true,
    }),
  ).toBeVisible({ timeout: 45_000 });
  await send(page, "web:fetch web:slow");
  await approve(page);
  await page.getByRole("button", { name: "停止生成", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "停止生成", exact: true }),
  ).not.toBeVisible({ timeout: 45_000 });
});
