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

- Agent Server 主入口迁到 LangGraph Agent Server + Deep Agents 主线，`langgraph.json` 的 `agent` 指向 `app/agent/mainline/agent.py:make_agent`。
- Agent Server 模型选择、runtime context、MCP tools、HITL policy 和 structured artifact 通过 `create_deep_agent(...)` 官方参数组装。
- Desktop renderer 迁到 assistant-ui 官方 LangChain runtime，使用 `@assistant-ui/react-langchain` 和 `useStreamRuntime` 连接本地 Agent Server。
- assistant 文本渲染迁到 Streamdown，reasoning、tool-call、todo list、interrupt resume 和 Model Selector 使用官方 assistant-ui / LangChain hooks。
- Desktop-host 成为本地 MCP server process manager，Agent Server 只消费 official HTTP `/mcp` config。
- `dlubal-rfem` 被限定为显式启用的外部 MCP provider，并新增真实 RFEM E2E 证据模板。
- Tool contracts 的 MCP manifest 和 eval schema 对齐新主线；完整 smoke 脚本改名为 `scripts/smoke-mainline-local.ps1`。

### 删除

- 删除旧治理 schema/examples，并从当前态 docs 和 smoke 中移除旧控制面初始化步骤。

### 历史记录

### 修改

### 修复

### 删除
