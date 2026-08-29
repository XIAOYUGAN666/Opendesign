import { WorkbenchPage } from "@/app/routes/workbench/workbench-page";

export function ConversationUnavailableSurface() {
  return (
    <section
      aria-label="对话区域"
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

export function WorkbenchRoute() {
  return <WorkbenchPage conversation={<ConversationUnavailableSurface />} />;
}
