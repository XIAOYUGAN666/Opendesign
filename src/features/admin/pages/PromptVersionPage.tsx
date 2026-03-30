import { useEffect, useMemo, useState } from 'react';

import {
  PromptVersion,
  promptVersionClient,
} from '../services/promptVersionClient';

export default function PromptVersionPage() {
  const [promptKey, setPromptKey] = useState('chat.default');
  const [content, setContent] = useState('');
  const [rollbackReason, setRollbackReason] = useState('');
  const [items, setItems] = useState<PromptVersion[]>([]);
  const [activeVersion, setActiveVersion] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const sortedItems = useMemo(
    () => [...items].sort((a, b) => a.version - b.version),
    [items],
  );

  async function loadItems(currentPromptKey: string): Promise<void> {
    setLoading(true);
    setError('');
    try {
      const versions = await promptVersionClient.list(currentPromptKey);
      setItems(versions);
      try {
        const active = await promptVersionClient.getActive(currentPromptKey);
        setActiveVersion(active.version);
      } catch {
        setActiveVersion(null);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : '加载提示词版本失败';
      setError(message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadItems(promptKey);
  }, [promptKey]);

  async function onCreateVersion(): Promise<void> {
    if (!promptKey.trim() || !content.trim()) {
      setError('prompt key 与内容不能为空');
      return;
    }
    setLoading(true);
    setError('');
    try {
      await promptVersionClient.create({ prompt_key: promptKey.trim(), content: content.trim() });
      setContent('');
      await loadItems(promptKey.trim());
    } catch (err) {
      const message = err instanceof Error ? err.message : '创建提示词版本失败';
      setError(message);
      setLoading(false);
    }
  }

  async function onPublish(version: number): Promise<void> {
    setLoading(true);
    setError('');
    try {
      await promptVersionClient.publish(promptKey, version);
      await loadItems(promptKey);
    } catch (err) {
      const message = err instanceof Error ? err.message : '发布提示词版本失败';
      setError(message);
      setLoading(false);
    }
  }

  async function onRollback(version: number): Promise<void> {
    setLoading(true);
    setError('');
    try {
      await promptVersionClient.rollback(promptKey, version, rollbackReason.trim());
      await loadItems(promptKey);
    } catch (err) {
      const message = err instanceof Error ? err.message : '回滚提示词版本失败';
      setError(message);
      setLoading(false);
    }
  }

  return (
    <section data-testid="admin-prompt-version-page">
      <h3>提示词版本管理</h3>
      {error ? <p>{error}</p> : null}

      <div>
        <input
          data-testid="prompt-key-input"
          value={promptKey}
          placeholder="prompt key"
          onChange={(event) => setPromptKey(event.target.value)}
        />
      </div>

      <div>
        <textarea
          data-testid="prompt-content-input"
          placeholder="提示词内容"
          value={content}
          onChange={(event) => setContent(event.target.value)}
        />
        <button
          data-testid="prompt-create"
          type="button"
          disabled={loading}
          onClick={() => void onCreateVersion()}
        >
          创建版本
        </button>
      </div>

      <div>
        <input
          data-testid="prompt-rollback-reason"
          placeholder="回滚原因（可选）"
          value={rollbackReason}
          onChange={(event) => setRollbackReason(event.target.value)}
        />
      </div>

      <p data-testid="prompt-active-version">
        {activeVersion === null ? '当前无生效版本' : `当前生效版本: v${activeVersion}`}
      </p>

      <ul data-testid="prompt-version-list">
        {sortedItems.map((item) => (
          <li key={item.prompt_version_id} data-testid="prompt-version-item">
            <span>{`v${item.version} [${item.status}] ${item.content}`}</span>
            <button
              type="button"
              data-testid={`prompt-publish-${item.version}`}
              disabled={loading}
              onClick={() => void onPublish(item.version)}
            >
              发布
            </button>
            <button
              type="button"
              data-testid={`prompt-rollback-${item.version}`}
              disabled={loading}
              onClick={() => void onRollback(item.version)}
            >
              回滚到此版本
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
