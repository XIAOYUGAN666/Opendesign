import type { ReactNode } from "react";
import { ChevronLeftIcon, ChevronRightIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";
import {
  KNOWLEDGE_CHUNK_PAGE_SIZES,
  type KnowledgeChunkPageSize,
} from "@/features/knowledge/knowledge-contract";

const pageField = "w-28 tabular-nums";

export function ReaderControls({ children }: { children: ReactNode }) {
  return (
    <div className="flex h-12 shrink-0 items-center justify-between gap-2 border-b bg-card px-4">
      {children}
    </div>
  );
}

export function ReaderFooter({
  label,
  start,
  children,
  end,
}: {
  label: string;
  start?: ReactNode;
  children?: ReactNode;
  end?: ReactNode;
}) {
  return (
    <nav
      aria-label={label}
      className="grid h-14 shrink-0 grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-2 border-t bg-card px-4 text-xs text-muted-foreground"
    >
      <div className="justify-self-start">{start}</div>
      <div className="justify-self-center">{children}</div>
      <div className="justify-self-end">{end}</div>
    </nav>
  );
}

export function ReaderPageSteps({
  onPrevious,
  onNext,
  children,
}: {
  onPrevious?: () => void;
  onNext?: () => void;
  children: ReactNode;
}) {
  return (
    <div className="flex items-center gap-2 tabular-nums">
      <Button
        size="icon-xs"
        variant="ghost"
        disabled={!onPrevious}
        aria-label="上一页"
        onClick={onPrevious}
      >
        <ChevronLeftIcon />
      </Button>
      {children}
      <Button
        size="icon-xs"
        variant="ghost"
        disabled={!onNext}
        aria-label="下一页"
        onClick={onNext}
      >
        <ChevronRightIcon />
      </Button>
    </div>
  );
}

export function ReaderPageSelect({
  label,
  page,
  total,
  onPage,
}: {
  label: string;
  page: number;
  total: number;
  onPage: (page: number) => void;
}) {
  return (
    <Select
      value={String(page)}
      onValueChange={(value) => {
        if (value !== null) onPage(Number(value));
      }}
    >
      <SelectTrigger size="sm" aria-label={label} className={pageField}>
        <SelectValue>{`第 ${page} 页 / ${total}`}</SelectValue>
      </SelectTrigger>
      <SelectContent side="top">
        <SelectGroup>
          {Array.from({ length: total }, (_, index) => (
            <SelectItem key={index} value={String(index + 1)}>
              第 {index + 1} 页
            </SelectItem>
          ))}
        </SelectGroup>
      </SelectContent>
    </Select>
  );
}

export function ReaderFooterValue({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex h-(--control-height-sm) items-center rounded-[var(--ds-radius-medium)] border-[length:var(--ds-border-width)] border-(--ds-border-input) bg-(--ds-background-input) px-[var(--ds-space-150)] text-(--ds-text) [font:var(--ds-font-body)]",
        className,
      )}
    >
      {children}
    </span>
  );
}

export function ReaderPageLabel({ page }: { page: number }) {
  return (
    <ReaderFooterValue className={pageField}>第 {page} 页</ReaderFooterValue>
  );
}

export function ReaderPageSizeSelect({
  label,
  pageSize,
  onPageSize,
}: {
  label: string;
  pageSize: KnowledgeChunkPageSize;
  onPageSize: (size: KnowledgeChunkPageSize) => void;
}) {
  return (
    <Select
      value={String(pageSize)}
      onValueChange={(value) => {
        const size = KNOWLEDGE_CHUNK_PAGE_SIZES.find(
          (item) => String(item) === value,
        );
        if (size !== undefined) onPageSize(size);
      }}
    >
      <SelectTrigger size="sm" aria-label={label} className={pageField}>
        <SelectValue>{pageSize} 条 / 页</SelectValue>
      </SelectTrigger>
      <SelectContent side="top">
        <SelectGroup>
          {KNOWLEDGE_CHUNK_PAGE_SIZES.map((size) => (
            <SelectItem key={size} value={String(size)}>
              {size} 条 / 页
            </SelectItem>
          ))}
        </SelectGroup>
      </SelectContent>
    </Select>
  );
}
