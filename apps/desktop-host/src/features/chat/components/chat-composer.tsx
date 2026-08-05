import { ComposerPrimitive, useAui, useAuiState } from "@assistant-ui/react";
import {
  createContext,
  type PropsWithChildren,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";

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
        className="flex items-end gap-2 rounded-xl border bg-card p-2 shadow-sm"
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        <ComposerPrimitive.Input
          aria-label="发送消息"
          className="min-h-11 flex-1 resize-none bg-transparent px-2 py-2 outline-none"
          placeholder="输入消息或对话需求…"
        />
        <ComposerPrimitive.Cancel className="rounded-md border px-3 py-2 text-sm">
          取消生成
        </ComposerPrimitive.Cancel>
        <ComposerPrimitive.Send
          className="rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground disabled:cursor-not-allowed disabled:opacity-50"
          onClick={(event) => {
            event.preventDefault();
            submit();
          }}
        >
          发送
        </ComposerPrimitive.Send>
      </ComposerPrimitive.Root>
    </>
  );
}
