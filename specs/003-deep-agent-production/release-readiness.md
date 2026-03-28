# Release Readiness Report (2026-03-28)

## 1. 验收范围
- Feature: `003-deep-agent-production`
- 验收目标: T062 最终真实 E2E 收口判定
- 覆盖接口: `POST /api/agent/execute`, `GET /api/agent/{task_id}/status`, `POST /api/agent/{task_id}/retry`, `WS /api/agent/ws/agent/{task_id}`

## 2. 执行证据
- 任务编号: `task_65c8355b18e3`
- execute 返回: `200`
- ws 返回: `progress -> progress -> error(INTERNAL_ERROR/PROVIDER_UNAVAILABLE)`
- status 返回: `failed`
- retry 返回: `200`，`retry_count=1`，最终仍 `failed`

## 3. 验收结果
- 协议链路可用性: PASS
- 任务状态与重试机制: PASS（行为符合预期）
- 真实模型可用性: FAIL（provider 不可达）

## 4. 生产就绪判定
- **结论: NOT READY**
- 阻断级问题:
  1. 真实模型调用失败，错误码 `PROVIDER_UNAVAILABLE`。
  2. 无法满足“连续 3 天真实模型链路稳定运行”收口标准。

## 5. 上线前必须完成项
1. 校验并轮换 OpenAI 生产密钥，确认账户与模型权限可用。
2. 在生产网络环境验证到 OpenAI 的出站连通（DNS/TLS/防火墙）。
3. 设置并验证 `MODEL_PROVIDER_FALLBACKS`，确保主模型不可用时可降级。
4. 重新执行 quickstart 全链路（execute/status/retry/ws）并保留成功证据。
5. 完成 3 天稳定性观察窗口后，再次出具 Release Readiness 报告。

## 6. 建议复验命令
```powershell
cd backend
.\.venv\Scripts\python -m uvicorn main:app --app-dir . --env-file .env --host 127.0.0.1 --port 8000
```

```powershell
# execute 示例（headers 必带）
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/agent/execute" -Headers @{
  Authorization="Bearer dev-local-key"
  "X-Tenant-Id"="opendesign-prod"
  "X-Client-Id"="web-console"
  "Content-Type"="application/json"
} -Body '{"input_prompt":"生产复验任务","model_profile":"openai:gpt-5-nano-2025-08-07"}'
```
