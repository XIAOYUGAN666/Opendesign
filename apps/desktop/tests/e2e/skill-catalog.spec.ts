import { expect, test, type Page } from "@playwright/test";

async function prepareSkillPackage(page: Page) {
  await page.goto("/plugins/skills");
  await page.waitForFunction(() =>
    Boolean((window as unknown as { __pluginE2E?: unknown }).__pluginE2E),
  );
  await page.evaluate(() => {
    const fixture = (
      window as unknown as {
        __pluginE2E: { patch(id: string, value: object): void };
      }
    ).__pluginE2E;
    fixture.patch("rhino", {
      catalogKind: "skill",
      enabled: true,
      installationState: "installed",
    });
  });
  await page.getByRole("button", { name: "Rhino", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Rhino", exact: true }),
  ).toBeVisible();
}

for (const width of [1280, 700]) {
  test(`long skill descriptions keep the switch visible at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 840 });
    await prepareSkillPackage(page);
    const row = page.getByRole("button", {
      name: "查看技能 rhino-workflow",
      exact: true,
    });
    const toggle = page.getByRole("switch", {
      name: "启用技能 rhino-workflow",
      exact: true,
    });
    await expect(row).toBeVisible();
    const bounds = await row.evaluate((button) => {
      const description = button.querySelector("span span:last-child")!;
      const row = button.parentElement!;
      const toggle = row.querySelector('[role="switch"]')!;
      const main = button.closest("main")!;
      return {
        clipped: description.scrollWidth > description.clientWidth,
        ellipsis: getComputedStyle(description).textOverflow,
        rowRight: row.getBoundingClientRect().right,
        switchRight: toggle.getBoundingClientRect().right,
        mainRight: main.getBoundingClientRect().right,
        overflow: main.scrollWidth > main.clientWidth,
      };
    });
    expect(bounds.clipped).toBe(true);
    expect(bounds.ellipsis).toBe("ellipsis");
    expect(bounds.switchRight).toBeLessThanOrEqual(bounds.rowRight);
    expect(bounds.rowRight).toBeLessThanOrEqual(bounds.mainRight);
    expect(bounds.overflow).toBe(false);
    await toggle.click();
    await expect(toggle).not.toBeChecked();
    await row.click();
    await expect(
      page.getByRole("dialog", { name: "rhino-workflow", exact: true }),
    ).toContainText("Synthetic browser fixture");
  });
}

test("a skill package opens as a page and preserves individual switches", async ({
  page,
}) => {
  await prepareSkillPackage(page);
  await expect(
    page.getByRole("button", { name: "返回技能", exact: true }),
  ).toBeVisible();
  const row = page.getByRole("button", {
    name: "查看技能 rhino-workflow",
    exact: true,
  });
  await row.click();
  await expect(
    page.getByRole("dialog", { name: "rhino-workflow", exact: true }),
  ).toContainText("Synthetic browser fixture");
  await page.keyboard.press("Escape");
  const skill = page.getByRole("switch", {
    name: "启用技能 rhino-workflow",
    exact: true,
  });
  await skill.click();
  await expect(skill).not.toBeChecked();
  const pack = page.getByRole("switch", { name: "启用插件", exact: true });
  await pack.click();
  await expect(skill).toBeDisabled();
  await pack.click();
  await expect(skill).toBeEnabled();
  await expect(skill).not.toBeChecked();
  await page.getByRole("button", { name: "返回技能", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "技能", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Rhino", exact: true }),
  ).toBeVisible();
});

test("skill packages use the official directory and market refresh", async ({
  page,
}) => {
  await page.goto("/plugins/skills?view=discover");
  await expect(
    page.getByRole("heading", { name: "技能", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("searchbox", { name: "搜索技能", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "添加", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("menuitem", { name: "上传技能", exact: true }),
  ).toHaveCount(0);
  const refresh = page.getByRole("button", { name: "刷新市场", exact: true });
  await refresh.click();
  await expect(refresh).toBeEnabled();
  await expect(page).toHaveURL(/\/plugins\/skills\?view=discover$/);
});
