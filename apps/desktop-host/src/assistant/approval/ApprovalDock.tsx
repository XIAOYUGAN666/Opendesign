import { useCallback, useEffect, useMemo, useState } from "react";
import { useAuiState } from "@assistant-ui/react";
import {
  useLangChainState,
  useLangChainSubmit,
  useLangChainToolCalls,
} from "@assistant-ui/react-langchain";
import { Button } from "@/components/ui/button";
import { agentRuntimeContextFromRunConfig } from "@/assistant/modelCatalog";
import { useLangGraphResumeRunConfig } from "@/assistant/interrupts/LangGraphRunConfigProvider";
import { useResolvedLangGraphInterruptState } from "@/assistant/interrupts/useResolvedLangGraphInterrupts";
import { useApprovalRuntime } from "./ApprovalRuntimeProvider";
import { useMcpServerManager } from "@/mcp/McpServerManagerProvider";
import {
  buildResumeSubmission,
  projectApprovalInterrupts,
  type ApprovalDraftDecision,
  type ApprovalScopeAction,
  type ResumeSubmission,
} from "./approvalInterrupts";
import type { ApprovalEvaluation, TaskApprovalGrant } from "./types";
import { ApprovalCard } from "./ApprovalCard";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function draftFor(scope: ApprovalScopeAction): ApprovalDraftDecision {
  switch (scope) {
    case "deny":
      return { action: scope, decision: { type: "reject" }, scopeWrite: "none" };
    case "allow_all":
      return { action: scope, decision: { type: "approve" }, scopeWrite: "saving_store" };
    default:
      return { action: scope, decision: { type: "approve" }, scopeWrite: "none" };
  }
}

function decisionsReady(
  actionIds: readonly string[],
  drafts: Readonly<Record<string, ApprovalDraftDecision>>,
): boolean {
  return actionIds.every((id) => {
    const draft = drafts[id];
    return draft && draft.scopeWrite !== "saving_store" && draft.scopeWrite !== "error";
  });
}

function isConflictError(error: unknown): boolean {
  const message = error instanceof Error ? error.message : String(error);
  return /\b409\b|active.?run|already.?resolved|resolved interrupt/i.test(message);
}

