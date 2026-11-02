import { expect, test } from "@playwright/test";

for (const width of [1280, 700]) {
  test(`long skill descriptions keep the switch visible at ${width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width, height: 840 });
    await page.goto("/plugins/skills");
    await page.getByRole("button", { name: /Fixture First/ }).click();
    const row = page.getByRole("button", { name: /Fixture Second/ });
    const toggle = page.getByRole("switch", { name: "启用 Fixture Second" });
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
      page.getByRole("dialog", { name: "Fixture Second" }),
    ).toBeVisible();
  });
}

test("a skill package opens as a page and preserves individual switches", async ({
  page,
}) => {
  await page.goto("/plugins/skills");
  await expect(page.getByRole("note")).toContainText("SKILL_E2E_FIXTURE_ONLY");
  await page.getByRole("button", { name: /Fixture First/ }).click();
  await expect(page.getByRole("button", { name: "返回技能" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "技能 2" })).toBeVisible();
  await page.getByRole("button", { name: /Fixture Second/ }).click();
  await expect(
    page.getByRole("dialog", { name: "Fixture Second" }),
  ).toContainText("Synthetic browser fixture");
  await page.keyboard.press("Escape");
  const skill = page.getByRole("switch", { name: "启用 Fixture Second" });
  await skill.click();
  await expect(skill).not.toBeChecked();
  const pack = page.getByRole("switch", { name: "启用技能包" });
  await pack.click();
  await expect(skill).toBeDisabled();
  await pack.click();
  await expect(skill).not.toBeChecked();
  await page.getByRole("button", { name: "返回技能" }).click();
  await expect(
    page.getByRole("heading", { name: "插件", exact: true }),
  ).toBeVisible();
});

test("local import previews candidate skills before one trust confirmation", async ({
  page,
}) => {
  await page.goto("/plugins/skills");
  await page.getByRole("button", { name: "添加", exact: true }).click();
  await page.getByRole("menuitem", { name: "上传技能", exact: true }).click();
  const candidate = page.getByRole("dialog", { name: "确认信任技能包" });
  await candidate.getByRole("button", { name: /预览 Fixture First/ }).click();
  await expect(candidate).toContainText("Synthetic browser fixture");
  await candidate.getByRole("button", { name: "确认信任并导入" }).click();
  await expect(page.getByText(/尚未同步到 Agent/)).toBeVisible();
});
