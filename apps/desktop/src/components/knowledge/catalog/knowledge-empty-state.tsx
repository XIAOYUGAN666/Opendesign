import { BookOpenIcon } from "lucide-react";

import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@/components/ui/empty";

export function KnowledgeEmptyState() {
  return (
    <Empty>
      <EmptyHeader>
        <EmptyMedia variant="icon">
          <BookOpenIcon aria-hidden="true" />
        </EmptyMedia>
        <EmptyTitle>还没有知识库</EmptyTitle>
        <EmptyDescription>
          创建一个知识库，然后选择本地文件或添加公开网页链接。
        </EmptyDescription>
      </EmptyHeader>
    </Empty>
  );
}
