import { expect, test } from "@playwright/test";

const skills = [
  { id: "package-0000000000000000--example-0", name: "示例技能" },
  { id: "package-0000000000000000--example-1", name: "Fixture 1" },
];
const digest = `sha256:${"0".repeat(64)}`;

test("adjacent plugin and skill references can be selected and sent", async ({
  page,
}) => {
  await page.addInitScript(() =>
    sessionStorage.setItem("skill-e2e-catalog-size", "50"),
  );
  const submissions: unknown[] = [];
  page.on("request", (request) => {
    if (
      request.method() === "POST" &&
      /\/threads\/[^/]+\/commands$/u.test(request.url())
    ) {
      submissions.push(request.postDataJSON());
    }
  });
  await page.route("**/skill-runtime/status", (route) =>
    route.fulfill({
      headers: {
        "access-control-allow-origin": "*",
        "access-control-allow-headers": "authorization,content-type",
        "access-control-allow-methods": "GET, OPTIONS",
      },
      json: {
        schemaVersion: 1,
        revision: 1,
        hostGeneration: "fixture",
        hostRevision: 1,
        skills: skills.map(({ id }) => ({
          id,
          digest,
          synced: true,
          enabled: true,
        })),
      },
    }),
  );
  await page.route("**/plugin-runtime/packages/*/*", (route) => {
    const url = new URL(route.request().url());
    const packageId = url.pathname.split("/")[3];
    const identity = {
      packageId,
      sourceIdentity: "github:XIAOYUGAN666/opendesign-plugins",
    };
    const semanticFingerprint = `sha256:${"b".repeat(64)}`;
    return route.fulfill({
      headers: {
        "access-control-allow-origin": "*",
        "access-control-allow-headers": "authorization,content-type",
        "access-control-allow-methods": "GET, OPTIONS",
      },
      json: url.pathname.endsWith("/tools")
        ? {
            schemaVersion: 2,
            identity,
            revision: 1,
            activeThreadIds: [],
            toolCatalogDigest: digest,
            tools: [
              {
                name: "fixture_tool",
                semanticFingerprint,
                title: null,
                description: "fixture",
                inputSchema: { type: "object", properties: {} },
                outputSchema: null,
                annotations: null,
                execution: null,
                icons: null,
                _meta: null,
              },
            ],
          }
        : {
            schemaVersion: 2,
            identity,
            revision: 1,
            tools: [
              {
                nativeToolName: "fixture_tool",
                semanticFingerprint,
                permission: "ask",
              },
            ],
          },
    });
  });
  await page.goto("/");
  await expect(page.getByRole("textbox", { name: "消息输入框" })).toBeVisible();
  await page.waitForFunction(() =>
    Boolean((window as unknown as { __pluginE2E?: unknown }).__pluginE2E),
  );
  await page.evaluate(() => {
    const win = window as unknown as {
      __pluginE2E: { patch: (id: string, value: object) => void };
    };
    win.__pluginE2E.patch("rhino", {
      enabled: true,
      installationState: "installed",
    });
    win.__pluginE2E.patch("dlubal-rfem", {
      enabled: true,
      installationState: "installed",
    });
    window.dispatchEvent(new Event("package-skills-changed"));
  });

  const input = page.getByRole("textbox", { name: "消息输入框" });
  await input.fill("person@example.com");
  await expect(page.getByRole("listbox", { name: "插件" })).toHaveCount(0);
  await input.fill("@");
  await page
    .getByRole("listbox", { name: "插件" })
    .getByRole("option")
    .filter({ hasText: "Rhino" })
    .click();
  await input.pressSequentially("@");
  await page
    .getByRole("listbox", { name: "插件" })
    .getByRole("option")
    .filter({ hasText: "Dlubal RFEM" })
    .click();
  await input.pressSequentially("/");
  await page
    .getByRole("listbox", { name: "技能" })
    .getByRole("option")
    .filter({ has: page.getByText("示例技能", { exact: true }) })
    .click();
  await input.pressSequentially("/");
  await page
    .getByRole("listbox", { name: "技能" })
    .getByRole("option")
    .filter({ has: page.getByText("Fixture 1", { exact: true }) })
    .click();
  await expect(input.locator('[data-directive-type="plugin"]')).toHaveCount(2);
  await expect(input.locator('[data-directive-type="skill"]')).toHaveCount(2);
  await input.press("Backspace");
  await expect(input.locator('[data-directive-type="skill"]')).toHaveCount(1);
  await input.press("Control+z");
  await expect(input.locator('[data-directive-type="skill"]')).toHaveCount(2);
  await page.getByRole("combobox", { name: "选择项目", exact: true }).click();
  await page
    .getByRole("option")
    .filter({ has: page.getByText("浏览器项目", { exact: true }) })
    .click();
  await page.getByRole("button", { name: "发送消息", exact: true }).click();
  await expect.poll(() => submissions.length).toBe(1);
  const wire = JSON.stringify(submissions[0]);
  for (const reference of [
    ":plugin[Rhino]{name=rhino}",
    ":plugin[Dlubal RFEM]{name=dlubal-rfem}",
    ...skills.map(({ id, name }) => `:skill[${name}]{name=${id}}`),
  ])
    expect(wire).toContain(reference);
  const user = page.locator('[data-slot="aui_user-message-root"]');
  await expect(user).toContainText("Fixture 1");
  await expect(page.getByRole("button", { name: "停止生成" })).toHaveCount(0);
  await user.hover();
  await user.getByRole("button", { name: "Edit", exact: true }).click();
  const edit = page.getByRole("textbox", { name: "编辑消息" });
  await expect(edit.locator('[data-directive-type="plugin"]')).toHaveCount(2);
  await expect(edit.locator('[data-directive-type="skill"]')).toHaveCount(2);
  await edit.press("Control+End");
  await edit.pressSequentially("@");
  await expect(page.getByRole("listbox", { name: "插件" })).toBeVisible();
  await edit.press("Escape");
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
});
