# ADR 0011：使用 Qdrant 多模态知识索引

## Context

OpenDesign 的 application-global 知识库需要同时保存可审计的业务状态、不可变原件与完整 MinerU 产物，以及可重建的文本和视觉检索表示。PostgreSQL 不适合承载大体积原始文档或多种向量，Qdrant 也不能取代文档版本发布、任务恢复和删除审计所需的事务事实源。若为每个知识库创建 collection、让 Agent Server 直接访问 Qdrant，或把三个 store 伪装为一次跨系统 ACID transaction，会扩大凭据、生命周期与失败恢复边界。

## Decision

- api-server 是唯一可以调用 Qdrant 的应用 owner；未来 Agent 检索必须通过 api-server 的窄、只读 contract，Agent Server 不持有 Qdrant credential 或 client。
- 使用 application-global generation，每个物理 generation collection 承载该代可见全局 canonical 集合；不按知识库建 collection。读取和删除必须同时限制 `knowledge_base_id` tenant 与 generation，当前发布代由 PostgreSQL catalog 决定。
- 2026-11-06 amendment（用户批准的结构/视觉双通道重建）：使用北京云 `text-embedding-v4` 2048 维和 `qwen3-vl-embedding` 2560 维 Cosine named spaces，Qdrant 1.20+ server native multilingual BM25 与 exact fields；删除 FastEmbed、本机模型和旧 provider 兼容路径。模型、编码或 schema 变化创建新 generation，不能混写。
- PostgreSQL 拥有 knowledge catalog、source/canonical/global-generation、ingestion job、catalog publication 与 deletion journal；`API_SERVER_DATA_DIR/knowledge` artifact store 拥有 byte-for-byte source 和完整 MinerU ZIP、解包与派生产物。
- Qdrant point 是可重建的 derived retrieval index，不保存 source/ZIP bytes，也不是 catalog 或 publication 的事实源。collection schema 不匹配时 fail closed；provider、model、dimension 或 normalization 改变时必须明确 re-embed，不能在同一 named vector 下混写不兼容向量。
- 跨 PostgreSQL、artifact store 与 Qdrant 的 publish/delete 使用持久 checkpoint 或 journal 分步验证，不声称跨 store ACID transaction。

## Consequences

2026-09-12 model amendment（历史，已由上述 2026-11-06 amendment 取代）：用户批准将原先的 `google/gemini-embedding-2:batch` 改为普通版 `google/gemini-embedding-2`。真实 embeddings endpoint 对 batch 返回 HTTP 404，对普通版 text/image/mixed 返回 768 维。三 store、named vector、维度和 owner 不变；不增加自动 fallback，不沿用 batch 计费假设。当前尚无已发布 knowledge index；未来已有索引的模型变更仍须按上述 re-embed 规则处理。

- 不在 PostgreSQL 增加 document body、chunk body 或 vector columns。
- 不为每个 knowledge base 建立独立 collection。
- 不允许 Agent Server 直接访问 Qdrant，未来 Hybrid RAG 与 current-version filter 仍由 api-server knowledge module 拥有。
- artifact store 必须保留完整事实源，使 Qdrant point 可验证、可重建；Qdrant payload 只保留安全 projection 和相对 artifact reference。
- publication 只有在 artifact、coverage 和 Qdrant point 都验证后，才能由 PostgreSQL transaction 原子切换 global generation 与同事务 operation receipt；删除必须记录精确 target 并分别验证外部 store cleanup。

## Rejected alternatives

- PostgreSQL-only：混合事务 metadata、大对象、chunk 和多种 vector，扩大备份与查询职责。
- Qdrant-only：不能提供 catalog、version switch、job checkpoint 与 deletion journal 的权威事务边界。
- 每知识库一个 collection：把用户资源数量映射为基础设施对象数量，增加 schema drift、迁移与清理风险。
- Agent Server 直连 Qdrant：泄露 retrieval credential，并绕过 api-server 的 tenant/current-version 与删除状态规则。
- 双写后立即假定成功：跨 store partial failure 无法由单一 transaction 回滚。

## Evidence

- [全局知识库与多模态摄取 Spec](../../superpowers/specs/2026-09-09-knowledge-base-ingestion-design.md)
- [目标 api-server 架构](../target-api-server.md)
- [api-server 架构](../../../apps/backend/api-server/docs/architecture.md)

本 ADR 接受存储与所有权边界；它不证明 knowledge module、Qdrant collection、provider integration 或检索已经实现。

## Status

Accepted — 2026-09-11
