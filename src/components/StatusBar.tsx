import { Badge, Card, Typography } from 'antd';
import { useEffect, useState } from 'react';

const { Text } = Typography;

const HTTP_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000';

export function StatusBar() {
  const [isReady, setIsReady] = useState(false);

  useEffect(() => {
    let cancelled = false;

    const checkHealth = async () => {
      try {
        const response = await fetch(`${HTTP_BASE}/health`);
        if (!cancelled) {
          setIsReady(response.ok);
        }
      } catch {
        if (!cancelled) {
          setIsReady(false);
        }
      }
    };

    void checkHealth();
    const timer = window.setInterval(() => {
      void checkHealth();
    }, 5000);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  return (
    <Card size="small">
      <Badge status={isReady ? 'success' : 'error'} text={isReady ? 'Backend Ready' : 'Backend Offline'} />
      <Text type="secondary" style={{ marginLeft: 12 }}>
        状态每 5 秒自动刷新
      </Text>
    </Card>
  );
}
