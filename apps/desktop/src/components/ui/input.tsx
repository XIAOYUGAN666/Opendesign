import * as React from "react";
import { Input as InputPrimitive } from "@base-ui/react/input";

import { cn } from "@/lib/utils";

function Input({ className, type, ...props }: React.ComponentProps<"input">) {
  return (
    <InputPrimitive
      type={type}
      data-slot="input"
      className={cn(
        "h-(--control-height) w-full min-w-0 px-[var(--ds-space-150)] py-[var(--ds-space-050)] file:inline-flex file:h-6 file:border-0 file:bg-transparent file:[font:var(--ds-font-body-small)] file:text-(--ds-text) rounded-[var(--ds-radius-medium)] border-[length:var(--ds-border-width)] border-(--ds-border-input) bg-(--ds-background-input) text-(--ds-text) [font:var(--ds-font-body)] transition-colors outline-none enabled:hover:bg-(--ds-background-input-hovered) focus-visible:border-(--ds-border-focused) focus-visible:outline-solid focus-visible:outline-[length:var(--ds-border-width-focused)] focus-visible:outline-(--ds-border-focused) focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:border-transparent disabled:bg-(--ds-background-disabled) disabled:text-(--ds-text-disabled) aria-invalid:border-(--ds-border-danger) placeholder:text-(--ds-text-subtle)",
        className,
      )}
      {...props}
    />
  );
}

export { Input };
