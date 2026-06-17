import { execFile } from "node:child_process";
import path from "node:path";
import { promisify } from "node:util";

import { expect, test } from "@playwright/test";

const agentServerUrl = process.env.AGENT_SERVER_URL ?? "http://127.0.0.1:2024";
const runAgentSmoke = process.env.OPENDESIGN_AGENT_E2E === "1";
const execFileAsync = promisify(execFile);
const pythonExecutable = process.platform === "win32"
  ? path.join(process.cwd(), "backend", ".venv", "Scripts", "python.exe")
  : path.join(process.cwd(), "backend", ".venv", "bin", "python");

const streamSmokeClient = `
from langgraph_sdk import get_client
import asyncio

async def main():
    client = get_client(url=${JSON.stringify(agentServerUrl)})
    thread = await client.threads.create(metadata={"user_id": "smoke-user"})
    stream = client.runs.stream(
        thread["thread_id"],
        "agent",
        input={"messages": [{"role": "user", "content": "reply smoke ok only"}]},
        stream_mode=["messages", "values"],
        context={
            "user_id": "smoke-user",
            "project_id": "smoke-project",
            "model": "openai:gpt-5.4-mini",
            "web_search_enabled": False,
            "dlubal_knowledge_enabled": False,
            "enabled_mcp_servers": [],
            "enabled_tool_groups": [],
        },
    )
    seen = set()
    async for event in stream:
        if event.event == "error":
            print("event-stream-error:" + str(event.data))
            return
        if event.event == "values":
            seen.add("values")
        if event.event.startswith("messages"):
            seen.add("messages")
        if {"messages", "values"}.issubset(seen):
            break
    print("event-stream-ok" if {"messages", "values"}.issubset(seen) else "event-stream-missing:" + ",".join(sorted(seen)))

asyncio.run(main())
`;

test.describe("assistant-ui chat shell", () => {
  test("renders the base chat layout without the legacy Agent State panel", async ({ page }) => {
    await page.goto("/");

    await expect(page.getByLabel("OpenDesign chat")).toBeVisible();
    await expect(page.getByLabel("会话侧边栏")).toBeVisible();
    await expect(page.getByText("今天我能帮你什么？")).toBeVisible();
    await expect(page.getByLabel("Agent State")).toHaveCount(0);
    await expect(page.getByLabel("配置 MCP")).toBeVisible();
    await expect(page.getByLabel("消息输入区")).toBeVisible();
  });
});

test.describe("Agent Server stream smoke", () => {
  test.skip(!runAgentSmoke, "Set OPENDESIGN_AGENT_E2E=1 with npm run agent:dev already running.");

  test("streams a Deep Agents run through the LangGraph API", async () => {
    const { stderr, stdout } = await execFileAsync(
      pythonExecutable,
      ["-c", streamSmokeClient],
      {
        cwd: process.cwd(),
        env: {
          ...process.env,
          PYTHONUTF8: "1",
          PYTHONIOENCODING: "utf-8",
        },
        timeout: 60_000,
        windowsHide: true,
      },
    );

    expect(stderr).not.toContain("Traceback");
    expect(stdout.trim()).toBe("event-stream-ok");
  });
});
