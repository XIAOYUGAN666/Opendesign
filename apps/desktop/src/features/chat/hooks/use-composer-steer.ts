"use client";

import { useAui, useAuiState } from "@assistant-ui/react";
import { useCallback, useLayoutEffect, useRef, useState } from "react";

export type ComposerSteerTarget = {
  threadId: string;
  logicalTurnId: string;

  send: (messageId: string, text: string, signal: AbortSignal) => Promise<void>;
};

type DraftAttempt = {
  target: ComposerSteerTarget;
  text: string;
  revision: number;
  id: string;
};

export function useComposerSteer(
  target: ComposerSteerTarget | undefined,
  sendDisabledReason?: string,
) {
  const aui = useAui();
  const revision = useRef(0);
  const latestTarget = useRef(target);
  const waiting = useRef<AbortController | null>(null);
  const priorAttempt = useRef<DraftAttempt | null>(null);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string>();
  const draft = useAuiState((state) => state.composer.text);
  const attachments = useAuiState((state) => state.composer.attachments.length);
  const quote = useAuiState((state) => state.composer.quote);
  const reason =
    sendDisabledReason ??
    (!target ? "当前轮暂不可补充。" : undefined) ??
    (attachments || quote
      ? "本轮补充支持文字。附件和引用会留在草稿。"
      : undefined);

  useLayoutEffect(() => {
    latestTarget.current = target;
    return () => waiting.current?.abort();
  }, [target]);

  const markEdited = () => {
    revision.current += 1;
    setMessage(undefined);
  };

  const submit = useCallback(() => {
    if (
      !target ||
      reason ||
      waiting.current ||
      aui.threadListItem.getState().remoteId !== target.threadId
    )
      return;
    const current = aui.thread.composer().getState();
    if (!current.text.trim() || current.attachments.length || current.quote)
      return;
    let attempt = priorAttempt.current;
    if (
      !attempt ||
      attempt.target !== target ||
      attempt.revision !== revision.current ||
      attempt.text !== current.text
    ) {
      attempt = {
        target,
        text: current.text,
        revision: revision.current,
        id: crypto.randomUUID(),
      };
      priorAttempt.current = attempt;
    }
    const submitted = attempt;
    const controller = new AbortController();
    waiting.current = controller;
    setPending(true);
    setMessage(undefined);
    void target
      .send(submitted.id, submitted.text, controller.signal)
      .then(() => {
        const composer = aui.thread.composer();
        const next = composer.getState();
        if (
          !controller.signal.aborted &&
          latestTarget.current === target &&
          aui.threadListItem.getState().remoteId === target.threadId &&
          revision.current === submitted.revision &&
          next.text === submitted.text &&
          !next.attachments.length &&
          !next.quote
        ) {
          composer.setText("");
        }
        if (priorAttempt.current === submitted) priorAttempt.current = null;
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted || latestTarget.current !== target)
          return;
        const category =
          error && typeof error === "object" && "category" in error
            ? error.category
            : undefined;
        setMessage(
          category === "steerStaleTurn"
            ? "当前轮已变化，草稿已保留。"
            : "补充未确认，草稿已保留。",
        );
      })
      .finally(() => {
        if (waiting.current === controller) {
          waiting.current = null;
          setPending(false);
        }
      });
  }, [aui, reason, target]);

  const hasSupplement = Boolean(draft.trim()) && !reason;
  return {
    canSubmit: hasSupplement && !pending,
    markEdited,
    message,
    pending,
    reason,
    showAction: hasSupplement || pending,
    submit,
  };
}
