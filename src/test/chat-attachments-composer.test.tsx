import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  deferred,
  mockAdminFetch,
  readyKnowledgeStatus,
  streamMocks,
  submitMock,
} from "./chat-harness";
import { ChatLayout } from "../features/chat/ChatLayout";
import type { AttachmentModelCapability } from "../features/chat/extensions/attachments/types";
import { useAttachmentDrafts } from "../features/chat/extensions/attachments/useAttachmentDrafts";

type MockUploadResponse = {
  attachment_id: string;
  thread_id: string;
  message_id: null;
  original_name: string;
  display_name: string;
  kind: "image" | "pdf" | "text";
  mime_type: string;
  size_bytes: number;
  status: "ready" | "rejected" | "error";
  error_message?: string | null;
};

class MockUploadTarget {
  onprogress: ((event: ProgressEvent) => void) | null = null;
}

class MockXMLHttpRequest {
  static instances: MockXMLHttpRequest[] = [];
  static response: MockUploadResponse = readyAttachment("att_1", "notes.md");
  static autoRespond = true;

  method = "";
  url = "";
  requestBody: Document | XMLHttpRequestBodyInit | null = null;
  responseText = "";
  status = 0;
  upload = new MockUploadTarget();
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor() {
    MockXMLHttpRequest.instances.push(this);
  }

  open(method: string, url: string) {
    this.method = method;
    this.url = url;
  }

  send(body?: Document | XMLHttpRequestBodyInit | null) {
    this.requestBody = body ?? null;
    this.upload.onprogress?.(
      new ProgressEvent("progress", {
        lengthComputable: true,
        loaded: 1,
        total: 3,
      }),
    );

    if (MockXMLHttpRequest.autoRespond) {
      this.respond(MockXMLHttpRequest.response);
    }
  }

  respond(response: MockUploadResponse) {
    this.status = 201;
    this.responseText = JSON.stringify(response);
    this.onload?.();
  }

  fail() {
    this.onerror?.();
  }
}

function readyAttachment(attachmentId: string, displayName: string): MockUploadResponse {
  return {
    attachment_id: attachmentId,
    thread_id: "thread-a",
    message_id: null,
    original_name: displayName,
    display_name: displayName,
    kind: "text",
    mime_type: "text/markdown",
    size_bytes: 12,
    status: "ready",
    error_message: null,
  };
}

function markdownFile(name = "notes.md") {
  return new File(["# Notes"], name, { type: "text/markdown" });
}

function pdfFile(name = "report.pdf") {
  return new File(["%PDF-1.4"], name, { type: "application/pdf" });
}

async function addFileWithInput(file = markdownFile()) {
  const input = await screen.findByLabelText("添加附件", { selector: "input" });
  fireEvent.change(input, { target: { files: [file] } });
  await screen.findByText(file.name);
}

async function waitForComposerReady() {
  await waitFor(() => expect(screen.getByTestId("conversation-send")).not.toBeDisabled());
}

function submitComposer() {
  fireEvent.click(screen.getByTestId("conversation-send"));
}

function DraftCapabilityHarness() {
  const [capability, setCapability] = useState<AttachmentModelCapability>({
    supports: { image: true, pdf: true, text: true },
    supportedModels: ["openai:gpt-5.4-mini"],
    supportedModelsByKind: {
      image: ["openai:gpt-5.4-mini"],
      pdf: ["openai:gpt-5.4-mini"],
      text: ["openai:gpt-5.4-mini"],
    },
  });
  const attachmentDrafts = useAttachmentDrafts(capability);

  return (
    <div>
      <button type="button" onClick={() => attachmentDrafts.addFiles([pdfFile()])}>
        add pdf
      </button>
      <button
        type="button"
        onClick={() =>
          setCapability({
            supports: { image: true, pdf: false, text: true },
            supportedModels: ["openai:gpt-5.5"],
            supportedModelsByKind: {
              image: ["openai:gpt-5.4-mini"],
              pdf: ["openai:gpt-5.5"],
              text: ["openai:gpt-5.4-mini"],
            },
          })
        }
      >
        switch model
      </button>
      <button
        type="button"
        onClick={() => {
          void attachmentDrafts
            .uploadReadyDrafts("http://127.0.0.1:2024", "thread-a", "mock:text")
            .catch(() => undefined);
        }}
      >
        upload
      </button>
      {attachmentDrafts.drafts.map((draft) => (
        <span key={draft.id}>{draft.file.name}</span>
      ))}
      {attachmentDrafts.validationError ? (
        <div role="alert">{attachmentDrafts.validationError}</div>
      ) : null}
    </div>
  );
}

