import { Button, Space } from 'antd';

interface ChatControlsProps {
  onReconnect: () => void;
  onDisconnect: () => void;
  onAbort: () => void;
  disabledAbort?: boolean;
}

export function ChatControls({ onReconnect, onDisconnect, onAbort, disabledAbort }: ChatControlsProps) {
  return (
    <Space>
      <Button onClick={onReconnect}>连接</Button>
      <Button danger onClick={onDisconnect}>
        断开
      </Button>
      <Button type="primary" ghost danger onClick={onAbort} disabled={disabledAbort}>
        停止生成
      </Button>
    </Space>
  );
}
