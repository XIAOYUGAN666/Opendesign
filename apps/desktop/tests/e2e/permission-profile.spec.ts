import { expect, test } from "@playwright/test";

test.describe("application permission profile", () => {
  test("requires warning confirmation before the deterministic Full Access mirror changes", async ({
    page,
  }) => {
    await page.goto("/");

    const fullAccess = page.getByRole("button", { name: /完全访问权限/ });
    await expect(fullAccess).toBeVisible();
    await fullAccess.click();
    await expect(page.getByText("确认完全访问权限")).toBeVisible();
    await page.getByRole("button", { name: "取消" }).click();
    await expect(page.getByText("确认完全访问权限")).toHaveCount(0);
    await expect(fullAccess).toHaveAttribute("aria-pressed", "false");

    await fullAccess.click();
    await page.getByRole("button", { name: "确认并切换" }).click();
    await expect(page.getByText("在线完全访问已启用")).toBeVisible();
    await expect(fullAccess).toHaveAttribute("aria-pressed", "true");
  });
});
