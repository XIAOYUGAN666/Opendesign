export type RuntimeRole = 'user' | 'admin';

function readEnv(...keys: string[]): string {
  const env = import.meta.env as Record<string, string | undefined>;
  for (const key of keys) {
    const value = env[key]?.trim();
    if (value) {
      return value;
    }
  }
  return '';
}

export function getRuntimeAuthHeaders(role: RuntimeRole = 'user'): Record<string, string> {
  const apiKey = readEnv('VITE_CHAT_API_KEY') || 'dev-local-key';
  const tenantId = readEnv('VITE_CHAT_TENANT_ID') || 'opendesign-prod';
  const clientId = readEnv('VITE_CHAT_CLIENT_ID') || 'web-console';
  const userId =
    readEnv('VITE_CHAT_USER_ID') ||
    (role === 'admin' ? 'admin-user' : 'dev-user');

  return {
    Authorization: `Bearer ${apiKey}`,
    'X-Tenant-Id': tenantId,
    'X-Client-Id': clientId,
    'X-User-Id': userId,
    'X-Role': role,
  };
}

export function getChatWsAuthParams(): {
  token: string;
  tenantId: string;
  clientId: string;
  userId: string;
} {
  const headers = getRuntimeAuthHeaders('user');
  return {
    token: headers.Authorization.replace(/^Bearer\s+/i, ''),
    tenantId: headers['X-Tenant-Id'],
    clientId: headers['X-Client-Id'],
    userId: headers['X-User-Id'],
  };
}
