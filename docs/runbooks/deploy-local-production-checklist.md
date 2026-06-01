# Runbook: 本地生产链路发布前检查清单

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-01
Review Due: 2026-06-15
Scope: cross-cutting

## 1. 触发条件

准备执行发布前最终验证或关键版本交付。

## 2. 影响范围

覆盖前端、Agent Server、auxiliary API、配置、模型、Tool Registry、Dlubal RAG、RFEM MCP 与桌面壳层。

## 3. 快速诊断

1. 确认分支状态与文档状态一致。
2. 确认关键环境变量完整。
3. 确认 Agent Server `/docs` 可访问。
4. 确认 v2 event streaming endpoints 存在。
5. 确认 auxiliary API endpoints 存在。

## 4. 处置步骤

1. 安装依赖：

```powershell
npm install
npm run agent:deps
```

2. 执行静态与测试门禁：

```powershell
npm run build
npm run test
backend\.venv\Scripts\python.exe -m pytest backend -q
langgraph validate --config langgraph.json
```

3. 启动本地服务：

```powershell
npm run agent:dev
npm run dev
```

4. 检查 Agent Server：

- `http://127.0.0.1:2024/docs` 返回 200。
- OpenAPI 包含 `/threads/{thread_id}/stream/events`。
- OpenAPI 包含 `/threads/{thread_id}/commands`。
- OpenAPI 包含 `/api/admin/knowledge/status`。
- OpenAPI 包含 `/api/threads/{thread_id}/capabilities`。

5. 检查前端：

- `http://127.0.0.1:1420/` 可访问。
- 提交最小消息后，浏览器网络面板显示：
  - `POST /threads/.../commands` 200
  - `POST /threads/.../stream/events` 200
- 右侧 Run Inspector 可显示 ready/streaming 与 tool timeline。
- 点击“停止生成”不会只断开客户端流，而是调用 run cancel。

6. 检查管理端：

- 设置 `localStorage.app_role = "admin"` 后访问 `/admin`。
- `/admin/knowledge` 能加载知识状态。
- `/admin/mcp` 能加载 RFEM 配置与工具策略。
- 未设置 admin role 时访问 `/admin*` 显示无权访问。

## 5. 功能验收清单

- [ ] 普通聊天可回答。
- [ ] 历史 thread 可刷新和切换。
- [ ] stale thread 404 后可自动恢复。
- [ ] `web_search_enabled=false` 时不暴露 web search。
- [ ] `web_search_enabled=true` 且有搜索/最新/来源 intent 时可暴露 web search。
- [ ] Dlubal 知识库状态不是 `ready` 时，前端不允许启用 Dlubal 开关。
- [ ] Dlubal ready 时，RFEM/RSTAB/Dlubal 问题进入 RAG 分支并输出引用。
- [ ] RFEM read 工具不触发审批。
- [ ] RFEM high 工具触发 interrupt，前端可 approve/reject。
- [ ] `/api/threads/{thread_id}/capabilities` 能保存并恢复能力开关。

## 6. 发布前 DoD 清单

- [ ] `@langchain/react` 与 `langgraph-api` 协议版本匹配。
- [ ] `FF_V2_EVENT_STREAMING=true` 已在启动脚本中启用。
- [ ] Windows 本地启动包含 `PYTHONUTF8=1`。
- [ ] 未安装 `langgraph-cli[inmem]`。
- [ ] `npm run agent:check` 通过。
- [ ] `npm run build` 通过。
- [ ] `npm run test` 通过。
- [ ] `backend\.venv\Scripts\python.exe -m pytest backend -q` 通过。
- [ ] `langgraph validate --config langgraph.json` 通过。
- [ ] 浏览器烟测确认 v2 endpoints 返回 200。
- [ ] Admin workbench 烟测通过。
- [ ] `docs/CHANGELOG.md` 已记录本次发布面变更。
- [ ] `docs/architecture/`、`docs/reference/`、`docs/runbooks/` 已完成最小更新清单。

## 7. 回滚步骤

若必须回滚，需要按影响范围成组回滚：

1. v2 streaming：同时回滚前端 `@langchain/react` 接入和后端 `langgraph-api`。
2. Tool Registry：同时回滚 `tool_registry.py`、`capabilities.py` 和前端 capability 输入。
3. Dlubal RAG：保留普通 agent/tool loop 可用，并关闭 Dlubal capability。
4. RFEM HITL：禁止高风险 RFEM 工具直接暴露，必要时临时关闭 `rfem_mcp_enabled`。

## 8. 事后复盘

- 本次检查遗漏项：
- 下次优化建议：
- 是否需要新增 runbook：是/否
