import { Button, Tag, Typography, Popover, Space } from 'antd';
import { ApiOutlined, ToolOutlined } from '@ant-design/icons';
import { AssistantRuntimeProvider } from '@assistant-ui/react';

import { useAssistantRuntime } from './useAssistantRuntime';
import { ClaudeThread } from '../../components/claude';
import './AssistantRuntimeSurface.css';

const { Text } = Typography;

export default function AssistantRuntimeSurface() {
  const { runtime, taskId, status, isConnected, queuePosition, isQueued, sessionId, toolStates, retry, cancel, refresh, resume } =
    useAssistantRuntime();

  const debugContent = (
    <div style={{ maxWidth: 300 }}>
      <Space direction="vertical" style={{ width: '100%' }}>
        <Text type="secondary">Session: {sessionId || '-'}</Text>
        <Text type="secondary">Task: {taskId || '-'}</Text>
        <Text type="secondary">Status: {status?.status || '-'}</Text>
        {isQueued && <Text type="secondary">Queue: {queuePosition}</Text>}
        
        <Space style={{ marginTop: 8 }}>
          <Button size="small" onClick={() => void refresh()}>刷新状态</Button>
          {!isConnected && (
            <Button size="small" type="primary" onClick={() => resume()}>
              恢复连接
            </Button>
          )}
          <Button size="small" onClick={() => void retry()}>重试</Button>
          <Button size="small" danger onClick={() => void cancel()}>取消</Button>
        </Space>
      </Space>
    </div>
  );

  const toolContent = (
    <div style={{ maxHeight: 300, overflowY: 'auto', maxWidth: 350 }}>
      {toolStates.length === 0 ? (
        <Text type="secondary">暂无工具执行记录</Text>
      ) : (
        <Space direction="vertical" style={{ width: '100%' }}>
          {toolStates.map((item, idx) => (
            <div key={idx} style={{ padding: '8px', background: '#f5f5f5', borderRadius: 4 }}>
              <Text strong>{item.tool_name}</Text>
              <br/>
              <Text type="secondary" style={{ fontSize: 12 }}>Status: {item.status}</Text>
              <br/>
              <Text type="secondary" style={{ fontSize: 12 }}>Input: {item.input_summary || '-'}</Text>
            </div>
          ))}
        </Space>
      )}
    </div>
  );

  return (
    <div className="assistant-runtime-surface" data-testid="assistant-runtime-surface">
      <div className="runtime-toolbar">
        <Space>
          <Popover content={debugContent} title="Runtime Info" trigger="click" placement="bottomLeft">
            <Button type="text" size="small" icon={<ApiOutlined />}>
              <Tag color={isConnected ? 'green' : 'error'} style={{ margin: 0, cursor: 'pointer' }}>
                {isConnected ? 'Connected' : 'Disconnected'}
              </Tag>
            </Button>
          </Popover>
          
          <Popover content={toolContent} title="Tool States" trigger="click" placement="bottomLeft">
            <Button type="text" size="small" icon={<ToolOutlined />}>
              Tools
            </Button>
          </Popover>
        </Space>
      </div>

      <div className="runtime-thread-wrapper">
        <AssistantRuntimeProvider runtime={runtime}>
          <ClaudeThread />
        </AssistantRuntimeProvider>
      </div>
    </div>
  );
}
