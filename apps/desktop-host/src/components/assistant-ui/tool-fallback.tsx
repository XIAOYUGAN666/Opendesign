"use client";

import { memo, useCallback, useMemo, useRef, useState } from "react";
import {
  AlertCircleIcon,
  CheckIcon,
  ChevronDownIcon,
  LoaderIcon,
  XCircleIcon,
} from "lucide-react";
import {
  useScrollLock,
  useToolCallElapsed,
  type ToolApprovalOption,
  type ToolCallMessagePart,
  type ToolCallMessagePartProps,
  type ToolCallMessagePartStatus,
  type ToolCallMessagePartComponent,
  useAuiState,
} from "@assistant-ui/react";
import {
  useLangChainInterrupts,
  useLangChainInterruptState,
  useLangChainRespond,
} from "@assistant-ui/react-langchain";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { agentRuntimeContextFromRunConfig } from "@/assistant/modelCatalog";
import { useLangGraphResumeRunConfig } from "@/assistant/interrupts/LangGraphRunConfigProvider";

const ANIMATION_DURATION = 200;

export type ToolFallbackRootProps = Omit<
  React.ComponentProps<typeof Collapsible>,
  "open" | "onOpenChange"
> & {
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  defaultOpen?: boolean;
};

function ToolFallbackRoot({
  className,
  open: controlledOpen,
  onOpenChange: controlledOnOpenChange,
  defaultOpen = false,
  children,
  ...props
}: ToolFallbackRootProps) {
  const collapsibleRef = useRef<HTMLDivElement>(null);
  const [uncontrolledOpen, setUncontrolledOpen] = useState(defaultOpen);
  const lockScroll = useScrollLock(collapsibleRef, ANIMATION_DURATION);

  const isControlled = controlledOpen !== undefined;
  const isOpen = isControlled ? controlledOpen : uncontrolledOpen;

  const handleOpenChange = useCallback(
    (open: boolean) => {
      lockScroll();
      if (!isControlled) {
        setUncontrolledOpen(open);
      }
      controlledOnOpenChange?.(open);
    },
    [lockScroll, isControlled, controlledOnOpenChange],
  );

  return (
    <Collapsible
      ref={collapsibleRef}
      data-slot="tool-fallback-root"
      open={isOpen}
      onOpenChange={handleOpenChange}
      className={cn(
        "aui-tool-fallback-root group/tool-fallback-root w-full",
        className,
      )}
      style={
        {
          "--animation-duration": `${ANIMATION_DURATION}ms`,
        } as React.CSSProperties
      }
      {...props}
    >
      {children}
    </Collapsible>
  );
}

type ToolStatus = ToolCallMessagePartStatus["type"];

const statusIconMap: Record<ToolStatus, React.ElementType> = {
  running: LoaderIcon,
  complete: CheckIcon,
  incomplete: XCircleIcon,
  "requires-action": AlertCircleIcon,
};

const formatToolDuration = (ms: number) => {
  if (ms < 1000) return "<1s";
  const seconds = ms / 1000;
  if (seconds < 10) return `${(Math.floor(seconds * 10) / 10).toFixed(1)}s`;
  if (seconds < 60) return `${Math.floor(seconds)}s`;
  return `${Math.floor(seconds / 60)}m ${Math.floor(seconds % 60)}s`;
};

function ToolFallbackDuration({
  className,
  ...props
}: React.ComponentProps<"span">) {
  const elapsedMs = useToolCallElapsed();
  if (elapsedMs === undefined) return null;

  return (
    <span
      data-slot="tool-fallback-duration"
      className={cn(
        "aui-tool-fallback-duration text-muted-foreground text-xs tabular-nums",
        className,
      )}
      {...props}
    >
      {formatToolDuration(elapsedMs)}
    </span>
  );
}

