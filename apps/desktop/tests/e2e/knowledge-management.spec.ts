import { test, expect, type Locator } from "@playwright/test";
import { installKnowledgeFixture, BASE, DOC } from "./fixtures/knowledge";

test("shows the effective and published templates on the document row", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.goto(`/knowledge?base=${BASE}`);
  const row = page.locator(`[data-document-id="${DOC}"]`);
  const template = row.getByRole("button", { name: /的解析模板$/ });
  await expect(template).toHaveText("通用");
  await template.click();
  const dialog = page.getByRole("dialog", { name: "文档切分模板" });
  await dialog.getByRole("combobox").selectOption("laws");
  await dialog.getByRole("button", { name: "保存", exact: true }).click();
  await expect(template).toHaveText("法规");
  await expect(row.getByText("已发布：通用")).toBeVisible();
  await page.getByRole("button", { name: "返回知识库" }).click();
  await expect(
    page.getByRole("heading", { name: "知识库", exact: true }),
  ).toBeVisible();
});

async function expectTokenStyle(
  locator: Locator,
  property: "color" | "background-color" | "height" | "padding-top",
  token: string,
) {
  const resolved = await locator.evaluate(
    (element, { property, token }) => {
      const probe = document.createElement("span");
      probe.style.setProperty(property, `var(${token})`);
      element.append(probe);
      const result = {
        value: getComputedStyle(probe).getPropertyValue(property),
        token: getComputedStyle(element).getPropertyValue(token).trim(),
      };
      probe.remove();
      return result;
    },
    { property, token },
  );
  expect(resolved.token, `${token} is defined`).not.toBe("");
  await expect(locator).toHaveCSS(property, resolved.value);
}

test("select menus keep their anchor and filter counts clear the scrollbar", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.setViewportSize({ width: 1280, height: 840 });
  await page.goto("/knowledge");
  const trigger = page.getByRole("combobox", { name: "知识库排序" });
  const popup = page.getByRole("listbox");
  for (const choice of ["按名称排序", "手动排序"]) {
    await trigger.click();
    await expect(popup).toBeVisible();
    await expect
      .poll(async () => {
        const anchor = (await trigger.boundingBox())!;
        const menu = (await popup.boundingBox())!;
        return Math.abs(menu.x + menu.width - anchor.x - anchor.width);
      })
      .toBeLessThanOrEqual(1);
    const anchor = (await trigger.boundingBox())!;
    expect((await popup.boundingBox())!.y).toBeGreaterThanOrEqual(
      anchor.y + anchor.height,
    );
    await page.getByRole("option", { name: choice, exact: true }).click();
  }
  for (const url of [
    `/knowledge?base=${BASE}`,
    `/knowledge?base=${BASE}&document=${DOC}`,
  ]) {
    await page.goto(url);
    await page.getByRole("button", { name: "筛选", exact: true }).click();
    const clearance = await page
      .locator('[data-slot="popover-content"]')
      .evaluate((panel) => {
        const scroller = [...panel.querySelectorAll("div")].find(
          (node) => getComputedStyle(node).overflowY === "auto",
        )!;
        const counts = [...scroller.querySelectorAll("label span:last-child")];
        return {
          gutter: getComputedStyle(scroller).scrollbarGutter,
          gaps: counts.map(
            (count) =>
              scroller.getBoundingClientRect().left +
              scroller.clientWidth -
              count.getBoundingClientRect().right,
          ),
        };
      });
    expect(clearance.gutter).toBe("stable");
    expect(clearance.gaps.length).toBeGreaterThan(0);
    expect(Math.min(...clearance.gaps)).toBeGreaterThanOrEqual(12);
    await page.keyboard.press("Escape");
  }
});

test("uses ADS shared roles and preserves the three-column catalogue", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.setViewportSize({ width: 1280, height: 840 });
  await page.goto("/knowledge");
  const folder = page
    .locator("[data-base-id]")
    .first()
    .locator('[data-slot="card-header"] > span');
  await expect(folder).toBeVisible();
  await expectTokenStyle(folder, "color", "--ds-icon-brand");
  await expectTokenStyle(
    folder,
    "background-color",
    "--ds-background-brand-subtlest",
  );
  const create = page.getByRole("button", { name: "新建知识库", exact: true });
  await expectTokenStyle(create, "height", "--ds-space-400");
  await expectTokenStyle(
    create,
    "background-color",
    "--ds-background-brand-bold",
  );
  await expectTokenStyle(create, "color", "--ds-text-inverse");
  const grid = page.getByLabel("全部知识库", { exact: true });
  expect(
    await grid.evaluate(
      (node) => getComputedStyle(node).gridTemplateColumns.split(" ").length,
    ),
  ).toBe(3);
  await create.click();
  const dialog = page.getByRole("dialog", { name: "新建知识库", exact: true });
  await expect.poll(async () => (await dialog.boundingBox())?.width).toBe(480);
  await expectTokenStyle(dialog, "padding-top", "--ds-space-300");
});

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
  await page.getByRole("button", { name: "返回知识库", exact: true }).click();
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

