import { Button, Tag, Typography, Space } from 'antd';
import { ApiOutlined } from '@ant-design/icons';
import { useState } from 'react';
import { AssistantRuntimeProvider } from '@assistant-ui/react';

import { useAssistantRuntime } from './useAssistantRuntime';
import { ClaudeThread } from '../../components/claude';
import './AssistantRuntimeSurface.css';

const { Text } = Typography;

type AssistantRuntimeSurfaceProps = {
  sessionId?: string;
};

export default function AssistantRuntimeSurface({ sessionId }: AssistantRuntimeSurfaceProps) {
  const {
    runtime,
    taskId,
    status,
    isConnected,
    queuePosition,
    isQueued,
    sessionId: runtimeSessionId,
    retry,
    cancel,
    refresh,
    resume,
  } =
    useAssistantRuntime({ sessionId });
  const [showRuntimeInfo, setShowRuntimeInfo] = useState(true);
  const canRetryFailedTask = status?.status === 'failed' && Boolean(status?.can_retry);

  return (
    <div className="assistant-runtime-surface" data-testid="assistant-runtime-surface">
      <div className="runtime-toolbar">
        <Space>
          <Button type="text" size="small" icon={<ApiOutlined />} onClick={() => setShowRuntimeInfo((current) => !current)}>
            <Tag color={isConnected ? 'green' : 'error'} style={{ margin: 0, cursor: 'pointer' }}>
              {isConnected ? 'WS Connected' : 'WS Disconnected'}
            </Tag>
          </Button>
        </Space>
      </div>

      {showRuntimeInfo ? (
        <div className="runtime-info-panel">
          <Space direction="vertical" style={{ width: '100%' }}>
            <Text type="secondary">Session: {runtimeSessionId || '-'}</Text>
            <Text type="secondary">Task: {taskId || '-'}</Text>
            <Text type="secondary">Status: {status?.status || '-'}</Text>
            {isQueued ? <Text type="secondary">Queue: {queuePosition}</Text> : null}

            <Space style={{ marginTop: 8 }}>
              <Button size="small" onClick={() => void refresh()}>刷新状态</Button>
              {!isConnected ? (
                <Button size="small" type="primary" onClick={() => resume()}>
                  恢复连接
                </Button>
              ) : null}
              <Button size="small" danger onClick={() => void cancel()}>取消</Button>
            </Space>
          </Space>
        </div>
      ) : null}

      <div className="runtime-thread-wrapper">
        <AssistantRuntimeProvider runtime={runtime}>
          <ClaudeThread onRetryFailedTask={() => void retry()} canRetryFailedTask={canRetryFailedTask} />
        </AssistantRuntimeProvider>
      </div>
    </div>
  );
}
