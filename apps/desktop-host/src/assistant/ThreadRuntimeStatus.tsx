import { useAuiState } from "@assistant-ui/react";
import {
  useLangChainError,
  useLangChainStream,
} from "@assistant-ui/react-langchain";
import { AlertCircleIcon, LoaderCircleIcon } from "lucide-react";

function errorMessage(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  if (typeof error === "string" && error) return error;
  return "加载或继续任务时发生错误。请检查本地 Agent 服务后重试。";
}

export function ThreadRuntimeStatus() {
  const isThreadLoading = useAuiState((state) => state.thread.isLoading);
  const stream = useLangChainStream();
  const error = useLangChainError();
  const isHydrating = isThreadLoading || stream?.isThreadLoading === true;

  if (error) {
    return (
      <div
        role="alert"
        data-slot="aui-thread-runtime-error"
        className="border-destructive/40 bg-destructive/10 text-destructive mx-auto mb-4 flex w-full max-w-(--thread-max-width) items-start gap-2 rounded-lg border px-3 py-2 text-sm"
      >
        <AlertCircleIcon aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
        <div className="min-w-0">
          <p className="font-medium">无法加载任务</p>
          <p className="break-words opacity-90">{errorMessage(error)}</p>
        </div>
      </div>
    );
  }

  if (!isHydrating) return null;

  return (
    <div
      role="status"
      aria-label="正在加载任务"
      data-slot="aui-thread-runtime-loading"
      className="text-muted-foreground mx-auto mb-4 flex w-full max-w-(--thread-max-width) items-center gap-2 px-2 text-sm"
    >
      <LoaderCircleIcon
        aria-hidden="true"
        className="size-4 animate-spin motion-reduce:animate-none"
      />
      <span>正在加载任务…</span>
    </div>
  );
}
