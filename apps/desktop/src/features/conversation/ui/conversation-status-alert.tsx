import type { ConversationFailure } from "@/features/conversation/runtime/conversation-error";

export function ConversationStatusAlert({
  failure,
  onRetry,
}: {
  readonly failure: ConversationFailure | undefined;
  readonly onRetry?: () => Promise<void>;
}) {
  if (!failure) return null;

  const message =
    failure.category === "connectionLost"
      ? "Agent Server 连接已断开，请重试。"
      : failure.category === "unsupportedAgentState"
        ? "当前 Agent 状态暂不支持。"
        : "本次回答失败，请重试。";

  return (
    <div
      role="alert"
      className="border-destructive/30 bg-destructive/10 text-destructive rounded-lg border px-3 py-2 text-sm"
    >
      <div className="flex items-center justify-between gap-3">
        <span>{message}</span>
        {failure.retryable && onRetry ? (
          <button
            type="button"
            className="text-destructive underline underline-offset-2"
            onClick={() => void onRetry()}
          >
            重试连接
          </button>
        ) : null}
      </div>
    </div>
  );
}
