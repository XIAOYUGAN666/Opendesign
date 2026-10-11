"use client";

import { useEffect, useRef, useState, type PropsWithChildren } from "react";
import { useAuiState, type ThreadMessage } from "@assistant-ui/react";
import {
  useLangChainInterrupts,
  useLangChainRespond,
  useLangChainRespondAll,
} from "@assistant-ui/react-langchain";
import { ApprovalCard } from "@/components/assistant-ui/elements/approval-card";
import { Button } from "@/components/ui/button";
import {
  buildApprovalResponse,
  parseApprovalInterrupt,
  type ApprovalInterrupt,
  type ApprovalOptionId,
} from "@/lib/agent-server/approval-contract";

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
  historyReadOnly = false,
}: PropsWithChildren<{ historyReadOnly?: boolean }>) {
  const raw = useLangChainInterrupts();
  const threadId = useAuiState((s) => s.threadListItem.id);
  const loading = useAuiState((s) => s.thread.isLoading);
  if (raw.length === 0) return children;
  if (loading) return <p role="status">正在加载对话…</p>;
  if (historyReadOnly)
    return (
      <p role="status">此对话仅供查看，待审批的旧运行不能在当前版本继续。</p>
    );
  const interrupts = parseCurrentInterrupts(raw);
  if (!interrupts)
    return <p role="status">当前审批信息不可用，请重新打开此对话。</p>;
  // A remount discards presentation-only choices when the authoritative set changes.
  return (
    <ApprovalChoices
      key={JSON.stringify([threadId, interrupts])}
      interrupts={interrupts}
    />
  );
}

function ApprovalChoices({
  interrupts,
}: {
  interrupts: readonly ApprovalInterrupt[];
}) {
  const respond = useLangChainRespond();
  const respondAll = useLangChainRespondAll();
  const [selections, setSelections] = useState<
    ReadonlyMap<string, ApprovalOptionId>
  >(new Map());
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);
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

  function choose(id: string, call: string, option: ApprovalOptionId) {
    if (submitted.current) return;
    const next = new Map(selections).set(selectionKey(id, call), option);
    setSelections(next);
    if (total === 1) void submit(next);
  }

  return (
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
                  ? () => choose(item.interruptId, action.tool_call_id, "once")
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
          );
        }),
      )}
      {total > 1 && selections.size === total && (
        <Button disabled={pending} onClick={() => void submit(selections)}>
          提交审批决定
        </Button>
      )}
      {pending && (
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
  );
}
