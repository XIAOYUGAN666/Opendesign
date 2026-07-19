import type { ReactNode } from "react";
import { ChevronRightIcon } from "lucide-react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";

type RunStatusSectionProps = {
  title: ReactNode;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  children: ReactNode;
};

export function RunStatusSection({
  title,
  open,
  onOpenChange,
  children,
}: RunStatusSectionProps) {
  return (
    <Collapsible open={open} onOpenChange={onOpenChange}>
      <section className="overflow-hidden rounded-xl border border-border bg-background text-foreground">
        <CollapsibleTrigger className="group flex min-h-11 w-full items-center gap-2 px-3 py-2 text-left text-sm font-medium outline-none transition-colors hover:bg-muted/60 focus-visible:ring-2 focus-visible:ring-ring/50 motion-reduce:transition-none">
          <span className="min-w-0 flex-1">{title}</span>
          <ChevronRightIcon
            aria-hidden="true"
            className="size-4 shrink-0 transition-transform duration-[220ms] group-data-[panel-open]:rotate-90 motion-reduce:transition-none"
          />
        </CollapsibleTrigger>
        <CollapsibleContent className="h-[var(--collapsible-panel-height)] overflow-hidden transition-[height] duration-[220ms] ease-[cubic-bezier(0.22,1,0.36,1)] data-[starting-style]:h-0 data-[ending-style]:h-0 motion-reduce:transition-none">
          <div className="border-t border-border/70 px-3 py-3">{children}</div>
        </CollapsibleContent>
      </section>
    </Collapsible>
  );
}
