"use client";

import { NavigationMenu as NavigationMenuPrimitive } from "@base-ui/react/navigation-menu";
import { cva } from "class-variance-authority";
import { cn } from "@/lib/utils";
import { useOverlayMenuLayer } from "./overlay-layer";

import { ChevronDownIcon } from "lucide-react";

function NavigationMenu({
  align = "start",
  className,
  children,
  ...props
}: NavigationMenuPrimitive.Root.Props &
  Pick<NavigationMenuPrimitive.Positioner.Props, "align">) {
  return (
    <NavigationMenuPrimitive.Root
      data-slot="navigation-menu"
      className={cn(
        "group/navigation-menu relative flex max-w-max flex-1 items-center justify-center",
        className,
      )}
      {...props}
    >
      {children}
      <NavigationMenuPositioner align={align} />
    </NavigationMenuPrimitive.Root>
  );
}

function NavigationMenuList({
  className,
  ...props
}: React.ComponentPropsWithRef<typeof NavigationMenuPrimitive.List>) {
  return (
    <NavigationMenuPrimitive.List
      data-slot="navigation-menu-list"
      className={cn(
        "group flex flex-1 list-none items-center justify-center gap-0",
        className,
      )}
      {...props}
    />
  );
}

function NavigationMenuItem({
  className,
  ...props
}: React.ComponentPropsWithRef<typeof NavigationMenuPrimitive.Item>) {
  return (
    <NavigationMenuPrimitive.Item
      data-slot="navigation-menu-item"
      className={cn("relative", className)}
      {...props}
    />
  );
}

const navigationMenuTriggerStyle = cva(
  "motion-reduce:transition-none! group/navigation-menu-trigger inline-flex h-9 w-max items-center justify-center rounded-[var(--ds-radius-large)] px-2.5 py-1.5 text-sm font-medium transition-colors duration-[var(--ds-duration-short)] ease-[var(--ds-easing-out-practical)] outline-none hover:bg-[var(--ds-background-neutral-subtle-hovered)] focus:bg-[var(--ds-background-neutral-subtle-hovered)] focus-visible:ring-3 focus-visible:ring-[var(--ds-border-focused)] focus-visible:outline-1 disabled:pointer-events-none disabled:opacity-50 data-popup-open:bg-[var(--ds-background-selected)] data-popup-open:hover:bg-[var(--ds-background-neutral-subtle-hovered)] data-open:bg-[var(--ds-background-selected)] data-open:hover:bg-[var(--ds-background-neutral-subtle-hovered)] data-open:focus:bg-[var(--ds-background-neutral-subtle-hovered)]",
);

function NavigationMenuTrigger({
  className,
  children,
  ...props
}: NavigationMenuPrimitive.Trigger.Props) {
  return (
    <NavigationMenuPrimitive.Trigger
      data-slot="navigation-menu-trigger"
      className={cn(navigationMenuTriggerStyle(), "group", className)}
      {...props}
    >
      {children} <ChevronDownIcon />
    </NavigationMenuPrimitive.Trigger>
  );
}

function NavigationMenuContent({
  className,
  ...props
}: NavigationMenuPrimitive.Content.Props) {
  return (
    <NavigationMenuPrimitive.Content
      data-slot="navigation-menu-content"
      className={cn(
        "motion-reduce:animate-none! motion-reduce:transition-none! data-ending-style:data-activation-direction=left:translate-x-[50%] data-ending-style:data-activation-direction=right:translate-x-[-50%] data-starting-style:data-activation-direction=left:translate-x-[-50%] data-starting-style:data-activation-direction=right:translate-x-[50%] h-full w-auto p-1 transition-[opacity,transform,translate] duration-[var(--ds-duration-short)] ease-[var(--ds-easing-out-practical)] group-data-[viewport=false]/navigation-menu:rounded-[var(--ds-radius-large)] group-data-[viewport=false]/navigation-menu:bg-[var(--ds-surface-overlay)] group-data-[viewport=false]/navigation-menu:text-[var(--ds-text)] group-data-[viewport=false]/navigation-menu:shadow group-data-[viewport=false]/navigation-menu:ring-1 group-data-[viewport=false]/navigation-menu:ring-[var(--ds-border)] group-data-[viewport=false]/navigation-menu:duration-[var(--ds-duration-short)] data-ending-style:opacity-0 data-starting-style:opacity-0 data-[motion=from-end]:slide-in-from-right-52 data-[motion=from-start]:slide-in-from-left-52 data-[motion=to-end]:slide-out-to-right-52 data-[motion=to-start]:slide-out-to-left-52 data-[motion^=from-]:animate-in data-[motion^=from-]:fade-in data-[motion^=to-]:animate-out data-[motion^=to-]:fade-out group-data-[viewport=false]/navigation-menu:data-open:animate-in group-data-[viewport=false]/navigation-menu:data-open:fade-in-0 group-data-[viewport=false]/navigation-menu:data-open:zoom-in-95 group-data-[viewport=false]/navigation-menu:data-closed:animate-out group-data-[viewport=false]/navigation-menu:data-closed:fade-out-0 group-data-[viewport=false]/navigation-menu:data-closed:zoom-out-95",
        className,
      )}
      {...props}
    />
  );
}

