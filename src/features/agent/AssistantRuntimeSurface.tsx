import { Button, Card, List, Space, Tag, Typography } from 'antd';
import { AssistantRuntimeProvider } from '@assistant-ui/react';
import { Thread } from '@assistant-ui/react-ui';

import { useAssistantRuntime } from './useAssistantRuntime';

const { Text } = Typography;

export default function AssistantRuntimeSurface() {
  const { runtime, taskId, status, isConnected, queuePosition, isQueued, sessionId, toolStates, retry, cancel, refresh, resume } =
    useAssistantRuntime();

  return (
    <section data-testid="assistant-runtime-surface">
      <Space direction="vertical" size={12} style={{ width: '100%' }}>
        <Card>
          <Space wrap>
            <Tag color={isConnected ? 'green' : 'default'}>{isConnected ? 'WS Connected' : 'WS Disconnected'}</Tag>
            <Tag color="blue">session: {sessionId}</Tag>
            <Tag color="purple">task: {taskId ?? '-'}</Tag>
            <Tag color="cyan">status: {status?.status ?? '-'}</Tag>
            {isQueued && <Tag color="orange">queue: {queuePosition ?? '-'}</Tag>}
            <Button size="small" onClick={() => void refresh()}>
              刷新状态
            </Button>
            {!isConnected && (
              <Button size="small" onClick={() => resume()}>
                恢复连接
              </Button>
            )}
            <Button size="small" onClick={() => void retry()}>
              重试
            </Button>
            <Button size="small" danger onClick={() => void cancel()}>
              取消当前
            </Button>
          </Space>
        </Card>

        <Card>
          <AssistantRuntimeProvider runtime={runtime}>
            <Thread />
          </AssistantRuntimeProvider>
        </Card>

        <Card title="工具状态">
          <List
            dataSource={toolStates}
            locale={{ emptyText: '暂无工具执行记录' }}
            renderItem={(item) => (
              <List.Item>
                <Space direction="vertical" size={2}>
                  <Text strong>{item.tool_name}</Text>
                  <Text type="secondary">status: {item.status}</Text>
                  <Text type="secondary">input: {item.input_summary || '-'}</Text>
                  <Text type="secondary">seq: {item.seq}</Text>
                </Space>
              </List.Item>
            )}
          />
        </Card>
      </Space>
    </section>
  );
}
