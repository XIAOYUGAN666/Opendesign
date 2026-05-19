import { useState } from "react";

import type { RetryMode } from "../services/runtimeClient";

type RetryPanelProps = {
  runId: string;
  retryCount: number;
  disabled?: boolean;
  onRetry: (mode: RetryMode, message?: string) => Promise<void>;
};

export default function RetryPanel({ runId, retryCount, disabled = false, onRetry }: RetryPanelProps) {
  const [rewriteDraft, setRewriteDraft] = useState("");

  return (
    <section className="retry-panel" data-testid="retry-panel">
      <p className="retry-panel-summary" data-testid="retry-panel-summary">
        run: {runId} | retry_count: {retryCount}
      </p>
      <div className="retry-panel-row">
        <button
          className="retry-panel-button"
          type="button"
          data-testid="retry-same-input"
          disabled={disabled}
          onClick={() => {
            void onRetry("same_input");
          }}
        >
          使用原输入重试
        </button>
      </div>
      <div className="retry-panel-rewrite">
        <textarea
          className="retry-panel-input"
          data-testid="retry-rewrite-input"
          value={rewriteDraft}
          onChange={(event) => setRewriteDraft(event.target.value)}
          placeholder="改写输入后重试"
        />
        <button
          className="retry-panel-button"
          type="button"
          data-testid="retry-with-rewrite"
          disabled={disabled || !rewriteDraft.trim()}
          onClick={() => {
            void onRetry("rewrite_input", rewriteDraft.trim());
          }}
        >
          使用改写输入重试
        </button>
      </div>
    </section>
  );
}
