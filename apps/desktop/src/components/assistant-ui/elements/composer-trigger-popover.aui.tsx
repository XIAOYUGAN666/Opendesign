"use client";

import {
  memo,
  Fragment,
  useRef,
  useCallback,
  useEffect,
  type ComponentPropsWithoutRef,
  type FC,
} from "react";
import {
  ComposerPrimitive,
  unstable_defaultDirectiveFormatter,
  unstable_useTriggerPopoverScopeContext,
  type Unstable_DirectiveFormatter,
  type Unstable_TriggerItem,
} from "@assistant-ui/react";
import { ChevronLeftIcon, ChevronRightIcon, SparklesIcon } from "lucide-react";
import { cn } from "@/lib/utils";

type IconComponent = FC<{ className?: string }>;

type DirectiveBehaviorProps = {
  /** Formatter used to serialize the selected item into composer text. */
  formatter?: Unstable_DirectiveFormatter | undefined;
  /** Called after the directive text has been inserted into the composer. */
  onInserted?: ((item: Unstable_TriggerItem) => void) | undefined;
};

type ActionBehaviorProps = {
  /** Formatter used to serialize the audit-trail chip (when `removeOnExecute` is false). */
  formatter?: Unstable_DirectiveFormatter | undefined;
  /** Invoked with the selected item at the moment of selection. */
  onExecute: (item: Unstable_TriggerItem) => void;
  /** If `true`, strip the trigger text from the composer after executing. @default false */
  removeOnExecute?: boolean | undefined;
};

type ComposerTriggerPopoverBaseProps = Omit<
  ComponentPropsWithoutRef<typeof ComposerPrimitive.Unstable_TriggerPopover>,
  "children"
> & {
  /**
   * Maps icon keys to components. Items look up via `item.metadata?.icon`
   * (string); categories look up via their `id`.
   */
  iconMap?: Record<string, IconComponent>;
  /** Fallback icon when no entry in `iconMap` matches. */
  fallbackIcon?: IconComponent;
  /** Label shown on the back button. @default "Back" */
  backLabel?: string;
  /** Label shown when no categories are available. @default "No items available" */
  emptyCategoriesLabel?: string;
  /** Label shown when no items match. @default "No matching items" */
  emptyItemsLabel?: string;
  /** Label shown while an async adapter is resolving items. @default "Loading…" */
  loadingLabel?: string;
  leading?: React.ReactNode;
  listOverride?: React.ReactNode;
};

type ComposerTriggerPopoverProps = ComposerTriggerPopoverBaseProps &
  (
    | {
        /** Insert-directive behavior. */
        directive: DirectiveBehaviorProps;
        action?: never;
      }
    | {
        /** Action behavior. */
        action: ActionBehaviorProps;
        directive?: never;
      }
  );

function resolveIcon(
  iconKey: string | undefined,
  iconMap: Record<string, IconComponent> | undefined,
  fallback: IconComponent,
): IconComponent {
  if (iconKey && iconMap?.[iconKey]) return iconMap[iconKey]!;
  return fallback;
}

type CategoriesProps = {
  iconMap: Record<string, IconComponent> | undefined;
  fallbackIcon: IconComponent;
  emptyLabel: string;
};

const Categories: FC<CategoriesProps> = ({
  iconMap,
  fallbackIcon,
  emptyLabel,
}) => (
  <ComposerPrimitive.Unstable_TriggerPopoverCategories>
    {(categories) => (
      <div
        data-slot="composer-trigger-popover-categories"
        className="flex flex-col py-1"
      >
        {categories.map((cat) => {
          const Icon = resolveIcon(cat.id, iconMap, fallbackIcon);
          return (
            <ComposerPrimitive.Unstable_TriggerPopoverCategoryItem
              key={cat.id}
              categoryId={cat.id}
              className="hover:bg-accent focus:bg-accent data-[highlighted]:bg-accent flex cursor-pointer items-center justify-between gap-2 px-3 py-2 text-sm transition-colors outline-none"
            >
              <span className="flex items-center gap-2">
                <Icon className="text-muted-foreground size-4" />
                {cat.label}
              </span>
              <ChevronRightIcon className="text-muted-foreground size-4" />
            </ComposerPrimitive.Unstable_TriggerPopoverCategoryItem>
          );
        })}
        {categories.length === 0 && (
          <div className="text-muted-foreground px-3 py-2 text-sm">
            {emptyLabel}
          </div>
        )}
      </div>
    )}
  </ComposerPrimitive.Unstable_TriggerPopoverCategories>
);

