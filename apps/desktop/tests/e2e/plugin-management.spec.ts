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
  delaySkillReads(milliseconds: number): void;
  failOperation(id: string): void;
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
  await page.getByRole("button", { name, exact: true }).click();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
}

async function installDetail(page: Page) {
  await page.getByRole("button", { name: "安装", exact: true }).click();
  const toggle = page.getByRole("switch", { name: "启用插件", exact: true });
  await expect(
    page.getByRole("switch", {
      name: "启用插件",
      exact: true,
      includeHidden: true,
    }),
  ).toBeAttached();
  const dialog = page.getByRole("dialog", {
    name: "Dlubal RFEM 设置",
    exact: true,
  });
  if (await dialog.isVisible())
    await dialog.getByRole("button", { name: "取消", exact: true }).click();
  await expect(toggle).toBeVisible();
  await expect(toggle).not.toBeChecked();
}
async function menuAction(page: Page, action: string) {
  await page.getByRole("button", { name: "插件操作", exact: true }).click();
  await page.getByRole("menuitem", { name: action, exact: true }).click();
}

async function resolveCssValue(page: Page, property: string, value: string) {
  return page.evaluate(
    ({ property, value }) => {
      const probe = document.createElement("div");
      probe.style.position = "fixed";
      probe.style.visibility = "hidden";
      probe.style.outlineStyle = "solid";
      probe.style.setProperty(property, value);
      document.body.append(probe);
      try {
        return getComputedStyle(probe).getPropertyValue(property);
      } finally {
        probe.remove();
      }
    },
    { property, value },
  );
}

for (const [width, height] of [
  [1440, 900],
  [1024, 768],
  [1920, 1080],
  [390, 844],
]) {
  for (const theme of ["light", "dark"] as const) {
    test(`catalog geometry navigation and overlays ${width} ${theme}`, async ({
      page,
    }, testInfo) => {
      await page.setViewportSize({ width, height });
      await page.emulateMedia({ colorScheme: theme, reducedMotion: "reduce" });
      await page.goto("/plugins");
      const cards = page
        .getByRole("list", { name: "插件目录" })
        .locator('[data-slot="item"]');
      await expect(cards).toHaveCount(2);
      const geometry = await cards.evaluateAll((items) =>
        items.map((item) => {
          const rect = item.getBoundingClientRect();
          const icon = item
            .querySelector("div.pointer-events-none")!
            .getBoundingClientRect();
          const title = item.querySelector("span[id]")!.getBoundingClientRect();
          const description = item.querySelector("p")!.getBoundingClientRect();
          const action = item
            .querySelector('button[aria-label="安装"]')!
            .getBoundingClientRect();
          return {
            height: rect.height,
            icon: [icon.width, icon.height, icon.y - rect.y],
            titleY: title.y - rect.y,
            descriptionHeight: description.height,
            actionY: action.y - rect.y,
            actionHeight: action.height,
          };
        }),
      );
      expect(geometry[0]).toEqual(geometry[1]);
      expect(geometry[0].icon).toEqual([36, 36, 19]);
      expect(geometry[0].descriptionHeight).toBe(40);
      const first = cards.first();
      const before = await first.boundingBox();
      const cardAction = first.getByRole("button", {
        name: "Dlubal RFEM",
        exact: true,
      });
      const restingBackground = await cardAction.evaluate(
        (element) => getComputedStyle(element).backgroundColor,
      );
      await cardAction.hover();
      // The outline Item is flat. Its full-card public ghost Button owns
      // interaction feedback; hover must change its surface without reflow.
      await expect(cardAction).toHaveCSS(
        "background-color",
        await resolveCssValue(
          page,
          "background-color",
          "var(--ds-background-neutral-subtle-hovered)",
        ),
      );
      await expect(cardAction).not.toHaveCSS(
        "background-color",
        restingBackground,
      );
      expect(await first.boundingBox()).toEqual(before);
      await page.keyboard.press("Tab");
      await cardAction.focus();
      await expect(cardAction).toBeFocused();
      await expect(cardAction).toHaveCSS("outline-style", "solid");
      await expect(cardAction).toHaveCSS(
        "outline-width",
        await resolveCssValue(
          page,
          "outline-width",
          "var(--ds-border-width-focused)",
        ),
      );
      await expect(cardAction).toHaveCSS(
        "outline-color",
        await resolveCssValue(
          page,
          "outline-color",
          "var(--ds-border-focused)",
        ),
      );
      expect(await first.boundingBox()).toEqual(before);
      await page.getByRole("combobox", { name: "选择类别" }).click();
      await expect(
        page.getByRole("option", { name: "所有类别", exact: true }),
      ).toBeVisible();
      await expect(
        page.locator('[data-slot="select-separator"]'),
      ).toBeVisible();
      await page.keyboard.press("Escape");
      await page.getByRole("button", { name: "Rhino", exact: true }).focus();
      await page.keyboard.press("Enter");
      await expect(
        page.getByRole("heading", { name: "Rhino", exact: true }),
      ).toBeVisible();
      await expect(
        page.getByRole("region", { name: "软件连接", exact: true }),
      ).toHaveCount(0);
      await installDetail(page);
      await page
        .getByRole("button", { name: "查看技能 rhino-workflow" })
        .click();
      const preview = page.getByRole("dialog", {
        name: "rhino-workflow",
        exact: true,
      });
      await expect(preview).toBeVisible();
      const hit = await preview.evaluate((el) => {
        const r = el.getBoundingClientRect();
        return el.contains(
          document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2),
        );
      });
      expect(hit).toBe(true);
      await page.screenshot({
        path: testInfo.outputPath("skill-overlay.png"),
        animations: "disabled",
      });
      await page.keyboard.press("Escape");
      await expect(preview).toHaveCount(0);
      await expect(
        page.getByRole("button", { name: "查看技能 rhino-workflow" }),
      ).toBeFocused();
      await page.getByRole("button", { name: "返回插件", exact: true }).click();
      await expect(cards).toHaveCount(2);
      await page.screenshot({
        path: testInfo.outputPath("catalog.png"),
        animations: "disabled",
      });
      expect(diagnostics.get(page)).toEqual([]);
    });
  }
}

