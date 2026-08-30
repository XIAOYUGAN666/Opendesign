import {
  useLangChainError,
  useLangChainInterrupts,
  useLangChainToolCalls,
} from "@assistant-ui/react-langchain";

export type ConversationFailure =
  | { readonly category: "connectionLost"; readonly retryable: true }
  | { readonly category: "runFailed"; readonly retryable: true }
  | {
      readonly category: "unsupportedAgentState";
      readonly retryable: false;
    };

export function classifyConversationFailure(
  error: unknown,
): ConversationFailure | undefined {
  if (error === undefined || error === null) return undefined;
  return { category: "runFailed", retryable: true };
}

export function useConversationFailure(
  degraded: boolean,
): ConversationFailure | undefined {
  const error = useLangChainError();
  const interrupts = useLangChainInterrupts();
  const toolCalls = useLangChainToolCalls();

  if (degraded) return { category: "connectionLost", retryable: true };
  if (interrupts.length > 0 || toolCalls.length > 0) {
    return { category: "unsupportedAgentState", retryable: false };
  }
  return classifyConversationFailure(error);
}
