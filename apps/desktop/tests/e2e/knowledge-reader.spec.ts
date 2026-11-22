import { test, expect } from "@playwright/test";
import {
  installKnowledgeFixture,
  ASSET,
  BASE,
  DOC,
  VERSION,
} from "./fixtures/knowledge";

test("diagnostics searches the selected library and opens the exact revision", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.route("**/knowledge/diagnostics", async (route) => {
    expect(route.request().method()).toBe("POST");
    expect(route.request().postDataJSON()).toMatchObject({
      query: "胶合木",
      mode: "lexical",
      target: { knowledge_base_ids: [BASE] },
    });
    return route.fulfill({
      json: {
        timings_ms: {
          snapshot: 4,
          translation: 0,
          metadata: 0,
          retrieval: 13,
          total: 17,
        },
        result: {
          query: "胶合木",
          status: "complete",
          failures: [],
          hits: [
            {
              point_id: DOC,
              chunk_id: DOC,
              knowledge_base_id: BASE,
              document_id: DOC,
              source_revision_id: VERSION,
              canonical_revision_id: VERSION,
              document_name: "原件测试.pdf",
              excerpt: "胶合木原文",
              source_locations: [{ kind: "page", physicalPage: 2 }],
            },
          ],
        },
      },
    });
  });
  await page.route(`**/versions/${VERSION}/download`, (route) =>
    route.fulfill({
      json: {
        assetId: ASSET,
        versionId: VERSION,
        filename: "原件测试.pdf",
        mediaType: "application/pdf",
        sizeBytes: 1024,
        sha256: "b".repeat(64),
      },
    }),
  );
  await page.goto(`/knowledge?base=${BASE}`);
  await page.getByRole("button", { name: "检索诊断", exact: true }).click();
  await page.getByLabel("检索方式").selectOption("lexical");
  await page.getByLabel("检索问题").fill("胶合木");
  await page.getByRole("button", { name: "运行检索", exact: true }).click();
  await expect(page.getByText("胶合木原文", { exact: true })).toBeVisible();
  await expect(page.getByText(/召回 13 ms/)).toBeVisible();
  await page.getByRole("button", { name: "原件测试.pdf" }).click();
  await expect(page).toHaveURL(
    new RegExp(`document=${DOC}&version=${VERSION}`),
  );
  await expect(
    page.getByRole("heading", { name: "原件测试.pdf" }),
  ).toBeVisible();
  await expect(page.getByRole("combobox", { name: "原文页码" })).toContainText(
    "第 2 页",
  );
  await expect(
    page.getByRole("button", { name: "新增分块", exact: true }),
  ).toHaveCount(0);
});
test("reader leaves main sidebar available", async ({ page }) => {
  await installKnowledgeFixture(page);
  await page.goto(`/knowledge?base=${BASE}&document=${DOC}`);
  await expect(page.getByRole("navigation", { name: "主导航" })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "分块结果", exact: true }),
  ).toBeVisible();
  await expect(page.locator("[data-page-index]")).toHaveCount(3);
  const resultHeader = page
    .getByRole("region", { name: "分块结果", exact: true })
    .locator("header")
    .first();
  const toolbarWidth = await resultHeader.evaluate((node) => ({
    width: node.getBoundingClientRect().width,
    available: node.parentElement!.clientWidth - 32,
  }));
  expect(toolbarWidth.width).toBeGreaterThanOrEqual(toolbarWidth.available - 2);
  await page.getByRole("combobox", { name: "原文页码" }).click();
  await page.getByRole("option", { name: "第 3 页", exact: true }).click();
  await expect(page.getByRole("combobox", { name: "原文页码" })).toContainText(
    "第 3 页",
  );
  await expect(
    page
      .getByRole("button", { name: "返回", exact: true })
      .filter({ visible: true }),
  ).toHaveCount(1);
  await page
    .getByRole("button", { name: "筛选", exact: true })
    .filter({ visible: true })
    .click();
  await page.getByRole("checkbox", { name: /公式/ }).click();
  await page.getByRole("checkbox", { name: /表格/ }).click();
  await page.getByRole("button", { name: "应用", exact: true }).click();
  await expect(page.locator("[data-chunk-id]")).toHaveCount(2);
  await expect(page.locator("[data-page-index]")).toHaveCount(3);
  await page.getByRole("button", { name: "编辑", exact: true }).first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByLabel("标题", { exact: true })).toHaveCount(0);
});

test("narrow reader keeps both pane toolbars reachable beside the main sidebar", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.setViewportSize({ width: 820, height: 620 });
  await page.goto(`/knowledge?base=${BASE}&document=${DOC}`);
  const reader = page.getByLabel("文档详情", { exact: true });
  await expect(page.getByRole("navigation", { name: "主导航" })).toBeVisible();
  await reader.evaluate((node) => {
    node.scrollLeft = node.scrollWidth;
  });
  const button = page.getByRole("button", { name: "新增分块", exact: true });
  await expect(button).toBeInViewport();
  await button.click();
  await expect(
    page.getByRole("dialog", { name: "新增分块", exact: true }),
  ).toBeVisible();
});

test("batch delete cancellation preserves selection and each block acts independently", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.goto(`/knowledge?base=${BASE}&document=${DOC}`);
  const rows = page.locator("[data-chunk-id]");
  await expect(rows).toHaveCount(10);
  await rows.first().getByRole("checkbox").click();
  const toolbar = page.getByRole("toolbar", { name: "分块批量操作" });
  await toolbar.getByRole("button", { name: "删除", exact: true }).click();
  const confirmation = page.getByRole("alertdialog");
  await expect(confirmation).toBeVisible();
  await confirmation.getByRole("button", { name: "取消", exact: true }).click();
  await expect(toolbar).toBeVisible();
  await expect(rows.first().getByRole("checkbox")).toBeChecked();
  await toolbar.getByRole("button", { name: "取消", exact: true }).click();
  await rows.first().getByRole("switch").click();
  await expect(rows.nth(1).getByRole("switch")).toBeEnabled();
  await expect(
    rows.nth(1).getByRole("button", { name: "编辑", exact: true }),
  ).toBeEnabled();
  await rows.first().getByRole("checkbox").click();
  await toolbar.getByRole("button", { name: "删除", exact: true }).click();
  await page
    .getByRole("alertdialog")
    .getByRole("button", { name: "确认删除", exact: true })
    .click();
  await expect(toolbar).toHaveCount(0);
  await expect(rows).toHaveCount(10);
});

test("all producer examples use seven kinds with complete sources in dark reader", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.emulateMedia({ colorScheme: "dark" });
  await page.setViewportSize({ width: 1280, height: 840 });
  await page.goto(`/knowledge?base=${BASE}&document=${DOC}`);
  await page.getByRole("combobox", { name: "每页分块数量" }).click();
  await page.getByRole("option", { name: "100 条 / 页", exact: true }).click();
  await expect(page.locator("[data-chunk-id]")).toHaveCount(16);
  await expect(page.locator("[data-page-index]")).toHaveCount(3);
  for (const kind of [
    "文本",
    "图片",
    "图表",
    "表格",
    "公式",
    "代码",
    "辅助内容",
  ])
    await expect(
      page.locator("[data-chunk-id]").getByText(kind, { exact: true }).first(),
    ).toBeVisible();
  await page.screenshot({
    path: test.info().outputPath("reader-seven-kinds-dark.png"),
    fullPage: true,
  });
});
