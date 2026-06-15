import { Save, Settings } from "lucide-react";
import { useEffect, useState } from "react";

import { saveKnowledgeConfig } from "../api";
import type { KnowledgeConfig } from "../types";

type KnowledgeConfigPanelProps = {
  config: KnowledgeConfig | null;
  onSaved: (config: KnowledgeConfig) => void;
};

const DEFAULT_CONFIG: KnowledgeConfig = {
  chunk_size: 1000,
  chunk_overlap: 150,
  similarity_threshold: 0.2,
  vector_weight: 0.3,
  top_k: 8,
};

export function KnowledgeConfigPanel({ config, onSaved }: KnowledgeConfigPanelProps) {
  const [draft, setDraft] = useState<KnowledgeConfig>(config ?? DEFAULT_CONFIG);
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    if (config) {
      setDraft(config);
    }
  }, [config]);

  function update<K extends keyof KnowledgeConfig>(key: K, value: string): void {
    setDraft((current) => ({ ...current, [key]: Number(value) }));
  }

  async function save(): Promise<void> {
    setIsSaving(true);
    try {
      const saved = await saveKnowledgeConfig(draft);
      setDraft(saved);
      onSaved(saved);
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <section className="knowledge-side-panel">
      <header className="knowledge-panel-header">
        <div>
          <h3>配置</h3>
          <p>解析和检索的默认参数。</p>
        </div>
        <Settings size={17} />
      </header>
      <div className="knowledge-config-form">
        <label>
          <span>分块大小</span>
          <input
            type="number"
            min="100"
            max="10000"
            value={draft.chunk_size}
            onChange={(event) => update("chunk_size", event.target.value)}
          />
        </label>
        <label>
          <span>重叠字符</span>
          <input
            type="number"
            min="0"
            max="5000"
            value={draft.chunk_overlap}
            onChange={(event) => update("chunk_overlap", event.target.value)}
          />
        </label>
        <label>
          <span>相似度阈值</span>
          <input
            type="number"
            min="0"
            max="1"
            step="0.05"
            value={draft.similarity_threshold}
            onChange={(event) => update("similarity_threshold", event.target.value)}
          />
        </label>
        <label>
          <span>向量权重</span>
          <input
            type="number"
            min="0"
            max="1"
            step="0.05"
            value={draft.vector_weight}
            onChange={(event) => update("vector_weight", event.target.value)}
          />
        </label>
        <label>
          <span>返回数量</span>
          <input
            type="number"
            min="1"
            max="50"
            value={draft.top_k}
            onChange={(event) => update("top_k", event.target.value)}
          />
        </label>
      </div>
      <button
        type="button"
        className="knowledge-primary-button knowledge-config-save"
        onClick={() => void save()}
        disabled={isSaving}
      >
        <Save size={15} />
        保存配置
      </button>
    </section>
  );
}
