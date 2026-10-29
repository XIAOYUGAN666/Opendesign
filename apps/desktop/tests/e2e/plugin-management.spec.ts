import { expect, test, type Page } from "@playwright/test";
import type {
  PluginOperationV3,
  PluginViewV3,
  SoftwareConnectionStateV1,
} from "../../src/lib/plugins/generated/host-contract.v3";
import type {
  ToolPreferenceUpdate,
  PluginTools,
  ToolPreferences,
} from "../../src/lib/plugins/agent-client";

type FixtureControl = {
  commands: { command: string; packageId: string }[];
  setBusy(id: string, value: boolean): void;
  setConnectionState(state: SoftwareConnectionStateV1): void;
  patch(id: string, update: Partial<PluginViewV3>): void;
  view(id: string): PluginViewV3;
  emitOperation(operation: PluginOperationV3): void;
  operation(id: string): PluginOperationV3;
};
declare global {
  interface Window {
    __pluginE2E: FixtureControl;
  }
}
const diagnostics = new WeakMap<Page, { type: string; message: string }[]>();

test("plugin asset fixtures render in the list and details across themes", async ({
  page,
}, testInfo) => {
  await page.setViewportSize({ width: 1000, height: 840 });
  await page.goto("/plugins");
  const rhino = page.getByRole("button").filter({ hasText: "Rhino" }).first();
  const cards = page
    .getByRole("list", { name: "插件目录" })
    .locator("li > button");
  await expect(cards).toHaveCount(2);
  const sizes = await cards.evaluateAll((elements) =>
    elements.map((element) => {
      const rect = element.getBoundingClientRect();
      return { width: rect.width, height: rect.height };
    }),
  );
  expect(sizes[0]).toEqual(sizes[1]);
  await expect(rhino.locator('[data-slot="item-description"]')).toHaveCSS(
    "-webkit-line-clamp",
    "2",
  );
  await expect(
    rhino.locator('img[src^="data:image/png;base64,"]'),
  ).toBeVisible();
  const iconSizes = await rhino
    .locator('[data-slot="item-media"]')
    .evaluate((media) => {
      const image = media.querySelector("img")!.getBoundingClientRect();
      const frame = media.getBoundingClientRect();
      return {
        image: [image.width, image.height],
        frame: [frame.width, frame.height],
      };
    });
  expect(iconSizes.image).toEqual(iconSizes.frame);
  await rhino.click();
  const detail = page.locator("main").last();
  await expect(
    detail.locator('header img[src^="data:image/png;base64,"]'),
  ).toBeVisible();
  await page.emulateMedia({ colorScheme: "dark" });
  await page.setViewportSize({ width: 820, height: 840 });
  await expect(detail.locator("header img")).toBeVisible();
  await page.screenshot({
    path: testInfo.outputPath("plugin-assets-dark.png"),
  });
  await expect(
    page.getByText("Synthetic fixture", { exact: true }),
  ).toBeVisible();
});

