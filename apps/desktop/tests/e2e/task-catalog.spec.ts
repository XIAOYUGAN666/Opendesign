import { expect, test } from "@playwright/test";

const agentServerUrl = process.env.E2E_AGENT_SERVER_URL;
const taskTitle = process.env.E2E_TASK_TITLE ?? "E2E 工程任务";

test.skip(!agentServerUrl, "E2E_AGENT_SERVER_URL is not configured");

test("manages a known Agent Server task without Assistant Cloud", async ({
  page,
}) => {
  await page.goto("/");

  const taskTrigger = page.getByRole("button", { name: taskTitle });
  await expect(taskTrigger).toBeVisible();
  await taskTrigger.click();

  const composer = page.getByRole("textbox", { name: "发送任务消息" });
  await composer.fill("继续执行 E2E 工程任务");
  await composer.press("Enter");
  await expect(composer).toHaveValue("");

  const taskItem = taskTrigger.locator("..");
  await taskItem.getByRole("button", { name: "归档" }).click();
  await expect(taskItem.getByRole("button", { name: "恢复" })).toBeVisible();

  await taskItem.getByRole("button", { name: "恢复" }).click();
  await expect(taskItem.getByRole("button", { name: "归档" })).toBeVisible();

  await taskItem.getByRole("button", { name: "删除任务" }).click();
  const deleteDialog = page.getByRole("dialog", { name: "永久删除任务？" });
  await expect(deleteDialog).toBeVisible();
  await deleteDialog.getByRole("button", { name: "取消" }).click();
  await expect(deleteDialog).not.toBeVisible();

  await taskItem.getByRole("button", { name: "删除任务" }).click();
  await page
    .getByRole("dialog", { name: "永久删除任务？" })
    .getByRole("button", { name: "永久删除" })
    .click();

  await page.reload();
  await expect(page.getByRole("button", { name: taskTitle })).not.toBeVisible();
});
