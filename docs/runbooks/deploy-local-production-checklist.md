# Runbook: 本地生产链路发布前检查清单

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-19
Review Due: 2026-06-15
Scope: cross-cutting

## 1. 触发条件

准备执行发布前最终验证或关键版本交付。

## 2. 影响范围

覆盖前端、Agent Server、配置、模型、MCP 工具与最小运行链路。

## 3. 快速诊断

1. 确认分支状态与文档状态一致。
2. 确认关键环境变量完整。
3. 确认 Agent Server `/docs` 可访问。
4. 确认 v2 event streaming endpoints 存在。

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
python -m pytest backend\tests
langgraph validate --config langgraph.json
```

3. 启动本地服务：

```powershell
npm run agent:dev
npm run dev -- --host 127.0.0.1
```

4. 检查 Agent Server：

- `http://127.0.0.1:2024/docs` 返回 200。
- OpenAPI 包含 `/threads/{thread_id}/stream/events`。
- OpenAPI 包含 `/threads/{thread_id}/commands`。
- 启动日志包含 `langgraph_api_version=0.9.0rc1`。

5. 检查前端：

- `http://127.0.0.1:1420/` 可访问。
- 提交最小消息后，浏览器网络面板显示：
  - `POST /threads/.../commands` 200
  - `POST /threads/.../stream/events` 200

## 5. 验证恢复

- 页面可提交消息并收到回答。
- 右侧运行状态可反映 streaming/ready。
- 工具调用时右侧 timeline 可显示 tool call 状态。
- 清理 localStorage 后可重新创建 thread。
- Agent Server 重启后旧 thread 404 不阻断新会话。

## 6. 发布前 DoD 清单

- [ ] `@langchain/react` 与 `langgraph-api` 协议版本匹配。
- [ ] `FF_V2_EVENT_STREAMING=true` 已在启动脚本中启用。
- [ ] Windows 本地启动包含 `PYTHONUTF8=1`。
- [ ] 未安装 `langgraph-cli[inmem]` 导致 `langgraph-api<0.9.0`。
- [ ] `npm run build` 通过。
- [ ] `npm run test` 通过。
- [ ] `python -m pytest backend\tests` 通过。
- [ ] `langgraph validate --config langgraph.json` 通过。
- [ ] 浏览器烟测确认 v2 endpoints 返回 200。
- [ ] `docs/CHANGELOG.md` 已记录本次发布面变更。
- [ ] `docs/architecture/`、`docs/reference/`、`docs/runbooks/` 已完成最小更新清单。

## 7. 回滚步骤

当前项目明确采用 v2 event streaming。若必须回滚 stable 协议，需要同时回滚前端和后端：

1. 回滚 `@langchain/react`。
2. 回滚 `langgraph-api`。
3. 回滚 `ChatLayout.tsx` 的 `useStream` 接法。
4. 回滚启动脚本中的 v2 专用假设。
5. 重新做浏览器请求路径烟测。

不要只回滚一侧。

## 8. 事后复盘

- 本次检查遗漏项：
- 下次优化建议：
- 是否需要新增 runbook：是/否

