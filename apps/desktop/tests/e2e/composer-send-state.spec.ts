import { expect, test, type Locator } from "@playwright/test";

async function buttonStyle(button: Locator) {
  return button.evaluate((element) => {
    const style = getComputedStyle(element);
    return {
      background: style.backgroundColor,
      color: style.color,
      opacity: style.opacity,
      transform: style.transform,
      width: style.width,
      height: style.height,
    };
  });
}

for (const theme of ["浅色", "深色"]) {
  test(`send state uses official runtime and ADS disabled roles in ${theme}`, async ({
    page,
  }) => {
    let runs = 0;
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("request", (request) => {
      if (
        request.method() === "POST" &&
        /\/threads\/[^/]+\/commands$/u.test(request.url())
      )
        runs++;
    });
    await page.goto("/");
    await page.getByRole("button", { name: "切换主题" }).click();
    await page.getByRole("menuitem", { name: theme, exact: true }).click();

    const input = page.getByRole("textbox", { name: "消息输入框" });
    const send = page.getByRole("button", { name: "发送消息" });
    const stop = page.getByRole("button", { name: "停止生成" });
    await expect(send).toBeDisabled();
    const disabledRoles = await send.evaluate((element) => {
      const probe = document.createElement("span");
      probe.style.backgroundColor = "var(--ds-background-disabled)";
      probe.style.color = "var(--ds-text-disabled)";
      element.append(probe);
      const style = getComputedStyle(probe);
      const roles = {
        background: style.backgroundColor,
        color: style.color,
        defined: ["--ds-background-disabled", "--ds-text-disabled"].every(
          (token) => getComputedStyle(element).getPropertyValue(token).trim(),
        ),
      };
      probe.remove();
      return roles;
    });
    expect(disabledRoles.defined).toBe(true);
    await expect
      .poll(() => buttonStyle(send))
      .toMatchObject({
        background: disabledRoles.background,
        color: disabledRoles.color,
      });
    await expect(send).toHaveAttribute("data-slot", "composer-send");
    const muted = await buttonStyle(send);
    expect(muted).toMatchObject({
      opacity: "1",
      width: "32px",
      height: "32px",
    });
    const box = await send.boundingBox();
    await page.mouse.move(box!.x + 16, box!.y + 16);
    await expect.poll(() => buttonStyle(send)).toEqual(muted);
    await send.evaluate((button: HTMLButtonElement) => button.click());
    await input.fill(" \n ");
    await input.press("Enter");
    await expect(send).toBeDisabled();
    expect(runs).toBe(0);
    await page.screenshot({ path: test.info().outputPath("empty-send.png") });

    // An existing project gate must still disable a non-empty draft.
    await input.fill("按钮状态验收");
    await expect(send).toBeDisabled();
    await expect(send).toHaveAttribute(
      "aria-describedby",
      "composer-send-disabled-reason",
    );
    await expect.poll(() => buttonStyle(send)).toEqual(muted);
    await page
      .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
      .click();
    await page
      .locator('[role="option"]')
      .filter({ has: page.getByText("浏览器项目", { exact: true }) })
      .click();
    await expect(send).toBeEnabled();
    await page.mouse.move(0, 0);
    await expect
      .poll(async () => (await buttonStyle(send)).background)
      .not.toEqual(muted.background);
    await page.locator('[data-slot="model-selector-trigger"]').focus();
    await page.keyboard.press("Tab");
    await expect(send).toBeFocused();
    await expect
      .poll(() => send.evaluate((button) => button.matches(":focus-visible")))
      .toBe(true);

    await input.click();
    await input.press("ControlOrMeta+A");
    await input.press("Backspace");
    await expect(input).toHaveText("");
    await expect(send).toBeDisabled();
    await expect.poll(() => buttonStyle(send)).toEqual(muted);
    await input.fill("   \n ");
    await expect(send).toBeDisabled();
    await input.press("Enter");
    expect(runs).toBe(0);

    // IME confirmation must not dispatch; the following Enter starts one run.
    await input.fill("验证中文输入法发送按钮");
    await input.dispatchEvent("compositionstart");
    await input.dispatchEvent("keydown", {
      key: "Enter",
      code: "Enter",
      keyCode: 229,
      isComposing: true,
    });
    expect(runs).toBe(0);
    await input.dispatchEvent("compositionend", { data: "钮" });
    await input.press("Enter");
    await expect(stop).toBeVisible();
    await expect.poll(() => runs).toBe(1);
    await expect(send).toHaveCount(0);
    await expect(stop).toBeEnabled();
    await input.fill("停止后保留的草稿");
    await stop.click();
    await expect(send).toBeVisible();
    await expect(send).toBeEnabled();
    await expect(input).toHaveText("停止后保留的草稿");
    await input.press("ControlOrMeta+A");
    await input.press("Backspace");
    await expect(input).toHaveText("");
    await expect(send).toBeDisabled();
    await expect.poll(() => buttonStyle(send)).toEqual(muted);
    expect(errors).toEqual([]);
  });
}
