import { test, expect } from "@playwright/test";
import { installKnowledgeFixture, BASE } from "./fixtures/knowledge";
test("automatic processing offers cancel and retry without a confirmation gate", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.goto(`/knowledge?base=${BASE}`);
  await expect(
    page.getByRole("heading", { name: "木结构设计规范" }),
  ).toBeVisible();
  await expect(page.getByText("30%", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "取消", exact: true }).click();
  await expect(page.getByText("已取消", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "重试", exact: true }).click();
  await expect(page.getByText("30%", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "添加来源", exact: true }).click();
  await expect(
    page.getByRole("dialog", { name: "添加来源", exact: true }),
  ).toBeVisible();
  await expect(page.getByText(/超过.*需确认/)).toHaveCount(0);
  await expect(
    page.getByText(/百炼北京地域处理用于索引的文本与图像/),
  ).toBeVisible();
});
