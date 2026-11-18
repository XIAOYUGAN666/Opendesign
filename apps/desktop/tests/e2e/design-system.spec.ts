import type { Locator } from "@playwright/test";
import { test, expect } from "./fixtures/design-system";

for (const dark of [false, true]) {
  for (const [type, intent] of [
    ["success", "success"],
    ["info", "information"],
    ["warning", "warning"],
    ["error", "danger"],
    ["loading", "neutral"],
  ]) {
    test(`typed feedback uses a shared surface and aligned content (${type}, ${dark ? "dark" : "light"})`, async ({
      page,
      mountCase,
    }) => {
      await page.emulateMedia({ reducedMotion: "reduce" });
      await mountCase("feedback");
      await page.evaluate(
        (value) => document.documentElement.classList.toggle("dark", value),
        dark,
      );
      await page
        .getByRole("button", { name: `普通 ${type}`, exact: true })
        .click();
      const toast = page
        .locator('[data-slot="toast"]')
        .filter({ hasText: `状态 ${type}` });
      await expect(toast).toBeVisible();
      const colors = await toast.evaluate((el, intent) => {
        const probe = document.createElement("span");
        el.append(probe);
        const resolve = (
          property: "color" | "backgroundColor" | "borderTopColor",
          token: string,
        ) => {
          probe.style[property] = `var(${token})`;
          return getComputedStyle(probe)[property];
        };
        const result = {
          background: getComputedStyle(el).backgroundColor,
          expectedBackground: resolve(
            "backgroundColor",
            "--ds-surface-overlay",
          ),
          border: getComputedStyle(el).borderTopColor,
          expectedBorder: resolve("borderTopColor", "--ds-border"),
          icon: getComputedStyle(
            el.querySelector('[data-slot="toast-icon"] svg')!,
          ).color,
          expectedIcon: resolve(
            "color",
            `--ds-icon-${intent === "neutral" ? "subtle" : intent}`,
          ),
        };
        probe.remove();
        return result;
      }, intent);
      expect(colors.background).toBe(colors.expectedBackground);
      expect(colors.border).toBe(colors.expectedBorder);
      expect(colors.icon).toBe(colors.expectedIcon);
      const [icon, title, close, description] = await Promise.all([
        toast.locator('[data-slot="toast-icon"]').boundingBox(),
        toast.locator('[data-slot="toast-title"]').boundingBox(),
        toast.locator('[data-slot="toast-close"]').boundingBox(),
        toast.locator('[data-slot="toast-description"]').boundingBox(),
      ]);
      expect(
        Math.abs(icon!.y + icon!.height / 2 - (title!.y + title!.height / 2)),
      ).toBeLessThanOrEqual(1);
      expect(
        Math.abs(close!.y + close!.height / 2 - (title!.y + title!.height / 2)),
      ).toBeLessThanOrEqual(1);
      expect(description!.x).toBe(title!.x);
      const action = await toast
        .getByRole("button", { name: "查看详情" })
        .boundingBox();
      expect(action!.x).toBe(title!.x);
      expect(
        await contrast(toast, '[data-slot="toast-title"]'),
      ).toBeGreaterThanOrEqual(4.5);
      expect(
        await contrast(toast, '[data-slot="toast-description"]'),
      ).toBeGreaterThanOrEqual(4.5);
      expect(
        await contrast(toast.locator('[data-slot="toast-icon"]'), "svg"),
      ).toBeGreaterThanOrEqual(3);
      expect(await contrast(toast, "button")).toBeGreaterThanOrEqual(4.5);
    });
  }
}

for (const dark of [false, true]) {
  test(`feedback wraps inside a narrow window (${dark ? "dark" : "light"})`, async ({
    page,
    mountCase,
  }, testInfo) => {
    await page.setViewportSize({ width: 320, height: 600 });
    await mountCase("feedback");
    await page.evaluate(
      (value) => document.documentElement.classList.toggle("dark", value),
      dark,
    );
    await page.getByRole("button", { name: "普通 error", exact: true }).click();
    const toast = page
      .locator('[data-slot="toast"]')
      .filter({ hasText: "状态 error" });
    await expect(toast).toBeVisible();
    const bounds = await toast.evaluate((el) => {
      const box = el.getBoundingClientRect();
      return {
        left: box.left,
        right: box.right,
        scroll: el.scrollWidth,
        width: el.clientWidth,
      };
    });
    expect(bounds.left).toBeGreaterThanOrEqual(16);
    expect(bounds.right).toBeLessThanOrEqual(304);
    expect(bounds.scroll).toBeLessThanOrEqual(bounds.width);
    await expect(
      toast.getByRole("button", { name: "查看详情" }),
    ).toBeInViewport();
    // Base UI exposes Close to assistive technology when the stack is engaged.
    await toast.hover();
    await expect(
      toast.getByRole("button", { name: "Close toast" }),
    ).toBeInViewport();
    await toast.screenshot({ path: testInfo.outputPath("toast-narrow.png") });
  });
}

