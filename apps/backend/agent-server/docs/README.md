最后核实：2026-08-28

# Agent Server

## 职责

apps/backend/agent-server 是 LangGraph application boundary。它导出一个已编译 Deep Agent，拥有 graph execution 与 Agent state semantics，从已校验 Runtime Context 选择 model/tool，在 run time 发现 MCP tool，并应用 interrupt/resume approval policy。

它不安装、启动、停止或监督 MCP Provider process。这些 lifecycle 职责归 Desktop Host；本 service 只消费已校验的本地 MCP connection config 与 MCP protocol。

## 运行

在仓库根目录进入本 project，并使用自己的 uv environment。仓库政策是 Python 3.12.10。

~~~powershell
cd apps/backend/agent-server
uv sync
Copy-Item .env.example .env
uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024
~~~

在 import graph 前，于 Git 忽略的 .env 设置 OPENAI_API_KEY 与 DEEPSEEK_API_KEY。Desktop 的 Tauri Host 在正常开发启动流程中负责按 lifecycle contract 查询、启动并等待本 server；单独运行 Agent Server 时仍可使用上面的命令。

## 配置

| 来源 | 当前 contract |
| --- | --- |
| langgraph.json | 仅注册 agent，由 ./app/agent/agent.py:agent 导出，并加载 .env。 |
| .env.example | 记录不含 credential 的 model、Neo4j 与 LangSmith environment variable。TAVILY_API_KEY 在 runtime 可选；没有它不注册 native web_search tool。 |
| .mcp.example.json | 展示独立诊断可接受的 mcpServers 形状；正常 .mcp.json write path 归 Tauri。 |
| app/agent/params/coverage.py | 记录哪些官方 create_deep_agent(...) parameter 处于 active、default 或 runtime-owned 状态。 |

runtime MCP 仅接受 loopback HTTP URL 及 http/sse transport；拒绝 remote URL、stdio、独立 credential field、command、environment data 与 tool visibility field。当前 URL validation 只检查 scheme/hostname，尚未拒绝 otherwise-loopback URL 内嵌 userinfo；不得把 credential 放入 URL，并将此视为当前 validation limitation。

## 验证

~~~powershell
uv run python -m pytest -q
~~~

suite 覆盖 graph export、parameter boundary、Runtime Context、model/native-tool selection、runtime MCP discovery、approval/HITL、knowledge-graph subagent contract 与失败路径。标为 live_knowledge_graph 的 test 需要本地 Neo4j 与真实 provider credential；环境不可用时会 skipped。

## 当前资源

- skills/rfem-timber-engineering/SKILL.md 是唯一内置 domain skill，提供 RFEM timber-engineering instruction；不是 callable tool 或 workflow engine。
- memories/AGENTS.md 是当前手工维护的 memory resource，以只读方式挂载在 /memories/AGENTS.md。

## 延伸阅读

- [Agent Server 架构](architecture.md)
- [params 维护 contract](../app/agent/params/README.md)
- [系统架构](../../../../docs/architecture/overview.md)
- [开发环境](../../../../docs/development/setup.md)
- [测试](../../../../docs/development/testing.md)
