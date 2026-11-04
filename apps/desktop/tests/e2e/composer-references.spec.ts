import { expect, test, type Page } from "@playwright/test";

async function prepareSkill(page: Page, count = 1) {
  if (count === 50)
    await page.addInitScript(() =>
      sessionStorage.setItem("skill-e2e-catalog-size", "50"),
    );
  await page.route("**/skill-runtime/status", (route) =>
    route.fulfill({
      json: {
        schemaVersion: 1,
        revision: 1,
        hostGeneration: "fixture",
        hostRevision: 1,
        skills: Array.from({ length: count }, (_, index) => ({
          id: `package-0000000000000000--example-${index}`,
          digest: `sha256:${"0".repeat(64)}`,
          synced: true,
          enabled: true,
        })),
      },
    }),
  );
  await page.goto("/");
}

test("composition Enter does not select, and official clipboard preserves directive identity", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await prepareSkill(page);
  const input = page.getByRole("textbox", { name: "消息输入框" });
  await input.fill("/");
  const menu = page.getByRole("listbox", { name: "技能" });
  await expect(menu.getByRole("option").first()).toBeVisible();
  await input.dispatchEvent("compositionstart", { data: "中" });
  await input.dispatchEvent("keydown", {
    key: "Enter",
    code: "Enter",
    keyCode: 13,
    isComposing: true,
    bubbles: true,
  });
  await expect(menu).toBeVisible();
  await expect(input).not.toContainText("示例技能");
  await input.dispatchEvent("compositionend", { data: "" });
  await input.press("Enter");
  await expect(input).toContainText("示例技能");
  await input.press("Control+z");
  await expect(input.locator('[data-directive-type="skill"]')).toHaveCount(0);
  await input.press("Control+Shift+z");
  await expect(input.locator('[data-directive-type="skill"]')).toHaveCount(1);
  await input.press("Control+a");
  await input.press("Control+c");
  await input.fill("");
  await input.press("Control+v");
  await expect(input).toContainText("示例技能");
  // Accepted upstream 0.2.15 limitation: paste retains wire identity as plain text.
  await expect(input).toHaveText(
    ":skill[示例技能]{name=package-0000000000000000--example-0}",
  );
  await expect(input.locator('[data-directive-type="skill"]')).toHaveCount(0);
});

async function preparePlugin(page: Page) {
  await page.route("**/plugin-runtime/packages/rhino/*", (route) => {
    const identity = {
      packageId: "rhino",
      sourceIdentity: "github:XIAOYUGAN666/opendesign-plugins",
    };
    const semanticFingerprint = `sha256:${"a".repeat(64)}`;
    const tools = route.request().url().endsWith("/tools");
    return route.fulfill({
      json: tools
        ? {
            schemaVersion: 2,
            identity,
            revision: 1,
            activeThreadIds: [],
            toolCatalogDigest: `sha256:${"b".repeat(64)}`,
            tools: [
              {
                name: "get_document_summary",
                semanticFingerprint,
                title: null,
                description: "Declaration-only browser fixture",
                inputSchema: { type: "object", properties: {} },
                outputSchema: null,
                annotations: null,
                execution: null,
                icons: null,
                _meta: null,
              },
            ],
          }
        : {
            schemaVersion: 2,
            identity,
            revision: 1,
            tools: [
              {
                nativeToolName: "get_document_summary",
                semanticFingerprint,
                permission: "ask",
              },
            ],
          },
    });
  });
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("link", { name: "插件", exact: true })
    .click();
  await page.getByRole("button", { name: /^Rhino/u }).click();
  const detailHeader = page.locator("header").filter({
    has: page.getByRole("heading", { name: "Rhino", level: 1 }),
  });
  await expect(detailHeader).toBeVisible();
  // New packages are disabled by default; explicitly enable the installed package.
  // Reference selection remains independent of simulated engineering readiness.
  await detailHeader.getByRole("button", { name: "安装", exact: true }).click();
  const enabled = page.getByRole("switch", { name: "启用插件" });
  await expect(enabled).not.toBeChecked();
  await enabled.click();
  await expect(enabled).toBeChecked();
  await expect(
    detailHeader.getByText("未就绪", { exact: true }),
  ).toHaveAttribute("title", /本机软件未启动/u);
  await page.getByRole("button", { name: "新对话", exact: true }).click();
  await expect(page).toHaveURL(/\/$/u);
}

