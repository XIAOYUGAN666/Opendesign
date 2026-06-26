export type ApprovalMode = "request_approval" | "auto_approve" | "full_access";

export const APPROVAL_MODE_LABELS: Record<ApprovalMode, string> = {
  request_approval: "请求批准",
  auto_approve: "替我审批",
  full_access: "完全访问权限",
};

const STORAGE_KEY = "opendesign.approvalMode";

export function getApprovalModeSnapshot(): ApprovalMode {
  if (typeof window === "undefined") return "request_approval";
  const value = window.localStorage.getItem(STORAGE_KEY);
  if (value === "auto_approve" || value === "full_access") return value;
  return "request_approval";
}

export function setApprovalMode(mode: ApprovalMode) {
  window.localStorage.setItem(STORAGE_KEY, mode);
  window.dispatchEvent(new CustomEvent("opendesign:approval-mode-change"));
}