test("native stack limits eighteen notifications and each visible Close targets its own toast", async ({
  page,
  mountCase,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mountCase("feedback");
  await page.getByRole("button", { name: "连续显示十八条通知" }).click();
  const viewport = page.locator('[data-slot="toast-viewport"]').last();
  const visible = viewport.locator(
    '[data-slot="toast"]:not([data-limited]):not([data-ending-style])',
  );
  await expect(visible).toHaveCount(3);
  const front = viewport.locator('[data-stack-position="front"]');
  await front.hover();
  await expect(viewport).toHaveAttribute("data-expanded", "");
  await expect(visible.getByRole("button", { name: "展开通知" })).toHaveCount(
    3,
  );
  const middle = viewport.locator('[data-slot="toast"]').filter({
    has: page.getByRole("heading", {
      name: "更新启用状态成功 17",
      exact: true,
    }),
  });
  await middle.getByRole("button", { name: "展开通知" }).click();
  await middle.getByRole("button", { name: "关闭", exact: true }).click();
  await expect(middle).toHaveCount(0);
  await expect(visible).toHaveCount(3);
  for (const index of [18, 16, 15]) {
    await expect(
      visible.filter({
        has: page.getByRole("heading", {
          name: `更新启用状态成功 ${index}`,
          exact: true,
        }),
      }),
    ).toHaveCount(1);
  }
  expect(await viewport.evaluate((el) => getComputedStyle(el).overflowY)).toBe(
    "visible",
  );
  await expect(
    viewport.locator('[data-slot="toast"][data-limited]'),
  ).toHaveCount(14);
});

test("official stack interpolates transforms smoothly on expansion", async ({
  page,
  mountCase,
}) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await mountCase("feedback");
  await page.getByRole("button", { name: "显示通知组" }).click();
  const viewport = page.locator('[data-slot="toast-viewport"]').last();
  const front = viewport.locator('[data-stack-position="front"]');
  const second = viewport.locator('[data-stack-position="second"]');
  await expect(front).toHaveCSS("transform", "matrix(1, 0, 0, 1, 0, 0)");
  await expect(second).toHaveCSS("transition-property", "transform, opacity");
  await expect(second).toHaveCSS(
    "transition-timing-function",
    "cubic-bezier(0.4, 1, 0.6, 1)",
  );
  await expect(second).toHaveCSS("transition-duration", "0.2s");
  const collapsed = await second.evaluate(
    (el) => new DOMMatrix(getComputedStyle(el).transform).m42,
  );
  await front.hover();
  const frames = await second.evaluate(async (el) => {
    const values: number[] = [];
    for (let index = 0; index < 18; index++) {
      await new Promise<void>((resolve) =>
        requestAnimationFrame(() => resolve()),
      );
      values.push(new DOMMatrix(getComputedStyle(el).transform).m42);
    }
    return values;
  });
  expect(
    new Set(frames.map((value) => Math.round(value * 100))).size,
  ).toBeGreaterThan(2);
  expect(frames.at(-1)!).toBeGreaterThan(collapsed + 1);
  for (let index = 1; index < frames.length; index++)
    expect(frames[index]).toBeGreaterThanOrEqual(frames[index - 1] - 0.1);
});

