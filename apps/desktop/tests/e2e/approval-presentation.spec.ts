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
  await page.getByRole("button", { name: "稍后处理" }).click();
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

// Transport safety through the real official Runtime and typed client; this does
// not claim successful server-side settlement (the standard fixture lacks that route).
test("unknown end transport retains approval and never replays or responds", async ({
  page,
}) => {
  const ends: Record<string, unknown>[] = [];
  let responds = 0;
  page.on("request", (request) => {
    if (
      request.method() === "POST" &&
      request.url().endsWith("/commands") &&
      request.postDataJSON().method === "input.respond"
    )
      responds++;
  });
  await page.route("**/plugin-runtime/threads/*/end", async (route) => {
    if (route.request().method() !== "POST") {
      await route.continue();
      return;
    }
    ends.push(route.request().postDataJSON());
    await route.abort("failed");
  });
  await start(page, "phase6 end transport");
  await page.getByRole("button", { name: "结束任务", exact: true }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "任务结束结果待核实" }),
  ).toBeVisible();
  expect(ends).toEqual([
    {
      threadId: expect.any(String),
      checkpointId: expect.any(String),
      interruptIds: [expect.any(String)],
      requestId: expect.any(String),
    },
  ]);
  expect(String(ends[0]!.checkpointId)).not.toHaveLength(0);
  await expect(
    page.getByRole("button", { name: "结束任务", exact: true }),
  ).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "拒绝", exact: true }),
  ).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "允许一次", exact: true }),
  ).toBeDisabled();
  await expect(page.getByRole("textbox", { name: "消息输入框" })).toHaveCount(
    0,
  );
  expect(ends).toHaveLength(1);
  expect(responds).toBe(0);
});