type ItemsProps = {
  iconMap: Record<string, IconComponent> | undefined;
  fallbackIcon: IconComponent;
  backLabel: string;
  emptyLabel: string;
  loadingLabel: string;
};

const Items: FC<ItemsProps> = ({
  iconMap,
  fallbackIcon,
  backLabel,
  emptyLabel,
  loadingLabel,
}) => {
  const { isLoading, highlightedIndex, items } =
    unstable_useTriggerPopoverScopeContext();
  const listRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // Presentation only: upstream continues to own keyboard/highlight state.
    listRef.current
      ?.querySelector<HTMLElement>("[data-highlighted]")
      ?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [highlightedIndex, items]);
  return (
    <ComposerPrimitive.Unstable_TriggerPopoverItems className="flex min-h-0 flex-1 flex-col">
      {(items) => (
        <div
          data-slot="composer-trigger-popover-items"
          ref={listRef}
          className="min-h-0 flex-1 overflow-y-auto overscroll-contain"
        >
          <ComposerPrimitive.Unstable_TriggerPopoverBack className="text-muted-foreground hover:bg-accent flex cursor-pointer items-center gap-1.5 border-b px-3 py-2 text-xs tracking-wide uppercase transition-colors">
            <ChevronLeftIcon className="size-3.5" />
            {backLabel}
          </ComposerPrimitive.Unstable_TriggerPopoverBack>

          <div className="px-1 py-1">
            {items.map((item, index) => {
              const iconKey =
                typeof item.metadata?.icon === "string"
                  ? item.metadata.icon
                  : undefined;
              const Icon = resolveIcon(iconKey, iconMap, fallbackIcon);
              const section = item.metadata?.section;
              const source = item.metadata?.source;
              return (
                <Fragment key={item.id}>
                  {typeof section === "string" && section !== items[index - 1]?.metadata?.section && (
                    <div className="px-2 pb-1 pt-2 text-xs text-muted-foreground">{section}</div>
                  )}
                <ComposerPrimitive.Unstable_TriggerPopoverItem
                  item={item}
                  index={index}
                  className="hover:bg-accent focus:bg-accent data-[highlighted]:bg-accent flex w-full cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 text-start transition-colors outline-none"
                >
                  <Icon className="text-foreground size-3.5 shrink-0" />
                  <span className="max-w-[45%] shrink-0 truncate text-sm">
                    {item.label}
                  </span>
                  {typeof source === "string" && <span className="shrink-0 rounded-full border px-1.5 text-[10px] text-muted-foreground">{source}</span>}
                  {item.description && (
                    <span className="text-muted-foreground min-w-0 truncate text-xs leading-tight">
                      {item.description}
                    </span>
                  )}
                </ComposerPrimitive.Unstable_TriggerPopoverItem>
                </Fragment>
              );
            })}
            {items.length === 0 && (
              <div className="text-muted-foreground px-3 py-2 text-sm">
                {isLoading ? loadingLabel : emptyLabel}
              </div>
            )}
          </div>
        </div>
      )}
    </ComposerPrimitive.Unstable_TriggerPopoverItems>
  );
};

// The official matcher receives both the serialized draft and a Lexical text node.
function matchReferenceTrigger(text: string, trigger: string, cursor: number) {
  const beforeCursor = text.slice(0, cursor);
  for (let offset = beforeCursor.length - 1; offset >= 0; offset--) {
    if (/\s/u.test(beforeCursor[offset]!)) return null;
    if (!beforeCursor.startsWith(trigger, offset)) continue;
    const prefix = beforeCursor.slice(0, offset);
    if (prefix && !/\s/u.test(prefix[prefix.length - 1]!)) {
      const last = unstable_defaultDirectiveFormatter.parse(prefix).at(-1);
      if (
        last?.kind !== "mention" ||
        (last.type !== "skill" && last.type !== "plugin" && last.type !== "subagent") ||
        !prefix.endsWith(unstable_defaultDirectiveFormatter.serialize(last))
      )
        continue;
    }
    return {
      query: beforeCursor.slice(offset + trigger.length),
      offset,
      endOffset: cursor,
    };
  }
  return null;
}

