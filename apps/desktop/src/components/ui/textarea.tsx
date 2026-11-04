import * as React from "react";

import { cn } from "@/lib/utils";

function Textarea({ className, ...props }: React.ComponentProps<"textarea">) {
  return (
    <textarea
      data-slot="textarea"
      className={cn(
        "flex field-sizing-content min-h-16 w-full px-[var(--ds-space-150)] py-[var(--ds-space-100)] rounded-[var(--ds-radius-medium)] border-[length:var(--ds-border-width)] border-(--ds-border-input) bg-(--ds-background-input) text-(--ds-text) [font:var(--ds-font-body)] transition-colors outline-none enabled:hover:bg-(--ds-background-input-hovered) focus-visible:border-(--ds-border-focused) focus-visible:outline-solid focus-visible:outline-[length:var(--ds-border-width-focused)] focus-visible:outline-(--ds-border-focused) focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:border-transparent disabled:bg-(--ds-background-disabled) disabled:text-(--ds-text-disabled) aria-invalid:border-(--ds-border-danger) placeholder:text-(--ds-text-subtle)",
        className,
      )}
      {...props}
    />
  );
}

export { Textarea };
