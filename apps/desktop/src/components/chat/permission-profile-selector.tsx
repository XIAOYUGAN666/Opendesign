"use client";

import { useState } from "react";
import {
  ChevronDownIcon,
  CircleAlertIcon,
  HandIcon,
  RotateCcwIcon,
  ShieldAlertIcon,
  ShieldCheckIcon,
  UserRoundCheckIcon,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

import { FullAccessWarningDialog } from "@/components/chat/full-access-warning-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Spinner } from "@/components/ui/spinner";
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
  readonly icon: LucideIcon;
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
    icon: HandIcon,
  },
  {
    profile: "auto_review",
    label: "帮我批准",
    description:
      "相同离线 E2B 与 Workspace 边界；由独立 reviewer 审查可委托动作",
    icon: UserRoundCheckIcon,
  },
  {
    profile: "full_access",
    label: "完全访问权限",
    description:
      "在在线 E2B 沙箱与已注册工具范围内自动执行；不代表整个 Windows 主机",
    icon: ShieldAlertIcon,
  },
];

const PROFILE_LABEL = "应用权限设置";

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
      <Badge
        variant="outline"
        role="status"
        aria-live="polite"
        aria-label="正在读取权限设置"
      >
        <Spinner data-icon="inline-start" aria-hidden="true" />
        正在读取权限设置
      </Badge>
    );
  }
  if (state.phase === "unavailable") {
    return (
      <Badge
        variant="outline"
        role="status"
        aria-live="polite"
        aria-label="权限设置暂时不可用"
      >
        <CircleAlertIcon data-icon="inline-start" />
        权限设置暂时不可用
      </Badge>
    );
  }

  const selected = state.record.profile;
  const selectedChoice = PROFILE_CHOICES.find(
    (choice) => choice.profile === selected,
  );
  const SelectedIcon = selectedChoice?.icon ?? ShieldCheckIcon;
  const updating = state.phase === "updating";
  const recoveryBlocked = state.phase === "recovery-blocked";
  const triggerDisabled = updating || recoveryBlocked;

  function updateWarningOpen(open: boolean) {
    setWarningOverride(
      selectedRevision === null ? null : { revision: selectedRevision, open },
    );
  }

  function handleProfileSelect(profile: PermissionProfile) {
    if (profile === "full_access") {
      updateWarningOpen(true);
      return;
    }
    onSelect(profile);
  }

  function confirmFullAccess() {
    acknowledgeFullAccessWarning();
    updateWarningOpen(false);
    if (selected !== "full_access") onSelect("full_access");
  }

  return (
    <>
      <div
        className="flex min-w-0 items-center gap-1"
        aria-label={PROFILE_LABEL}
        data-permission-profile-revision={state.record.revision}
      >
        <DropdownMenu>
          <DropdownMenuTrigger
            render={
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={triggerDisabled}
                aria-label={`${PROFILE_LABEL}：${selectedChoice?.label ?? "未知"}`}
                className={
                  selected === "full_access"
                    ? "max-w-[9rem] min-w-0 shrink text-destructive hover:text-destructive"
                    : "max-w-[9rem] min-w-0 shrink text-muted-foreground"
                }
              >
                <SelectedIcon data-icon="inline-start" aria-hidden="true" />
                <span className="truncate">
                  {selectedChoice?.label ?? "权限设置"}
                </span>
                <ChevronDownIcon data-icon="inline-end" aria-hidden="true" />
              </Button>
            }
          />
          <DropdownMenuContent
            side="top"
            align="start"
            sideOffset={8}
            className="w-[min(20rem,calc(100vw-1.5rem))] max-w-[calc(100vw-1.5rem)] p-2 motion-reduce:animate-none motion-reduce:transition-none"
          >
            <DropdownMenuGroup>
              <DropdownMenuLabel className="px-2 py-1.5 text-sm text-foreground">
                应如何批准 OpenDesign 操作？
              </DropdownMenuLabel>
            </DropdownMenuGroup>
            {selected === "full_access" ? (
              <Badge variant="destructive" className="mx-2 mb-1">
                <ShieldCheckIcon data-icon="inline-start" />
                在线完全访问已启用
              </Badge>
            ) : null}
            <DropdownMenuSeparator />
            <DropdownMenuRadioGroup
              value={selected}
              onValueChange={(value) =>
                handleProfileSelect(value as PermissionProfile)
              }
            >
              {PROFILE_CHOICES.map((choice) => {
                const ChoiceIcon = choice.icon;
                const isFullAccess = choice.profile === "full_access";
                return (
                  <DropdownMenuRadioItem
                    key={choice.profile}
                    value={choice.profile}
                    disabled={triggerDisabled}
                    onClick={
                      isFullAccess
                        ? () => handleProfileSelect(choice.profile)
                        : undefined
                    }
                    className="items-start gap-3 py-2.5 pr-9 pl-2"
                  >
                    <ChoiceIcon
                      aria-hidden="true"
                      className={
                        isFullAccess
                          ? "mt-0.5 shrink-0 text-destructive"
                          : "text-muted-foreground mt-0.5 shrink-0"
                      }
                    />
                    <span className="flex min-w-0 flex-col gap-0.5 text-left">
                      <span className="font-medium">{choice.label}</span>
                      <span className="text-muted-foreground text-xs leading-4 break-words">
                        {choice.description}
                      </span>
                    </span>
                  </DropdownMenuRadioItem>
                );
              })}
            </DropdownMenuRadioGroup>
          </DropdownMenuContent>
        </DropdownMenu>
        {recoveryBlocked && onRetry ? (
          <Button
            type="button"
            variant="link"
            size="sm"
            className="text-destructive"
            onClick={onRetry}
          >
            <RotateCcwIcon data-icon="inline-start" aria-hidden="true" />
            重试切换
          </Button>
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
