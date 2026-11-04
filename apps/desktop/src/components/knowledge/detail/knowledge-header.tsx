import type { ReactNode } from "react";
import { Undo2Icon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

export function KnowledgeHeader({
  title,
  count,
  onBack,
  children,
  compact = false,
  icon,
}: {
  title: string;
  count?: number;
  onBack?: () => void;
  children?: ReactNode;
  compact?: boolean;
  icon?: ReactNode;
}) {
  return (
    <header className="flex min-h-10 w-full min-w-0 items-center justify-between gap-4">
      <div className="flex min-w-0 items-center gap-3">
        {onBack ? (
          <Button
            variant="outline"
            size="sm"
            className="shrink-0"
            onClick={onBack}
          >
            <Undo2Icon data-icon="inline-start" />
            返回
          </Button>
        ) : null}
        {icon}
        <h1
          title={title}
          className={
            compact
              ? "truncate [font:var(--ds-font-heading-small)]"
              : "truncate [font:var(--ds-font-heading-large)]"
          }
        >
          {title}
        </h1>
        {count !== undefined ? <Badge variant="count">{count}</Badge> : null}
      </div>
      {children ? (
        <div className="flex shrink-0 items-center gap-2.5">{children}</div>
      ) : null}
    </header>
  );
}
