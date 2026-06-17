import { resumeInterrupt } from "../../lib/commands";
import { buildApprovalDecision, buildRejectDecision } from "./interruptPayload";

type ApprovalCardProps = {
  toolName: string;
  provider: string;
  risk: string;
  description: string;
};

export function ApprovalCard(props: ApprovalCardProps) {
  return (
    <section aria-label="工具审批" className="approval-card">
      <div>{props.provider}</div>
      <strong>{props.toolName}</strong>
      <div>{props.risk}</div>
      <p>{props.description}</p>
      <button type="button" onClick={() => resumeInterrupt(buildApprovalDecision(props.toolName))}>
        批准
      </button>
      <button type="button" onClick={() => resumeInterrupt(buildRejectDecision(props.toolName))}>
        拒绝
      </button>
    </section>
  );
}
