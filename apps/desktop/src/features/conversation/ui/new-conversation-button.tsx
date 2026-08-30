import { MessageSquarePlus } from "lucide-react";
import { useAui } from "@assistant-ui/react";

import { Button } from "@/components/ui/button";
import { useOptionalConversationAvailability } from "@/features/conversation/runtime/conversation-availability";

export type NewConversationButtonProps = {
  readonly disabled?: boolean;
};

function RuntimeNewConversationButton({
  disabled,
}: NewConversationButtonProps) {
  const aui = useAui();

  return (
    <Button
      aria-label="新对话"
      className="w-full justify-start"
      disabled={disabled}
      onClick={() => aui.threads.switchToNewThread()}
      variant="ghost"
    >
      <MessageSquarePlus aria-hidden="true" />
      <span>新对话</span>
    </Button>
  );
}

export function NewConversationButton({
  disabled = false,
}: NewConversationButtonProps) {
  const availability = useOptionalConversationAvailability();
  if (disabled || !availability || availability.status === "unavailable") {
    return (
      <Button
        aria-label="新对话"
        className="w-full justify-start"
        disabled
        variant="ghost"
      >
        <MessageSquarePlus aria-hidden="true" />
        <span>新对话</span>
      </Button>
    );
  }

  return <RuntimeNewConversationButton disabled={disabled} />;
}
