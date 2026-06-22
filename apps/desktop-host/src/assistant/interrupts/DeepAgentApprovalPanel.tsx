import { useEffect, useMemo, useState, type ComponentProps } from "react";
import {
  useLangGraphInterruptState,
  useLangGraphSendCommand,
} from "@assistant-ui/react-langgraph";
import { Button } from "@/components/ui/button";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";
import { cn } from "@/lib/utils";

type DecisionType = "approve" | "reject";

type DeepAgentDecision =
  | { type: "approve" }
  | { type: "reject"; message?: string };

type DeepAgentActionRequest = {
  name: string;
  args: Record<string, unknown>;
  description?: string;
  allowedDecisions: DecisionType[];
};

type DeepAgentDecisionPayload = {
  decisions: DeepAgentDecision[];
};

export function buildDeepAgentDecisionPayload(
  decisions: DeepAgentDecision[],
): DeepAgentDecisionPayload {
  return { decisions };
}

export function DeepAgentApprovalPanel() {
  const interrupt = useLangGraphInterruptState();
  const sendCommand = useLangGraphSendCommand();
  const actions = useMemo(() => extractActionRequests(interrupt), [interrupt]);
  const actionKey = useMemo(
    () => actions.map((action) => action.name).join("|"),
    [actions],
  );
  const [selected, setSelected] = useState<Record<number, DeepAgentDecision>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    setSelected({});
  }, [actionKey]);

  if (actions.length === 0) return null;

  const allSelected = actions.every((_, index) => selected[index] !== undefined);

  const submit = async () => {
    if (!allSelected || isSubmitting) return;
    setIsSubmitting(true);
    try {
      const decisions = actions.map((_, index) => selected[index]!);
      await sendCommand({
        resume: buildDeepAgentDecisionPayload(decisions),
      } as never);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <section
      aria-label="工具审批"
      className="border-b bg-amber-500/5 px-4 py-3"
    >
      <div className="mx-auto flex max-w-3xl flex-col gap-3">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-medium">工具审批</h2>
            <p className="text-xs text-muted-foreground">
              Deep Agents 已暂停，需确认后才会继续执行。
            </p>
          </div>
          <Button
            type="button"
            size="sm"
            onClick={() => void submit()}
            disabled={!allSelected || isSubmitting}
          >
            {isSubmitting ? "提交中" : "提交决定"}
          </Button>
        </div>

        <div className="flex flex-col gap-2">
          {actions.map((action, index) => (
            <ToolFallback.Root
              key={`${action.name}-${index}`}
              defaultOpen
              className="rounded-lg border border-border/60 bg-background px-2.5 py-1"
            >
              <ToolFallback.Trigger
                toolName={action.name}
                status={{ type: "requires-action", reason: "interrupt" }}
              />
              <ToolFallback.Content>
                {action.description ? (
                  <p className="text-sm text-foreground">{action.description}</p>
                ) : null}
                <ToolFallback.Args argsText={safeArgsText(action.args)} />
                <div className="flex flex-wrap gap-2">
                  {action.allowedDecisions.includes("approve") ? (
                    <DecisionButton
                      disabled={isSubmitting}
                      selected={selected[index]?.type === "approve"}
                      label={`批准 ${action.name}`}
                      onClick={() =>
                        setSelected((current) => ({
                          ...current,
                          [index]: { type: "approve" },
                        }))
                      }
                    >
                      批准
                    </DecisionButton>
                  ) : null}
                  {action.allowedDecisions.includes("reject") ? (
                    <DecisionButton
                      disabled={isSubmitting}
                      selected={selected[index]?.type === "reject"}
                      label={`拒绝 ${action.name}`}
                      onClick={() =>
                        setSelected((current) => ({
                          ...current,
                          [index]: {
                            type: "reject",
                            message: `用户拒绝执行 ${action.name}`,
                          },
                        }))
                      }
                    >
                      拒绝
                    </DecisionButton>
                  ) : null}
                </div>
              </ToolFallback.Content>
            </ToolFallback.Root>
          ))}
        </div>
      </div>
    </section>
  );
}

function DecisionButton({
  selected,
  label,
  className,
  ...props
}: ComponentProps<typeof Button> & {
  selected: boolean;
  label: string;
}) {
  return (
    <Button
      type="button"
      size="sm"
      variant={selected ? "default" : "outline"}
      aria-label={label}
      className={cn(className)}
      {...props}
    />
  );
}

function extractActionRequests(interrupt: unknown): DeepAgentActionRequest[] {
  const value = readObject(readObject(interrupt)?.value);
  const actionRequests = readArray(value?.action_requests);
  const reviewConfigs = readArray(value?.review_configs);
  if (!actionRequests || !reviewConfigs) return [];

  return actionRequests
    .map((request): DeepAgentActionRequest | null => {
      const action = readObject(request);
      if (!action) return null;
      const name = typeof action?.name === "string" ? action.name : null;
      if (!name || name === "dlubal_rfem_start_rfem") return null;

      const config = reviewConfigs
        .map(readObject)
        .find((item) => item?.action_name === name);
      const allowed = readArray(config?.allowed_decisions)
        ?.filter((item): item is DecisionType =>
          item === "approve" || item === "reject",
        ) ?? ["approve", "reject"];

      return {
        name,
        args: readObject(action.args) ?? {},
        description:
          typeof action.description === "string" ? action.description : undefined,
        allowedDecisions: allowed,
      };
    })
    .filter((action): action is DeepAgentActionRequest => action !== null);
}

function readObject(value: unknown): Record<string, unknown> | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return null;
  }
  return value as Record<string, unknown>;
}

function readArray(value: unknown): unknown[] | null {
  return Array.isArray(value) ? value : null;
}

function safeArgsText(args: Record<string, unknown>) {
  try {
    return JSON.stringify(args, null, 2);
  } catch {
    return "{}";
  }
}
