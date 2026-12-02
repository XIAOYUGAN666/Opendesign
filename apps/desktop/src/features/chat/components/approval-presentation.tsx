"use client";

import { isUserInputInterrupt } from "./user-input-presentation";

import { toast } from "@/components/ui/toast";

import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";
import { useAuiState, type ThreadMessage } from "@assistant-ui/react";
import {
  useLangChainError,
  useLangChainInterrupts,
  useLangChainRespond,
  useLangChainRespondAll,
  useLangChainStream,
} from "@assistant-ui/react-langchain";
import { ApprovalCard } from "@/components/assistant-ui/elements/approval-card";
import { Button } from "@/components/ui/button";
import { useTaskIndex } from "./task-presentation";
import { subagentApprovalInterrupts } from "@/features/plugins/agent-client";
import { Skeleton } from "@/components/ui/skeleton";
import { useThreadLoading } from "@/features/chat/components/thread-loading-context";
import { useEndTaskRecovery } from "@/features/chat/hooks/use-end-task-recovery";
import {
  buildApprovalResponse,
  parseApprovalInterrupt,
  type ApprovalInterrupt,
  type ApprovalOptionId,
} from "@/features/chat/approval-contract";

import type {
  EndTaskRequest,
  EndTaskResult,
  EndTaskState,
} from "@/features/plugins/agent-client";

export type ApprovalTaskRuntime = {
  readonly endTask: (request: EndTaskRequest) => Promise<EndTaskResult>;
  readonly readEndTask?: (
    threadId: string,
    signal?: AbortSignal,
  ) => Promise<EndTaskState>;
  readonly refresh: () => Promise<void>;
};

function ApprovalLoading() {
  return (
    <div role="status" aria-label="正在读取审批状态" aria-busy="true">
      <Skeleton className="h-32 w-full" />
    </div>
  );
}

function parseCurrentInterrupts(
  raw: readonly { readonly id?: string; readonly value?: unknown }[],
): ApprovalInterrupt[] | null {
  const interrupts: ApprovalInterrupt[] = [];
  for (const item of raw) {
    const parsed = parseApprovalInterrupt(item);
    if (
      parsed.status !== "valid" ||
      interrupts.some(
        (entry) => entry.interruptId === parsed.interrupt.interruptId,
      )
    )
      return null;
    interrupts.push(parsed.interrupt);
  }
  return interrupts;
}

// UI action ownership only: identities come from actual interrupts and native parts.
export function getOwnedApprovalToolCallIds(
  raw: readonly { readonly id?: string; readonly value?: unknown }[],
  messages: readonly ThreadMessage[],
): ReadonlySet<string> {
  const parsed = parseCurrentInterrupts(raw);
  const owned = new Set(
    parsed?.flatMap((item) =>
      item.payload.actions.map((action) => action.tool_call_id),
    ) ?? [],
  );
  if (owned.size === 0) return owned;
  function visit(messages: readonly ThreadMessage[]): boolean {
    let containsOwner = false;
    for (const message of messages)
      for (const part of message.content) {
        if (part.type !== "tool-call") continue;
        const childOwned = part.messages ? visit(part.messages) : false;
        if (childOwned) owned.add(part.toolCallId);
        containsOwner ||= childOwned || owned.has(part.toolCallId);
      }
    return containsOwner;
  }
  visit(messages);
  return owned;
}

