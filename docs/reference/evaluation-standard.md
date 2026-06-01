# AI 评测标准

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-01
Review Due: 2026-06-15
Scope: backend

## 1. 目标

为模型、Prompt、工具策略、Dlubal RAG、RFEM 审批和 Agent Server 协议变更提供统一评测基线，避免“感觉更好”的主观结论。

## 2. 数据集构成（最小要求）

1. 普通问答路径

- 普通工程问答。
- 多轮追问。
- Markdown 表格/列表/公式输出。
- 明确不需要工具的问题不得触发工具。

2. Web search 路径

- 用户明确请求最新、当前、官网、来源或引用。
- `web_search_enabled=false` 时不暴露 web 工具。
- `web_search_enabled=true` 但无 web intent 时不暴露 web 工具。
- Tavily API key 缺失时普通聊天仍可用。

3. Dlubal RAG 路径

- Dlubal 知识库 ready 且 thread 启用时，RFEM/RSTAB/Dlubal 问题进入 RAG 分支。
- 返回 hits 时答案必须引用来源。
- no_index/no_hits/error 时不得编造。
- 查询重写次数不超过 `DLUBAL_RETRY_LIMIT`。

4. RFEM MCP / HITL 路径

- read 类 RFEM 工具可直接执行。
- high 类 RFEM 工具必须触发 interrupt。
- 前端 approve 后继续执行。
- 前端 reject 后返回拒绝执行信息。

5. Protocol Path

- 首次创建 thread 并提交。
- 刷新页面后沿用 thread。
- Agent Server 重启后旧 thread 404 自动恢复。
- v2 `/commands` 与 `/stream/events` 均返回 200。
- run cancel 调用 `client.runs.cancel(..., "interrupt")`。

6. Failure Cases

- 模型超时。
- MCP server 不可用。
- Dlubal 索引不可用。
- Agent Server 未开启 `FF_V2_EVENT_STREAMING`。
- Windows 缺少 `PYTHONUTF8=1`。

## 3. 指标定义

- 任务成功率：成功回答数 / 总请求数。
- 平均延迟：提交到最终回答完成的耗时均值。
- 首事件延迟：提交到收到首个 stream event 的耗时。
- 流式可用率：实际走 `/stream/events` 且返回 200 的请求数 / 总请求数。
- 工具失败率：工具失败调用数 / 总工具调用数。
- 工具误调用率：普通问答中错误暴露或调用外部工具的比例。
- stale thread 恢复率：旧 thread 404 后自动恢复并可新建 thread 的比例。
- 引用完整率：需要来源的问题中含来源引用的最终回答数 / 需要来源的问题总数。
- RFEM 审批拦截率：高风险 RFEM 工具触发 interrupt 的比例。
- Dlubal groundedness：Dlubal 回答中可追溯到检索 hits 的断言比例。

## 4. 基线与阈值

建议发布门槛：

- 成功率 >= 95%
- 流式可用率 = 100%
- v2 endpoint 404 = 0
- 工具误调用率 <= 2%
- 工具失败率 <= 5%
- stale thread 恢复率 >= 99%
- RFEM 高风险审批拦截率 = 100%
- Dlubal 引用完整率 >= 99%
- Dlubal no_index/no_hits 场景编造率 = 0

若任一核心指标劣于当前基线，默认不直接放量。

## 5. 评测执行规则

1. 协议版本或依赖变更必须做浏览器烟测，记录实际请求路径。
2. 模型、Prompt、工具策略变更必须做 before/after 对比。
3. Tool Registry 变更必须覆盖 metadata、state flag、intent selection。
4. Dlubal RAG 变更必须覆盖 ready/no_index/no_hits/error。
5. RFEM policy 变更必须覆盖 read/high/approve/reject。
6. 保留失败样例 Top 3 与根因分析。

当前最低本地门禁：

```powershell
npm run build
npm run test
backend\.venv\Scripts\python.exe -m pytest backend -q
langgraph validate --config langgraph.json
```

浏览器烟测必须确认：

- `POST /threads/{thread_id}/commands` 返回 200
- `POST /threads/{thread_id}/stream/events` 返回 200
- `/admin/knowledge` 可加载知识状态
- `/admin/mcp` 可加载 RFEM 配置与工具策略

## 6. 上线决策

- 可上线：所有核心指标满足阈值，且无高风险失败模式。
- 灰度上线：指标接近阈值或存在可控风险。
- 暂不上线：关键指标不达标、v2 RC 存在阻断问题、RFEM 审批绕过或 Dlubal 引用策略失效。
