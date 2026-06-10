import { useEffect, useId, useState, type ReactNode } from "react";
import type { ToolCallStatus } from "@langchain/react";
import type { LucideIcon } from "lucide-react";
import {
  CheckCircle2,
  ChevronDown,
  Circle,
  Clock3,
  Loader2,
  Wrench,
  XCircle,
} from "lucide-react";

import {
  errorMessage,
  formatToolValue,
  normalizeToolOutput,
  type ToolCallSnapshot,
} from "../lib/toolCalls";
import { isRecord } from "../lib/values";
import type {
  InterruptView,
  MessageDerivedToolCall,
  ToolCallView,
} from "../types";
import "./tool-timeline.css";

type ToolUiState =
  | "pending"
  | "awaiting-approval"
  | "responded"
  | "running"
  | "completed"
  | "error"
  | "denied";

type ToolStateMeta = {
  ariaLabel: string;
  className: string;
  icon: LucideIcon;
  iconClassName?: string;
  label: string;
};

export type ToolApprovalControls = {
  activeInterrupt: InterruptView;
  approvalAllows: (decision: "approve" | "edit" | "reject") => boolean;
  isApprovalSubmitting: boolean;
  onRespondToApproval: (type: "approve" | "edit" | "reject") => void;
};

function cx(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}

function isMessageDerivedToolCall(toolCall: ToolCallView): toolCall is MessageDerivedToolCall {
  return (toolCall as { source?: unknown }).source === "message";
}

function isPromiseLike<T>(value: unknown): value is Promise<T> {
  return Boolean(value) && typeof (value as { then?: unknown }).then === "function";
}

function hasMeaningfulValue(value: unknown): boolean {
  if (value == null) {
    return false;
  }
  if (typeof value === "string") {
    return value.trim().length > 0;
  }
  if (Array.isArray(value)) {
    return value.length > 0;
  }
  if (typeof value === "object") {
    return Object.keys(value).length > 0;
  }
  return true;
}

function initialToolCallSnapshot(toolCall: ToolCallView): ToolCallSnapshot {
  if (isMessageDerivedToolCall(toolCall)) {
    return {
      callId: toolCall.callId,
      name: toolCall.name,
      input: toolCall.input,
      output: toolCall.output,
      status: toolCall.status,
      error: toolCall.error,
      namespace: toolCall.namespace,
    };
  }

  const rawStatus = (toolCall as { status?: unknown }).status;
  const rawError = (toolCall as { error?: unknown }).error;
  const rawOutput = (toolCall as { output?: unknown }).output;
  const rawInput =
    (toolCall as { input?: unknown; args?: unknown }).input ??
    (toolCall as { args?: unknown }).args;

  return {
    callId: toolCall.callId,
    name: toolCall.name,
    input: rawInput,
    output: isPromiseLike(rawOutput) ? undefined : normalizeToolOutput(rawOutput),
    status: typeof rawStatus === "string" ? (rawStatus as ToolCallStatus) : "running",
    error: typeof rawError === "string" ? rawError : undefined,
    namespace: toolCall.namespace,
  };
}

function useToolCallSnapshot(toolCall: ToolCallView): ToolCallSnapshot {
  const [snapshot, setSnapshot] = useState(() => initialToolCallSnapshot(toolCall));

  useEffect(() => {
    let cancelled = false;
    setSnapshot(initialToolCallSnapshot(toolCall));

    if (isMessageDerivedToolCall(toolCall)) {
      return () => {
        cancelled = true;
      };
    }

    const rawToolCall = toolCall as {
      output?: unknown;
      status?: unknown;
      error?: unknown;
    };

    if (isPromiseLike<unknown>(rawToolCall.output)) {
      void rawToolCall.output
        .then((output) => {
          if (!cancelled) {
            setSnapshot((current) => ({
              ...current,
              output: normalizeToolOutput(output),
            }));
          }
        })
        .catch((error) => {
          if (!cancelled) {
            setSnapshot((current) => ({
              ...current,
              status: "error",
              error: errorMessage(error),
            }));
          }
        });
    }

    if (isPromiseLike<ToolCallStatus>(rawToolCall.status)) {
      void rawToolCall.status
        .then((status) => {
          if (!cancelled) {
            setSnapshot((current) => ({ ...current, status }));
          }
        })
        .catch((error) => {
          if (!cancelled) {
            setSnapshot((current) => ({
              ...current,
              status: "error",
              error: errorMessage(error),
            }));
          }
        });
    }

    if (isPromiseLike<string | undefined>(rawToolCall.error)) {
      void rawToolCall.error
        .then((error) => {
          if (!cancelled && error) {
            setSnapshot((current) => ({ ...current, status: "error", error }));
          }
        })
        .catch((error) => {
          if (!cancelled) {
            setSnapshot((current) => ({
              ...current,
              status: "error",
              error: errorMessage(error),
            }));
          }
        });
    }

    return () => {
      cancelled = true;
    };
  }, [toolCall]);

  return snapshot;
}

