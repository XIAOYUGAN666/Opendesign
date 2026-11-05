import type { Locator } from "@playwright/test";
import { test, expect } from "./fixtures/design-system";

for (const dark of [false, true]) {
  for (const width of [320, 1280]) {
    test(`page and transcript loading use text-free skeletons (${dark ? "dark" : "light"}, ${width}px)`, async ({
      page,
      mountCase,
    }) => {
      await page.setViewportSize({ width, height: 600 });
      await page.emulateMedia({ reducedMotion: "reduce" });
      for (const caseId of ["page-loading", "transcript-loading"]) {
        if (caseId === "transcript-loading") {
          await page.evaluate(() => {
            (
              window as unknown as { __unmountAds?: () => void }
            ).__unmountAds?.();
            document.querySelector('[data-testid="real-components"]')?.remove();
          });
        }
        await mountCase(caseId);
        await page.evaluate(
          (value) => document.documentElement.classList.toggle("dark", value),
          dark,
        );
        const status = page.getByRole("status", { name: "正在加载对话" });
        await expect(status).toBeVisible();
        await expect(status).toHaveAttribute("aria-busy", "true");
        await expect(status).toHaveText("");
        await expect(
          status.locator('button, input, textarea, [tabindex="0"]'),
        ).toHaveCount(0);
        const placeholders = status.locator('[data-slot="skeleton"]');
        await expect(placeholders.first()).toBeVisible();
        expect(await placeholders.count()).toBeGreaterThan(4);
        const appearance = await placeholders.first().evaluate((node) => ({
          animation: getComputedStyle(node).animationName,
          background: getComputedStyle(node).backgroundColor,
        }));
        expect(appearance.animation).toBe("none");
        expect(appearance.background).not.toBe("rgba(0, 0, 0, 0)");
        expect(
          await status.evaluate((node) => node.scrollWidth <= node.clientWidth),
        ).toBe(true);
        const screenshotPath = test.info().outputPath(`${caseId}.png`);
        await page
          .getByTestId("real-components")
          .screenshot({ path: screenshotPath });
        await test.info().attach(`${caseId}.png`, { path: screenshotPath });
      }
    });
  }
}

for (const dark of [false, true]) {
  test(`official approval receipt icons preserve their semantic colors (${dark ? "dark" : "light"})`, async ({
    page,
    mountCase,
  }) => {
    await mountCase("approval-receipts");
    await page.evaluate(
      (value) => document.documentElement.classList.toggle("dark", value),
      dark,
    );
    for (const [title, token] of [
      ["完成操作", "--ds-icon-success"],
      ["拒绝操作", "--ds-text-subtle"],
    ]) {
      const icon = page
        .getByRole("group", { name: title })
        .getByRole("status")
        .locator("svg");
      await expect(icon).toBeVisible();
      const colors = await icon.evaluate((node, semanticToken) => {
        const probe = document.createElement("span");
        probe.style.color = `var(${semanticToken})`;
        node.parentElement!.append(probe);
        const result = {
          actual: getComputedStyle(node).color,
          expected: getComputedStyle(probe).color,
        };
        probe.remove();
        return result;
      }, token);
      expect.soft(colors.actual, `${title} ${token}`).toBe(colors.expected);
    }
  });
}

