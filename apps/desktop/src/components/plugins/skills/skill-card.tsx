"use client";

import { Check, Plus, ScrollText } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import type { SkillCatalogEntryV1 } from "@/lib/skills/generated/host-contract";

export function SkillCard({
  entry,
  onOpen,
}: {
  readonly entry: SkillCatalogEntryV1;
  readonly onOpen: () => void;
}) {
  const installed = entry.installState !== "available";
  return (
    <Card className="p-0 transition-colors hover:bg-accent/40">
      <CardContent className="p-0">
        <button
          aria-label={`查看技能 ${entry.name}`}
          className="flex min-h-24 w-full items-center gap-3 p-4 text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          onClick={onOpen}
          type="button"
        >
          <span className="flex size-10 shrink-0 items-center justify-center rounded-lg border bg-muted">
            <ScrollText aria-hidden="true" className="size-5" />
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate font-medium">{entry.name}</span>
            <span className="mt-1 line-clamp-2 text-sm text-muted-foreground">
              {entry.description}
            </span>
          </span>
          <span
            aria-label={installed ? "已安装" : "未安装"}
            className="flex size-8 shrink-0 items-center justify-center rounded-md border text-muted-foreground"
          >
            {installed ? (
              <Check aria-hidden="true" className="size-4 text-primary" />
            ) : (
              <Plus aria-hidden="true" className="size-4" />
            )}
          </span>
        </button>
      </CardContent>
    </Card>
  );
}
