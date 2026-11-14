import { test, expect } from "@playwright/test";
import { createHash, randomUUID } from "node:crypto";

test("official picker uploads, file-only send keeps opaque ID and history downloads use auth", async ({
  page,
}) => {
  // UI boundary double; separate API PostgreSQL/Agent HTTP tests exercise storage.
  const id = randomUUID();
  const bytes = Buffer.from("attachment-browser-known-value");
  let threadId = "";
  let state = "uploading";
  let uploads = 0;
  let downloads = 0;
  const metadata = () => ({
    id,
    scope: {
      principal: "local-user",
      workspaceId: "11111111-1111-4111-8111-111111111111",
      workspaceBindingVersion: 1,
      threadId,
    },
    filename: "说明.txt",
    mimeType: "text/plain",
    sizeBytes: bytes.length,
    sha256: createHash("sha256").update(bytes).digest("hex"),
    status: state,
    path: `/attachments/${id}/original/说明.txt`,
    extraction: {
      attachmentId: id,
      extractionId: null,
      status: "not_requested",
      path: null,
      errorCategory: null,
      limitations: [],
    },
  });
  await page.route("**/api/v1/attachments/**", async (route) => {
    expect(route.request().headers().authorization).toBeTruthy();
    const url = new URL(route.request().url());
    if (url.pathname.endsWith("/policy"))
      return route.fulfill({
        json: {
          maxFileBytes: 52428800,
          maxFilesPerMessage: 10,
          maxMessageBytes: 104857600,
          unsealedTtlSeconds: 86400,
        },
      });
    if (route.request().method() === "PUT") {
      uploads++;
      state = "ready";
      return route.fulfill({ json: metadata() });
    }
    if (url.pathname.endsWith("/seal")) {
      state = "sealed";
      return route.fulfill({ json: metadata() });
    }
    if (url.pathname.endsWith("/content")) {
      downloads++;
      return route.fulfill({ body: bytes, contentType: "text/plain" });
    }
    return route.fulfill({ json: metadata() });
  });
  await page.route("**/attachments/uploads", async (route) => {
    threadId = route.request().postDataJSON().threadId;
    expect(threadId).toMatch(/^[0-9a-f-]{36}$/i);
    return route.fulfill({ status: 201, json: metadata() });
  });
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page
    .locator('[role="option"]')
    .filter({ has: page.getByText("浏览器项目", { exact: true }) })
    .click();
  await page
    .getByRole("button", { name: "添加附件和功能", exact: true })
    .click();
  const chooser = page.waitForEvent("filechooser");
  await page
    .getByRole("menuitem", { name: "上传和添加文件", exact: true })
    .click();
  await (
    await chooser
  ).setFiles({ name: "说明.txt", mimeType: "text/plain", buffer: bytes });
  await expect(page.getByRole("button", { name: "发送消息" })).toBeEnabled();
  await page.getByRole("button", { name: "发送消息" }).click();
  await expect(
    page.locator('[data-role="user"] [data-slot="file-name"]'),
  ).toHaveText("说明.txt");
  await expect(
    page.locator('[data-role="user"] [data-slot="file-download"]'),
  ).toHaveAttribute("href", "blob:pending");
  expect(downloads).toBe(0);
  const firstDownload = page.waitForEvent("download");
  await page.getByRole("link", { name: "下载 说明.txt" }).click();
  expect((await firstDownload).suggestedFilename()).toBe("说明.txt");
  expect(downloads).toBe(1);
  expect(uploads).toBe(1);
  expect(state).toBe("sealed");
  await expect(page.locator('[data-role="assistant"]')).toBeVisible();
  await page.reload();
  await page
    .getByRole("region", { name: "浏览器项目" })
    .getByRole("button", { name: "新对话", exact: true })
    .first()
    .click();
  await expect(
    page.locator('[data-role="user"] [data-slot="file-name"]'),
  ).toHaveText("说明.txt");
  await expect(
    page.locator('[data-role="user"] [data-slot="file-download"]'),
  ).toHaveAttribute("href", "blob:pending");
  expect(downloads).toBe(1);
  const historyDownload = page.waitForEvent("download");
  await page.getByRole("link", { name: "下载 说明.txt" }).click();
  expect((await historyDownload).suggestedFilename()).toBe("说明.txt");
  expect(downloads).toBe(2);
  expect(uploads).toBe(1);
});
