import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import {
  NavigationMenu,
  NavigationMenuContent,
  NavigationMenuIndicator,
  NavigationMenuItem,
  NavigationMenuLink,
  NavigationMenuList,
  NavigationMenuTrigger,
} from "@/components/ui/navigation-menu";
import userEvent from "@testing-library/user-event";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Pagination,
  PaginationContent,
  PaginationItem,
  PaginationLink,
} from "@/components/ui/pagination";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  Sheet,
  SheetContent,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Spotlight,
  SpotlightTrigger,
  SpotlightContent,
  SpotlightTitle,
  SpotlightClose,
} from "@/components/ui/spotlight";

it("dialog_menu_portal_respects_layer_and_returns_focus", async () => {
  render(
    <Dialog>
      <DialogTrigger>打开</DialogTrigger>
      <DialogContent>
        <DialogTitle>设置</DialogTitle>
        <DropdownMenu>
          <DropdownMenuTrigger>操作</DropdownMenuTrigger>
          <DropdownMenuContent>
            <DropdownMenuItem>编辑</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </DialogContent>
    </Dialog>,
  );
  const trigger = screen.getByRole("button", { name: "打开" });
  fireEvent.click(trigger);
  expect(screen.getByText("设置")).toHaveClass("text-heading-small");
  fireEvent.click(screen.getByRole("button", { name: "操作" }));
  const menu = await screen.findByRole("menu");
  expect(menu).toHaveClass("motion-reduce:animate-none!");
  expect(screen.getByRole("dialog")).toHaveClass("motion-reduce:animate-none!");
  expect(document.querySelector('[data-slot="dialog-overlay"]')).toHaveClass(
    "motion-reduce:animate-none!",
  );
  expect(menu.parentElement).toHaveStyle({
    zIndex: "var(--layer-dialog-menu)",
  });
  fireEvent.keyDown(menu, { key: "Escape" });
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "操作" })).toHaveFocus(),
  );
  fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
  await waitFor(() => expect(trigger).toHaveFocus());
});

it("escape_or_backdrop_is_never_approval", async () => {
  const approve = jest.fn();
  render(
    <Dialog>
      <DialogTrigger>打开</DialogTrigger>
      <DialogContent>
        <DialogTitle>审批</DialogTitle>
        <button onClick={approve}>批准</button>
      </DialogContent>
    </Dialog>,
  );
  fireEvent.click(screen.getByRole("button", { name: "打开" }));
  fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
  await waitFor(() =>
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
  );
  fireEvent.click(screen.getByRole("button", { name: "打开" }));
  fireEvent.pointerDown(
    document.querySelector('[data-slot="dialog-overlay"]')!,
  );
  fireEvent.click(document.querySelector('[data-slot="dialog-overlay"]')!);
  await waitFor(() =>
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
  );
  expect(approve).not.toHaveBeenCalled();
});