test.beforeEach(async ({ page }) => {
  const messages: { type: string; message: string }[] = [];
  diagnostics.set(page, messages);
  page.on("pageerror", (error) =>
    messages.push({ type: "pageerror", message: error.message }),
  );
  page.on("console", (message) => {
    if (message.type() === "error" || message.type() === "warning")
      messages.push({
        type: message.type(),
        message: message.text().slice(0, 2000),
      });
  });
  const preferences = new Map<string, ToolPreferences>();
  await page.route("**/plugin-runtime/packages/*/*", async (route) => {
    const [, packageId, action] = new URL(route.request().url()).pathname.match(
      /\/packages\/([^/]+)\/([^/]+)$/u,
    )!;
    const identity = {
      packageId,
      sourceIdentity: "github:XIAOYUGAN666/opendesign-plugins" as const,
    };
    const fingerprint = `sha256:${(packageId === "rhino" ? "a" : "b").repeat(64)}`;
    const current = preferences.get(packageId) ?? {
      schemaVersion: 2 as const,
      identity,
      revision: 1,
      tools: [
        {
          nativeToolName: "inspect",
          semanticFingerprint: fingerprint,
          permission: "ask" as const,
        },
      ],
    };
    let body: ToolPreferences | PluginTools;
    if (action === "tools") {
      body = {
        schemaVersion: 2,
        identity,
        revision: 1,
        activeThreadIds: [],
        toolCatalogDigest: `sha256:${"c".repeat(64)}`,
        tools: [
          {
            name: "inspect",
            title: "查看工程模型",
            description: `${packageId} 声明预览（测试，无工程 callable）`,
            semanticFingerprint: fingerprint,
            inputSchema: { type: "object", properties: {} },
            outputSchema: null,
            annotations: null,
            execution: null,
            icons: null,
            _meta: null,
          },
        ],
      };
    } else {
      if (route.request().method() === "PUT") {
        const update = route.request().postDataJSON() as ToolPreferenceUpdate;
        expect(update.identity).toEqual(identity);
        expect(update.expectedRevision).toBe(current.revision);
        body = {
          ...current,
          revision: current.revision + 1,
          tools: update.tools,
        };
        preferences.set(packageId, body);
      } else body = current;
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(body),
    });
  });
});
test.afterEach(async ({ page }, testInfo) => {
  await testInfo.attach("browser-diagnostics", {
    body: Buffer.from(
      JSON.stringify(
        {
          url: page.url(),
          title: await page.title(),
          messages: diagnostics.get(page) ?? [],
        },
        null,
        2,
      ),
    ),
    contentType: "application/json",
  });
});

async function openPlugin(page: Page, name = "Dlubal RFEM") {
  await page.goto("/plugins");
  await expect(page).toHaveTitle("OpenDesign");
  await expect(page.getByText(/PLUGIN_E2E_FIXTURE_ONLY/u)).toBeVisible();
  await page.getByRole("button", { name: new RegExp(`^${name}`, "u") }).click();
}

async function packageAction(page: Page, action: "更新" | "卸载") {
  await page.getByRole("button", { name: "插件操作" }).click();
  await page.getByRole("menuitem", { name: action, exact: true }).click();
}

