import type { BaseMessage } from "@langchain/core/messages";
import { AIMessage, HumanMessage } from "@langchain/core/messages";

function primitiveText(value: unknown): string | null {
  if (typeof value === "string") {
    return value;
  }
  if (
    typeof value === "number" ||
    typeof value === "boolean" ||
    typeof value === "bigint"
  ) {
    return String(value);
  }
  return null;
}

function contentPartText(part: unknown): string {
  const primitive = primitiveText(part);
  if (primitive !== null) {
    return primitive;
  }
  if (!part || typeof part !== "object") {
    return "";
  }

  const raw = part as {
    content?: unknown;
    extras?: { opendesign_internal?: unknown };
    text?: unknown;
  };
  if (raw.extras?.opendesign_internal === true) {
    return "";
  }
  const text = primitiveText(raw.text);
  if (text !== null) {
    return text;
  }

  const content = primitiveText(raw.content);
  return content ?? "";
}

function messageContentText(content: unknown, stringifyFallback: boolean): string {
  const primitive = primitiveText(content);
  if (primitive !== null) {
    return primitive;
  }
  if (Array.isArray(content)) {
    return content
      .map(contentPartText)
      .filter(Boolean)
      .join("\n");
  }
  return stringifyFallback ? String(content ?? "") : "";
}

export function messageText(message: BaseMessage): string {
  return messageContentText(message.content, true);
}

export function messageAttachments(message: BaseMessage): unknown[] {
  const raw = message as { additional_kwargs?: { attachments?: unknown[] }; attachments?: unknown[] };
  if (Array.isArray(raw.additional_kwargs?.attachments)) return raw.additional_kwargs.attachments;
  if (Array.isArray(raw.attachments)) return raw.attachments;
  return [];
}

export function isHumanMessage(message: BaseMessage): boolean {
  return HumanMessage.isInstance(message) || isUnknownHumanMessage(message);
}

export function isAiMessage(message: BaseMessage): boolean {
  return AIMessage.isInstance(message) || (message as { type?: string }).type === "ai";
}

export function messageRenderKey(message: BaseMessage, index: number): string {
  return message.id ?? `${(message as { type?: string }).type ?? "message"}-${index}`;
}

export function messageTextFromUnknown(message: unknown): string {
  if (!message || typeof message !== "object") {
    return "";
  }
  return messageContentText((message as { content?: unknown }).content, false);
}

export function isUnknownHumanMessage(message: unknown): boolean {
  if (!message || typeof message !== "object") {
    return false;
  }
  const raw = message as { type?: string; role?: string };
  return raw.type === "human" || raw.type === "user" || raw.role === "human" || raw.role === "user";
}
