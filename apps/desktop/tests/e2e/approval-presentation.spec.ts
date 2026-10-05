import { expect, test, type Page } from "@playwright/test";

async function start(page: Page, prompt: string) {
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page
    .locator('[role="option"]')
    .filter({ has: page.getByText("浏览器项目", { exact: true }) })
    .click();
  await page.getByRole("textbox", { name: "消息输入框" }).fill(prompt);
  await page.getByRole("button", { name: "发送消息" }).click();
}

for (const [label, option] of [
  ["拒绝", "deny"],
  ["允许一次", "once"],
  ["在本对话中允许：仅相同操作", "thread"],
]) {
  test(`current approval replaces composer and submits ${option} once`, async ({
    page,
  }) => {
    const responses: unknown[] = [];
    page.on("request", (request) => {
      if (request.method() !== "POST" || !request.url().endsWith("/commands"))
        return;
      const body = request.postDataJSON();
      if (body.method === "input.respond") responses.push(body.params);
    });
    await start(page, `phase6 单项 ${option}`);
    await expect(
      page.getByRole("region", { name: "待确认的操作" }),
    ).toBeVisible();
    await expect(page.getByRole("textbox", { name: "消息输入框" })).toHaveCount(
      0,
    );
    await expect(page.getByRole("button", { name: "发送消息" })).toHaveCount(0);
    await expect(
      page
        .locator(".aui-user-message-content")
        .getByText(`phase6 单项 ${option}`, { exact: true }),
    ).toBeVisible();
    await expect(page.getByRole("group", { name: "应用权限设置" })).toHaveCount(
      0,
    );
    await expect(page.getByRole("combobox")).toHaveCount(0);
    await page.getByRole("button", { name: label!, exact: true }).click();
    await expect(
      page.getByRole("region", { name: "待确认的操作" }),
    ).toHaveCount(0);
    expect(responses).toEqual([
      {
        namespace: [],
        interrupt_id: expect.any(String),
        response: {
          decisions: [{ type: option === "deny" ? "reject" : "approve" }],
          ...(option === "thread" ? { grant_requests: ["fixture-1"] } : {}),
        },
      },
    ]);
    await expect(
      page.getByRole("textbox", { name: "消息输入框" }),
    ).toBeVisible();
  });
}

test("multi-action waits for ordered choices and posts a single response", async ({
  page,
}) => {
  await start(page, "phase6 多项 无范围");
  await expect(page.locator('[data-slot="approval-card"]')).toHaveCount(2);
  await expect(
    page.getByRole("button", { name: /在本对话中允许/ }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "拒绝", exact: true }).first().click();
  await expect(page.getByRole("button", { name: "提交审批决定" })).toHaveCount(
    0,
  );
  await page
    .getByRole("button", { name: "允许一次", exact: true })
    .last()
    .click();
  const request = page.waitForRequest(
    (item) =>
      item.method() === "POST" &&
      item.url().endsWith("/commands") &&
      item.postDataJSON().method === "input.respond",
  );
  await page.getByRole("button", { name: "提交审批决定" }).click();
  expect((await request).postDataJSON().params.response.decisions).toEqual([
    { type: "reject" },
    { type: "approve" },
  ]);
});

test("switching away clears local choices and rehydrates only the selected Thread", async ({
  page,
}) => {
  await start(page, "phase6 switch 多项 无范围");
  const deny = page.getByRole("button", { name: "拒绝", exact: true });
  await deny.first().click();
  await expect(deny.first()).toHaveAttribute("aria-pressed", "true");
  const navigation = page.getByRole("navigation", { name: "主导航" });
  await navigation.getByRole("button", { name: "新对话", exact: true }).click();
  await expect(page.locator('[data-slot="approval-card"]')).toHaveCount(0);
  await expect(page.getByRole("textbox", { name: "消息输入框" })).toBeVisible();
  await navigation.getByRole("button", { name: /phase6 swit/u }).click();
  await expect(page.locator('[data-slot="approval-card"]')).toHaveCount(2);
  await expect(deny.first()).not.toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("textbox", { name: "消息输入框" })).toHaveCount(
    0,
  );
});

test("rapid keyboard activation submits one response", async ({ page }) => {
  let responses = 0;
  page.on("request", (request) => {
    if (
      request.method() === "POST" &&
      request.url().endsWith("/commands") &&
      request.postDataJSON().method === "input.respond"
    )
      responses++;
  });
  await start(page, "phase6 keyboard");
  const deny = page.getByRole("button", { name: "拒绝", exact: true });
  await deny.focus();
  await page.keyboard.press("Enter");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("textbox", { name: "消息输入框" })).toBeVisible();
  expect(responses).toBe(1);
});

test("unsupported interrupt hides every authorization and sending control", async ({
  page,
}) => {
  await start(page, "phase6 无效");
  await expect(
    page.getByText("当前审批信息不可用，请重新打开此对话。"),
  ).toBeVisible();
  await expect(page.getByRole("textbox", { name: "消息输入框" })).toHaveCount(
    0,
  );
  await expect(page.locator('[data-slot="approval-card"]')).toHaveCount(0);
});

test("reload hydrates pending approval without submitting another run", async ({
  page,
}) => {
  let starts = 0;
  page.on("request", (request) => {
    if (
      request.method() === "POST" &&
      request.url().endsWith("/commands") &&
      request.postDataJSON().method === "run.start"
    )
      starts++;
  });
  await start(page, "phase6 reload");
  await expect(
    page.getByRole("region", { name: "待确认的操作" }),
  ).toBeVisible();
  await page.reload();
  await page
    .getByRole("navigation", { name: "主导航" })
    .getByRole("button", { name: /phase6 reloa/u })
    .click();
  await expect(
    page.getByRole("region", { name: "待确认的操作" }),
  ).toBeVisible();
  expect(starts).toBe(1);
  await page.getByRole("button", { name: "拒绝", exact: true }).click();
  await expect(page.getByRole("textbox", { name: "消息输入框" })).toBeVisible();
});

test("failed response transport keeps a pending approval retryable", async ({
  page,
}) => {
  test.setTimeout(60000);
  let attempts = 0;
  let unavailable = true;
  await page.route("**/commands", async (route) => {
    if (route.request().postDataJSON().method === "input.respond") {
      attempts++;
      if (unavailable) {
        await route.abort("failed");
        return;
      }
    }
    await route.continue();
  });
  await start(page, "phase6 retry");
  await page.getByRole("button", { name: "拒绝", exact: true }).click();
  // The SDK retries transport failures internally before rejecting respond().
  await expect(
    page.getByRole("alert").filter({ hasText: "审批提交失败" }),
  ).toBeVisible({ timeout: 45000 });
  await expect(page.getByRole("textbox", { name: "消息输入框" })).toHaveCount(
    0,
  );
  const failedAttempts = attempts;
  unavailable = false;
  await page.getByRole("button", { name: "拒绝", exact: true }).click();
  await expect(page.getByRole("textbox", { name: "消息输入框" })).toBeVisible();
  expect(attempts).toBe(failedAttempts + 1);
});