export function ApprovalPresentation({
  children,
  taskRuntime,
}: PropsWithChildren<{ taskRuntime?: ApprovalTaskRuntime }>) {
  const allInterrupts = useLangChainInterrupts();
  const currentRemoteId = useAuiState((s) => s.threadListItem.remoteId);
  const raw = useMemo(
    () =>
      allInterrupts.filter(
        (item) => !isUserInputInterrupt(item, currentRemoteId),
      ),
    [allInterrupts, currentRemoteId],
  );
  const threadId = useAuiState((s) => s.threadListItem.id);
  const loading = useAuiState((s) => s.thread.isLoading);
  const running = useAuiState((s) => s.thread.isRunning);
  const userMessageId = useAuiState(
    (s) =>
      s.thread.messages.filter((message) => message.role === "user").at(-1)?.id,
  );
  const composerEmpty = useAuiState((s) => s.composer.isEmpty);
  const remoteId = useAuiState((s) => s.threadListItem.remoteId);
  const stream = useLangChainStream();
  const streamThreadId = stream?.threadId;
  const streamClient = stream?.client;
  const streamLoading = stream?.isLoading ?? false;
  const runError = useLangChainError();
  const failedResume = useRef<{
    threadId: string;
    runtime: ApprovalTaskRuntime | undefined;
    userMessageId: string | undefined;
    hadPending: boolean;
    handledError: unknown;
  }>({
    threadId,
    runtime: taskRuntime,
    userMessageId,
    hadPending: false,
    handledError: undefined,
  });
  useLayoutEffect(() => {
    if (
      failedResume.current.threadId !== threadId ||
      failedResume.current.runtime !== taskRuntime
    )
      failedResume.current = {
        threadId,
        runtime: taskRuntime,
        userMessageId,
        hadPending: false,
        handledError: undefined,
      };
    if (failedResume.current.userMessageId !== userMessageId) {
      // A new official user message retires the previous approval attempt,
      // even if a failed send later rolls that optimistic message back.
      failedResume.current.userMessageId = userMessageId;
      failedResume.current.hadPending = false;
      failedResume.current.handledError = runError;
    }
    if (raw.length > 0) failedResume.current.hadPending = true;
  }, [threadId, taskRuntime, userMessageId, runError, raw.length]);
  const [scope, setScope] = useState({ threadId, taskRuntime, revision: 0 });
  // A connection/Thread transition ends this component-local request lifetime.
  if (scope.threadId !== threadId || scope.taskRuntime !== taskRuntime) {
    setScope({ threadId, taskRuntime, revision: scope.revision + 1 });
  }
  const [readRevision, setReadRevision] = useState(0);
  const threadLoading = useThreadLoading();
  const standaloneRecovery = useEndTaskRecovery({
    threadId,
    remoteId,
    taskRuntime,
    revision: readRevision,
    enabled: !threadLoading,
  });
  const recovery = threadLoading?.recovery ?? standaloneRecovery;
  const currentInterrupts = raw.length ? parseCurrentInterrupts(raw) : [];
  const invalidInterrupts = raw.length > 0 && currentInterrupts === null;
  const recovered = recovery.state;
  const interruptKey = JSON.stringify(raw.map((item) => item.id).sort());
  const endBlocksReconciliation =
    recovered === "loading" ||
    recovered === "failed" ||
    Boolean(recovered?.continuation) ||
    recovered?.result?.status === "externalResultUnknown";
  const checkpointRead = useRef<{
    threadId: string;
    remoteId: string;
    runtime: ApprovalTaskRuntime;
    key: string;
    error: unknown;
    userMessageId: string | undefined;
    revision: number;
  } | null>(null);
  const [staleCheckpoint, setStaleCheckpoint] =
    useState<typeof checkpointRead.current>(null);
  const reportApproval = threadLoading?.reportApproval;
  const checkpointRevision = threadLoading?.attempt ?? 0;
  const coordinating = Boolean(
    threadLoading?.requiresRecovery && threadLoading.state.phase !== "ready",
  );
  const hasLoadingContext = threadLoading !== null;
  useEffect(() => {
    const report = (phase: "loading" | "ready" | "failed") => {
      if (coordinating) reportApproval?.(threadId, phase);
    };
    const recoverCleared = Boolean(
      interruptKey === "[]" &&
      runError &&
      failedResume.current.hadPending &&
      failedResume.current.handledError !== runError,
    );
    if (loading || (remoteId && remoteId !== streamThreadId)) {
      report("loading");
      return;
    }
    if (running || streamLoading) {
      // The official running runtime is already a usable state. Its interrupt
      // projection can lag a new run; loading must not wait for that run to end.
      report("ready");
      return;
    }
    if (invalidInterrupts) {
      report("failed");
      return;
    }
    if (interruptKey === "[]" && !recoverCleared) {
      checkpointRead.current = null;
      report("ready");
      return;
    }
    if (
      running ||
      streamLoading ||
      (!composerEmpty && !coordinating) ||
      endBlocksReconciliation ||
      !taskRuntime ||
      !streamClient ||
      !remoteId ||
      remoteId !== streamThreadId
    ) {
      report(
        recovered === "failed"
          ? "failed"
          : recovered === "loading"
            ? "loading"
            : "ready",
      );
      return;
    }
    const previous = checkpointRead.current;
    if (
      previous?.threadId === threadId &&
      previous.remoteId === remoteId &&
      previous.runtime === taskRuntime &&
      previous.key === interruptKey &&
      previous.error === runError &&
      previous.userMessageId === userMessageId &&
      previous.revision === checkpointRevision
    )
      return;
    const identity = {
      threadId,
      remoteId,
      runtime: taskRuntime,
      key: interruptKey,
      error: runError,
      userMessageId,
      revision: checkpointRevision,
    };
    checkpointRead.current = identity;
    report("loading");
    let current = true;
    let settled = false;
    const refreshProjection = () => {
      checkpointRead.current = null;
      void taskRuntime.refresh().then(
        () => {
          // Only the subsequent matching projection proves recovery complete.
          if (current) report("loading");
        },
        () => {
          if (current) report("failed");
        },
      );
    };
    // Reconcile replayed or optimistically cleared approvals through one official
    // read. A matching current approval must retain its submission error and UI;
    // rebuilding that Runtime would erase the failure without resolving it.
    void streamClient.threads.getState(remoteId).then(
      (state) => {
        settled = true;
        if (!current || checkpointRead.current !== identity) return;
        setStaleCheckpoint(null);
        const values = state.values;
        const messages =
          values && !Array.isArray(values) ? values.messages : undefined;
        if (userMessageId && Array.isArray(messages)) {
          const latestUserMessage = messages.findLast(
            (message) => message?.type === "human" || message?.role === "user",
          );
          // A newly submitted turn can still read the previous turn's terminal
          // checkpoint while its own Run starts. That older snapshot must not
          // dispose the current official stream before its approval arrives.
          if (latestUserMessage?.id !== userMessageId) {
            if (coordinating && hasLoadingContext) {
              // Initial restoration can hold an older visited projection.
              // Its provider refreshes the official controller in place.
              refreshProjection();
              return;
            }
            setStaleCheckpoint(identity);
            report("failed");
            return;
          }
        }
        if (runError) failedResume.current.handledError = runError;
        const ids = state.tasks
          .flatMap((task) => task.interrupts ?? [])
          .map((item) => item.id);
        if (
          recoverCleared ||
          JSON.stringify([...new Set(ids)].sort()) !== interruptKey
        ) {
          if (
            (!composerEmpty || running || streamLoading) &&
            !hasLoadingContext
          ) {
            // A checkpoint mismatch cannot justify replacing a runtime that
            // owns a draft or active run. Coordinated runtimes supply an
            // in-place official refresh; standalone callers cannot assume it.
            setStaleCheckpoint(identity);
            report("failed");
            return;
          }
          refreshProjection();
        } else report("ready");
      },
      () => {
        settled = true;
        if (current && checkpointRead.current === identity) report("failed");
      }, // An unavailable read cannot discard an approval.
    );
    return () => {
      current = false;
      if (!settled && checkpointRead.current === identity)
        checkpointRead.current = null;
    };
  }, [
    threadId,
    remoteId,
    streamThreadId,
    streamClient,
    taskRuntime,
    interruptKey,
    userMessageId,
    runError,
    loading,
    running,
    streamLoading,
    composerEmpty,
    endBlocksReconciliation,
    recovered,
    checkpointRevision,
    reportApproval,
    coordinating,
    hasLoadingContext,
    invalidInterrupts,
  ]);
  if (
    staleCheckpoint &&
    staleCheckpoint.threadId === threadId &&
    staleCheckpoint.remoteId === remoteId &&
    staleCheckpoint.runtime === taskRuntime &&
    staleCheckpoint.userMessageId === userMessageId &&
    staleCheckpoint.key === interruptKey
  )
    return threadLoading ? null : <ApprovalLoading />;
  // Read the existing owner once after Thread hydration. This local readback is
  // neither a task store nor execution evidence and never dispatches a POST.
  if (
    taskRuntime?.readEndTask &&
    remoteId &&
    (!threadLoading ||
      threadLoading.requiresRecovery ||
      (typeof recovered === "object" && recovered !== null))
  ) {
    if (
      loading ||
      !remoteId ||
      remoteId !== streamThreadId ||
      !recovered ||
      recovered === "loading"
    )
      return threadLoading ? null : <ApprovalLoading />;
    if (recovered === "failed")
      return threadLoading ? null : (
        <section aria-label="任务状态">
          <p role="alert">任务状态读取失败，请核实后继续。</p>
          <Button
            onClick={() => {
              setReadRevision((value) => value + 1);
            }}
          >
            重新读取任务状态
          </Button>
        </section>
      );
    if (recovered.result?.status === "externalResultUnknown")
      return (
        <p role="status">
          任务结束结果待核实，请核实外部结果；不要重复提交结束请求。
        </p>
      );
    if (recovered.result?.status === "ending" && recovered.continuation)
      return <p role="status">任务结束请求仍在结算，请先核实任务状态。</p>;
    // An old ended intent is not the state of a later logical Run. The official
    // current interrupts remain authoritative; do not refresh repeatedly here.
  }
  if (raw.length === 0) return children;
  if (loading) return threadLoading ? null : <ApprovalLoading />;
  const interrupts = currentInterrupts;
  if (!interrupts)
    return coordinating ? null : (
      <p role="alert">当前审批信息不可用，请重新打开此对话。</p>
    );
  // A remount discards presentation-only choices when the authoritative set changes.
  const choices = (
    <ApprovalChoices
      key={JSON.stringify([scope.revision, threadId, interrupts])}
      interrupts={interrupts}
      visible={!threadLoading || !(running || streamLoading)}
    />
  );
  if (!threadLoading) return choices;
  const activeRun = running || streamLoading;
  return (
    <>
      <div hidden={activeRun}>{choices}</div>
      {activeRun ? children : null}
    </>
  );
}