test("official selection inserts a chip without a run, then sends one original message", async ({
  page,
}, testInfo) => {
  test.setTimeout(90_000);
  await page.setViewportSize({ width: 1440, height: 1100 });
  const submissions: unknown[] = [];
  page.on("request", (request) => {
    if (
      request.method() === "POST" &&
      /\/threads\/[^/]+\/commands$/u.test(request.url())
    )
      submissions.push(request.postDataJSON());
  });
  await prepareSkill(page);
  await preparePlugin(page);
  const input = page.getByRole("textbox", { name: "消息输入框" });
  await input.fill("/");
  const menu = page.getByRole("listbox", { name: "技能" });
  await expect(menu).toBeVisible();
  const option = menu.getByRole("option").filter({ hasText: "示例技能" });
  await expect(option).toBeVisible();
  const menuBox = await menu.boundingBox();
  const shell = await page
    .locator('[data-slot="aui-composer-shell"]')
    .boundingBox();
  expect(Math.abs(menuBox!.height - 320)).toBeLessThanOrEqual(1);
  expect(Math.abs(menuBox!.width - shell!.width)).toBeLessThanOrEqual(1);
  expect(
    Math.abs(shell!.y - menuBox!.y - menuBox!.height - 8),
  ).toBeLessThanOrEqual(1);
  await page.screenshot({ path: testInfo.outputPath("skill-menu.png") });
  await input.press("Enter");
  await expect(menu).toHaveCount(0);
  await expect(input).toContainText("示例技能");
  const skillChip = input.locator('[data-directive-type="skill"]');
  await expect(skillChip.locator("svg")).toBeVisible();
  await input.pressSequentially(" @");
  const plugins = page.getByRole("listbox", { name: "插件" });
  await expect(
    plugins.getByRole("option").filter({ hasText: "Rhino" }),
  ).toBeVisible();
  await expect(
    plugins
      .getByRole("option")
      .filter({ hasText: "Rhino" })
      .locator('img[src^="data:image/png;base64,"]'),
  ).toBeVisible();
  await input.press("Tab");
  await expect(input).toContainText("Rhino");
  const pluginChip = input.locator('[data-directive-type="plugin"]');
  await expect(
    pluginChip.locator('img[src^="data:image/png;base64,"]'),
  ).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("reference-chips.png") });
  expect(submissions).toHaveLength(0);
  // The workspace gate applies even to a draft containing only a chip.
  await input.press("Enter");
  expect(submissions).toHaveLength(0);
  await page.getByRole("combobox", { name: "选择项目", exact: true }).click();
  await page
    .getByRole("option")
    .filter({ has: page.getByText("浏览器项目", { exact: true }) })
    .click();
  await page.getByRole("button", { name: "发送消息", exact: true }).click();
  await expect.poll(() => submissions.length).toBe(1);
  const wire = JSON.stringify(submissions[0]);
  expect(wire).toContain(
    ":skill[示例技能]{name=package-0000000000000000--example-0}",
  );
  expect(wire).toContain(":plugin[Rhino]{name=rhino}");
  expect(wire).not.toMatch(/selectedSkills|selectedPlugins/u);
  expect(wire).toContain("deepseek:deepseek-flash");
  await expect(
    page.locator('[data-slot="aui_user-message-root"]'),
  ).toContainText("示例技能");
  await expect(page.getByRole("button", { name: "停止生成" })).toHaveCount(0);
  await input.fill("保留主草稿");
  const user = page.locator('[data-slot="aui_user-message-root"]');
  await user.hover();
  await user.getByRole("button", { name: "Edit", exact: true }).click();
  const edit = page.getByRole("textbox", { name: "编辑消息" });
  await expect(edit).toContainText("示例技能");
  await expect(edit.locator('[data-directive-type="skill"] svg')).toBeVisible();
  await expect(
    edit.locator('[data-directive-type="plugin"] img'),
  ).toBeVisible();
  await edit.press("Control+End");
  await edit.pressSequentially(" /");
  await expect(page.getByRole("listbox", { name: "技能" })).toBeVisible();
  await edit.press("Escape");
  await expect(edit).toBeVisible();
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(input).toHaveText("保留主草稿");
  expect(submissions).toHaveLength(1);
});

test("escape closes first, atomic deletion and narrow viewport keep a usable draft", async ({
  page,
}) => {
  await prepareSkill(page);
  const input = page.getByRole("textbox", { name: "消息输入框" });
  await input.fill("/");
  await expect(page.getByRole("listbox", { name: "技能" })).toBeVisible();
  await input.press("Escape");
  await expect(page.getByRole("listbox", { name: "技能" })).toHaveCount(0);
  await expect(input).toHaveText("/");
  await input.fill("");
  await input.pressSequentially("/");
  await page
    .getByRole("listbox", { name: "技能" })
    .getByRole("option")
    .first()
    .click();
  await input.press("Control+End");
  await input.press("Backspace");
  await input.press("Backspace");
  await expect(input).not.toContainText("示例技能");
  await page.setViewportSize({ width: 700, height: 450 });
  await input.fill("/");
  const menu = page.getByRole("listbox", { name: "技能" });
  await expect(menu).toBeVisible();
  const rect = await menu.boundingBox();
  expect(rect!.y).toBeGreaterThanOrEqual(0);
  expect(rect!.x + rect!.width).toBeLessThanOrEqual(700);
});

test("fifty candidates scroll internally while header and shell geometry stay fixed", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 1100 });
  await prepareSkill(page, 50);
  const input = page.getByRole("textbox", { name: "消息输入框" });
  await input.fill("/");
  const menu = page.getByRole("listbox", { name: "技能" });
  await expect(menu.getByRole("option")).toHaveCount(50);
  const heading = menu.locator(
    '[data-slot="composer-trigger-popover-heading"]',
  );
  const initialTop = (await heading.boundingBox())!.y;
  for (let index = 0; index < 49; index++) await input.press("ArrowDown");
  const scroll = menu.locator('[data-slot="composer-trigger-popover-items"]');
  await expect
    .poll(() => scroll.evaluate((element) => element.scrollTop))
    .toBeGreaterThan(0);
  const selected = await menu.locator("[data-highlighted]").boundingBox();
  const bounds = (await menu.boundingBox())!;
  expect(Math.abs(bounds.height - 320)).toBeLessThanOrEqual(1);
  expect((await heading.boundingBox())!.y).toBe(initialTop);
  expect(selected!.y + selected!.height).toBeLessThanOrEqual(
    bounds.y + bounds.height,
  );
  await page.screenshot({ path: testInfo.outputPath("skill-menu-scroll.png") });
});
