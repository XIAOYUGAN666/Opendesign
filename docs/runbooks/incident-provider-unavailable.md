# Runbook: Provider Unavailable 故障处置

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-15
Review Due: 2026-06-28
Scope: backend

## 1. 触发条件

出现以下任一情况：

- 模型调用持续超时或返回 provider unavailable。
- OpenAI/DeepSeek key 失效。
- Dlubal embedding 或 Chroma 查询因为 provider 问题失败。
- Web search provider 不可用。
- 事件流中连续出现 error，且无最终 assistant message。

## 2. 影响范围

- Deep Agents run 无法完成。
- Dlubal 知识索引或检索失败。
- Web search 工具不可用。
- 任务延迟显著上升。

## 3. 快速诊断

1. 检查 Agent Server 健康状态：`GET /health`。
2. 检查 `/docs` 是否可访问。
3. 检查 `backend/.env` 中的模型供应商 key。
4. 检查 `DEFAULT_MODEL` 是否是 LangChain 支持的 `provider:model` 标识。
5. 若是 Dlubal 问题，检查 `/api/admin/knowledge/status`。
6. 若是 web search，检查 `TAVILY_API_KEY`。

## 4. 处置步骤

1. 确认 API key 与网络可达性。
2. 临时切换 `DEFAULT_MODEL` 到已知可用模型。
3. 如果 embedding provider 不可用，暂停 Dlubal 重建索引，不要误删知识来源。
4. 如果 Tavily 不可用，临时关闭前端“联网搜索”开关，普通聊天路径仍可用。
5. 观察错误率是否恢复到阈值内。

当前后端不提供自研模型 fallback/retry 策略。若未来确需 fallback，只能通过 LangChain
官方 middleware 设计，不增加本项目自定义模型层。

## 5. 验证恢复

- 普通提示词可稳定返回 assistant message。
- 官方 stream 返回 `messages` 与 `values`。
- `stream.values.mcp_snapshot` 仍能出现。
- 模型调用超时率恢复到正常区间。
- Dlubal 状态不是由 provider 错误导致的 `failed`。
- Web search 关闭时普通聊天不受影响。

## 6. 回滚步骤

1. 回滚最近模型配置变更。
2. 重启 Agent Server。
3. 复测普通聊天。
4. 复测 Dlubal status 和最小 RAG 问题。
5. 复测 web search capability 问题。

## 7. 事后复盘

- 根因：
- 临时修复：
- 长期修复：
- 是否需要新增 ADR：是/否
