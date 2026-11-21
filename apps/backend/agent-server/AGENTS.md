# Agent Server 作用域说明

适用于 apps/backend/agent-server/**。

- 本 workspace 拥有 LangGraph graph、run/thread/checkpoint semantics、Runtime Context、middleware、model call、runtime tool selection 和 interrupt/resume behavior。不得把状态复制到 Desktop、Tauri 或 Provider。
- 只能经官方 LangChain、LangGraph、Deep Agents 和 langchain.mcp.MCPAdapter extension point 扩展 Agent。app/agent/params/ 必须是 create_deep_agent(...) adapter，不得成为 workflow router 或 custom runtime。
- 拥有官方插件市场、签名缓存、管理操作、启用和审批偏好，以及每个 Thread 的 MCP 会话。只按已安装官方包声明加载本地 stdio 和远程 HTTPS Server。设置入口只运行签名包声明的程序；不得 import Connector 实现或重新定义其工具 Schema。
- 使用本 workspace 自己的 Python 3.12.10 environment、pyproject.toml、uv.lock、.venv 和 .env。不得创建 shared backend 或仓库根目录 Python environment。
- Agent secret 只放在 Git 忽略的 .env；不得写入 source、tracked config、test、log、skill 或 memory resource。
- skills/ 与 memories/ 是 instruction resource，不是 Python module 或 callable tool，并保持只读 Agent mount。
- Store namespace 与 metadata 优先使用 LangGraph 官方 extension point 和职责名称；不得新增产品前缀的运行字段。旧 namespace 只能由独立的一次性迁移材料读取，正常 runtime 不兼容读取。
- Workspace-bound Thread metadata 由 Agent Server 的 Auth hook 强制校验：UI 只能创建、搜索、读取和更新已绑定且仍 active/available 的 Thread，Workspace 与 binding version 不可重指派；只有访问 Workspace 目录的文件/命令工具才需要 E2B，本地只读挂载与纯回答不启动 E2B，且不得回退到 host 执行。

知识检索重构时，知识子智能体的专用检索实现使用官方 SDK 只读查询 Qdrant。它按 Business API 的已发布范围查询和核验证据；写入、撤回、发布和原件事实源仍由 Business API 管理。

在本目录验证 focused contract：

~~~powershell
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
~~~

完成任何 Agent Server 改动前运行完整 suite：

~~~powershell
uv run python -m pytest -q
~~~