export function DelegatedApprovals({ children }: PropsWithChildren) {
  const { entries, client, refresh } = useTaskIndex();
  const stream = useLangChainStream();
  const rootPending = useLangChainInterrupts().length > 0;
  const parent = stream?.threadId;
  const waiting = entries.flatMap(({ delegated }) =>
    delegated?.status === "waiting" && delegated.runId
      ? [
          {
            id: delegated.id,
            run: delegated.runId,
            logicalTurnId: delegated.logicalTurnId,
            label: `${delegated.roleName} · ${delegated.taskName}`,
          },
        ]
      : [],
  );
  const key = JSON.stringify(waiting);
  const [recovered, setRecovered] = useState<{
    key: string;
    parent: string;
    client: NonNullable<ReturnType<typeof useTaskIndex>["client"]>;
    details: readonly {
      id: string;
      run: string;
      label: string;
      interrupts: ApprovalInterrupt[];
    }[];
  }>();
  useEffect(() => {
    if (!parent || !client) return;
    const targets = JSON.parse(key) as typeof waiting;
    if (!targets.length) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const read = async () => {
      const details = await Promise.all(
        targets.map(async (target) => {
          const detail = await client.detail(
            parent,
            target.id,
            controller.signal,
          );
          if (
            detail.task.id !== target.id ||
            detail.task.runId !== target.run ||
            (detail.task.logicalTurnId ?? null) !==
              (target.logicalTurnId ?? null)
          )
            return null;
          const interrupts = parseCurrentInterrupts(
            subagentApprovalInterrupts(detail),
          );
          return interrupts?.length
            ? { ...target, interrupts }
            : detail.task.supersededInterruptIds?.length
              ? { ...target, interrupts: [] }
              : null;
        }),
      ).catch(() => null);
      if (controller.signal.aborted) return;
      if (details && details.every((detail) => detail !== null)) {
        setRecovered({ key, parent, client, details });
      } else {
        refresh?.();
        timer = setTimeout(read, 1200);
      }
    };
    void read();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [client, key, parent, refresh]);
  if (rootPending || !waiting.length || !parent || !client) return children;
  if (
    recovered?.key !== key ||
    recovered.parent !== parent ||
    recovered.client !== client
  )
    return (
      <>
        <ApprovalLoading />
        {children}
      </>
    );
  return (
    <>
      <div className="flex max-h-[40vh] flex-col gap-3 overflow-auto">
        {recovered.details.map((task) =>
          task.interrupts.length ? (
            <ApprovalChoices
              key={`${task.id}:${task.run}`}
              sourceLabel={task.label}
              interrupts={task.interrupts}
              submitResponses={async (responses) => {
                try {
                  await client.approve(parent, task.id, {
                    runId: task.run,
                    responses: Object.fromEntries(
                      Object.entries(responses).map(([id, response]) => [
                        id,
                        {
                          ...response,
                          grant_requests: response.grant_requests ?? [],
                        },
                      ]),
                    ),
                  });
                } finally {
                  refresh?.();
                }
              }}
            />
          ) : (
            <p
              key={`${task.id}:${task.run}`}
              role="status"
              className="text-xs text-muted-foreground"
            >
              {task.label}的审批已被新指令替代。
            </p>
          ),
        )}
      </div>
      {children}
    </>
  );
}

function ApprovalChoices({
  visible = true,
  interrupts,
  sourceLabel,
  submitResponses,
}: {
  visible?: boolean;
  interrupts: readonly ApprovalInterrupt[];
  sourceLabel?: string;
  submitResponses?: (
    responses: Record<string, ReturnType<typeof buildApprovalResponse>>,
  ) => Promise<void>;
}) {
  const panelRef = useRef<HTMLElement>(null);
  useLayoutEffect(() => {
    if (visible && !submitResponses)
      panelRef.current?.focus({ preventScroll: true });
  }, [visible, submitResponses]);
  const respond = useLangChainRespond();
  const respondAll = useLangChainRespondAll();
  const [selections, setSelections] = useState<
    ReadonlyMap<string, ApprovalOptionId>
  >(new Map());
  const [pending, setPending] = useState(false);
  const [superseded, setSuperseded] = useState(false);
  const submitted = useRef(false);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const total = interrupts.reduce(
    (count, item) => count + item.payload.actions.length,
    0,
  );
  const selectionKey = (id: string, call: string) => JSON.stringify([id, call]);

  async function submit(choices: ReadonlyMap<string, ApprovalOptionId>) {
    if (submitted.current || !mounted.current) return;
    submitted.current = true;
    setPending(true);
    try {
      const responses = Object.fromEntries(
        interrupts.map((item) => [
          item.interruptId,
          buildApprovalResponse(
            item,
            new Map(
              item.payload.actions.map((action) => [
                action.tool_call_id,
                choices.get(
                  selectionKey(item.interruptId, action.tool_call_id),
                )!,
              ]),
            ),
          ),
        ]),
      );
      if (submitResponses) {
        await submitResponses(responses);
      } else if (interrupts.length === 1) {
        await respond(responses[interrupts[0]!.interruptId], {
          // Keep the public target explicit across SDK transport retries.
          interruptId: interrupts[0]!.interruptId,
          // ApprovalPolicyMiddleware interrupts are emitted by the root
          // graph. Pin the protocol namespace so a later approval in the
          // same Thread cannot reuse a stale SDK namespace projection.
          namespace: [],
        });
      } else {
        await respondAll(responses);
      }
      // Request completion is not execution evidence: runtime removal owns dismissal.
    } catch (error: unknown) {
      if (!mounted.current) return;
      if (
        error &&
        typeof error === "object" &&
        "category" in error &&
        error.category === "approvalSuperseded"
      ) {
        setSuperseded(true);
        return;
      }
      submitted.current = false;
      setPending(false);
      if (submitResponses) setSelections(new Map());
      toast.add({
        type: "error",
        title: "审批提交失败",
        description: "请重试。若仍无法提交，请重新打开此对话。",
      });
    }
  }

  function choose(id: string, call: string, option: ApprovalOptionId) {
    if (submitted.current) return;
    const next = new Map(selections).set(selectionKey(id, call), option);
    setSelections(next);
    // One ordered response only after every actual action has a decision.
    if (next.size === total) void submit(next);
  }
  if (!visible) return null;
  if (superseded)
    return (
      <p role="status" className="text-xs text-muted-foreground">
        审批已被新指令替代。
      </p>
    );
  return (
    <section
      ref={panelRef}
      tabIndex={-1}
      aria-label="待确认的操作"
      data-slot="approval-composer-panel"
      className="mx-auto flex max-h-[60vh] w-full min-w-0 max-w-(--composer-max-width) flex-col gap-3 overflow-y-auto overscroll-contain outline-none"
    >
      {interrupts.flatMap((item) =>
        item.payload.actions.map((action) => {
          const selected = selections.get(
            selectionKey(item.interruptId, action.tool_call_id),
          );
          if (submitResponses && selected) return null;
          return (
            <fieldset
              key={selectionKey(item.interruptId, action.tool_call_id)}
              disabled={pending}
              aria-busy={pending}
              className="m-0 min-w-0 border-0 p-0"
            >
              <ApprovalCard
                className="approval-composer-card max-w-none"
                state="request"
                title={action.display.title}
                subtitle={
                  sourceLabel
                    ? `${sourceLabel} — ${action.display.summary}`
                    : action.display.summary
                }
                command={action.display.detail ?? undefined}
                description={[
                  action.reason,
                  total > 1 && selected
                    ? `已选择：${selected === "deny" ? "拒绝" : selected === "once" ? "允许一次" : `在本对话中允许：${action.grant_descriptor?.display ?? ""}`}`
                    : undefined,
                ]
                  .filter(Boolean)
                  .join(" ")}
                denyLabel="拒绝"
                allowOnceLabel={
                  action.display.title === "申请权限" ? "允许" : "允许一次"
                }
                alwaysAllowLabel={`在本对话中允许：${action.grant_descriptor?.display ?? ""}`}
                onDeny={() =>
                  choose(item.interruptId, action.tool_call_id, "deny")
                }
                onAllowOnce={
                  action.allowed_options.includes("once")
                    ? () =>
                        choose(item.interruptId, action.tool_call_id, "once")
                    : undefined
                }
                onAlwaysAllow={
                  action.allowed_options.includes("thread") &&
                  action.grant_descriptor
                    ? () =>
                        choose(item.interruptId, action.tool_call_id, "thread")
                    : undefined
                }
              />
            </fieldset>
          );
        }),
      )}
      {pending && (
        <p role="status" aria-live="polite" className="sr-only">
          正在提交审批决定…
        </p>
      )}
    </section>
  );
}