test("drag handle activates by distance, moves neighbours and persists once", async ({
  page,
}, testInfo) => {
  await installKnowledgeFixture(page);
  await page.setViewportSize({ width: 1280, height: 840 });
  await page.goto("/knowledge");
  const first = page.getByRole("link", { name: "木结构设计规范", exact: true });
  const second = page.getByRole("link", { name: "连接节点资料", exact: true });
  const handle = first.getByRole("button", {
    name: "拖动木结构设计规范",
    exact: true,
  });
  await expect(handle).toHaveCSS("opacity", "0");
  await first.hover();
  await expect(handle).toHaveCSS("opacity", "1");
  const a = (await handle.boundingBox())!,
    b = (await second.boundingBox())!;
  let saves = 0;
  page.on("request", (req) => {
    if (req.method() === "PUT" && req.url().endsWith("/knowledge-bases/order"))
      saves++;
  });
  await page.mouse.move(a.x + a.width / 2, a.y + a.height / 2);
  await page.mouse.down();
  await page.mouse.move(a.x + a.width / 2 + 4, a.y + a.height / 2);
  await expect(first).not.toHaveAttribute("data-drag-placeholder");
  await page.mouse.move(a.x + a.width / 2 + 8, a.y + a.height / 2);
  await expect(first).toHaveAttribute("data-drag-placeholder", "true");
  await expect(handle).toHaveCSS("cursor", "grabbing");
  const overlay = page.locator("[data-knowledge-drag-overlay]");
  expect(
    await overlay.evaluate(
      (node) =>
        new DOMMatrixReadOnly(getComputedStyle(node.parentElement!).transform)
          .b,
    ),
  ).toBe(0);
  await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 8 });
  expect(await page.evaluate(() => window.getSelection()?.toString())).toBe("");
  await page.screenshot({ path: testInfo.outputPath("handle-drag.png") });
  await page.mouse.up();
  await expect(first).not.toHaveAttribute("data-drag-placeholder");
  await expect.poll(() => saves).toBe(1);
  await page.reload();
  await expect(page.locator("[data-base-id]").first()).toHaveAttribute(
    "data-base-id",
    /aaaaaaaa/,
  );
});

test("card navigation and menus stay separate from handle drag cancellation", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.goto("/knowledge");
  let saves = 0;
  page.on("request", (req) => {
    if (req.method() === "PUT" && req.url().endsWith("/knowledge-bases/order"))
      saves++;
  });
  const first = page.getByRole("link", { name: "木结构设计规范", exact: true });
  await first.hover();
  const handle = first.getByRole("button", {
    name: "拖动木结构设计规范",
    exact: true,
  });
  await handle.click();
  await expect(page).not.toHaveURL(/base=/);
  const a = (await handle.boundingBox())!;
  await page.mouse.move(a.x + 14, a.y + 14);
  await page.mouse.down();
  await page.mouse.move(a.x + 70, a.y + 14, { steps: 3 });
  await expect(first).toHaveAttribute("data-drag-placeholder", "true");
  await page.keyboard.press("Escape");
  await page.mouse.up();
  await expect(first).not.toHaveAttribute("data-drag-placeholder");
  expect(saves).toBe(0);
  await handle.focus();
  await page.keyboard.press("Space");
  await expect(first).toHaveAttribute("data-drag-placeholder", "true");
  await page.keyboard.press("Escape");
  await expect(handle).toBeFocused();
  await first.click();
  await expect(page).toHaveURL(new RegExp(`base=${BASE}`));
  await page.getByRole("button", { name: "返回知识库", exact: true }).click();
  await first.hover();
  const p = (await handle.boundingBox())!;
  await page.mouse.move(p.x + 14, p.y + 14);
  await page.mouse.down();
  await page.mouse.move(10, 10, { steps: 6 });
  await page.mouse.up();
  await expect(first).not.toHaveAttribute("data-drag-placeholder");
  expect(saves).toBe(0);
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
      for (const name of ["添加来源", "筛选", "返回知识库"]) {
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
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.clock.install({ time: new Date("2026-11-04T00:00:00Z") });
  await page.goto(`/knowledge?base=${BASE}`);
  await page.clock.pauseAt(new Date("2026-11-04T01:00:00Z"));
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
  const group = page.locator('[data-slot="toast-viewport"]');
  const front = group.locator('[data-stack-position="front"]');
  const second = group.locator('[data-stack-position="second"]');
  const background = group.locator('[data-stack-position="background"]');
  await expect(front).toContainText("更新启用状态成功");
  await expect(second).toContainText("重新提交处理成功");
  const backgroundContent = background.locator('[data-slot="toast-content"]');
  await expect(backgroundContent).toHaveAttribute("data-behind");
  await expect(backgroundContent).toHaveCSS("opacity", "0");
  await expectTokenStyle(
    front,
    "background-color",
    "--ds-background-success-bold",
  );
  const collapsed = await Promise.all(
    [front, second].map((item) => item.boundingBox()),
  );
  expect(collapsed[1]!.y).toBeGreaterThan(collapsed[0]!.y);
  expect(collapsed[1]!.y).toBeLessThan(collapsed[0]!.y + collapsed[0]!.height);
  await front.hover();
  await expect(backgroundContent).toHaveAttribute("data-expanded");
  await expect(backgroundContent).toHaveCSS("opacity", "1");
  const expanded = await Promise.all(
    [front, second, background].map((item) => item.boundingBox()),
  );
  expect(expanded[1]!.y).toBeGreaterThanOrEqual(
    expanded[0]!.y + expanded[0]!.height,
  );
  expect(expanded[2]!.y).toBeGreaterThanOrEqual(
    expanded[1]!.y + expanded[1]!.height,
  );
  await page.mouse.move(0, 400);
  await expect(backgroundContent).toHaveCSS("opacity", "0");
  await page.screenshot({ path: testInfo.outputPath("toast-stack.png") });
  await expect(roots).toHaveCount(3);
  expect(
    await roots.evaluateAll((nodes) =>
      nodes.map((node) => node.getAttribute("data-operation-id")),
    ),
  ).toEqual(ids);
});

