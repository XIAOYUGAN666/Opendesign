import { expect, test } from "@playwright/test";

test.describe("application permission profile", () => {
  test("requires warning confirmation before the deterministic Full Access mirror changes", async ({
    page,
  }) => {
    await page.goto("/");

    const selector = page.getByRole("button", { name: /^应用权限设置：/ });
    await expect(selector).toBeEnabled();
    const initialLabel = await selector.getAttribute("aria-label");
    await selector.click();
    await page.getByRole("menuitemradio", { name: /^完全访问权限/ }).click();
    await expect(
      page.getByRole("dialog", { name: "要开启完全访问权限吗？" }),
    ).toBeVisible();
    await page.getByRole("button", { name: "取消" }).click();
    await expect(
      page.getByRole("dialog", { name: "要开启完全访问权限吗？" }),
    ).toHaveCount(0);
    await expect(selector).toHaveAttribute("aria-label", initialLabel!);

    await selector.click();
    await page.getByRole("menuitemradio", { name: /^完全访问权限/ }).click();
    await page.getByRole("button", { name: "确认并切换" }).click();
    await expect(selector).toHaveAttribute(
      "aria-label",
      "应用权限设置：完全访问权限",
    );
  });
});
