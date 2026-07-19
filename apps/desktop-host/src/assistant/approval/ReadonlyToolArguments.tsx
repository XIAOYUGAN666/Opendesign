import { useMemo, useState } from "react";
import { Button } from "@/components/ui/button";

const SECRET_KEY = /(api[_-]?key|authorization|cookie|password|secret|token)/i;
const ALWAYS_COLLAPSED_KEY = /^(script|code|source|content)$/i;
const RFEM_SCRIPT_TOOL = /(?:^|_)run_rfem_script$/i;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function redact(value: unknown, key?: string): unknown {
  if (key && SECRET_KEY.test(key)) return "[REDACTED]";
  if (Array.isArray(value)) return value.map((item) => redact(item));
  if (!isRecord(value)) return value;
  return Object.fromEntries(
    Object.entries(value).map(([entryKey, entryValue]) => [
      entryKey,
      redact(entryValue, entryKey),
    ]),
  );
}

function serialize(value: unknown): string {
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return "[无法显示参数]";
  }
}

function containsCollapseKey(value: unknown): boolean {
  if (Array.isArray(value)) return value.some(containsCollapseKey);
  if (!isRecord(value)) return false;
  return Object.entries(value).some(
    ([key, child]) => ALWAYS_COLLAPSED_KEY.test(key) || containsCollapseKey(child),
  );
}

function containsLongValue(value: unknown): boolean {
  if (typeof value === "string") {
    return value.length > 240 || value.split("\n").length > 8;
  }
  if (Array.isArray(value)) return value.some(containsLongValue);
  if (!isRecord(value)) return false;
  return Object.values(value).some((child) => {
    if (isRecord(child) || Array.isArray(child)) return serialize(child).length > 800 || containsLongValue(child);
    return containsLongValue(child);
  });
}

export function redactToolArguments(args: Record<string, unknown>): Record<string, unknown> {
  return redact(args) as Record<string, unknown>;
}

export function shouldCollapseToolArguments(
  args: Record<string, unknown>,
  toolName: string,
): boolean {
  return (
    Object.keys(args).length > 4 ||
    serialize(args).length > 1200 ||
    containsCollapseKey(args) ||
    containsLongValue(args) ||
    RFEM_SCRIPT_TOOL.test(toolName)
  );
}

export function ReadonlyToolArguments({
  args,
  toolName,
}: {
  args: Record<string, unknown>;
  toolName: string;
}) {
  const redactedArgs = useMemo(() => redactToolArguments(args), [args]);
  const argsText = useMemo(() => serialize(redactedArgs), [redactedArgs]);
  const collapsible = shouldCollapseToolArguments(args, toolName);
  const [expanded, setExpanded] = useState(!collapsible);

  return (
    <dl className="flex flex-col gap-1.5">
      <dt className="text-muted-foreground text-xs font-medium">参数</dt>
      <dd className="m-0">
        {expanded ? (
          <pre className="bg-muted/50 text-muted-foreground max-h-64 overflow-auto rounded-md p-2.5 text-xs whitespace-pre-wrap">
            {argsText}
          </pre>
        ) : (
          <p className="text-muted-foreground text-xs">参数已折叠，仅作只读展示。</p>
        )}
        {collapsible ? (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            className="mt-1 h-7 px-2 text-xs"
            aria-expanded={expanded}
            onClick={() => setExpanded((current) => !current)}
          >
            {expanded ? "收起参数" : "显示完整参数"}
          </Button>
        ) : null}
      </dd>
    </dl>
  );
}
