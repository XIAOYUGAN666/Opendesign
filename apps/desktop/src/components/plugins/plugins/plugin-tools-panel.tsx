"use client";

import { useEffect, useId, useRef, useState } from "react";
import { ChevronDown, ChevronRight, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  InputGroup,
  InputGroupAddon,
  InputGroupInput,
} from "@/components/ui/input-group";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import type { components } from "@/lib/plugins/generated/agent-contract";

type Tools = components["schemas"]["PluginToolsV2"];
type Tool = Tools["tools"][number];
type Preferences = components["schemas"]["PreferenceResponseV2"];
type Preference = components["schemas"]["ToolPreferenceV2"];
type Permission = Preference["permission"];
const permissionLabels = {
  disabled: "禁用",
  ask: "始终询问",
  allow: "允许",
} as const;
const permissionValues = ["disabled", "ask", "allow"] as const;
const groups = [
  { key: "read", label: "只读工具" },
  { key: "write", label: "写入/删除工具" },
] as const;
const isPermission = (value: unknown): value is Permission =>
  permissionValues.some((permission) => permission === value);

function ToolDescription({
  description,
}: {
  readonly description: string | null;
}) {
  const [expanded, setExpanded] = useState(false);
  const [truncated, setTruncated] = useState(false);
  const text = useRef<HTMLParagraphElement>(null);
  const id = useId();
  useEffect(() => {
    const element = text.current;
    if (!element || expanded) return;
    const measure = () =>
      setTruncated(element.scrollHeight > element.clientHeight);
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, [description, expanded]);
  return (
    <div className="min-w-0">
      <p
        ref={text}
        id={id}
        className={`break-words text-muted-foreground ${expanded ? "" : "line-clamp-2"}`}
      >
        {description || "暂无说明"}
      </p>
      {truncated || expanded ? (
        <Button
          variant="soft-selected"
          size="xs"
          className="h-auto px-1.5 py-0.5"
          aria-controls={id}
          aria-expanded={expanded}
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? "收起说明" : "展开说明"}
        </Button>
      ) : null}
    </div>
  );
}

