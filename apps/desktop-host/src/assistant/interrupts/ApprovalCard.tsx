type ApprovalCardProps = {
  toolName: string;
  provider: string;
  risk: string;
  description: string;
  onApprove: () => void;
  onReject: () => void;
};

export function ApprovalCard(props: ApprovalCardProps) {
  return (
    <section aria-label="工具审批" className="approval-card">
      <div>{props.provider}</div>
      <strong>{props.toolName}</strong>
      <div>{props.risk}</div>
      <p>{props.description}</p>
      <button type="button" onClick={props.onApprove}>批准</button>
      <button type="button" onClick={props.onReject}>拒绝</button>
    </section>
  );
}
