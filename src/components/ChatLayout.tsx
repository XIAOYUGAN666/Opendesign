import { Card, Space, Typography } from 'antd';
import AgentRuntimePanel from '../features/agent/AgentRuntimePanel';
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
            当前 UI 已切换为 Agent-only 运行模式。请在下方面板填写提示词与模型，直接执行任务并观察事件流。
          </Paragraph>
        </Card>

        <AgentRuntimePanel />
      </Space>
    </div>
  );
}
