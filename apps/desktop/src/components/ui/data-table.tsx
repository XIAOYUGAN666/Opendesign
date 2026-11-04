"use client";

import * as React from "react";
import {
  flexRender,
  createPaginatedRowModel,
  createSortedRowModel,
  rowPaginationFeature,
  rowSelectionFeature,
  rowSortingFeature,
  sortFn_alphanumeric,
  sortFn_basic,
  sortFn_datetime,
  sortFn_text,
  tableFeatures,
  useTable,
  type ColumnDef,
  type OnChangeFn,
  type PaginationState,
  type RowSelectionState,
  type SortingState,
  type RowData,
} from "@tanstack/react-table";
import { ArrowDownIcon, ArrowUpIcon, ArrowUpDownIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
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

const features = tableFeatures({
  rowPaginationFeature,
  rowSelectionFeature,
  rowSortingFeature,
  paginatedRowModel: createPaginatedRowModel(),
  sortedRowModel: createSortedRowModel(),
  sortFns: {
    alphanumeric: sortFn_alphanumeric,
    basic: sortFn_basic,
    datetime: sortFn_datetime,
    text: sortFn_text,
  },
});
export type DataTableFeatures = typeof features;
export type DataTableColumnDef<TData extends RowData> = ColumnDef<
  DataTableFeatures,
  TData
>;
export type {
  OnChangeFn,
  PaginationState,
  RowSelectionState,
  SortingState,
} from "@tanstack/react-table";

export interface DataTableProps<TData extends RowData> {
  columns: DataTableColumnDef<TData>[];
  data: TData[];
  getRowId: (row: TData) => string;
  getRowLabel?: (row: TData) => string;
  sorting?: SortingState;
  onSortingChange?: OnChangeFn<SortingState>;
  rowSelection?: RowSelectionState;
  onRowSelectionChange?: OnChangeFn<RowSelectionState>;
  enableRowSelection?: boolean;
  pagination?: PaginationState;
  onPaginationChange?: OnChangeFn<PaginationState>;
  /** For server pagination, pass the confirmed page count and current page data. */
  pageCount?: number;
  manualSorting?: boolean;
  manualPagination?: boolean;
  caption?: React.ReactNode;
  loading?: boolean;
  error?: React.ReactNode;
  emptyState?: React.ReactNode;
}

/** Public shadcn Table + TanStack composition. Data and all interaction state belong to the caller. */
export function DataTable<TData extends RowData>({
  columns,
  data,
  getRowId,
  getRowLabel = getRowId,
  sorting = [],
  onSortingChange,
  rowSelection = {},
  onRowSelectionChange,
  enableRowSelection = false,
  pagination,
  onPaginationChange,
  pageCount,
  manualSorting = false,
  manualPagination = false,
  caption,
  loading = false,
  error,
  emptyState = "暂无数据",
}: DataTableProps<TData>) {
  const table = useTable({
    features,
    data,
    columns,
    getRowId,
    state: { sorting, rowSelection, ...(pagination ? { pagination } : {}) },
    onSortingChange,
    onRowSelectionChange,
    onPaginationChange,
    enableRowSelection,
    enableSorting: true,
    manualSorting,
    manualPagination: !pagination || manualPagination,
    pageCount,
    autoResetPageIndex: false,
  });
  const selectionEnabled = enableRowSelection && Boolean(onRowSelectionChange);
  const columnCount =
    table.getAllLeafColumns().length + Number(enableRowSelection);
  const blocked = loading || Boolean(error);
  return (
    <div
      data-slot="data-table"
      className="flex min-w-0 flex-col gap-[var(--ds-space-150)]"
    >
      {enableRowSelection && (
        <div
          role="group"
          aria-label="表格选择"
          className="flex flex-wrap items-center gap-[var(--ds-space-100)]"
        >
          <label className="flex items-center gap-[var(--ds-space-100)] text-[var(--ds-text)] [font:var(--ds-font-body-small)]">
            <Checkbox
              checked={table.getIsAllPageRowsSelected()}
              indeterminate={table.getIsSomePageRowsSelected()}
              disabled={
                !selectionEnabled || blocked || !table.getRowModel().rows.length
              }
              onCheckedChange={(checked) =>
                table.toggleAllPageRowsSelected(checked)
              }
            />
            选择当前页
          </label>
        </div>
      )}
      <Table aria-busy={loading}>
        {caption && <TableCaption>{caption}</TableCaption>}
        <TableHeader>
          {table.getHeaderGroups().map((group) => (
            <TableRow key={group.id}>
              {enableRowSelection && <TableHead scope="col">选择</TableHead>}
              {group.headers.map((header) => {
                const sorted = header.column.getIsSorted();
                const sortable =
                  !header.isPlaceholder && header.column.getCanSort();
                const showSorting =
                  !header.isPlaceholder &&
                  (Boolean(sorted) || (sortable && Boolean(onSortingChange)));
                const sortingEnabled =
                  sortable && Boolean(onSortingChange) && !blocked;
                const toggleSorting = header.column.getToggleSortingHandler();
                const Icon =
                  sorted === "asc"
                    ? ArrowUpIcon
                    : sorted === "desc"
                      ? ArrowDownIcon
                      : ArrowUpDownIcon;
                return (
                  <TableHead
                    key={header.id}
                    colSpan={header.colSpan}
                    scope="col"
                    aria-sort={
                      showSorting
                        ? sorted === "asc"
                          ? "ascending"
                          : sorted === "desc"
                            ? "descending"
                            : "none"
                        : undefined
                    }
                  >
                    {header.isPlaceholder ? null : sortable &&
                      onSortingChange ? (
                      <Button
                        type="button"
                        variant="subtle"
                        size="sm"
                        className="h-auto justify-start px-[var(--ds-space-050)] py-[var(--ds-space-050)] text-body-small font-[number:var(--ds-font-weight-semibold)]"
                        disabled={!sortingEnabled}
                        onClick={toggleSorting}
                      >
                        <span className="sr-only">排序 </span>
                        {flexRender(
                          header.column.columnDef.header,
                          header.getContext(),
                        )}
                        <Icon
                          aria-hidden="true"
                          className="size-[var(--ds-space-200)] shrink-0"
                        />
                      </Button>
                    ) : showSorting ? (
                      <span className="inline-flex items-center gap-[var(--ds-space-050)]">
                        {flexRender(
                          header.column.columnDef.header,
                          header.getContext(),
                        )}
                        <Icon
                          aria-hidden="true"
                          className="size-[var(--ds-space-200)] shrink-0"
                        />
                      </span>
                    ) : (
                      flexRender(
                        header.column.columnDef.header,
                        header.getContext(),
                      )
                    )}
                  </TableHead>
                );
              })}
            </TableRow>
          ))}
        </TableHeader>
        <TableBody>
          {loading ? (
            <TableRow>
              <TableCell colSpan={columnCount}>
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
              <TableCell colSpan={columnCount}>
                <div role="alert" className="text-[var(--ds-text-danger)]">
                  {error}
                </div>
              </TableCell>
            </TableRow>
          ) : table.getRowModel().rows.length ? (
            table.getRowModel().rows.map((row) => (
              <TableRow
                key={row.id}
                data-row-id={row.id}
                data-state={row.getIsSelected() ? "selected" : undefined}
              >
                {enableRowSelection && (
                  <TableCell>
                    <Checkbox
                      aria-label={`选择 ${getRowLabel(row.original)}`}
                      checked={row.getIsSelected()}
                      disabled={!selectionEnabled || !row.getCanSelect()}
                      onCheckedChange={(checked) => row.toggleSelected(checked)}
                    />
                  </TableCell>
                )}
                {row.getAllCells().map((cell) => (
                  <TableCell key={cell.id}>
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </TableCell>
                ))}
              </TableRow>
            ))
          ) : (
            <TableRow>
              <TableCell colSpan={columnCount}>{emptyState}</TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
      {pagination && (
        <nav
          aria-label="表格分页"
          className="flex flex-wrap items-center justify-end gap-[var(--ds-space-100)]"
        >
          <Button
            variant="subtle"
            size="sm"
            disabled={
              blocked || !onPaginationChange || !table.getCanPreviousPage()
            }
            onClick={() => table.previousPage()}
          >
            上一页
          </Button>
          <span className="[font:var(--ds-font-body-small)] text-[var(--ds-text-subtle)]">
            第 {pagination.pageIndex + 1} 页
            {table.getPageCount() >= 0 && `，共 ${table.getPageCount()} 页`}
          </span>
          <Button
            variant="subtle"
            size="sm"
            disabled={blocked || !onPaginationChange || !table.getCanNextPage()}
            onClick={() => table.nextPage()}
          >
            下一页
          </Button>
        </nav>
      )}
    </div>
  );
}
