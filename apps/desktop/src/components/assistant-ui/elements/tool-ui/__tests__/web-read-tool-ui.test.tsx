import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AuiConfig,
  Tools,
  defineToolkit,
  AssistantRuntimeProvider,
  MessagePrimitive,
  ThreadPrimitive,
  useExternalStoreRuntime,
  fromThreadMessageLike,
} from "@assistant-ui/react";
import { WebReadToolUI } from "@/components/assistant-ui/elements/tool-ui/web-read-tool-ui";
import { MarkdownText } from "@/components/assistant-ui/elements/markdown-text";
import type { WebReadArtifactV1 } from "@/lib/agent-server/generated/web-tool-artifact";

const config = AuiConfig({
  tools: Tools({
    toolkit: defineToolkit({
      web_search: { type: "backend", render: WebReadToolUI },
      web_fetch: { type: "backend", render: WebReadToolUI },
    }),
  }),
});
const fetchedAt = "2026-11-07T03:00:00Z";
const search: WebReadArtifactV1 = {
  kind: "web-read",
  version: 1,
  result: {
    operation: "search",
    query: "LangGraph 文档",
    fetched_at: fetchedAt,
    results: [
      {
        title: "LangChain 文档",
        url: "https://docs.langchain.com/",
        snippet: "真实摘要",
        date: null,
        summary: "Long summary",
        content: "",
        rerank_score: 2.4,
        authority: 3,
        site_name: null,
        site_icon: null,
      },
    ],
  },
};
const raw =
  "开头  保留空格\n\n```python\n  print('你好')\n\n```\n[官方链接](https://docs.langchain.com/)\n";
const fetchArtifact: WebReadArtifactV1 = {
  kind: "web-read",
  version: 1,
  result: {
    operation: "fetch",
    url: "https://docs.langchain.com/",
    title: "正文",
    content: raw,
    fetched_at: fetchedAt,
    content_sha256: "a".repeat(64),
    total_chars: 1000,
    start_char: 20,
    end_char: 20 + Array.from(raw).length,
    next_start_char: 20 + Array.from(raw).length,
  },
};
function Message() {
  return (
    <MessagePrimitive.Root>
      <MessagePrimitive.Parts components={{ Text: MarkdownText }} />
    </MessagePrimitive.Root>
  );
}
function Scope({
  artifact,
  isError = false,
  incomplete = false,
  result = "模型可见摘要",
  precedingSearch,
  answer,
}: {
  artifact?: unknown;
  isError?: boolean;
  incomplete?: boolean;
  result?: string;
  precedingSearch?: WebReadArtifactV1;
  answer?: string;
}) {
  const message = fromThreadMessageLike(
    {
      role: "assistant",
      content: [
        ...(precedingSearch
          ? [
              {
                type: "tool-call" as const,
                toolName: "web_search",
                toolCallId: "search-call",
                args: {},
                argsText: "{}",
                result: "搜索完成",
                artifact: precedingSearch,
              },
            ]
          : []),
        {
          type: "tool-call",
          toolName: artifact === search ? "web_search" : "web_fetch",
          toolCallId: "web-call",
          args: {},
          argsText: "{}",
          result: incomplete ? undefined : result,
          artifact,
          isError,
          ...(incomplete
            ? {
                status: {
                  type: "incomplete" as const,
                  reason: "error" as const,
                  error: "明确失败",
                },
              }
            : {}),
        },
        ...(answer ? [{ type: "text" as const, text: answer }] : []),
      ],
    },
    "message",
    incomplete
      ? { type: "incomplete", reason: "error", error: "明确失败" }
      : { type: "complete", reason: "stop" },
  );
  const messages = [message];
  const runtime = useExternalStoreRuntime({
    messages,
    isRunning: false,
    onNew: async () => {},
  });
  return (
    <AssistantRuntimeProvider runtime={runtime} config={config}>
      <ThreadPrimitive.Messages components={{ Message }} />
    </AssistantRuntimeProvider>
  );
}

