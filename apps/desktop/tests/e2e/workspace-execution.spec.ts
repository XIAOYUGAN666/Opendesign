import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

const AGENT_URL = "http://127.0.0.1:8123";
const WORKSPACE_ID = "11111111-1111-4111-8111-111111111111";
const UI_TOKEN = "browser-development-access-token";

type FixtureReason =
  | "WORKSPACE_BUSY"
  | "WORKSPACE_SYNC_CONFLICT"
  | "WORKSPACE_APPLY_RECOVERY_REQUIRED"
  | null;

async function setFixtureReadiness(
  request: APIRequestContext,
  reason: FixtureReason,
): Promise<void> {
  const response = await request.post(
    `${AGENT_URL}/_fixture/workspace-runtime/workspaces/${WORKSPACE_ID}/state`,
    {
      headers: { Authorization: `Bearer ${UI_TOKEN}` },
      data: { reason },
    },
  );
  expect(response.status()).toBe(204);
}

async function refetchReadiness(page: Page): Promise<void> {
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
}

test.describe("workspace execution", () => {
  test("uses live readiness, binds one thread and refreshes recovery actions without reload", async ({
    page,
    request,
  }) => {
    await setFixtureReadiness(request, "WORKSPACE_BUSY");
    const threadCreates: Array<Record<string, unknown>> = [];
    page.on("request", (outgoing) => {
      if (
        outgoing.method() === "POST" &&
        new URL(outgoing.url()).pathname === "/threads"
      ) {
        const payload = outgoing.postDataJSON();
        if (payload && typeof payload === "object") {
          threadCreates.push(payload as Record<string, unknown>);
        }
      }
    });

    await page.goto("/");
    const picker = page.getByRole("combobox", { name: "选择项目" });
    await picker.click();
    await page
      .locator('[role="option"]')
      .filter({ has: page.getByText("浏览器项目", { exact: true }) })
      .click();

    const composer = page.getByRole("textbox", { name: "消息输入框" });
    const send = page.getByRole("button", { name: "发送消息" });
    await composer.fill("验证项目执行链路");
    await expect(send).toBeDisabled();
    await expect(send).toHaveAccessibleDescription("项目正在使用。");

    await setFixtureReadiness(request, null);
    await refetchReadiness(page);
    await expect(send).toBeEnabled();
    await send.click();

    await expect(
      page
        .getByRole("region", { name: "对话区域" })
        .locator('[data-slot="aui_user-message-root"]')
        .getByText("验证项目执行链路", {
          exact: true,
        }),
    ).toBeVisible();
    await expect(page.getByTestId("workspace-preflight-bar")).toHaveCount(0);
    await expect(
      page.getByText(
        "OpenDesign deterministic streamed answer for chat verification.",
      ),
    ).toBeVisible();
    await expect.poll(() => threadCreates.length).toBe(1);
    expect(threadCreates[0]).toMatchObject({
      metadata: {
        graph_id: "agent",
        workspace_id: WORKSPACE_ID,
        workspace_binding_version: 1,
      },
    });

    await setFixtureReadiness(request, "WORKSPACE_SYNC_CONFLICT");
    await refetchReadiness(page);
    const conflict = page.getByRole("button", { name: "查看更改" });
    await expect(conflict).toBeVisible();
    await conflict.click();
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "导出", exact: true }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toMatch(
      /^workspace-changeset-[0-9a-f-]+\.zip$/u,
    );

    await page.getByRole("button", { name: "放弃", exact: true }).click();
    await expect(conflict).toHaveCount(0);
    await expect(page.getByTestId("workspace-preflight-bar")).toHaveCount(0);

    await setFixtureReadiness(request, "WORKSPACE_APPLY_RECOVERY_REQUIRED");
    await refetchReadiness(page);
    const recover = page.getByRole("button", { name: "恢复项目" });
    await expect(recover).toBeVisible();
    await recover.click();
    await expect(recover).toHaveCount(0);
    await expect(page.getByTestId("workspace-preflight-bar")).toHaveCount(0);

    await setFixtureReadiness(request, null);
  });
});