test("notifications of different heights resize without observer errors", async ({
  page,
  mountCase,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await mountCase("feedback");
  await page.getByRole("button", { name: "显示成功" }).click();
  await page.getByRole("button", { name: "显示重要通知" }).click();
  const front = page.locator('[data-stack-position="front"]');
  await front.hover();
  await expect(front).toHaveAttribute("data-expanded", "");
  await front.getByRole("button", { name: "展开通知" }).click();
  await expect(front.locator('[data-slot="toast-description"]')).toBeVisible();
  await page.getByRole("button", { name: "显示成功" }).focus();
  await page.mouse.move(0, 500);
  await expect(front).not.toHaveAttribute("data-expanded", "");
  await front.evaluate(async (node) => {
    await Promise.allSettled(
      node.getAnimations().map((animation) => animation.finished),
    );
  });
  const second = page.locator('[data-stack-position="second"]');
  const heights = await second.evaluate((node) => ({
    root: node.clientHeight,
    content: node.querySelector('[data-slot="toast-content"]')!.clientHeight,
  }));
  expect(heights.content).toBeLessThan(heights.root);
  expect(
    errors.filter((message) => message.includes("ResizeObserver loop")),
  ).toEqual([]);
});

test("native toast motion honors reduced-motion preferences", async ({
  page,
  mountCase,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mountCase("feedback");
  await page.getByRole("button", { name: "显示通知组" }).click();
  const viewport = page.locator('[data-slot="toast-viewport"]').last();
  await expect(viewport.locator('[data-stack-position="front"]')).toHaveCSS(
    "transition-property",
    "none",
  );
});

test("toast follows a swipe without interpolation and fades on dismissal", async ({
  page,
  mountCase,
}) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await mountCase("feedback");
  await page.getByRole("button", { name: "显示成功" }).click();
  const toast = page
    .locator('[data-slot="toast"]')
    .filter({ hasText: "保存成功" });
  await expect(toast).toHaveCSS("opacity", "1");
  const box = (await toast.boundingBox())!;
  await page.mouse.move(box.x + 48, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + 128, box.y + box.height / 2, { steps: 5 });
  await expect(toast).toHaveAttribute("data-swiping", "");
  await expect(toast).toHaveCSS("transition-property", "none");
  await page.mouse.up();
  await expect(toast).toBeHidden();
});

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
  const variants = ["success", "error", "info", "warning"].flatMap((type) =>
    (["auto-dismiss", "group"] as const).map((mode) => ({ type, mode })),
  );
  for (const { type, mode } of variants) {
    test(`${mode} toast ${type} appearance expands with readable actions (${dark ? "dark" : "light"})`, async ({
      page,
      mountCase,
    }) => {
      await page.emulateMedia({ reducedMotion: "reduce" });
      await mountCase("bold");
      await page.evaluate(
        (value) => document.documentElement.classList.toggle("dark", value),
        dark,
      );
      await page
        .getByRole("button", { name: `${type} ${mode}`, exact: true })
        .click();
      const toast = page
        .locator('[data-slot="toast"]')
        .filter({ hasText: `通知 ${type}` });
      await expect(toast).toBeVisible();
      const intent =
        type === "error" ? "danger" : type === "info" ? "neutral" : type;
      const boldBackground = await toast.evaluate((node, intent) => {
        const probe = document.createElement("div");
        probe.style.backgroundColor = `var(--ds-background-${intent}-bold)`;
        node.appendChild(probe);
        const expected = getComputedStyle(probe).backgroundColor;
        probe.remove();
        return expected;
      }, intent);
      await expect(toast).toHaveCSS("background-color", boldBackground);
      await expect(toast).toHaveAttribute("data-toast-mode", mode);
      await expect(toast.getByText("详情说明")).toBeHidden();
      await toast.getByRole("button", { name: "展开通知" }).click();
      for (const name of ["主要动作", "次要动作"]) {
        await expect(toast.getByRole("button", { name })).toHaveAttribute(
          "data-variant",
          "outline",
        );
        expect(
          await contrast(
            toast,
            name === "主要动作"
              ? '[data-slot="toast-action"]'
              : 'button:not([data-slot="toast-action"]):not([aria-controls])',
          ),
        ).toBeGreaterThanOrEqual(4.5);
      }
      for (const selector of [
        '[data-slot="toast-title"]',
        '[data-slot="toast-description"]',
      ]) {
        await expect(toast.locator(selector)).toBeVisible();
        expect(
          await contrast(toast, selector),
          `${type} ${selector}`,
        ).toBeGreaterThanOrEqual(4.5);
      }
      expect(
        await contrast(toast.locator('[data-slot="toast-icon"]'), "svg"),
        `${type} icon`,
      ).toBeGreaterThanOrEqual(3);
      if (mode === "group") {
        await toast.getByRole("button", { name: "关闭", exact: true }).click();
        await expect(toast).toBeHidden();
      }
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
test("native notification stack unfolds on hover and keyboard focus and folds again", async ({
  page,
  mountCase,
}) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await mountCase("feedback");
  await page.getByRole("button", { name: "显示通知组" }).click();
  const viewport = page.locator('[data-slot="toast-viewport"]').last();
  const front = viewport.locator('[data-stack-position="front"]');
  const second = viewport.locator('[data-stack-position="second"]');
  const background = viewport.locator('[data-stack-position="background"]');
  const backgroundContent = background.locator('[data-slot="toast-content"]');
  await expect(front).toContainText("最新消息");
  await expect(backgroundContent).toHaveCSS("opacity", "0");
  await front.hover();
  await expect(backgroundContent).toHaveCSS("opacity", "1");
  const positions = await Promise.all(
    [front, second, background].map((item) => item.boundingBox()),
  );
  expect(positions[1]!.y).toBeGreaterThanOrEqual(
    positions[0]!.y + positions[0]!.height,
  );
  expect(positions[2]!.y).toBeGreaterThanOrEqual(
    positions[1]!.y + positions[1]!.height,
  );
  await page.mouse.move(0, 400);
  await expect(backgroundContent).toHaveCSS("opacity", "0");
  await page.getByRole("button", { name: "显示通知组" }).focus();
  await page.keyboard.press("F6");
  await expect(viewport).toBeFocused();
  await expect(backgroundContent).toHaveCSS("opacity", "1");
  await expect(
    viewport.getByRole("button", { name: "Close toast" }),
  ).toHaveCount(3);
  await page.keyboard.press("Shift+Tab");
  await expect(page.getByRole("button", { name: "显示通知组" })).toBeFocused();
  await expect(backgroundContent).toHaveCSS("opacity", "0");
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
    await toast.getByRole("button", { name: "展开通知" }).click();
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