function ToolFallbackTrigger({
  toolName,
  status,
  className,
  ...props
}: React.ComponentProps<typeof CollapsibleTrigger> & {
  toolName: string;
  status?: ToolCallMessagePartStatus;
}) {
  const statusType = status?.type ?? "complete";
  const isRunning = statusType === "running";
  const isCancelled =
    status?.type === "incomplete" && status.reason === "cancelled";

  const Icon = statusIconMap[statusType];
  const label = isCancelled ? "Cancelled tool" : "Used tool";

  return (
    <CollapsibleTrigger
      data-slot="tool-fallback-trigger"
      className={cn(
        "aui-tool-fallback-trigger group/trigger text-muted-foreground hover:text-foreground flex w-fit items-center gap-2 py-1 text-sm transition-colors",
        className,
      )}
      {...props}
    >
      <Icon
        data-slot="tool-fallback-trigger-icon"
        className={cn(
          "aui-tool-fallback-trigger-icon size-4 shrink-0",
          isCancelled && "text-muted-foreground",
          isRunning && "animate-spin",
        )}
      />
      <span
        data-slot="tool-fallback-trigger-label"
        className={cn(
          "aui-tool-fallback-trigger-label-wrapper relative inline-block text-start leading-none",
          isCancelled && "text-muted-foreground line-through",
        )}
      >
        <span>
          {label}: <b>{toolName}</b>
        </span>
        {isRunning && (
          <span
            aria-hidden
            data-slot="tool-fallback-trigger-shimmer"
            className="aui-tool-fallback-trigger-shimmer shimmer pointer-events-none absolute inset-0 motion-reduce:animate-none"
          >
            {label}: <b>{toolName}</b>
          </span>
        )}
      </span>
      <ToolFallbackDuration />
      <ChevronDownIcon
        data-slot="tool-fallback-trigger-chevron"
        className={cn(
          "aui-tool-fallback-trigger-chevron size-4 shrink-0",
          "transition-transform duration-(--animation-duration) ease-out",
          "group-data-[state=closed]/trigger:-rotate-90",
          "group-data-[state=open]/trigger:rotate-0",
        )}
      />
    </CollapsibleTrigger>
  );
}

function ToolFallbackContent({
  className,
  children,
  ...props
}: React.ComponentProps<typeof CollapsibleContent>) {
  return (
    <CollapsibleContent
      data-slot="tool-fallback-content"
      className={cn(
        "aui-tool-fallback-content relative overflow-hidden text-sm outline-none",
        "group/collapsible-content ease-out",
        "data-[state=closed]:animate-collapsible-up",
        "data-[state=open]:animate-collapsible-down",
        "data-[state=closed]:fill-mode-forwards",
        "data-[state=closed]:pointer-events-none",
        "data-[state=open]:duration-(--animation-duration)",
        "data-[state=closed]:duration-(--animation-duration)",
        className,
      )}
      {...props}
    >
      <div className="flex flex-col gap-2 ps-6 pt-1 pb-2">{children}</div>
    </CollapsibleContent>
  );
}

function ToolFallbackArgs({
  argsText,
  className,
  ...props
}: React.ComponentProps<"div"> & {
  argsText?: string;
}) {
  if (!argsText) return null;

  return (
    <div
      data-slot="tool-fallback-args"
      className={cn("aui-tool-fallback-args", className)}
      {...props}
    >
      <pre className="aui-tool-fallback-args-value bg-muted/50 text-muted-foreground rounded-md p-2.5 text-xs whitespace-pre-wrap">
        {argsText}
      </pre>
    </div>
  );
}

function ToolFallbackResult({
  result,
  className,
  ...props
}: React.ComponentProps<"div"> & {
  result?: unknown;
}) {
  if (result === undefined) return null;

  return (
    <div
      data-slot="tool-fallback-result"
      className={cn("aui-tool-fallback-result", className)}
      {...props}
    >
      <p className="aui-tool-fallback-result-header text-muted-foreground text-xs font-medium">
        Result:
      </p>
      <pre className="aui-tool-fallback-result-content bg-muted/50 text-muted-foreground mt-1 rounded-md p-2.5 text-xs whitespace-pre-wrap">
        {typeof result === "string" ? result : JSON.stringify(result, null, 2)}
      </pre>
    </div>
  );
}

function ToolFallbackError({
  status,
  className,
  ...props
}: React.ComponentProps<"div"> & {
  status?: ToolCallMessagePartStatus;
}) {
  if (status?.type !== "incomplete") return null;

  const error = status.error;
  const errorText = error
    ? typeof error === "string"
      ? error
      : JSON.stringify(error)
    : null;

  if (!errorText) return null;

  const isCancelled = status.reason === "cancelled";
  const headerText = isCancelled ? "Cancelled reason:" : "Error:";

  return (
    <div
      data-slot="tool-fallback-error"
      className={cn("aui-tool-fallback-error", className)}
      {...props}
    >
      <p className="aui-tool-fallback-error-header text-muted-foreground font-semibold">
        {headerText}
      </p>
      <p className="aui-tool-fallback-error-reason text-muted-foreground">
        {errorText}
      </p>
    </div>
  );
}

