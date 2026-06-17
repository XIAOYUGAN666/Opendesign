import type { ReactNode } from "react";

type ToolGroupRootProps = {
  children: ReactNode;
  defaultOpen?: boolean;
};

export function ToolGroupRoot({ children, defaultOpen }: ToolGroupRootProps) {
  return (
    <details aria-label="工具调用组" className="opendesign-tool-group" open={defaultOpen}>
      {children}
    </details>
  );
}

export function ToolGroupTrigger({
  active,
  count,
}: {
  active?: boolean;
  count: number;
}) {
  return (
    <summary className="opendesign-tool-group__trigger" data-active={active ? "true" : "false"}>
      <span aria-hidden="true" />
      {count} 个工具调用
    </summary>
  );
}

export function ToolGroupContent({ children }: { children: ReactNode }) {
  return <div className="opendesign-tool-group__content">{children}</div>;
}
