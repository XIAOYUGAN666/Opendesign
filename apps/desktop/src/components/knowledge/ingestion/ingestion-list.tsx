import { OversizeDialog } from "@/components/knowledge/ingestion/oversize-dialog";
import { KnowledgeStatusBadge } from "@/components/knowledge/shared/status-badge";
import { Button } from "@/components/ui/button";
import {
  Progress,
  ProgressLabel,
  ProgressValue,
} from "@/components/ui/progress";
import type { KnowledgeIngestion } from "@/lib/api-server/knowledge-contract";

const ERROR_LABELS: Readonly<Record<string, string>> = {
  unsupported_file_type: "不支持的文件类型",
  file_too_large: "文件过大",
  file_empty: "文件为空",
  file_unreadable: "无法读取文件",
  source_exceeds_local_limit: "来源超过本地上限",
  oversize_requires_pdf: "超大来源必须是 PDF",
  duplicate_content: "内容已存在",
  url_invalid: "网页地址无效",
  url_not_public: "网页不是公开地址",
  url_download_too_large: "网页下载内容过大",
  webpage_fetch_failed: "网页读取失败",
  mineru_auth_failed: "MinerU 凭据不可用",
  mineru_rate_limited: "MinerU 请求受限",
  mineru_unavailable: "MinerU 暂时不可用",
  openai_unavailable: "OpenAI 暂时不可用",
  openrouter_unavailable: "OpenRouter 暂时不可用",
  qdrant_unavailable: "本地 Qdrant 暂时不可用",
  coverage_incomplete: "索引覆盖不完整",
  delete_incomplete: "删除未完整完成",
};

export function IngestionList({
  jobs,
  onConfirm,
  onRetry,
}: {
  readonly jobs: readonly KnowledgeIngestion[];
  readonly onConfirm: (id: string) => Promise<void>;
  readonly onRetry: (id: string) => Promise<void>;
}) {
  const [pendingRetryId, setPendingRetryId] = useState<string | null>(null);
  const [failedRetryId, setFailedRetryId] = useState<string | null>(null);

  async function retry(id: string) {
    setPendingRetryId(id);
    setFailedRetryId(null);
    try {
      await onRetry(id);
    } catch {
      setFailedRetryId(id);
    } finally {
      setPendingRetryId(null);
    }
  }

  if (jobs.length === 0) return null;
  return (
    <section aria-labelledby="ingestions-title" className="flex flex-col gap-3">
      <h3 id="ingestions-title" className="font-medium">
        处理进度
      </h3>
      <ul className="flex flex-col gap-2">
        {jobs.map((job) => (
          <li
            key={job.id}
            className="flex flex-col gap-2 rounded-lg border p-3"
          >
            <div className="flex min-w-0 items-center justify-between gap-2">
              <span className="truncate font-medium">{job.displayName}</span>
              <KnowledgeStatusBadge status={job.stage} />
            </div>
            <Progress value={job.progress}>
              <ProgressLabel>{job.stage}</ProgressLabel>
              <ProgressValue />
            </Progress>
            {job.segmentCount !== null ? (
              <p className="text-sm text-muted-foreground">
                {job.segmentCount} 个 PDF 分段
              </p>
            ) : null}
            {job.errorCategory ? (
              <p role="status" className="text-sm text-destructive">
                {ERROR_LABELS[job.errorCategory] ?? "处理未完成"}
              </p>
            ) : null}
            {job.confirmationRequired && job.segmentCount ? (
              <OversizeDialog
                segmentCount={job.segmentCount}
                onConfirm={() => onConfirm(job.id)}
              />
            ) : null}
            {job.stage === "retryable_failed" ? (
              <>
                {failedRetryId === job.id ? (
                  <p role="alert" className="text-sm text-destructive">
                    重试未能开始，请稍后再试。
                  </p>
                ) : null}
                <Button
                  size="sm"
                  variant="outline"
                  disabled={pendingRetryId === job.id}
                  onClick={() => void retry(job.id)}
                >
                  {pendingRetryId === job.id ? "正在重试…" : "重试"}
                </Button>
              </>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
import { useState } from "react";
