import { useEffect, useState } from 'react';

import {
  CreateModelConfigInput,
  ModelConfig,
  modelConfigClient,
} from '../services/modelConfigClient';

const DEFAULT_FORM: CreateModelConfigInput = {
  name: '',
  provider: '',
  model_name: '',
  timeout_seconds: 60,
  status: 'enabled',
};

export default function ModelConfigPage() {
  const [items, setItems] = useState<ModelConfig[]>([]);
  const [form, setForm] = useState<CreateModelConfigInput>(DEFAULT_FORM);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function loadItems(): Promise<void> {
    setLoading(true);
    setError('');
    try {
      setItems(await modelConfigClient.list());
    } catch (err) {
      const message = err instanceof Error ? err.message : '加载模型配置失败';
      setError(message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadItems();
  }, []);

  async function onCreate(): Promise<void> {
    if (!form.name.trim() || !form.provider.trim() || !form.model_name.trim()) {
      setError('请填写完整的模型配置字段');
      return;
    }

    setLoading(true);
    setError('');
    try {
      await modelConfigClient.create({
        ...form,
        name: form.name.trim(),
        provider: form.provider.trim(),
        model_name: form.model_name.trim(),
      });
      setForm(DEFAULT_FORM);
      await loadItems();
    } catch (err) {
      const message = err instanceof Error ? err.message : '创建模型配置失败';
      setError(message);
      setLoading(false);
    }
  }

  async function onToggleStatus(item: ModelConfig): Promise<void> {
    setLoading(true);
    setError('');
    try {
      if (item.status === 'enabled') {
        await modelConfigClient.disable(item.model_config_id);
      } else {
        await modelConfigClient.enable(item.model_config_id);
      }
      await loadItems();
    } catch (err) {
      const message = err instanceof Error ? err.message : '更新模型状态失败';
      setError(message);
      setLoading(false);
    }
  }

  return (
    <section data-testid="admin-model-config-page">
      <h3>模型配置管理</h3>
      {error ? <p>{error}</p> : null}

      <div>
        <input
          data-testid="model-config-name"
          placeholder="配置名称"
          value={form.name}
          onChange={(event) => setForm((prev) => ({ ...prev, name: event.target.value }))}
        />
        <input
          data-testid="model-config-provider"
          placeholder="Provider"
          value={form.provider}
          onChange={(event) => setForm((prev) => ({ ...prev, provider: event.target.value }))}
        />
        <input
          data-testid="model-config-model-name"
          placeholder="模型名"
          value={form.model_name}
          onChange={(event) => setForm((prev) => ({ ...prev, model_name: event.target.value }))}
        />
        <input
          data-testid="model-config-timeout"
          type="number"
          min={1}
          value={form.timeout_seconds}
          onChange={(event) =>
            setForm((prev) => ({
              ...prev,
              timeout_seconds: Number(event.target.value) || 1,
            }))
          }
        />
        <button data-testid="model-config-create" type="button" disabled={loading} onClick={() => void onCreate()}>
          新增配置
        </button>
      </div>

      <ul data-testid="model-config-list">
        {items.map((item) => (
          <li key={item.model_config_id} data-testid="model-config-item">
            <span>{`${item.name} (${item.provider}/${item.model_name}) timeout=${item.timeout_seconds}s status=${item.status}`}</span>
            <button
              type="button"
              disabled={loading}
              data-testid={`model-config-toggle-${item.model_config_id}`}
              onClick={() => void onToggleStatus(item)}
            >
              {item.status === 'enabled' ? '停用' : '启用'}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
