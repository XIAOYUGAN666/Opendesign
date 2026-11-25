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

test("reader resizes horizontally and keeps each view's pagination aligned at the bottom", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.route(/\/source-view(?:\?.*)?$/u, (route) =>
    route.fulfill({
      json: {
        versionId: VERSION,
        page: 1,
        pages: 3,
        pageSize: Number(
          new URL(route.request().url()).searchParams.get("pageSize"),
        ),
        items: [],
      },
    }),
  );
  let revealArtifacts!: () => void;
  const artifactsReady = new Promise<void>((resolve) => {
    revealArtifacts = resolve;
  });
  await page.route(/\/versions\/[^/]+\/artifacts\?/u, async (route) => {
    await artifactsReady;
    return route.fulfill({
      json: {
        kinds: ["claims"],
        nextOffset: 20,
        items: [
          {
            kind: "claims",
            record: {
              id: VERSION,
              key: "fixture",
              ordinal: 0,
              role: "claim",
              title: "核验事项",
            },
          },
        ],
      },
    });
  });
  await page.goto(`/knowledge?base=${BASE}&document=${DOC}`);
  const right = page.getByRole("navigation", { name: "分块结果分页" });
  const pdf = page.getByRole("navigation", { name: "原文导航" });
  const divider = page.getByRole("separator", { name: "调整原文与分块栏宽度" });
  const pdfPage = pdf.getByRole("combobox", { name: "原文页码" });
  const rightPage = right.getByRole("combobox", { name: "分块结果页码" });
  await expect(pdfPage).toBeVisible();
  await expect(rightPage).toBeVisible();
  expect((await pdfPage.boundingBox())!.width).toBe(
    (await rightPage.boundingBox())!.width,
  );
  const before = await pdf.boundingBox();
  const grip = await divider.boundingBox();
  expect(before && grip).toBeTruthy();
  await page.mouse.move(grip!.x + grip!.width / 2, grip!.y + grip!.height / 2);
  await page.mouse.down();
  await page.mouse.move(grip!.x + 65, grip!.y + grip!.height / 2, { steps: 6 });
  await page.mouse.up();
  await expect
    .poll(async () => (await pdf.boundingBox())!.width)
    .toBeGreaterThan(before!.width + 25);

  const choices = page.getByRole("group", { name: "阅读器视图" });
  for (const [view, footer] of [
    ["原始分块", "原始分块分页"],
    ["编译产物", "编译产物分页"],
    ["原文预览", "原文导航"],
  ]) {
    await choices.getByRole("button", { name: view, exact: true }).click();
    const left = page.getByRole("navigation", { name: footer });
    if (view === "编译产物") {
      const loading = page.getByRole("status", { name: "正在读取编译产物" });
      await expect(
        loading.locator('[data-slot="skeleton"]').first(),
      ).toBeVisible();
      await expect(loading).toHaveText("");
      revealArtifacts();
    }
    if (view === "原始分块") {
      for (const label of ["每页原始分块数量", "每页分块数量"]) {
        const size = page.getByRole("combobox", { name: label, exact: true });
        await expect(size).toContainText("20 条 / 页");
        await size.click();
        await expect(page.getByRole("option")).toHaveText([
          "20 条 / 页",
          "50 条 / 页",
          "100 条 / 页",
          "150 条 / 页",
        ]);
        await page.getByRole("option", { name: "150 条 / 页" }).click();
        await expect(size).toContainText("150 条 / 页");
      }
    }
    await expect(left.getByRole("button", { name: "下一页" })).toBeVisible();
    expect(
      Math.abs((await left.boundingBox())!.y - (await right.boundingBox())!.y),
    ).toBeLessThanOrEqual(1);
  }
  await choices.getByRole("button", { name: "编译产物", exact: true }).click();
  await expect(page.getByRole("combobox", { name: "产物类型" })).toContainText(
    "全部产物",
  );
});

test("batch delete cancellation preserves selection and each block acts independently", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.goto(`/knowledge?base=${BASE}&document=${DOC}`);
  const rows = page.locator("[data-chunk-id]");
  await expect(rows).toHaveCount(16);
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
  await expect(rows).toHaveCount(15);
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
