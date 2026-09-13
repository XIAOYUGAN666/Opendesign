import { expect, test } from "@playwright/test";

test("plugin fixture covers the public lifecycle without claiming native execution", async ({
  page,
}) => {
  await page.goto("/plugins");

  await expect(
    page.getByText(
      "确定性浏览器夹具：不会执行原生安装、Credential Manager、MCP 或 RFEM 操作。",
      { exact: true },
    ),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Dlubal RFEM" }),
  ).toBeVisible();
  await expect(
    page.locator('section[aria-labelledby="plugin-tools-title"] li'),
  ).toHaveCount(8);
  await expect(page.getByText("RFEM 兼容", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "安装" }).click();
  await expect(page.getByText("已安装", { exact: true })).toBeVisible();

  const key = page.locator('input[aria-label="Dlubal API 密钥"]');
  await key.fill("deterministic-fixture-value");
  await page.getByRole("button", { name: "保存" }).click();
  await expect(key).toHaveValue("");
  await expect(page.getByText("已安全保存；原值不会显示。")).toBeVisible();

  await page.getByRole("button", { name: "启动" }).click();
  await expect(page.getByText("运行中", { exact: true })).toBeVisible();
  await expect(page.getByText("已连接 Agent", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "停止" }).click();
  const status = page.getByLabel("插件状态");
  await expect(status.getByText("已停止", { exact: true })).toBeVisible();
  await expect(status.getByText("未连接 Agent", { exact: true })).toBeVisible();

  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole("main", { name: "应用内容" })).toBeVisible();
  await page.getByRole("button", { name: "刷新插件" }).focus();
  await expect(page.getByRole("button", { name: "刷新插件" })).toBeFocused();
});
