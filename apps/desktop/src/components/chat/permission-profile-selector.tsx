"use client";

import type { ApplicationPermissionProfileState } from "@/hooks/use-application-permission-profile";
import type { PermissionProfile } from "@/lib/agent-server/permission-profile-contract";

export type PermissionProfileSelectorProps = {
  readonly state: ApplicationPermissionProfileState;
  readonly onSelect: (profile: PermissionProfile) => void;
};

type ProfileChoice = {
  readonly profile: PermissionProfile;
  readonly label: string;
  readonly description: string;
  readonly unavailable?: string;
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
    description: "在 E2B 和已连接工具范围内自动执行；不代表整个 Windows 主机",
    unavailable: "需要 Phase 5 在线沙箱代际切换后启用",
  },
];

export function PermissionProfileSelector({
  state,
  onSelect,
}: PermissionProfileSelectorProps) {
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
  return (
    <div
      className="flex items-center gap-1"
      aria-label="应用权限设置"
      data-permission-profile-revision={state.record.revision}
    >
      {PROFILE_CHOICES.map((choice) => {
        const disabled = updating || choice.profile === "full_access";
        return (
          <button
            key={choice.profile}
            type="button"
            aria-pressed={selected === choice.profile}
            aria-disabled={disabled ? "true" : undefined}
            disabled={disabled}
            title={`${choice.label} — ${choice.description}${
              choice.unavailable ? `；${choice.unavailable}` : ""
            }`}
            className="text-muted-foreground data-[state=active]:bg-accent data-[state=active]:text-foreground rounded-md px-2 py-1 text-xs disabled:cursor-not-allowed disabled:opacity-60"
            data-state={selected === choice.profile ? "active" : "inactive"}
            onClick={() => onSelect(choice.profile)}
          >
            <span>{choice.label}</span>
            <span className="sr-only">{choice.description}</span>
            {choice.unavailable ? (
              <span className="sr-only">{choice.unavailable}</span>
            ) : null}
          </button>
        );
      })}
      {selected === "full_access" ? (
        <span className="text-destructive sr-only">
          完全访问权限当前不可用，发送已停用。
        </span>
      ) : null}
    </div>
  );
}
