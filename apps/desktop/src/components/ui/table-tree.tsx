"use client";

import * as React from "react";
import { ChevronDownIcon, ChevronRightIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

export interface TableTreeColumn<TData> {
  id: string;
  header: React.ReactNode;
  cell: (row: TData) => React.ReactNode;
}
export interface TableTreeProps<TData> {
  data: readonly TData[];
  columns: readonly TableTreeColumn<TData>[];
  getRowId: (row: TData) => string;
  getRowLabel: (row: TData) => string;
  getChildren: (row: TData) => readonly TData[] | undefined;
  expandedIds: ReadonlySet<string>;
  onExpandedChange: (ids: Set<string>) => void;
  caption?: React.ReactNode;
  loading?: boolean;
  error?: React.ReactNode;
  emptyState?: React.ReactNode;
}

/** A semantic table with disclosure buttons; it intentionally does not claim a treegrid keyboard model. */
export function TableTree<TData>({
  data,
  columns,
  getRowId,
  getRowLabel,
  getChildren,
  expandedIds,
  onExpandedChange,
  caption,
  loading = false,
  error,
  emptyState = "暂无数据",
}: TableTreeProps<TData>) {
  const visibleRows: { row: TData; depth: number }[] = [];
  function visit(rows: readonly TData[], depth: number) {
    for (const row of rows) {
      visibleRows.push({ row, depth });
      if (expandedIds.has(getRowId(row)))
        visit(getChildren(row) ?? [], depth + 1);
    }
  }
  visit(data, 0);
  return (
    <Table data-slot="table-tree" aria-busy={loading}>
      {caption && <TableCaption>{caption}</TableCaption>}
      <TableHeader>
        <TableRow>
          {columns.map((column) => (
            <TableHead key={column.id} scope="col">
              {column.header}
            </TableHead>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {loading ? (
          <TableRow>
            <TableCell colSpan={columns.length}>
              <div
                role="status"
                className="flex items-center gap-[var(--ds-space-100)]"
              >
                <Spinner aria-hidden="true" role="presentation" />
                加载中
              </div>
            </TableCell>
          </TableRow>
        ) : error ? (
          <TableRow>
            <TableCell colSpan={columns.length}>
              <div role="alert" className="text-[var(--ds-text-danger)]">
                {error}
              </div>
            </TableCell>
          </TableRow>
        ) : visibleRows.length ? (
          visibleRows.map(({ row, depth }) => {
            const id = getRowId(row);
            const expanded = expandedIds.has(id);
            const hasChildren = Boolean(getChildren(row)?.length);
            const Icon = expanded ? ChevronDownIcon : ChevronRightIcon;
            return (
              <TableRow key={id} data-row-id={id}>
                {columns.map((column, index) => (
                  <TableCell key={column.id}>
                    {index === 0 ? (
                      <div
                        className="flex items-start gap-[var(--ds-space-050)]"
                        style={{
                          paddingInlineStart: `calc(var(--ds-space-300) * ${depth})`,
                        }}
                      >
                        {hasChildren ? (
                          <Button
                            variant="subtle"
                            size="icon-sm"
                            aria-label={`${expanded ? "收起" : "展开"} ${getRowLabel(row)}`}
                            aria-expanded={expanded}
                            onClick={() => {
                              const next = new Set(expandedIds);
                              if (expanded) next.delete(id);
                              else next.add(id);
                              onExpandedChange(next);
                            }}
                          >
                            <Icon aria-hidden="true" />
                          </Button>
                        ) : (
                          <span
                            aria-hidden="true"
                            className="size-[var(--ds-space-300)] shrink-0"
                          />
                        )}
                        <span className="min-w-0 py-[var(--ds-space-025)] break-words">
                          {column.cell(row)}
                        </span>
                      </div>
                    ) : (
                      column.cell(row)
                    )}
                  </TableCell>
                ))}
              </TableRow>
            );
          })
        ) : (
          <TableRow>
            <TableCell colSpan={columns.length}>{emptyState}</TableCell>
          </TableRow>
        )}
      </TableBody>
    </Table>
  );
}