export function ApprovalDock() {
  const runtime = useApprovalRuntime();
  const { catalog } = useMcpServerManager();
  const { interrupts, recoveryError } = useResolvedLangGraphInterruptState();
  const toolCalls = useLangChainToolCalls();
  const evaluations = useLangChainState<readonly ApprovalEvaluation[]>(
    "approval_evaluations",
    [],
  );
  const taskGrants = useLangChainState<readonly TaskApprovalGrant[]>(
    "task_approval_grants",
    [],
  );
  const submit = useLangChainSubmit();
  const currentRunConfig = useAuiState((state) => state.composer.runConfig);
  const resumeRunConfig = useLangGraphResumeRunConfig(currentRunConfig);
  const [preparedSubmission, setPreparedSubmission] = useState<ResumeSubmission>();
  const [submitError, setSubmitError] = useState<string>();
  const [submitting, setSubmitting] = useState(false);

  const projection = useMemo(
    () =>
      projectApprovalInterrupts({
        interrupts,
        evaluations,
        toolCalls: toolCalls.flatMap((toolCall) =>
          typeof toolCall.id === "string" &&
          typeof toolCall.name === "string" &&
          isRecord(toolCall.args)
            ? [{ id: toolCall.id, name: toolCall.name, args: toolCall.args }]
            : [],
        ),
      }),
    [evaluations, interrupts, toolCalls],
  );
  const connectorNameById = useMemo(
    () =>
      new Map(
        catalog.flatMap((entry) =>
          entry.connectorInstanceId
            ? [[entry.connectorInstanceId, entry.name] as const]
            : [],
        ),
      ),
    [catalog],
  );
  const unavailableActions = projection.actions.filter(
    (action) => !connectorNameById.has(action.evaluation.connector_instance_id),
  );
  const actions = projection.actions.filter((action) =>
    connectorNameById.has(action.evaluation.connector_instance_id),
  );
  const actionIds = useMemo(() => actions.map((action) => action.id), [actions]);

  useEffect(() => {
    const staleKeys = Object.keys(runtime.drafts).filter(
      (key) => !actionIds.includes(key),
    );
    if (staleKeys.length > 0) runtime.clearDrafts(staleKeys);
  }, [actionIds, runtime]);

  const dispatch = useCallback(
    async (submission: ResumeSubmission) => {
      setSubmitting(true);
      setSubmitError(undefined);
      try {
        await submit(null, {
          ...submission,
          config: {
            configurable: agentRuntimeContextFromRunConfig(resumeRunConfig),
          },
        });
        setPreparedSubmission(undefined);
      } catch (error) {
        if (isConflictError(error)) {
          setPreparedSubmission(undefined);
          await runtime.refresh();
          setSubmitError("审批状态已变化。已刷新任务；如仍待审批，请明确重试。");
        } else {
          setPreparedSubmission(submission);
          setSubmitError("提交审批失败。你的选择已保留，可以重试。");
        }
      } finally {
        setSubmitting(false);
      }
    },
    [resumeRunConfig, runtime, submit],
  );

  const prepareAndDispatch = useCallback(
    (nextDrafts: Readonly<Record<string, ApprovalDraftDecision>>) => {
      if (
        projection.errors.length > 0 || unavailableActions.length > 0 ||
        !decisionsReady(actionIds, nextDrafts)
      ) {
        return;
      }

      const decisionsByInterrupt = new Map<string, Array<{ type: "approve" } | { type: "reject" }>>();
      const selectedTaskGrants: TaskApprovalGrant[] = [];
      for (const action of actions) {
        const draft = nextDrafts[action.id];
        if (!draft) return;
        const decisions = decisionsByInterrupt.get(action.interruptId) ?? [];
        decisions.push(draft.decision);
        decisionsByInterrupt.set(action.interruptId, decisions);
        if (draft.action === "allow_task") {
          selectedTaskGrants.push({
            connector_instance_id: action.evaluation.connector_instance_id,
            tool_name: action.evaluation.tool_name,
          });
        }
      }

      const submission = buildResumeSubmission(
        [...decisionsByInterrupt].map(([interruptId, decisions]) => ({
          interruptId,
          decisions,
        })),
        taskGrants,
        selectedTaskGrants,
      );
      void dispatch(submission);
    },
    [actionIds, actions, dispatch, projection.errors.length, taskGrants, unavailableActions.length],
  );

  const select = useCallback(
    async (actionId: string, scope: ApprovalScopeAction) => {
      const action = actions.find((candidate) => candidate.id === actionId);
      if (!action || submitting) return;

      const draft = draftFor(scope);
      const nextDrafts = { ...runtime.drafts, [actionId]: draft };
      runtime.setDraft(actionId, draft);
      setPreparedSubmission(undefined);
      setSubmitError(undefined);

      if (scope === "allow_all") {
        try {
          await runtime.setToolPolicy(
            {
              connectorInstanceId: action.evaluation.connector_instance_id,
              toolName: action.evaluation.tool_name,
            },
            "always_allow",
          );
          const saved = {
            ...nextDrafts,
            [actionId]: { ...draft, scopeWrite: "store_saved" as const },
          };
          runtime.setDraft(actionId, saved[actionId]);
          prepareAndDispatch(saved);
        } catch {
          runtime.setDraft(actionId, {
            ...draft,
            scopeWrite: "error",
            error: "全局工具策略未能保存。请重试。",
          });
        }
        return;
      }
      prepareAndDispatch(nextDrafts);
    },
    [actions, prepareAndDispatch, runtime, submitting],
  );

  if (
    actions.length === 0 && projection.errors.length === 0 &&
    unavailableActions.length === 0 && !recoveryError
  ) return null;

  return (
    <section
      aria-label="工具审批"
      className="mx-auto flex w-full max-w-(--thread-max-width) flex-col gap-2 px-4"
    >
      {recoveryError ? (
        <p
          className="border-destructive/40 bg-destructive/5 text-destructive rounded-lg border px-3 py-2 text-xs"
          role="alert"
        >
          {recoveryError}
        </p>
      ) : null}
      {projection.errors.map((error, index) => (
        <p
          key={`${error.interruptId ?? "recovery"}-${index}`}
          className="border-destructive/40 bg-destructive/5 text-destructive rounded-lg border px-3 py-2 text-xs"
          role="alert"
        >
          {error.message}
        </p>
      ))}
      {unavailableActions.map((action) => (
        <p
          key={action.id}
          className="border-destructive/40 bg-destructive/5 text-destructive rounded-lg border px-3 py-2 text-xs"
          role="alert"
        >
          连接器不可用，无法安全恢复 {action.toolName} 的审批。请恢复连接器后刷新任务。
        </p>
      ))}
      {actions.map((action) => (
        <ApprovalCard
          key={action.id}
          action={action}
          connectorName={connectorNameById.get(action.evaluation.connector_instance_id) ?? "Connector unavailable"}
          draft={runtime.drafts[action.id]}
          disabled={submitting}
          onSelect={(scope) => void select(action.id, scope)}
        />
      ))}
      {submitError ? (
        <div className="border-destructive/40 bg-destructive/5 flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs">
          <span className="text-destructive">{submitError}</span>
          {preparedSubmission ? (
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={submitting}
              onClick={() => void dispatch(preparedSubmission)}
            >
              Retry
            </Button>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
