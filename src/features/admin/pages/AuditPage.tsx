import { useEffect, useMemo, useState } from "react";

import { AuditLogItem, AuditQueryInput, auditClient } from "../services/auditClient";

type FilterState = {
  thread_id: string;
  run_id: string;
  trace_id: string;
  tool_name: string;
  actor_id: string;
  target_type: string;
  start_at: string;
  end_at: string;
};

const DEFAULT_FILTERS: FilterState = {
  thread_id: "",
  run_id: "",
  trace_id: "",
  tool_name: "",
  actor_id: "",
  target_type: "",
  start_at: "",
  end_at: "",
};

function buildQuery(filters: FilterState): AuditQueryInput {
  return {
    thread_id: filters.thread_id.trim() || undefined,
    run_id: filters.run_id.trim() || undefined,
    trace_id: filters.trace_id.trim() || undefined,
    tool_name: filters.tool_name.trim() || undefined,
    actor_id: filters.actor_id.trim() || undefined,
    target_type: filters.target_type.trim() || undefined,
    start_at: filters.start_at.trim() || undefined,
    end_at: filters.end_at.trim() || undefined,
    limit: 100,
  };
}

function renderChain(item: AuditLogItem): string {
  const parts: string[] = [];
  if (item.thread_id) {
    parts.push(`thread=${item.thread_id}`);
  }
  if (item.run_id) {
    parts.push(`run=${item.run_id}`);
  }
  if (item.trace_id) {
    parts.push(`trace=${item.trace_id}`);
  }
  return parts.join(" | ") || "-";
}

export default function AuditPage() {
  const [items, setItems] = useState<AuditLogItem[]>([]);
  const [filters, setFilters] = useState<FilterState>(DEFAULT_FILTERS);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const sorted = useMemo(
    () => [...items].sort((a, b) => b.created_at.localeCompare(a.created_at)),
    [items],
  );

  async function load(nextFilters: FilterState): Promise<void> {
    setLoading(true);
    setError("");
    try {
      const payload = await auditClient.query(buildQuery(nextFilters));
      setItems(payload.items);
    } catch (err) {
      const message = err instanceof Error ? err.message : "加载审计日志失败";
      setError(message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load(DEFAULT_FILTERS);
  }, []);

  async function onSearch(): Promise<void> {
    await load(filters);
  }

  return (
    <section data-testid="admin-audit-page">
      <h3>审计日志检索</h3>
      {error ? <p>{error}</p> : null}

      <div>
        <input
          data-testid="audit-filter-thread"
          placeholder="thread_id"
          value={filters.thread_id}
          onChange={(event) => setFilters((prev) => ({ ...prev, thread_id: event.target.value }))}
        />
        <input
          data-testid="audit-filter-run"
          placeholder="run_id"
          value={filters.run_id}
          onChange={(event) => setFilters((prev) => ({ ...prev, run_id: event.target.value }))}
        />
        <input
          data-testid="audit-filter-trace"
          placeholder="trace_id"
          value={filters.trace_id}
          onChange={(event) => setFilters((prev) => ({ ...prev, trace_id: event.target.value }))}
        />
        <input
          data-testid="audit-filter-tool"
          placeholder="tool_name"
          value={filters.tool_name}
          onChange={(event) => setFilters((prev) => ({ ...prev, tool_name: event.target.value }))}
        />
        <input
          data-testid="audit-filter-actor"
          placeholder="actor_id"
          value={filters.actor_id}
          onChange={(event) => setFilters((prev) => ({ ...prev, actor_id: event.target.value }))}
        />
        <input
          data-testid="audit-filter-target"
          placeholder="target_type"
          value={filters.target_type}
          onChange={(event) => setFilters((prev) => ({ ...prev, target_type: event.target.value }))}
        />
        <input
          data-testid="audit-filter-start"
          placeholder="start_at"
          value={filters.start_at}
          onChange={(event) => setFilters((prev) => ({ ...prev, start_at: event.target.value }))}
        />
        <input
          data-testid="audit-filter-end"
          placeholder="end_at"
          value={filters.end_at}
          onChange={(event) => setFilters((prev) => ({ ...prev, end_at: event.target.value }))}
        />
        <button data-testid="audit-search" type="button" disabled={loading} onClick={() => void onSearch()}>
          {loading ? "查询中" : "查询"}
        </button>
      </div>

      <ul data-testid="audit-list">
        {sorted.map((item) => (
          <li key={item.audit_id} data-testid="audit-item">
            <div>{`${item.created_at} | ${item.action} | ${item.result}`}</div>
            <div>{`${item.actor_role}:${item.actor_id} -> ${item.target_type}:${item.target_id}`}</div>
            <div>{`链路: ${renderChain(item)}`}</div>
            <div>{`详情: ${JSON.stringify(item.details)}`}</div>
          </li>
        ))}
      </ul>
    </section>
  );
}
