import { expect, test, type Route } from "@playwright/test";
import type { components } from "@/features/plugins/generated/agent-contract";

type SteerRequest = components["schemas"]["SteerRequest"];

const cors = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET, POST, OPTIONS",
  "access-control-allow-headers": "authorization, content-type",
};

test("sends a supplement from the active root composer and retains edits made before its receipt", async ({
  page,
}) => {
  const sent: SteerRequest[] = [];
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  let inFlight: Route | undefined;
  await page.route("**/execution/steer", async (route) => {
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers: cors });
      return;
    }
    sent.push(route.request().postDataJSON() as SteerRequest);
    inFlight = route;
  });
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page
    .getByRole("option")
    .filter({ has: page.getByText("浏览器项目", { exact: true }) })
    .click();
  await page.locator('[data-slot="model-selector-trigger"]').click();
  await page.getByRole("option", { name: "GPT-6 Luna" }).click();
  await page.keyboard.press("Escape");
  const input = page.getByRole("textbox", { name: "消息输入框" });
  await input.fill("协作浏览器测试 验证流式最终回答");
  await page.getByRole("button", { name: "发送消息" }).click();
  const supplement = page.getByRole("button", { name: "补充指令" });
  const stop = page.getByRole("button", { name: "停止生成" });
  await expect(stop).toBeVisible();
  await expect(supplement).toHaveCount(0);
  const actionPosition = await stop.boundingBox();
  expect(actionPosition).not.toBeNull();
  await input.fill("按新方向继续");
  await expect(supplement).toBeEnabled();
  await expect(stop).toHaveCount(0);
  expect(await supplement.boundingBox()).toEqual(actionPosition);
  await input.press("Enter");
  await expect.poll(() => sent.length).toBe(1);
  await expect(supplement).toBeDisabled();
  await expect(stop).toHaveCount(0);
  await input.fill("保留这条草稿");
  const request = sent[0];
  const match = new URL(inFlight!.request().url()).pathname.match(
    /\/threads\/([^/]+)\/execution/,
  );
  await inFlight!.fulfill({
    status: 200,
    headers: cors,
    json: {
      threadId: match![1],
      logicalTurnId: request.expectedLogicalTurnId,
      messageId: request.messageId,
      status: "accepted",
    },
  });
  await expect(input).toHaveText("保留这条草稿");
  await expect(supplement).toBeEnabled();
  await input.fill("");
  await expect(stop).toBeVisible();
  await expect(supplement).toHaveCount(0);
  expect(sent).toHaveLength(1);
  expect(errors).toEqual([]);
});

test("keeps the root composer beside a delegated approval and removes a replaced interrupt", async ({
  page,
}) => {
  const child = "20000000-0000-4000-8000-000000000001";
  const run = "20000000-0000-4000-8000-000000000002";
  const logicalTurnId = "20000000-0000-4000-8000-000000000003";
  let replaced = false;
  const childTask = () => ({
    id: child,
    runId: run,
    logicalTurnId,
    agentPath: "/root/review",
    roleId: "fixture-reviewer",
    roleName: "复核员",
    sourceName: null,
    taskName: "复核",
    toolCallId: null,
    model: "openai:gpt-6-luna",
    reasoningEffort: "medium",
    status: replaced ? "running" : "waiting",
    startedAt: "2026-12-01T00:00:00Z",
    finishedAt: null,
    events: [],
    supersededInterruptIds: replaced ? ["old-interrupt"] : [],
  });
  await page.route(
    /\/threads\/[^/]+\/subagents(?:\/[^/]+)?$/,
    async (route) => {
      if (route.request().method() === "OPTIONS") {
        await route.fulfill({ status: 204, headers: cors });
        return;
      }
      const detail = route.request().url().endsWith(child);
      await route.fulfill({
        status: 200,
        headers: cors,
        json: detail
          ? {
              task: childTask(),
              messages: [],
              interrupts: replaced
                ? []
                : [
                    {
                      id: "old-interrupt",
                      payload: {
                        action_requests: [
                          {
                            name: "execute",
                            args: {
                              tool_call_id: "old-action",
                              action_hash: "a".repeat(64),
                              display: {
                                title: "待复核操作",
                                summary: "测试动作",
                                detail: null,
                              },
                              reason: "执行前需要确认",
                              allowed_options: ["deny", "once"],
                              grant_descriptor: null,
                            },
                          },
                        ],
                        review_configs: [
                          {
                            action_name: "execute",
                            allowed_decisions: ["approve", "reject"],
                          },
                        ],
                      },
                    },
                  ],
            }
          : { tasks: [childTask()], paused: false },
      });
    },
  );
  await page.route("**/execution/steer", async (route) => {
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers: cors });
      return;
    }
    replaced = true;
    const request = route.request().postDataJSON() as SteerRequest;
    const match = new URL(route.request().url()).pathname.match(
      /\/threads\/([^/]+)\/execution/,
    );
    await route.fulfill({
      status: 200,
      headers: cors,
      json: {
        threadId: match![1],
        logicalTurnId: request.expectedLogicalTurnId,
        messageId: request.messageId,
        status: "accepted",
      },
    });
  });
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page
    .getByRole("option")
    .filter({ has: page.getByText("浏览器项目", { exact: true }) })
    .click();
  const input = page.getByRole("textbox", { name: "消息输入框" });
  await input.fill("协作浏览器测试 审批");
  await page.getByRole("button", { name: "发送消息" }).click();
  const approval = page.getByRole("region", { name: "待确认的操作" });
  await expect(approval.getByText("待复核操作")).toBeVisible();
  await expect(input).toBeEditable();
  await input.fill("请先重新判断");
  await page.getByRole("button", { name: "补充指令" }).click();
  await expect(approval).toHaveCount(0);
});