test("installed cards use management menu and uninstall without confirmation", async ({
  page,
}) => {
  await openPlugin(page, "Rhino");
  await installDetail(page);
  await page.getByRole("button", { name: "返回插件" }).click();
  const card = page
    .getByRole("list", { name: "插件目录" })
    .locator('[data-slot="item"]')
    .filter({ has: page.getByRole("button", { name: "Rhino", exact: true }) });
  await card.getByRole("button", { name: "更多操作" }).hover();
  await card.getByRole("button", { name: "更多操作" }).click();
  const menu = page.getByRole("menu");
  await expect(menu.getByRole("menuitem")).toHaveText(["管理", "卸载"]);
  await expect(
    menu.locator('[data-slot="dropdown-menu-separator"]'),
  ).toBeVisible();
  await menu.getByRole("menuitem", { name: "管理", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Rhino", exact: true }),
  ).toBeVisible();
  await menuAction(page, "卸载");
  await expect(page.getByRole("alertdialog")).toHaveCount(0);
  await expect(
    page.getByRole("button", { name: "安装", exact: true }),
  ).toBeEnabled();
});

test("configured blank key save retains credential and never reconnects", async ({
  page,
}) => {
  await openPlugin(page);
  await installDetail(page);
  await menuAction(page, "设置");
  const dialog = page.getByRole("dialog", {
    name: "Dlubal RFEM 设置",
    exact: true,
  });
  await dialog.getByLabel("Dlubal API Key").fill("synthetic-credential");
  await dialog.getByRole("button", { name: "保存", exact: true }).click();
  await expect(dialog.getByLabel("Dlubal API Key")).toHaveValue("");
  await expect(dialog.getByLabel("Dlubal API Key")).toHaveAttribute(
    "placeholder",
    "留空以继续使用已保存的 API Key",
  );
  const before = await page.evaluate(
    () =>
      window.__pluginE2E.commands.filter((x) => x.command === "setSecret")
        .length,
  );
  await dialog.getByRole("button", { name: "保存", exact: true }).click();
  await expect(dialog.getByText("设置已保存", { exact: true })).toBeVisible();
  expect(
    await page.evaluate(
      () =>
        window.__pluginE2E.commands.filter((x) => x.command === "setSecret")
          .length,
    ),
  ).toBe(before);
  expect(
    await page.evaluate(() =>
      window.__pluginE2E.commands.filter((x) =>
        ["deleteSecret", "connect"].includes(x.command),
      ),
    ),
  ).toEqual([]);
  expect(await dialog.boundingBox()).toMatchObject({ width: 560 });
  // The one shared Toast viewport clears the title bar and follows its public
  // width/layer contract; saving an empty field still retains the credential.
  const viewport = page.locator('[data-slot="toast-viewport"]');
  await expect(viewport).toHaveCount(1);
  await expect(viewport).toHaveCSS(
    "top",
    await resolveCssValue(
      page,
      "top",
      "calc(var(--window-titlebar-height) + var(--ds-space-200))",
    ),
  );
  await expect(viewport).toHaveCSS(
    "width",
    await resolveCssValue(
      page,
      "width",
      "min(400px, calc(100vw - var(--ds-space-200) * 2))",
    ),
  );
  await expect(viewport).toHaveCSS(
    "z-index",
    await resolveCssValue(page, "z-index", "var(--layer-toast)"),
  );
  const toastBounds = await viewport.boundingBox();
  expect(
    Math.abs(
      toastBounds!.x + toastBounds!.width / 2 - page.viewportSize()!.width / 2,
    ),
  ).toBeLessThan(1);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "插件操作" })).toBeFocused();
});