for (const dark of [false, true]) {
  test(`typography roles preserve computed size, line height and weight (${dark ? "dark" : "light"})`, async ({
    page,
    mountCase,
  }) => {
    await mountCase("typography");
    await page.evaluate(
      (value) => document.documentElement.classList.toggle("dark", value),
      dark,
    );
    const cases = [
      ["字体按钮", "--ds-font-body", "--ds-font-weight-medium"],
      ["字体切换", "--ds-font-body", "--ds-font-weight-medium"],
      ["字体标签", "--ds-font-body-small", "--ds-font-weight-semibold"],
      ["字体输入", "--ds-font-body", "--ds-font-weight-regular"],
      ["字体进度", "--ds-font-body", "--ds-font-weight-medium"],
      ["字体卡片", "--ds-font-body-small", "--ds-font-weight-medium"],
      ["普通表头", "--ds-font-body-small", "--ds-font-weight-semibold"],
      ["排序列", "--ds-font-body-small", "--ds-font-weight-semibold"],
      ["普通正文", "--ds-font-body", "--ds-font-weight-regular"],
      ["小号正文", "--ds-font-body-small", "--ds-font-weight-regular"],
      ["正文半粗", "--ds-font-body", "--ds-font-weight-semibold"],
      ["小号正文半粗", "--ds-font-body-small", "--ds-font-weight-semibold"],
      ["标题正文", "--ds-font-heading-small", "--ds-font-weight-bold"],
    ];
    for (const [label, token, weight] of cases) {
      const element =
        label === "排序列"
          ? page.getByRole("button", { name: "排序 排序列" })
          : label === "字体输入"
            ? page.getByRole("textbox", { name: label })
            : page.getByText(label, { exact: true });
      const actual = await element.evaluate(
        (el, { role, weightRole }) => {
          const probe = document.createElement("span");
          probe.style.font = `var(${role})`;
          document.body.append(probe);
          const expected = getComputedStyle(probe);
          const actual = getComputedStyle(el);
          const result = {
            size: actual.fontSize,
            lineHeight: actual.lineHeight,
            weight: actual.fontWeight,
            expectedSize: expected.fontSize,
            expectedLineHeight: expected.lineHeight,
            expectedWeight: getComputedStyle(el)
              .getPropertyValue(weightRole)
              .trim(),
          };
          probe.remove();
          return result;
        },
        { role: token, weightRole: weight },
      );
      expect.soft(actual.size, label).toBe(actual.expectedSize);
      expect.soft(actual.lineHeight, label).toBe(actual.expectedLineHeight);
      expect.soft(actual.weight, label).toBe(actual.expectedWeight);
    }
  });
}

for (const dark of [false, true]) {
  for (const [type, role, inverse] of [
    ["success", "success", "inverse"],
    ["error", "danger", "inverse"],
    ["info", "neutral", "inverse"],
    ["loading", "neutral", "inverse"],
    ["warning", "warning", "warning-inverse"],
  ]) {
    test(`bold ${type} actual roles and contrast (${dark ? "dark" : "light"})`, async ({
      page,
      mountCase,
    }) => {
      await page.emulateMedia({ reducedMotion: "reduce" });
      await mountCase("bold");
      await page.evaluate(
        (value) => document.documentElement.classList.toggle("dark", value),
        dark,
      );
      await page.getByRole("button", { name: type, exact: true }).click();
      const toast = page
        .locator('[data-slot="toast"]')
        .filter({ hasText: `通知 ${type}` });
      await expect(toast).toBeVisible();
      const roles = await toast.evaluate(
        (el, tokens) => {
          const probe = document.createElement("span");
          el.append(probe);
          const resolve = (
            property: "color" | "backgroundColor",
            token: string,
          ) => {
            probe.style[property] = `var(${token})`;
            return getComputedStyle(probe)[property];
          };
          const result = {
            background: getComputedStyle(el).backgroundColor,
            expectedBackground: resolve(
              "backgroundColor",
              `--ds-background-${tokens.role}-bold`,
            ),
            text: getComputedStyle(el).color,
            expectedText: resolve("color", `--ds-text-${tokens.inverse}`),
            icon: getComputedStyle(
              el.querySelector('[data-slot="toast-icon"] svg')!,
            ).color,
            expectedIcon: resolve("color", `--ds-icon-${tokens.inverse}`),
          };
          probe.remove();
          return result;
        },
        { role, inverse },
      );
      expect(roles.background).toBe(roles.expectedBackground);
      expect(roles.text).toBe(roles.expectedText);
      expect(roles.icon).toBe(roles.expectedIcon);
      for (const action of await toast.locator("button").all()) {
        expect(
          await action.evaluate((el) => getComputedStyle(el).backgroundColor),
        ).toBe("rgba(0, 0, 0, 0)");
      }
      for (const selector of [
        '[data-slot="toast-title"]',
        '[data-slot="toast-description"]',
        'button[data-slot="toast-action"]',
        'button:not([data-slot="toast-action"])',
      ]) {
        await expect(toast.locator(selector)).toBeVisible();
        expect(
          await contrast(toast, selector),
          `${type} ${selector}`,
        ).toBeGreaterThanOrEqual(4.5);
      }
      expect(
        await contrast(toast, '[data-slot="toast-icon"] svg'),
        `${type} icon`,
      ).toBeGreaterThanOrEqual(3);
    });
  }
}