test("pauses and continues the same task from the single composer action", async ({
  page,
}) => {
  let state: "running" | "pausing" | "paused" = "running";
  let logicalTurnId: string | undefined;
  let transportRunId: string | undefined;
  const changes: boolean[] = [];
  const supplements: SteerRequest[] = [];
  await page.route(
    /\/threads\/[^/]+\/execution\/[^/]+\/pause$/u,
    async (route) => {
      const [, threadId, turn] = new URL(route.request().url()).pathname.match(
        /\/threads\/([^/]+)\/execution\/([^/]+)\/pause$/u,
      )!;
      const method = route.request().method();
      if (method === "OPTIONS")
        return route.fulfill({ status: 204, headers: cors });
      if (method === "POST") {
        const request = route.request().postDataJSON() as {
          paused: boolean;
          transportRunId: string;
        };
        logicalTurnId ??= turn;
        transportRunId ??= request.transportRunId;
        expect(turn).toBe(logicalTurnId);
        expect(request.transportRunId).toBe(transportRunId);
        changes.push(request.paused);
        state = request.paused ? "pausing" : "running";
      } else if (state === "pausing") {
        state = "paused";
      }
      return route.fulfill({
        headers: cors,
        json: { threadId, logicalTurnId: turn, state },
      });
    },
  );
  await page.route("**/execution/steer", async (route) => {
    if (route.request().method() === "OPTIONS")
      return route.fulfill({ status: 204, headers: cors });
    const threadId = new URL(route.request().url()).pathname.split("/")[2];
    const request = route.request().postDataJSON() as SteerRequest;
    supplements.push(request);
    state = "running";
    return route.fulfill({
      headers: cors,
      json: {
        threadId,
        logicalTurnId,
        messageId: request.messageId,
        status: "accepted",
      },
    });
  });
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page.getByRole("option", { name: "浏览器项目", exact: true }).click();
  const input = page.getByRole("textbox", { name: "消息输入框" });
  await input.fill("协作浏览器测试 暂停 验证流式最终回答");
  await page.getByRole("button", { name: "发送消息" }).click();
  const pause = page.getByRole("button", { name: "暂停任务" });
  const resume = page.getByRole("button", { name: "继续任务" });
  const supplement = page.getByRole("button", { name: "补充指令" });
  await expect(pause).toBeEnabled();
  const position = await pause.boundingBox();
  await pause.click();
  await expect(resume).toBeEnabled();
  await expect(pause).toHaveCount(0);
  expect(await resume.boundingBox()).toEqual(position);
  await resume.click();
  await expect(pause).toBeEnabled();
  await pause.click();
  await expect(resume).toBeEnabled();
  await input.fill("继续原任务，优先复核");
  await expect(supplement).toBeEnabled();
  await expect(resume).toHaveCount(0);
  expect(await supplement.boundingBox()).toEqual(position);
  await supplement.click();
  await expect(pause).toBeEnabled();
  expect(changes).toEqual([true, false, true]);
  expect(supplements).toMatchObject([
    { expectedLogicalTurnId: logicalTurnId, text: "继续原任务，优先复核" },
  ]);
});

test("preserves the pending draft on a lost connection and uses the same message identity on retry", async ({
  page,
}) => {
  const sent: SteerRequest[] = [];
  await page.route("**/execution/steer", async (route) => {
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers: cors });
      return;
    }
    const request = route.request().postDataJSON() as SteerRequest;
    sent.push(request);
    if (sent.length === 1) {
      await route.abort("internetdisconnected");
      return;
    }
    const match = new URL(route.request().url()).pathname.match(
      /\/threads\/([^/]+)\/execution/,
    );
    await route.fulfill({
      status: 200,
      headers: cors,
      json: {
        threadId: match![1],
        logicalTurnId: request.expectedLogicalTurnId,
        messageId: request.messageId,
        status: "accepted",
      },
    });
  });
  await page.setViewportSize({ width: 980, height: 768 });
  await page.goto("/");
  await page
    .getByRole("combobox", { name: /^(选择项目|浏览器项目)$/u })
    .click();
  await page.getByRole("option", { name: "浏览器项目", exact: true }).click();
  const input = page.getByRole("textbox", { name: "消息输入框" });
  await input.fill("协作浏览器测试 网络");
  await page.getByRole("button", { name: "发送消息" }).click();
  const supplement = page.getByRole("button", { name: "补充指令" });
  await input.fill("恢复后继续");
  await expect(supplement).toBeEnabled();
  await supplement.click();
  await expect(page.getByText(/草稿已保留/u)).toBeVisible();
  await expect(input).toHaveText("恢复后继续");
  await supplement.click();
  await expect.poll(() => sent.length).toBe(2);
  expect(sent[1]).toEqual(sent[0]);
  await expect(input).toBeEmpty();
});
