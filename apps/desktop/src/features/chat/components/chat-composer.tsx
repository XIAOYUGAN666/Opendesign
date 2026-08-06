import { AuiIf, ComposerPrimitive, useAui, useAuiState } from "@assistant-ui/react";
import { SendIcon, SquareIcon } from "lucide-react";
import {
  createContext,
  type PropsWithChildren,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";

import {
  ComposerAddAttachment,
  ComposerAttachments,
} from "@/components/assistant-ui/attachment";
import { ModelSelector } from "@/components/assistant-ui/model-selector";
import { Button } from "@/components/ui/button";

type ChatSubmissionContextValue = {
  readonly initializationError: string | undefined;
  readonly submit: () => void;
};

const ChatSubmissionContext = createContext<ChatSubmissionContextValue | null>(
  null,
);

export function ChatSubmissionProvider({ children }: PropsWithChildren) {
  const aui = useAui();
  const externalId = useAuiState((state) => state.threadListItem.externalId);
  const canSend = useAuiState((state) => state.composer.canSend);
  const [pendingExternalId, setPendingExternalId] = useState<string>();
  const [initializationError, setInitializationError] = useState<string>();
  const initializationRef = useRef<Promise<void> | null>(null);
  const submittedExternalIdRef = useRef<string | undefined>(undefined);

  const submit = useCallback(() => {
    if (!canSend || initializationRef.current) return;

    setInitializationError(undefined);

    if (externalId) {
      aui.composer().send();
      return;
    }

    const initialization = aui
      .threadListItem()
      .initialize()
      .then(({ externalId: initializedExternalId }) => {
        if (!initializedExternalId) {
          throw new Error("Agent Server did not return a session ID.");
        }

        submittedExternalIdRef.current = undefined;
        setPendingExternalId(initializedExternalId);
      })
      .catch(() => {
        initializationRef.current = null;
        setInitializationError("无法创建新对话，请重试。");
      });

    initializationRef.current = initialization;
  }, [aui, canSend, externalId]);

  useEffect(() => {
    if (
      !pendingExternalId ||
      externalId !== pendingExternalId ||
      submittedExternalIdRef.current === pendingExternalId
    ) {
      return;
    }

    submittedExternalIdRef.current = pendingExternalId;
    initializationRef.current = null;
    aui.composer().send();
  }, [aui, externalId, pendingExternalId]);

  return (
    <ChatSubmissionContext.Provider value={{ initializationError, submit }}>
      {children}
    </ChatSubmissionContext.Provider>
  );
}

function useChatSubmission() {
  const context = useContext(ChatSubmissionContext);

  if (!context) {
    throw new Error("ChatComposer must be used within ChatSubmissionProvider.");
  }

  return context;
}

export function ChatComposer() {
  const { initializationError, submit } = useChatSubmission();

  return (
    <>
      {initializationError ? (
        <p className="px-2 pb-2 text-sm text-destructive" role="alert">
          {initializationError}
        </p>
      ) : null}
      <ComposerPrimitive.Root
        className="flex w-full flex-col gap-2 rounded-2xl border bg-card p-3 shadow-md transition-focus-within focus-within:ring-2 focus-within:ring-ring"
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        <ComposerAttachments />
        <ComposerPrimitive.Input
          aria-label="发送消息"
          className="min-h-11 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm outline-none placeholder:text-muted-foreground"
          placeholder="描述工程任务或模型建图要求…"
        />
        <div className="flex items-center justify-between pt-1">
          <div className="flex items-center gap-1.5">
            <ComposerAddAttachment />
          </div>
          <div className="flex items-center gap-2">
            <ModelSelector align="end" />
            <AuiIf condition={(s) => !s.thread.isRunning}>
              <ComposerPrimitive.Send asChild>
                <Button
                  size="icon-sm"
                  aria-label="发送"
                  className="rounded-xl"
                  onClick={(event) => {
                    event.preventDefault();
                    submit();
                  }}
                >
                  <SendIcon className="size-4" />
                  <span className="sr-only">发送</span>
                </Button>
              </ComposerPrimitive.Send>
            </AuiIf>
            <AuiIf condition={(s) => s.thread.isRunning}>
              <ComposerPrimitive.Cancel asChild>
                <Button
                  size="icon-sm"
                  variant="destructive"
                  aria-label="取消生成"
                  className="rounded-xl"
                >
                  <SquareIcon className="size-3.5 fill-current" />
                  <span className="sr-only">取消生成</span>
                </Button>
              </ComposerPrimitive.Cancel>
            </AuiIf>
          </div>
        </div>
      </ComposerPrimitive.Root>
    </>
  );
}

