import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AuiConfig,
  Tools,
  AssistantRuntimeProvider,
  MessagePrimitive,
  ThreadPrimitive,
  ReadonlyThreadProvider,
  useExternalStoreRuntime,
  fromThreadMessageLike,
} from "@assistant-ui/react";
import { ThreadReadOnlyContext } from "@/components/assistant-ui/elements/thread-readonly";
import { ToolUIContextProvider } from "@/components/assistant-ui/elements/tool-ui/tool-ui-context";
import { createToolUIToolkit } from "@/components/assistant-ui/elements/tool-ui/toolkit";
import { ToolFallbackRouter } from "@/components/assistant-ui/elements/tool-ui/tool-fallback-router";
import { convertLangChainBaseMessage } from "@assistant-ui/react-langchain";
const Owner = () => <div>original owner</div>;
const config = AuiConfig({
  tools: Tools({
    toolkit: createToolUIToolkit({ TaskToolUI: Owner, TodoToolUI: Owner }),
  }),
});
function Message() {
  return (
    <MessagePrimitive.Root>
      <MessagePrimitive.Parts
        components={{ tools: { Fallback: ToolFallbackRouter } }}
      />
    </MessagePrimitive.Root>
  );
}
function Scope({
  child = false,
  pending = false,
  preview,
  failed = false,
  failureArtifact,
  webTool,
  fallbackResult,
}: {
  child?: boolean;
  pending?: boolean;
  preview?: string;
  failed?: boolean;
  failureArtifact?: unknown;
  webTool?: "web_search" | "web_fetch";
  fallbackResult?: string;
}) {
  const artifact = {
    kind: "web-read",
    version: 1,
    result:
      webTool === "web_search"
        ? {
            operation: "search",
            query: "typed evidence",
            results: [
              {
                title: "真实来源",
                url: "https://docs.langchain.com/",
                snippet: "检索摘要",
                date: null,
                summary: "Long summary",
                content: "",
                rerank_score: 2.4,
                authority: 3,
                site_name: null,
                site_icon: null,
              },
            ],
            fetched_at: "2026-11-07T03:00:00Z",
          }
        : {
            operation: "fetch",
            title: "真实来源",
            url: "https://docs.langchain.com/",
            content: "网页正文",
            fetched_at: "2026-11-07T03:00:00Z",
            content_sha256: "a".repeat(64),
            total_chars: 4,
            start_char: 0,
            end_char: 4,
            next_start_char: null,
          },
  };
  const converted = convertLangChainBaseMessage({
    _getType: () => "tool",
    name: webTool,
    tool_call_id: "c",
    content: "模型摘要不含来源",
    artifact,
    status: "success",
  });
  if (converted.role !== "tool")
    throw new Error("Expected official tool conversion");
  const messages = [
    fromThreadMessageLike(
      {
        id: "m",
        role: "assistant",
        content: [
          {
            type: "tool-call",
            toolName:
              webTool ??
              (fallbackResult ? "unregistered_backend_tool" : "execute"),
            toolCallId: "c",
            args: { command: "synthetic check" },
            argsText: '{"command":"synthetic check"}',
            result: pending ? undefined : (fallbackResult ?? "actual output"),
            ...(failed
              ? {
                  isError: true,
                  result: "PERMISSION_REVIEW_REQUIRED",
                  artifact: failureArtifact,
                }
              : {}),
            ...(webTool
              ? {
                  result: converted.result,
                  artifact: converted.artifact,
                  isError: converted.isError,
                }
              : {}),
          },
        ],
      },
      "m",
      pending ? { type: "running" } : { type: "complete", reason: "stop" },
    ),
  ];
  const runtime = useExternalStoreRuntime({
    messages,
    isRunning: false,
    onNew: async () => {},
  });
  const view = (
    <ToolUIContextProvider
      externallyOwnedApprovalIds={pending ? new Set(["c"]) : undefined}
      approvalPreviews={preview ? new Map([["c", preview]]) : undefined}
    >
      <ThreadPrimitive.Messages components={{ Message }} />
    </ToolUIContextProvider>
  );
  return (
    <AssistantRuntimeProvider runtime={runtime} config={config}>
      {child ? (
        <ThreadReadOnlyContext.Provider value={true}>
          <ReadonlyThreadProvider messages={messages}>
            {view}
          </ReadonlyThreadProvider>
        </ThreadReadOnlyContext.Provider>
      ) : (
        view
      )}
    </AssistantRuntimeProvider>
  );
}
it.each([false, true])(
  "displays unknown tools in the shared code view (child=%s)",
  async (child) => {
    const user = userEvent.setup();
    const write = jest.spyOn(navigator.clipboard, "writeText");
    render(<Scope child={child} fallbackResult={'{"outcome":"success"}'} />);
    await user.click(screen.getByRole("button", { name: /unregistered/i }));
    expect(screen.getByText("调用参数")).toBeVisible();
    expect(screen.getByText("返回结果")).toBeVisible();
    expect(screen.queryByText("Result:")).not.toBeInTheDocument();
    const [copyArgs, copyResult] = screen.getAllByRole("button", {
      name: "复制 JSON",
    });
    await user.click(copyArgs!);
    expect(write).toHaveBeenLastCalledWith(
      '{\n  "command": "synthetic check"\n}',
    );
    await user.click(copyResult!);
    expect(write).toHaveBeenLastCalledWith('{\n  "outcome": "success"\n}');
  },
);
it.each(["web_search", "web_fetch"] as const)(
  "renders %s artifact preserved by official LangChain conversion through the registered toolkit",
  async (webTool) => {
    render(<Scope webTool={webTool} />);
    await userEvent.setup().click(screen.getByRole("button", { name: /网页/ }));
    expect(screen.getByRole("link", { name: "真实来源" })).toHaveAttribute(
      "href",
      "https://docs.langchain.com/",
    );
    expect(screen.queryByText("模型摘要不含来源")).not.toBeInTheDocument();
  },
);
it("preserves standard ToolMessage failure and artifact in the official converter", () => {
  const artifact = { kind: "web-read", version: 1 };
  expect(
    convertLangChainBaseMessage({
      _getType: () => "tool",
      content: "web_response_too_large",
      artifact,
      tool_call_id: "c",
      status: "error",
    }),
  ).toMatchObject({
    role: "tool",
    result: "web_response_too_large",
    artifact,
    isError: true,
  });
});
it("resolves a backend renderer through the existing official provider without executing a tool", async () => {
  render(<Scope />);
  await userEvent.setup().click(screen.getByRole("button", { name: /已运行/ }));
  expect(screen.getByText("actual output")).toBeVisible();
  expect(screen.getByText("状态未确认")).toBeVisible();
  expect(
    document.querySelector('[data-slot="terminal-block"]'),
  ).toBeInTheDocument();
});
it("shows only the public command preview before execution", () => {
  render(<Scope pending preview="safe command preview" />);
  const card = screen.getByRole("region", { name: "等待授权执行的工具卡" });
  expect(within(card).getByText("safe command preview")).toBeVisible();
  expect(
    document.querySelector('[data-slot="terminal-block"]'),
  ).not.toBeInTheDocument();
  expect(screen.queryByText("actual output")).not.toBeInTheDocument();
});
it("shows failure reason without the normal command card", () => {
  render(<Scope failed />);
  expect(screen.getByText("PERMISSION_REVIEW_REQUIRED")).toBeVisible();
  expect(
    document.querySelector('[data-slot="terminal-block"]'),
  ).not.toBeInTheDocument();
});
it("shows multiline diagnostic text in the failed tool frame", () => {
  render(
    <Scope
      failed
      failureArtifact={{
        kind: "tool-error",
        version: 1,
        source: "command",
        outcome: "failed",
        details: ["Exit code: 7", "first <b>line</b>\nsecond line"],
      }}
    />,
  );
  const panel = document.querySelector('[data-slot="tool-fallback-error"]');
  expect(panel?.textContent).toContain(
    "Exit code: 7\nfirst <b>line</b>\nsecond line",
  );
  expect(panel?.querySelector("b")).toBeNull();
  expect(panel?.textContent).not.toContain("PERMISSION_REVIEW_REQUIRED");
});
it("inherits the toolkit inside the existing read-only child scope", async () => {
  render(<Scope child />);
  await userEvent.setup().click(screen.getByRole("button", { name: /已运行/ }));
  expect(
    document.querySelector('[data-slot="terminal-block"]'),
  ).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: /允许|拒绝/ }),
  ).not.toBeInTheDocument();
});