test("RFEM installs enabled without software or Key and opens configuration only once", async ({
  page,
}) => {
  await openPlugin(page);
  await page.getByRole("button", { name: "安装", exact: true }).click();
  const guide = page.getByRole("dialog", {
    name: "配置 Dlubal RFEM",
    exact: true,
  });
  await expect(guide).toBeVisible();
  await expect(guide.getByLabel("Dlubal API Key")).toHaveAttribute(
    "type",
    "password",
  );
  await expect(
    guide.getByRole("link", { name: "Dlubal API Key 获取指南" }),
  ).toHaveAttribute("href", "https://apidocs.dlubal.com/access_control.html");
  await guide.getByRole("button", { name: "稍后设置" }).click();
  await expect(page.getByRole("button", { name: "插件操作" })).toBeVisible();
  await expect(page.getByLabel("插件状态")).toHaveCount(0);
  await expect(
    page.getByRole("complementary", { name: "插件详情" }).getByRole("heading"),
  ).toHaveText(["概览", "软件连接", "管理权限 (1)", "技能 (1)", "信息"]);
  await expect(page.getByRole("switch", { name: "启用插件" })).toBeChecked();
  await expect(
    page.getByRole("region", { name: "软件连接", exact: true }),
  ).toContainText("请先配置必需凭据，再点击重新连接。");
  await page.getByRole("button", { name: "写入/删除工具 (1)" }).click();
  await expect(page.getByText("inspect", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "保存普通配置" })).toHaveCount(
    0,
  );
  await expect(page.getByText("此插件没有普通配置字段。")).toHaveCount(0);
  await expect(
    page.getByRole("heading", { name: "配置", exact: true }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "返回插件" }).click();
  await page.getByRole("button", { name: /^Dlubal RFEM/u }).click();
  await expect(guide).toHaveCount(0);
  await page.getByRole("button", { name: /^(设置|更换) /u }).click();
  await guide.getByLabel("Dlubal API Key").fill("fixture-not-a-business-key");
  await guide.getByRole("button", { name: "保存凭据", exact: true }).click();
  await expect(guide.getByLabel("Dlubal API Key")).toHaveValue("");
  await expect(guide.getByText("等待连接", { exact: true })).toBeVisible();
  await expect(
    guide.getByText("已配置；留空保留现有凭据，输入新值可更换。", {
      exact: false,
    }),
  ).toBeVisible();
  expect(
    await page.evaluate(() =>
      window.__pluginE2E.commands.filter((item) => item.command === "connect"),
    ),
  ).toHaveLength(0);
  await guide.getByLabel("Dlubal API Key").fill("replacement-fixture-value");
  await guide.getByRole("button", { name: "保存凭据", exact: true }).click();
  await expect(guide.getByLabel("Dlubal API Key")).toHaveValue("");
  await expect(
    guide.getByRole("button", { name: "保存凭据", exact: true }),
  ).toBeEnabled();
  expect(
    await page.evaluate(() =>
      window.__pluginE2E.commands.filter((item) => item.command === "connect"),
    ),
  ).toHaveLength(0);
  await guide.getByRole("button", { name: "稍后设置" }).click();
  await expect(
    page.getByRole("region", { name: "软件连接", exact: true }),
  ).not.toContainText("已连接");
  await page
    .getByRole("region", { name: "软件连接", exact: true })
    .getByRole("button", { name: "重新连接", exact: true })
    .click();
  await expect(
    page
      .getByRole("region", { name: "软件连接", exact: true })
      .getByText("本机软件未启动，请启动后点击重新连接。", { exact: true }),
  ).toBeVisible();
  await packageAction(page, "卸载");
  await page.getByRole("button", { name: "确认卸载" }).click();
  await expect(
    page.getByRole("button", { name: "安装", exact: true }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await expect(page.getByRole("switch", { name: "启用插件" })).toBeChecked();
  await expect(guide).toHaveCount(0);
  await page.getByRole("button", { name: /^(设置|更换) /u }).click();
  await expect(guide.getByLabel("Dlubal API Key")).toHaveValue("");
  await expect(
    guide.getByRole("button", { name: "删除 Dlubal API Key" }),
  ).toBeEnabled();
});

test("same native tool names retain package identity and all three permissions", async ({
  page,
}) => {
  await openPlugin(page);
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await page
    .getByRole("dialog", { name: "配置 Dlubal RFEM", exact: true })
    .getByRole("button", { name: "稍后设置" })
    .click();
  await page.getByRole("button", { name: "写入/删除工具 (1)" }).click();
  const select = page.getByRole("group", { name: "inspect 审批偏好" });
  const labels = { disabled: "禁用", ask: "始终询问", allow: "允许" };
  await expect(
    select.getByRole("button", { name: "始终询问" }),
  ).toHaveAttribute("aria-pressed", "true");
  for (const permission of ["disabled", "allow", "ask"] as const) {
    const request = page.waitForRequest(
      (request) =>
        request.method() === "PUT" &&
        request.url().endsWith("/packages/dlubal-rfem/tool-preferences"),
    );
    await select
      .getByRole("button", { name: labels[permission], exact: true })
      .click();
    expect((await request).postDataJSON()).toMatchObject({
      identity: { packageId: "dlubal-rfem" },
      tools: [{ nativeToolName: "inspect", permission }],
    });
    await expect(
      select.getByRole("button", { name: labels[permission], exact: true }),
    ).toHaveAttribute("aria-pressed", "true");
  }
  await select.getByRole("button", { name: "允许", exact: true }).click();
  await expect(
    select.getByRole("button", { name: "允许", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "返回插件" }).click();
  await page.getByRole("button", { name: /^Rhino/u }).click();
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await page.getByRole("button", { name: "写入/删除工具 (1)" }).click();
  await expect(
    select.getByRole("button", { name: "始终询问" }),
  ).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "返回插件" }).click();
  await page.getByRole("button", { name: /^Dlubal RFEM/u }).click();
  await page.getByRole("button", { name: "写入/删除工具 (1)" }).click();
  await expect(
    select.getByRole("button", { name: "允许", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
});

test("saving credentials does not connect, and the generic connector control reports software state", async ({
  page,
}) => {
  await openPlugin(page);
  await page.getByRole("button", { name: "安装", exact: true }).click();
  const guide = page.getByRole("dialog", {
    name: "配置 Dlubal RFEM",
    exact: true,
  });
  await guide.getByLabel("Dlubal API Key").fill("fixture-only-value");
  await guide.getByRole("button", { name: "保存凭据", exact: true }).click();
  await expect(guide.getByRole("button", { name: "保存凭据" })).toBeEnabled();
  expect(
    await page.evaluate(() =>
      window.__pluginE2E.commands.filter((item) => item.command === "connect"),
    ),
  ).toHaveLength(0);
  await guide.getByRole("button", { name: "稍后设置" }).click();
  const connector = page.getByRole("region", { name: "软件连接" });
  await connector
    .getByRole("button", { name: "重新连接", exact: true })
    .click();
  await expect(
    connector.getByText("本机软件未启动，请启动后点击重新连接。", {
      exact: true,
    }),
  ).toBeVisible();
  for (const [state, message] of [
    ["connecting", "正在连接…"],
    ["unconfirmed", "待确认"],
    ["connected", "已连接"],
  ] as const) {
    await page.evaluate(
      (value) => window.__pluginE2E.setConnectionState(value),
      state,
    );
    await connector
      .getByRole("button", { name: "重新连接", exact: true })
      .click();
    await expect(connector.getByText(message, { exact: false })).toBeVisible();
  }
  expect(
    await page.evaluate(() =>
      window.__pluginE2E.commands.filter((item) => item.command === "connect"),
    ),
  ).toHaveLength(4);
});

test("busy maintenance stays installed until the existing task releases resources", async ({
  page,
}) => {
  await openPlugin(page, "Rhino");
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await expect(page.getByRole("switch", { name: "启用插件" })).toBeChecked();
  await page.evaluate(() => window.__pluginE2E.setBusy("rhino", true));
  await packageAction(page, "卸载");
  await page.getByRole("button", { name: "确认卸载" }).click();
  await expect(
    page.getByRole("status").filter({
      hasText: "现有任务仍在使用插件。请在原会话中结束任务后重试。",
    }),
  ).toBeVisible();
  await expect(page.getByRole("switch", { name: "启用插件" })).toBeChecked();
  await page.getByRole("switch", { name: "启用插件" }).uncheck();
  await expect(
    page.getByRole("switch", { name: "启用插件" }),
  ).not.toBeChecked();
  await page.evaluate(() => window.__pluginE2E.setBusy("rhino", false));
  await packageAction(page, "卸载");
  await page.getByRole("button", { name: "确认卸载" }).click();
  await expect(
    page.getByRole("button", { name: "安装", exact: true }),
  ).toBeEnabled();
  expect(
    await page.evaluate(() =>
      window.__pluginE2E.commands.filter(
        (item) => item.command === "uninstall",
      ),
    ),
  ).toHaveLength(2);
});

test("late operation hints cannot regress a completed installation and offline refresh keeps the fixture catalog", async ({
  page,
  context,
}) => {
  await openPlugin(page, "Rhino");
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await expect(page.getByRole("switch", { name: "启用插件" })).toBeChecked();
  await page.evaluate(() => {
    const id = window.__pluginE2E.view("rhino").operationId!;
    const current = window.__pluginE2E.operation(id);
    // Replaying an older event never changes the fixture owner's current view.
    window.__pluginE2E.emitOperation({
      schemaVersion: 3,
      operationId: id,
      packageId: "rhino",
      kind: "install",
      state: "running",
      stage: "downloading",
      revision: 1,
      canCancel: true,
      cancelRequested: false,
      startedAtMs: current.startedAtMs,
      updatedAtMs: current.startedAtMs,
    });
  });
  await expect(
    page.getByRole("button", { name: "插件操作", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "返回插件" }).click();
  await expect(page).toHaveURL(/\/plugins$/u);
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await context.setOffline(true);
  await page.getByRole("button", { name: "刷新插件" }).click();
  await expect(page.getByRole("button", { name: /^Rhino/u })).toBeVisible();
  await context.setOffline(false);
});

test("Rhino installs with one software reconnection action and no credential prompt", async ({
  page,
}) => {
  await openPlugin(page, "Rhino");
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await expect(page.getByRole("switch", { name: "启用插件" })).toBeChecked();
  await expect(
    page.getByRole("button", { name: "插件操作", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("dialog", { name: /^配置 /u })).toHaveCount(0);
  const connector = page.getByRole("region", { name: "软件连接", exact: true });
  await expect(
    connector.getByText("本机软件未启动，请启动后点击重新连接。", {
      exact: true,
    }),
  ).toBeVisible();
  await connector
    .getByRole("button", { name: "重新连接", exact: true })
    .click();
  await expect(
    connector.getByText("本机软件未启动，请启动后点击重新连接。", {
      exact: true,
    }),
  ).toBeVisible();

  await expect(
    page.getByRole("button", { name: /启动 Rhino|停止 Rhino|强制停止/u }),
  ).toHaveCount(0);
});

test("installed package skills can be previewed and retain choices across the package switch", async ({
  page,
}) => {
  await openPlugin(page, "Rhino");
  await page.getByRole("button", { name: "安装", exact: true }).click();
  const pluginSwitch = page.getByRole("switch", { name: "启用插件" });
  const skillSwitch = page.getByRole("switch", {
    name: "启用技能 rhino-workflow",
  });
  await expect(pluginSwitch).toBeChecked();
  await expect(skillSwitch).toBeChecked();
  const skillRow = page.getByRole("button", {
    name: "查看技能 rhino-workflow",
  });
  const layout = await skillRow.evaluate((button) => {
    const description = button.querySelector("span span:last-child")!;
    const row = button.parentElement!;
    const toggle = row.querySelector('[role="switch"]')!;
    return {
      clipped: description.scrollWidth > description.clientWidth,
      ellipsis: getComputedStyle(description).textOverflow,
      switchRight: toggle.getBoundingClientRect().right,
      rowRight: row.getBoundingClientRect().right,
    };
  });
  expect(layout.clipped).toBe(true);
  expect(layout.ellipsis).toBe("ellipsis");
  expect(layout.switchRight).toBeLessThanOrEqual(layout.rowRight);
  await page.getByRole("button", { name: "查看技能 rhino-workflow" }).click();
  await expect(
    page.getByRole("dialog", { name: "rhino-workflow" }),
  ).toContainText("Synthetic browser fixture.");
  await page.keyboard.press("Escape");
  await skillSwitch.uncheck();
  await expect(skillSwitch).not.toBeChecked();
  await pluginSwitch.uncheck();
  await expect(skillSwitch).toBeDisabled();
  await expect(skillSwitch).not.toBeChecked();
  await pluginSwitch.check();
  await expect(skillSwitch).toBeEnabled();
  await expect(skillSwitch).not.toBeChecked();
});

test("cancelled installation requires an explicit retry and never silently installs", async ({
  page,
}) => {
  await openPlugin(page, "Rhino");
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await page
    .getByRole("region", { name: "插件安装进度" })
    .getByRole("button", { name: "取消", exact: true })
    .click();
  await expect(
    page.getByRole("alert").filter({ hasText: "安装已取消" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "安装", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await expect(page.getByRole("switch", { name: "启用插件" })).toBeChecked();
  expect(
    await page.evaluate(() =>
      window.__pluginE2E.commands.filter((item) => item.command === "install"),
    ),
  ).toHaveLength(2);
});

for (const viewport of [
  { width: 1440, height: 900 },
  { width: 1024, height: 768 },
  { width: 1920, height: 1080 },
  { width: 390, height: 844 },
]) {
  test(`plugin details remain keyboard accessible at ${viewport.width}x${viewport.height} in light dark and system themes`, async ({
    page,
  }, testInfo) => {
    await page.setViewportSize(viewport);
    await page.emulateMedia({ reducedMotion: "reduce", colorScheme: "dark" });
    await page.goto("/plugins");
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    for (const [theme, label] of [
      ["light", "浅色"],
      ["dark", "深色"],
      ["system", "跟随系统"],
    ]) {
      await page.getByRole("button", { name: "切换主题" }).click();
      await page.getByRole("menuitem", { name: label, exact: true }).click();
      await expect(page.locator("html")).toHaveClass(
        theme === "light" ? /light/u : /dark/u,
      );
      const search = page.getByRole("searchbox", { name: "搜索插件" });
      await search.focus();
      await search.pressSequentially("Rhino");
      await expect(
        page.getByRole("button", { name: /^Dlubal RFEM/u }),
      ).toHaveCount(0);
      await search.press("Tab");
      await page.getByRole("button", { name: /^Rhino/u }).focus();
      await page.keyboard.press("Enter");
      const heading = page.getByRole("heading", { name: "Rhino", exact: true });
      await expect(heading).toBeFocused();
      await expect(page.getByRole("dialog")).toHaveCount(0);
      const box = await page
        .getByRole("navigation", { name: "breadcrumb" })
        .boundingBox();
      expect(box!.x).toBeGreaterThanOrEqual(0);
      expect(box!.x + box!.width).toBeLessThanOrEqual(viewport.width + 1);
      await expect(
        page.getByRole("button", { name: "安装", exact: true }),
      ).toBeInViewport();
      await page.screenshot({
        animations: "disabled",
        path: testInfo.outputPath(`plugins-${viewport.width}-${theme}.png`),
      });
      await page.getByRole("button", { name: "返回插件" }).click();
      await page.getByRole("searchbox", { name: "搜索插件" }).fill("");
    }
    expect(errors).toEqual([]);
  });
}

test("a conflicting permission save is read back without automatic replay", async ({
  page,
}) => {
  let attempts = 0;
  await page.route(
    "**/plugin-runtime/packages/dlubal-rfem/tool-preferences",
    async (route) => {
      if (route.request().method() !== "PUT") return route.fallback();
      attempts += 1;
      await route.fulfill({
        status: 409,
        contentType: "application/json",
        body: JSON.stringify({ error: { category: "preferenceConflict" } }),
      });
    },
  );
  await openPlugin(page);
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await page
    .getByRole("dialog", { name: "配置 Dlubal RFEM", exact: true })
    .getByRole("button", { name: "稍后设置" })
    .click();
  await page.getByRole("button", { name: "写入/删除工具 (1)" }).click();
  const preference = page.getByRole("group", { name: "inspect 审批偏好" });
  await preference.getByRole("button", { name: "允许", exact: true }).click();
  await expect(
    preference.getByRole("button", { name: "始终询问" }),
  ).toHaveAttribute("aria-pressed", "true");
  await expect(
    page.getByRole("status").filter({ hasText: "操作未完成" }),
  ).toBeVisible();
  expect(attempts).toBe(1);
});

for (const visual of [
  { width: 1280, theme: "light" },
  { width: 700, theme: "dark" },
] as const) {
  test(`group permissions, search boundaries and layout ${visual.width} ${visual.theme}`, async ({
    page,
  }, testInfo) => {
    await page.setViewportSize({ width: visual.width, height: 900 });
    await page.emulateMedia({ colorScheme: visual.theme });
    const identity = {
      packageId: "dlubal-rfem",
      sourceIdentity: "github:XIAOYUGAN666/opendesign-plugins" as const,
    };
    const fingerprint = `sha256:${"d".repeat(64)}`;
    const declarations: PluginTools = {
      schemaVersion: 2,
      identity,
      revision: 1,
      activeThreadIds: [],
      toolCatalogDigest: fingerprint,
      tools: [
        { name: "read_a", title: "Read A", readOnlyHint: true },
        { name: "read_b", title: "Read B", readOnlyHint: true },
        { name: "write", title: "Write model", readOnlyHint: false },
        {
          name: "read_unknown",
          title: "Unknown annotation",
          readOnlyHint: null,
        },
      ].map(({ readOnlyHint, ...tool }) => ({
        ...tool,
        semanticFingerprint: fingerprint,
        inputSchema: {},
        outputSchema: null,
        execution: null,
        icons: null,
        _meta: null,
        annotations: {
          readOnlyHint,
          destructiveHint: null,
          idempotentHint: null,
          openWorldHint: null,
          title: null,
        },
        description:
          tool.name === "read_a"
            ? "Read model geometry and inspect the engineering state. ".repeat(
                20,
              )
            : "A concise tool description.",
      })),
    };
    let current: ToolPreferences = {
      schemaVersion: 2,
      identity,
      revision: 1,
      tools: declarations.tools.map((tool, index) => ({
        nativeToolName: tool.name,
        semanticFingerprint: fingerprint,
        permission: index === 0 ? "allow" : "ask",
      })),
    };
    const updates: ToolPreferenceUpdate[] = [];
    await page.route(
      "**/plugin-runtime/packages/dlubal-rfem/*",
      async (route) => {
        const action = new URL(route.request().url()).pathname
          .split("/")
          .at(-1);
        if (route.request().method() === "PUT") {
          const update = route.request().postDataJSON() as ToolPreferenceUpdate;
          expect(update.expectedRevision).toBe(current.revision);
          expect(update.identity).toEqual(identity);
          updates.push(update);
          current = {
            ...current,
            revision: current.revision + 1,
            tools: update.tools,
          };
        }
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify(action === "tools" ? declarations : current),
        });
      },
    );
    await openPlugin(page);
    await page.getByRole("button", { name: "安装", exact: true }).click();
    await page
      .getByRole("dialog", { name: "配置 Dlubal RFEM", exact: true })
      .getByRole("button", { name: "稍后设置" })
      .click();
    const panel = page.getByRole("region", { name: "工具", exact: true });
    const readGroup = panel.getByRole("combobox", { name: "只读工具整组权限" });
    const writeGroup = panel.getByRole("combobox", {
      name: "写入/删除工具整组权限",
    });
    await expect(readGroup.locator('[data-slot="select-value"]')).toHaveText(
      "混合",
    );
    await readGroup.click();
    await expect(page.getByRole("option")).toHaveCount(3);
    await page.getByRole("option", { name: "禁用", exact: true }).click();
    await expect(readGroup.locator('[data-slot="select-value"]')).toHaveText(
      "禁用",
    );
    expect(updates).toHaveLength(1);
    expect(current.tools.map((tool) => tool.permission)).toEqual([
      "disabled",
      "disabled",
      "ask",
      "ask",
    ]);
    await panel.getByRole("button", { name: "只读工具 (2)" }).click();
    await panel.getByRole("button", { name: "写入/删除工具 (2)" }).click();
    const readA = panel.getByRole("group", { name: "read_a 审批偏好" });
    await readA.getByRole("button", { name: "允许", exact: true }).click();
    await expect(readGroup.locator('[data-slot="select-value"]')).toHaveText(
      "混合",
    );
    await panel.getByRole("searchbox").fill("read_b");
    await expect(readGroup).toBeDisabled();
    await expect(readGroup.locator('[data-slot="select-value"]')).toHaveText(
      "禁用",
    );
    await expect(
      panel.getByRole("button", { name: "只读工具 (1)" }),
    ).toBeVisible();
    await expect(writeGroup).toHaveCount(0);
    const readB = panel.getByRole("group", { name: "read_b 审批偏好" });
    await readB.getByRole("button", { name: "始终询问" }).click();
    await expect(readGroup.locator('[data-slot="select-value"]')).toHaveText(
      "始终询问",
    );
    expect(current.tools.map((tool) => tool.permission)).toEqual([
      "allow",
      "ask",
      "ask",
      "ask",
    ]);
    await panel.getByRole("searchbox").fill("");
    await expect(readGroup).toBeEnabled();
    await expect(readGroup.locator('[data-slot="select-value"]')).toHaveText(
      "混合",
    );
    await expect(
      panel.getByRole("button", { name: "只读工具 (2)" }),
    ).toHaveAttribute("aria-expanded", "true");
    await panel.getByRole("button", { name: "展开说明" }).click();
    await expect(panel.getByRole("button", { name: "收起说明" })).toBeVisible();
    const control = await readA.boundingBox();
    expect(control!.height).toBeLessThan(40);
    expect(
      await panel.evaluate(
        (element) => element.scrollWidth <= element.clientWidth,
      ),
    ).toBe(true);
    await panel.getByRole("button", { name: "收起说明" }).click();
    await panel.screenshot({
      path: testInfo.outputPath("tool-permissions.png"),
      animations: "disabled",
    });
    await readGroup.focus();
    await page.keyboard.press("ArrowDown");
    await expect(page.getByRole("listbox")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("listbox")).toHaveCount(0);
    await readA.getByRole("button", { name: "允许", exact: true }).click();
    expect(updates).toHaveLength(3);
    expect(diagnostics.get(page)).toEqual([]);
  });
}
