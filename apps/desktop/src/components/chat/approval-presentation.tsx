"use client";

import {
  useEffect,
  useLayoutEffect,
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
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import { useThreadLoading } from "@/components/chat/thread-loading-context";
import { useEndTaskRecovery } from "@/hooks/use-end-task-recovery";
import {
  buildApprovalResponse,
  parseApprovalInterrupt,
  type ApprovalInterrupt,
  type ApprovalOptionId,
} from "@/lib/agent-server/approval-contract";

import type {
  EndTaskRequest,
  EndTaskResult,
  EndTaskState,
} from "@/lib/plugins/agent-client";

export type ApprovalTaskRuntime = {
  readonly endTask: (request: EndTaskRequest) => Promise<EndTaskResult>;
  readonly readEndTask?: (
    threadId: string,
    signal?: AbortSignal,
  ) => Promise<EndTaskState>;
  readonly refresh: () => Promise<void>;
};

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
  const raw = useLangChainInterrupts();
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
  const [heldEnd, setHeldEnd] = useState<{
    threadId: string;
    runtime: ApprovalTaskRuntime;
    request: EndTaskRequest;
    interrupts: readonly ApprovalInterrupt[];
  } | null>(null);
  const [scope, setScope] = useState({ threadId, taskRuntime, revision: 0 });
  // A connection/Thread transition ends this component-local request lifetime.
  if (scope.threadId !== threadId || scope.taskRuntime !== taskRuntime) {
    setScope({ threadId, taskRuntime, revision: scope.revision + 1 });
    setHeldEnd(null);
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
  const held =
    heldEnd?.threadId === threadId && heldEnd.runtime === taskRuntime
      ? heldEnd
      : null;
  const currentInterrupts =
    held?.interrupts ?? (raw.length ? parseCurrentInterrupts(raw) : []);
  const invalidInterrupts =
    !held && raw.length > 0 && currentInterrupts === null;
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
    if ((running || streamLoading) && !held) {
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
      held ||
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
    held,
    endBlocksReconciliation,
    recovered,
    checkpointRevision,
    reportApproval,
    coordinating,
    hasLoadingContext,
    invalidInterrupts,
  ]);
  if (
    !held &&
    staleCheckpoint &&
    staleCheckpoint.threadId === threadId &&
    staleCheckpoint.remoteId === remoteId &&
    staleCheckpoint.runtime === taskRuntime &&
    staleCheckpoint.userMessageId === userMessageId &&
    staleCheckpoint.key === interruptKey
  )
    return threadLoading ? null : <p role="status">正在同步当前任务的审批…</p>;
  // Read the existing owner once after Thread hydration. This local readback is
  // neither a task store nor execution evidence and never dispatches a POST.
  if (
    !held &&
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
      return threadLoading ? null : <p role="status">正在读取任务状态…</p>;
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
      return (
        <ApprovalChoices
          key={JSON.stringify([
            scope.revision,
            threadId,
            recovered.continuation.requestId,
          ])}
          interrupts={[]}
          taskRuntime={taskRuntime}
          heldRequest={recovered.continuation}
          recoveredRequest={recovered.continuation}
          holdRequest={() => {}}
          releaseRequest={() =>
            recovery.confirmEnded(recovered.continuation!.requestId)
          }
        />
      );
    // An old ended intent is not the state of a later logical Run. The official
    // current interrupts remain authoritative; do not refresh repeatedly here.
  }
  if (raw.length === 0 && !held)
    return (
      <>
        {Boolean(runError) &&
          (!threadLoading || threadLoading.state.phase === "ready") &&
          !loading &&
          !running &&
          !streamLoading && (
            <p role="alert">
              {runError instanceof Error &&
              runError.message === "409: leaseExpired"
                ? "插件连接状态已过期，当前请求未完成。请先核实连接与任务状态，不要重复提交工程操作。"
                : "运行请求失败，请先核实任务状态；工程结果未知时不要重复操作。"}
            </p>
          )}
        {children}
      </>
    );
  if (loading && !held)
    return threadLoading ? null : <p role="status">正在加载对话…</p>;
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
      visible={!threadLoading || !(running || streamLoading) || Boolean(held)}
      taskRuntime={taskRuntime}
      heldRequest={held?.request}
      holdRequest={(request) => {
        if (taskRuntime)
          setHeldEnd({ threadId, runtime: taskRuntime, request, interrupts });
      }}
      releaseRequest={() => setHeldEnd(null)}
    />
  );
  if (!threadLoading) return choices;
  const activeRun = (running || streamLoading) && !held;
  return (
    <>
      <div hidden={activeRun}>{choices}</div>
      {activeRun ? children : null}
    </>
  );
}

