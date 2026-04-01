import { useCallback, useEffect, useMemo, useState } from 'react';
import { Layout, Menu, Button, Typography } from 'antd';
import type { MenuProps } from 'antd';
import { PlusOutlined, SettingOutlined, CompassOutlined, DeleteOutlined } from '@ant-design/icons';
import AssistantRuntimeSurface from '../features/agent/AssistantRuntimeSurface';
import { StatusBar } from './StatusBar';
import { createSession, deleteSession, listSessions, type SessionSummary } from '../features/agent/api';
import './ChatLayout.css';

const { Sider, Content } = Layout;
const { Title, Text } = Typography;

export function ChatLayout() {
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [activeSessionId, setActiveSessionId] = useState('');
  const [loadingSessions, setLoadingSessions] = useState(true);

  const loadSessions = useCallback(async () => {
    const response = await listSessions(100);
    return response.sessions;
  }, []);

  useEffect(() => {
    let cancelled = false;

    const bootstrap = async () => {
      setLoadingSessions(true);
      try {
        const existing = await loadSessions();
        if (cancelled) {
          return;
        }

        if (existing.length > 0) {
          setSessions(existing);
          setActiveSessionId(existing[0].session_id);
          return;
        }

        const created = await createSession();
        if (cancelled) {
          return;
        }
        setSessions([created]);
        setActiveSessionId(created.session_id);
      } finally {
        if (!cancelled) {
          setLoadingSessions(false);
        }
      }
    };

    void bootstrap();
    return () => {
      cancelled = true;
    };
  }, [loadSessions]);

  const onCreateSession = useCallback(async () => {
    const created = await createSession();
    setSessions((prev) => [created, ...prev]);
    setActiveSessionId(created.session_id);
  }, []);

  const onDeleteSession = useCallback(
    async (sessionId: string) => {
      const confirmed = window.confirm('删除该历史会话后，将清空会话内全部对话，是否继续？');
      if (!confirmed) {
        return;
      }

      await deleteSession(sessionId);
      const remaining = sessions.filter((item) => item.session_id !== sessionId);
      setSessions(remaining);

      if (sessionId !== activeSessionId) {
        return;
      }

      if (remaining.length > 0) {
        setActiveSessionId(remaining[0].session_id);
        return;
      }

      const created = await createSession();
      setSessions([created]);
      setActiveSessionId(created.session_id);
    },
    [activeSessionId, sessions],
  );

  const historyItems = useMemo<MenuProps['items']>(
    () =>
      sessions.map((item) => ({
        key: item.session_id,
        label: (
          <div className="history-item-row">
            <span className="history-item-title" title={item.title}>
              {item.title || '新对话'}
            </span>
            <button
              type="button"
              className="history-delete-btn"
              aria-label="删除会话"
              onClick={(event) => {
                event.preventDefault();
                event.stopPropagation();
                void onDeleteSession(item.session_id);
              }}
            >
              <DeleteOutlined />
            </button>
          </div>
        ),
      })),
    [onDeleteSession, sessions],
  );

  return (
    <Layout className="chat-layout-wrapper">
      <Sider 
        width={260} 
        theme="light" 
        className="chat-sider"
      >
        <div className="sider-header">
          <Button 
            type="text" 
            block 
            icon={<PlusOutlined />} 
            className="new-chat-btn"
            onClick={() => void onCreateSession()}
          >
            新聊天
          </Button>
        </div>
        
        <div className="sider-content">
          <div className="sider-section">
            <Text className="sider-section-title">Recent</Text>
            <Menu
              mode="inline"
              inlineIndent={16}
              selectedKeys={activeSessionId ? [activeSessionId] : []}
              className="chat-history-menu"
              items={historyItems}
              onClick={({ key }) => setActiveSessionId(String(key))}
            />
            {!loadingSessions && sessions.length === 0 ? (
              <div className="history-empty">暂无会话</div>
            ) : null}
          </div>
        </div>

        <div className="sider-footer">
          <Menu
            mode="inline"
            selectable={false}
            items={[
              {
                key: 'explore',
                icon: <CompassOutlined />,
                label: 'Explore',
              },
              {
                key: 'settings',
                icon: <SettingOutlined />,
                label: 'Settings',
              }
            ]}
          />
        </div>
      </Sider>

      <Content className="chat-main-content">
        <div className="chat-header">
          <div className="chat-header-title">
            <Title level={5} style={{ margin: 0, fontWeight: 600 }}>OpenDesign Agent</Title>
            <StatusBar />
          </div>
        </div>
        
        <div className="chat-thread-container">
          {activeSessionId ? <AssistantRuntimeSurface sessionId={activeSessionId} /> : null}
        </div>
      </Content>
    </Layout>
  );
}
