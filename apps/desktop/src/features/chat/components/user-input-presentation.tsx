"use client";

import {
  createContext,
  useContext,
  type PropsWithChildren,
  useEffect,
  useRef,
  useState,
} from "react";
import { useAuiState } from "@assistant-ui/react";
import {
  useLangChainInterrupts,
  useLangChainRespond,
  useLangChainState,
  useLangChainStream,
} from "@assistant-ui/react-langchain";
import {
  readUserInputHistory,
  readUserInputPrompt,
  UserInputCard,
  type UserInputPrompt,
  type UserInputDraft,
  type UserInputResult,
} from "@/components/assistant-ui/elements/tool-ui/user-input-tool-ui";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import {
  createPluginAgentClient,
  submitUserInputReply,
} from "@/features/plugins/agent-client";
import { parseRunActivityRecord } from "@/features/chat/run-activity-contract";
import { ComposerLayoutContext } from "@/components/assistant-ui/elements/composer";

type Attempt = { value: string; id: string };
export type UserInputDrafts = Map<
  string,
  { answers?: UserInputDraft; attempt?: Attempt }
>;
export const UserInputDraftsContext = createContext<UserInputDrafts | null>(
  null,
);
const EMPTY: readonly unknown[] = [];
type Interrupt = { readonly id?: string; readonly value?: unknown };
function readWaiting(item: Interrupt, threadId?: string) {
  const prompt = readUserInputPrompt(item.value);
  return prompt?.mode === "blocking" &&
    !!item.id &&
    prompt.threadId === threadId
    ? prompt
    : undefined;
}

export function isUserInputInterrupt(item: Interrupt, threadId?: string) {
  return readWaiting(item, threadId) !== undefined;
}

