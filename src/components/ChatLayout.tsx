import { Alert, Button, Layout, Menu, Typography } from 'antd';
import type { MenuProps } from 'antd';
import { PanelLeft, Plus, Trash2 } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';

import ConversationView from '../features/chat/components/ConversationView';
import { runtimeClient, type ThreadSummary } from '../features/chat/services/runtimeClient';
import './ChatLayout.css';

const { Sider, Content } = Layout;
const { Title, Text } = Typography;

export function ChatLayout() {
  const [sessions, setSessions] = useState<ThreadSummary[]>([]);
  const [activeThreadId, setActiveThreadId] = useState('');
  const [loadingSessions, setLoadingSessions] = useState(true);
  const [sessionError, setSessionError] = useState('');

  const loadSessions = useCallback(async () => {
    const response = await runtimeClient.listSessions(100);
    return response.sessions;
  }, []);

  useEffect(() => {
    let cancelled = false;

    const bootstrap = async () => {
      setLoadingSessions(true);
      setSessionError('');
      try {
        const existing = await loadSessions();
        if (cancelled) {
          return;
        }

        if (existing.length > 0) {
          setSessions(existing);
          setActiveThreadId(existing[0].thread_id);
          return;
        }

        const created = await runtimeClient.createSession();
        if (cancelled) {
          return;
        }
        const now = created.created_at;
        setSessions([
          {
            thread_id: created.thread_id,
            status: created.status,
            title: '新对话',
            last_message: '',
            message_count: 0,
            created_at: now,
            updated_at: now,
          },
        ]);
        setActiveThreadId(created.thread_id);
      } catch (error) {
        if (!cancelled) {
          const message = error instanceof Error ? error.message : '会话初始化失败';
          setSessionError(message);
        }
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
    setSessionError('');
    try {
      const created = await runtimeClient.createSession();
      const now = created.created_at;
      const summary: ThreadSummary = {
        thread_id: created.thread_id,
        status: created.status,
        title: '新对话',
        last_message: '',
        message_count: 0,
        created_at: now,
        updated_at: now,
      };
      setSessions((prev) => [summary, ...prev]);
      setActiveThreadId(created.thread_id);
    } catch (error) {
      const message = error instanceof Error ? error.message : '创建会话失败';
      setSessionError(message);
    }
  }, []);

  const onDeleteSession = useCallback(
    async (threadId: string) => {
      const confirmed = window.confirm('删除该历史会话后，将清空会话内全部对话，是否继续？');
      if (!confirmed) {
        return;
      }

      await runtimeClient.deleteSession(threadId);
      const remaining = sessions.filter((item) => item.thread_id !== threadId);
      setSessions(remaining);

      if (threadId !== activeThreadId) {
        return;
      }

      if (remaining.length > 0) {
        setActiveThreadId(remaining[0].thread_id);
        return;
      }

      const created = await runtimeClient.createSession();
      const now = created.created_at;
      setSessions([
        {
          thread_id: created.thread_id,
          status: created.status,
          title: '新对话',
          last_message: '',
          message_count: 0,
          created_at: now,
          updated_at: now,
        },
      ]);
      setActiveThreadId(created.thread_id);
    },
    [activeThreadId, sessions],
  );

  const historyItems = useMemo<MenuProps['items']>(
    () =>
      sessions.map((item) => ({
        key: item.thread_id,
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
                void onDeleteSession(item.thread_id);
              }}
            >
              <Trash2 size={14} />
            </button>
          </div>
        ),
      })),
    [onDeleteSession, sessions],
  );

  return (
    <Layout className="chat-layout-wrapper">
      <Sider width={260} theme="light" className="chat-sider">
        <div className="sider-header">
          <Button
            type="text"
            block
            icon={<Plus size={16} />}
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
              selectedKeys={activeThreadId ? [activeThreadId] : []}
              className="chat-history-menu"
              items={historyItems}
              onClick={({ key }) => setActiveThreadId(String(key))}
            />
            {!loadingSessions && sessions.length === 0 ? (
              <div className="history-empty">暂无会话</div>
            ) : null}
          </div>
        </div>
      </Sider>

      <Content className="chat-main-content">
        <div className="chat-header">
          <div className="chat-header-title">
            <PanelLeft size={18} />
            <Title level={5} style={{ margin: 0, fontWeight: 600 }}>
              OpenDesign Agent
            </Title>
          </div>
        </div>

        <div className="chat-thread-container">
          {sessionError ? (
            <div className="chat-runtime-error">
              <Alert
                type="error"
                showIcon
                message="会话启动失败"
                description={sessionError}
              />
            </div>
          ) : null}
          {activeThreadId ? <ConversationView threadId={activeThreadId} /> : null}
        </div>
      </Content>
    </Layout>
  );
}