it("uses the matching page title and falls back to site plus path or URL", async () => {
  const evidence: WebReadArtifactV1 = {
    ...search,
    result: {
      operation: "search",
      query: "文档",
      fetched_at: fetchedAt,
      results: [
        {
          title: "",
          site_name: "LangChain Docs",
          url: "https://docs.langchain.com/agents",
          snippet: "短摘要",
          summary: "Long summary",
          content: "",
          date: null,
          rerank_score: 2.4,
          authority: 3,
          site_icon: null,
        },
      ],
    },
  };
  render(
    <Scope
      artifact={fetchArtifact}
      precedingSearch={evidence}
      answer="[模型写的链接](https://docs.langchain.com/) [无标题](https://docs.langchain.com/agents#tools) [无来源信息](https://example.org/reference)"
    />,
  );
  expect(await screen.findByRole("link", { name: "正文" })).toBeVisible();
  expect(
    screen.getByRole("link", { name: "LangChain Docs · /agents" }),
  ).toHaveAttribute("href", "https://docs.langchain.com/agents#tools");
  expect(
    screen.getByRole("link", { name: "https://example.org/reference" }),
  ).toBeVisible();
});
async function open() {
  await userEvent.setup().click(screen.getByRole("button", { name: /网页/ }));
}
it("test_search_sources_have_real_safe_links", async () => {
  render(<Scope artifact={search} />);
  await open();
  expect(screen.getByRole("link", { name: "LangChain 文档" })).toHaveAttribute(
    "href",
    "https://docs.langchain.com/",
  );
  expect(screen.getByText("https://docs.langchain.com/")).toBeVisible();
  expect(screen.getByRole("button", { name: "复制网址" })).toBeInTheDocument();
  expect(screen.queryByText("真实摘要")).not.toBeInTheDocument();
});
it("renders Markdown and copies the whole returned excerpt", async () => {
  const user = userEvent.setup();
  const writeText = jest.spyOn(navigator.clipboard, "writeText");
  const { container } = render(<Scope artifact={fetchArtifact} />);
  await user.click(screen.getByRole("button", { name: /网页/ }));
  expect(screen.getByText("Markdown")).toBeVisible();
  expect(screen.getByText(/字符 21–.* \/ 1000/)).toBeVisible();
  expect(screen.getByRole("link", { name: "官方链接" })).toHaveAttribute(
    "href",
    "https://docs.langchain.com/",
  );
  await user.click(screen.getByRole("button", { name: "复制正文" }));
  expect(writeText).toHaveBeenCalledWith(raw);
  expect(container.querySelector("code")?.textContent).toContain(
    "  print('你好')\n",
  );
});
it.each([{ isError: true }, { incomplete: true }])(
  "test_errors_and_untrusted_markdown_are_not_success %j",
  (state) => {
    render(
      <Scope artifact={search} result="web_response_too_large" {...state} />,
    );
    expect(screen.getByText("失败")).toBeVisible();
    expect(
      screen.getByText(state.isError ? "web_response_too_large" : "明确失败"),
    ).toBeVisible();
    expect(screen.queryByText("真实摘要")).not.toBeInTheDocument();
    expect(screen.queryByText("没有找到匹配结果")).not.toBeInTheDocument();
  },
);
it("renders only the source favicon and blocks remote assets in untrusted Markdown", async () => {
  const content =
    '<script>alert(1)</script>\n<img src="https://evil.example/html.png">\n\n![外部图](https://evil.example/image.png)\n[坏链接](javascript:alert(1))\n[凭据](https://user:pass@evil.example/)\n[本地](file:///C:/secret)\n[好链接](https://docs.langchain.com/)';
  const { container } = render(
    <Scope
      artifact={{
        ...fetchArtifact,
        result: { ...fetchArtifact.result, content },
      }}
    />,
  );
  await open();
  expect(
    container.querySelector(
      "script, img:not([data-slot='source-icon']), iframe, video, audio, source, object, embed",
    ),
  ).toBeNull();
  expect(
    screen.getAllByRole("link").map((link) => link.getAttribute("href")),
  ).toEqual(["https://docs.langchain.com/", "https://docs.langchain.com/"]);
  expect(screen.getByText("坏链接")).toBeVisible();
  const icon = screen.getByRole("link", { name: "正文" }).querySelector("img");
  expect(icon).toHaveAttribute(
    "src",
    "https://icons.duckduckgo.com/ip3/docs.langchain.com.ico",
  );
  fireEvent.error(icon!);
  expect(
    screen
      .getByRole("link", { name: "正文" })
      .querySelector('[data-slot="source-icon-fallback"] svg'),
  ).toBeInTheDocument();
});
it("distinguishes empty search, EOF, and invalid/legacy evidence", async () => {
  const view = render(
    <Scope
      artifact={{ ...search, result: { ...search.result, results: [] } }}
    />,
  );
  await open();
  expect(screen.getByText("没有找到匹配结果")).toBeVisible();
  view.unmount();
  const eof = render(
    <Scope
      artifact={{
        ...fetchArtifact,
        result: {
          ...fetchArtifact.result,
          content: "",
          start_char: 1000,
          end_char: 1000,
          next_start_char: null,
        },
      }}
    />,
  );
  await open();
  expect(screen.getByText("已到正文末尾")).toBeVisible();
  expect(screen.queryByText(/已读完整页面/)).not.toBeInTheDocument();
  eof.unmount();
  render(
    <Scope
      artifact={{ results: [{ title: "旧来源", url: "https://old.example/" }] }}
    />,
  );
  await open();
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
  expect(screen.getByText(/无法验证网页证据/)).toBeVisible();
});
it("does not make unsafe source URLs clickable", async () => {
  render(
    <Scope
      artifact={{
        ...search,
        result: {
          ...search.result,
          results: [
            {
              title: "危险来源",
              url: "javascript:alert(1)",
              snippet: "原始摘要",
              date: null,
              summary: "Long summary",
              content: "",
              rerank_score: 2.4,
              authority: 3,
              site_name: null,
              site_icon: null,
            },
          ],
        },
      }}
    />,
  );
  await open();
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
  expect(screen.getByText("危险来源")).toBeVisible();
});

it.each([
  ["https://example.com/catalog.json", '{"name":"catalog"}', "JSON"],
  ["https://example.com/robots.txt", "User-agent: *", "纯文本"],
  ["https://example.com/docs", '{"docsConfig":{"theme":"mint"}}', undefined],
] as const)(
  "classifies returned content from %s",
  async (url, content, format) => {
    render(
      <Scope
        artifact={{
          ...fetchArtifact,
          result: {
            ...fetchArtifact.result,
            url,
            content,
            start_char: 0,
            end_char: content.length,
            total_chars: content.length,
            next_start_char: null,
          },
        }}
      />,
    );
    await open();
    if (format) {
      expect(screen.getByText(format)).toBeVisible();
      expect(screen.getByRole("region", { name: "网页正文" })).toBeVisible();
    } else {
      expect(screen.getByText(/未提取到可读正文/)).toBeVisible();
      expect(
        screen.queryByRole("button", { name: "复制正文" }),
      ).not.toBeInTheDocument();
    }
  },
);
