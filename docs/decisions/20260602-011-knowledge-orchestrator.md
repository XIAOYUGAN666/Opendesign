# ADR-011: Knowledge Orchestrator

Owner: OpenDesign Team
Status: Superseded by ADR-022
Last Updated: 2026-06-14
Review Due: 2026-06-30
Scope: backend

Current note: ADR-022 is the current Deep Agents clean core runtime decision. This ADR is retained as historical context.

## 背景

当前 Dlubal RAG 是产品知识能力的第一条验证路径，但未来 OpenDesign 不会只有
Dlubal/RFEM 知识库。成熟产品需要同时接入公司规范、操作手册、领域知识文件、项目历史、
本地向量库和 Neo4j 知识图谱。Agent 既要能回答用户问题，也要能在执行 RFEM/RSTAB 等任务前
主动查询相关知识，形成可引用、可验证的执行指导。

如果继续为每个知识库增加一条专属 graph 分支，主图会随知识源数量增长而膨胀。如果反过来把
所有知识库都作为普通工具交给模型自选，又难以保证必须检索、证据引用、no-answer 策略和
任务执行前的知识约束。

## 决策

引入三层知识架构：

1. **知识源层**
   - [backend/app/knowledge/runtime.py](../../backend/app/knowledge/runtime.py)
     定义 `KnowledgeSourceDescriptor` 与 `KnowledgeSourceRegistry`。
   - 每个知识源声明 `id`、`description`、`domain_terms`、`retrieval_type`、
     `requires_flag`、`answer_policy` 和底层检索工具。
   - Dlubal/RFEM Chroma 检索是第一个 `KnowledgeSource`，id 为 `dlubal_rfem`。

2. **知识编排层**
   - [backend/app/agent/rag/knowledge.py](../../backend/app/agent/rag/knowledge.py)
     负责 source selection、检索请求、结果解析、证据聚合、query rewrite、answer/no-answer。
   - 编排层只写入通用 `knowledge_*` state；Dlubal 不再拥有专属 graph state。

3. **任务执行层**
   - 主 Agent、`todo_write`、`task` 和 RFEM MCP 执行基于知识编排结果继续工作。
   - Dlubal 工具不进入普通 agent 默认工具池，避免绕过 evidence policy。
   - 未来公司知识库、操作库和 Neo4j 图谱应作为新的 `KnowledgeSource` 注册，而不是新增主图专属分支。

## 取舍

优点：

- 保持显式 LangGraph `StateGraph`，继续拥有分支、重试、证据策略和 HITL 边界控制。
- 避免“每个知识库一条分支”的主图膨胀。
- 避免“所有知识库只是普通工具”的漏查、错查和无引用回答风险。
- 为后续 Neo4j graph source、混合检索和多知识源聚合留出统一接口。

代价：

- 第一版的 source selection 仍基于 `domain_terms` 和 capability flag，不是 LLM classifier。
- 多 source 检索已具备基础结构，但当前实际注册 source 仍只有 `dlubal_rfem`。

## 后果

- 新知识库接入时优先实现 `KnowledgeSourceDescriptor`，而不是修改主 graph 分支。
- UI、测试和后续任务链路只读取 `knowledge_*` 字段；需要区分来源时使用
  `knowledge_selected_source_ids` 与每条 hit 的 `source_id`。
- 后续建模类任务可以先经过 `Knowledge Orchestrator` 形成执行 brief，再进入 planning 和 MCP
  操作。

## 回滚

1. 将 [backend/app/agent/graph.py](../../backend/app/agent/graph.py) 恢复为 Dlubal 专属分支。
2. 删除 [backend/app/agent/rag/knowledge.py](../../backend/app/agent/rag/knowledge.py) 和
   [backend/app/knowledge/runtime.py](../../backend/app/knowledge/runtime.py)。
3. 从 [backend/app/agent/state.py](../../backend/app/agent/state.py) 移除 `knowledge_*` 字段。
4. 将 Dlubal Chroma tool 重新接回临时专属分支；不恢复旧兼容 state，除非产品契约重新要求。
