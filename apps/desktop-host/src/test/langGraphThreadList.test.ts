import { AssistantMessageStream } from "assistant-stream";
import type { ThreadMessage } from "@assistant-ui/react";
import { describe, expect, it, vi } from "vitest";
import {
  createLangGraphThreadListAdapter,
  interruptsFromThreadState,
  messagesFromThreadState,
  toRemoteThreadMetadata,
} from "../assistant/langGraphThreads";

function langGraphThread(overrides: Record<string, unknown> = {}) {
  return {
    created_at: "2026-06-20T10:00:00.000Z",
    interrupts: {},
    metadata: {},
    state_updated_at: "2026-06-21T08:00:00.000Z",
    status: "idle",
    thread_id: "thread-1",
    updated_at: "2026-06-21T08:10:00.000Z",
    values: {},
    ...overrides,
  };
}

function userThreadMessage(text: string): ThreadMessage {
  return {
    content: [{ type: "text", text }],
    createdAt: new Date("2026-06-21T08:00:00.000Z"),
    id: "message-1",
    metadata: { custom: {} },
    parentId: null,
    role: "user",
    sourceId: null,
  } as unknown as ThreadMessage;
}

function assistantThreadMessage(text: string): ThreadMessage {
  return {
    content: [{ type: "text", text }],
    createdAt: new Date("2026-06-21T08:00:05.000Z"),
    id: "message-2",
    metadata: { custom: {} },
    parentId: "message-1",
    role: "assistant",
    sourceId: null,
  } as unknown as ThreadMessage;
}

async function readAssistantText(stream: ReadableStream) {
  let text = "";
  for await (const message of AssistantMessageStream.fromAssistantStream(stream)) {
    const part = message.parts.find((item) => item.type === "text");
    if (part?.type === "text") text = part.text;
  }
  return text;
}

describe("LangGraph thread list adapter", () => {
  it("maps LangGraph thread metadata to assistant-ui thread metadata", () => {
    const result = toRemoteThreadMetadata(
      langGraphThread({
        metadata: {
          archived: true,
          custom: { last_model: "dynamic" },
          title: "结构分析",
        },
      }),
    );

    expect(result).toEqual({
      custom: { last_model: "dynamic" },
      externalId: "thread-1",
      lastMessageAt: new Date("2026-06-21T08:00:00.000Z"),
      remoteId: "thread-1",
      status: "archived",
      title: "结构分析",
    });
  });

  it("lists only agent threads with stable pagination", async () => {
    const search = vi.fn(async () => [langGraphThread()]);
    const adapter = createLangGraphThreadListAdapter({
      assistantId: "agent",
      client: { threads: { search } },
    });

    const result = await adapter.list({ after: "50" });

    expect(search).toHaveBeenCalledWith({
      limit: 50,
      metadata: { opendesign_assistant: "agent" },
      offset: 50,
      select: ["thread_id", "created_at", "updated_at", "state_updated_at", "metadata"],
      sortBy: "updated_at",
      sortOrder: "desc",
    });
    expect(result.threads).toHaveLength(1);
    expect(result.nextCursor).toBeUndefined();
  });

  it("creates LangGraph threads with assistant metadata", async () => {
    const remoteThreadId = "11111111-1111-4111-8111-111111111111";
    const create = vi.fn(async () => langGraphThread({ thread_id: remoteThreadId }));
    const adapter = createLangGraphThreadListAdapter({
      assistantId: "agent",
      client: { threads: { create } },
      createRemoteThreadId: () => remoteThreadId,
    });

    await expect(adapter.initialize("local-1")).resolves.toEqual({
      externalId: remoteThreadId,
      remoteId: remoteThreadId,
    });
    expect(create).toHaveBeenCalledWith({
      ifExists: "do_nothing",
      metadata: { archived: false, opendesign_assistant: "agent" },
      threadId: remoteThreadId,
    });
  });

  it("updates custom metadata without dropping title or ownership metadata", async () => {
    const get = vi.fn(async () =>
      langGraphThread({
        metadata: {
          opendesign_assistant: "agent",
          title: "Old title",
        },
      }),
    );
    const update = vi.fn(async () => undefined);
    const adapter = createLangGraphThreadListAdapter({
      assistantId: "agent",
      client: { threads: { get, update } },
    });

    await adapter.updateCustom?.("thread-1", { last_model: "deepseek:deepseek-v4-pro" });

    expect(update).toHaveBeenCalledWith("thread-1", {
      metadata: {
        opendesign_assistant: "agent",
        title: "Old title",
        custom: { last_model: "deepseek:deepseek-v4-pro" },
      },
      returnMinimal: true,
    });
  });

  it("generates a title through the title graph and streams it back", async () => {
    const get = vi.fn(async () => langGraphThread());
    const update = vi.fn(async () => undefined);
    const wait = vi.fn(async () => ({ title: "RFEM 截面分析" }));
    const adapter = createLangGraphThreadListAdapter({
      assistantId: "agent",
      client: { runs: { wait }, threads: { get, update } },
      titleAssistantId: "title",
    });

    const stream = await adapter.generateTitle("thread-1", [
      userThreadMessage("分析 RFEM 截面"),
      assistantThreadMessage("该截面的应力集中在翼缘连接处。"),
    ]);

    expect(wait).toHaveBeenCalledWith(null, "title", {
      input: {
        messages: [
          { content: "分析 RFEM 截面", type: "human" },
          { content: "该截面的应力集中在翼缘连接处。", type: "ai" },
        ],
      },
    });
    expect(update).toHaveBeenCalledWith("thread-1", {
      metadata: { title: "RFEM 截面分析" },
      returnMinimal: true,
    });
    await expect(readAssistantText(stream)).resolves.toBe("RFEM 截面分析");
  });

  it("extracts persisted LangGraph messages from thread state", () => {
    expect(
      messagesFromThreadState({
        values: {
          messages: [
            { content: "hello", type: "human" },
            { content: "world", type: "ai" },
          ],
        },
      }),
    ).toEqual([
      { content: "hello", type: "human" },
      { content: "world", type: "ai" },
    ]);
  });

  it("extracts persisted LangGraph interrupts from thread state", () => {
    const interrupts = [{ value: { interruptId: "interrupt-1" } }];

    expect(
      interruptsFromThreadState({
        tasks: [{ interrupts }],
      }),
    ).toEqual(interrupts);
  });
});
