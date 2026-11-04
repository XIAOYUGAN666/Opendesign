"use client";

import { Slider as SliderPrimitive } from "@base-ui/react/slider";
import { cn } from "@/lib/utils";

function Slider({
  className,
  defaultValue,
  value,
  min = 0,
  max = 100,
  "aria-label": ariaLabel,
  "aria-labelledby": ariaLabelledBy,
  getAriaLabel,
  getAriaValueText,
  ...props
}: SliderPrimitive.Root.Props &
  Pick<SliderPrimitive.Thumb.Props, "getAriaLabel" | "getAriaValueText">) {
  const values = value ?? defaultValue ?? min;
  const thumbCount = Array.isArray(values) ? values.length : 1;
  return (
    <SliderPrimitive.Root
      className={cn(
        "group/slider data-horizontal:w-full data-vertical:h-full",
        className,
      )}
      data-slot="slider"
      defaultValue={defaultValue}
      value={value}
      min={min}
      max={max}
      thumbAlignment="edge"
      aria-label={ariaLabel}
      aria-labelledby={ariaLabelledBy}
      {...props}
    >
      <SliderPrimitive.Control className="relative flex w-full touch-none items-center select-none data-horizontal:min-h-[var(--ds-space-500)] data-vertical:h-full data-vertical:min-h-40 data-vertical:min-w-[var(--ds-space-500)] data-vertical:flex-col data-disabled:cursor-not-allowed data-disabled:opacity-[var(--ds-opacity-disabled)]">
        <SliderPrimitive.Track
          data-slot="slider-track"
          className="relative grow overflow-hidden rounded-[var(--ds-radius-full)] bg-[var(--ds-background-neutral)] [transition:var(--ds-input-selection)] group-hover/slider:bg-[var(--ds-background-neutral-hovered)] data-horizontal:h-[var(--ds-space-050)] data-horizontal:w-full data-vertical:h-full data-vertical:w-[var(--ds-space-050)] motion-reduce:transition-none"
        >
          <SliderPrimitive.Indicator
            data-slot="slider-range"
            className="bg-[var(--ds-background-neutral-bold)] [transition:var(--ds-input-selection)] group-hover/slider:bg-[var(--ds-background-neutral-bold-hovered)] group-active/slider:bg-[var(--ds-background-neutral-bold-pressed)] data-horizontal:h-full data-vertical:w-full motion-reduce:transition-none"
          />
        </SliderPrimitive.Track>
        {Array.from({ length: thumbCount }, (_, index) => (
          <SliderPrimitive.Thumb
            data-slot="slider-thumb"
            key={index}
            index={index}
            aria-label={ariaLabel}
            aria-labelledby={ariaLabelledBy}
            getAriaLabel={getAriaLabel}
            getAriaValueText={getAriaValueText}
            className="relative block size-[var(--ds-space-200)] shrink-0 rounded-[var(--ds-radius-full)] bg-[var(--ds-background-neutral-bold)] [transition:var(--ds-input-selection)] select-none after:absolute after:-inset-[var(--ds-space-050)] hover:bg-[var(--ds-background-neutral-bold-hovered)] active:bg-[var(--ds-background-neutral-bold-pressed)] focus-within:outline-solid focus-within:outline-[length:var(--ds-border-width-focused)] focus-within:outline-offset-2 focus-within:outline-[var(--ds-border-focused)] data-disabled:pointer-events-none motion-reduce:transition-none"
          />
        ))}
      </SliderPrimitive.Control>
    </SliderPrimitive.Root>
  );
}

export { Slider };
