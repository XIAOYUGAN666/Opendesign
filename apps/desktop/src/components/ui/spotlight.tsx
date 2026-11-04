"use client";

import { Popover as PopoverPrimitive } from "@base-ui/react/popover";
import { cn } from "@/lib/utils";
import { useOverlayMenuLayer } from "./overlay-layer";

// A reusable, explicitly opened hint. The caller owns the trigger and any sequence.
function Spotlight({ modal = true, ...props }: PopoverPrimitive.Root.Props) {
  return <PopoverPrimitive.Root modal={modal} {...props} />;
}
const SpotlightTrigger = PopoverPrimitive.Trigger;
const SpotlightClose = PopoverPrimitive.Close;
const SpotlightTitle = PopoverPrimitive.Title;
const SpotlightDescription = PopoverPrimitive.Description;

function SpotlightContent({
  className,
  children,
  side = "bottom",
  sideOffset = 4,
  align = "center",
  alignOffset = 0,
  ...props
}: PopoverPrimitive.Popup.Props &
  Pick<
    PopoverPrimitive.Positioner.Props,
    "side" | "sideOffset" | "align" | "alignOffset"
  >) {
  const layer = useOverlayMenuLayer();
  return (
    <PopoverPrimitive.Portal>
      <PopoverPrimitive.Backdrop
        data-slot="spotlight-blanket"
        className="pointer-events-none fixed inset-0 bg-[var(--ds-blanket)]"
        style={{ zIndex: layer }}
      />
      <PopoverPrimitive.Positioner
        side={side}
        sideOffset={sideOffset}
        align={align}
        alignOffset={alignOffset}
        className="isolate"
        style={{ zIndex: layer }}
      >
        <PopoverPrimitive.Popup
          data-slot="spotlight-content"
          className={cn(
            "w-72 max-w-(--available-width) rounded-[var(--ds-radius-large)] bg-[var(--ds-surface-overlay)] p-[var(--ds-space-200)] text-[var(--ds-text)] shadow-[var(--ds-shadow-overlay)] ring-1 ring-[var(--ds-border)] outline-none",
            className,
          )}
          {...props}
        >
          <PopoverPrimitive.Arrow
            data-slot="spotlight-arrow"
            className="size-[var(--ds-space-100)] rotate-45 border-[var(--ds-border)] bg-[var(--ds-surface-overlay)] data-[side=bottom]:-top-[var(--ds-space-050)] data-[side=bottom]:border-t data-[side=bottom]:border-l data-[side=top]:-bottom-[var(--ds-space-050)] data-[side=top]:border-r data-[side=top]:border-b data-[side=left]:-right-[var(--ds-space-050)] data-[side=left]:border-t data-[side=left]:border-r data-[side=right]:-left-[var(--ds-space-050)] data-[side=right]:border-b data-[side=right]:border-l ltr:data-[side=inline-start]:-right-[var(--ds-space-050)] ltr:data-[side=inline-start]:border-t ltr:data-[side=inline-start]:border-r rtl:data-[side=inline-start]:-left-[var(--ds-space-050)] rtl:data-[side=inline-start]:border-b rtl:data-[side=inline-start]:border-l ltr:data-[side=inline-end]:-left-[var(--ds-space-050)] ltr:data-[side=inline-end]:border-b ltr:data-[side=inline-end]:border-l rtl:data-[side=inline-end]:-right-[var(--ds-space-050)] rtl:data-[side=inline-end]:border-t rtl:data-[side=inline-end]:border-r"
          />
          {children}
        </PopoverPrimitive.Popup>
      </PopoverPrimitive.Positioner>
    </PopoverPrimitive.Portal>
  );
}
export {
  Spotlight,
  SpotlightTrigger,
  SpotlightContent,
  SpotlightClose,
  SpotlightTitle,
  SpotlightDescription,
};