test("installation cancel returns to uninstalled and ignores late progress", async ({
  page,
}) => {
  await openPlugin(page, "Rhino");
  await page.getByRole("button", { name: "安装", exact: true }).click();
  const cancel = page.getByRole("button", { name: "取消安装", exact: true });
  await expect(cancel).toBeVisible();
  await cancel.hover();
  await cancel.click();
  await expect(
    page.getByRole("button", { name: "安装", exact: true }),
  ).toBeEnabled();
  await page.waitForTimeout(1200);
  await expect(page.getByRole("switch", { name: "启用插件" })).toHaveCount(0);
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
    await installDetail(page);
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
    for (const option of await page.getByRole("option").all()) {
      expect(
        await option.evaluate((el) => {
          const r = el.getBoundingClientRect();
          return el.contains(
            document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2),
          );
        }),
      ).toBe(true);
    }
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
      panel.getByRole("button", { name: "只读工具", exact: true }),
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
      panel.getByRole("button", { name: "只读工具", exact: true }),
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

test("cold content shimmers and warm preview keeps cached content", async ({
  page,
}) => {
  await openPlugin(page, "Rhino");
  await installDetail(page);
  await page.evaluate(() => window.__pluginE2E.delaySkillReads(800));
  const open = page.getByRole("button", { name: "查看技能 rhino-workflow" });
  await open.click();
  const dialog = page.getByRole("dialog", {
    name: "rhino-workflow",
    exact: true,
  });
  await expect(dialog.locator('[data-slot="skeleton"]').first()).toBeVisible();
  const animation = await dialog
    .locator('[data-slot="skeleton"]')
    .first()
    .evaluate((el) => getComputedStyle(el).animationName);
  expect(animation).not.toBe("none");
  await expect(dialog.getByText("Synthetic browser fixture.")).toBeVisible();
  await page.keyboard.press("Escape");
  await open.click();
  await expect(dialog.getByText("Synthetic browser fixture.")).toBeVisible();
  await expect(dialog.locator('[data-slot="skeleton"]')).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(open).toBeFocused();
});

test("category path and content keep fixed horizontal position with scrollbar", async ({
  page,
}) => {
  await page.goto("/plugins");
  const category = page
    .getByRole("heading", { name: "工程设计" })
    .getByRole("button");
  await category.click();
  const back = page.getByRole("button", { name: "返回插件", exact: true });
  await expect(
    page.getByRole("heading", { name: "工程设计", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "添加", exact: true }),
  ).toHaveCount(0);
  const before = await back.boundingBox();
  const scroll = page.locator("main.overflow-y-auto").last();
  await scroll.evaluate((el) => {
    const filler = document.createElement("div");
    filler.style.height = "2000px";
    el.append(filler);
    el.scrollTop = 700;
  });
  expect(await back.boundingBox()).toEqual(before);
  await back.click();
  await expect(
    page.getByRole("heading", { name: "插件", exact: true }),
  ).toBeVisible();
});

test("browser zoom retains reachable catalog actions", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/plugins");
  await page.locator("html").evaluate((el) => {
    el.style.zoom = "1.25";
  });
  await page.getByRole("button", { name: "Rhino", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Rhino", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "安装", exact: true }),
  ).toBeInViewport();
  await expect(
    page.getByRole("button", { name: "返回插件", exact: true }),
  ).toBeInViewport();
  expect(
    await page.evaluate(
      () =>
        document.documentElement.scrollWidth <=
        document.documentElement.clientWidth,
    ),
  ).toBe(true);
});

test("failed update keeps the installed release and switch preference", async ({
  page,
}) => {
  await openPlugin(page, "Rhino");
  await installDetail(page);
  const before = await page.evaluate(() => window.__pluginE2E.view("rhino"));
  await menuAction(page, "更新");
  await expect(
    page.getByRole("button", { name: "取消更新", exact: true }),
  ).toBeVisible();
  await page.evaluate(() =>
    window.__pluginE2E.failOperation(
      window.__pluginE2E.view("rhino").operationId!,
    ),
  );
  await expect(
    page.getByRole("button", { name: "插件操作", exact: true }),
  ).toBeVisible();
  const after = await page.evaluate(() => window.__pluginE2E.view("rhino"));
  expect(after.pluginVersion).toBe(before.pluginVersion);
  expect(after.enabled).toBe(before.enabled);
  expect(after.installationState).toBe(before.installationState);
  await expect(
    page.getByRole("switch", { name: "启用插件", exact: true }),
  ).not.toBeChecked();
  await expect(
    page.locator('[data-slot="toast"][data-type="error"]').first(),
  ).toBeVisible();
});

test("same native tool names retain package identity and all three permissions", async ({
  page,
}) => {
  await openPlugin(page);
  await installDetail(page);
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
  await page.getByRole("button", { name: "Rhino", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Rhino", exact: true }),
  ).toBeVisible();
  await installDetail(page);
  await page.getByRole("button", { name: "写入/删除工具 (1)" }).click();
  await expect(
    select.getByRole("button", { name: "始终询问" }),
  ).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "返回插件" }).click();
  await page.getByRole("button", { name: "Dlubal RFEM", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Dlubal RFEM", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "写入/删除工具 (1)" }).click();
  await expect(
    select.getByRole("button", { name: "允许", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
});

test("late operation hints cannot regress a completed installation and offline refresh keeps the fixture catalog", async ({
  page,
  context,
}) => {
  await openPlugin(page, "Rhino");
  await installDetail(page);
  await expect(
    page.getByRole("switch", { name: "启用插件" }),
  ).not.toBeChecked();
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
  await expect(page.locator('[data-slot="dialog-content"]')).toHaveCount(0);
  await context.setOffline(true);
  await page.getByRole("button", { name: "刷新市场" }).click();
  await expect(page.getByRole("button", { name: /^Rhino/u })).toBeVisible();
  await context.setOffline(false);
});

test("installed package skills can be previewed and retain choices across the package switch", async ({
  page,
}) => {
  await openPlugin(page, "Rhino");
  await installDetail(page);
  const pluginSwitch = page.getByRole("switch", { name: "启用插件" });
  const skillSwitch = page.getByRole("switch", {
    name: "启用技能 rhino-workflow",
  });
  await pluginSwitch.check();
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
  await installDetail(page);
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
