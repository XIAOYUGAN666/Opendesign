import { expect, test } from "@playwright/test";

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
    page.getByRole("heading", { name: "技能", exact: true }),
  ).toBeVisible();
});

test("local import previews candidate skills before one trust confirmation", async ({
  page,
}) => {
  await page.goto("/plugins/skills");
  await page.getByRole("button", { name: "导入本机技能" }).click();
  const candidate = page.getByRole("dialog", { name: "确认信任技能包" });
  await candidate.getByRole("button", { name: /预览 Fixture First/ }).click();
  await expect(candidate).toContainText("Synthetic browser fixture");
  await candidate.getByRole("button", { name: "确认信任并导入" }).click();
  await expect(page.getByText(/尚未同步到 Agent/)).toBeVisible();
});
