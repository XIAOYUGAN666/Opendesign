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

| Step / Tool | Status (`Not run` / `Passed` / `Failed` / `Blocked`) | 输入摘要 | 结果摘要 | 是否触发审批 | LangSmith run id / trace URL | 失败原因 / 证据 |
| --- | --- | --- | --- | --- | --- | --- |
| Provider starts while RFEM is stopped; `health_check` / `inspect_rfem_api` callable | Not run | | | | | |
| RFEM configured and running; health reports `connected` | Not run | | | | | |
| `inspect_rfem_api` reflects installed field / enum / method | Not run | | | | | |
| `run_rfem_script` read-only worker result includes orientation + structured content | Not run | | | | | |
| Worker exits and RFEM connection closes after a completed script | Not run | | | | | |
| Provider stop or unexpected exit leaves no descendant process | Blocked | | | | | Requires a working Windows process-tree integration environment |
| Destructive `run_rfem_script` HITL approve/reject uses official interrupt/resume | Not run | | | | | |

## 验收说明

- Agent Server 只消费官方 MCP config；不要记录或传入 Desktop token/process metadata。
- Desktop-host 执行 install/start/stop/readiness；health 是 provider 诊断，不等同 readiness。
- Side-effect tools 使用官方 HITL decision types。
- RFEM MCP server 不暴露对象 CRUD / Pydantic schema tools；对象建模通过 inspect + script 最小闭环验证。
- 每项附命令、截图或 PID/process observation；无实际证据时必须保持 `Not run` 或 `Blocked`。
