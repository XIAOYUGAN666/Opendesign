import type { BaseMessage } from "@langchain/core/messages";

import { messageRenderKey } from "./messages";
import {
  errorMessage,
  normalizeToolOutput,
} from "./toolCalls";
import { isRecord, parseMaybeJson, stringValue } from "./values";
import type { MessageDerivedToolCall, ToolCallView } from "../types";

type RawMessageToolCall = {
  id?: unknown;
  callId?: unknown;
  name?: unknown;
  args?: unknown;
  function?: unknown;
};

type ToolResultPayload = {
  content: unknown;
  status?: string;
  error?: unknown;
};

export type ToolCallGroups = {
  byMessageKey: Map<string, ToolCallView[]>;
  unassigned: ToolCallView[];
};

function toolCallKeys(toolCall: ToolCallView): string[] {
  return [toolCall.callId].filter((id): id is string => Boolean(id));
}

function rawMessageToolCalls(message: BaseMessage): RawMessageToolCall[] {
  const raw = message as unknown;
  if (!isRecord(raw)) {
    return [];
  }
  const additionalKwargs = isRecord(raw.additional_kwargs) ? raw.additional_kwargs : {};
  const candidates = [raw.tool_calls, raw.toolCalls, additionalKwargs.tool_calls];
  return candidates
    .filter((value): value is unknown[] => Array.isArray(value))
    .flatMap((items) => items.filter(isRecord) as RawMessageToolCall[]);
}

function rawToolCallId(toolCall: RawMessageToolCall): string | undefined {
  return stringValue(toolCall.id) ?? stringValue(toolCall.callId);
}

function rawToolCallName(toolCall: RawMessageToolCall): string {
  if (stringValue(toolCall.name)) {
    return stringValue(toolCall.name) as string;
  }
  const functionCall = isRecord(toolCall.function) ? toolCall.function : {};
  return stringValue(functionCall.name) ?? "tool";
}

function rawToolCallInput(toolCall: RawMessageToolCall): unknown {
  const functionCall = isRecord(toolCall.function) ? toolCall.function : {};
  return parseMaybeJson(toolCall.args ?? functionCall.arguments ?? {});
}

function getMessageToolCallIds(message: BaseMessage): string[] {
  return rawMessageToolCalls(message)
    .map(rawToolCallId)
    .filter((id): id is string => Boolean(id));
}

function getToolMessageCallId(message: BaseMessage): string | undefined {
  const raw = message as unknown;
  if (!isRecord(raw)) {
    return undefined;
  }
  const additionalKwargs = isRecord(raw.additional_kwargs) ? raw.additional_kwargs : {};
  return (
    stringValue(raw.tool_call_id) ??
    stringValue(raw.toolCallId) ??
    stringValue(additionalKwargs.tool_call_id)
  );
}

function getToolMessageResult(message: BaseMessage): ToolResultPayload {
  const raw = message as unknown;
  if (!isRecord(raw)) {
    return { content: message.content };
  }
  const additionalKwargs = isRecord(raw.additional_kwargs) ? raw.additional_kwargs : {};
  return {
    content: raw.content,
    status: stringValue(raw.status) ?? stringValue(additionalKwargs.status),
    error: raw.error ?? additionalKwargs.error,
  };
}

function toolResultError(payload: ToolResultPayload, output: unknown): string | undefined {
  if (typeof output === "string") {
    const trimmed = output.trim();
    if (/^tool error:/i.test(trimmed)) {
      return trimmed.replace(/^tool error:\s*/i, "") || trimmed;
    }
  }

  const status = payload.status?.toLowerCase();
  if (status === "error") {
    return errorMessage(payload.error ?? output);
  }

  if (isRecord(output) && stringValue(output.status)?.toLowerCase() === "error") {
    return stringValue(output.error) ?? stringValue(output.message) ?? "工具调用失败";
  }

  return undefined;
}

function buildMessageDerivedToolCalls(
  message: BaseMessage,
  toolResultsById: Map<string, ToolResultPayload>,
): MessageDerivedToolCall[] {
  return rawMessageToolCalls(message)
    .map((rawToolCall) => {
      const callId = rawToolCallId(rawToolCall);
      if (!callId) {
        return null;
      }
      const result = toolResultsById.get(callId);
      const hasOutput = Boolean(result);
      const output = result ? normalizeToolOutput(result.content) : undefined;
      const resultError = result ? toolResultError(result, output) : undefined;
      const toolCall: MessageDerivedToolCall = {
        source: "message" as const,
        name: rawToolCallName(rawToolCall),
        callId,
        namespace: [],
        input: rawToolCallInput(rawToolCall),
        output,
        status: resultError ? "error" as const : hasOutput ? "finished" as const : "waiting" as const,
        error: resultError,
      };
      return toolCall;
    })
    .filter((toolCall): toolCall is MessageDerivedToolCall => Boolean(toolCall));
}

export function buildToolCallGroups(
  messages: BaseMessage[],
  toolCalls: ToolCallView[],
): ToolCallGroups {
  const assignedToolCallIds = new Set<string>();
  const byMessageKey = new Map<string, ToolCallView[]>();
  const toolResultsById = new Map<string, ToolResultPayload>();

  messages.forEach((message) => {
    const callId = getToolMessageCallId(message);
    if (callId) {
      toolResultsById.set(callId, getToolMessageResult(message));
    }
  });

  messages.forEach((message, index) => {
    const messageToolCallIds = new Set(getMessageToolCallIds(message));
    if (messageToolCallIds.size === 0) {
      return;
    }

    const matchingToolCalls = toolCalls.filter((toolCall) =>
      toolCallKeys(toolCall).some((id) => messageToolCallIds.has(id)),
    );
    const officialCallIds = new Set(matchingToolCalls.map((toolCall) => toolCall.callId));
    const derivedToolCalls = buildMessageDerivedToolCalls(message, toolResultsById)
      .filter((toolCall) => !officialCallIds.has(toolCall.callId));
    const messageToolCalls = [...matchingToolCalls, ...derivedToolCalls];

    if (messageToolCalls.length === 0) {
      return;
    }

    byMessageKey.set(messageRenderKey(message, index), messageToolCalls);
    messageToolCalls.forEach((toolCall) => {
      toolCallKeys(toolCall).forEach((id) => assignedToolCallIds.add(id));
    });
  });

  return {
    byMessageKey,
    unassigned: toolCalls.filter(
      (toolCall) => !toolCallKeys(toolCall).some((id) => assignedToolCallIds.has(id)),
    ),
  };
}