function NavigationMenuPositioner({
  className,
  side = "bottom",
  sideOffset = 8,
  align = "start",
  alignOffset = 0,
  ...props
}: NavigationMenuPrimitive.Positioner.Props) {
  const menuLayer = useOverlayMenuLayer();
  return (
    <NavigationMenuPrimitive.Portal>
      <NavigationMenuPrimitive.Positioner
        style={{ zIndex: menuLayer }}
        side={side}
        sideOffset={sideOffset}
        align={align}
        alignOffset={alignOffset}
        className={cn(
          "motion-reduce:transition-none! isolate h-(--positioner-height) w-(--positioner-width) max-w-(--available-width) transition-[top,left,right,bottom] duration-[var(--ds-duration-short)] ease-[var(--ds-easing-out-practical)] data-instant:transition-none data-[side=bottom]:before:top-[-10px] data-[side=bottom]:before:right-0 data-[side=bottom]:before:left-0",
          className,
        )}
        {...props}
      >
        <NavigationMenuPrimitive.Popup className="motion-reduce:transition-none! data-[ending-style]:easing-[ease] xs:w-(--popup-width) relative h-(--popup-height) w-(--popup-width) origin-(--transform-origin) rounded-[var(--ds-radius-large)] bg-[var(--ds-surface-overlay)] text-[var(--ds-text)] shadow ring-1 ring-[var(--ds-border)] transition-[opacity,transform,width,height,scale,translate] duration-[var(--ds-duration-short)] ease-[var(--ds-easing-out-practical)] outline-none data-ending-style:scale-90 data-ending-style:opacity-0 data-ending-style:duration-[var(--ds-duration-xshort)] data-starting-style:scale-90 data-starting-style:opacity-0">
          <NavigationMenuPrimitive.Viewport className="relative size-full overflow-hidden" />
        </NavigationMenuPrimitive.Popup>
      </NavigationMenuPrimitive.Positioner>
    </NavigationMenuPrimitive.Portal>
  );
}

function NavigationMenuLink({
  className,
  ...props
}: NavigationMenuPrimitive.Link.Props) {
  return (
    <NavigationMenuPrimitive.Link
      data-slot="navigation-menu-link"
      className={cn(
        "motion-reduce:transition-none! flex items-center gap-[var(--ds-space-100)] rounded-[var(--ds-radius-large)] p-[var(--ds-space-100)] text-sm transition-colors duration-[var(--ds-duration-short)] ease-[var(--ds-easing-out-practical)] outline-none hover:bg-[var(--ds-background-neutral-subtle-hovered)] focus:bg-[var(--ds-background-neutral-subtle-hovered)] focus-visible:ring-3 focus-visible:ring-[var(--ds-border-focused)] focus-visible:outline-1 in-data-[slot=navigation-menu-content]:rounded-[var(--ds-radius-medium)] data-active:bg-[var(--ds-background-selected)] data-active:hover:bg-[var(--ds-background-neutral-subtle-hovered)] data-active:focus:bg-[var(--ds-background-neutral-subtle-hovered)] [&_svg:not([class*='size-'])]:size-4",
        className,
      )}
      {...props}
    />
  );
}

function NavigationMenuIndicator({
  className,
  ...props
}: React.ComponentPropsWithRef<typeof NavigationMenuPrimitive.Icon>) {
  return (
    <NavigationMenuPrimitive.Icon
      data-slot="navigation-menu-indicator"
      className={cn(
        "motion-reduce:animate-none! motion-reduce:transition-none! top-full z-1 flex h-1.5 items-end justify-center overflow-hidden data-[state=hidden]:animate-out data-[state=hidden]:fade-out data-[state=visible]:animate-in data-[state=visible]:fade-in",
        className,
      )}
      {...props}
    >
      <div className="relative top-[60%] h-2 w-2 rotate-45 rounded-tl-sm bg-[var(--ds-border)] shadow-[var(--ds-shadow-overlay)]" />
    </NavigationMenuPrimitive.Icon>
  );
}

export {
  NavigationMenu,
  NavigationMenuContent,
  NavigationMenuIndicator,
  NavigationMenuItem,
  NavigationMenuLink,
  NavigationMenuList,
  NavigationMenuTrigger,
  navigationMenuTriggerStyle,
  NavigationMenuPositioner,
};
