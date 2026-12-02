"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import type { ApplicationPermissionProfileController } from "@/features/permissions/hooks/use-application-permission-profile";
import {
  workspacePermissionRules,
  type PermissionRule,
  type PermissionRuleDecision,
  type PermissionRuleProtocol,
  type WorkspaceRules,
  type WorkspaceRulesBinding,
} from "@/features/permissions/permission-rules-client";
import { PermissionProfileSelector } from "./permission-profile-selector";

const RULE_NAMES = {
  command: "命令",
  read: "读取文件夹",
  write: "写入文件夹",
  network: "网络",
};
const DECISIONS = {
  allow: "允许",
  needsHumanApproval: "询问",
  forbidden: "拒绝",
};
const FIELD_CLASS =
  "h-8 rounded-md border border-input bg-background px-2 text-sm";

function summarize(rule: PermissionRule): string {
  switch (rule.kind) {
    case "command":
      return rule.prefix.join(" ");
    case "network":
      return rule.protocol + "://" + rule.host + ":" + rule.port;
    default:
      return rule.path;
  }
}

export function PermissionSettings({
  open,
  onOpenChange,
  defaults,
  binding,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  defaults: ApplicationPermissionProfileController;
  binding: WorkspaceRulesBinding | null;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[85vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>权限设置</DialogTitle>
          <DialogDescription>
            选择新对话的权限，或为当前项目添加规则。
          </DialogDescription>
        </DialogHeader>
        <section className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-medium">新对话默认</h3>
          <PermissionProfileSelector
            state={defaults.state}
            onSelect={defaults.setProfile}
            onRetry={defaults.retry}
          />
        </section>
        <section className="space-y-3 border-t pt-4">
          <h3 className="text-sm font-medium">项目规则</h3>
          {binding && open ? (
            <RuleEditor
              key={binding.workspaceId + "/" + binding.workspaceBindingVersion}
              binding={binding}
            />
          ) : (
            <p className="text-sm text-muted-foreground">
              选择项目后可管理规则。
            </p>
          )}
        </section>
      </DialogContent>
    </Dialog>
  );
}

function RuleEditor({ binding }: { binding: WorkspaceRulesBinding }) {
  const [snapshot, setSnapshot] = useState<WorkspaceRules>();
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [kind, setKind] = useState<PermissionRule["kind"]>("command");
  const [decision, setDecision] = useState<PermissionRuleDecision>("allow");
  const [target, setTarget] = useState("");
  const [protocol, setProtocol] = useState<PermissionRuleProtocol>("https");
  const [port, setPort] = useState("443");

  useEffect(() => {
    let stale = false;
    void workspacePermissionRules(binding, { action: "list" })
      .then((result) => {
        if (!stale) setSnapshot(result);
      })
      .catch(() => {
        if (!stale) setError("暂时无法读取规则。");
      })
      .finally(() => {
        if (!stale) setBusy(false);
      });
    return () => {
      stale = true;
    };
  }, [binding]);

  async function change(
    action:
      | { action: "save"; rule: PermissionRule }
      | { action: "remove"; ruleId: string },
  ) {
    if (!snapshot || busy) return;
    setBusy(true);
    setError("");
    try {
      setSnapshot(
        await workspacePermissionRules(binding, {
          ...action,
          expectedRevision: snapshot.revision,
        }),
      );
      if (action.action === "save") setTarget("");
    } catch {
      setError("更改未保存，请核对后重试。");
      await workspacePermissionRules(binding, { action: "list" })
        .then(setSnapshot)
        .catch(() => undefined);
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const value = target.trim();
    if (!value) return;
    if (kind === "command") {
      void change({
        action: "save",
        rule: {
          kind,
          prefix: value.split(",").map((argument) => argument.trim()),
          decision,
        },
      });
    } else if (kind === "network") {
      void change({
        action: "save",
        rule: { kind, host: value, protocol, port: Number(port), decision },
      });
    } else {
      void change({ action: "save", rule: { kind, path: value, decision } });
    }
  }

  return (
    <>
      <ul className="divide-y">
        {snapshot?.rules.map(({ id, rule }) => (
          <li
            key={id}
            className="flex items-center justify-between gap-3 py-2 text-sm"
          >
            <div className="min-w-0">
              <p>
                {RULE_NAMES[rule.kind]} · {DECISIONS[rule.decision]}
              </p>
              <p className="break-all text-xs text-muted-foreground">
                {summarize(rule)}
              </p>
            </div>
            <Button
              size="sm"
              type="button"
              variant="ghost"
              disabled={busy}
              onClick={() => void change({ action: "remove", ruleId: id })}
            >
              移除
            </Button>
          </li>
        ))}
      </ul>
      <form className="grid gap-2" onSubmit={submit}>
        <div className="flex gap-2">
          <select
            className={FIELD_CLASS}
            aria-label="规则类型"
            value={kind}
            onChange={(event) =>
              setKind(event.target.value as PermissionRule["kind"])
            }
          >
            {Object.entries(RULE_NAMES).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <select
            className={FIELD_CLASS}
            aria-label="处理方式"
            value={decision}
            onChange={(event) =>
              setDecision(event.target.value as PermissionRuleDecision)
            }
          >
            {Object.entries(DECISIONS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>
        <Input
          aria-label="规则目标"
          required
          value={target}
          onChange={(event) => setTarget(event.target.value)}
          placeholder={
            kind === "command"
              ? "命令和参数，用逗号分隔"
              : kind === "network"
                ? "网站地址"
                : "文件夹路径"
          }
        />
        {kind === "network" ? (
          <div className="flex gap-2">
            <select
              className={FIELD_CLASS}
              aria-label="网络协议"
              value={protocol}
              onChange={(event) =>
                setProtocol(event.target.value as PermissionRuleProtocol)
              }
            >
              <option value="https">HTTPS</option>
              <option value="http">HTTP</option>
              <option value="socks5">SOCKS5</option>
            </select>
            <Input
              className="w-24"
              aria-label="端口"
              type="number"
              min={1}
              max={65535}
              required
              value={port}
              onChange={(event) => setPort(event.target.value)}
            />
          </div>
        ) : null}
        <div className="flex justify-end">
          <Button size="sm" type="submit" disabled={busy || !snapshot}>
            保存规则
          </Button>
        </div>
      </form>
      {error && (
        <p role="status" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </>
  );
}
