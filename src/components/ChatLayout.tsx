import { useMemo, useState } from 'react';
import { Alert, Button, Card, Input, Space, Tag, Typography } from 'antd';
import { useChat } from '../hooks/useChat';
import { ChatControls } from '../features/chat/ChatControls';
import { Disclaimer } from '../features/chat/Disclaimer';
import { ReferenceView } from '../features/chat/ReferenceView';
import { StepTracker } from '../features/chat/StepTracker';
import { StatusBar } from './StatusBar';
import './ChatLayout.css';

const { Paragraph, Text, Title } = Typography;

export function ChatLayout() {
  const {
    messages,
    steps,
    connectionStatus,
    error,
    isReady,
    sendMessage,
    connect,
    disconnect,
    abortGeneration,
    sessionId,
  } = useChat();
  const [draft, setDraft] = useState('');

  const statusColor = useMemo(() => {
    if (connectionStatus === 'connected') return 'green';
    if (connectionStatus === 'connecting') return 'blue';
    if (connectionStatus === 'error') return 'red';
    return 'default';
  }, [connectionStatus]);

  const submitMessage = () => {
    sendMessage(draft);
    setDraft('');
  };

  return (
    <div className="chat-layout">
      <Space direction="vertical" size={16} style={{ width: '100%' }}>
        <div className="chat-layout__header">
          <Title level={3} style={{ margin: 0 }}>
            OpenDesign Assistant
          </Title>
          <Space>
            <Tag color={statusColor}>{connectionStatus}</Tag>
            <ChatControls
              onReconnect={connect}
              onDisconnect={disconnect}
              onAbort={abortGeneration}
              disabledAbort={!isReady}
            />
          </Space>
        </div>

        <Card>
          <Paragraph style={{ marginBottom: 0 }}>
            <Text type="secondary">Session: {sessionId ?? '未创建'}</Text>
          </Paragraph>
        </Card>

        <StatusBar />

        {error ? <Alert type="error" message={error} showIcon /> : null}

        <StepTracker steps={steps} />

        <Card title="消息窗口">
          <Space direction="vertical" size={12} style={{ width: '100%' }}>
            {messages.length === 0 ? (
              <Paragraph type="secondary">暂无消息，输入内容后发送以开始对话。</Paragraph>
            ) : (
              messages.map((message) => (
                <Card key={message.id} size="small">
                  <Text strong>{message.role.toUpperCase()}</Text>
                  <ReferenceView content={message.content} />
                </Card>
              ))
            )}
          </Space>
        </Card>

        <Space.Compact style={{ width: '100%' }}>
          <Input
            value={draft}
            placeholder="请输入设计需求"
            onChange={(event) => setDraft(event.target.value)}
            onPressEnter={submitMessage}
            disabled={!isReady}
          />
          <Button type="primary" onClick={submitMessage} disabled={!isReady}>
            发送
          </Button>
        </Space.Compact>

        <Disclaimer />
      </Space>
    </div>
  );
}
