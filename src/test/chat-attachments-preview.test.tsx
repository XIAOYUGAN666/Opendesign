import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { mockAdminFetch, streamMocks } from "./chat-harness";
import { ChatLayout } from "../features/chat/ChatLayout";

function attachment(overrides: Record<string, unknown> = {}) {
  return {
    attachment_id: "att_1",
    thread_id: "thread-a",
    message_id: "msg_1",
    original_name: "notes.pdf",
    display_name: "notes.pdf",
    kind: "pdf",
    mime_type: "application/pdf",
    size_bytes: 2048,
    status: "ready",
    thumbnail_url: null,
    page_count: 12,
    char_count: 240,
    error_message: null,
    ...overrides,
  };
}

describe("sent message attachment previews", () => {
  beforeEach(() => {
    mockAdminFetch();
  });

  it("renders human message additional_kwargs attachments and opens a detail dialog", async () => {
    streamMocks.stream.messages = [
      {
        id: "human-with-attachment",
        type: "human",
        content: "请阅读附件",
        additional_kwargs: { attachments: [attachment()] },
      },
    ] as never;

    render(<ChatLayout />);

    const attachments = await screen.findByLabelText("消息附件");
    const card = within(attachments).getByRole("button", { name: /notes\.pdf/ });
    expect(card).toHaveTextContent("pdf");
    expect(card).toHaveTextContent("ready");
    expect(card).toHaveTextContent("12 页");
    expect(card).toHaveTextContent("2 KB");

    fireEvent.click(card);

    expect(await screen.findByRole("dialog", { name: "notes.pdf" })).toBeInTheDocument();
  });

  it("does not render internal attachment path blocks in the user bubble", async () => {
    streamMocks.stream.messages = [
      {
        id: "human-with-attachment-path",
        type: "human",
        content: [
          { type: "text", text: "请阅读附件" },
          {
            type: "text",
            text: "Available user attachments:\n- /attachments/att_1",
            extras: { opendesign_internal: true },
          },
        ],
        additional_kwargs: { attachments: [attachment()] },
      },
    ] as never;

    render(<ChatLayout />);

    const bubble = await screen.findByTestId("user-message-bubble");
    expect(bubble).toHaveTextContent("请阅读附件");
    expect(bubble).not.toHaveTextContent("/attachments/att_1");
  });

  it("renders user-role messages with attachments", async () => {
    streamMocks.stream.messages = [
      {
        id: "user-with-attachment",
        type: "user",
        content: "请阅读附件",
        additional_kwargs: { attachments: [attachment({ display_name: "user-notes.pdf" })] },
      },
    ] as never;

    render(<ChatLayout />);

    const attachments = await screen.findByLabelText("消息附件");
    expect(within(attachments).getByRole("button", { name: /user-notes\.pdf/ })).toBeInTheDocument();
  });

  it("shows download and copy controls in the detail dialog", async () => {
    streamMocks.stream.messages = [
      {
        id: "human-with-attachment",
        type: "human",
        content: "请阅读附件",
        additional_kwargs: { attachments: [attachment()] },
      },
    ] as never;

    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: /打开附件 notes\.pdf/ }));
    const dialog = await screen.findByRole("dialog", { name: "notes.pdf" });

    expect(within(dialog).getByRole("link", { name: "下载" })).toHaveAttribute(
      "href",
      "http://127.0.0.1:2024/api/threads/thread-a/attachments/att_1/download",
    );
    expect(within(dialog).getByRole("button", { name: "复制提取文本" })).toBeEnabled();
  });

  it("copies extracted text from the content endpoint and announces success", async () => {
    const fetchMock = mockAdminFetch();
    const defaultFetch = fetchMock.getMockImplementation();
    fetchMock.mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (
        url === "http://127.0.0.1:2024/api/threads/thread-a/attachments/att_1/content" &&
        (init?.method ?? "GET") === "GET"
      ) {
        return {
          ok: true,
          status: 200,
          json: async () => ({ text: "extracted notes" }),
        } as Response;
      }
      if (!defaultFetch) {
        throw new Error(`Unexpected request: ${init?.method ?? "GET"} ${url}`);
      }
      return defaultFetch(input, init);
    });
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", {
      ...navigator,
      clipboard: { writeText },
    });
    streamMocks.stream.messages = [
      {
        id: "human-with-attachment",
        type: "human",
        content: "请阅读附件",
        additional_kwargs: { attachments: [attachment()] },
      },
    ] as never;

    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: /打开附件 notes\.pdf/ }));
    fireEvent.click(await screen.findByRole("button", { name: "复制提取文本" }));

    await waitFor(() => expect(writeText).toHaveBeenCalledWith("extracted notes"));
    expect(await screen.findByRole("status")).toHaveTextContent("已复制提取文本");
  });

  it("closes the dialog from Escape and the close button", async () => {
    streamMocks.stream.messages = [
      {
        id: "human-with-attachment",
        type: "human",
        content: "请阅读附件",
        additional_kwargs: { attachments: [attachment()] },
      },
    ] as never;

    render(<ChatLayout />);

    const card = await screen.findByRole("button", { name: /打开附件 notes\.pdf/ });
    fireEvent.click(card);
    expect(await screen.findByRole("dialog", { name: "notes.pdf" })).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "notes.pdf" })).not.toBeInTheDocument());
    expect(card).toHaveFocus();

    fireEvent.click(await screen.findByRole("button", { name: /打开附件 notes\.pdf/ }));
    fireEvent.click(await screen.findByRole("button", { name: "关闭" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "notes.pdf" })).not.toBeInTheDocument());
  });

  it("keeps Tab focus inside the detail dialog", async () => {
    streamMocks.stream.messages = [
      {
        id: "human-with-attachment",
        type: "human",
        content: "请阅读附件",
        additional_kwargs: { attachments: [attachment()] },
      },
    ] as never;

    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: /打开附件 notes\.pdf/ }));
    const closeButton = await screen.findByRole("button", { name: "关闭" });
    const copyButton = await screen.findByRole("button", { name: "复制提取文本" });

    expect(closeButton).toHaveFocus();
    copyButton.focus();
    fireEvent.keyDown(document, { key: "Tab" });
    expect(closeButton).toHaveFocus();
    fireEvent.keyDown(document, { key: "Tab", shiftKey: true });
    expect(copyButton).toHaveFocus();
  });

  it("disables extracted-text copy for image attachments", async () => {
    streamMocks.stream.messages = [
      {
        id: "human-with-image",
        type: "human",
        content: "请看图片",
        additional_kwargs: {
          attachments: [
            attachment({
              display_name: "photo.png",
              kind: "image",
              mime_type: "image/png",
              page_count: null,
              char_count: null,
            }),
          ],
        },
      },
    ] as never;

    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: /打开附件 photo\.png/ }));
    expect(await screen.findByRole("button", { name: "复制提取文本" })).toBeDisabled();
  });

  it("disables extracted-text copy when text is unavailable or attachment is not ready", async () => {
    streamMocks.stream.messages = [
      {
        id: "human-with-empty-text",
        type: "human",
        content: "请阅读附件",
        additional_kwargs: {
          attachments: [
            attachment({
              attachment_id: "att_empty",
              display_name: "empty.pdf",
              char_count: 0,
            }),
            attachment({
              attachment_id: "att_rejected",
              display_name: "rejected.md",
              kind: "text",
              status: "rejected",
              char_count: 100,
            }),
          ],
        },
      },
    ] as never;

    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: /打开附件 empty\.pdf/ }));
    expect(await screen.findByRole("button", { name: "复制提取文本" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "关闭" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "empty.pdf" })).not.toBeInTheDocument());

    fireEvent.click(await screen.findByRole("button", { name: /打开附件 rejected\.md/ }));
    expect(await screen.findByRole("button", { name: "复制提取文本" })).toBeDisabled();
    expect(screen.queryByRole("link", { name: "下载" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "下载" })).toBeDisabled();
  });

  it("disables download and copy controls for deleted attachments", async () => {
    streamMocks.stream.messages = [
      {
        id: "human-with-deleted-attachment",
        type: "human",
        content: "附件已经删除",
        additional_kwargs: {
          attachments: [
            attachment({
              attachment_id: "att_deleted",
              display_name: "deleted.pdf",
              status: "deleted",
              char_count: 100,
            }),
          ],
        },
      },
    ] as never;

    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: /打开附件 deleted\.pdf/ }));

    expect(screen.queryByRole("link", { name: "下载" })).not.toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "下载" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "复制提取文本" })).toBeDisabled();
  });

  it("filters invalid attachment records and never renders an empty thumbnail src", async () => {
    streamMocks.stream.messages = [
      {
        id: "human-with-invalid-attachments",
        type: "human",
        content: "请阅读附件",
        additional_kwargs: {
          attachments: [
            attachment({
              attachment_id: "   ",
              display_name: "missing-id.pdf",
            }),
            attachment({
              attachment_id: "att_blank_name",
              display_name: "   ",
            }),
            attachment({
              attachment_id: "att_image",
              display_name: "photo.png",
              kind: "image",
              mime_type: "image/png",
              thumbnail_url: "",
            }),
          ],
        },
      },
    ] as never;

    render(<ChatLayout />);

    expect(screen.queryByRole("button", { name: /missing-id\.pdf/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /att_blank_name/ })).not.toBeInTheDocument();

    const imageCard = await screen.findByRole("button", { name: /打开附件 photo\.png/ });
    const thumbnail = imageCard.querySelector<HTMLImageElement>(".message-attachment-thumbnail");
    expect(thumbnail?.getAttribute("src") ?? "").not.toBe("");
  });

  it("does not render attachments on assistant messages", async () => {
    streamMocks.stream.messages = [
      {
        id: "assistant-with-attachment",
        type: "ai",
        content: "我看过了",
        additional_kwargs: { attachments: [attachment()] },
      },
    ] as never;

    render(<ChatLayout />);

    await screen.findByText("我看过了");
    expect(screen.queryByLabelText("消息附件")).not.toBeInTheDocument();
  });

  it("does not build undefined attachment URLs when thread id is missing", async () => {
    streamMocks.stream.messages = [
      {
        id: "human-with-local-attachment",
        type: "human",
        content: "请阅读附件",
        attachments: [attachment({ thread_id: undefined, display_name: "local.txt", kind: "text", char_count: 120 })],
      },
    ] as never;

    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: /打开附件 local\.txt/ }));
    const dialog = await screen.findByRole("dialog", { name: "local.txt" });

    expect(within(dialog).queryByRole("link", { name: "下载" })).not.toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "下载" })).toBeDisabled();
    expect(within(dialog).getByRole("button", { name: "复制提取文本" })).toBeDisabled();
    expect(dialog.innerHTML).not.toContain("/undefined/");
  });
});