test("operation feedback pauses its five-second deadline and preserves critical IDs", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.clock.install({ time: new Date("2026-11-04T00:00:00Z") });
  await page.goto(`/knowledge?base=${BASE}`);
  await page.clock.pauseAt(new Date("2026-11-04T01:00:00Z"));

  const toggle = page.getByRole("switch", {
    name: "启用 完整文档.pdf",
    exact: true,
  });
  await toggle.click();
  const roots = page.locator("[data-operation-id]");
  await expect(roots).toHaveCount(1);
  const success = roots.first();
  await expect(success).toHaveAttribute("data-type", "success");
  const successId = await success.getAttribute("data-operation-id");
  await page.clock.fastForward(1000);
  await success.hover();
  await page.clock.fastForward(16000);
  await expect(success).toHaveAttribute("data-operation-id", successId!);
  await expect(success).toContainText("更新启用状态成功");
  await page.mouse.move(0, 400);
  await page.clock.fastForward(3999);
  await expect(success).toHaveAttribute("data-operation-id", successId!);
  await expect(success).not.toHaveAttribute("data-ending-style");
  await page.clock.fastForward(1);
  await expect(
    page.locator("[data-operation-id]:not([data-ending-style])"),
  ).toHaveCount(0);
  // Allow Base UI to remove the toast after its exit lifecycle.
  await page.clock.runFor(200);
  await expect(roots).toHaveCount(0);

  let releasePatch!: () => void;
  const pendingPatch = new Promise<void>((resolve) => {
    releasePatch = resolve;
  });
  await page.route(
    `**/knowledge-bases/${BASE}/documents/${DOC}`,
    async (route) => {
      if (route.request().method() !== "PATCH") return route.fallback();
      await pendingPatch;
      await route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({ detail: "fixture failure" }),
      });
    },
  );
  await toggle.click();
  await expect(roots).toHaveCount(1);
  const critical = roots.first();
  await expect(critical).toHaveAttribute("data-type", "loading");
  const criticalId = await critical.getAttribute("data-operation-id");
  expect(criticalId).not.toBe(successId);
  await page.clock.fastForward(16000);
  await expect(critical).toHaveAttribute("data-type", "loading");
  await expect(critical).toHaveAttribute("data-operation-id", criticalId!);
  await expect(critical).not.toHaveAttribute("data-ending-style");
  releasePatch();
  await expect(critical).toHaveAttribute("data-type", "error");
  await expect(critical).toContainText("更新启用状态失败，请重试");
  await page.clock.fastForward(16000);
  await expect(critical).toHaveAttribute("data-type", "error");
  await expect(critical).toHaveAttribute("data-operation-id", criticalId!);
  await expect(critical).not.toHaveAttribute("data-ending-style");
});

test("source dialog keeps both actions and full policy inside its width", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.goto(`/knowledge?base=${BASE}`);
  for (const viewport of [
    { width: 1492, height: 840 },
    { width: 820, height: 620 },
  ]) {
    await page.setViewportSize(viewport);
    await page.getByRole("button", { name: "添加来源", exact: true }).click();
    const dialog = page.getByRole("dialog", { name: "添加来源", exact: true });
    await expect(dialog).toBeVisible();
    expect(
      await dialog.evaluate((node) => node.scrollWidth <= node.clientWidth),
    ).toBe(true);
    for (const name of ["选择本地文件", "添加网页链接", "关闭"]) {
      const button = dialog.getByRole("button", { name, exact: true });
      await expect(button).toBeVisible();
      expect(
        await button.evaluate((node) => {
          const popup = node
            .closest('[role="dialog"]')!
            .getBoundingClientRect();
          const rect = node.getBoundingClientRect();
          return rect.left >= popup.left && rect.right <= popup.right;
        }),
      ).toBe(true);
    }
    await dialog.getByRole("button", { name: "关闭", exact: true }).click();
    await expect(dialog).not.toBeVisible();
  }
});
