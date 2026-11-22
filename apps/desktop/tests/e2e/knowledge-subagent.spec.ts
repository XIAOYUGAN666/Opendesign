import { expect, test, type Page } from "@playwright/test";
export async function ask(page: Page, prompt: string) {
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page.getByRole("option", { name: "浏览器项目", exact: true }).click();
  await page.getByRole("textbox", { name: "消息输入框" }).fill(prompt);
  await page.getByRole("button", { name: "发送消息" }).click();
}
for (const [prompt, text, terminal] of [
  ["知识库成功", "12 米", "complete"],
  ["知识库无证据", "未找到相关内容", "complete"],
  ["知识库失败", "检索暂不可用", "error"],
]) {
  test(`native knowledge task returns readable text: ${prompt}`, async ({
    page,
  }) => {
    await ask(page, prompt);
    await expect(
      page.getByRole("button", { name: "1 个子智能体" }),
    ).toBeVisible({ timeout: 30000 });
    await expect(page.getByRole("button", { name: "停止生成" })).toHaveCount(
      0,
      { timeout: 30000 },
    );
    const main = page.getByRole("region", { name: "对话区域" });
    await expect(main).toContainText(text);
    const task = main.locator('[data-slot="delegation-call"]');
    await expect(task).toHaveCount(1);
    await expect(task).toHaveAttribute("data-task-state", terminal);
    await expect(main.locator('[data-slot="knowledge-delivery"]')).toHaveCount(
      0,
    );
    await expect(main.locator('[data-slot="task-card"]')).toHaveCount(0);
    await expect(
      main.getByText(/cited_source_ids|source_id|outcome/u),
    ).toHaveCount(0);
    await expect(page.getByRole("button", { name: /查看来源/u })).toHaveCount(
      0,
    );
  });
}
