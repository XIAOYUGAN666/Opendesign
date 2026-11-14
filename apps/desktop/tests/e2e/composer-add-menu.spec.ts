import { expect, test } from "@playwright/test";

test("composer skill settings stay open and match the management page", async ({
  page,
}, testInfo) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.addInitScript(() =>
    sessionStorage.setItem("composer-menu-e2e-overflow", "1"),
  );
  await page.route("**/plugin-runtime/skills", async (route) => {
    const enabled = await page.evaluate(() =>
      (
        window as unknown as {
          __pluginE2E: {
            skillEnabled(packageId: string, skillId: string): boolean;
          };
        }
      ).__pluginE2E.skillEnabled("rhino", "fixture-first"),
    );
    await route.fulfill({
      json: {
        configurationVersion: 1,
        skills:
          enabled === undefined
            ? []
            : [
                {
                  id: "fixture-first",
                  title: "Fixture First",
                  pluginId: "rhino@official",
                  enabled,
                  packageEnabled: true,
                },
              ],
      },
    });
  });
  await page.goto("/plugins?view=discover");
  await page.getByRole("button", { name: /^Rhino/u }).click();
  const detailHeader = page.locator("header").filter({
    has: page.getByRole("heading", { name: "Rhino", level: 1 }),
  });
  await detailHeader.getByRole("button", { name: "安装", exact: true }).click();
  await page.getByRole("switch", { name: "启用插件" }).click();
  await page.getByRole("button", { name: "新对话", exact: true }).click();
  await page.setViewportSize({ width: 700, height: 620 });
  const add = page.getByRole("button", { name: "添加附件和功能" });
  await add.click();
  const mainMenu = page.getByRole("menu", { name: "添加附件和功能" });
  const skills = page.getByRole("menuitem", { name: "Skills", exact: true });
  const upload = mainMenu.getByRole("menuitem", { name: "上传和添加文件" });
  await upload.hover();
  await expect(upload).toBeFocused();
  await expect
    .poll(async () => (await upload.boundingBox())?.width)
    .toBe((await skills.boundingBox())?.width);
  const connectors = page.getByRole("menuitem", {
    name: "连接器",
    exact: true,
  });
  await connectors.hover();
  await expect(
    page.getByRole("menuitem", { name: "管理连接器" }),
  ).toBeVisible();
  await skills.focus();
  await page.keyboard.press("ArrowRight");

  const manage = page.getByRole("menuitem", { name: "管理 Skills" });
  const submenu = page.getByRole("menu", { name: "Skills" });
  await expect(manage).toBeFocused();
  await expect
    .poll(async () => {
      const parent = (await mainMenu.boundingBox())!;
      const child = (await submenu.boundingBox())!;
      const gap = Math.max(
        child.x - (parent.x + parent.width),
        parent.x - (child.x + child.width),
      );
      return gap >= 3 && gap <= 5;
    })
    .toBe(true);
  const first = submenu.getByRole("menuitemcheckbox", {
    name: "Fixture First",
  });
  await expect(first.locator("svg")).toBeVisible();
  await expect(first).toBeChecked();
  await page.keyboard.press("ArrowDown");
  await expect(first).toBeFocused();
  await page.keyboard.press("Space");
  await expect(first).not.toBeChecked();
  const rows = submenu.getByRole("menuitemcheckbox");
  await expect(rows).toHaveCount(8);
  const list = submenu.getByRole("group").filter({
    has: page.getByRole("menuitemcheckbox", { name: "Fixture First" }),
  });
  await expect
    .poll(() => list.evaluate((el) => el.scrollHeight > el.clientHeight))
    .toBe(true);
  const long = rows.nth(2);
  const title = long.locator("[data-sidebar-title]");
  await expect(title).toHaveAttribute("data-overflow", "true");
  await testInfo.attach("skills-submenu", {
    body: await page.screenshot({
      path: testInfo.outputPath("skills-submenu.png"),
    }),
    contentType: "image/png",
  });
  await long.hover();
  await expect(title).toHaveAttribute("data-phase", "reading");
  await rows.last().scrollIntoViewIfNeeded();
  await expect(manage).toBeInViewport();
  await manage.click();
  await expect(page).toHaveURL(/\/plugins\/skills/u);
  await expect(
    page.getByRole("switch", { name: "启用 Fixture First" }),
  ).not.toBeChecked();
});

test("composer connector toggle updates the installed plugin", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("textbox", { name: "消息输入框" })).toBeVisible();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("link", { name: "插件", exact: true })
    .click();
  await page.getByRole("button", { name: "发现", exact: true }).click();
  await page.getByRole("button", { name: /^Rhino/u }).click();
  const detailHeader = page.locator("header").filter({
    has: page.getByRole("heading", { name: "Rhino", level: 1 }),
  });
  await detailHeader.getByRole("button", { name: "安装", exact: true }).click();
  const toggle = page.getByRole("switch", { name: "启用插件" });
  await expect(toggle).toBeVisible();
  await expect(toggle).toBeEnabled();
  await expect(toggle).not.toBeChecked();
  await page.getByRole("button", { name: "新对话", exact: true }).click();
  await page.getByRole("button", { name: "添加附件和功能" }).click();
  await page.getByRole("menuitem", { name: "连接器", exact: true }).hover();
  const connector = page.getByRole("menuitemcheckbox", {
    name: "Rhino",
    exact: true,
  });
  await expect(connector).not.toBeChecked();
  await expect
    .poll(() =>
      connector
        .locator("img")
        .evaluate((icon: HTMLImageElement) => icon.naturalWidth),
    )
    .toBeGreaterThan(0);
  await connector.click();
  await expect(connector).toBeChecked();
  await page.getByRole("menuitem", { name: "管理连接器" }).click();
  await expect(page).toHaveURL(/\/plugins\/?$/u);
  await page.getByRole("button", { name: /^Rhino/u }).click();
  await expect(toggle).toBeChecked();

  const skillReads = () =>
    page.evaluate(
      () =>
        (
          window as unknown as Window & {
            __pluginE2E: { commands: { command: string; packageId: string }[] };
          }
        ).__pluginE2E.commands.filter(
          (item) => item.command === "listSkills" && item.packageId === "rhino",
        ).length,
    );
  await page.getByRole("button", { name: "新对话", exact: true }).click();
  const add = page.getByRole("button", { name: "添加附件和功能" });
  await add.click();
  const skillMenu = page.getByRole("menuitem", { name: "Skills", exact: true });
  await skillMenu.hover();
  const bundled = page.getByRole("menuitemcheckbox", {
    name: /^Synthetic Rhino workflow/u,
  });
  await expect(bundled).toBeChecked();
  const reads = await skillReads();
  expect(reads).toBeGreaterThan(0);
  await page.keyboard.press("Escape");
  if ((await add.getAttribute("aria-expanded")) === "true")
    await page.keyboard.press("Escape");
  await add.click();
  await skillMenu.hover();
  await expect(bundled).toBeChecked();
  expect(await skillReads()).toBe(reads);
});
