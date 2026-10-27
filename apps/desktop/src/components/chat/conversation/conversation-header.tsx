"use client";

import { useAuiState } from "@assistant-ui/react";
import { LoaderCircle, PanelRight } from "lucide-react";
import {
  createContext,
  useContext,
  useState,
  type PropsWithChildren,
} from "react";

import {
  useOptionalAgentServerRuntime,
  useOptionalWorkspaceExecutionRuntime,
} from "@/components/MyAssistant";
import { Button } from "@/components/ui/button";
import { useThreadLoading } from "@/components/chat/thread-loading-context";
import {
  Popover,
  PopoverContent,
  PopoverDescription,
  PopoverHeader,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover";

const NEW_THREAD_TITLE = "新对话";

type ArtifactVisibilityContextValue = {
  readonly open: boolean;
  readonly onOpenChange: (open: boolean) => void;
};

const ArtifactVisibilityContext = createContext<
  ArtifactVisibilityContextValue | undefined
>(undefined);

export function ArtifactVisibilityProvider({
  children,
  open,
  onOpenChange,
}: PropsWithChildren<ArtifactVisibilityContextValue>) {
  return (
    <ArtifactVisibilityContext.Provider value={{ onOpenChange, open }}>
      {children}
    </ArtifactVisibilityContext.Provider>
  );
}

function useArtifactVisibilityState(): ArtifactVisibilityContextValue {
  const context = useContext(ArtifactVisibilityContext);
  const [localOpen, setLocalOpen] = useState(false);

  return (
    context ?? {
      onOpenChange: setLocalOpen,
      open: localOpen,
    }
  );
}

function ActiveThreadTitle() {
  return useAuiState(
    (state) =>
      state.threads.threadItems.find(
        (thread) => thread.id === state.threads.mainThreadId,
      )?.title || NEW_THREAD_TITLE,
  );
}

function ReadyConversationHeader({
  artifactVisibility,
}: {
  readonly artifactVisibility: ArtifactVisibilityContextValue;
}) {
  const isEmpty = useAuiState((state) => state.thread.isEmpty);
  const workspaceExecution = useOptionalWorkspaceExecutionRuntime();

  if (isEmpty) return null;

  return (
    <header className="flex h-12 shrink-0 items-center border-b border-border px-4">
      <h1 className="min-w-0 truncate text-sm font-medium">
        <ActiveThreadTitle />
      </h1>
      <div className="ml-auto flex shrink-0 items-center gap-2">
        <WorkspaceRecoveryControl runtime={workspaceExecution} />
        <Button
          aria-label={artifactVisibility.open ? "收起产物区域" : "打开产物区域"}
          aria-pressed={artifactVisibility.open}
          onClick={() =>
            artifactVisibility.onOpenChange(!artifactVisibility.open)
          }
          size="icon-sm"
          variant="ghost"
        >
          <PanelRight aria-hidden="true" />
        </Button>
      </div>
    </header>
  );
}

function WorkspaceRecoveryControl({
  runtime,
}: {
  readonly runtime: ReturnType<typeof useOptionalWorkspaceExecutionRuntime>;
}) {
  const readiness = runtime?.state.readiness;
  if (!runtime || !readiness) return null;

  if (readiness.reason === "WORKSPACE_SYNC_CONFLICT") {
    return (
      <Popover>
        <PopoverTrigger
          render={<Button size="sm" type="button" variant="outline" />}
        >
          查看更改
        </PopoverTrigger>
        <PopoverContent align="end" className="w-52">
          <PopoverHeader>
            <PopoverTitle>项目更改冲突</PopoverTitle>
            <PopoverDescription>
              本地文件未被覆盖。你可以导出或放弃这次远程结果。
            </PopoverDescription>
          </PopoverHeader>
          <div className="flex gap-2">
            <Button
              onClick={() =>
                void runtime.exportChangeSet().catch(() => undefined)
              }
              size="sm"
              type="button"
              variant="outline"
            >
              导出
            </Button>
            <Button
              onClick={() =>
                void runtime.abandonChangeSet().catch(() => undefined)
              }
              size="sm"
              type="button"
              variant="outline"
            >
              放弃
            </Button>
          </div>
        </PopoverContent>
      </Popover>
    );
  }

  if (readiness.reason === "WORKSPACE_APPLY_RECOVERY_REQUIRED") {
    return (
      <WorkspaceRuntimeAction
        label="恢复项目"
        action={runtime.recoverChangeSet}
      />
    );
  }
  return null;
}

function WorkspaceRuntimeAction({
  label,
  action,
}: {
  readonly label: string;
  readonly action: () => Promise<void>;
}) {
  const [status, setStatus] = useState<"idle" | "running" | "done" | "failed">(
    "idle",
  );
  const run = async () => {
    setStatus("running");
    try {
      await action();
      setStatus("done");
    } catch {
      setStatus("failed");
    }
  };
  return (
    <>
      <Button
        disabled={status === "running"}
        onClick={() => void run()}
        size="sm"
        type="button"
        variant="outline"
      >
        {status === "running" ? (
          <LoaderCircle
            aria-hidden="true"
            className="animate-spin motion-reduce:animate-none"
          />
        ) : null}
        {label}
      </Button>
      <span aria-live="polite" className="sr-only" role="status">
        {status === "done"
          ? `${label}已完成`
          : status === "failed"
            ? `${label}失败，请重试`
            : ""}
      </span>
    </>
  );
}

export function ConversationHeader() {
  const threadLoading = useThreadLoading();
  const artifactVisibility = useArtifactVisibilityState();
  const runtime = useOptionalAgentServerRuntime();

  if (runtime?.state.phase !== "ready") return null;
  if (
    threadLoading &&
    threadLoading.state.phase !== "ready" &&
    !(
      threadLoading.state.phase === "loading" &&
      threadLoading.state.historyReady &&
      !threadLoading.state.showLoading
    )
  )
    return null;

  return <ReadyConversationHeader artifactVisibility={artifactVisibility} />;
}
