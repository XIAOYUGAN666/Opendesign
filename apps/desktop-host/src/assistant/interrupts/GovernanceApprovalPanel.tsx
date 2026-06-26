import { useEffect, useMemo, useState } from "react";
import {
  useLangGraphInterruptState,
  useLangGraphSendCommand,
} from "@assistant-ui/react-langgraph";
import { Button } from "@/components/ui/button";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";
import {
  buildGovernanceResumeCommand,
  interruptPayloadFromState,
  parseGovernanceInterruptPayload,
  type GovernanceDecision,
  type GovernanceDecisionType,
  type GovernanceInterruptPayload,
} from "./interruptPayload";

export { buildGovernanceResumeCommand, parseGovernanceInterruptPayload };

export function GovernanceApprovalPanel() {
  const interrupt = useLangGraphInterruptState();
  const sendCommand = useLangGraphSendCommand();
  const payload = useMemo(() => interruptPayloadFromState(interrupt), [interrupt]);
  const hasInterrupt = interrupt !== undefined && interrupt !== null;
  const [decisionType, setDecisionType] = useState<GovernanceDecisionType | null>(
    null,
  );
  const [editedArgsText, setEditedArgsText] = useState("{}");
  const [feedback, setFeedback] = useState("");
  const [response, setResponse] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    setDecisionType(null);
    setError(null);
    setFeedback("");
    setResponse("");
    setEditedArgsText(JSON.stringify(payload?.arguments ?? {}, null, 2));
  }, [payload?.interruptId]);

  if (!hasInterrupt) return null;
  if (!payload) {
    return (
      <section aria-label="治理审批" className="border-b bg-destructive/5 px-4 py-3">
        <div className="mx-auto max-w-3xl text-sm text-destructive">
          审批请求格式无效
        </div>
      </section>
    );
  }

  const submit = async () => {
    if (!decisionType || isSubmitting) return;
    const decision = buildDecision(payload, decisionType, {
      editedArgsText,
      feedback,
      response,
    });
    if (typeof decision === "string") {
      setError(decision);
      return;
    }
    setIsSubmitting(true);
    try {
      await sendCommand(buildGovernanceResumeCommand(payload, decision) as never);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <section aria-label="治理审批" className="border-b bg-amber-500/5 px-4 py-3">
      <div className="mx-auto flex max-w-3xl flex-col gap-3">
        <ToolFallback.Root
          defaultOpen
          className="rounded-lg border border-border/60 bg-background px-2.5 py-1"
        >
          <ToolFallback.Trigger
            toolName={payload.toolName}
            status={{ type: "requires-action", reason: "interrupt" }}
          />
          <ToolFallback.Content>
            <div className="space-y-2">
              <div>
                <h2 className="text-sm font-medium">
                  {payload.display?.title ?? `Approve ${payload.toolName}`}
                </h2>
                {payload.display?.description ? (
                  <p className="text-xs text-muted-foreground">
                    {payload.display.description}
                  </p>
                ) : null}
              </div>
              <p className="text-xs text-muted-foreground">{payload.requireReason}</p>
              {payload.argsSummary ? (
                <p className="text-xs">{payload.argsSummary}</p>
              ) : null}
              <div className="flex flex-wrap gap-1">
                {payload.risks.map((risk) => (
                  <span
                    key={risk}
                    className="rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground"
                  >
                    {risk}
                  </span>
                ))}
                {payload.riskLevel ? (
                  <span className="rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">
                    {payload.riskLevel}
                  </span>
                ) : null}
              </div>
              {payload.assumptions?.length ? (
                <ul className="list-disc space-y-1 ps-4 text-xs text-muted-foreground">
                  {payload.assumptions.map((assumption) => (
                    <li key={assumption}>{assumption}</li>
                  ))}
                </ul>
              ) : null}
              <ToolFallback.Args argsText={safeArgsText(payload.arguments)} />
              <DecisionButtons
                allowed={payload.allowedDecisions}
                selected={decisionType}
                disabled={isSubmitting}
                onSelect={setDecisionType}
              />
              {decisionType === "edit" ? (
                <label className="block text-xs font-medium">
                  编辑后的参数 JSON
                  <textarea
                    aria-label="编辑后的参数 JSON"
                    className="mt-1 min-h-24 w-full rounded-md border bg-background p-2 font-mono text-xs"
                    value={editedArgsText}
                    disabled={isSubmitting}
                    onChange={(event) => setEditedArgsText(event.target.value)}
                  />
                </label>
              ) : null}
              {decisionType === "reject" ? (
                <label className="block text-xs font-medium">
                  拒绝原因
                  <textarea
                    aria-label="拒绝原因"
                    className="mt-1 min-h-16 w-full rounded-md border bg-background p-2 text-xs"
                    value={feedback}
                    disabled={isSubmitting}
                    onChange={(event) => setFeedback(event.target.value)}
                  />
                </label>
              ) : null}
              {decisionType === "respond" ? (
                <label className="block text-xs font-medium">
                  回复内容
                  <textarea
                    aria-label="回复内容"
                    className="mt-1 min-h-16 w-full rounded-md border bg-background p-2 text-xs"
                    value={response}
                    disabled={isSubmitting}
                    onChange={(event) => setResponse(event.target.value)}
                  />
                </label>
              ) : null}
              {error ? <p className="text-xs text-destructive">{error}</p> : null}
              <div className="flex justify-end">
                <Button
                  type="button"
                  size="sm"
                  disabled={!decisionType || isSubmitting}
                  onClick={() => void submit()}
                >
                  {isSubmitting ? "提交中" : "提交决定"}
                </Button>
              </div>
            </div>
          </ToolFallback.Content>
        </ToolFallback.Root>
      </div>
    </section>
  );
}

