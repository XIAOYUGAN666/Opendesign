# Windows 桌面智能体核心闭环

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-25

本文档描述当前 Windows 桌面智能体主线闭环。目标架构是显式治理的 Agent Harness：Desktop Host / assistant-ui 表达用户意图和展示状态，Tauri 管理本地 provider 与运行态，LangGraph Governance Graph 是顶层入口，Deep Agent 只处理复杂开放式任务。

## 分层

```txt
Desktop / assistant-ui
  -> 发送用户消息、展示能力状态、提交 HITL resume

Tauri Desktop Host
  -> Capability Registry
  -> Tool Runtime State
  -> provider runtime adapter
  -> Agent Server process env

LangGraph Agent Server
  -> Governance Graph
      -> normalize runtime context
      -> classify task
      -> detect required capabilities
      -> resolve harness policy
      -> resolve visible tools
      -> route deterministic workflow or Deep Agent
      -> middleware enforcement
      -> trace/eval

Deep Agent
  -> 复杂开放式任务执行器
```

## Source Of Truth

```txt
Capability Registry = 能力资产目录
Tool Runtime State  = provider/tool 运行态
Harness Policy      = 当前 run 行为控制
Workflow Profile    = 确定性组合 workflow
Trace Contract      = 可验证的治理行为记录
```

旧 Tool Registry 已删除，不再作为最高控制面。

## 主流程

```mermaid
sequenceDiagram
    participant User as "User"
    participant UI as "assistant-ui"
    participant Tauri as "Tauri"
    participant Agent as "LangGraph Agent Server"
    participant Graph as "Governance Graph"
    participant Provider as "Provider / MCP"

    User->>UI: 发送任务
    UI->>Agent: LangGraph stream run
    Agent->>Graph: normalize/classify/policy/visibility
    Graph->>Graph: route deterministic workflow or Deep Agent
    Graph->>Provider: governed tool call
    Provider-->>Graph: tool result
    Graph-->>UI: streamed messages / trace state
```

provider 管理流程：

```mermaid
sequenceDiagram
    participant UI as "Capability Manager"
    participant Tauri as "Tauri command"
    participant Cap as "Capability Registry"
    participant Runtime as "Tool Runtime State"
    participant Proc as "Provider Runtime"

    UI->>Tauri: install/start/stop/toggle
    Tauri->>Cap: register manifest capabilities
    Tauri->>Runtime: update provider/tool runtime
    Tauri->>Proc: launch or stop provider process
```

## 实时查询示例

“现在南京是什么天气”必须走：

```txt
taskClass=current_lookup
requiredCapability=web/search
policy=current_lookup
visibleTools=[web_search]
workflow=current_lookup
maxToolCalls=1
```

如果 web_search disabled 或 provider stopped，后端返回稳定 error class，不回退到模型知识截止日期，也不进行多次 query rewrite。

## HITL

软件写入、执行、导出等高风险操作必须在工具执行前进入 final interrupt policy。resume 前必须重新读取 runtime/policy/budget，并验证 runtime revision。前端只提交 approve/edit/reject/respond，后端最终决定是否执行。

## Persistence

在 LangGraph Agent Server 环境中，server 提供 checkpoint persistence，用于 thread、interrupt 和 resume。直接 Python invoke 的单元测试使用 `InMemorySaver`。如果未来脱离 Agent Server 自托管 runtime，必须显式配置生产 checkpointer。

## Knowledge / RAG

Knowledge/RAG 是后续独立计划。当前主线保留 `knowledge` domain 设计，但不实现 retriever、vector store、knowledge workflow 或 grounding eval。未来接入内部知识库时，必须作为能力进入同一套 Capability Registry、Tool Runtime State、Harness Policy、Workflow Profile、HITL 和 trace/eval。

## 验证入口

```powershell
cd D:\AI\Opendesign\packages\tool-contracts
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check
```
