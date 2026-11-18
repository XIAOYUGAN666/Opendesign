import { Skeleton } from "@/components/ui/skeleton";
import { CatalogCardSkeleton } from "./catalog-card";
export function CatalogSkeleton({
  variant,
}: {
  variant: "list" | "category" | "detail";
}) {
  return (
    <div
      role="status"
      aria-label="正在加载目录内容"
      aria-busy="true"
      className="space-y-6 motion-reduce:[&_*]:animate-none"
    >
      {variant === "detail" ? (
        <>
          <div className="flex items-center gap-3">
            <Skeleton className="size-10 rounded-[var(--ds-radius-medium)]" />
            <Skeleton className="h-6 w-56" />
          </div>
          {Array.from({ length: 4 }, (_, i) => (
            <div key={i} className="space-y-3">
              <Skeleton className="h-5 w-24" />
              <Skeleton className="h-20 w-full rounded-[var(--ds-radius-large)]" />
            </div>
          ))}
        </>
      ) : (
        <>
          <Skeleton className="h-5 w-28" />
          <div className="grid gap-3 md:grid-cols-2">
            {Array.from({ length: 6 }, (_, i) => (
              <CatalogCardSkeleton key={i} />
            ))}
          </div>
        </>
      )}
      <span className="sr-only">加载中</span>
    </div>
  );
}
