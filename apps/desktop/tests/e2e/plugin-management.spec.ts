import { expect, test, type Page } from "@playwright/test";

const connectorId = `ci_${"f".repeat(32)}`;
const toolNames = [
  "run_command",
  "execute_rhinoscript_python_code",
  "execute_rhinocommon_csharp_code",
  "get_document_summary",
];
const toolCatalogDigest = `sha256:${"b".repeat(64)}`;

async function expectNoRhinoApplicationControls(page: Page) {
  await expect(
    page.getByRole("button", {
      name: /启动|停止|端口|Workspace|Workspace|文件|实例|mcpstart|mcpstop/iu,
    }),
  ).toHaveCount(0);
  await expect(page.getByRole("textbox")).toHaveCount(0);
  await expect(page.getByText(/mcpstart|mcpstop/iu)).toHaveCount(0);
}

test("shared plugin management covers the Rhino fixture lifecycle and preserves RFEM", async ({
  page,
}) => {
  test.setTimeout(90_000);
  let preferences: {
    nativeToolName: string;
    enabled: boolean;
    approval: string;
  }[] = toolNames.map((nativeToolName) => ({
    nativeToolName,
    enabled: nativeToolName === "get_document_summary",
    approval: "ask",
  }));
  let preferenceRevision = 1;
  let preferenceWrite: unknown;

  await page.route("**/plugin-runtime/connectors/*/tools", async (route) => {
    const path = new URL(route.request().url()).pathname;
    const requestedConnector = path.split("/").at(-2);
    const tools =
      requestedConnector === connectorId
        ? preferences.map((preference) => ({
            name: preference.nativeToolName,
            ...preference,
            risk:
              preference.nativeToolName === "get_document_summary"
                ? "read_only"
                : "write",
            title: null,
            description: null,
          }))
        : [];
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        schemaVersion: 1,
        connectorInstanceId: requestedConnector,
        generation: 7,
        revision: preferenceRevision,
        toolCatalogDigest,
        tools,
      }),
    });
  });
  await page.route(
    "**/plugin-runtime/connectors/*/tool-preferences",
    async (route) => {
      if (route.request().method() === "PUT") {
        preferenceWrite = route.request().postDataJSON();
        const update = preferenceWrite as {
          tools: typeof preferences;
        };
        preferences = update.tools;
        preferenceRevision += 1;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          schemaVersion: 1,
          connectorInstanceId: connectorId,
          generation: 7,
          revision: preferenceRevision,
          tools: preferences,
        }),
      });
    },
  );

  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/plugins");
  await expect(page.getByText(/RHINO_E2E_FIXTURE_ONLY/u)).toBeVisible();
  await expect(
    page.getByRole("button", { name: /Dlubal RFEM/u }),
  ).toBeVisible();
  await expect(page.getByRole("list", { name: "插件目录" })).toHaveClass(
    /md:grid-cols-2/u,
  );
  await expect(page.getByRole("dialog")).toHaveCount(0);
  const rhinoCard = page.getByRole("button", { name: /^Rhino/u });
  await expect(rhinoCard).toBeVisible();
  await rhinoCard.click();
  await expect(page).toHaveURL(/\/plugins\?package=rhino$/u);
  await expect(page.getByLabel("Rhino 连接状态")).toContainText("未安装");
  await expectNoRhinoApplicationControls(page);

  await page.getByRole("button", { name: "安装 Rhino 内插件" }).click();
  const operationProgress = page.getByRole("region", {
    name: "插件安装进度",
  });
  await expect(operationProgress).toContainText("下载插件包");
  await expect(operationProgress).toContainText("/ 1000 B");

  await page.getByRole("button", { name: "关闭详情" }).click();
  await page.getByRole("link", { name: "知识库" }).click();
  await expect(page).toHaveURL(/\/knowledge$/u);
  await page.getByRole("link", { name: "插件" }).click();
  await expect(page).toHaveURL(/\/plugins$/u);
  await page.getByRole("button", { name: /^Rhino/u }).click();
  await expect(page).toHaveURL(/\/plugins\?package=rhino$/u);
  await expect(
    page
      .getByRole("status", { name: "" })
      .filter({ hasText: "安装完成" })
      .first(),
  ).toBeVisible();

  await expect(page.getByLabel("Rhino 连接状态")).toContainText(
    "等待 Rhino 重新加载",
  );
  await expect(page.getByText(/请手动关闭并重新打开 Rhino/u)).toBeVisible();
  await expectNoRhinoApplicationControls(page);

  await page
    .getByRole("button", { name: "模拟 Bridge 注册（仅 E2E）" })
    .click();
  await expect(page.getByLabel("Rhino 连接状态")).toContainText("已连接");
  await expect(page.getByText("run_command", { exact: true })).toBeVisible();
  for (const name of toolNames.slice(0, 3)) {
    await expect(page.getByLabel(`启用 ${name}`)).not.toBeChecked();
    await expect(page.getByLabel(`${name} 审批偏好`)).toHaveValue("ask");
  }
  await expectNoRhinoApplicationControls(page);

  await page.getByLabel("启用 run_command").check();
  await expect
    .poll(() => preferenceWrite)
    .toMatchObject({
      expectedGeneration: 7,
      expectedRevision: 1,
      tools: expect.arrayContaining([
        expect.objectContaining({
          nativeToolName: "run_command",
          enabled: true,
          approval: "ask",
        }),
      ]),
    });
  await expect(page.getByLabel("启用 run_command")).toBeChecked();
  await expectNoRhinoApplicationControls(page);

  await page.getByRole("button", { name: "模拟 Rhino 断开（仅 E2E）" }).click();
  await expect(page.getByLabel("Rhino 连接状态")).toContainText(
    "等待内插件连接",
  );
  await expect(
    page.getByText("连接器附加到 Agent 后显示实际工具。"),
  ).toBeVisible();
  await expectNoRhinoApplicationControls(page);

  await page.getByRole("button", { name: "模拟安装冲突（仅 E2E）" }).click();
  await expect(page.getByLabel("Rhino 连接状态")).toContainText("需要修复");
  await expect(
    page.getByText(
      "操作未完成：已安装内容与发布记录不一致，请使用明确的修复操作。",
      { exact: true },
    ),
  ).toBeVisible();
  await expectNoRhinoApplicationControls(page);

  await page.getByRole("button", { name: "重试修复" }).click();
  await expect(page.getByLabel("Rhino 连接状态")).toContainText(
    "等待内插件连接",
  );
  await expectNoRhinoApplicationControls(page);

  await page.getByRole("button", { name: "卸载", exact: true }).click();
  await expect(page.getByRole("alertdialog")).toContainText(
    "卸载 Rhino 内插件",
  );
  await page.getByRole("button", { name: "卸载并保留配置" }).click();
  await expect(page.getByLabel("Rhino 连接状态")).toContainText("未安装");
  await expectNoRhinoApplicationControls(page);

  await page.getByRole("button", { name: "关闭详情" }).click();
  await page.getByRole("button", { name: /Dlubal RFEM/u }).click();
  await expect(page).toHaveURL(/\/plugins\?package=dlubal-rfem$/u);
  await expect(
    page.getByRole("heading", { level: 2, name: "Dlubal RFEM" }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "RFEM 插件操作" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "安装" }).click();
  await expect(page.getByText("已安装", { exact: true })).toBeVisible();

  const key = page.locator('input[aria-label="Dlubal API 密钥"]');
  await key.fill("deterministic-fixture-value");
  await page.getByRole("button", { name: "保存" }).click();
  await expect(key).toHaveValue("");
  await expect(page.getByText("已安全保存；原值不会显示。")).toBeVisible();

  await page.getByRole("button", { name: "启动" }).click();
  await expect(
    page.getByLabel("插件状态").getByText("运行中", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("已连接 Agent", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "停止" }).click();
  await expect(
    page.getByLabel("插件状态").getByText("已停止", { exact: true }),
  ).toBeVisible();

  await page.getByRole("button", { name: "关闭详情" }).click();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("button", { name: "刷新插件" })).toBeVisible();
  await page.getByRole("button", { name: "刷新插件" }).focus();
  await expect(page.getByRole("button", { name: "刷新插件" })).toBeFocused();
});
