import { expect, test } from "@playwright/test";

test.describe("application permission profile", () => {
  test("closes after mouse selection and keeps the authoritative checkmark", async ({
    page,
  }) => {
    await page.goto("/");
    const selector = page.getByRole("button", { name: /^应用权限设置：/ });
    await selector.click();
    await page.getByRole("menuitemradio", { name: /^帮我批准/ }).click();
    await expect(selector).toHaveAttribute("aria-expanded", "false");
    await expect(page.getByRole("menu")).toHaveCount(0);
    await expect(selector).toHaveAccessibleName("应用权限设置：帮我批准");
    await expect(selector).toHaveText("帮我批准");
    await expect(selector.locator("svg")).toHaveCount(1);
    await expect(selector).toBeFocused();
    await selector.click();
    const selected = page.getByRole("menuitemradio", { name: /^帮我批准/ });
    await expect(selected).toHaveAttribute("aria-checked", "true");
    const revision = await page
      .getByLabel("应用权限设置", { exact: true })
      .getAttribute("data-permission-profile-revision");
    await selected.click();
    await expect(selector).toHaveAttribute("aria-expanded", "false");
    await expect(
      page.getByLabel("应用权限设置", { exact: true }),
    ).toHaveAttribute("data-permission-profile-revision", revision!);
  });

  for (const key of ["Enter", "Space"]) {
    test(`closes after keyboard selection with ${key}`, async ({ page }) => {
      await page.goto("/");
      const selector = page.getByRole("button", { name: /^应用权限设置：/ });
      await selector.focus();
      await page.keyboard.press("ArrowDown");
      await expect(
        page.getByRole("menuitemradio", { name: /^请求批准/ }),
      ).toBeFocused();
      await page.keyboard.press("ArrowDown");
      await expect(
        page.getByRole("menuitemradio", { name: /^帮我批准/ }),
      ).toBeFocused();
      await page.keyboard.press(key);
      await expect(selector).toHaveAttribute("aria-expanded", "false");
      await expect(selector).toHaveAccessibleName("应用权限设置：帮我批准");
      await expect(selector).toBeFocused();
    });
  }

  test("dismisses with Escape and an outside click without changing the profile", async ({
    page,
  }) => {
    await page.goto("/");
    const selector = page.getByRole("button", { name: /^应用权限设置：/ });
    await selector.click();
    await page.keyboard.press("Escape");
    await expect(selector).toHaveAttribute("aria-expanded", "false");
    await expect(selector).toBeFocused();
    await selector.click();
    await page.mouse.click(1200, 50);
    await expect(selector).toHaveAttribute("aria-expanded", "false");
    await expect(selector).toHaveAccessibleName("应用权限设置：请求批准");
  });

  test("requires warning confirmation before the deterministic Full Access mirror changes", async ({
    page,
  }) => {
    await page.goto("/");

    const selector = page.getByRole("button", { name: /^应用权限设置：/ });
    await expect(selector).toBeEnabled();
    const initialLabel = await selector.getAttribute("aria-label");
    await selector.click();
    await page.getByRole("menuitemradio", { name: /^完全访问/ }).click();
    await expect(
      page.getByRole("dialog", { name: "开启完全访问？" }),
    ).toBeVisible();
    await expect(
      page.locator('[data-slot="dropdown-menu-content"]'),
    ).toHaveCount(0);
    await expect(page.getByRole("dialog").locator(":focus")).toHaveCount(1);
    await page.getByRole("button", { name: "取消" }).click();
    await expect(
      page.getByRole("dialog", { name: "开启完全访问？" }),
    ).toHaveCount(0);
    await expect(selector).toHaveAttribute("aria-label", initialLabel!);

    await selector.click();
    await page.getByRole("menuitemradio", { name: /^完全访问/ }).click();
    await page.getByRole("button", { name: "开启" }).click();
    await expect(selector).toHaveAccessibleName("应用权限设置：完全访问");
    await expect(selector).toHaveText("完全访问");
    await selector.click();
    await page.getByRole("menuitemradio", { name: /^完全访问/ }).click();
    await expect(
      page.getByRole("dialog", { name: "开启完全访问？" }),
    ).toHaveCount(0);
    await expect(
      page.locator('[data-slot="dropdown-menu-content"]'),
    ).toHaveCount(0);
    await expect(selector).toHaveAccessibleName("应用权限设置：完全访问");
  });
});
