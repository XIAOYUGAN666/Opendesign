import { expect, test } from "@playwright/test";

test.skip(
  process.env.RUN_RESPONSES_REASONING_E2E !== "1",
  "Explicit live Provider opt-in required",
);

for (const provider of ["deepseek", "openai"]) {
  test(`${provider} real Provider reasoning streams, completes and survives reload`, async ({
    page,
  }) => {
    test.setTimeout(240_000);
    const title = `验收真实 Responses 思考 ${provider}`;
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.goto("/");
    await page
      .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
      .click();
    await page.getByRole("option", { name: "浏览器项目", exact: true }).click();
    await page.getByRole("textbox", { name: "消息输入框" }).fill(title);
    await expect(page.getByRole("button", { name: "发送消息" })).toBeEnabled({
      timeout: 15_000,
    });
    await page.getByRole("button", { name: "发送消息" }).click();
    const activity = page.locator('[data-slot="run-activity"]');
    const thinking = activity.locator('[data-slot="reasoning-text"]');
    await expect(thinking.first()).toBeVisible({ timeout: 180_000 });
    await expect(thinking.first()).not.toBeEmpty();
    const first = (await thinking.allTextContents()).join("");
    await expect
      .poll(async () => (await thinking.allTextContents()).join("").length, {
        timeout: 60_000,
      })
      .toBeGreaterThan(first.length);
    await expect(page.getByRole("button", { name: "发送消息" })).toBeVisible({
      timeout: 180_000,
    });
    const outer = activity.getByRole("button").first();
    if ((await outer.getAttribute("aria-expanded")) !== "true")
      await outer.click();
    const disclosure = activity
      .locator('[data-slot="reasoning-trigger"]')
      .first();
    if ((await disclosure.getAttribute("aria-expanded")) !== "true")
      await disclosure.click();
    const complete = await thinking.allTextContents();
    expect(complete.join("").length).toBeGreaterThan(first.length);
    await page.screenshot({
      path: test.info().outputPath(`${provider}-completed-reasoning.png`),
      fullPage: true,
    });
    await page.reload();
    await page
      .getByRole("navigation", { name: "主导航" })
      .getByRole("button", { name: title, exact: true })
      .click();
    if ((await outer.getAttribute("aria-expanded")) !== "true")
      await outer.click();
    if ((await disclosure.getAttribute("aria-expanded")) !== "true")
      await disclosure.click();
    await expect(thinking.first()).toBeVisible();
    expect((await thinking.allTextContents()).join("")).toBe(complete.join(""));
    expect(errors).toEqual([]);
  });
}
