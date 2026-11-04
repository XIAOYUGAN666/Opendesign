import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";

async function selectTheme(page: Page, label: "浅色" | "深色") {
  await page.getByRole("button", { name: "切换主题" }).click();
  await page.getByRole("menuitem", { name: label, exact: true }).click();
}

async function addTypographyFixture(page: Page) {
  await page.evaluate(() => {
    const fixture = document.createElement("section");
    fixture.dataset.testid = "typography-fixture";
    fixture.className = "min-w-0 max-w-full p-4";
    fixture.innerHTML = `
      <h1 data-testid="mixed-heading">OpenDesign 中文排版系统</h1>
      <p data-testid="mixed-body" class="leading-relaxed">
        Atlassian Sans 与系统中文回退共同呈现界面。This deliberately long mixed-language sentence verifies that 中文、English、数字 2026 与标点 can wrap safely inside a narrow Desktop viewport without causing page-level horizontal overflow.
      </p>
      <p>运行 <code data-testid="inline-code">pnpm run build</code> 验证构建。</p>
      <pre data-testid="code-block"><code>// 中文注释\nconst artifactId = "artifact_01";</code></pre>
    `;
    document.querySelector('main[aria-label="应用内容"]')?.append(fixture);
  });
}

test("self-hosts the design-system sans and mono fonts across themes and widths", async ({
  page,
}) => {
  const fontRequests: string[] = [];
  await page.route(
    /https?:\/\/(?!127\.0\.0\.1(?::|\/)|localhost(?::|\/)).+/u,
    async (route) => {
      if (route.request().resourceType() === "font") await route.abort();
      else await route.continue();
    },
  );
  page.on("request", (request) => {
    if (request.resourceType() === "font") {
      fontRequests.push(request.url());
    }
  });

  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/", { waitUntil: "networkidle" });
  await selectTheme(page, "浅色");
  await addTypographyFixture(page);
  await page.evaluate(() => document.fonts.ready);

  const titleFont = await page
    .getByRole("banner", { name: "窗口标题栏" })
    .getByText("OpenDesign", { exact: true })
    .evaluate((element) => getComputedStyle(element).fontFamily);
  const headingFont = await page
    .getByTestId("mixed-heading")
    .evaluate((element) => getComputedStyle(element).fontFamily);
  const inlineCodeFont = await page
    .getByTestId("inline-code")
    .evaluate((element) => getComputedStyle(element).fontFamily);

  expect(titleFont).toMatch(/Atlassian Sans/iu);
  expect(headingFont).toMatch(/Atlassian Sans/iu);
  expect(inlineCodeFont).toMatch(/Atlassian Mono/iu);
  const loadedFamilies = await page.evaluate(() =>
    [...document.fonts]
      .filter((face) => face.status === "loaded")
      .map((face) => face.family),
  );
  expect(loadedFamilies).toContain("Atlassian Sans");
  expect(loadedFamilies).toContain("Atlassian Mono");
  expect(fontRequests.length).toBeGreaterThan(0);

  for (const requestUrl of fontRequests) {
    const url = new URL(requestUrl);
    expect(url.origin).toBe(new URL(page.url()).origin);
    // Next devtools loads its own font inside its shadow UI. This is not a
    // product font: installed Next owns this exact development-only endpoint.
    if (url.pathname === "/__nextjs_font/geist-latin.woff2") continue;
    expect(url.pathname).toMatch(
      /^\/fonts\/atlassian\/atlassian-(?:sans|mono)\.woff2$/u,
    );
  }
  expect(
    fontRequests.some(
      (url) =>
        new URL(url).pathname === "/fonts/atlassian/atlassian-sans.woff2",
    ),
  ).toBe(true);
  expect(
    fontRequests.some(
      (url) =>
        new URL(url).pathname === "/fonts/atlassian/atlassian-mono.woff2",
    ),
  ).toBe(true);

  const narrowBody = page.getByTestId("mixed-body");
  await expect(narrowBody).toBeVisible();
  expect(
    await narrowBody.evaluate(
      (element) => element.getBoundingClientRect().right <= window.innerWidth,
    ),
  ).toBe(true);

  await selectTheme(page, "深色");
  await expect(page.locator("html")).toHaveClass(/\bdark\b/u);
  await expect(page.getByTestId("typography-fixture")).toBeVisible();

  await page.setViewportSize({ width: 1440, height: 900 });
  expect(
    await narrowBody.evaluate(
      (element) => element.getBoundingClientRect().right <= window.innerWidth,
    ),
  ).toBe(true);
});
