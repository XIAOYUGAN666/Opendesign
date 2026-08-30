import { WorkbenchPage } from "@/app/routes/workbench/workbench-page";
import { ConversationSurface } from "@/features/conversation/ui/conversation-surface";

export function WorkbenchRoute() {
  return <WorkbenchPage conversation={<ConversationSurface />} />;
}
