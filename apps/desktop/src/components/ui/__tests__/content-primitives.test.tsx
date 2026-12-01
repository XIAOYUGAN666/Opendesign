import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Card, CardAction, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Empty, EmptyDescription, EmptyTitle } from "@/components/ui/empty";
import { Button } from "@/components/ui/button";

test("draggable_surface_and_menu_are_distinct_targets", async () => {
  const user = userEvent.setup();
  const startDrag = jest.fn();
  const manage = jest.fn();

  render(
    <Card surface="raised" aria-label="可移动知识库">
      <CardHeader>
        <CardTitle>木结构资料</CardTitle>
        <CardAction>
          <Button
            type="button"
            aria-label="拖动木结构资料"
            data-drag-handle=""
            onPointerDown={startDrag}
          >
            拖动
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger
              render={<Button type="button" aria-label="更多操作" />}
            >
              更多
            </DropdownMenuTrigger>
            <DropdownMenuContent>
              <DropdownMenuItem onClick={manage}>管理</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </CardAction>
      </CardHeader>
    </Card>,
  );
  render(<Card data-testid="static-card">静态内容</Card>);

  const card = screen.getByLabelText("可移动知识库");
  const staticCard = screen.getByTestId("static-card");
  const dragHandle = screen.getByRole("button", { name: "拖动木结构资料" });
  const menuTrigger = screen.getByRole("button", { name: "更多操作" });

  expect(card).toHaveAttribute("data-surface", "raised");
  expect(card).toHaveClass("bg-card", "shadow-[var(--ds-shadow-raised)]");
  expect(staticCard).toHaveAttribute("data-surface", "default");
  expect(staticCard).toHaveClass("bg-background", "shadow-none");
  expect(card).not.toHaveAttribute("draggable", "true");
  expect(dragHandle).not.toContainElement(menuTrigger);

  fireEvent.pointerDown(dragHandle);
  expect(startDrag).toHaveBeenCalledTimes(1);
  startDrag.mockClear();

  await user.click(menuTrigger);
  await user.click(await screen.findByRole("menuitem", { name: "管理" }));

  expect(startDrag).not.toHaveBeenCalled();
  expect(manage).toHaveBeenCalledTimes(1);
});

test("status_count_and_tag_have_distinct_semantics", () => {
  render(
    <div>
      <Badge variant="status" tone="success">
        已完成
      </Badge>
      <Badge variant="count" aria-label="7 个结果">
        7
      </Badge>
      <Badge variant="tag">木结构</Badge>
    </div>,
  );

  const status = screen.getByText("已完成");
  const count = screen.getByLabelText("7 个结果");
  const tag = screen.getByText("木结构");

  expect(status).toHaveAttribute("data-variant", "status");
  expect(status).toHaveAttribute("data-tone", "success");
  expect(count).toHaveAttribute("data-variant", "count");
  expect(tag).toHaveAttribute("data-variant", "tag");
  expect(status).toHaveClass("bg-[var(--ds-background-success)]");
  expect(count).toHaveClass("tabular-nums");
  expect(tag).not.toHaveClass("tabular-nums");
});

test("missing_avatar_or_image_has_accessible_fallback", () => {
  expect(() => require("@/components/ui/aspect-ratio")).not.toThrow();
  const { AspectRatio } =
    require("@/components/ui/aspect-ratio") as typeof import("@/components/ui/aspect-ratio");

  render(
    <>
      <Avatar role="img" aria-label="张三">
        <AvatarImage alt="" />
        <AvatarFallback>张</AvatarFallback>
      </Avatar>
      <AspectRatio ratio={4 / 3}>
        <img alt="结构模型预览不可用" />
      </AspectRatio>
    </>,
  );

  expect(screen.getByRole("img", { name: "张三" })).toHaveTextContent("张");
  expect(
    screen.getByRole("img", { name: "结构模型预览不可用" }),
  ).toBeInTheDocument();
  expect(document.querySelector('[data-slot="aspect-ratio"]')).toHaveStyle({
    "--ratio": "1.3333333333333333",
  });
});

test("long_title_does_not_hide_actions", () => {
  render(
    <Card>
      <CardHeader>
        <CardTitle>
          超长标题 木结构光伏建筑工程资料汇编与施工图审查说明
        </CardTitle>
        <CardAction>
          <Button aria-label="打开更多选项">更多</Button>
        </CardAction>
      </CardHeader>
    </Card>,
  );

  const title = screen.getByText(
    "超长标题 木结构光伏建筑工程资料汇编与施工图审查说明",
  );
  const action = screen.getByRole("button", { name: "打开更多选项" });

  expect(title).toHaveClass("min-w-0", "break-words");
  expect(action).toBeVisible();
  expect(action.parentElement).toHaveClass("shrink-0");
});

test("empty_error_and_no_match_are_distinct", () => {
  render(
    <>
      <Empty variant="error">
        <EmptyTitle>目录加载失败</EmptyTitle>
        <EmptyDescription>请检查连接后重试。</EmptyDescription>
      </Empty>
      <Empty variant="no-match">
        <EmptyTitle>没有匹配结果</EmptyTitle>
        <EmptyDescription>调整筛选条件后再试。</EmptyDescription>
      </Empty>
    </>,
  );

  const error = screen.getByRole("alert");
  const noMatch = screen.getByRole("status");

  expect(error).toHaveAttribute("data-state", "error");
  expect(noMatch).toHaveAttribute("data-state", "no-match");
  expect(error).not.toHaveAttribute("aria-live", "off");
  expect(noMatch).not.toHaveClass("bg-feedback-error");
});
