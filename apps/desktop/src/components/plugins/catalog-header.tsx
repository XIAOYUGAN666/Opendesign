"use client";
import {
  Boxes,
  ChevronDown,
  ChevronRight,
  RefreshCw,
  Search,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  InputGroup,
  InputGroupAddon,
  InputGroupInput,
} from "@/components/ui/input-group";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { Separator } from "@/components/ui/separator";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu";
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectSeparator,
} from "@/components/ui/select";
import {
  Breadcrumb,
  BreadcrumbList,
  BreadcrumbItem,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import {
  catalogCategoryPresentation,
  type CatalogKind,
} from "@/lib/plugins/catalog-model";

export function CatalogBreadcrumb({
  kind,
  title,
  onBack,
}: {
  kind: CatalogKind;
  title: string;
  onBack: () => void;
}) {
  return (
    <Breadcrumb className="shrink-0 border-b bg-background px-6 py-4 [scrollbar-gutter:stable] lg:px-8">
      <BreadcrumbList>
        <BreadcrumbItem>
          <Button
            aria-label={kind === "plugin" ? "返回插件" : "返回技能"}
            variant="soft-selected"
            size="sm"
            onClick={onBack}
          >
            {kind === "plugin" ? "插件" : "技能"}
          </Button>
        </BreadcrumbItem>
        <BreadcrumbSeparator />
        <BreadcrumbItem>
          <BreadcrumbPage>{title}</BreadcrumbPage>
        </BreadcrumbItem>
      </BreadcrumbList>
    </Breadcrumb>
  );
}
export function CatalogHeader({
  kind,
  view,
  search,
  category,
  categories = [],
  onSearch,
  onViewChange,
  onKindChange,
  onCategoryChange,
  onRefresh,
  onUpload,
  refreshing,
  categoryPage = null,
}: {
  kind: CatalogKind;
  view: "discover" | "installed";
  search: string;
  category: string | null;
  categories?: readonly string[];
  onSearch: (value: string) => void;
  onViewChange: (value: "discover" | "installed") => void;
  onKindChange: (value: CatalogKind) => void;
  onCategoryChange: (value: string | null) => void;
  onRefresh: () => void;
  onUpload: () => void;
  refreshing: boolean;
  categoryPage?: string | null;
}) {
  const description = categoryPage
    ? catalogCategoryPresentation(categoryPage)
    : null;
  return (
    <header className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-5">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">
            {description?.name ?? "插件"}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {description?.description ??
              "发现和管理插件与技能，扩展智能体的能力。"}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <InputGroup className="w-60">
            <InputGroupAddon>
              <Search />
            </InputGroupAddon>
            <InputGroupInput
              aria-label={kind === "plugin" ? "搜索插件" : "搜索技能"}
              placeholder={kind === "plugin" ? "搜索插件" : "搜索技能"}
              type="search"
              value={search}
              onChange={(event) => onSearch(event.target.value)}
            />
          </InputGroup>
          <Button
            variant="ghost"
            size="icon"
            aria-label="刷新市场"
            aria-busy={refreshing}
            disabled={refreshing}
            onClick={onRefresh}
          >
            <RefreshCw className={refreshing ? "animate-spin" : undefined} />
          </Button>
          {!categoryPage ? (
            <DropdownMenu>
              <DropdownMenuTrigger render={<Button className="rounded-full" />}>
                添加
                <ChevronDown data-icon="inline-end" />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuItem onClick={onUpload}>
                  <Boxes />
                  上传技能
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          ) : null}
        </div>
      </div>
      {!categoryPage ? (
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <ToggleGroup
              value={[kind]}
              onValueChange={(values) => {
                const value = values[0];
                if (value === "plugin" || value === "skill")
                  onKindChange(value);
              }}
              aria-label="内容类型"
            >
              <ToggleGroupItem value="plugin">插件</ToggleGroupItem>
              <ToggleGroupItem value="skill">技能</ToggleGroupItem>
            </ToggleGroup>
            <Separator orientation="vertical" className="h-5" />
            <ToggleGroup
              value={[view]}
              onValueChange={(values) => {
                const value = values[0];
                if (value === "discover" || value === "installed")
                  onViewChange(value);
              }}
              aria-label="安装筛选"
            >
              <ToggleGroupItem value="discover">发现</ToggleGroupItem>
              <ToggleGroupItem value="installed">已安装</ToggleGroupItem>
            </ToggleGroup>
          </div>
          <Select
            value={category ?? "all"}
            onValueChange={(value) =>
              onCategoryChange(value === "all" ? null : value)
            }
          >
            <SelectTrigger aria-label="选择类别" className="rounded-full">
              <SelectValue>
                {category
                  ? catalogCategoryPresentation(category).name
                  : "所有类别"}
              </SelectValue>
            </SelectTrigger>
            <SelectContent
              align="end"
              alignItemWithTrigger={false}
              className="min-w-44"
            >
              <SelectGroup>
                <SelectItem value="all">所有类别</SelectItem>
              </SelectGroup>
              <SelectSeparator className="my-2" />
              <SelectGroup>
                {categories.map((id) => (
                  <SelectItem key={id} value={id}>
                    {catalogCategoryPresentation(id).name}
                  </SelectItem>
                ))}
              </SelectGroup>
            </SelectContent>
          </Select>
        </div>
      ) : null}
    </header>
  );
}
export function CatalogCategoryHeading({
  id,
  onOpen,
}: {
  id: string;
  onOpen: () => void;
}) {
  return (
    <h2>
      <Button
        variant="ghost"
        onClick={onOpen}
        className="-ml-2 h-auto py-2 text-base font-medium"
      >
        {catalogCategoryPresentation(id).name}
        <ChevronRight data-icon="inline-end" />
      </Button>
    </h2>
  );
}
