# Quickstart: Deep Agent 生产可测版本

## 1. 前置条件
- Python 3.11+
- Node.js 18+
- 已配置可用 API key:
  - OPENAI_API_KEY
  - ANTHROPIC_API_KEY
  - GOOGLE_API_KEY
- 本地后端目录: `backend/`
- 前端目录: `src/`

## 2. 后端启动
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:MODEL_PROVIDER_DEFAULT="openai"
$env:RUN_STATE_BACKEND="sqlite"
$env:RUN_STATE_SQLITE_PATH="./opendesign-runtime-state.sqlite"
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## 3. 前端启动
```powershell
cd ..
npm install
npm run dev
```

## 4. 冒烟验证（真实模型）
1. 调用 `POST /api/agent/execute` 创建任务。
2. 使用 `ws://localhost:8000/ws/agent/{task_id}` 订阅进度。
3. 调用 `GET /api/agent/{task_id}/status` 验证状态推进。
4. 人工触发失败并调用 `POST /api/agent/{task_id}/retry`，确认从失败步骤恢复。

## 5. 生产验证清单
- 鉴权:
  - 多租户 API key 生效（跨租户访问返回 409/403）
- 性能:
  - 短任务 p95<=8s，复杂任务 p95<=20s
  - 状态查询成功率 >=99%，响应 <=1s
- 稳定性:
  - 单任务并发重试冲突可稳定返回 409
  - 1000+ QPS 压测无状态丢失
- 可观测性:
  - trace_id/run_id/task_id 全链路可查
  - 失败分类和告警可触发

## 5.1 生产起步参数（建议）
- 鉴权隔离:
  - `AGENT_ALLOWED_TENANT=opendesign-prod`
  - `AGENT_ALLOWED_CLIENT=web-console`
  - 所有请求必须携带 `Authorization` + `X-Tenant-Id` + `X-Client-Id`
- 限流起步值:
  - `AGENT_QPS_LIMIT_TENANT=60`
  - `AGENT_QPS_LIMIT_CLIENT=20`
- 超时阈值:
  - `LLM_TIMEOUT_SECONDS=20`
  - `LLM_COMPLEX_TIMEOUT_SECONDS=45`
  - `AGENT_HTTP_TIMEOUT_SECONDS=60`
  - `AGENT_WS_HEARTBEAT_SECONDS=15`
- 默认模型一致性:
  - `DEFAULT_MODEL` 与 `MODEL_PROVIDER_DEFAULT` 必须保持一致

## 5.2 限流调参策略（建议）
- 当 CPU < 60% 且超时率 < 1% 持续 30 分钟：
  - `AGENT_QPS_LIMIT_TENANT` 每次 +10
  - `AGENT_QPS_LIMIT_CLIENT` 每次 +5
- 当超时率升高，或 429 较少但 5xx 增多：
  - 回退到上一步参数并观察 30 分钟
- 每次调参仅改一组参数，避免多变量同时变更导致无法定位问题

## 6. 压测建议
- 工具: k6 或 Locust
- 场景:
  - execute 峰值压测
  - status 高频读压测
  - retry 冲突压测
- 输出:
  - p95/p99 延迟
  - 错误率
  - 状态一致性抽样

## 7. 收口标准
- 连续 3 天真实模型链路试运行无阻断级故障。
- 验收记录需保留：输入、输出摘要、错误处理、重试轨迹、指标截图。

## 8. 2026-03-28 真实链路执行证据

### 8.1 执行环境
- Base URL: `http://127.0.0.1:8000`
- Tenant/Client: `opendesign-prod` / `web-console`
- Model Profile: `openai:gpt-5-nano-2025-08-07`

### 8.2 关键证据
- execute:
  - status: `200`
  - task_id: `task_65c8355b18e3`
- ws 事件序列（节选）:
  - `progress(seq=1, analyze_intent)`
  - `progress(seq=2, model_generate)`
  - `error(code=INTERNAL_ERROR, message=PROVIDER_UNAVAILABLE)`
- status:
  - status: `failed`
  - current_step_index: `2`
  - error: `PROVIDER_UNAVAILABLE: 所有可用模型均不可达`
- retry:
  - status: `200`
  - retry_count: `1`
  - 最终状态: `failed`（同样为 provider 不可达）

### 8.3 结论
- 接口协议链路（execute/status/retry/ws）已真实打通。
- 生产模型调用未通过，当前阻断为 provider 连通性或密钥有效性问题（需运维修复后复验）。
