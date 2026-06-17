import type { ToolCallMessagePartProps } from "@assistant-ui/react";

function statusLabel(status: ToolCallMessagePartProps["status"], isError?: boolean): string {
  if (isError) return "错误";
  if (status.type === "running") return "运行中";
  if (status.type === "requires-action") return "等待操作";
  if (status.type === "incomplete") return "未完成";
  return "完成";
}

function formatValue(value: unknown): string {
  if (value === undefined) return "";
  if (typeof value === "string") return value;
  return JSON.stringify(value, null, 2);
}

export function ToolFallback({
  toolName,
  args,
  result,
  status,
  isError,
}: ToolCallMessagePartProps) {
  const argsText = formatValue(args);
  const resultText = formatValue(result);

  return (
    <section className="opendesign-tool-card" aria-label={`工具 ${toolName}`}>
      <header>
        <strong>{toolName}</strong>
        <span>{statusLabel(status, isError)}</span>
      </header>
      {argsText ? <pre>{argsText}</pre> : null}
      {resultText ? <pre>{resultText}</pre> : null}
    </section>
  );
}
