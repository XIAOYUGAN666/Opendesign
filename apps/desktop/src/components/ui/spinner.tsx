import { cn } from "@/lib/utils";
import { Loader2Icon } from "lucide-react";

function Spinner({ className, ...props }: React.ComponentProps<"svg">) {
  return (
    <Loader2Icon
      data-slot="spinner"
      role="status"
      aria-label="加载中"
      className={cn(
        "size-[var(--ds-space-200)] animate-spin text-[var(--ds-icon-subtle)]",
        className,
      )}
      {...props}
    />
  );
}

export { Spinner };