const APPROVAL_OPTION_DEFAULT_LABELS: Record<string, string> = {
  "allow-once": "Allow",
  "allow-always": "Always allow",
  "reject-once": "Deny",
  "reject-always": "Always deny",
};

const isAllowKind = (kind: string) =>
  kind === "allow-once" || kind === "allow-always";

const approvalOptionLabel = (option: ToolApprovalOption) =>
  option.label ??
  (Object.hasOwn(APPROVAL_OPTION_DEFAULT_LABELS, option.kind)
    ? APPROVAL_OPTION_DEFAULT_LABELS[option.kind]
    : undefined) ??
  option.id;

type LangGraphInterrupt = {
  id?: string;
  value?: unknown;
  namespace?: unknown;
};

type HitlDecisionType = "approve" | "reject" | "edit" | "respond";

type HitlActionRequest = {
  name: string;
  args?: unknown;
  description?: string;
};

type HitlReviewConfig = {
  actionName: string;
  allowedDecisions: HitlDecisionType[];
};

type NormalizedHitlInterrupt = LangGraphInterrupt & {
  actionRequests: HitlActionRequest[];
  reviewConfigs: HitlReviewConfig[];
};

type HitlActionMatch =
  | { type: "none" }
  | { type: "ambiguous" }
  | { type: "multi-interrupt" }
  | { type: "multi-action" }
  | {
      type: "match";
      interrupt: NormalizedHitlInterrupt;
      action: HitlActionRequest;
      allowedDecisions: HitlDecisionType[];
    };

type HitlDecision =
  | { type: "approve" }
  | { type: "reject"; message?: string }
  | { type: "edit"; edited_action: { name: string; args: unknown } }
  | { type: "respond"; message: string };

