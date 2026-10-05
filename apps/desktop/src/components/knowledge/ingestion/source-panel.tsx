import { FileUpIcon, InfoIcon } from "lucide-react";

import { UrlDialog } from "@/components/knowledge/ingestion/url-dialog";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import type { KnowledgeIngestionPolicy } from "@/lib/api-server/knowledge-contract";

function fileSize(value: number) {
  return new Intl.NumberFormat("zh-CN", {
    style: "unit",
    unit: "megabyte",
    maximumFractionDigits: 0,
  }).format(value / 1024 / 1024);
}

export function SourcePanel({
  policy,
  onPickFiles,
  onAddUrl,
  disabled = false,
}: {
  readonly policy: KnowledgeIngestionPolicy | null;
  readonly onPickFiles: () => Promise<void>;
  readonly onAddUrl: (url: string) => Promise<void>;
  readonly disabled?: boolean;
}) {
  return (
    <section
      aria-labelledby="source-panel-title"
      className="flex flex-col gap-3 rounded-xl border p-4"
    >
      <div>
        <h3 id="source-panel-title" className="font-medium">
          添加来源
        </h3>
        <p className="text-sm text-muted-foreground">
          选择文件，或提交一个公开网页链接。
        </p>
      </div>
      <Alert>
        <InfoIcon aria-hidden="true" />
        <AlertTitle>将使用外部 AI 服务处理来源</AlertTitle>
        <AlertDescription>
          源数据会离开本机并发送到 MinerU 解析；规范化文本发送到
          OpenAI；视觉输入经 OpenRouter 发送到其 Google provider。Qdrant
          索引和保留产物存放在本机。
        </AlertDescription>
      </Alert>
      {policy ? (
        <dl className="grid gap-2 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-muted-foreground">支持格式</dt>
            <dd className="break-words">
              {policy.acceptedExtensions.join("、")}
            </dd>
          </div>
          <div>
            <dt className="text-muted-foreground">单次选择</dt>
            <dd>最多 {policy.maxFilesPerSelection} 个文件</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">本地来源上限</dt>
            <dd>{fileSize(policy.maxLocalSourceBytes)}</dd>
          </div>
          <div>
            <dt className="text-muted-foreground">PDF 分段</dt>
            <dd>
              自动分段；超过 {policy.segmentConfirmationThreshold} 段需确认
            </dd>
          </div>
        </dl>
      ) : (
        <p aria-live="polite" className="text-sm text-muted-foreground">
          正在读取摄取策略…
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button
          disabled={disabled || !policy}
          onClick={() => void onPickFiles()}
        >
          <FileUpIcon data-icon="inline-start" aria-hidden="true" />
          选择文件
        </Button>
        <UrlDialog disabled={disabled || !policy} onSubmit={onAddUrl} />
      </div>
    </section>
  );
}
