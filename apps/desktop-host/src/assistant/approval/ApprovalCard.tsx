import { Button } from "@/components/ui/button";
import { ReadonlyToolArguments } from "./ReadonlyToolArguments";
import type {
  ApprovalAction,
  ApprovalDraftDecision,
  ApprovalScopeAction,
} from "./approvalInterrupts";

const ACTION_LABELS: Record<ApprovalScopeAction, string> = {
  deny: "Deny",
  allow_once: "Allow once",
  allow_task: "Allow for this task",
  allow_all: "Allow for all tasks",
};

export function ApprovalCard({
  action,
  draft,
  connectorName,
  disabled = false,
  onSelect,
}: {
  action: ApprovalAction;
  draft?: ApprovalDraftDecision;
  connectorName: string;
  disabled?: boolean;
  onSelect(action: ApprovalScopeAction): void;
}) {
  const saving = draft?.scopeWrite === "saving_store";
  const reserved = action.evaluation.reserved_action;
  const buttonDisabled = disabled || saving;

  return (
    <article
      data-testid={`approval-card-${action.id}`}
      className="border-border/70 bg-background/95 flex flex-col gap-3 rounded-xl border px-3 py-3 shadow-sm"
    >
      <div className="min-w-0">
        <p className="text-sm font-medium">{connectorName} · {action.toolName}</p>
        {action.description ? (
          <p className="text-muted-foreground truncate text-xs" title={action.description}>
            {action.description}
          </p>
        ) : null}
      </div>
      <ReadonlyToolArguments args={action.args} toolName={action.toolName} />
      <div className="flex flex-wrap gap-1.5">
        {(
          ["deny", "allow_once", "allow_task", "allow_all"] as const
        ).map((scope) => {
          const scopeBlocked = reserved && (scope === "allow_task" || scope === "allow_all");
          const active = draft?.action === scope;
          const blockedTitle = scopeBlocked
            ? "保留操作不能授予任务或全局权限。"
            : undefined;
          return (
            <Button
              key={scope}
              type="button"
              size="sm"
              variant={scope === "deny" ? "outline" : active ? "default" : "secondary"}
              className="h-7 px-2 text-xs"
              title={blockedTitle}
              aria-pressed={active}
              disabled={buttonDisabled || scopeBlocked}
              onClick={() => onSelect(scope)}
            >
              {ACTION_LABELS[scope]}
            </Button>
          );
        })}
      </div>
      {draft?.scopeWrite === "saving_store" ? (
        <p className="text-muted-foreground text-xs">正在保存全局工具策略…</p>
      ) : null}
      {draft?.scopeWrite === "error" && draft.error ? (
        <p className="text-destructive text-xs" role="alert">{draft.error}</p>
      ) : null}
    </article>
  );
}
