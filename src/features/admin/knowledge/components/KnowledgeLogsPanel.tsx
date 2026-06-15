import { ListChecks } from "lucide-react";

import type { KnowledgeJob } from "../types";

type KnowledgeLogsPanelProps = {
  jobs: KnowledgeJob[];
};

function jobTypeText(jobType: string): string {
  if (jobType === "parse") return "解析";
  if (jobType === "index") return "索引";
  return "后台任务";
}

function jobStatusText(status: string): string {
  if (status === "queued") return "排队中";
  if (status === "running") return "处理中";
  if (status === "completed") return "已完成";
  if (status === "failed") return "失败";
  return "未知";
}

export function KnowledgeLogsPanel({ jobs }: KnowledgeLogsPanelProps) {
  return (
    <section className="knowledge-side-panel">
      <header className="knowledge-panel-header">
        <div>
          <h3>日志</h3>
          <p>解析任务和后台处理状态。</p>
        </div>
        <ListChecks size={17} />
      </header>
      <div className="knowledge-job-list">
        {jobs.map((job) => (
          <article key={job.id}>
            <strong>{jobTypeText(job.job_type)}</strong>
            <span>{jobStatusText(job.status)}</span>
          </article>
        ))}
        {jobs.length === 0 ? <div className="knowledge-empty">暂无日志</div> : null}
      </div>
    </section>
  );
}