function DecisionButtons({
  allowed,
  selected,
  disabled,
  onSelect,
}: {
  allowed: GovernanceDecisionType[];
  selected: GovernanceDecisionType | null;
  disabled: boolean;
  onSelect: (decision: GovernanceDecisionType) => void;
}) {
  const labels: Record<GovernanceDecisionType, string> = {
    approve: "批准",
    edit: "编辑参数",
    reject: "拒绝",
    respond: "回复",
  };

  return (
    <div className="flex flex-wrap gap-2">
      {allowed.map((decision) => (
        <Button
          key={decision}
          type="button"
          size="sm"
          variant={selected === decision ? "default" : "outline"}
          disabled={disabled}
          onClick={() => onSelect(decision)}
        >
          {labels[decision]}
        </Button>
      ))}
    </div>
  );
}

function buildDecision(
  payload: GovernanceInterruptPayload,
  decisionType: GovernanceDecisionType,
  details: {
    editedArgsText: string;
    feedback: string;
    response: string;
  },
): GovernanceDecision | string {
  if (!payload.allowedDecisions.includes(decisionType)) {
    return "后端未允许该决定。";
  }
  if (decisionType === "approve") return { type: "approve" };
  if (decisionType === "reject") {
    return {
      type: "reject",
      feedback: details.feedback.trim(),
      message: details.feedback.trim(),
    };
  }
  if (decisionType === "respond") {
    return { type: "respond", response: details.response.trim() };
  }
  try {
    const args = JSON.parse(details.editedArgsText);
    if (typeof args !== "object" || args === null || Array.isArray(args)) {
      return "编辑参数必须是 JSON object。";
    }
    return {
      type: "edit",
      edited_action: {
        name: payload.toolName,
        args: args as Record<string, unknown>,
      },
    };
  } catch {
    return "编辑参数不是有效 JSON。";
  }
}

function safeArgsText(args: Record<string, unknown>) {
  try {
    return JSON.stringify(args, null, 2);
  } catch {
    return "{}";
  }
}