/**
 * Pre-built popover UI for a trigger-driven picker (mentions, slash commands, etc).
 * Pass exactly one of `directive` (inserts a chip) or `action` (fires a handler).
 */
const ComposerTriggerPopoverImpl: FC<ComposerTriggerPopoverProps> = ({
  iconMap,
  fallbackIcon = SparklesIcon,
  backLabel = "Back",
  emptyCategoriesLabel = "No items available",
  emptyItemsLabel = "No matching items",
  loadingLabel = "Loading…",
  leading,
  listOverride,
  className,
  directive,
  action,
  ...props
}) => {
  // Keep popover geometry aligned with the composer.
  const measure = useCallback((element: HTMLDivElement | null) => {
    const shell = element?.parentElement;
    if (!element || !shell) return;
    const update = () => {
      const top = shell.getBoundingClientRect().top;
      const viewportTop = window.visualViewport?.offsetTop ?? 0;
      element.style.maxHeight = `${Math.max(0, top - viewportTop - 16)}px`;
    };
    update();
    const observer = new ResizeObserver(update);
    observer.observe(shell);
    window.addEventListener("resize", update);
    window.addEventListener("scroll", update, true);
    window.visualViewport?.addEventListener("resize", update);
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", update);
      window.removeEventListener("scroll", update, true);
      window.visualViewport?.removeEventListener("resize", update);
    };
  }, []);
  const warnedRef = useRef(false);
  if (
    process.env.NODE_ENV !== "production" &&
    !warnedRef.current &&
    Boolean(directive) === Boolean(action)
  ) {
    warnedRef.current = true;
    console.warn(
      "[assistant-ui] ComposerTriggerPopover requires exactly one of `directive` or `action` props.",
    );
  }

  return (
    <ComposerPrimitive.Unstable_TriggerPopover
      ref={measure}
      data-slot="composer-trigger-popover"
      className={cn(
        "aui-composer-trigger-popover bg-popover text-popover-foreground absolute start-0 bottom-full z-50 mb-2 flex h-80 w-full flex-col overflow-hidden rounded-2xl border shadow-sm",
        className,
      )}
      {...props}
      matcher={
        props.matcher ??
        (directive &&
        (directive.formatter === undefined ||
          directive.formatter === unstable_defaultDirectiveFormatter) &&
        (props.char === "@" || props.char === "/")
          ? matchReferenceTrigger
          : undefined)
      }
    >
      {directive ? (
        <ComposerPrimitive.Unstable_TriggerPopover.Directive
          formatter={directive.formatter ?? unstable_defaultDirectiveFormatter}
          onInserted={directive.onInserted}
        />
      ) : action ? (
        <ComposerPrimitive.Unstable_TriggerPopover.Action
          formatter={action.formatter ?? unstable_defaultDirectiveFormatter}
          onExecute={action.onExecute}
          removeOnExecute={action.removeOnExecute}
        />
      ) : null}
      <PopoverHeading label={props["aria-label"]} />
      {leading}
      {listOverride ?? <><Categories
        iconMap={iconMap}
        fallbackIcon={fallbackIcon}
        emptyLabel={emptyCategoriesLabel}
      />
      <Items
        iconMap={iconMap}
        fallbackIcon={fallbackIcon}
        backLabel={backLabel}
        emptyLabel={emptyItemsLabel}
        loadingLabel={loadingLabel}
      /></>}
    </ComposerPrimitive.Unstable_TriggerPopover>
  );
};
const PopoverHeading: FC<{ label?: string }> = ({ label }) => {
  const { open } = unstable_useTriggerPopoverScopeContext();
  return open ? (
    <div
      data-slot="composer-trigger-popover-heading"
      className="text-muted-foreground shrink-0 px-3 pt-3 pb-1 text-xs"
    >
      {label}
    </div>
  ) : null;
};
ComposerTriggerPopoverImpl.displayName = "ComposerTriggerPopover";

export const ComposerTriggerPopover = memo(
  ComposerTriggerPopoverImpl,
) as FC<ComposerTriggerPopoverProps>;
