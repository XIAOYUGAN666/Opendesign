import { Button, Card, Form, Input, List, Space, Typography } from 'antd';
import { useEffect, useMemo, useState } from 'react';

import {
  type AssistantConfigAuditEvent,
  type AssistantConfigVersion,
  createConfigVersion,
  getActiveConfig,
  listConfigAudit,
  rollbackConfigVersion,
} from './api';

const { Text } = Typography;

export default function AssistantConfigPanel() {
  const [loading, setLoading] = useState(false);
  const [active, setActive] = useState<AssistantConfigVersion | null>(null);
  const [audit, setAudit] = useState<AssistantConfigAuditEvent[]>([]);

  const refresh = async () => {
    setLoading(true);
    try {
      const [activeConfig, auditResp] = await Promise.all([getActiveConfig(), listConfigAudit(20)]);
      setActive(activeConfig);
      setAudit(auditResp.events);
    } catch {
      setActive(null);
      setAudit([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void refresh();
  }, []);

  const latestVersionId = useMemo(() => (active ? active.version_id : ''), [active]);

  return (
    <Card title="配置管理" data-testid="assistant-config-panel" loading={loading}>
      <Space direction="vertical" size={12} style={{ width: '100%' }}>
        <Text type="secondary">配置变更仅影响新会话，当前会话保持既有运行配置。</Text>
        <Form
          layout="vertical"
          initialValues={{ model_profile: 'openai:gpt-4.1-mini', prompt_template: '你是结构助手', tool_profile: 'default', note: '' }}
          onFinish={async (values) => {
            await createConfigVersion(values);
            await refresh();
          }}
        >
          <Form.Item name="model_profile" label="模型配置" rules={[{ required: true }]}> 
            <Input />
          </Form.Item>
          <Form.Item name="prompt_template" label="提示模板" rules={[{ required: true }]}> 
            <Input />
          </Form.Item>
          <Form.Item name="tool_profile" label="工具模板" rules={[{ required: true }]}> 
            <Input />
          </Form.Item>
          <Form.Item name="note" label="变更说明">
            <Input />
          </Form.Item>
          <Space>
            <Button type="primary" htmlType="submit">
              发布配置版本
            </Button>
            <Button onClick={() => void refresh()}>刷新</Button>
          </Space>
        </Form>

        <Card type="inner" title="当前生效版本">
          <Text>version: {latestVersionId || '-'}</Text>
          <br />
          <Text>model: {active?.model_profile || '-'}</Text>
          <br />
          <Button
            size="small"
            disabled={!latestVersionId}
            onClick={() => {
              if (!latestVersionId) {
                return;
              }
              void rollbackConfigVersion(latestVersionId).then(refresh);
            }}
          >
            回滚到当前版本
          </Button>
        </Card>

        <Card type="inner" title="配置审计轨迹">
          <List
            dataSource={audit}
            locale={{ emptyText: '暂无配置审计记录' }}
            renderItem={(item) => (
              <List.Item>
                <Space direction="vertical" size={0}>
                  <Text strong>{item.action}</Text>
                  <Text type="secondary">version: {item.version_id}</Text>
                  <Text type="secondary">actor: {item.actor_user_id}</Text>
                </Space>
              </List.Item>
            )}
          />
        </Card>
      </Space>
    </Card>
  );
}
