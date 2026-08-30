import { Thread } from "@/components/thread.aui";
import { useAui } from "@assistant-ui/react";
import { useState } from "react";
import { useOptionalConversationAvailability } from "@/features/conversation/runtime/conversation-availability";
import { useConversationFailure } from "@/features/conversation/runtime/conversation-error";
import { AssistantTextPart } from "@/features/conversation/ui/assistant-text-part";
import { ConversationComposer } from "@/features/conversation/ui/conversation-composer";
import { ConversationMessage } from "@/features/conversation/ui/conversation-message";
import { ConversationStatusAlert } from "@/features/conversation/ui/conversation-status-alert";

function ConversationWelcome() {
  return (
    <div className="flex flex-col items-center px-4 text-center">
      <h1 className="text-2xl font-medium tracking-tight">我们要做什么？</h1>
    </div>
  );
}

export function ConversationUnavailableSurface() {
  return (
    <section
      aria-label="当前对话"
      className="grid h-full min-h-0 place-items-center px-6 text-center"
    >
      <div>
        <p className="text-sm font-medium">开始新的工程任务</p>
        <p className="mt-1 text-sm text-content-muted">
          对话将在 Agent Server 就绪后显示
        </p>
      </div>
    </section>
  );
}

function ReadyConversationSurface() {
  const aui = useAui();
  const [isRecovering, setIsRecovering] = useState(false);
  const availability = useOptionalConversationAvailability();
  const failure = useConversationFailure(availability?.status === "degraded");
  const disabled = failure !== undefined || isRecovering;
  const retry =
    availability && "retry" in availability ? availability.retry : undefined;
  const handleRetry = async () => {
    setIsRecovering(true);
    try {
      const recovery = retry?.();
      await recovery;
      await aui.threads.reloadMainThread();
      await aui.threads.reload();
    } finally {
      setIsRecovering(false);
    }
  };

  return (
    <section
      aria-label="当前对话"
      className="flex h-full min-h-0 min-w-0 flex-col"
    >
      <div className="min-h-0 flex-1">
        <fieldset
          className="flex h-full min-h-0 min-w-0 flex-col border-0 p-0"
          disabled={disabled}
        >
          <Thread
            components={{
              AssistantMessage: ConversationMessage,
              UserMessage: ConversationMessage,
              Composer: ConversationComposer,
              Welcome: ConversationWelcome,
            }}
          />
        </fieldset>
      </div>
      <ConversationStatusAlert
        failure={failure}
        onRetry={failure?.retryable ? handleRetry : undefined}
      />
    </section>
  );
}

export function ConversationSurface() {
  const availability = useOptionalConversationAvailability();
  if (!availability || availability.status === "unavailable") {
    return <ConversationUnavailableSurface />;
  }

  return <ReadyConversationSurface />;
}

export { AssistantTextPart };
