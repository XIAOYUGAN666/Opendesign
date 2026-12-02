"use client";

import { useState } from "react";
import {
  CircleAlertIcon,
  HandIcon,
  RotateCcwIcon,
  ShieldAlertIcon,
  ShieldCheckIcon,
  UserRoundCheckIcon,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

import { FullAccessWarningDialog } from "@/features/permissions/components/full-access-warning-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import type { ApplicationPermissionProfileState } from "@/features/permissions/hooks/use-application-permission-profile";
import type { PermissionProfile } from "@/features/permissions/permission-profile-contract";

export type PermissionProfileSelectorProps = {
  readonly state: ApplicationPermissionProfileState;
  readonly onSelect: (profile: PermissionProfile) => void;
  readonly onRetry?: () => void;
  readonly iconOnly?: boolean;
  readonly onOpenSettings?: () => void;
};

type ProfileChoice = {
  readonly profile: PermissionProfile;
  readonly label: string;
  readonly description: string;
  readonly icon: LucideIcon;
};

const PROFILE_CHOICES: readonly ProfileChoice[] = [
  {
    profile: "ask_user",
    label: "请求批准",
    description: "联网或写入项目外的文件前问你。",
    icon: HandIcon,
  },
  {
    profile: "auto_review",
    label: "帮我批准",
    description: "帮你审核联网和写入项目外文件的请求。",
    icon: UserRoundCheckIcon,
  },
  {
    profile: "full_access",
    label: "完全访问",
    description: "可直接使用本机文件、运行命令和联网。",
    icon: ShieldAlertIcon,
  },
];

const PROFILE_LABEL = "应用权限设置";

export function PermissionProfileSelector({
  state,
  onSelect,
  onRetry,
  iconOnly = false,
  onOpenSettings,
}: PermissionProfileSelectorProps) {
  const [warningRevision, setWarningRevision] = useState<number | null>(null);
  const selectedRevision =
    state.phase === "loading" || state.phase === "unavailable"
      ? null
      : state.record.revision;
  const warningOpen =
    warningRevision !== null && warningRevision === selectedRevision;

  if (state.phase === "loading") {
    return (
      <div role="status" aria-live="polite" aria-label="正在读取权限设置">
        <Skeleton className={iconOnly ? "size-7" : "h-6 w-20"} />
      </div>
    );
  }
  if (state.phase === "unavailable") {
    return (
      <div className="flex items-center gap-1">
        <Badge
          variant="outline"
          role="status"
          aria-live="polite"
          aria-label="权限设置暂时不可用"
          title={iconOnly ? "权限设置暂时不可用" : undefined}
        >
          <CircleAlertIcon data-icon="inline-start" aria-hidden="true" />
          {!iconOnly && "暂不可用"}
        </Badge>
        {onRetry ? (
          <Button
            type="button"
            variant="link"
            size={iconOnly ? "icon-sm" : "sm"}
            aria-label="重试"
            title={iconOnly ? "重试" : undefined}
            onClick={onRetry}
          >
            <RotateCcwIcon aria-hidden="true" />
            {!iconOnly && "重试"}
          </Button>
        ) : null}
      </div>
    );
  }

  const selected = state.record.profile;
  const selectedChoice = PROFILE_CHOICES.find(
    (choice) => choice.profile === selected,
  );
  const SelectedIcon = selectedChoice?.icon ?? ShieldCheckIcon;
  const updating = state.phase === "updating";
  const triggerDisabled = updating;

  function updateWarningOpen(open: boolean) {
    setWarningRevision(open ? selectedRevision : null);
  }

  function handleProfileSelect(profile: PermissionProfile) {
    if (profile === selected) return;
    if (profile === "full_access") {
      updateWarningOpen(true);
      return;
    }
    onSelect(profile);
  }

  function confirmFullAccess() {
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
                size={iconOnly ? "icon" : "sm"}
                disabled={triggerDisabled}
                aria-label={`${PROFILE_LABEL}：${selectedChoice?.label ?? "未知"}`}
                title={
                  iconOnly
                    ? (selectedChoice?.label ?? PROFILE_LABEL)
                    : undefined
                }
                className={cn(
                  iconOnly ? "rounded-lg" : "shrink-0 whitespace-nowrap",
                  selected === "full_access"
                    ? "text-destructive hover:text-destructive"
                    : "text-muted-foreground",
                )}
              >
                <SelectedIcon data-icon="inline-start" aria-hidden="true" />
                {!iconOnly && (
                  <span>{selectedChoice?.label ?? "权限设置"}</span>
                )}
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
                操作权限
              </DropdownMenuLabel>
            </DropdownMenuGroup>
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
                    closeOnClick={true}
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
            {onOpenSettings ? (
              <>
                <DropdownMenuSeparator />
                <DropdownMenuItem closeOnClick onClick={onOpenSettings}>
                  权限设置
                </DropdownMenuItem>
              </>
            ) : null}
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
      {state.phase === "ready" && state.saveError ? (
        <p
          role="status"
          aria-live="polite"
          className="text-xs text-destructive"
        >
          未能确认更改，当前权限已刷新。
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