function ApprovalChoices({
  visible = true,
  interrupts,
  taskRuntime,
  heldRequest,
  recoveredRequest,
  holdRequest,
  releaseRequest,
}: {
  visible?: boolean;
  interrupts: readonly ApprovalInterrupt[];
  taskRuntime?: ApprovalTaskRuntime;
  heldRequest?: EndTaskRequest;
  recoveredRequest?: EndTaskRequest;
  holdRequest: (request: EndTaskRequest) => void;
  releaseRequest: () => void;
}) {
  const [dialogOpen, setDialogOpen] = useState(true);
  const stream = useLangChainStream();
  const remoteId = useAuiState((s) => s.threadListItem.remoteId);
  const currentIdentity = useRef({
    taskRuntime,
    remoteId,
    threadId: stream?.threadId,
  });
  const streamThreadId = stream?.threadId;
  useLayoutEffect(() => {
    currentIdentity.current = {
      taskRuntime,
      remoteId,
      threadId: streamThreadId,
    };
  }, [taskRuntime, remoteId, streamThreadId]);
  const respond = useLangChainRespond();
  const respondAll = useLangChainRespondAll();
  const [selections, setSelections] = useState<
    ReadonlyMap<string, ApprovalOptionId>
  >(new Map());
  const [pending, setPending] = useState(Boolean(recoveredRequest));
  const [failed, setFailed] = useState(false);
  const [endState, setEndState] = useState<
    | "submitting"
    | "ending"
    | "unknown"
    | "stale"
    | "refreshing"
    | "refreshFailed"
    | null
  >(recoveredRequest ? "ending" : null);
  const endRequest = useRef<EndTaskRequest | null>(recoveredRequest ?? null);
  const requestRuntime = useRef<ApprovalTaskRuntime | undefined>(
    recoveredRequest ? taskRuntime : undefined,
  );
  const continuing = useRef(false);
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
    setFailed(false);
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
      if (interrupts.length === 1) {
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
    } catch {
      if (!mounted.current) return;
      submitted.current = false;
      setPending(false);
      setFailed(true);
    }
  }

  function isCurrentEnd(runtime: ApprovalTaskRuntime, threadId: string) {
    return (
      mounted.current &&
      currentIdentity.current.taskRuntime === runtime &&
      currentIdentity.current.remoteId === threadId &&
      currentIdentity.current.threadId === threadId
    );
  }

  async function refreshEnded(
    request: EndTaskRequest,
    runtime: ApprovalTaskRuntime,
  ) {
    if (!isCurrentEnd(runtime, request.threadId)) return;
    setEndState("refreshing");
    try {
      await runtime.refresh();
      if (isCurrentEnd(runtime, request.threadId)) releaseRequest();
    } catch {
      if (isCurrentEnd(runtime, request.threadId)) setEndState("refreshFailed");
    }
  }

  async function dispatchEnd(
    request: EndTaskRequest,
    runtime: ApprovalTaskRuntime,
  ) {
    continuing.current = true;
    setEndState("submitting");
    try {
      const result = await runtime.endTask(request);
      if (!isCurrentEnd(runtime, request.threadId)) return;
      if (result.status === "ended") await refreshEnded(request, runtime);
      else
        setEndState(
          result.status === "externalResultUnknown" ? "unknown" : "ending",
        );
    } catch {
      // A lost response may follow mutation; never offer a replay for unknown results.
      if (isCurrentEnd(runtime, request.threadId)) setEndState("unknown");
    } finally {
      continuing.current = false;
    }
  }

  async function continueEnd() {
    const request = endRequest.current;
    if (
      endState !== "ending" ||
      continuing.current ||
      !request ||
      heldRequest !== request ||
      !taskRuntime ||
      requestRuntime.current !== taskRuntime ||
      !isCurrentEnd(taskRuntime, request.threadId)
    )
      return;
    await dispatchEnd(request, taskRuntime);
  }

  async function endTask() {
    if (
      submitted.current ||
      !mounted.current ||
      !taskRuntime ||
      !stream?.threadId ||
      remoteId !== stream.threadId
    )
      return;
    submitted.current = true;
    setPending(true);
    setFailed(false);
    setEndState("submitting");
    const threadId = stream.threadId;
    const interruptIds = interrupts.map((item) => item.interruptId).sort();
    try {
      // Read once through the official SDK; never infer a checkpoint from messages.
      const state = await stream.client.threads.getState(threadId);
      if (!isCurrentEnd(taskRuntime, threadId)) return;
      const currentIds = state.tasks
        .flatMap((task) => task.interrupts ?? [])
        .map((item) => item.id);
      const uniqueIds = [...new Set(currentIds)].sort();
      const checkpointId = state.checkpoint?.checkpoint_id;
      if (
        !checkpointId ||
        currentIds.length !== uniqueIds.length ||
        JSON.stringify(uniqueIds) !== JSON.stringify(interruptIds)
      ) {
        submitted.current = false;
        setPending(false);
        setEndState("stale");
        return;
      }
      const request = {
        threadId,
        checkpointId,
        interruptIds,
        requestId: crypto.randomUUID(),
      };
      endRequest.current = request;
      requestRuntime.current = taskRuntime;
      // Local in-flight intent only: keep the existing presentation mounted even
      // when END has removed interrupts but resource settlement is still ending.
      holdRequest(request);
      await dispatchEnd(request, taskRuntime);
    } catch {
      if (!isCurrentEnd(taskRuntime, threadId)) return;
      submitted.current = false;
      setPending(false);
      setEndState("stale");
    }
  }

  function choose(id: string, call: string, option: ApprovalOptionId) {
    if (submitted.current) return;
    const next = new Map(selections).set(selectionKey(id, call), option);
    setSelections(next);
    if (total === 1) void submit(next);
  }

  return (
    <>
      <Dialog open={visible && dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent showCloseButton={false} className="sm:max-w-xl">
          <DialogHeader>
            <DialogTitle>审批工具操作</DialogTitle>
            <DialogDescription>
              请确认以下操作。关闭此窗口会保留待审批状态。
            </DialogDescription>
          </DialogHeader>
          <section
            aria-label="待确认的操作"
            className="mx-auto flex max-h-[65vh] w-full max-w-(--composer-max-width) flex-col gap-3 overflow-y-auto p-1"
          >
            {interrupts.flatMap((item) =>
              item.payload.actions.map((action) => {
                const selected = selections.get(
                  selectionKey(item.interruptId, action.tool_call_id),
                );
                return (
                  <ApprovalCard
                    key={selectionKey(item.interruptId, action.tool_call_id)}
                    className="max-w-none"
                    state="request"
                    title={action.display.title}
                    subtitle={action.reason}
                    command={[action.display.summary, action.display.detail]
                      .filter(Boolean)
                      .join(" — ")}
                    disabled={pending}
                    selectedOption={selected === "thread" ? "always" : selected}
                    labels={{
                      deny: "拒绝",
                      once: "允许一次",
                      always: `在本对话中允许：${action.grant_descriptor?.display ?? ""}`,
                    }}
                    onDeny={() =>
                      choose(item.interruptId, action.tool_call_id, "deny")
                    }
                    onAllowOnce={
                      action.allowed_options.includes("once")
                        ? () =>
                            choose(
                              item.interruptId,
                              action.tool_call_id,
                              "once",
                            )
                        : undefined
                    }
                    onAlwaysAllow={
                      action.allowed_options.includes("thread") &&
                      action.grant_descriptor
                        ? () =>
                            choose(
                              item.interruptId,
                              action.tool_call_id,
                              "thread",
                            )
                        : undefined
                    }
                  />
                );
              }),
            )}
            {total > 1 && selections.size === total && (
              <Button
                disabled={pending}
                onClick={() => void submit(selections)}
              >
                提交审批决定
              </Button>
            )}
            {taskRuntime && (
              <Button
                type="button"
                variant="outline"
                disabled={pending || !stream?.threadId}
                onClick={() => void endTask()}
              >
                结束任务
              </Button>
            )}
            {endState === "ending" && heldRequest && (
              <Button
                type="button"
                variant="outline"
                onClick={() => void continueEnd()}
              >
                继续结束任务
              </Button>
            )}
            {endState === "refreshFailed" && heldRequest && taskRuntime && (
              <Button
                type="button"
                variant="outline"
                onClick={() => void refreshEnded(heldRequest, taskRuntime)}
              >
                重新加载任务状态
              </Button>
            )}
            {endState === "stale" && (
              <p role="alert">
                当前任务状态已变化或无法读取，请重新打开此对话后核实。
              </p>
            )}
            {endState && endState !== "stale" && (
              <p role="status" aria-live="polite">
                {endState === "unknown"
                  ? "任务结束结果待核实，请重新打开此对话核实；不要重复提交结束请求。"
                  : endState === "ending"
                    ? "结束请求已接受，资源尚未结清；可继续结束任务。"
                    : endState === "refreshFailed"
                      ? "任务已结束，但状态加载失败；请重新加载任务状态。"
                      : "正在结束任务，请等待权威状态确认…"}
              </p>
            )}
            {pending && !endState && (
              <p role="status" aria-live="polite">
                正在提交审批决定…
              </p>
            )}
            {failed && (
              <p role="alert" aria-live="polite">
                审批提交失败，请重试；如果仍无法提交，请重新打开此对话。
              </p>
            )}
          </section>
          <Button
            type="button"
            variant="ghost"
            onClick={() => setDialogOpen(false)}
          >
            稍后处理
          </Button>
        </DialogContent>
      </Dialog>
      {visible && !dialogOpen && (
        <Button
          type="button"
          variant="outline"
          onClick={() => setDialogOpen(true)}
        >
          查看待审批操作
        </Button>
      )}
    </>
  );
}
