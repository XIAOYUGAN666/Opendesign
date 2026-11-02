import { test, expect } from "@playwright/test";
import { installKnowledgeFixture, BASE, DOC } from "./fixtures/knowledge";

test("Chinese composition, empty search and back preserve the list context", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  const writes: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("knowledge-bases") && request.method() !== "GET")
      writes.push(request.method());
  });
  await page.goto("/knowledge");
  const search = page.getByRole("textbox", { name: "搜索知识库", exact: true });
  await search.dispatchEvent("compositionstart");
  await search.fill("木结构");
  await search.dispatchEvent("compositionend", { data: "木结构" });
  await page.getByRole("link", { name: "木结构设计规范", exact: true }).click();
  const documents = page.getByRole("textbox", {
    name: "搜索库内文档",
    exact: true,
  });
  await documents.fill("完整");
  await page.getByRole("button", { name: "完整文档.pdf", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "分块结果", exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "返回", exact: true })
    .filter({ visible: true })
    .click();
  await expect(documents).toHaveValue("完整");
  await documents.fill("没有这个文档");
  await expect(page.locator("tbody [data-document-id]")).toHaveCount(0);
  await page.getByRole("button", { name: "返回", exact: true }).click();
  await expect(search).toHaveValue("木结构");
  expect(writes).toEqual([]);
});
test("status geometry remains stable across mixed states", async ({ page }) => {
  const fixture = await installKnowledgeFixture(page);
  await page.goto(`/knowledge?base=${BASE}`);
  const row = page.locator(`[data-document-id="${DOC}"]`);
  await expect(row).toBeVisible();
  const ready = await row.boundingBox();
  const processing = await page
    .locator(`[data-document-id="${fixture.second.id}"]`)
    .boundingBox();
  expect(Math.abs(ready!.height - processing!.height)).toBeLessThanOrEqual(1);
  const before = await row.locator("[data-status-slots]").boundingBox();
  await page.getByRole("button", { name: "取消", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "重试", exact: true }),
  ).toBeVisible();
  const after = await row.locator("[data-status-slots]").boundingBox();
  expect(Math.abs(before!.x - after!.x)).toBeLessThanOrEqual(1);
  expect(Math.abs(before!.width - after!.width)).toBeLessThanOrEqual(1);
});
test("card menu and library toolbar preserve the main sidebar", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.goto("/knowledge");
  await page.getByRole("link", { name: "木结构设计规范", exact: true }).hover();
  await page.getByRole("button", { name: "木结构设计规范的操作" }).click();
  await expect(
    page.getByRole("menuitem", { name: "重命名", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("menuitem", { name: "删除", exact: true }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("link", { name: "木结构设计规范", exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`base=${BASE}`));
  await expect(page.getByRole("navigation", { name: "主导航" })).toBeVisible();
  await page.getByRole("button", { name: "筛选", exact: true }).click();
  await expect(page.getByRole("checkbox", { name: /PDF/ })).toBeVisible();
});

test("long press lifts cards, moves neighbours and settles persisted order", async ({
  page,
}, testInfo) => {
  await installKnowledgeFixture(page);
  await page.goto("/knowledge");
  await page.setViewportSize({ width: 1280, height: 840 });
  const first = page.getByRole("link", { name: "木结构设计规范", exact: true }),
    second = page.getByRole("link", { name: "连接节点资料", exact: true });
  const a = await first.boundingBox(),
    b = await second.boundingBox();
  expect(a).not.toBeNull();
  expect(b).not.toBeNull();
  await page.mouse.move(a!.x + 80, a!.y + 70);
  await page.mouse.down();
  await page.waitForTimeout(450);
  await expect(first).toHaveAttribute("data-drag-placeholder", "true");
  const neighbour = page.locator(`[data-base-id]`).filter({ has: second });
  await page.mouse.move(b!.x + 80, b!.y + 70, { steps: 5 });
  await page.screenshot({ path: testInfo.outputPath("drag-lift.png") });
  await page.mouse.up();
  await expect(first).not.toHaveAttribute("data-drag-placeholder");
  await page.reload();
  const links = page.locator("[data-base-id]");
  await expect(links.first()).toHaveAttribute("data-base-id", /aaaaaaaa/);
  expect(await neighbour.count()).toBe(1);
});

test("toolbars remain reachable in narrow and dark layouts", async ({
  page,
}, testInfo) => {
  await installKnowledgeFixture(page);
  for (const width of [1280, 820])
    for (const scheme of ["light", "dark"] as const) {
      await page.setViewportSize({ width, height: width === 820 ? 620 : 840 });
      await page.emulateMedia({ colorScheme: scheme });
      await page.goto(`/knowledge?base=${BASE}`);
      for (const name of ["添加来源", "筛选", "返回"]) {
        const button = page.getByRole("button", { name, exact: true });
        await expect(button).toBeVisible();
        const box = await button.boundingBox();
        expect(box!.x).toBeGreaterThanOrEqual(0);
        expect(box!.x + box!.width).toBeLessThanOrEqual(width + 1);
      }
      await page.screenshot({
        path: testInfo.outputPath(`library-${width}-${scheme}.png`),
      });
    }
});

test("toast stack preserves operation identity", async ({ page }, testInfo) => {
  await installKnowledgeFixture(page);
  await page.goto(`/knowledge?base=${BASE}`);
  await page.getByRole("button", { name: "取消", exact: true }).click();
  await page.getByRole("button", { name: "重试", exact: true }).click();
  await page
    .getByRole("switch", { name: "启用 完整文档.pdf", exact: true })
    .click();
  const roots = page.locator("[data-operation-id]");
  await expect(roots).toHaveCount(3);
  const ids = await roots.evaluateAll((nodes) =>
    nodes.map((node) => node.getAttribute("data-operation-id")),
  );
  expect(new Set(ids).size).toBe(3);
  await page.waitForTimeout(400);
  const scales = await roots.evaluateAll((nodes) =>
    nodes.map(
      (node) => new DOMMatrixReadOnly(getComputedStyle(node).transform).a,
    ),
  );
  expect(scales[0]).toBeGreaterThan(scales[1]);
  expect(scales[1]).toBeGreaterThan(scales[2]);
  await page.screenshot({ path: testInfo.outputPath("toast-stack.png") });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await expect(roots).toHaveCount(3);
});