function BoundQuestion({
  prompt,
  enabled,
  drafts,
  send,
  stopError,
  stopping,
}: {
  prompt: UserInputPrompt;
  enabled: boolean;
  drafts: UserInputDrafts | null;
  send: (
    result: UserInputResult,
    id: string,
    signal: AbortSignal,
  ) => Promise<void>;
  stopError?: string | undefined;
  stopping: boolean;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const abort = useRef<AbortController | null>(null);
  const previous = useRef<Attempt | undefined>(
    drafts?.get(prompt.requestId)?.attempt,
  );
  const [initialAnswers] = useState(
    () => drafts?.get(prompt.requestId)?.answers,
  );
  function saveDraft(patch: { answers?: UserInputDraft; attempt?: Attempt }) {
    if (!drafts) return;
    const current = drafts.get(prompt.requestId);
    if (!current && drafts.size >= 64) {
      const oldest = drafts.keys().next().value;
      if (oldest) drafts.delete(oldest);
    }
    drafts.set(prompt.requestId, { ...current, ...patch });
  }
  useEffect(() => () => abort.current?.abort(), []);

  function act(result: UserInputResult) {
    if (abort.current || !enabled || stopping) return;
    const controller = new AbortController();
    abort.current = controller;
    setBusy(true);
    setError(undefined);
    const value = JSON.stringify(result);
    if (previous.current?.value !== value)
      previous.current = { value, id: crypto.randomUUID() };
    saveDraft({ attempt: previous.current });
    void send(result, previous.current.id, controller.signal).catch(
      (error: unknown) => {
        if (controller.signal.aborted) return;
        const category =
          error && typeof error === "object" && "category" in error
            ? error.category
            : undefined;
        setError(
          category === "questionStale" || category === "steerStaleTurn"
            ? "原问题已经结束，回答已保留。"
            : "提交未确认，回答已保留。",
        );
        setBusy(false);
        abort.current = null;
      },
    );
  }

  return (
    <UserInputCard
      prompt={prompt}
      enabled={enabled && !stopping}
      busy={busy}
      error={error ?? stopError}
      initialAnswers={initialAnswers}
      onDraft={(answers) => saveDraft({ answers })}
      onSubmit={act}
    />
  );
}

export function UserInputPresentation({
  children,
  connection,
  refresh,
}: PropsWithChildren<{
  connection?: AgentServerConnection | undefined;
  refresh?: (() => Promise<void>) | undefined;
}>) {
  const drafts = useContext(UserInputDraftsContext);
  const ending = useRef<string | null>(null);
  const [stopState, setStopState] = useState<{
    requestId: string;
    error?: string;
  }>();
  const raw = useLangChainInterrupts();
  const respond = useLangChainRespond();
  const stream = useLangChainStream();
  const remoteId = useAuiState((state) => state.threadListItem.remoteId);
  const messages = useAuiState((state) => state.thread.messages);
  const ui = useLangChainState<readonly unknown[]>("ui", EMPTY);
  const items = Array.isArray(ui) ? ui : EMPTY;
  const currentRun = [...items].reverse().find((item) => {
    if (
      !item ||
      typeof item !== "object" ||
      !("name" in item) ||
      item.name !== "run_activity" ||
      !("props" in item)
    )
      return false;
    const run = parseRunActivityRecord(item.props);
    return (
      run?.recordKind === "run" &&
      run.threadId === remoteId &&
      !run.taskToolCallId
    );
  }) as { props: unknown } | undefined;
  const run = parseRunActivityRecord(currentRun?.props);
  const answered = new Set<string>();
  for (const message of messages ?? []) {
    const reply = readUserInputHistory(
      message.metadata?.custom?.user_input_reply,
    );
    if (reply) answered.add(reply.requestId);
    for (const part of message.content) {
      if (part.type !== "tool-call" || part.toolName !== "request_user_input")
        continue;
      const result = readUserInputHistory(part.artifact);
      if (result) answered.add(result.requestId);
    }
  }
  const activeInterrupts = raw.filter((item) => {
    const question = readWaiting(item, remoteId);
    return (
      !question ||
      (!answered.has(question.requestId) &&
        (run?.recordKind !== "run" ||
          run.logicalRunId === question.logicalRunId))
    );
  });
  const interrupt =
    activeInterrupts.length === 1 ? activeInterrupts[0] : undefined;
  const blocking = interrupt ? readWaiting(interrupt, remoteId) : undefined;
  const blocked = activeInterrupts.length > 0;
  const asynchronous =
    remoteId &&
    stream?.threadId === remoteId &&
    run?.recordKind === "run" &&
    !run.terminal
      ? items.flatMap((item) => {
          if (
            !item ||
            typeof item !== "object" ||
            !("name" in item) ||
            item.name !== "user_input" ||
            !("props" in item)
          )
            return [];
          const prompt = readUserInputPrompt(item.props);
          return prompt?.mode === "async" &&
            prompt.threadId === remoteId &&
            prompt.logicalRunId === run.logicalRunId &&
            !answered.has(prompt.requestId)
            ? [prompt]
            : [];
        })
      : [];
  const prompt = blocking || asynchronous[0];
  const interruptId = blocking ? interrupt?.id : undefined;
  const connectionKey = connection?.agentServerUrl ?? "";
  const requestStatus =
    stopState && stopState.requestId === prompt?.requestId
      ? stopState
      : undefined;
  const stopping = !!requestStatus && !requestStatus.error;
  function stopWaitingQuestion() {
    if (
      !blocking ||
      !connection ||
      !stream ||
      !interruptId ||
      ending.current === blocking.requestId
    )
      return;
    const { requestId, threadId } = blocking;
    ending.current = requestId;
    setStopState({ requestId });
    void (async () => {
      try {
        const snapshot = await stream.client.threads.getState(threadId);
        const checkpointId = snapshot.checkpoint?.checkpoint_id;
        if (!checkpointId) throw new Error("questionStale");
        const result = await createPluginAgentClient(connection).endTask({
          threadId,
          checkpointId,
          interruptIds: [interruptId],
          requestId,
        });
        if (result.status === "externalResultUnknown")
          throw new Error("resultUnknown");
        await refresh?.();
      } catch {
        if (ending.current === requestId)
          setStopState({ requestId, error: "结束任务未确认，可以重试。" });
      } finally {
        if (ending.current === requestId) ending.current = null;
      }
    })();
  }
  return (
    <div className={prompt ? "flex flex-col" : "contents"}>
      {prompt && (
        <BoundQuestion
          key={connectionKey + "/" + prompt.threadId + "/" + prompt.requestId}
          prompt={prompt}
          drafts={drafts}
          stopping={stopping}
          stopError={requestStatus?.error}
          enabled={
            prompt.mode === "blocking" ||
            (!!connection &&
              run?.recordKind === "run" &&
              !!run.canSteer &&
              !blocked)
          }
          send={async (result, messageId, signal) => {
            const response = { requestId: prompt.requestId, messageId, result };
            if (prompt.mode === "async") {
              if (!connection) throw new Error("questionUnavailable");
              await submitUserInputReply(
                connection,
                prompt.threadId,
                {
                  kind: "user_input_reply",
                  expectedLogicalTurnId: prompt.logicalRunId,
                  ...response,
                },
                signal,
              );
            } else if (interruptId) {
              await respond(response, { interruptId, namespace: [] });
            }
          }}
        />
      )}
      <ComposerLayoutContext.Provider
        value={{
          compact: !!prompt,
          waiting: blocking
            ? {
                stopping,
                onStop:
                  connection && stream && interruptId
                    ? stopWaitingQuestion
                    : undefined,
              }
            : undefined,
        }}
      >
        {children}
      </ComposerLayoutContext.Provider>
    </div>
  );
}