it("tabs_keyboard_and_active_state", async () => {
  render(
    <Tabs defaultValue="one">
      <TabsList>
        <TabsTrigger value="one">一</TabsTrigger>
        <TabsTrigger value="two">二</TabsTrigger>
      </TabsList>
      <TabsContent value="one">内容一</TabsContent>
      <TabsContent value="two">内容二</TabsContent>
    </Tabs>,
  );
  const first = screen.getByRole("tab", { name: "一" });
  expect(first).toHaveClass(
    "focus-visible:outline-[length:var(--ds-border-width-focused)]",
    "focus-visible:outline-solid",
    "focus-visible:outline-offset-2",
  );
  expect(first).toHaveClass("motion-reduce:transition-none!");
  expect(first).toHaveClass("motion-reduce:after:transition-none!");
  act(() => first.focus());
  fireEvent.keyDown(first, { key: "ArrowRight" });
  await waitFor(() =>
    expect(screen.getByRole("tab", { name: "二" })).toHaveFocus(),
  );
  expect(screen.getByRole("tab", { name: "二" })).toHaveFocus();
  await userEvent.keyboard("{Enter}");
  expect(screen.getByRole("tab", { name: "二" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  expect(screen.getByRole("tabpanel", { name: "二" })).toHaveTextContent(
    "内容二",
  );
});

it("pagination_is_navigation", () => {
  render(
    <Pagination>
      <PaginationContent>
        <PaginationItem>
          <PaginationLink href="?page=2" isActive>
            2
          </PaginationLink>
        </PaginationItem>
      </PaginationContent>
    </Pagination>,
  );
  expect(screen.getByRole("navigation")).toContainElement(
    screen.getByRole("link", { name: "2" }),
  );
  expect(screen.getByRole("link", { name: "2" })).toHaveAttribute(
    "href",
    "?page=2",
  );
  expect(screen.getByRole("link", { name: "2" })).toHaveAttribute(
    "aria-current",
    "page",
  );
});

it("tooltip_has_no_interactive_content", async () => {
  render(
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger>信息</TooltipTrigger>
        <TooltipContent>补充说明</TooltipContent>
      </Tooltip>
    </TooltipProvider>,
  );
  fireEvent.focus(screen.getByRole("button", { name: "信息" }));
  const tooltip = await screen.findByText("补充说明");
  expect(tooltip).toHaveTextContent("补充说明");
  expect(tooltip.querySelector("[aria-hidden=true]")).toHaveClass(
    "rounded-[var(--ds-radius-xsmall)]",
  );
  expect(tooltip).toHaveClass("motion-reduce:animate-none!");
  expect(
    tooltip.querySelector("button, a, input, select, textarea, [tabindex]"),
  ).toBeNull();
});

it("sheet_and_scroll_area_keep_keyboard_access", async () => {
  render(
    <Sheet>
      <SheetTrigger>打开面板</SheetTrigger>
      <SheetContent>
        <SheetTitle>面板</SheetTitle>
        <ScrollArea aria-label="滚动内容">
          <button>内部操作</button>
        </ScrollArea>
      </SheetContent>
    </Sheet>,
  );
  const trigger = screen.getByRole("button", { name: "打开面板" });
  fireEvent.click(trigger);
  expect(screen.getByText("面板")).toHaveClass("text-heading-small");
  expect(
    document.querySelector('[data-slot="scroll-area-viewport"]'),
  ).toHaveClass(
    "focus-visible:outline-[length:var(--ds-border-width-focused)]",
    "focus-visible:outline-solid",
    "focus-visible:outline-offset-2",
  );
  expect(screen.getByRole("dialog", { name: "面板" })).toHaveClass(
    "motion-reduce:transition-none!",
  );
  expect(document.querySelector('[data-slot="sheet-overlay"]')).toHaveClass(
    "motion-reduce:transition-none!",
  );
  expect(screen.getByRole("dialog", { name: "面板" })).toContainElement(
    screen.getByRole("button", { name: "内部操作" }),
  );
  fireEvent.keyDown(screen.getByRole("dialog"), { key: "Escape" });
  await waitFor(() => expect(trigger).toHaveFocus());
});

it("spotlight_uses_explicit_trigger_blanket_and_close", async () => {
  render(
    <Spotlight>
      <SpotlightTrigger>提示</SpotlightTrigger>
      <SpotlightContent>
        <SpotlightTitle>新提示</SpotlightTitle>
        <SpotlightClose>关闭提示</SpotlightClose>
      </SpotlightContent>
    </Spotlight>,
  );
  expect(screen.queryByText("新提示")).not.toBeInTheDocument();
  const trigger = screen.getByRole("button", { name: "提示" });
  fireEvent.click(trigger);
  expect(await screen.findByText("新提示")).toBeInTheDocument();
  const arrow = document.querySelector<HTMLElement>(
    '[data-slot="spotlight-arrow"]',
  );
  const popup = document.querySelector('[data-slot="spotlight-content"]');
  expect(popup).toContainElement(arrow);
  expect(arrow).toHaveAttribute("aria-hidden", "true");
  expect(arrow).toHaveAttribute("data-side", popup?.getAttribute("data-side"));
  expect(arrow).toHaveClass("bg-[var(--ds-surface-overlay)]");
  expect(arrow).toHaveClass("border-[var(--ds-border)]");
  expect(
    document.querySelector('[data-slot="spotlight-blanket"]'),
  ).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "关闭提示" }));
  await waitFor(() => expect(trigger).toHaveFocus());
});

it("navigation_menu_preserves_keyboard_links_and_reduced_motion_rules", async () => {
  render(
    <NavigationMenu defaultValue="docs">
      <NavigationMenuList>
        <NavigationMenuItem value="docs">
          <NavigationMenuTrigger>文档</NavigationMenuTrigger>
          <NavigationMenuIndicator />
          <NavigationMenuContent>
            <NavigationMenuLink href="/docs">打开文档</NavigationMenuLink>
          </NavigationMenuContent>
        </NavigationMenuItem>
      </NavigationMenuList>
    </NavigationMenu>,
  );
  const trigger = screen.getByRole("button", { name: "文档" });
  const link = await screen.findByRole("link", { name: "打开文档" });
  expect(link).toHaveAttribute("href", "/docs");
  expect(trigger).toHaveClass("motion-reduce:transition-none!");
  expect(link).toHaveClass("motion-reduce:transition-none!");
  const content = document.querySelector(
    '[data-slot="navigation-menu-content"]',
  );
  expect(content).toHaveClass("motion-reduce:animate-none!");
  expect(content).toHaveClass("motion-reduce:transition-none!");
  const positioner = content
    ?.closest("[data-base-ui-portal]")
    ?.querySelector("[data-side]");
  expect(positioner).toHaveClass("motion-reduce:transition-none!");
  expect(positioner?.firstElementChild).toHaveClass(
    "motion-reduce:transition-none!",
  );
  expect(
    document.querySelector('[data-slot="navigation-menu-indicator"]'),
  ).toHaveClass("motion-reduce:animate-none!");
});

it("alert_dialog_and_popover_expose_reduced_motion_rules", async () => {
  const alert = render(
    <AlertDialog defaultOpen>
      <AlertDialogContent>
        <AlertDialogTitle>警告</AlertDialogTitle>
      </AlertDialogContent>
    </AlertDialog>,
  );
  expect(screen.getByText("警告")).toHaveClass("text-heading-small");
  expect(screen.getByRole("alertdialog")).toHaveClass(
    "motion-reduce:animate-none!",
  );
  expect(
    document.querySelector('[data-slot="alert-dialog-overlay"]'),
  ).toHaveClass("motion-reduce:animate-none!");
  alert.unmount();
  render(
    <Popover>
      <PopoverTrigger>帮助</PopoverTrigger>
      <PopoverContent>说明</PopoverContent>
    </Popover>,
  );
  fireEvent.click(screen.getByRole("button", { name: "帮助" }));
  expect(await screen.findByText("说明")).toHaveClass(
    "motion-reduce:animate-none!",
  );
});
