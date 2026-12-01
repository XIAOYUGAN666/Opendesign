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
import { toast } from "@/components/ui/toast";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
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
import { newRequestId, type PluginClient } from "@/features/plugins/client";
import type {
  PluginConfigurationV1,
  PluginViewV3,
} from "@/features/plugins/view-types";
import { pluginConfigurationError } from "@/features/plugins/plugin-error-guidance";
import type { PluginQuickActionRunner } from "@/features/plugins/hooks/use-plugin-lifecycle";
import type { InitialConfigurationIntent } from "./plugin-detail-types";
import { PluginSettingsSections } from "./plugin-settings-sections";
import { PluginServerSettings } from "./plugin-server-settings";

type Props = {
  readonly plugin: PluginViewV3;
  readonly client: PluginClient;
  readonly initialIntent: InitialConfigurationIntent | null;
  readonly onInitialIntentConsumed: () => void;
  readonly nativeRuntime?: boolean;
  readonly busy?: boolean;
  readonly onRefresh?: () => Promise<void>;
  readonly onRunQuickAction?: PluginQuickActionRunner;
  readonly onPendingChange?: (pending: boolean) => void;
  readonly open?: boolean;
  readonly onOpenChange?: (open: boolean) => void;
  readonly hideTrigger?: boolean;
};
type PendingConfigurationAction = "save" | "delete";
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
    version: props.plugin.pluginVersion,
    revision: props.plugin.revision,
    confirmedRevision: props.plugin.revision,
    generation: 0,
  });
  const configurationIdentityChanged =
    identity.client !== props.client ||
    identity.packageId !== props.plugin.packageId ||
    identity.version !== props.plugin.pluginVersion;
  if (
    configurationIdentityChanged ||
    (!pending && props.plugin.revision > identity.confirmedRevision)
  ) {
    setIdentity({
      client: props.client,
      packageId: props.plugin.packageId,
      version: props.plugin.pluginVersion,
      revision: props.plugin.revision,
      confirmedRevision: props.plugin.revision,
      generation: identity.generation + Number(configurationIdentityChanged),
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
  open: controlledOpen,
  onOpenChange,
  hideTrigger = false,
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
    client: PluginClient;
    value: PluginConfigurationV1;
    viewRevision: number;
  }>();
  const [viewRead, setViewRead] = useState<{
    client: PluginClient;
    value: PluginViewV3;
  }>();
  const configuration =
    configurationRead?.client === client ? configurationRead.value : undefined;
  const confirmedView =
    viewRead?.client === client ? viewRead.value : undefined;
  const [secrets, setSecrets] = useState<Record<string, string>>({});
  const [ordinaryDraft, setOrdinaryDraft] = useState<
    Record<string, string | number | boolean>
  >({});
  const [localOpen, setLocalOpen] = useState(false);
  const open = controlledOpen ?? localOpen;
  const diagnosticNotice = useRef<{ toastId?: string } | null>(null);
  useLayoutEffect(() => {
    if (!open) return;
    const current: { toastId?: string } = {};
    diagnosticNotice.current = current;
    return () => {
      diagnosticNotice.current = null;
      if (current.toastId) toast.close(current.toastId);
    };
  }, [open, client]);
  const setOpen = useCallback(
    (value: boolean) => {
      setLocalOpen(value);
      onOpenChange?.(value);
    },
    [onOpenChange],
  );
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
  const slots = useMemo(
    () => (configuration ? secretFields(configuration) : null),
    [configuration],
  );
  const root =
    configuration && record(configuration.configurationSchema)
      ? configuration.configurationSchema
      : {};
  const ordinarySchema = record(configuration?.ordinarySchema)
    ? configuration.ordinarySchema
    : {};
  const ordinaryFields = Object.entries(
    record(ordinarySchema.properties) ? ordinarySchema.properties : {},
  ).filter(
    (entry): entry is [string, FieldSchema] =>
      record(entry[1]) &&
      ["string", "number", "integer", "boolean"].includes(
        String(entry[1].type),
      ),
  );
  const ordinaryValues = record(configuration?.values)
    ? configuration.values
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
      setConfigurationRead((previous) =>
        previous?.client === client &&
        (previous.viewRevision > viewRevision ||
          previous.value.revision > config.revision)
          ? previous
          : { client, value: config, viewRevision },
      );
    },
    [client, plugin.packageId],
  );
  useEffect(() => {
    const captured = scope.current;
    let current = true;
    void Promise.resolve()
      .then(() => client.getConfiguration(plugin.packageId))
      .then((config) => {
        if (current && valid(captured)) {
          accept(config, readRevision);
          setLoadingError(undefined);
        }
      })
      .catch(() => {
        if (current && valid(captured))
          setLoadingError("无法读取插件配置，请刷新插件状态后重试。");
      });
    return () => {
      current = false;
    };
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
    setOpen,
  ]);
  const readBack = async (
    captured: object | null,
    expectedView?: PluginViewV3,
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
  const run = async (
    action: (captured: object | null) => Promise<void>,
    kind: PendingConfigurationAction,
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
        if (valid(captured)) {
          setNotice(pluginConfigurationError(error));
          toast.add({
            title: pluginConfigurationError(error),
            type: "error",
            timeout: 0,
          });
        }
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
  const saveSecrets = () => {
    const entered = { ...secrets };
    const feedback = diagnosticNotice.current;
    if (feedback?.toastId) {
      toast.close(feedback.toastId);
      feedback.toastId = undefined;
    }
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
      if (Object.keys(ordinaryDraft).length) {
        const saved = await client.setConfiguration({
          ...request(current.configuration.revision),
          values: { ...ordinaryValues, ...ordinaryDraft },
        });
        current = await readBack(captured, saved);
        if (valid(captured)) setOrdinaryDraft({});
      } else if (!Object.values(entered).some(Boolean))
        current = await readBack(captured);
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
      if (
        valid(captured) &&
        current.configuration.diagnosticsAvailable &&
        client.diagnose
      ) {
        const diagnostic = await client
          .diagnose(plugin.packageId)
          .catch(() => null);
        if (
          valid(captured) &&
          feedback &&
          feedback === diagnosticNotice.current
        ) {
          feedback.toastId = toast.add({
            title:
              diagnostic?.message ??
              (diagnostic?.type === "completed"
                ? "设置已保存"
                : "设置已保存，暂时无法完成本机诊断。"),
            type: diagnostic?.type === "completed" ? "success" : "error",
          });
        }
      } else if (valid(captured)) {
        setNotice("设置已保存");
        toast.add({ title: "设置已保存", type: "success" });
      }
    }, "save").finally(() => {
      for (const key of Object.keys(entered)) entered[key] = "";
    });
  };
  const requiredMissing = configuration?.secretSlots.some(
    (slot) =>
      slot.requiredForEngineering && !slot.configured && !secrets[slot.fieldId],
  );
  const credentialLabel =
    slots?.length === 1
      ? (text(slots[0].schema.title) ?? "连接凭据")
      : "连接凭据";
  const credentialsConfigured =
    configuration?.secretSlots.some((slot) => slot.configured) ?? false;
  const disabled = pending || busy || !nativeRuntime;
  if (
    configuration?.secretSlots.length === 0 &&
    ordinaryFields.length === 0 &&
    !configuration.diagnosticsAvailable &&
    !configuration.settingsActions
  )
    return null;
  const form = (
    <>
      {pendingAction ? (
        <p role="status">
          {pendingAction === "save" ? "正在保存设置…" : "正在更新凭据…"}
        </p>
      ) : null}
      {!slots ? (
        <p role="status">凭据 Schema 与安全 slot 不一致，无法配置连接。</p>
      ) : (
        <FieldGroup>
          {ordinaryFields.map(([fieldId, schema]) => {
            const inputId = `${id}-field-${fieldId}`;
            const value =
              ordinaryDraft[fieldId] ??
              ordinaryValues[fieldId] ??
              schema.default;
            const choices = Array.isArray(schema.enum)
              ? schema.enum.filter(
                  (item): item is string => typeof item === "string",
                )
              : [];
            return (
              <Field key={fieldId} data-disabled={disabled}>
                <FieldLabel htmlFor={inputId}>
                  {text(schema.title) ?? fieldId}
                </FieldLabel>
                {choices.length ? (
                  <Select
                    value={typeof value === "string" ? value : null}
                    disabled={disabled}
                    onValueChange={(next) => {
                      if (next !== null)
                        setOrdinaryDraft({ ...ordinaryDraft, [fieldId]: next });
                    }}
                  >
                    <SelectTrigger id={inputId}>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {choices.map((item) => (
                        <SelectItem key={item} value={item}>
                          {item}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                ) : schema.type === "boolean" ? (
                  <Switch
                    id={inputId}
                    checked={value === true}
                    disabled={disabled}
                    onCheckedChange={(checked) =>
                      setOrdinaryDraft({
                        ...ordinaryDraft,
                        [fieldId]: checked,
                      })
                    }
                  />
                ) : (
                  <Input
                    id={inputId}
                    type={schema.type === "string" ? "text" : "number"}
                    min={
                      typeof schema.minimum === "number"
                        ? schema.minimum
                        : undefined
                    }
                    max={
                      typeof schema.maximum === "number"
                        ? schema.maximum
                        : undefined
                    }
                    step={schema.type === "number" ? "any" : undefined}
                    disabled={disabled}
                    value={
                      typeof value === "string" || typeof value === "number"
                        ? value
                        : ""
                    }
                    onChange={(event) => {
                      const input = event.target.value;
                      setOrdinaryDraft({
                        ...ordinaryDraft,
                        [fieldId]:
                          schema.type === "string" || input === ""
                            ? input
                            : Number(input),
                      });
                    }}
                  />
                )}
                <FieldDescription>
                  <Guide description={text(schema.description)} />
                </FieldDescription>
              </Field>
            );
          })}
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
                  placeholder={
                    slot?.configured
                      ? "留空以继续使用已保存的 API Key"
                      : "输入 API Key"
                  }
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
                {slot?.configured && !hideTrigger ? (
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
      {configuration?.settingsActions?.toolSettings.length ? (
        <PluginServerSettings
          client={client}
          packageId={plugin.packageId}
          packageEnabled={plugin.enabled}
          revision={plugin.revision}
          onRefresh={onRefresh ?? (async () => {})}
          toolIds={configuration.settingsActions.toolSettings}
        />
      ) : null}
      {notice ? <p role="status">{notice}</p> : null}
    </>
  );
  const footer = (
    <DialogFooter>
      <Button
        variant="outline"
        onClick={() => {
          setSecrets({});
          setOpen(false);
        }}
      >
        取消
      </Button>
      <Button
        disabled={disabled || !slots || requiredMissing}
        onClick={saveSecrets}
      >
        保存
      </Button>
    </DialogFooter>
  );
  return (
    <section aria-label="连接凭据" className="flex flex-col gap-3">
      {hideTrigger ? null : !configuration ? (
        loadingError ? (
          <p role="alert">{loadingError}</p>
        ) : (
          <div role="status" aria-label="正在读取插件配置" aria-busy="true">
            <Skeleton className="h-8 w-32" />
          </div>
        )
      ) : (
        <Button
          variant="outline"
          disabled={disabled}
          onClick={() => {
            setSecrets({});
            setOrdinaryDraft({});
            setOpen(true);
          }}
        >
          {ordinaryFields.length
            ? "设置"
            : `${credentialsConfigured ? "更换" : "设置"} ${credentialLabel}`}
        </Button>
      )}
      <Dialog
        open={open}
        onOpenChange={(value) => {
          setSecrets({});
          setOrdinaryDraft({});
          setOpen(value);
        }}
      >
        <DialogContent className="max-h-[85vh] overflow-y-auto [scrollbar-gutter:stable] sm:max-w-[640px]">
          <DialogHeader>
            <DialogTitle>{plugin.displayName} 设置</DialogTitle>
            <DialogDescription>
              {text(root.description) ?? "配置此插件所需的选项与凭据。"}
            </DialogDescription>
          </DialogHeader>
          {open &&
          configuration?.settingsActions &&
          client.runSettingsAction ? (
            <PluginSettingsSections
              client={client}
              packageId={plugin.packageId}
              declaration={configuration.settingsActions}
              disabled={disabled}
              footer={footer}
              onClose={() => setOpen(false)}
            >
              {form}
            </PluginSettingsSections>
          ) : (
            <>
              {form}
              {footer}
            </>
          )}
        </DialogContent>
      </Dialog>
    </section>
  );
}
