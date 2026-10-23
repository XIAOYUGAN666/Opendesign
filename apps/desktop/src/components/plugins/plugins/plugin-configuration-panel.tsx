"use client";

import {
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import Ajv2020, { type ValidateFunction } from "ajv/dist/2020";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { newRequestId, type PluginHostClient } from "@/lib/plugins/client";
import type {
  PluginConfigurationV1,
  PluginViewV2,
} from "@/lib/plugins/generated/host-contract.v3";
import {
  pluginConfigurationError,
  pluginConnectionMessage,
} from "@/lib/plugins/plugin-error-guidance";
import type { PluginQuickActionRunner } from "@/hooks/use-plugin-lifecycle";
import type { InitialConfigurationIntent } from "./plugin-detail-dialog";

type Props = {
  readonly plugin: PluginViewV2;
  readonly client: PluginHostClient;
  readonly initialIntent: InitialConfigurationIntent | null;
  readonly onInitialIntentConsumed: () => void;
  readonly nativeRuntime?: boolean;
  readonly busy?: boolean;
  readonly onRefresh?: () => Promise<void>;
  readonly onRunQuickAction?: PluginQuickActionRunner;
  readonly onPendingChange?: (pending: boolean) => void;
};
type Value = string | number | boolean;
type Values = Record<string, Value>;
type PendingConfigurationAction = "ordinary" | "save" | "verify" | "delete";
type FieldSchema = Record<string, unknown> & {
  type: "string" | "number" | "integer" | "boolean";
};
const record = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const text = (value: unknown) =>
  typeof value === "string" ? value : undefined;
const ajv = new Ajv2020({ strict: false, allErrors: true });
for (const format of ["password", "uri", "email", "uuid"])
  ajv.addFormat(format, true);

function ordinaryForm(
  configuration: PluginConfigurationV1,
): { fields: [string, FieldSchema][]; validate: ValidateFunction } | null {
  const schema = configuration.ordinarySchema;
  if (
    !record(schema) ||
    schema.type !== "object" ||
    !record(schema.properties ?? {})
  )
    return null;
  const fields = Object.entries(schema.properties ?? {});
  if (
    fields.length > 32 ||
    fields.some(
      ([name, field]) =>
        configuration.secretSlots.some((slot) => slot.fieldId === name) ||
        !record(field) ||
        !["string", "number", "integer", "boolean"].includes(
          String(field.type),
        ) ||
        field.writeOnly === true ||
        ["$ref", "oneOf", "anyOf", "allOf", "if"].some((key) => key in field) ||
        (field.enum !== undefined &&
          (!Array.isArray(field.enum) ||
            field.type !== "string" ||
            !field.enum.every((value) => typeof value === "string"))),
    )
  )
    return null;
  if (["$ref", "oneOf", "anyOf", "allOf", "if"].some((key) => key in schema))
    return null;
  try {
    return {
      fields: fields as [string, FieldSchema][],
      validate: ajv.compile(schema),
    };
  } catch {
    return null;
  }
}
function secretFields(configuration: PluginConfigurationV1) {
  const schema = configuration.configurationSchema;
  if (!record(schema) || !record(schema.properties ?? {})) return null;
  const properties: Record<string, unknown> = record(schema.properties)
    ? schema.properties
    : {};
  const fields: {
    fieldId: string;
    schema: FieldSchema;
    validate: ValidateFunction;
  }[] = [];
  for (const slot of configuration.secretSlots) {
    const field = properties[slot.fieldId];
    if (
      !record(field) ||
      field.type !== "string" ||
      field.writeOnly !== true ||
      field.format !== "password"
    )
      return null;
    try {
      fields.push({
        fieldId: slot.fieldId,
        schema: field as FieldSchema,
        validate: ajv.compile(field),
      });
    } catch {
      return null;
    }
  }
  return fields;
}
function Guide({ description }: { readonly description?: string }) {
  const match = description?.match(/^\[([^\]]+)\]\(([^\s)]+)\)$/u);
  let href: string | undefined;
  if (match) {
    try {
      const url = new URL(match[2]);
      if (url.protocol === "https:" && !url.username && !url.password)
        href = url.href;
    } catch {
      /* Unverified links remain inert text. */
    }
  }
  if (href && match)
    return (
      <a href={href} target="_blank" rel="noopener noreferrer">
        {match[1]}
      </a>
    );
  return description ? <span>{description}</span> : null;
}

