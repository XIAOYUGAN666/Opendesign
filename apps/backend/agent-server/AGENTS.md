# Agent Server 作用域说明

适用于 apps/backend/agent-server/**。

- 本 project 拥有 LangGraph graph、run/thread/checkpoint semantics、Runtime Context、middleware、model call、runtime tool selection 和 interrupt/resume behavior。不得把状态复制到 Desktop、Tauri 或 Provider。
- 只能经官方 LangChain、LangGraph、Deep Agents 和 langchain-mcp-adapters extension point 扩展 Agent。app/agent/params/ 必须是 create_deep_agent(...) adapter，不得成为 workflow router 或 custom runtime。
- runtime MCP 仅消费已校验 .mcp.json 的 mcpServers loopback HTTP entry，且 transport 为 http/sse。拒绝 remote endpoint、stdio、process command、environment data、独立 credential field 与 tool visibility list。当前 URL validation 不拒绝 loopback URL 的 userinfo；不得新增或使用 URL-embedded credential，直到 source enforcement 存在。
- 不得 install/start/stop/supervise/health-check MCP Provider process；不得 import Provider package 或重定义其 tool schema。
- 使用本 project 自己的 Python 3.12.10 environment、pyproject.toml、uv.lock、.venv 和 .env。不得创建 shared backend 或仓库根目录 Python environment。
- Agent secret 只放在 Git 忽略的 .env；不得写入 source、tracked config、test、log、skill 或 memory resource。
- skills/ 与 memories/ 是 instruction resource，不是 Python module 或 callable tool，并保持只读 Agent mount。
- Store namespace 与 metadata 优先使用 LangGraph 官方 extension point 和职责名称；不得新增产品前缀的运行字段。旧 namespace 只能由独立的一次性迁移材料读取，正常 runtime 不兼容读取。
- Project-bound Thread metadata 由 Agent Server 的 Auth hook 强制校验：UI 只能搜索/读取/更新已绑定且仍 active/available 的 Thread，Project 与 binding version 不可重指派；migration principal 只可写绑定字段和唯一 migration Store namespace，所有 UI run 在 E2B 未接入时返回 `E2B_UNAVAILABLE`。

在本目录验证 focused contract：

~~~powershell
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
~~~

完成任何 Agent Server 改动前运行完整 suite：

~~~powershell
uv run python -m pytest -q
~~~
