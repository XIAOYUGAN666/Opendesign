import { expect, test } from "@playwright/test";

test.describe("workspace preflight", () => {
  test("requires a workspace before send and keeps linked picker data safe", async ({
    page,
  }) => {
    await page.goto("/");

    const composer = page.getByRole("textbox", { name: "消息输入框" });
    const send = page.getByRole("button", { name: "发送消息" });
    await expect(composer).toBeVisible();
    await expect(send).toBeDisabled();
    await expect(send).toHaveAccessibleDescription("发送前请选择一个项目。");
    await expect(
      page
        .getByTestId("workspace-preflight-bar")
        .getByText("发送前请选择一个项目。", { exact: true }),
    ).toHaveCount(0);

    const picker = page.getByRole("combobox", { name: "选择项目" });
    await picker.click();
    const search = page.getByPlaceholder("搜索项目");
    const project = page.getByRole("option", { name: "浏览器项目" });
    const createProject = page.getByRole("button", { name: "新建项目" });
    await expect(search).toBeVisible();
    for (const element of [picker, search, project, createProject]) {
      await expect(element).toHaveCSS("font-size", "14px");
    }
    await page.waitForTimeout(2_500);
    await expect(search).toBeVisible();
    await project.click();
    const selectedPicker = page
      .getByTestId("workspace-preflight-bar")
      .getByRole("combobox", { name: "浏览器项目" });
    await expect(selectedPicker).toBeVisible();
    await composer.fill("项目选择后可发送");
    await expect(send).toBeEnabled();

    await selectedPicker.click();
    await page.getByRole("button", { name: "新建项目" }).click();
    const createDialog = page.getByRole("dialog", { name: "创建项目" });
    await expect(createDialog).toBeVisible();
    await expect(
      createDialog.getByText("项目名称", { exact: true }),
    ).toBeVisible();
    const name = createDialog.getByRole("textbox", { name: "项目名称" });
    await name.click();
    await expect(name).toBeFocused();
    await expect(name).toHaveCSS("outline-style", "none");
    await expect(name).toHaveCSS("border-top-width", "0px");
    const nameGroup = createDialog.locator('[data-slot="input-group"]');
    await expect(nameGroup).toHaveCSS("outline-style", "solid");
    await expect(nameGroup).toHaveCSS("outline-offset", "0px");
    await expect(
      createDialog.getByText("同步规则", { exact: true }),
    ).toHaveCount(0);
    await page.evaluate(() =>
      window.history.replaceState({}, "", "/?e2ePicker=cancel"),
    );
    await page.getByRole("button", { name: "选择本地文件夹" }).click();
    await expect(page.getByRole("heading", { name: "创建项目" })).toBeVisible();
    await expect(page.locator("body")).not.toContainText("C:\\");
  });

  test("creates a managed workspace, binds one thread and groups it after reload", async ({
    page,
  }) => {
    await page.goto("/");
    const picker = page.getByRole("combobox", { name: "选择项目" });
    await picker.click();
    await page.getByRole("button", { name: "新建项目" }).click();
    await expect(page.getByRole("heading", { name: "创建项目" })).toBeVisible();
    await page.getByLabel("项目名称").fill("新建浏览器项目");
    await page.getByRole("button", { name: "创建项目" }).click();

    await expect(
      page
        .getByTestId("workspace-preflight-bar")
        .getByRole("combobox", { name: "新建浏览器项目" }),
    ).toBeVisible();
    await page
      .getByRole("textbox", { name: "消息输入框" })
      .fill("项目绑定验证");
    await expect(page.getByRole("button", { name: "发送消息" })).toBeEnabled();
    await page.getByRole("button", { name: "发送消息" }).click();
    await expect(
      page
        .getByRole("region", { name: "对话区域" })
        .getByText("项目绑定验证", {
          exact: true,
        })
        .last(),
    ).toBeVisible();
    await page.reload();
    await expect(
      page
        .getByRole("navigation", { name: "主导航" })
        .getByText("新建浏览器项目"),
    ).toBeVisible();
  });
});
