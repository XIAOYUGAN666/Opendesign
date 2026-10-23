import { expect, test, type Page } from "@playwright/test";
import type {
  PluginOperationV3,
  PluginViewV2,
  PluginConnectionStateV1,
} from "../../src/lib/plugins/generated/host-contract.v3";
import type {
  ToolPreferenceUpdate,
  PluginTools,
  ToolPreferences,
} from "../../src/lib/plugins/agent-client";

type FixtureControl = {
  commands: { command: string; packageId: string }[];
  setBusy(id: string, value: boolean): void;
  setVerificationState(state: PluginConnectionStateV1): void;
  patch(id: string, update: Partial<PluginViewV2>): void;
  view(id: string): PluginViewV2;
  emitOperation(operation: PluginOperationV3): void;
  operation(id: string): PluginOperationV3;
};
declare global {
  interface Window {
    __pluginE2E: FixtureControl;
  }
}
const diagnostics = new WeakMap<Page, { type: string; message: string }[]>();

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
  await expect(page.getByLabel("插件状态")).toContainText("已安装");
  await expect(page.getByRole("switch", { name: "启用插件" })).toBeChecked();
  await expect(page.getByLabel("插件状态")).toContainText("缺少凭据");
  await expect(page.getByText("inspect", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "保存普通配置" }).click();
  await expect(
    page.getByText("普通配置已保存，下一新任务生效。"),
  ).toBeVisible();
  await page.getByRole("button", { name: "关闭详情" }).click();
  await page.getByRole("button", { name: /^Dlubal RFEM/u }).click();
  await expect(guide).toHaveCount(0);
  await page.getByRole("button", { name: "连接设置" }).click();
  await guide.getByLabel("Dlubal API Key").fill("fixture-not-a-business-key");
  await guide.getByRole("button", { name: "保存并验证连接" }).click();
  await expect(
    guide.getByText("软件或 API 服务暂不可用，请检查软件状态及网络连接", {
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    guide.getByText(
      "本次连接验证结果：软件或 API 服务暂不可用，请检查软件状态及网络连接",
      {
        exact: true,
      },
    ),
  ).toBeVisible();
  await expect(guide.getByLabel("Dlubal API Key")).toHaveValue("");
  await expect(
    guide.getByText("已配置；留空保留现有凭据，输入新值可更换。", {
      exact: false,
    }),
  ).toBeVisible();
  await guide.getByLabel("Dlubal API Key").fill("replacement-fixture-value");
  await guide.getByRole("button", { name: "保存并验证连接" }).click();
  await expect(guide.getByLabel("Dlubal API Key")).toHaveValue("");
  await expect(
    guide.getByRole("button", { name: "保存并验证连接" }),
  ).toBeEnabled();
  await guide.getByRole("button", { name: "稍后设置" }).click();
  await expect(page.getByLabel("插件状态")).not.toContainText("已连接");
  await page.getByRole("button", { name: "卸载", exact: true }).click();
  await page.getByRole("button", { name: "确认卸载" }).click();
  await expect(
    page.getByRole("button", { name: "安装", exact: true }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await expect(page.getByRole("switch", { name: "启用插件" })).toBeChecked();
  await expect(guide).toHaveCount(0);
  await page.getByRole("button", { name: "连接设置" }).click();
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
  const select = page.getByRole("combobox", { name: "inspect 审批偏好" });
  await expect(select).toHaveValue("ask");
  for (const permission of ["disabled", "allow", "ask"]) {
    const request = page.waitForRequest(
      (request) =>
        request.method() === "PUT" &&
        request.url().endsWith("/packages/dlubal-rfem/tool-preferences"),
    );
    await select.selectOption(permission);
    expect((await request).postDataJSON()).toMatchObject({
      identity: { packageId: "dlubal-rfem" },
      tools: [{ nativeToolName: "inspect", permission }],
    });
    await expect(select).toHaveValue(permission);
  }
  await select.selectOption("allow");
  await expect(select).toHaveValue("allow");
  await page.getByRole("button", { name: "关闭详情" }).click();
  await page.getByRole("button", { name: /^Rhino/u }).click();
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await expect(select).toHaveValue("ask");
  await page.getByRole("button", { name: "关闭详情" }).click();
  await page.getByRole("button", { name: /^Dlubal RFEM/u }).click();
  await expect(select).toHaveValue("allow");
});

test("saved credentials preserve real error categories without claiming readiness", async ({
  page,
}) => {
  await openPlugin(page);
  await page.getByRole("button", { name: "安装", exact: true }).click();
  const guide = page.getByRole("dialog", {
    name: "配置 Dlubal RFEM",
    exact: true,
  });
  await guide.getByLabel("Dlubal API Key").fill("fixture-only-value");
  await guide.getByRole("button", { name: "保存并验证连接" }).click();
  await expect(
    guide.getByText("软件或 API 服务暂不可用，请检查软件状态及网络连接", {
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    guide.getByText(
      "本次连接验证结果：软件或 API 服务暂不可用，请检查软件状态及网络连接",
      {
        exact: true,
      },
    ),
  ).toBeVisible();
  for (const [state, message] of [
    ["authenticationFailed", "认证失败，请检查凭据"],
    ["authorizationRestricted", "API 授权受限"],
    ["quotaRestricted", "API 配额受限"],
    ["unsupportedSoftwareVersion", "软件构建不兼容"],
  ] as const) {
    await page.evaluate(
      (state) => window.__pluginE2E.setVerificationState(state),
      state,
    );
    await guide.getByRole("button", { name: "验证连接", exact: true }).click();
    await expect(guide.getByText(message, { exact: true })).toBeVisible();
    await expect(guide.getByLabel("Dlubal API Key")).toHaveValue("");
  }
  await guide.getByRole("button", { name: "删除 Dlubal API Key" }).click();
  await expect(
    guide.getByText("需要配置必需凭据", { exact: true }),
  ).toBeVisible();
  await expect(
    guide.getByRole("button", { name: "验证连接", exact: true }),
  ).toBeDisabled();
});

test("busy maintenance stays installed until the existing task releases resources", async ({
  page,
}) => {
  await openPlugin(page, "Rhino");
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await expect(page.getByRole("switch", { name: "启用插件" })).toBeChecked();
  await page.evaluate(() => window.__pluginE2E.setBusy("rhino", true));
  await page.getByRole("button", { name: "卸载", exact: true }).click();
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
  await page.getByRole("button", { name: "卸载", exact: true }).click();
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
  await expect(page.getByLabel("插件状态")).toContainText("等待激活");
  await page.getByRole("button", { name: "关闭详情" }).click();
  await expect(page).toHaveURL(/\/plugins$/u);
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await context.setOffline(true);
  await page.getByRole("button", { name: "刷新插件" }).click();
  await expect(page.getByRole("button", { name: /^Rhino/u })).toBeVisible();
  await context.setOffline(false);
});

test("Rhino installs before software activation without a credential prompt", async ({
  page,
}) => {
  await openPlugin(page, "Rhino");
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await expect(page.getByRole("switch", { name: "启用插件" })).toBeChecked();
  await expect(page.getByLabel("插件状态")).toContainText("等待激活");
  await expect(page.getByRole("dialog", { name: /^配置 /u })).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: /启动 Rhino|停止 Rhino|强制停止/u }),
  ).toHaveCount(0);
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
  await expect(page.getByRole("alert")).toContainText("安装已取消");
  await expect(page.getByLabel("插件状态")).toContainText("未安装");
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
  test(`plugin dialogs remain keyboard accessible at ${viewport.width}x${viewport.height} in light dark and system themes`, async ({
    page,
  }) => {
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
      const dialog = page.getByRole("dialog", { name: "Rhino", exact: true });
      await expect(dialog).toBeVisible();
      expect(
        await dialog.evaluate((element) =>
          element.contains(document.activeElement),
        ),
      ).toBe(true);
      const box = await dialog.boundingBox();
      expect(box!.x).toBeGreaterThanOrEqual(0);
      expect(box!.x + box!.width).toBeLessThanOrEqual(viewport.width + 1);
      await expect(
        page.getByRole("button", { name: "安装", exact: true }),
      ).toBeInViewport();
      await page.screenshot({
        animations: "disabled",
        path: `C:/Users/Public/opendesign-t28-screenshots/plugins-${viewport.width}-${theme}.png`,
      });
      await page.keyboard.press("Escape");
      await expect(dialog).toHaveCount(0);
      await search.fill("");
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
  const preference = page.getByRole("combobox", { name: "inspect 审批偏好" });
  await preference.selectOption("allow");
  await expect(preference).toHaveValue("ask");
  await expect(
    page.getByRole("status").filter({ hasText: "操作未完成" }),
  ).toBeVisible();
  expect(attempts).toBe(1);
});
