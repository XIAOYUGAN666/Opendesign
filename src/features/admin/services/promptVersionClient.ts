export type PromptVersionStatus = 'draft' | 'active' | 'rolled_back';

export type PromptVersion = {
  prompt_version_id: string;
  prompt_key: string;
  version: number;
  content: string;
  status: PromptVersionStatus;
  created_by: string;
  note: string;
  created_at: string;
  activated_at: string | null;
};

export type CreatePromptVersionInput = {
  prompt_key: string;
  content: string;
  note?: string;
};

class PromptVersionClient {
  constructor(private readonly baseUrl: string = '/api/v1/admin') {}

  async create(input: CreatePromptVersionInput): Promise<PromptVersion> {
    return this.request<PromptVersion>('/prompt-versions', {
      method: 'POST',
      body: JSON.stringify({
        ...input,
        note: input.note ?? '',
      }),
    });
  }

  async list(promptKey: string): Promise<PromptVersion[]> {
    const payload = await this.request<{ prompt_key: string; items: PromptVersion[] }>(
      `/prompt-versions/${encodeURIComponent(promptKey)}`,
      {
        method: 'GET',
      },
    );
    return payload.items;
  }

  async publish(promptKey: string, version: number): Promise<PromptVersion> {
    return this.request<PromptVersion>(`/prompt-versions/${encodeURIComponent(promptKey)}/publish`, {
      method: 'POST',
      body: JSON.stringify({ version }),
    });
  }

  async rollback(promptKey: string, targetVersion: number, reason: string): Promise<PromptVersion> {
    return this.request<PromptVersion>(`/prompt-versions/${encodeURIComponent(promptKey)}/rollback`, {
      method: 'POST',
      body: JSON.stringify({ target_version: targetVersion, reason }),
    });
  }

  async getActive(promptKey: string): Promise<PromptVersion> {
    return this.request<PromptVersion>(`/prompt-versions/${encodeURIComponent(promptKey)}/active`, {
      method: 'GET',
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
      throw new Error(`prompt version request failed: ${response.status}`);
    }

    return (await response.json()) as T;
  }
}

export const promptVersionClient = new PromptVersionClient();
