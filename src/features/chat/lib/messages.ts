import type { BaseMessage } from "@langchain/core/messages";
import { AIMessage, HumanMessage } from "@langchain/core/messages";

export function messageText(message: BaseMessage): string {
  const content = message.content;
  if (typeof content === "string") {
    return content;
  }
  if (Array.isArray(content)) {
    return content
      .map((part) => {
        if (typeof part === "string") {
          return part;
        }
        if (part && typeof part === "object" && "text" in part) {
          return String((part as { text?: unknown }).text ?? "");
        }
        return "";
      })
      .filter(Boolean)
      .join("\n");
  }
  return String(content ?? "");
}

export function isHumanMessage(message: BaseMessage): boolean {
  return HumanMessage.isInstance(message) || (message as { type?: string }).type === "human";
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
  const content = (message as { content?: unknown }).content;
  if (typeof content === "string") {
    return content;
  }
  if (Array.isArray(content)) {
    return content
      .map((part) => {
        if (typeof part === "string") {
          return part;
        }
        if (part && typeof part === "object" && "text" in part) {
          return String((part as { text?: unknown }).text ?? "");
        }
        return "";
      })
      .filter(Boolean)
      .join("\n");
  }
  return "";
}

export function isUnknownHumanMessage(message: unknown): boolean {
  if (!message || typeof message !== "object") {
    return false;
  }
  const raw = message as { type?: string; role?: string };
  return raw.type === "human" || raw.type === "user" || raw.role === "human" || raw.role === "user";
}