test("production end hydrates the official Runtime and admits the next same-Thread message", async ({
  page,
  request,
}) => {
  test.skip(
    process.env.TASK_END_E2E_FIXTURE !== "1",
    "Dedicated production-end fixture",
  );
  test.setTimeout(120_000);
  const url = "http://127.0.0.1:8123";
  const hostHeaders = { authorization: "Bearer task-end-test-runtime-token" };
  const uiHeaders = { authorization: "Bearer e2e-development-access-token" };
  const hostGeneration = crypto.randomUUID();
  const snapshot = await request.put(`${url}/plugin-runtime/host-snapshot`, {
    headers: hostHeaders,
    data: {
      schemaVersion: 2,
      hostGeneration,
      revision: 1,
      leaseTtlSeconds: 30,
      connectors: [],
      installations: [],
      executionObservations: [],
    },
  });
  expect(snapshot.status()).toBe(200);
  const renewalStatuses: number[] = [];
  let renewal = Promise.resolve();
  // Test-owned Host traffic uses the existing renewal API, not a task scheduler.
  const timer = setInterval(() => {
    renewal = renewal.then(async () => {
      const result = await request.post(`${url}/plugin-runtime/renew`, {
        headers: hostHeaders,
        data: { schemaVersion: 1, hostGeneration, revision: 1 },
      });
      renewalStatuses.push(result.status());
    });
  }, 10_000);
  const ends: Record<string, unknown>[] = [];
  let hydratedReads = 0;
  let responds = 0;
  page.on("request", (event) => {
    if (event.method() !== "POST") return;
    if (/\/plugin-runtime\/threads\/[^/]+\/end$/u.test(event.url()))
      ends.push(event.postDataJSON());
    if (
      event.url().endsWith("/commands") &&
      event.postDataJSON().method === "input.respond"
    )
      responds++;
  });
  page.on("response", (event) => {
    if (
      ends.length &&
      event.request().method() === "GET" &&
      event.url() === `${url}/threads/${String(ends[0]!.threadId)}/state` &&
      event.status() === 200
    )
      hydratedReads++;
  });
  try {
    await start(page, "normal");
    await expect(
      page.getByRole("region", { name: "待确认的操作" }),
    ).toBeVisible();
    const endedResponse = page.waitForResponse(
      (response) =>
        response.request().method() === "POST" &&
        /\/plugin-runtime\/threads\/[^/]+\/end$/u.test(response.url()),
    );
    await page.getByRole("button", { name: "结束任务", exact: true }).click();
    const result = await endedResponse;
    expect(result.status()).toBe(200);
    const firstStatus = (await result.json()).status;
    expect(["ending", "ended"]).toContain(firstStatus);
    if (firstStatus === "ending") {
      const continuation = page.waitForResponse(
        (response) =>
          response.request().method() === "POST" &&
          /\/plugin-runtime\/threads\/[^/]+\/end$/u.test(response.url()),
      );
      const threadId = String(ends[0]!.threadId);
      await expect
        .poll(async () => {
          const pending = await request.get(
            `${url}/threads/${threadId}/runs?status=pending&limit=1`,
            { headers: uiHeaders },
          );
          const running = await request.get(
            `${url}/threads/${threadId}/runs?status=running&limit=1`,
            { headers: uiHeaders },
          );
          expect(pending.ok() && running.ok()).toBe(true);
          return (await pending.json()).length + (await running.json()).length;
        })
        .toBe(0);
      await page
        .getByRole("button", { name: "继续结束任务", exact: true })
        .click();
      const continued = await continuation;
      expect(continued.status()).toBe(200);
      expect((await continued.json()).status).toBe("ended");
      expect(ends).toHaveLength(2);
      expect(ends[1]).toEqual(ends[0]);
    }
    await expect(
      page.getByRole("region", { name: "待确认的操作" }),
    ).toHaveCount(0);
    await expect(
      page.getByRole("textbox", { name: "消息输入框" }),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "添加附件", exact: true }),
    ).toBeEnabled();
    await expect.poll(() => hydratedReads).toBeGreaterThan(0);
    const threadId = String(ends[0]!.threadId);
    const state = await request.get(`${url}/threads/${threadId}/state`, {
      headers: uiHeaders,
    });
    expect(state.status()).toBe(200);
    const values = await state.json();
    expect(values.next).toEqual([]);
    expect(values.tasks).toEqual([]);
    expect(
      values.values.messages.filter(
        (message: { type: string }) => message.type === "tool",
      ),
    ).toHaveLength(2);
    const nextMessage = page.waitForResponse(
      (response) =>
        response.request().method() === "POST" &&
        response.url() === `${url}/threads/${threadId}/commands` &&
        response.request().postDataJSON().method === "run.start",
    );
    await page.getByRole("textbox", { name: "消息输入框" }).fill("normal");
    await page.getByRole("button", { name: "发送消息" }).click();
    const acceptedNextMessage = await nextMessage;
    expect(acceptedNextMessage.ok()).toBe(true);
    const acceptedNextBody = await acceptedNextMessage.json();
    try {
      // Admission is not checkpoint completion. Require the new Run's own
      // authoritative interrupt before testing the UI's presentation deadline.
      await expect
        .poll(
          async () => {
            const response = await request.get(
              `${url}/threads/${threadId}/state`,
              { headers: uiHeaders },
            );
            expect(response.ok()).toBe(true);
            const state = await response.json();
            return (
              state.metadata?.run_id === acceptedNextBody.result?.run_id &&
              state.checkpoint?.checkpoint_id !==
                values.checkpoint?.checkpoint_id &&
              state.tasks?.some(
                (task: { interrupts?: unknown[] }) =>
                  (task.interrupts?.length ?? 0) > 0,
              )
            );
          },
          { timeout: 20_000 },
        )
        .toBe(true);
      await expect(
        page.getByRole("region", { name: "待确认的操作" }),
      ).toBeVisible();
    } catch (error) {
      const runId = acceptedNextBody.result?.run_id;
      const runResponse = runId
        ? await request.get(
            `${url}/threads/${threadId}/runs/${String(runId)}`,
            {
              headers: uiHeaders,
            },
          )
        : undefined;
      const run = runResponse?.ok() ? await runResponse.json() : undefined;
      const stateResponse = await request.get(
        `${url}/threads/${threadId}/state`,
        { headers: uiHeaders },
      );
      const state = stateResponse.ok() ? await stateResponse.json() : undefined;
      await test.info().attach("next-run-approval-diagnostic", {
        contentType: "application/json",
        body: Buffer.from(
          JSON.stringify({
            runId,
            runHttpStatus: runResponse?.status(),
            runStatus: run?.status,
            runError: run?.error,
            stateHttpStatus: stateResponse.status(),
            checkpoint: state?.checkpoint,
            next: state?.next,
            taskCount: state?.tasks?.length,
            messageCount: state?.values?.messages?.length,
          }),
        ),
      });
      throw error;
    }
    expect(ends).toHaveLength(firstStatus === "ending" ? 2 : 1);
    expect(responds).toBe(0);
  } finally {
    clearInterval(timer);
    await renewal;
    expect(renewalStatuses.every((status) => status === 200)).toBe(true);
  }
});