function deniedText(value: unknown): boolean {
  const text = typeof value === "string" ? value : formatToolValue(value);
  return /拒绝|denied|rejected/i.test(text);
}

function isDeniedSnapshot(snapshot: ToolCallSnapshot): boolean {
  if (snapshot.error && deniedText(snapshot.error)) {
    return true;
  }
  if (isRecord(snapshot.output)) {
    const status = snapshot.output.status;
    if (typeof status === "string" && /denied|rejected|拒绝/i.test(status)) {
      return true;
    }
  }
  return hasMeaningfulValue(snapshot.output) && deniedText(snapshot.output);
}

function toolUiStateForSnapshot(snapshot: ToolCallSnapshot): ToolUiState {
  if (isDeniedSnapshot(snapshot)) {
    return "denied";
  }
  if (snapshot.status === "waiting") {
    return "pending";
  }
  if (snapshot.status === "finished") {
    return "completed";
  }
  if (snapshot.status === "error") {
    return "error";
  }
  return "running";
}

function stateMeta(state: ToolUiState): ToolStateMeta {
  if (state === "pending") {
    return {
      ariaLabel: "工具待处理",
      className: "is-pending",
      icon: Circle,
      label: "待处理",
    };
  }
  if (state === "awaiting-approval") {
    return {
      ariaLabel: "工具等待批准",
      className: "is-awaiting-approval",
      icon: Clock3,
      label: "等待批准",
    };
  }
  if (state === "responded") {
    return {
      ariaLabel: "工具已响应",
      className: "is-responded",
      icon: CheckCircle2,
      label: "已响应",
    };
  }
  if (state === "completed") {
    return {
      ariaLabel: "工具完成",
      className: "is-completed",
      icon: CheckCircle2,
      label: "完成",
    };
  }
  if (state === "error") {
    return {
      ariaLabel: "工具错误",
      className: "is-error",
      icon: XCircle,
      label: "错误",
    };
  }
  if (state === "denied") {
    return {
      ariaLabel: "工具已拒绝",
      className: "is-denied",
      icon: XCircle,
      label: "已拒绝",
    };
  }
  return {
    ariaLabel: "工具运行中",
    className: "is-running",
    icon: Loader2,
    iconClassName: "assistant-spin",
    label: "运行中",
  };
}

function defaultOpenForState(state: ToolUiState): boolean {
  return state !== "completed";
}

function ToolCodeBlock({ value }: { value: unknown }) {
  return (
    <pre className="tool-call-code-block">
      <code>{formatToolValue(value ?? {})}</code>
    </pre>
  );
}

function ToolSection({
  children,
  title,
  variant = "default",
}: {
  children: ReactNode;
  title: string;
  variant?: "default" | "error" | "denied";
}) {
  return (
    <section className={cx("tool-call-section", variant !== "default" && `is-${variant}`)}>
      <h4>{title}</h4>
      {children}
    </section>
  );
}