export function PluginToolsPanel({
  runtime,
  preferences,
  busy = false,
  onPreference,
}: {
  readonly runtime?: Tools;
  readonly preferences?: Preferences;
  readonly busy?: boolean;
  readonly onPreference?: (changes: readonly Preference[]) => void;
}) {
  const [query, setQuery] = useState("");
  const [expanded, setExpanded] = useState({ read: false, write: false });
  const [searchCollapsed, setSearchCollapsed] = useState({
    read: false,
    write: false,
  });
  const searchHint = useId();
  const search = query.trim().toLocaleLowerCase();
  const searching = search.length > 0;
  const tools = (runtime?.tools ?? []).filter((tool) =>
    [tool.name, tool.description].some((value) =>
      value?.toLocaleLowerCase().includes(search),
    ),
  );
  const matchingIdentity =
    !!runtime?.identity &&
    !!preferences?.identity &&
    preferences.identity.packageId === runtime.identity.packageId &&
    preferences.identity.sourceIdentity === runtime.identity.sourceIdentity;
  const disabled = busy || !matchingIdentity || !onPreference;
  const preferenceFor = (tool: Tool) =>
    matchingIdentity
      ? preferences?.tools.find(
          (item) =>
            item.nativeToolName === tool.name &&
            item.semanticFingerprint === tool.semanticFingerprint,
        )
      : undefined;
  const permissionFor = (tool: Tool) =>
    preferenceFor(tool)?.permission ?? "ask";
  const changeFor = (tool: Tool, permission: Permission): Preference => ({
    nativeToolName: tool.name,
    semanticFingerprint: tool.semanticFingerprint,
    permission,
  });

  return (
    <section aria-label="工具" className="@container flex flex-col gap-4">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
        <h3 className="font-medium">
          管理权限{runtime ? ` (${tools.length})` : ""}
        </h3>
        {runtime?.tools.length ? (
          <InputGroup className="w-full sm:w-56">
            <InputGroupAddon>
              <Search aria-hidden="true" />
            </InputGroupAddon>
            <InputGroupInput
              aria-label="搜索工具"
              placeholder="搜索工具"
              type="search"
              value={query}
              onChange={(event) => {
                setQuery(event.target.value);
                setSearchCollapsed({ read: false, write: false });
              }}
            />
          </InputGroup>
        ) : null}
      </header>
      {searching ? (
        <p id={searchHint} className="text-xs text-muted-foreground">
          搜索期间仅可修改单个工具。
        </p>
      ) : null}
      {!runtime ? (
        <p className="rounded-md border border-dashed p-4 text-sm text-muted-foreground">
          连接 Agent 后显示插件声明的工具。
        </p>
      ) : !tools.length ? (
        <p className="text-sm text-muted-foreground">
          {searching ? "没有匹配的工具。" : "插件当前未声明工具。"}
        </p>
      ) : (
        groups.map(({ key, label }) => {
          const members = tools.filter(
            (tool) =>
              (tool.annotations?.readOnlyHint === true) === (key === "read"),
          );
          if (!members.length) return null;
          const first = permissionFor(members[0]);
          const summary = members.every((tool) => permissionFor(tool) === first)
            ? first
            : "mixed";
          const open = searching ? !searchCollapsed[key] : expanded[key];
          return (
            <Collapsible
              key={key}
              open={open}
              onOpenChange={(value) => {
                if (searching)
                  setSearchCollapsed((previous) => ({
                    ...previous,
                    [key]: !value,
                  }));
                else setExpanded((previous) => ({ ...previous, [key]: value }));
              }}
            >
              <div className="sticky top-0 z-(--layer-sticky) flex items-center gap-3 rounded-lg bg-muted px-3 py-2">
                <CollapsibleTrigger className="group flex min-w-0 flex-1 items-center gap-2 rounded-sm text-left text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring">
                  {open ? (
                    <ChevronDown
                      aria-hidden="true"
                      className="size-4 shrink-0"
                    />
                  ) : (
                    <ChevronRight
                      aria-hidden="true"
                      className="size-4 shrink-0"
                    />
                  )}
                  <span>
                    {label}
                    {open ? "" : ` (${members.length})`}
                  </span>
                </CollapsibleTrigger>
                <Select
                  value={summary === "mixed" ? null : summary}
                  items={permissionLabels}
                  disabled={disabled || searching}
                  onValueChange={(value) => {
                    if (searching || disabled || !isPermission(value)) return;
                    onPreference?.(
                      members.map((tool) => changeFor(tool, value)),
                    );
                  }}
                >
                  <SelectTrigger
                    aria-label={`${label}整组权限`}
                    aria-describedby={searching ? searchHint : undefined}
                    size="sm"
                    className="shrink-0 text-xs"
                  >
                    <SelectValue placeholder="混合" />
                  </SelectTrigger>
                  <SelectContent align="end" alignItemWithTrigger={false}>
                    <SelectGroup>
                      {permissionValues.map((permission) => (
                        <SelectItem key={permission} value={permission}>
                          {permissionLabels[permission]}
                        </SelectItem>
                      ))}
                    </SelectGroup>
                  </SelectContent>
                </Select>
              </div>
              <CollapsibleContent>
                <ul className="divide-y divide-border">
                  {members.map((tool) => (
                    <li
                      key={tool.name}
                      className="grid min-w-0 items-start gap-3 px-3 py-4 text-sm @min-[42rem]:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)_auto]"
                    >
                      <div className="min-w-0">
                        <p className="font-medium break-words">{tool.name}</p>
                        {!preferenceFor(tool) &&
                        matchingIdentity &&
                        preferences?.tools.some(
                          (item) => item.nativeToolName === tool.name,
                        ) ? (
                          <p className="text-xs text-muted-foreground">
                            工具版本或风险已变化，请重新判断权限。
                          </p>
                        ) : null}
                      </div>
                      <ToolDescription description={tool.description} />
                      <ToggleGroup
                        aria-label={`${tool.name} 审批偏好`}
                        value={[permissionFor(tool)]}
                        multiple={false}
                        disabled={disabled}
                        size="sm"
                        spacing={0}
                        className="w-fit shrink-0 self-start rounded-lg bg-muted p-0.5"
                        onValueChange={(values) => {
                          const value = values[0];
                          if (
                            !disabled &&
                            isPermission(value) &&
                            value !== permissionFor(tool)
                          )
                            onPreference?.([changeFor(tool, value)]);
                        }}
                      >
                        {permissionValues.map((permission) => (
                          <ToggleGroupItem
                            key={permission}
                            value={permission}
                            className="px-2 text-xs data-pressed:bg-background data-pressed:shadow-sm"
                          >
                            {permissionLabels[permission]}
                          </ToggleGroupItem>
                        ))}
                      </ToggleGroup>
                    </li>
                  ))}
                </ul>
              </CollapsibleContent>
            </Collapsible>
          );
        })
      )}
    </section>
  );
}
