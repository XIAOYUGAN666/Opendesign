"use client";

import { FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { SkillFileRefV1 } from "@/lib/skills/generated/host-contract";

export function SkillFileTree({
  files,
  selected,
  onSelect,
}: {
  readonly files: readonly SkillFileRefV1[];
  readonly selected?: string;
  readonly onSelect: (id: string) => void;
}) {
  return (
    <ul aria-label="技能文件目录" className="space-y-1">
      {files.map((file) => (
        <li key={file.id}>
          <Button
            aria-current={file.id === selected ? "true" : undefined}
            className="w-full justify-start text-left"
            onClick={() => onSelect(file.id)}
            title={file.displayName}
            variant={file.id === selected ? "secondary" : "ghost"}
          >
            <FileText aria-hidden="true" className="mr-2 size-4 shrink-0" />
            <span className="min-w-0 truncate">{file.displayName}</span>
          </Button>
        </li>
      ))}
    </ul>
  );
}