function ToolFrame({
  approval,
  error,
  identityKey,
  input,
  name,
  output,
  state,
}: {
  approval?: ToolApprovalControls;
  error?: string;
  identityKey: string;
  input: unknown;
  name: string;
  output?: unknown;
  state: ToolUiState;
}) {
  const contentId = useId();
  const meta = stateMeta(state);
  const StatusIcon = meta.icon;
  const [open, setOpen] = useState(defaultOpenForState(state));
  const hasOutput = hasMeaningfulValue(output);
  const errorText = error ?? (state === "error" ? "工具调用失败" : "");
  const deniedValue = error || output;

  useEffect(() => {
    setOpen(defaultOpenForState(state));
  }, [identityKey, state]);

  return (
    <section className={cx("tool-call-card", `tool-call-card-${meta.className}`)} data-testid="tool-call-card">
      <button
        type="button"
        className="tool-call-trigger"
        aria-expanded={open}
        aria-controls={contentId}
        aria-label={`${name} 工具详情`}
        onClick={() => setOpen((current) => !current)}
      >
        <span className="tool-call-title">
          <Wrench size={16} aria-hidden="true" />
          <span>{name}</span>
        </span>
        <span className={cx("tool-call-status-badge", meta.className)} aria-label={meta.ariaLabel} aria-live="polite">
          <StatusIcon size={13} className={meta.iconClassName} aria-hidden="true" />
          {meta.label}
        </span>
        <ChevronDown
          size={16}
          className={cx("tool-call-chevron", open && "is-open")}
          aria-hidden="true"
        />
      </button>

      {open ? (
        <div id={contentId} className="tool-call-content">
          <ToolSection title="参数">
            <ToolCodeBlock value={input ?? {}} />
          </ToolSection>

          {approval ? (
            <ToolSection title="审批">
              <div className="tool-call-approval-box">
                <p>{approval.activeInterrupt.value?.message ?? "工具调用需要确认后继续。"}</p>
                <div className="tool-call-approval-actions">
                  {approval.approvalAllows("reject") ? (
                    <button
                      type="button"
                      className="tool-call-reject-button"
                      disabled={approval.isApprovalSubmitting}
                      onClick={() => approval.onRespondToApproval("reject")}
                    >
                      拒绝
                    </button>
                  ) : null}
                  {approval.approvalAllows("approve") ? (
                    <button
                      type="button"
                      className="tool-call-accept-button"
                      disabled={approval.isApprovalSubmitting}
                      onClick={() => approval.onRespondToApproval("approve")}
                    >
                      接受
                    </button>
                  ) : null}
                </div>
              </div>
            </ToolSection>
          ) : null}

          {state === "responded" ? (
            <ToolSection title="响应">
              <p className="tool-call-response-text">已提交工具调用确认。</p>
            </ToolSection>
          ) : null}

          {state === "denied" ? (
            <ToolSection title="响应" variant="denied">
              <div className="tool-call-denied-text">
                <XCircle size={15} aria-hidden="true" />
                <span>{hasMeaningfulValue(deniedValue) ? formatToolValue(deniedValue) : "工具调用已被拒绝。"}</span>
              </div>
            </ToolSection>
          ) : null}

          {state === "error" ? (
            <ToolSection title="错误" variant="error">
              <p className="tool-call-error-text">{errorText}</p>
            </ToolSection>
          ) : null}

          {state === "completed" && hasOutput ? (
            <ToolSection title="结果">
              <ToolCodeBlock value={output} />
            </ToolSection>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

function approvalInput(interrupt: InterruptView): unknown {
  return interrupt.value?.args ?? {};
}

function approvalName(interrupt: InterruptView): string {
  return interrupt.value?.tool_name ?? "tool";
}

function approvalIdentity(interrupt: InterruptView): string {
  return interrupt.id ?? `${approvalName(interrupt)}:${formatToolValue(approvalInput(interrupt))}`;
}

export function ToolApprovalCard({ approval }: { approval: ToolApprovalControls }) {
  return (
    <ToolFrame
      approval={approval}
      identityKey={approvalIdentity(approval.activeInterrupt)}
      input={approvalInput(approval.activeInterrupt)}
      name={approvalName(approval.activeInterrupt)}
      state={approval.isApprovalSubmitting ? "responded" : "awaiting-approval"}
    />
  );
}

export function ToolCallCard({
  approval,
  toolCall,
}: {
  approval?: ToolApprovalControls;
  toolCall: ToolCallView;
}) {
  const snapshot = useToolCallSnapshot(toolCall);
  const state = approval
    ? approval.isApprovalSubmitting
      ? "responded"
      : "awaiting-approval"
    : toolUiStateForSnapshot(snapshot);

  return (
    <ToolFrame
      approval={approval}
      error={snapshot.error}
      identityKey={snapshot.callId}
      input={snapshot.input}
      name={snapshot.name}
      output={snapshot.output}
      state={state}
    />
  );
}

export function toolCallMatchesInterrupt(
  toolCall: ToolCallView,
  interrupt: InterruptView | undefined,
): boolean {
  if (!interrupt?.value?.tool_name) {
    return false;
  }
  const snapshot = initialToolCallSnapshot(toolCall);
  if (snapshot.name !== interrupt.value.tool_name) {
    return false;
  }
  const interruptArgs = interrupt.value.args;
  if (!hasMeaningfulValue(interruptArgs)) {
    return true;
  }
  return formatToolValue(snapshot.input) === formatToolValue(interruptArgs);
}

export function ToolCallList({
  approvalControls,
  toolCalls,
}: {
  approvalControls?: ToolApprovalControls;
  title?: string;
  toolCalls: ToolCallView[];
}) {
  if (toolCalls.length === 0) {
    return null;
  }

  return (
    <ol className="tool-call-list" data-testid="tool-call-list">
      {toolCalls.map((toolCall) => {
        const approval = toolCallMatchesInterrupt(toolCall, approvalControls?.activeInterrupt)
          ? approvalControls
          : undefined;
        return (
          <li key={toolCall.callId}>
            <ToolCallCard approval={approval} toolCall={toolCall} />
          </li>
        );
      })}
    </ol>
  );
}
