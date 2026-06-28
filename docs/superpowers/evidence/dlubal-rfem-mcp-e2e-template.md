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
| dlubal_rfem_start_rfem | | | | | |
| dlubal_rfem_health_check | | | | | |
| dlubal_rfem_get_active_model_info | | | | | |
| dlubal_rfem_run_calculation | | | | | |
| dlubal_rfem_run_rfem_script | | | | | |
| dlubal_rfem_close_all_models | | | | | |
| dlubal_rfem_create_model | | | | | |
| dlubal_rfem_get_object_list | | | | | |
| dlubal_rfem_get_object_id_list | | | | | |
| dlubal_rfem_get_object | | | | | |
| dlubal_rfem_update_object_list | | | | | |
| dlubal_rfem_update_object | | | | | |
| dlubal_rfem_delete_object_list | | | | | |
| dlubal_rfem_delete_object | | | | | |
| dlubal_rfem_create_object_list | | | | | |
| dlubal_rfem_create_object | | | | | |
| dlubal_rfem_list_dlubal_api_files | | | | | |
| dlubal_rfem_get_pydantic_schema | | | | | |

## 验收说明

- Agent Server 只消费官方 MCP config。
- Desktop-host 执行 install/start/stop/health。
- Side-effect tools 使用官方 HITL decision types。
- 未使用 RFEM workflow、RFEM skill 或 RFEM default provider path。
