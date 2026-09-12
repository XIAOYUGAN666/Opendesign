"use client";

import { useState } from "react";

import { FullAccessWarningDialog } from "@/components/chat/full-access-warning-dialog";
import type { ApplicationPermissionProfileState } from "@/hooks/use-application-permission-profile";
import type { PermissionProfile } from "@/lib/agent-server/permission-profile-contract";
import {
  acknowledgeFullAccessWarning,
  shouldShowFullAccessWarning,
} from "@/lib/permissions/full-access-warning-preference";

export type PermissionProfileSelectorProps = {
  readonly state: ApplicationPermissionProfileState;
  readonly onSelect: (profile: PermissionProfile) => void;
  readonly onRetry?: () => void;
};

type ProfileChoice = {
  readonly profile: PermissionProfile;
  readonly label: string;
  readonly description: string;
  readonly unavailable?: string;
};

type WarningOverride = {
  readonly revision: number;
  readonly open: boolean;
};

const PROFILE_CHOICES: readonly ProfileChoice[] = [
  {
    profile: "ask_user",
    label: "请求批准",
    description: "在 E2B 离线隔离环境内工作；风险动作询问你",
  },
  {
    profile: "auto_review",
    label: "帮我批准",
    description:
      "相同离线 E2B 与 Workspace 边界；由独立 reviewer 审查可委托动作",
  },
  {
    profile: "full_access",
    label: "完全访问权限",
    description:
      "在在线 E2B 沙箱与已注册工具范围内自动执行；不代表整个 Windows 主机",
  },
];

export function PermissionProfileSelector({
  state,
  onSelect,
  onRetry,
}: PermissionProfileSelectorProps) {
  const [warningOverride, setWarningOverride] =
    useState<WarningOverride | null>(null);
  const selectedProfile =
    state.phase === "loading" || state.phase === "unavailable"
      ? null
      : state.record.profile;
  const selectedRevision =
    state.phase === "loading" || state.phase === "unavailable"
      ? null
      : state.record.revision;
  const warningOpen =
    warningOverride?.revision === selectedRevision
      ? warningOverride.open
      : selectedProfile === "full_access" && shouldShowFullAccessWarning();

  if (state.phase === "loading") {
    return (
      <span
        role="status"
        aria-live="polite"
        aria-label="正在读取权限设置"
        className="text-muted-foreground text-xs"
      >
        正在读取权限设置
      </span>
    );
  }
  if (state.phase === "unavailable") {
    return (
      <span
        role="status"
        aria-live="polite"
        aria-label="权限设置暂时不可用"
        className="text-muted-foreground text-xs"
      >
        权限设置暂时不可用
      </span>
    );
  }

  const selected = state.record.profile;
  const updating = state.phase === "updating";
  const recoveryBlocked = state.phase === "recovery-blocked";

  function updateWarningOpen(open: boolean) {
    setWarningOverride(
      selectedRevision === null ? null : { revision: selectedRevision, open },
    );
  }

  function confirmFullAccess() {
    acknowledgeFullAccessWarning();
    updateWarningOpen(false);
    if (selected !== "full_access") onSelect("full_access");
  }

  return (
    <>
      <div
        className="flex items-center gap-1"
        aria-label="应用权限设置"
        data-permission-profile-revision={state.record.revision}
      >
        {PROFILE_CHOICES.map((choice) => {
          const disabled = updating || recoveryBlocked;
          const active = selected === choice.profile;
          return (
            <button
              key={choice.profile}
              type="button"
              aria-pressed={active}
              aria-disabled={disabled ? "true" : undefined}
              disabled={disabled}
              title={`${choice.label} — ${choice.description}`}
              className={`rounded-md px-2 py-1 text-xs disabled:cursor-not-allowed disabled:opacity-60 ${
                active && choice.profile === "full_access"
                  ? "bg-destructive text-destructive-foreground"
                  : "text-muted-foreground data-[state=active]:bg-accent data-[state=active]:text-foreground"
              }`}
              data-state={active ? "active" : "inactive"}
              onClick={() => {
                if (choice.profile === "full_access") updateWarningOpen(true);
                else onSelect(choice.profile);
              }}
            >
              <span>{choice.label}</span>
              <span className="sr-only">{choice.description}</span>
            </button>
          );
        })}
        {selected === "full_access" ? (
          <span className="rounded bg-destructive/15 px-2 py-1 text-xs font-medium text-destructive">
            在线完全访问已启用
          </span>
        ) : null}
        {recoveryBlocked && onRetry ? (
          <button
            type="button"
            className="rounded-md px-2 py-1 text-xs text-destructive underline-offset-2 hover:underline"
            onClick={onRetry}
          >
            重试切换
          </button>
        ) : null}
      </div>
      {recoveryBlocked ? (
        <p
          role="status"
          aria-live="polite"
          className="text-xs text-destructive"
        >
          远程环境清理尚未确认，发送已暂停。
        </p>
      ) : null}
      <FullAccessWarningDialog
        open={warningOpen}
        onOpenChange={updateWarningOpen}
        onConfirm={confirmFullAccess}
        confirming={updating}
      />
    </>
  );
}
