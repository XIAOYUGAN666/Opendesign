import { expect, test } from "@playwright/test";

test("plugin and skill routes remain separate, and skill cards open a two-column detail", async ({
  page,
}) => {
  await page.goto("/plugins");
  await expect(
    page.getByRole("navigation", { name: "插件页面导航" }),
  ).toBeVisible();
  await expect(page.getByRole("list", { name: "插件目录" })).toHaveClass(
    /md:grid-cols-2/u,
  );
  await page.getByRole("link", { name: "技能" }).click();
  await expect(page).toHaveURL(/\/plugins\/skills$/u);
  await expect(page.getByRole("list", { name: "技能目录" })).toHaveClass(
    /md:grid-cols-2/u,
  );
  const item = page.getByRole("button", { name: "查看技能 RFEM 木结构工程" });
  await expect(item).toBeVisible();
  await expect(item.getByLabel("未安装")).toBeVisible();
  await item.click();
  await expect(page).toHaveURL(
    /\/plugins\/skills\?skill=rfem-timber-engineering$/u,
  );
  await expect(page.getByRole("dialog")).toContainText("关于");
  await expect(
    page.getByRole("region", { name: "技能文件预览" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "关闭详情" }).click();
  await expect(page).toHaveURL(/\/plugins\/skills$/u);
  await page.getByRole("link", { name: "插件", exact: true }).last().click();
  await expect(page).toHaveURL(/\/plugins$/u);
});

test("uninstalling a plugin with the same display name preserves the independent skill identity", async ({
  page,
}) => {
  await page.goto("/plugins");
  await expect(page.getByText(/PLUGIN_E2E_FIXTURE_ONLY/u)).toBeVisible();
  await page.evaluate(() =>
    window.__pluginE2E.patch("rhino", { displayName: "RFEM 木结构工程" }),
  );
  await page.getByRole("button", { name: "刷新插件" }).click();
  await page.getByRole("button", { name: /^RFEM 木结构工程/u }).click();
  await expect(page).toHaveURL(/\/plugins\?package=rhino$/u);
  await page.getByRole("button", { name: "安装", exact: true }).click();
  await expect(page.getByRole("switch", { name: "启用插件" })).toBeChecked();
  await page.getByRole("button", { name: "卸载", exact: true }).click();
  await page.getByRole("button", { name: "确认卸载" }).click();
  await expect(
    page.getByRole("button", { name: "安装", exact: true }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "关闭详情" }).click();
  await page.getByRole("link", { name: "技能", exact: true }).click();
  await page.getByRole("button", { name: "查看技能 RFEM 木结构工程" }).click();
  await expect(page).toHaveURL(
    /\/plugins\/skills\?skill=rfem-timber-engineering$/u,
  );
  await expect(page.getByRole("dialog")).toContainText("随应用内置");
  await expect(
    page.getByRole("region", { name: "技能文件预览" }),
  ).toContainText("RFEM 木结构工程");
});
