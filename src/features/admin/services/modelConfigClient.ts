export type ModelConfigStatus = 'enabled' | 'disabled';

export type ModelConfig = {
  model_config_id: string;
  name: string;
  provider: string;
  model_name: string;
  timeout_seconds: number;
  status: ModelConfigStatus;
  created_by: string;
  updated_by: string;
  created_at: string;
  updated_at: string;
};

export type CreateModelConfigInput = {
  name: string;
  provider: string;
  model_name: string;
  timeout_seconds: number;
  status?: ModelConfigStatus;
};

export type UpdateModelConfigInput = Partial<
  Pick<ModelConfig, 'name' | 'provider' | 'model_name' | 'timeout_seconds' | 'status'>
>;

class ModelConfigClient {
  constructor(private readonly baseUrl: string = '/api/v1/admin') {}

  async list(): Promise<ModelConfig[]> {
    const payload = await this.request<{ items: ModelConfig[] }>('/model-configs', {
      method: 'GET',
    });
    return payload.items;
  }

  async create(input: CreateModelConfigInput): Promise<ModelConfig> {
    return this.request<ModelConfig>('/model-configs', {
      method: 'POST',
      body: JSON.stringify({
        ...input,
        status: input.status ?? 'enabled',
      }),
    });
  }

  async update(modelConfigId: string, input: UpdateModelConfigInput): Promise<ModelConfig> {
    return this.request<ModelConfig>(`/model-configs/${encodeURIComponent(modelConfigId)}`, {
      method: 'PATCH',
      body: JSON.stringify(input),
    });
  }

  async enable(modelConfigId: string): Promise<ModelConfig> {
    return this.request<ModelConfig>(`/model-configs/${encodeURIComponent(modelConfigId)}/enable`, {
      method: 'POST',
    });
  }

  async disable(modelConfigId: string): Promise<ModelConfig> {
    return this.request<ModelConfig>(`/model-configs/${encodeURIComponent(modelConfigId)}/disable`, {
      method: 'POST',
    });
  }

  private async request<T>(path: string, init: RequestInit): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(init.headers ?? {}),
      },
    });

    if (!response.ok) {
      throw new Error(`model config request failed: ${response.status}`);
    }
    return (await response.json()) as T;
  }
}

export const modelConfigClient = new ModelConfigClient();
