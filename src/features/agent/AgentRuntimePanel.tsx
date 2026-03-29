import { useState } from 'react';

import { listConfigAudit } from './api';
import { useAgentRuntime } from '../../hooks/useAgentRuntime';

export default function AgentRuntimePanel() {
  const { taskId, status, events, isConnected, actions } = useAgentRuntime();
  const [prompt, setPrompt] = useState('请给我一个结构设计步骤清单');
  const [model, setModel] = useState('openai:gpt-4.1-mini');
  const [auditTrail, setAuditTrail] = useState<string[]>([]);

  const handleRetry = async () => {
    const latest = await actions.retry();
    if (latest) {
      await actions.refresh();
    }
  };

  const handleLoadAudit = async () => {
    const data = await listConfigAudit(20);
    const rows = data.events.map((evt) => `${evt.action} | ${evt.version_id} | ${evt.actor_user_id}`);
    setAuditTrail(rows);
  };

  return (
    <section data-testid="agent-runtime-panel">
      <h3>Deep Agent Runtime</h3>
      {!isConnected && <div data-testid="runtime-reconnect-banner">连接已中断，可点击“恢复订阅”尝试重连。</div>}
      <div>
        <label htmlFor="agent-runtime-prompt">任务提示词</label>
        <input
          id="agent-runtime-prompt"
          value={prompt}
          placeholder="输入任务提示词"
          onChange={(e) => setPrompt(e.target.value)}
        />
        <label htmlFor="agent-runtime-model">模型配置</label>
        <input
          id="agent-runtime-model"
          value={model}
          placeholder="输入模型配置"
          onChange={(e) => setModel(e.target.value)}
        />
        <button onClick={() => void actions.execute(prompt, model)}>执行</button>
        <button onClick={() => void actions.refresh()}>刷新状态</button>
        <button onClick={() => void handleRetry()}>重试</button>
        <button onClick={() => void actions.cancel()}>取消当前</button>
        <button onClick={() => actions.resume()}>恢复订阅</button>
        <button onClick={() => actions.disconnect()}>断开订阅</button>
        <button onClick={() => void handleLoadAudit()}>加载配置审计</button>
      </div>
      <div>task_id: {taskId ?? '-'}</div>
      <div>status: {status?.status ?? '-'}</div>
      <div>ws: {isConnected ? 'connected' : 'disconnected'}</div>
      <ul>
        {events.map((event, index) => (
          <li key={`${event.type}-${index}`}>{JSON.stringify(event)}</li>
        ))}
      </ul>
      <ul data-testid="config-audit-trail">
        {auditTrail.map((item, index) => (
          <li key={`audit-${index}`}>{item}</li>
        ))}
      </ul>
    </section>
  );
}