describe("chat composer attachments", () => {
  beforeEach(() => {
    mockAdminFetch();
    vi.stubGlobal("XMLHttpRequest", MockXMLHttpRequest);
    MockXMLHttpRequest.instances = [];
    MockXMLHttpRequest.response = readyAttachment("att_1", "notes.md");
    MockXMLHttpRequest.autoRespond = true;
    submitMock.mockResolvedValue(undefined);
    streamMocks.stream.threadId = "thread-a";
  });

  it("shows the selected file name in the composer draft strip", async () => {
    render(<ChatLayout />);

    await addFileWithInput(markdownFile("notes.md"));

    expect(await screen.findByText("notes.md")).toBeInTheDocument();
  });

  it("exposes the attachment picker button with the required accessible name", async () => {
    render(<ChatLayout />);

    expect(await screen.findByRole("button", { name: "添加附件" })).toBeInTheDocument();
  });

  it("keeps attachments disabled until model capabilities load", async () => {
    const baseFetch = mockAdminFetch();
    const delayedCapability = deferred<Response>();
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/models/attachment-capabilities")) {
        return delayedCapability.promise;
      }
      return baseFetch(input, init);
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<ChatLayout />);

    const input = await screen.findByLabelText("添加附件", { selector: "input" });
    fireEvent.change(input, { target: { files: [markdownFile("startup.md")] } });

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "startup.md: The selected model does not support this attachment type.",
    );
    expect(MockXMLHttpRequest.instances).toHaveLength(0);
  });

  it("revalidates queued drafts against the current model before uploading", async () => {
    render(<DraftCapabilityHarness />);

    fireEvent.click(screen.getByRole("button", { name: "add pdf" }));
    expect(await screen.findByText("report.pdf")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "switch model" }));
    fireEvent.click(screen.getByRole("button", { name: "upload" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "report.pdf: The selected model does not support this attachment type. 支持模型：openai:gpt-5.5",
    );
    expect(MockXMLHttpRequest.instances).toHaveLength(0);
  });

  it("does not use default attachment capabilities for a manual model missing from the capability registry", async () => {
    mockAdminFetch(readyKnowledgeStatus, {
      web_search_enabled: false,
      dlubal_knowledge_enabled: false,
    });
    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: /模型选择/ }));
    const dialog = await screen.findByRole("dialog", { name: "选择模型" });
    fireEvent.click(within(dialog).getByRole("option", { name: /GPT-5\.5/ }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: /模型选择/ })).toHaveTextContent("GPT-5.5");
    });
    const input = await screen.findByLabelText("添加附件", { selector: "input" });
    fireEvent.change(input, { target: { files: [markdownFile("manual.md")] } });

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "manual.md: The selected model does not support this attachment type. 支持模型：openai:gpt-5.4-mini",
    );
    expect(MockXMLHttpRequest.instances).toHaveLength(0);
  });

  it("uploads ready drafts and submits Deep Agents attachment paths in the human message", async () => {
    const fetchMock = mockAdminFetch();
    render(<ChatLayout />);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith("http://127.0.0.1:2024/api/models/attachment-capabilities");
    });

    await addFileWithInput(markdownFile("notes.md"));
    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "阅读附件" },
    });
    await waitForComposerReady();
    submitComposer();
    await waitFor(() => expect(submitMock).toHaveBeenCalledTimes(1));
    expect(MockXMLHttpRequest.instances).toHaveLength(1);
    expect(MockXMLHttpRequest.instances[0].method).toBe("POST");
    expect(MockXMLHttpRequest.instances[0].url).toBe(
      "http://127.0.0.1:2024/api/threads/thread-a/attachments",
    );
    expect((MockXMLHttpRequest.instances[0].requestBody as FormData).get("file")).toBeInstanceOf(File);
    expect((MockXMLHttpRequest.instances[0].requestBody as FormData).get("model_id")).toBe(
      "openai:gpt-5.4-mini",
    );
    const values = submitMock.mock.calls[0][0] as Record<string, unknown>;
    expect(values).not.toHaveProperty("pending_attachments");
    expect(values.messages).toEqual([
      {
        type: "human",
        content: [
          { type: "text", text: "阅读附件" },
          {
            type: "text",
            text: "Available user attachments in the Deep Agents virtual filesystem:\n- /attachments/att_1",
            extras: { opendesign_internal: true },
          },
        ],
        additional_kwargs: {
          attachments: [
            expect.objectContaining({
              attachment_id: "att_1",
              display_name: "notes.md",
              status: "ready",
            }),
          ],
        },
      },
    ]);
  });

  it("shows rounded XHR upload progress while the attachment is uploading", async () => {
    MockXMLHttpRequest.autoRespond = false;
    render(<ChatLayout />);

    await addFileWithInput(markdownFile("notes.md"));
    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "阅读附件" },
    });
    await waitForComposerReady();
    submitComposer();

    expect(await screen.findByText(/33%/)).toBeInTheDocument();
    MockXMLHttpRequest.instances[0].respond(readyAttachment("att_1", "notes.md"));
    await waitFor(() => expect(submitMock).toHaveBeenCalledTimes(1));
  });

  it("does not submit and keeps a rejected draft visible when upload returns rejected", async () => {
    MockXMLHttpRequest.response = {
      ...readyAttachment("att_1", "notes.md"),
      status: "rejected",
      error_message: "附件不可用",
    };
    render(<ChatLayout />);

    await addFileWithInput(markdownFile("notes.md"));
    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "阅读附件" },
    });
    await waitForComposerReady();
    submitComposer();

    await screen.findByText(/rejected/);
    expect(screen.getAllByText("附件不可用").length).toBeGreaterThan(0);
    expect(submitMock).not.toHaveBeenCalled();
  });

  it("adds pasted files to the composer draft strip", async () => {
    render(<ChatLayout />);

    const textarea = await screen.findByTestId("conversation-input");
    const pasteEvent = new Event("paste", { bubbles: true }) as ClipboardEvent;
    Object.defineProperty(pasteEvent, "clipboardData", {
      value: { files: [markdownFile("pasted.md")] },
    });
    fireEvent(textarea, pasteEvent);

    expect(await screen.findByText("pasted.md")).toBeInTheDocument();
  });

  it("reuses an uploaded ready attachment record when submit fails and the user retries", async () => {
    submitMock.mockRejectedValueOnce(new Error("submit failed")).mockResolvedValueOnce(undefined);
    render(<ChatLayout />);

    await addFileWithInput(markdownFile("notes.md"));
    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "阅读附件" },
    });
    await waitForComposerReady();
    submitComposer();

    await waitFor(() => expect(submitMock).toHaveBeenCalledTimes(1));
    expect(MockXMLHttpRequest.instances).toHaveLength(1);
    expect(await screen.findByText("notes.md")).toBeInTheDocument();

    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "阅读附件" },
    });
    submitComposer();

    await waitFor(() => expect(submitMock).toHaveBeenCalledTimes(2));
    expect(MockXMLHttpRequest.instances).toHaveLength(1);
    const retryValues = submitMock.mock.calls[1][0] as Record<string, unknown>;
    expect(retryValues).not.toHaveProperty("pending_attachments");
    expect(retryValues.messages).toEqual([
      expect.objectContaining({
        additional_kwargs: {
          attachments: [
            expect.objectContaining({
              attachment_id: "att_1",
              display_name: "notes.md",
              status: "ready",
            }),
          ],
        },
      }),
    ]);
  });

  it("creates a thread before uploading attachments when the stream has no thread id yet", async () => {
    streamMocks.stream.threadId = null as never;
    streamMocks.threadsCreate.mockResolvedValueOnce({ thread_id: "thread-created" });
    MockXMLHttpRequest.response = {
      ...readyAttachment("att_1", "notes.md"),
      thread_id: "thread-created",
    };
    render(<ChatLayout />);

    await addFileWithInput(markdownFile("notes.md"));
    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "阅读附件" },
    });
    await waitForComposerReady();
    submitComposer();

    await waitFor(() => expect(streamMocks.threadsCreate).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(submitMock).toHaveBeenCalledTimes(1));
    expect(MockXMLHttpRequest.instances[0].url).toBe(
      "http://127.0.0.1:2024/api/threads/thread-created/attachments",
    );
    const values = submitMock.mock.calls[0][0] as Record<string, unknown>;
    expect(values).not.toHaveProperty("pending_attachments");
    expect(values.messages).toEqual([
      expect.objectContaining({
        content: [
          { type: "text", text: "阅读附件" },
          expect.objectContaining({
            text: expect.stringContaining("/attachments/att_1"),
          }),
        ],
        additional_kwargs: {
          attachments: [
            expect.objectContaining({
              attachment_id: "att_1",
              thread_id: "thread-created",
            }),
          ],
        },
      }),
    ]);
  });

  it("ignores a double submit while attachment upload is in flight", async () => {
    streamMocks.stream.threadId = null as never;
    streamMocks.threadsCreate.mockResolvedValueOnce({ thread_id: "thread-created" });
    MockXMLHttpRequest.autoRespond = false;
    MockXMLHttpRequest.response = {
      ...readyAttachment("att_1", "notes.md"),
      thread_id: "thread-created",
    };
    render(<ChatLayout />);

    await addFileWithInput(markdownFile("notes.md"));
    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "阅读附件" },
    });
    await waitForComposerReady();
    submitComposer();
    submitComposer();

    await waitFor(() => expect(MockXMLHttpRequest.instances).toHaveLength(1));
    expect(streamMocks.threadsCreate).toHaveBeenCalledTimes(1);
    MockXMLHttpRequest.instances[0].respond(MockXMLHttpRequest.response);
    await waitFor(() => expect(submitMock).toHaveBeenCalledTimes(1));
  });

  it("retries upload after an XHR network error and then submits", async () => {
    MockXMLHttpRequest.autoRespond = false;
    render(<ChatLayout />);

    await addFileWithInput(markdownFile("notes.md"));
    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "阅读附件" },
    });
    await waitForComposerReady();
    submitComposer();

    await waitFor(() => expect(MockXMLHttpRequest.instances).toHaveLength(1));
    MockXMLHttpRequest.instances[0].fail();
    expect(await screen.findByText(/上传失败|Network error/i)).toBeInTheDocument();

    submitComposer();
    await waitFor(() => expect(MockXMLHttpRequest.instances).toHaveLength(2));
    MockXMLHttpRequest.instances[1].respond(readyAttachment("att_1", "notes.md"));
    await waitFor(() => expect(submitMock).toHaveBeenCalledTimes(1));
    const values = submitMock.mock.calls[0][0] as Record<string, unknown>;
    expect(values).not.toHaveProperty("pending_attachments");
    expect(values.messages).toEqual([
      expect.objectContaining({
        additional_kwargs: {
          attachments: [
            expect.objectContaining({
              attachment_id: "att_1",
            }),
          ],
        },
      }),
    ]);
  });

  it("keeps a rejected draft blocking later submits until removed", async () => {
    MockXMLHttpRequest.response = {
      ...readyAttachment("att_1", "notes.md"),
      status: "rejected",
      error_message: "附件不可用",
    };
    render(<ChatLayout />);

    await addFileWithInput(markdownFile("notes.md"));
    fireEvent.change(screen.getByTestId("conversation-input"), {
      target: { value: "阅读附件" },
    });
    await waitForComposerReady();
    submitComposer();
    await screen.findByText(/rejected/);
    submitComposer();

    expect(submitMock).not.toHaveBeenCalled();
    expect(MockXMLHttpRequest.instances).toHaveLength(1);
    expect(screen.getAllByText("附件不可用").length).toBeGreaterThan(0);
  });

  it("shows unsupported file validation errors as an alert", async () => {
    render(<ChatLayout />);

    const input = await screen.findByLabelText("添加附件", { selector: "input" });
    fireEvent.change(input, {
      target: { files: [new File(["binary"], "tool.exe", { type: "application/octet-stream" })] },
    });

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "tool.exe: Unsupported attachment type.",
    );
  });

  it("does not prevent default or add attachments for plain text paste", async () => {
    render(<ChatLayout />);

    const textarea = await screen.findByTestId("conversation-input");
    const pasteEvent = new Event("paste", { bubbles: true, cancelable: true }) as ClipboardEvent;
    const preventDefault = vi.spyOn(pasteEvent, "preventDefault");
    Object.defineProperty(pasteEvent, "clipboardData", {
      value: { files: [] },
    });
    fireEvent(textarea, pasteEvent);

    expect(preventDefault).not.toHaveBeenCalled();
    expect(screen.queryByLabelText("待发送附件")).not.toBeInTheDocument();
  });
});
