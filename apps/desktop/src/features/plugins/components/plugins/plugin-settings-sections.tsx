"use client";

import { useEffect, useId, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { PluginClient } from "@/features/plugins/client";
import type { components } from "@/features/plugins/generated/agent-contract";
import { ChevronRight } from "lucide-react";

type SettingsActions = components["schemas"]["SettingsActions"];
type Instance = components["schemas"]["SettingsInstance"];
type ActionRequest = components["schemas"]["SettingsActionRequest"];
type Result = components["schemas"]["SettingsActionResult"];

function Details({
  fields,
  values,
}: {
  fields: SettingsActions["fields"];
  values: Instance["fields"];
}) {
  return (
    <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-sm">
      {fields.map(({ id, label }) => {
        const value = values[id];
        return (
          <div key={id} className="min-w-0">
            <dt className="text-xs text-muted-foreground">{label}</dt>
            <dd className="break-words">
              {typeof value === "boolean"
                ? value
                  ? "是"
                  : "否"
                : (value ?? "—")}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

export function PluginSettingsSections({
  client,
  packageId,
  declaration,
  disabled,
  children,
  footer,
  onClose,
}: {
  client: PluginClient;
  packageId: string;
  declaration: SettingsActions;
  disabled: boolean;
  children: ReactNode;
  footer: ReactNode;
  onClose: () => void;
}) {
  const id = useId();
  const [tab, setTab] = useState("connection");
  const [instances, setInstances] = useState<readonly Instance[]>();
  const [statusError, setStatusError] = useState<string>();
  const [targetId, setTargetId] = useState<string>();
  const [commandName, setCommandName] = useState("");
  const [args, setArgs] = useState<Record<string, number | boolean | "">>({});
  const [running, setRunning] = useState(false);
  const [receipt, setReceipt] = useState<Result>();
  const [locating, setLocating] = useState<string>();
  const [locateError, setLocateError] = useState<string>();
  const primary = instances?.find((item) => item.primary);
  const otherInstances = instances?.filter((item) => !item.primary) ?? [];
  const target =
    instances?.find((item) => item.id === targetId) ??
    primary ??
    instances?.[0];
  const instanceLabel = (instance: Instance) => {
    const duplicates = instances?.filter(
      (item) => item.label === instance.label,
    );
    return duplicates && duplicates.length > 1
      ? `${instance.label} (${duplicates.indexOf(instance) + 1})`
      : instance.label;
  };
  const command = declaration.commands.find(
    (item) => item.id === commandName.trim().toLowerCase(),
  );
  const argumentsValid = command?.arguments.every((argument) => {
    const value = args[argument.id] ?? argument.default;
    return argument.type === "boolean"
      ? typeof value === "boolean"
      : typeof value === "number" &&
          Number.isInteger(value) &&
          value >= argument.minimum &&
          value <= argument.maximum;
  });

  useEffect(() => {
    if (tab !== "connection" || !client.runSettingsAction) return;
    const abort = new AbortController();
    let next: ReturnType<typeof setTimeout>;
    const refresh = async () => {
      const started = performance.now();
      try {
        const result = await client.runSettingsAction?.(
          packageId,
          { action: declaration.statusAction, arguments: {}, instanceId: null },
          abort.signal,
        );
        if (abort.signal.aborted || !result) return;
        setStatusError(
          result.type === "failed"
            ? (result.message ?? "暂时无法读取连接状态。")
            : undefined,
        );
        if (result.type === "completed") setInstances(result.items ?? []);
      } catch {
        if (!abort.signal.aborted) setStatusError("暂时无法读取连接状态。");
      } finally {
        if (!abort.signal.aborted)
          next = setTimeout(
            refresh,
            Math.max(0, 1000 - (performance.now() - started)),
          );
      }
    };
    void refresh();
    return () => {
      abort.abort();
      clearTimeout(next);
    };
  }, [client, declaration.statusAction, packageId, tab]);

  async function locate(item: Instance) {
    if (!declaration.locateAction || !client.runSettingsAction || locating)
      return;
    setLocating(item.id);
    setLocateError(undefined);
    try {
      const result = await client.runSettingsAction(packageId, {
        action: declaration.locateAction.id,
        instanceId: item.id,
        arguments: {},
      });
      if (result.type === "failed")
        setLocateError(result.message ?? "定位窗口失败。");
    } catch {
      setLocateError("定位窗口失败。");
    } finally {
      setLocating(undefined);
    }
  }

  function selectCommand(name: string) {
    setCommandName(name);
    setArgs({});
  }

  async function execute() {
    if (
      !command ||
      !target ||
      !target.actionsAvailable ||
      !argumentsValid ||
      running ||
      !client.runSettingsAction
    )
      return;
    const arguments_ = Object.fromEntries(
      command.arguments.map((argument) => [
        argument.id,
        args[argument.id] ?? argument.default,
      ]),
    ) as ActionRequest["arguments"];
    setRunning(true);
    setReceipt(undefined);
    try {
      setReceipt(
        await client.runSettingsAction(packageId, {
          action: command.id,
          instanceId: target.id,
          arguments: arguments_,
        }),
      );
    } catch {
      setReceipt({
        type: "failed",
        items: null,
        output: null,
        reason: null,
        message: "无法确认命令结果。",
      });
    } finally {
      setRunning(false);
    }
  }

  const location = (instance: Instance) =>
    declaration.locateAction ? (
      <Button
        type="button"
        variant="outline"
        size="sm"
        disabled={disabled || Boolean(locating)}
        aria-label={`${declaration.locateAction.label} ${instanceLabel(instance)}`}
        onClick={() => void locate(instance)}
      >
        {declaration.locateAction.label}
      </Button>
    ) : null;
  const details = (instance: Instance) => (
    <div className="space-y-3 px-4 pb-4">
      <Details fields={declaration.fields} values={instance.fields} />
      {declaration.clientFields.length > 0 ? (
        <div className="space-y-2 border-t pt-3">
          <h4 className="font-medium">客户端</h4>
          {instance.clients.length ? (
            instance.clients.map((values, index) => (
              <Details
                key={index}
                fields={declaration.clientFields}
                values={values}
              />
            ))
          ) : (
            <p className="text-muted-foreground">未连接</p>
          )}
        </div>
      ) : null}
    </div>
  );

  return (
    <Tabs value={tab} onValueChange={setTab}>
      <TabsList variant="line" className="mb-2 w-full justify-start border-b">
        <TabsTrigger className="flex-none px-4" value="connection">
          {declaration.connectionLabel}
        </TabsTrigger>
        <TabsTrigger className="flex-none px-4" value="commands">
          {declaration.commandsLabel}
        </TabsTrigger>
      </TabsList>
      <TabsContent value="connection" className="space-y-4">
        {statusError ? <p role="alert">{statusError}</p> : null}
        {!instances && !statusError ? (
          <div
            role="status"
            aria-label="正在读取实例"
            aria-busy="true"
            className="space-y-3 rounded-lg border p-4"
          >
            <Skeleton className="h-5 w-48" />
            <Skeleton className="h-4 w-32" />
          </div>
        ) : null}
        {instances?.length === 0 ? (
          <p className="text-muted-foreground">未检测到运行中的实例。</p>
        ) : null}
        {primary ? (
          <section className="rounded-lg border">
            <div className="flex items-start justify-between gap-3 p-4">
              <div className="min-w-0">
                <h3 className="truncate font-semibold">
                  {instanceLabel(primary)}
                </h3>
                <p className="text-xs text-muted-foreground">当前目标</p>
              </div>
              {location(primary)}
            </div>
            {details(primary)}
          </section>
        ) : null}
        {otherInstances.length > 0 ? (
          <div className="divide-y rounded-lg border">
            {otherInstances.map((instance) => (
              <Collapsible key={instance.id}>
                <div className="flex items-center justify-between gap-3 px-4 py-2">
                  <CollapsibleTrigger className="group flex min-w-0 flex-1 items-center gap-1.5 rounded-sm py-1 text-left font-medium focus-visible:outline-2 focus-visible:outline-ring">
                    <ChevronRight
                      aria-hidden="true"
                      className="size-4 shrink-0 text-muted-foreground group-data-[panel-open]:rotate-90"
                    />
                    <span className="truncate">{instanceLabel(instance)}</span>
                  </CollapsibleTrigger>
                  {location(instance)}
                </div>
                <CollapsibleContent>{details(instance)}</CollapsibleContent>
              </Collapsible>
            ))}
          </div>
        ) : null}
        {locateError ? <p role="alert">{locateError}</p> : null}
        {children}
        {footer}
      </TabsContent>
      <TabsContent value="commands" className="space-y-4">
        <div className="space-y-1.5">
          <label htmlFor={`${id}-target`} className="font-medium">
            操作目标
          </label>
          <Select
            value={target?.id ?? null}
            disabled={disabled || running || !instances?.length}
            onValueChange={(value) => setTargetId(value ?? undefined)}
          >
            <SelectTrigger id={`${id}-target`} className="w-full">
              <SelectValue placeholder="无可用实例">
                {target ? instanceLabel(target) : undefined}
              </SelectValue>
            </SelectTrigger>
            <SelectContent>
              {instances?.map((item) => (
                <SelectItem key={item.id} value={item.id}>
                  {instanceLabel(item)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <form
          className="space-y-3"
          onSubmit={(event) => {
            event.preventDefault();
            void execute();
          }}
        >
          <div className="space-y-1.5">
            <label htmlFor={`${id}-command`} className="font-medium">
              命令
            </label>
            <div className="flex items-center gap-2">
              <Input
                id={`${id}-command`}
                value={commandName}
                disabled={disabled || running}
                onChange={(event) => selectCommand(event.target.value)}
              />
              <Button
                type="submit"
                disabled={
                  disabled ||
                  running ||
                  !target?.actionsAvailable ||
                  !argumentsValid
                }
              >
                {running ? "运行中…" : "运行"}
              </Button>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            {declaration.commands.map((item) => (
              <Button
                key={item.id}
                type="button"
                variant="outline"
                size="sm"
                disabled={disabled || running}
                aria-pressed={item.id === command?.id}
                onClick={() => selectCommand(item.id)}
              >
                {item.label}
              </Button>
            ))}
          </div>
          {command?.arguments.map((argument) => {
            const inputId = `${id}-arg-${argument.id}`;
            const value = args[argument.id] ?? argument.default;
            return (
              <div
                key={argument.id}
                className="flex items-center justify-between gap-4"
              >
                <label htmlFor={inputId}>{argument.label}</label>
                {argument.type === "boolean" ? (
                  <Switch
                    id={inputId}
                    checked={value === true}
                    disabled={disabled || running}
                    onCheckedChange={(checked) =>
                      setArgs({ ...args, [argument.id]: checked })
                    }
                  />
                ) : (
                  <Input
                    id={inputId}
                    className="w-28"
                    type="number"
                    min={argument.minimum}
                    max={argument.maximum}
                    value={typeof value === "boolean" ? "" : value}
                    disabled={disabled || running}
                    onChange={(event) =>
                      setArgs({
                        ...args,
                        [argument.id]:
                          event.target.value === ""
                            ? ""
                            : event.target.valueAsNumber,
                      })
                    }
                  />
                )}
              </div>
            );
          })}
        </form>
        <div className="space-y-2 border-t pt-4">
          <h3 className="font-medium">命令输出</h3>
          {receipt?.message ? (
            <p role={receipt.type === "failed" ? "alert" : "status"}>
              {receipt.message}
            </p>
          ) : null}
          <pre
            aria-label="命令输出"
            tabIndex={0}
            className="max-h-64 min-h-28 overflow-auto whitespace-pre-wrap rounded-md border bg-muted/25 p-3 font-mono text-xs"
          >
            {receipt?.output ?? ""}
          </pre>
        </div>
        <div className="flex justify-end border-t pt-4">
          <Button type="button" variant="outline" onClick={onClose}>
            关闭
          </Button>
        </div>
      </TabsContent>
    </Tabs>
  );
}