const HITL_DECISION_TYPES = new Set<string>([
  "approve",
  "reject",
  "edit",
  "respond",
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function arrayProperty(
  record: Record<string, unknown>,
  snakeName: string,
  camelName: string,
): unknown[] {
  const value = record[snakeName] ?? record[camelName];
  return Array.isArray(value) ? value : [];
}

function stringProperty(
  record: Record<string, unknown>,
  snakeName: string,
  camelName: string,
): string | undefined {
  const value = record[snakeName] ?? record[camelName];
  return typeof value === "string" ? value : undefined;
}

function normalizeDecision(value: unknown): HitlDecisionType | undefined {
  return typeof value === "string" && HITL_DECISION_TYPES.has(value)
    ? (value as HitlDecisionType)
    : undefined;
}

function normalizePayload(value: unknown): Record<string, unknown> | undefined {
  if (!isRecord(value)) return undefined;
  return isRecord(value.payload) ? value.payload : value;
}

function normalizeHitlInterrupt(
  interrupt: LangGraphInterrupt,
): NormalizedHitlInterrupt | undefined {
  const payload = normalizePayload(interrupt.value);
  if (!payload) return undefined;

  const actionRequests = arrayProperty(
    payload,
    "action_requests",
    "actionRequests",
  )
    .filter(isRecord)
    .flatMap((request): HitlActionRequest[] => {
      const name = request.name;
      if (typeof name !== "string" || name.length === 0) return [];
      return [
        {
          name,
          args: request.args,
          description:
            typeof request.description === "string"
              ? request.description
              : undefined,
        },
      ];
    });

  const reviewConfigs = arrayProperty(
    payload,
    "review_configs",
    "reviewConfigs",
  )
    .filter(isRecord)
    .flatMap((config): HitlReviewConfig[] => {
      const actionName = stringProperty(config, "action_name", "actionName");
      if (!actionName) return [];

      const allowedDecisions = arrayProperty(
        config,
        "allowed_decisions",
        "allowedDecisions",
      )
        .map(normalizeDecision)
        .filter((decision): decision is HitlDecisionType => decision != null);

      return [{ actionName, allowedDecisions }];
    });

  if (actionRequests.length === 0 || reviewConfigs.length === 0) {
    return undefined;
  }

  return { ...interrupt, actionRequests, reviewConfigs };
}

function sortForStableJson(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(sortForStableJson);
  if (!isRecord(value)) return value;

  return Object.fromEntries(
    Object.keys(value)
      .sort()
      .map((key) => [key, sortForStableJson(value[key])]),
  );
}

function stableJson(value: unknown): string | undefined {
  try {
    return JSON.stringify(sortForStableJson(value));
  } catch {
    return undefined;
  }
}

function parseArgsText(argsText: string | undefined): unknown {
  if (!argsText) return undefined;
  try {
    return JSON.parse(argsText);
  } catch {
    return undefined;
  }
}

function allowedDecisionsForAction(
  interrupt: NormalizedHitlInterrupt,
  actionName: string,
): HitlDecisionType[] {
  return (
    interrupt.reviewConfigs.find((config) => config.actionName === actionName)
      ?.allowedDecisions ?? []
  );
}

function findHitlActionMatch({
  args,
  argsText,
  interrupts,
  toolName,
}: {
  args: unknown;
  argsText?: string;
  interrupts: readonly LangGraphInterrupt[];
  toolName: string;
}): HitlActionMatch {
  const normalized = interrupts
    .map(normalizeHitlInterrupt)
    .filter(
      (interrupt): interrupt is NormalizedHitlInterrupt =>
        interrupt !== undefined,
    );

  let candidates = normalized.flatMap((interrupt) =>
    interrupt.actionRequests
      .filter((action) => action.name === toolName)
      .map((action) => ({ interrupt, action })),
  );

  if (candidates.length === 0) return { type: "none" };

  const toolArgsJson = stableJson(args) ?? stableJson(parseArgsText(argsText));
  if (candidates.length > 1 && toolArgsJson) {
    const exactMatches = candidates.filter(
      ({ action }) => stableJson(action.args) === toolArgsJson,
    );
    if (exactMatches.length === 1) candidates = exactMatches;
  }

  if (candidates.length !== 1) return { type: "ambiguous" };

  const [{ action, interrupt }] = candidates;
  if (normalized.length > 1) return { type: "multi-interrupt" };
  if (interrupt.actionRequests.length !== 1) return { type: "multi-action" };

  const allowedDecisions = allowedDecisionsForAction(interrupt, action.name);
  return { type: "match", interrupt, action, allowedDecisions };
}

function langGraphResumeOptions(
  runConfig: unknown,
  interrupt: LangGraphInterrupt,
) {
  const configurable = agentRuntimeContextFromRunConfig(runConfig);
  const options: Record<string, unknown> = {};

  if (Object.keys(configurable).length > 0) {
    options.config = { configurable };
  }
  if (interrupt.id) {
    options.interruptId = interrupt.id;
  }
  if (Array.isArray(interrupt.namespace)) {
    options.namespace = interrupt.namespace;
  }

  return options;
}

function hitlDecisionPayload(decision: HitlDecision) {
  return { decisions: [decision] };
}

function ToolFallbackApproval({
  className,
  addResult,
  resume,
  interrupt,
  approval,
  respondToApproval,
  args,
  argsText,
  toolName,
  ...props
}: React.ComponentProps<"div"> &
  Partial<
    Pick<ToolCallMessagePartProps, "addResult" | "resume" | "respondToApproval">
  > & {
    interrupt?: ToolCallMessagePart["interrupt"];
    approval?: ToolCallMessagePart["approval"];
    args?: unknown;
    argsText?: string;
    toolName: string;
  }) {
  const [submitted, setSubmitted] = useState(false);
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const [submissionError, setSubmissionError] = useState<string | null>(null);
  const [editArgsText, setEditArgsText] = useState(argsText ?? "{}");
  const [respondMessage, setRespondMessage] = useState("");
  const currentRunConfig = useAuiState((state) => state.composer.runConfig);
  const resumeRunConfig = useLangGraphResumeRunConfig(currentRunConfig);
  const langGraphInterrupt = useLangChainInterruptState() as
    | LangGraphInterrupt
    | undefined;
  const langGraphInterrupts = useLangChainInterrupts() as
    | readonly LangGraphInterrupt[]
    | undefined;
  const respondToLangGraphInterrupt = useLangChainRespond();
  const activeLangGraphInterrupts = useMemo(() => {
    if (langGraphInterrupts && langGraphInterrupts.length > 0) {
      return langGraphInterrupts;
    }
    return langGraphInterrupt ? [langGraphInterrupt] : [];
  }, [langGraphInterrupt, langGraphInterrupts]);
  const hitlMatch = useMemo(
    () =>
      findHitlActionMatch({
        args,
        argsText,
        interrupts: activeLangGraphInterrupts,
        toolName,
      }),
    [activeLangGraphInterrupts, args, argsText, toolName],
  );

  if (
    approval != null &&
    (approval.approved !== undefined || approval.resolution !== undefined)
  )
    return null;

  // Custom (`_`-prefixed) kinds cannot be resolved to a boolean by the kit;
  // hosts using custom kinds render their own bar. A declared option list is
  // a host constraint: the kit never adds an approval path beyond it, but
  // always preserves a refusal path.
  const declaredOptions = respondToApproval ? approval?.options : undefined;
  const options = declaredOptions?.filter((o) =>
    Object.hasOwn(APPROVAL_OPTION_DEFAULT_LABELS, o.kind),
  );

  const submitLangGraphDecision = async (decision: HitlDecision) => {
    if (submitted) return;
    setSubmissionError(null);

    if (hitlMatch.type !== "match") {
      setSubmissionError(
        "Cannot submit approval: no active LangGraph interrupt matched this tool call.",
      );
      return;
    }

    const runtimeContext = agentRuntimeContextFromRunConfig(resumeRunConfig);
    if (!runtimeContext.model) {
      setSubmissionError("Cannot submit approval: missing model run config.");
      return;
    }

    await respondToLangGraphInterrupt(
      hitlDecisionPayload(decision),
      langGraphResumeOptions(resumeRunConfig, hitlMatch.interrupt),
    );
    setSubmitted(true);
  };

  const respond = async (approved: boolean) => {
    if (submitted) return;
    setSubmissionError(null);

    if (
      approval != null &&
      approval.approved === undefined &&
      respondToApproval
    ) {
      respondToApproval({ approved });
    } else if (hitlMatch.type === "match") {
      await submitLangGraphDecision(
        approved ? { type: "approve" } : { type: "reject" },
      );
      return;
    } else if (interrupt) {
      resume?.({ approved });
    } else {
      setSubmissionError(
        "Cannot submit approval: no active LangGraph interrupt matched this tool call.",
      );
      return;
    }
    setSubmitted(true);
  };

  const submitEdit = async () => {
    if (hitlMatch.type !== "match") return;
    let editedArgs: unknown;
    try {
      editedArgs = JSON.parse(editArgsText);
    } catch {
      setSubmissionError("Cannot submit edit: args must be valid JSON.");
      return;
    }

    await submitLangGraphDecision({
      type: "edit",
      edited_action: {
        name: hitlMatch.action.name,
        args: editedArgs,
      },
    });
  };

  const submitRespond = async () => {
    const message = respondMessage.trim();
    if (!message) {
      setSubmissionError("Cannot submit response: message is required.");
      return;
    }
    await submitLangGraphDecision({ type: "respond", message });
  };

  const respondWithOption = (option: ToolApprovalOption) => {
    if (submitted) return;
    respondToApproval?.({ optionId: option.id });
    setSubmitted(true);
    setConfirmingId(null);
  };

  const handleOption = (option: ToolApprovalOption) => {
    if (option.confirm) {
      setConfirmingId(option.id);
    } else {
      respondWithOption(option);
    }
  };

  const confirming =
    confirmingId != null
      ? options?.find((o) => o.id === confirmingId)
      : undefined;

  if (confirming) {
    const confirmMeta =
      typeof confirming.confirm === "object" ? confirming.confirm : undefined;
    const confirmDescription =
      confirmMeta?.description ?? confirming.description;
    return (
      <div
        data-slot="tool-fallback-approval-confirm"
        className={cn(
          "aui-tool-fallback-approval-confirm flex flex-col gap-2 pt-1",
          className,
        )}
        {...props}
      >
        <p className="aui-tool-fallback-approval-confirm-title font-semibold">
          {confirmMeta?.title ?? `${approvalOptionLabel(confirming)}?`}
        </p>
        {confirmDescription && (
          <p className="aui-tool-fallback-approval-confirm-description text-muted-foreground">
            {confirmDescription}
          </p>
        )}
        {confirming.grants && confirming.grants.length > 0 && (
          <ul className="aui-tool-fallback-approval-confirm-grants flex flex-col gap-1">
            {confirming.grants.map((grant) => (
              <li key={grant}>
                <code className="aui-tool-fallback-approval-confirm-grant bg-muted rounded px-1.5 py-0.5 text-xs">
                  {grant}
                </code>
              </li>
            ))}
          </ul>
        )}
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            onClick={() => respondWithOption(confirming)}
            disabled={submitted}
          >
            Confirm
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => setConfirmingId(null)}
            disabled={submitted}
          >
            Back
          </Button>
        </div>
      </div>
    );
  }

  if (declaredOptions && declaredOptions.length > 0) {
    const allowOptions = options?.filter((o) => isAllowKind(o.kind)) ?? [];
    const rejectOptions = options?.filter((o) => !isAllowKind(o.kind)) ?? [];
    return (
      <div
        data-slot="tool-fallback-approval"
        className={cn(
          "aui-tool-fallback-approval flex flex-wrap items-center gap-2 pt-1",
          className,
        )}
        {...props}
      >
        {[...allowOptions, ...rejectOptions].map((option) => (
          <Button
            key={option.id}
            size="sm"
            variant={option === allowOptions[0] ? "default" : "outline"}
            onClick={() => handleOption(option)}
            disabled={submitted}
          >
            {approvalOptionLabel(option)}
          </Button>
        ))}
        {rejectOptions.length === 0 && (
          <Button
            size="sm"
            variant="outline"
            onClick={() => void respond(false)}
            disabled={submitted}
          >
            Deny
          </Button>
        )}
      </div>
    );
  }

  if (hitlMatch.type === "ambiguous") {
    return (
      <div
        data-slot="tool-fallback-approval-error"
        className={cn(
          "aui-tool-fallback-approval-error text-muted-foreground pt-1 text-xs",
          className,
        )}
        {...props}
      >
        Cannot submit approval: multiple pending LangGraph interrupts match this
        tool call.
      </div>
    );
  }

  if (hitlMatch.type === "multi-action") {
    return (
      <div
        data-slot="tool-fallback-approval-error"
        className={cn(
          "aui-tool-fallback-approval-error text-muted-foreground pt-1 text-xs",
          className,
        )}
        {...props}
      >
        Review this multi-action approval in the confirmation panel.
      </div>
    );
  }

  if (hitlMatch.type === "multi-interrupt") {
    return (
      <div
        data-slot="tool-fallback-approval-error"
        className={cn(
          "aui-tool-fallback-approval-error text-muted-foreground pt-1 text-xs",
          className,
        )}
        {...props}
      >
        Review these parallel approvals in the confirmation panel.
      </div>
    );
  }

  const canApprove =
    hitlMatch.type !== "match" ||
    hitlMatch.allowedDecisions.includes("approve");
  const canReject =
    hitlMatch.type !== "match" ||
    hitlMatch.allowedDecisions.includes("reject");
  const canEdit =
    hitlMatch.type === "match" && hitlMatch.allowedDecisions.includes("edit");
  const canRespond =
    hitlMatch.type === "match" &&
    hitlMatch.allowedDecisions.includes("respond");

  return (
    <div
      data-slot="tool-fallback-approval"
      className={cn(
        "aui-tool-fallback-approval flex flex-col gap-2 pt-1",
        className,
      )}
      {...props}
    >
      <div className="flex flex-wrap items-center gap-2">
        <Button
          size="sm"
          onClick={() => void respond(true)}
          disabled={submitted || !canApprove}
        >
          Allow
        </Button>
        <Button
          size="sm"
          variant="outline"
          onClick={() => void respond(false)}
          disabled={submitted || !canReject}
        >
          Deny
        </Button>
      </div>
      {canEdit && (
        <div className="flex flex-col gap-2">
          <textarea
            aria-label="Edited tool arguments"
            className="bg-muted/50 text-muted-foreground min-h-24 rounded-md p-2.5 font-mono text-xs"
            value={editArgsText}
            onChange={(event) => setEditArgsText(event.target.value)}
            disabled={submitted}
          />
          <Button
            size="sm"
            variant="outline"
            className="w-fit"
            onClick={() => void submitEdit()}
            disabled={submitted}
          >
            Submit edited args
          </Button>
        </div>
      )}
      {canRespond && (
        <div className="flex flex-col gap-2">
          <textarea
            aria-label="Tool response message"
            className="bg-muted/50 text-muted-foreground min-h-20 rounded-md p-2.5 text-xs"
            value={respondMessage}
            onChange={(event) => setRespondMessage(event.target.value)}
            disabled={submitted}
          />
          <Button
            size="sm"
            variant="outline"
            className="w-fit"
            onClick={() => void submitRespond()}
            disabled={submitted}
          >
            Submit response
          </Button>
        </div>
      )}
      {submissionError && (
        <p className="text-muted-foreground basis-full text-xs">
          {submissionError}
        </p>
      )}
    </div>
  );
}

const ToolFallbackImpl: ToolCallMessagePartComponent = ({
  toolName,
  args,
  argsText,
  result,
  status,
  addResult,
  resume,
  interrupt,
  approval,
  respondToApproval,
}) => {
  const isCancelled =
    status?.type === "incomplete" && status.reason === "cancelled";
  const isRequiresAction = status?.type === "requires-action";
  const langGraphInterrupt = useLangChainInterruptState() as
    | LangGraphInterrupt
    | undefined;
  const langGraphInterrupts = useLangChainInterrupts() as
    | readonly LangGraphInterrupt[]
    | undefined;
  const activeLangGraphInterrupts = useMemo(() => {
    if (langGraphInterrupts && langGraphInterrupts.length > 0) {
      return langGraphInterrupts;
    }
    return langGraphInterrupt ? [langGraphInterrupt] : [];
  }, [langGraphInterrupt, langGraphInterrupts]);
  const hitlMatch = useMemo(
    () =>
      findHitlActionMatch({
        args,
        argsText,
        interrupts: activeLangGraphInterrupts,
        toolName,
      }),
    [activeLangGraphInterrupts, args, argsText, toolName],
  );
  const hasApprovalPrimitive =
    approval != null || interrupt != null || hitlMatch.type === "match";
  const shouldRenderApproval = isRequiresAction && hasApprovalPrimitive;

  const [open, setOpen] = useState(isRequiresAction);
  const [prevRequiresAction, setPrevRequiresAction] =
    useState(isRequiresAction);
  if (isRequiresAction !== prevRequiresAction) {
    setPrevRequiresAction(isRequiresAction);
    if (isRequiresAction) setOpen(true);
  }

  return (
    <ToolFallbackRoot open={open} onOpenChange={setOpen}>
      <ToolFallbackTrigger toolName={toolName} status={status} />
      <ToolFallbackContent>
        <ToolFallbackError status={status} />
        <ToolFallbackArgs
          argsText={argsText}
          className={cn(isCancelled && "opacity-60")}
        />
        {shouldRenderApproval && (
          <ToolFallbackApproval
            addResult={addResult}
            args={args}
            argsText={argsText}
            resume={resume}
            interrupt={interrupt}
            approval={approval}
            respondToApproval={respondToApproval}
            toolName={toolName}
          />
        )}
        {!isCancelled && <ToolFallbackResult result={result} />}
      </ToolFallbackContent>
    </ToolFallbackRoot>
  );
};

const ToolFallback = memo(
  ToolFallbackImpl,
) as unknown as ToolCallMessagePartComponent & {
  Root: typeof ToolFallbackRoot;
  Trigger: typeof ToolFallbackTrigger;
  Content: typeof ToolFallbackContent;
  Args: typeof ToolFallbackArgs;
  Result: typeof ToolFallbackResult;
  Error: typeof ToolFallbackError;
  Approval: typeof ToolFallbackApproval;
};

ToolFallback.displayName = "ToolFallback";
ToolFallback.Root = ToolFallbackRoot;
ToolFallback.Trigger = ToolFallbackTrigger;
ToolFallback.Content = ToolFallbackContent;
ToolFallback.Args = ToolFallbackArgs;
ToolFallback.Result = ToolFallbackResult;
ToolFallback.Error = ToolFallbackError;
ToolFallback.Approval = ToolFallbackApproval;

export {
  ToolFallback,
  ToolFallbackRoot,
  ToolFallbackTrigger,
  ToolFallbackContent,
  ToolFallbackArgs,
  ToolFallbackResult,
  ToolFallbackError,
  ToolFallbackApproval,
};
