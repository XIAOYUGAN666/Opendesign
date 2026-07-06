# Dlubal RFEM MCP E2E 证据

日期：
执行人：
Opendesign 分支：
Agent Server URL：
assistant_id：agent
thread_id：
LangSmith project：opendesign-mainline-local
LangSmith root run id / trace URL：
RFEM version：
MCP server config：

```json
{"servers":{"dlubal-rfem-mcp_server":{"transport":"http","url":"http://127.0.0.1:<port>/mcp"}}}
```

## Tool 结果

| Tool | 输入摘要 | 结果摘要 | 是否触发审批 | LangSmith run id / trace URL | 失败原因 |
| --- | --- | --- | --- | --- | --- |
| dlubal_rfem_health_check | | | | | |
| dlubal_rfem_inspect_rfem_api | | | | | |
| dlubal_rfem_run_rfem_script | | | | | |

## 验收说明

- Agent Server 只消费官方 MCP config。
- Desktop-host 执行 install/start/stop/health。
- Side-effect tools 使用官方 HITL decision types。
- RFEM MCP server 不暴露对象 CRUD / Pydantic schema tools；对象建模通过 inspect + script 最小闭环验证。
- 未使用 RFEM workflow、RFEM skill 或 RFEM default provider path。
