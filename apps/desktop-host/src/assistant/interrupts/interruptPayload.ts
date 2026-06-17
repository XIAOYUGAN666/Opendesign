export function buildApprovalDecision(tool: string) {
  return {
    decisions: [{ type: "approve", tool }],
  };
}

export function buildRejectDecision(tool: string) {
  return {
    decisions: [{ type: "reject", tool }],
  };
}