export function PluginConfigurationPanel(props: Props) {
  const [pending, setPending] = useState(false);
  const [identity, setIdentity] = useState({
    client: props.client,
    packageId: props.plugin.packageId,
    revision: props.plugin.revision,
    confirmedRevision: props.plugin.revision,
    generation: 0,
  });
  if (
    identity.client !== props.client ||
    identity.packageId !== props.plugin.packageId ||
    (!pending && props.plugin.revision > identity.confirmedRevision)
  ) {
    setIdentity({
      client: props.client,
      packageId: props.plugin.packageId,
      revision: props.plugin.revision,
      confirmedRevision: props.plugin.revision,
      generation: identity.generation + 1,
    });
    if (pending) setPending(false);
  }
  return (
    <ConfigurationContent
      key={`${props.plugin.packageId}:${identity.generation}`}
      {...props}
      readRevision={identity.revision}
      onConfirmedRevision={(revision) => {
        setIdentity((current) =>
          current.client === props.client &&
          current.packageId === props.plugin.packageId &&
          current.generation === identity.generation &&
          revision > current.confirmedRevision
            ? { ...current, confirmedRevision: revision }
            : current,
        );
      }}
      onPendingChange={(value) => {
        setPending(value);
        props.onPendingChange?.(value);
      }}
    />
  );
}
function ConfigurationContent({
  plugin,
  client,
  initialIntent,
  onInitialIntentConsumed,
  nativeRuntime = true,
  busy = false,
  onRefresh,
  onRunQuickAction,
  onPendingChange,
  readRevision,
  onConfirmedRevision,
}: Props & {
  readonly readRevision: number;
  readonly onConfirmedRevision: (revision: number) => void;
}) {
  const id = useId();
  const scope = useRef<object | null>(null);
  useLayoutEffect(() => {
    const current = {};
    scope.current = current;
    return () => {
      scope.current = null;
    };
  }, [client]);
  const [configurationRead, setConfigurationRead] = useState<{
    client: PluginHostClient;
    value: PluginConfigurationV1;
    viewRevision: number;
  }>();
  const [viewRead, setViewRead] = useState<{
    client: PluginHostClient;
    value: PluginViewV2;
  }>();
  const configuration =
    configurationRead?.client === client ? configurationRead.value : undefined;
  const confirmedView =
    viewRead?.client === client ? viewRead.value : undefined;
  const [values, setValues] = useState<Values>({});
  const [secrets, setSecrets] = useState<Record<string, string>>({});
  const [open, setOpen] = useState(false);
  const [pendingAction, setPendingAction] =
    useState<PendingConfigurationAction | null>(null);
  const pending = pendingAction !== null;
  const pendingRef = useRef(false);
  const [notice, setNotice] = useState<string>();
  const [loadingError, setLoadingError] = useState<string>();
  const consumed = useRef(new Set<string>());
  const view =
    confirmedView && confirmedView.revision > plugin.revision
      ? confirmedView
      : plugin;
  const form = useMemo(
    () => (configuration ? ordinaryForm(configuration) : null),
    [configuration],
  );
  const slots = useMemo(
    () => (configuration ? secretFields(configuration) : null),
    [configuration],
  );
  const root =
    configuration && record(configuration.configurationSchema)
      ? configuration.configurationSchema
      : {};
  const valid = useCallback(
    (captured: object | null) =>
      captured !== null && captured === scope.current,
    [],
  );
  const accept = useCallback(
    (config: PluginConfigurationV1, viewRevision: number) => {
      if (config.packageId !== plugin.packageId)
        throw { category: "invalidContract" };
      setConfigurationRead({ client, value: config, viewRevision });
      const candidate = ordinaryForm(config);
      setValues(
        candidate && candidate.validate(config.values) && record(config.values)
          ? (config.values as Values)
          : {},
      );
    },
    [client, plugin.packageId],
  );
  useEffect(() => {
    const captured = scope.current;
    void Promise.resolve()
      .then(() => client.getConfiguration(plugin.packageId))
      .then((config) => {
        if (valid(captured)) accept(config, readRevision);
      })
      .catch(() => {
        if (valid(captured))
          setLoadingError("无法读取插件配置，请刷新插件状态后重试。");
      });
  }, [client, plugin.packageId, readRevision, valid, accept]);
  useEffect(() => {
    if (
      !initialIntent ||
      initialIntent.packageId !== plugin.packageId ||
      !configuration ||
      !slots ||
      !nativeRuntime ||
      !configuration.secretSlots.some(
        (slot) => slot.requiredForEngineering && !slot.configured,
      )
    )
      return;
    const key = `${initialIntent.installOperationId}\0${initialIntent.requestId}`;
    if (consumed.current.has(key)) return;
    let active = true;
    void Promise.resolve().then(() => {
      if (!active) return;
      consumed.current.add(key);
      setSecrets({});
      setOpen(true);
      onInitialIntentConsumed();
    });
    return () => {
      active = false;
    };
  }, [
    initialIntent,
    configuration,
    slots,
    nativeRuntime,
    onInitialIntentConsumed,
    plugin.packageId,
  ]);
  const readBack = async (
    captured: object | null,
    expectedView?: PluginViewV2,
  ) => {
    const before = await client.get(plugin.packageId);
    const config = await client.getConfiguration(plugin.packageId);
    const nextView = await client.get(plugin.packageId);
    if (!valid(captured)) throw { category: "connectionChanged" };
    if (
      before.packageId !== plugin.packageId ||
      nextView.packageId !== plugin.packageId ||
      config.packageId !== plugin.packageId
    )
      throw { category: "invalidContract" };
    if (
      before.revision !== nextView.revision ||
      (expectedView && expectedView.revision !== nextView.revision)
    )
      throw { category: "revisionConflict" };
    setViewRead({ client, value: nextView });
    accept(config, nextView.revision);
    // Only this stable owner read acknowledges a revision. Keep the epoch's
    // initial read seed unchanged, so our own events do not remount the dialog
    // or start an initial fetch that overwrites a newer draft.
    onConfirmedRevision(nextView.revision);
    return { view: nextView, configuration: config };
  };
  const request = (revision: number) => ({
    packageId: plugin.packageId,
    expectedRevision: revision,
    requestId: newRequestId(),
  });
  const verifyAndReadBack = async (
    captured: object | null,
    revision: number,
  ) => {
    const verified = await client.verifyConnection(request(revision));
    await readBack(captured, verified);
    // This is the result of this explicit diagnostic, not a replacement for
    // the owner's current connection state or a promise of future readiness.
    if (valid(captured))
      setNotice(
        `本次连接验证结果：${pluginConnectionMessage(verified.connectionSettings.state)}`,
      );
  };
  const run = async (
    action: (captured: object | null) => Promise<void>,
    kind: PendingConfigurationAction = "ordinary",
  ) => {
    if (pendingRef.current || busy || !nativeRuntime) return;
    const captured = scope.current;
    pendingRef.current = true;
    setPendingAction(kind);
    onPendingChange?.(true);
    setNotice(undefined);
    try {
      await (onRunQuickAction
        ? onRunQuickAction(plugin.packageId, () => action(captured))
        : action(captured));
      if (valid(captured)) await onRefresh?.();
    } catch (error) {
      if (valid(captured)) {
        try {
          await readBack(captured);
        } catch {
          /* Preserve the original safe error and last confirmed state. */
        }
        if (valid(captured)) setNotice(pluginConfigurationError(error));
      }
    } finally {
      if (valid(captured)) {
        pendingRef.current = false;
        setPendingAction(null);
        setSecrets({});
        onPendingChange?.(false);
      }
    }
  };
  const saveOrdinary = () => {
    if (!form || !form.validate(values)) {
      setNotice("普通配置不符合插件 Schema，请检查字段。");
      return;
    }
    void run(async (captured) => {
      const saved = await client.setConfiguration({
        ...request(configurationRead!.viewRevision),
        values,
      });
      await readBack(captured, saved);
      if (valid(captured)) setNotice("普通配置已保存，下一新任务生效。");
    });
  };
  const saveSecrets = () => {
    const entered = { ...secrets };
    setSecrets({});
    if (
      !slots ||
      slots.some(
        (field) =>
          entered[field.fieldId] &&
          (!field.validate(entered[field.fieldId]) ||
            entered[field.fieldId].length > 4096),
      )
    ) {
      setNotice("凭据不符合插件 Schema，请检查长度和格式。");
      return;
    }
    void run(async (captured) => {
      let current = {
        view: { ...view, revision: configurationRead!.viewRevision },
        configuration: configuration!,
      };
      for (const field of slots) {
        if (!entered[field.fieldId]) continue;
        const saved = await client.setSecret({
          ...request(current.view.revision),
          fieldId: field.fieldId,
          value: entered[field.fieldId],
        });
        entered[field.fieldId] = "";
        current = await readBack(captured, saved);
      }
      if (
        current.configuration.secretSlots.some(
          (slot) => slot.requiredForEngineering && !slot.configured,
        )
      )
        throw { category: "missingSecret" };
      await verifyAndReadBack(captured, current.view.revision);
    }, "save").finally(() => {
      for (const key of Object.keys(entered)) entered[key] = "";
    });
  };
  const requiredMissing = configuration?.secretSlots.some(
    (slot) =>
      slot.requiredForEngineering && !slot.configured && !secrets[slot.fieldId],
  );
  const disabled = pending || busy || !nativeRuntime;
  return (
    <section aria-label="插件配置" className="flex flex-col gap-3">
      <h3 className="font-medium">配置</h3>
      {!configuration ? (
        <p role="status">{loadingError ?? "正在读取插件配置…"}</p>
      ) : (
        <>
          {!form ? (
            <p role="status">
              此插件的普通配置 Schema 暂不支持，无法生成表单。
            </p>
          ) : (
            <form
              onSubmit={(event) => {
                event.preventDefault();
                saveOrdinary();
              }}
            >
              <FieldGroup>
                {form.fields.map(([name, field]) => (
                  <Field key={name} data-disabled={disabled}>
                    <FieldLabel htmlFor={`${id}-${name}`}>
                      {text(field.title) ?? name}
                    </FieldLabel>
                    {Array.isArray(field.enum) ? (
                      <select
                        id={`${id}-${name}`}
                        disabled={disabled}
                        value={String(values[name] ?? "")}
                        onChange={(event) =>
                          setValues({ ...values, [name]: event.target.value })
                        }
                      >
                        <option value="">请选择</option>
                        {field.enum.map((value) => (
                          <option key={String(value)} value={String(value)}>
                            {String(value)}
                          </option>
                        ))}
                      </select>
                    ) : field.type === "boolean" ? (
                      <Switch
                        id={`${id}-${name}`}
                        checked={values[name] === true}
                        disabled={disabled}
                        onCheckedChange={(checked) =>
                          setValues({ ...values, [name]: checked })
                        }
                      />
                    ) : (
                      <Input
                        id={`${id}-${name}`}
                        disabled={disabled}
                        type={field.type === "string" ? "text" : "number"}
                        value={String(values[name] ?? "")}
                        onChange={(event) => {
                          const next = { ...values };
                          if (
                            field.type !== "string" &&
                            event.target.value === ""
                          )
                            delete next[name];
                          else
                            next[name] =
                              field.type === "string"
                                ? event.target.value
                                : Number(event.target.value);
                          setValues(next);
                        }}
                      />
                    )}
                    {text(field.description) ? (
                      <FieldDescription>
                        {text(field.description)}
                      </FieldDescription>
                    ) : null}
                  </Field>
                ))}
              </FieldGroup>
              {!form.fields.length ? (
                <p className="text-sm text-muted-foreground">
                  此插件没有普通配置字段。
                </p>
              ) : null}
              <Button type="submit" variant="outline" disabled={disabled}>
                保存普通配置
              </Button>
            </form>
          )}
          {configuration.pendingApply ? (
            <p role="status">
              配置等待现有任务结束后应用到资源；现有任务继续使用原配置。
            </p>
          ) : null}
          <p className="text-xs text-muted-foreground">
            普通配置与工具权限在下一新任务生效，审批恢复保留原配置。
          </p>
          <Button
            variant="outline"
            disabled={disabled}
            onClick={() => {
              setSecrets({});
              setOpen(true);
            }}
          >
            连接设置
          </Button>
        </>
      )}
      {notice && !open ? (
        <p role="status" className="text-sm text-muted-foreground">
          {notice}
        </p>
      ) : null}
      <Dialog
        open={open}
        onOpenChange={(value) => {
          setSecrets({});
          setOpen(value);
        }}
      >
        <DialogContent className="max-h-[85vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>
              配置 {text(root.title) ?? plugin.displayName}
            </DialogTitle>
            <DialogDescription>
              {text(root.description) ??
                "配置插件连接；保存凭据不代表连接验证成功。"}
            </DialogDescription>
          </DialogHeader>
          <p role="status">
            {pendingAction === "save"
              ? "正在保存并验证连接…"
              : pendingAction === "verify"
                ? "正在验证连接…"
                : pendingAction === "delete"
                  ? "正在更新凭据…"
                  : pluginConnectionMessage(view.connectionSettings.state)}
          </p>
          {!slots ? (
            <p role="status">凭据 Schema 与安全 slot 不一致，无法配置连接。</p>
          ) : (
            <FieldGroup>
              {slots.map((field) => {
                const slot = configuration?.secretSlots.find(
                  (slot) => slot.fieldId === field.fieldId,
                );
                return (
                  <Field key={field.fieldId} data-disabled={disabled}>
                    <FieldLabel htmlFor={`${id}-secret-${field.fieldId}`}>
                      {text(field.schema.title) ?? field.fieldId}
                    </FieldLabel>
                    <Input
                      id={`${id}-secret-${field.fieldId}`}
                      type="password"
                      autoComplete="new-password"
                      value={secrets[field.fieldId] ?? ""}
                      disabled={disabled}
                      onChange={(event) =>
                        setSecrets({
                          ...secrets,
                          [field.fieldId]: event.target.value,
                        })
                      }
                    />
                    <FieldDescription>
                      {slot?.configured
                        ? "已配置；留空保留现有凭据，输入新值可更换。"
                        : "尚未配置"}{" "}
                      <Guide description={text(field.schema.description)} />
                    </FieldDescription>
                    {slot?.configured ? (
                      <Button
                        variant="outline"
                        disabled={disabled}
                        onClick={() => {
                          setSecrets({});
                          void run(async (captured) => {
                            const saved = await client.deleteSecret({
                              ...request(configurationRead!.viewRevision),
                              fieldId: field.fieldId,
                            });
                            await readBack(captured, saved);
                          }, "delete");
                        }}
                      >
                        删除 {text(field.schema.title) ?? field.fieldId}
                      </Button>
                    ) : null}
                  </Field>
                );
              })}
            </FieldGroup>
          )}
          {notice ? <p role="status">{notice}</p> : null}
          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => {
                setSecrets({});
                setOpen(false);
              }}
            >
              稍后设置
            </Button>
            <Button
              disabled={disabled || !slots || requiredMissing}
              onClick={saveSecrets}
            >
              保存并验证连接
            </Button>
            <Button
              variant="outline"
              disabled={
                disabled ||
                !slots ||
                configuration?.secretSlots.some(
                  (slot) => slot.requiredForEngineering && !slot.configured,
                )
              }
              onClick={() => {
                setSecrets({});
                void run(async (captured) => {
                  await verifyAndReadBack(
                    captured,
                    configurationRead!.viewRevision,
                  );
                }, "verify");
              }}
            >
              验证连接
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  );
}
