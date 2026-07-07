# 变更记录

本文件记录项目的所有重要变更，格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/)。

---

<!--
模板：每次 git commit 后追加

## [版本号] - YYYY-MM-DD

### 新增
-

### 修改
-

### 修复
-

### 删除
-
-->

## [未发布]

### 新增

### 修改

- Agent Server 主入口迁到 LangGraph Agent Server + Deep Agents 主线，`langgraph.json` 的 `agent` 指向 `app/agent/agent.py:make_agent`。
- Agent Server 模型选择、runtime context、MCP tools、HITL policy 和 structured artifact 通过 `create_deep_agent(...)` 官方参数组装。
- Desktop renderer 迁到 assistant-ui 官方 LangChain runtime，使用 `@assistant-ui/react-langchain` 和 `useStreamRuntime` 连接本地 Agent Server。
- assistant 文本渲染迁到 Streamdown，reasoning、tool-call、todo list、interrupt resume 和 Model Selector 使用官方 assistant-ui / LangChain hooks。
- Desktop-host 成为本地 MCP server process manager，Agent Server 通过 `apps/agent-server/.mcp.json` 和 runtime MCP middleware 连接本地 MCP endpoint。
- `dlubal-rfem` 被限定为显式启用的外部 MCP provider，并新增真实 RFEM E2E 证据模板。
- RFEM MCP server 升级到 FastMCP 3.x；完整 smoke 脚本改名为 `scripts/smoke-mainline-local.ps1`。
- 当前态 docs 补充主线实现完成度：Agent Server skills、Knowledge/RAG、真实 RFEM E2E 和 RFEM MCP `.python-version` 标记为未完成或预留，不再把方案验收项误写成已完成事实。
- Agent Server native LangChain tools 收敛到 `app/agent/params/tools/`；旧 `app/tools`、旧 `app/agent/tools.py` 和旧 `app/agent/mainline` 不再作为入口，runtime MCP tools 由 runtime middleware 通过 MCP 协议发现和执行。
- Deep Agents 磁盘 skills 入口落地到 `apps/agent-server/skills/<skill-name>/SKILL.md`，并通过官方 `CompositeBackend` / `FilesystemBackend` 挂载 `/skills/`，同时禁止 agent 写入 `/skills/**`。
- Agent Server `app/agent/params.py` 拆分为 `app/agent/params/` 参数适配包；`assembly.py` 作为唯一 `create_deep_agent` kwargs 汇总点，`coverage.py` 覆盖官方完整参数清单并记录不传参数的原因；根目录只保留官方 18 个参数目录。
- Agent Server model、tools、MCP config loader、HITL policy、schemas、subagents、backend、skills 和 filesystem permissions 迁入 `app/agent/params/*` 对应参数 owner 文件，外层 `app/agent/*.py` 旧参数模块删除。

### 删除

- 删除 `packages/tool-contracts` 和第一方 MCP server 的自研 manifest 副本，MCP 工具 schema、工具发现和调用改由 FastMCP / MCP / LangChain MCP adapter 官方机制负责。
- 删除旧治理 schema/examples，并从当前态 docs 和 smoke 中移除旧控制面初始化步骤。

### 修复

- `scripts/smoke-mainline-local.ps1` 的旧主线扫描排除 `.langgraph_api`、`.venv`、`.run`、`.uv-cache` 和 `*.egg-info` 生成目录，避免 checkpoint 或包元数据里的历史字符串误报。

### 历史记录

### 修改

### 修复

### 删除
