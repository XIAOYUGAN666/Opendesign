"use client";

import { useId, useState } from "react";
import { ListFilterIcon } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Field,
  FieldLabel,
  FieldSet,
  FieldLegend,
} from "@/components/ui/field";
import {
  Popover,
  PopoverContent,
  PopoverHeader,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover";

export type KnowledgeFilterValue = Readonly<Record<string, readonly string[]>>;
export type KnowledgeFilterGroup = {
  key: string;
  label: string;
  options: readonly { value: string; label: string; count: number }[];
};

export function KnowledgeFilter({
  groups,
  value,
  onApply,
}: {
  groups: readonly KnowledgeFilterGroup[];
  value: KnowledgeFilterValue;
  onApply: (value: KnowledgeFilterValue) => void;
}) {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<KnowledgeFilterValue>(value);
  const id = useId();
  const count = Object.values(value).reduce(
    (sum, values) => sum + values.length,
    0,
  );
  return (
    <Popover
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (next) setDraft(value);
      }}
    >
      <PopoverTrigger
        render={
          <Button
            variant="outline"
            size="icon"
            className="relative data-popup-open:bg-accent data-popup-open:text-brand"
            aria-label="筛选"
          />
        }
      >
        <ListFilterIcon />
        {count ? (
          <Badge className="absolute -top-1 -right-1 min-w-4 px-1">
            {count}
          </Badge>
        ) : null}
      </PopoverTrigger>
      <PopoverContent align="start" className="w-64 gap-4 p-4">
        <PopoverHeader>
          <PopoverTitle>筛选</PopoverTitle>
        </PopoverHeader>
        <div className="flex max-h-80 min-h-0 flex-col gap-5 overflow-y-auto pr-3 [scrollbar-gutter:stable]">
          {groups.map((group) => (
            <FieldSet key={group.key} className="gap-2">
              <FieldLegend className="mb-1 text-xs text-muted-foreground">
                {group.label}
              </FieldLegend>
              {group.options.map((option) => (
                <Field
                  orientation="horizontal"
                  key={option.value}
                  className="gap-2"
                >
                  <Checkbox
                    id={`${id}-${group.key}-${option.value}`}
                    checked={(draft[group.key] ?? []).includes(option.value)}
                    onCheckedChange={(checked) =>
                      setDraft((previous) => ({
                        ...previous,
                        [group.key]: checked
                          ? [...(previous[group.key] ?? []), option.value]
                          : (previous[group.key] ?? []).filter(
                              (value) => value !== option.value,
                            ),
                      }))
                    }
                  />
                  <FieldLabel
                    htmlFor={`${id}-${group.key}-${option.value}`}
                    className="flex flex-1 justify-between font-normal"
                  >
                    <span>{option.label}</span>
                    <span className="text-xs tabular-nums text-muted-foreground">
                      {option.count}
                    </span>
                  </FieldLabel>
                </Field>
              ))}
            </FieldSet>
          ))}
        </div>
        <div className="flex justify-end gap-2 border-t pt-3">
          <Button variant="outline" size="sm" onClick={() => setDraft({})}>
            清空
          </Button>
          <Button
            size="sm"
            onClick={() => {
              onApply(draft);
              setOpen(false);
            }}
          >
            应用
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  );
}
