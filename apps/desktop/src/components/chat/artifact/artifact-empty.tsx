import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyTitle,
} from "@/components/ui/empty";

export function ArtifactEmpty() {
  return (
    <Empty>
      <EmptyHeader>
        <EmptyTitle>尚无产物</EmptyTitle>
        <EmptyDescription>
          对话产生的文件和可审查结果将在这里显示。
        </EmptyDescription>
      </EmptyHeader>
    </Empty>
  );
}