test("combobox reduced motion, calendar small type and Spotlight arrow render", async ({
  page,
  mountCase,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mountCase("form-extra");
  await page.getByRole("combobox", { name: "搜索材料" }).click();
  const popup = page.locator('[data-slot="combobox-content"]');
  await expect(popup).toBeVisible();
  const motion = await popup.evaluate((el) => ({
    animation: getComputedStyle(el).animationName,
    transition: getComputedStyle(el).transitionProperty,
  }));
  expect(motion).toEqual({ animation: "none", transition: "none" });
  await page.keyboard.press("Escape");
  const calendar = page.locator('[data-slot="calendar"]');
  for (const selector of [".rdp-weekday", ".rdp-week_number"]) {
    const cell = calendar.locator(selector).first();
    await expect(cell).toBeVisible();
    const sizes = await cell.evaluate((el) => {
      const probe = document.createElement("span");
      probe.style.font = "var(--ds-font-body-small)";
      el.append(probe);
      const result = [
        getComputedStyle(el).fontSize,
        getComputedStyle(probe).fontSize,
      ];
      probe.remove();
      return result;
    });
    expect(sizes[0]).toBe(sizes[1]);
  }
  await page.getByRole("button", { name: "打开提示" }).click();
  const spotlight = page.locator('[data-slot="spotlight-content"]');
  const arrow = spotlight.locator('[data-slot="spotlight-arrow"]');
  await expect(arrow).toBeVisible();
  expect(await arrow.getAttribute("data-side")).toBe(
    await spotlight.getAttribute("data-side"),
  );
  const geometry = await spotlight.evaluate((el) => {
    const popup = el.getBoundingClientRect(),
      arrow = el
        .querySelector('[data-slot="spotlight-arrow"]')!
        .getBoundingClientRect();
    return {
      side: el.getAttribute("data-side"),
      top: arrow.top,
      bottom: arrow.bottom,
      popupTop: popup.top,
      popupBottom: popup.bottom,
    };
  });
  if (geometry.side === "bottom")
    expect(geometry.top).toBeLessThan(geometry.popupTop);
  else if (geometry.side === "top")
    expect(geometry.bottom).toBeGreaterThan(geometry.popupBottom);
  else throw new Error(`Unexpected spotlight side ${geometry.side}`);
  await page.getByText("关闭提示").click();
  await expect(page.getByRole("button", { name: "打开提示" })).toBeFocused();
});

async function contrast(locator: Locator, foreground = "self") {
  return locator.evaluate((element, target) => {
    const canvas = document.createElement("canvas").getContext("2d")!;
    const color = (value: string) => {
      canvas.clearRect(0, 0, 1, 1);
      canvas.fillStyle = value;
      canvas.fillRect(0, 0, 1, 1);
      return [...canvas.getImageData(0, 0, 1, 1).data];
    };
    const over = (top: number[], bottom: number[]) => {
      const a = top[3] / 255,
        b = bottom[3] / 255;
      const alpha = a + b * (1 - a);
      return top.map((v, i) =>
        i === 3
          ? alpha * 255
          : alpha
            ? (v * a + bottom[i] * b * (1 - a)) / alpha
            : 0,
      );
    };
    const luminance = (rgba: number[]) =>
      rgba
        .slice(0, 3)
        .map((v) => {
          const s = v / 255;
          return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
        })
        .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
    let background = color(getComputedStyle(element).backgroundColor);
    let ancestor = element.parentElement;
    while (background[3] < 255 && ancestor) {
      background = over(
        background,
        color(getComputedStyle(ancestor).backgroundColor),
      );
      ancestor = ancestor.parentElement;
    }
    if (background[3] < 255)
      background = over(background, [255, 255, 255, 255]);
    const foregroundElement =
      target === "self" ? element : element.querySelector(target);
    if (!foregroundElement) throw new Error(`Missing foreground ${target}`);
    const foregroundColor = over(
      color(getComputedStyle(foregroundElement).color),
      background,
    );
    const a = luminance(foregroundColor),
      b = luminance(background);
    return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
  }, foreground);
}

for (const dark of [false, true]) {
  test(`actual controls retain focus, contrast and selected states (${dark ? "dark" : "light"})`, async ({
    page,
    mountCase,
  }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await mountCase("actions");
    await page.evaluate(
      (isDark) => document.documentElement.classList.toggle("dark", isDark),
      dark,
    );
    const host = page.getByTestId("real-components");
    const input = host.getByRole("textbox", { name: "项目名称" });
    await input.focus();
    const outline = await input.evaluate((element) => {
      const css = getComputedStyle(element);
      return { style: css.outlineStyle, width: parseFloat(css.outlineWidth) };
    });
    expect(outline.style).toBe("solid");
    expect(outline.width).toBeGreaterThanOrEqual(2);
    const selected = host.getByRole("button", { name: "已选中" });
    await selected.focus();
    await expect(selected).toHaveAttribute("aria-pressed", "true");
    expect(
      await selected.evaluate((el) => getComputedStyle(el).outlineWidth),
    ).toBe("2px");
    const colors = await selected.evaluate((el) => ({
      color: getComputedStyle(el).color,
      background: getComputedStyle(el).backgroundColor,
      theme: document.documentElement.className,
    }));
    expect(
      await contrast(selected),
      `selected button text contrast ${JSON.stringify(colors)}`,
    ).toBeGreaterThanOrEqual(4.5);
    for (const name of ["保存", "取消", "删除"]) {
      const ratio = await contrast(
        host.getByRole("button", { name, exact: true }),
      );
      expect(ratio, `${name} text contrast`).toBeGreaterThanOrEqual(4.5);
    }
    expect(
      await host
        .getByRole("button", { name: "保存", exact: true })
        .evaluate((el) => getComputedStyle(el).transitionProperty),
    ).toBe("none");
  });
  for (const [name, state] of [
    ["已选择", "true"],
    ["部分选择", "mixed"],
  ]) {
    test(`held ${name} glyph contrast and focus (${dark ? "dark" : "light"})`, async ({
      page,
      mountCase,
    }) => {
      await page.emulateMedia({ reducedMotion: "reduce" });
      await mountCase("actions");
      await page.evaluate(
        (isDark) => document.documentElement.classList.toggle("dark", isDark),
        dark,
      );
      const checkbox = page.getByRole("checkbox", { name });
      await checkbox.focus();
      await expect(checkbox).toHaveAttribute("aria-checked", state);
      expect(
        await checkbox.evaluate((el) => getComputedStyle(el).outlineWidth),
      ).toBe("2px");
      const box = (await checkbox.boundingBox())!;
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await page.mouse.down();
      expect(await checkbox.evaluate((el) => el.matches(":active"))).toBe(true);
      await expect(checkbox.locator("svg")).toBeVisible();
      expect(
        await contrast(checkbox, "svg"),
        `${name} held icon contrast`,
      ).toBeGreaterThanOrEqual(3);
      await page.mouse.up();
    });
  }
}
test("long Chinese card reflows at 320px and retains its more action at 200% text", async ({
  page,
  mountCase,
}) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await mountCase("content");
  const title = page.locator('[data-slot="card-title"]');
  const originalFontSize = await title.evaluate((el) =>
    parseFloat(getComputedStyle(el).fontSize),
  );
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  expect(
    await title.evaluate((el) => parseFloat(getComputedStyle(el).fontSize)),
  ).toBeCloseTo(originalFontSize * 2);
  const host = page.getByTestId("real-components");
  await expect(
    host
      .getByRole("navigation", { name: "项目路径" })
      .getByRole("link", { name: "当前知识库" }),
  ).toHaveAttribute("aria-current", "page");
  await expect(host.locator('[data-slot="skeleton"]')).toHaveAttribute(
    "aria-hidden",
    "true",
  );
  await page.emulateMedia({ reducedMotion: "reduce" });
  expect(
    await host
      .locator('[data-slot="skeleton"]')
      .evaluate((el) => getComputedStyle(el).animationName),
  ).toBe("none");
  await expect(host.getByRole("button", { name: "更多操作" })).toBeVisible();
  expect(await host.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(
    true,
  );
});
test("manual tabs and nested dialog Select retain keyboard and portal behavior", async ({
  page,
  mountCase,
}) => {
  await mountCase("overlays");
  await page.getByRole("tab", { name: "知识库", exact: true }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(
    page.getByRole("tab", { name: "插件", exact: true }),
  ).toBeFocused();
  await expect(
    page.getByRole("tab", { name: "知识库", exact: true }),
  ).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("tabpanel")).toHaveText("插件内容");
  await page.getByRole("button", { name: "打开弹窗" }).click();
  await page.getByRole("combobox", { name: "分类" }).click();
  const popup = page.locator('[data-slot="select-content"]');
  await expect(popup).toBeVisible();
  expect(
    await popup.evaluate(
      (el) => !el.closest('[data-testid="real-components"]'),
    ),
  ).toBe(true);
  expect(
    await popup.evaluate((el) => {
      const rect = el.getBoundingClientRect();
      return el.contains(
        document.elementFromPoint(
          rect.left + rect.width / 2,
          rect.top + rect.height / 2,
        ),
      );
    }),
  ).toBe(true);
  await page.getByRole("option", { name: "第二分类" }).click();
  await expect(page.getByRole("combobox", { name: "分类" })).toContainText(
    "第二分类",
  );
  await page.getByRole("button", { name: "弹窗内发送通知" }).click();
  const toast = page.getByText("弹窗内通知", { exact: true });
  await expect(toast).toBeVisible();
  expect(
    await toast.evaluate((el) => {
      const rect = el.getBoundingClientRect();
      const top = document.elementFromPoint(
        rect.left + rect.width / 2,
        rect.top + rect.height / 2,
      );
      return top === el || el.contains(top);
    }),
  ).toBe(true);
  await page.keyboard.press("F6");
  const viewport = page.locator('[data-slot="toast-viewport"]').last();
  await expect(viewport).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(viewport.locator('[data-slot="toast"]')).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(
    viewport.getByRole("button", { name: "Close toast" }),
  ).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(toast).toBeHidden();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "打开弹窗" })).toBeFocused();
});
test("notification group unfolds on hover and focus and folds again", async ({
  page,
  mountCase,
}) => {
  await mountCase("feedback");
  await page.getByRole("button", { name: "显示通知组" }).click();
  const group = page.getByRole("group", { name: "可关闭通知" });
  const front = group.locator('[data-stack-position="front"]');
  const second = group.locator('[data-stack-position="second"]');
  const background = group.locator('[data-stack-position="background"]');
  await expect(front).toContainText("最新消息");
  await expect(background).toBeHidden();
  await front.hover();
  await expect(background).toBeVisible();
  const positions = await Promise.all(
    [front, second, background].map((item) => item.boundingBox()),
  );
  expect(positions.every(Boolean)).toBe(true);
  expect(positions[1]!.y).toBeGreaterThanOrEqual(
    positions[0]!.y + positions[0]!.height,
  );
  expect(positions[2]!.y).toBeGreaterThanOrEqual(
    positions[1]!.y + positions[1]!.height,
  );
  await page.mouse.move(0, 400);
  await expect(background).toBeHidden();
  await page.getByRole("button", { name: "显示通知组" }).focus();
  await page.keyboard.press("F6");
  await expect(
    page.locator('[data-slot="toast-viewport"]').last(),
  ).toBeFocused();
  await expect(background).toBeVisible();
  await page.keyboard.press("Shift+Tab");
  await expect(page.getByRole("button", { name: "显示通知组" })).toBeFocused();
  await expect(background).toBeHidden();
});
for (const dark of [false, true]) {
  test(`feedback descriptions preserve contrast (${dark ? "dark" : "light"})`, async ({
    page,
    mountCase,
  }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await mountCase("feedback");
    await page.evaluate(
      (isDark) => document.documentElement.classList.toggle("dark", isDark),
      dark,
    );
    const banner = page.getByRole("alert").filter({ hasText: "连接失败" });
    expect(
      await contrast(banner, '[data-slot="alert-description"]'),
    ).toBeGreaterThanOrEqual(4.5);
    await page.getByRole("button", { name: "显示重要通知" }).click();
    const toast = page
      .locator('[data-slot="toast"]')
      .filter({ hasText: "重要错误" });
    await expect(toast).toBeVisible();
    expect(
      await contrast(toast, '[data-slot="toast-description"]'),
    ).toBeGreaterThanOrEqual(4.5);
  });
}
test("real DataTable exposes controlled sorting through a keyboard button", async ({
  page,
  mountCase,
}) => {
  await mountCase("data");
  const heading = page
    .getByTestId("real-components")
    .getByRole("columnheader", { name: /名称/ });
  await expect(
    page
      .getByRole("table", { name: "基础表格" })
      .getByRole("cell", { name: "木材" }),
  ).toBeVisible();
  const sortButton = heading.getByRole("button", { name: "排序 名称" });
  await sortButton.focus();
  await expect(sortButton).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(heading).toHaveAttribute("aria-sort", "ascending");
  await page.keyboard.press("Space");
  await expect(heading).toHaveAttribute("aria-sort", "descending");
});
test("feedback uses top-center real portal and contextual message restores focus", async ({
  page,
  mountCase,
}) => {
  await mountCase("feedback");
  await page.getByRole("button", { name: "显示错误" }).click();
  const notification = page.getByText("操作失败，请检查当前连接", {
    exact: true,
  });
  await expect(notification).toBeVisible();
  for (const width of [320, 1280]) {
    await page.setViewportSize({ width, height: 900 });
    const box = await page
      .locator('[data-slot="toast-viewport"]')
      .last()
      .boundingBox();
    const titlebar = await page
      .getByRole("banner", { name: "窗口标题栏" })
      .boundingBox();
    const gap = await page.evaluate(
      () =>
        parseFloat(
          getComputedStyle(document.documentElement).getPropertyValue(
            "--ds-space-200",
          ),
        ) * parseFloat(getComputedStyle(document.documentElement).fontSize),
    );
    expect(box).not.toBeNull();
    expect(titlebar).not.toBeNull();
    expect(Math.abs(box!.x + box!.width / 2 - width / 2)).toBeLessThan(2);
    expect(box!.y).toBeGreaterThanOrEqual(
      titlebar!.y + titlebar!.height + gap - 0.5,
    );
    expect(box!.y).toBeLessThan(80);
  }
  await page.getByRole("button", { name: "查看原因" }).click();
  await expect(
    page.getByText("保留实际失败原因与恢复入口。", { exact: true }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("button", { name: "查看原因" })).toBeFocused();
});
