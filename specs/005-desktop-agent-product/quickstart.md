# Quickstart: 桌面智能体产品化重构（MVP 先行）

## 1. 前置条件
- Python 3.11+
- Node.js 18+
- 可用的 MCP 工具服务
- 后端目录: backend
- 前端目录: src

## 2. 启动后端
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:RUN_STATE_BACKEND="sqlite"
$env:RUN_STATE_SQLITE_PATH="./opendesign-runtime-state.sqlite"
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## 3. 启动前端
```powershell
cd ..
npm install
npm run dev
```

## 4. MVP 最小闭环验收步骤
1. 在用户端创建会话并发送问题。
2. 观察 WebSocket 事件：task.started -> step.progress -> tool_call.* -> final.answer。
3. 在最终答案中确认来源引用可展开且可追溯。

## 5. 稳定性验收步骤
1. 主动断开网络并在 30 秒内恢复。
2. 验证系统按 last_event_seq 补发缺失事件。
3. 触发工具失败并执行重试，确认仅重跑失败步骤。

## 6. 管理端验收步骤
1. 管理员进入独立入口，查看模型配置列表。
2. 发布新提示词版本并执行回滚。
3. 在审计页验证发布与回滚记录完整。

## 7. 阶段性验收门槛
- Phase 1 门槛: MVP 闭环可跑通，来源追溯完整。
- Phase 2 门槛: 编辑重算、重试、恢复可稳定通过 E2E。
- Phase 3 门槛: 管理端治理功能与权限隔离通过回归。
- Phase 4 门槛: Tauri 打包与升级回滚流程通过演练。

## 8. 真实链路收口要求
- Mock 可用于开发联调，但最终必须使用真实工具链路进行 E2E。
- 每次阶段收口要保留证据：输入、事件序列、输出摘要、错误处理与重试轨迹。

## 9. Docs 治理执行摘要（T007）
- 每次任务收口前先读取 `docs/DOCS_GOVERNANCE.md`，确认本次改动是否触发文档更新条件。
- 涉及 API、错误码、状态机、治理策略或运维流程变更时，必须同步更新对应 docs。
- 每次任务完成必须在 `docs/CHANGELOG.md` 追加记录，保证文档轨迹与代码演进一致。
- 建议在任务验证阶段同时产出文档证据（测试结论、回滚策略、运行截图或日志摘要）。
