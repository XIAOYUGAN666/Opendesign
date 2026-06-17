import type { ReactNode } from "react";

type ReasoningPart = {
  text?: string;
};

type ReasoningRootProps = {
  active?: boolean;
  children: ReactNode;
  defaultOpen?: boolean;
};

export function ReasoningRoot({ active, children, defaultOpen }: ReasoningRootProps) {
  return (
    <details
      aria-label="推理过程"
      className="opendesign-reasoning"
      data-active={active ? "true" : "false"}
      open={defaultOpen}
    >
      {children}
    </details>
  );
}

export function ReasoningTrigger({ active }: { active?: boolean }) {
  return (
    <summary className="opendesign-reasoning__trigger">
      <span aria-hidden="true" />
      {active ? "正在思考" : "推理过程"}
    </summary>
  );
}

export function ReasoningContent({
  children,
  ...props
}: {
  children: ReactNode;
} & React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className="opendesign-reasoning__content" {...props}>
      {children}
    </div>
  );
}

export function ReasoningText({ children }: { children: ReactNode }) {
  return <div className="opendesign-reasoning__text">{children}</div>;
}

export function Reasoning(part: ReasoningPart) {
  if (!part.text) return null;
  return <p>{part.text}</p>;
}
