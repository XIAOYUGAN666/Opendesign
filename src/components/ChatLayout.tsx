import { Card, Space, Typography } from 'antd';
import AssistantRuntimeSurface from '../features/agent/AssistantRuntimeSurface';
import AssistantConfigPanel from '../features/agent/AssistantConfigPanel';
import { StatusBar } from './StatusBar';
import './ChatLayout.css';

const { Paragraph, Title } = Typography;

export function ChatLayout() {
  return (
    <div className="chat-layout">
      <Space direction="vertical" size={16} style={{ width: '100%' }}>
        <div className="chat-layout__header">
          <Title level={3} style={{ margin: 0 }}>
            OpenDesign Agent Runtime
          </Title>
        </div>

        <StatusBar />

        <Card>
          <Paragraph style={{ marginBottom: 0 }}>
            当前界面基于 assistant-ui 运行时集成，支持流式消息、工具状态可视化与会话恢复。
          </Paragraph>
        </Card>

        <AssistantRuntimeSurface />

        <AssistantConfigPanel />
      </Space>
    </div>
  );
}
