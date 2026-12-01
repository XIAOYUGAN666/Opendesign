# ADR 0011：使用 Qdrant 多模态知识索引

## Context

OpenDesign 的 application-global 知识库需要同时保存可审计的业务状态、不可变原件与完整 MinerU 产物，以及可重建的文本和视觉检索表示。PostgreSQL 不适合承载大体积原始文档或多种向量，Qdrant 也不能取代文档版本发布、任务恢复和删除审计所需的事务事实源。若为每个知识库创建 collection、让 Agent Server 直接访问 Qdrant，或把三个 store 伪装为一次跨系统 ACID transaction，会扩大凭据、生命周期与失败恢复边界。

## Decision

- 2026-11-22 修订：Business API 拥有 Qdrant 写入、删除与 PostgreSQL 发布。Agent Server 内知识子智能体的检索实现按发布快照直连官方 SDK 读端，供原生知识委派和内部搜索诊断复用。证据原件和发布状态由 Business API 提供。检索读端切换后退役 Business API 旧搜索入口。
- 兼容索引配置共享 Qdrant collection。PostgreSQL catalog 决定当前可见处理结果与产物版本，检索和词频统计同时限定知识库、配置和发布范围。文档退役按精确范围清理检索点，历史引用的原件与定位由资产和修订契约保留。
- 2026-11-22 索引修订：原始切块的正文全文和稠密向量写入同一个点，缺可选向量输入时正文照常索引。图表以文字找到候选后定位回读原件。编译产物各按自己的记录类型索引。使用 Qdrant 1.20 的原生多语种 BM25 与精确字段过滤。
- PostgreSQL 拥有 knowledge catalog、source/canonical/global-generation、ingestion job、catalog publication 与 deletion journal；`API_SERVER_DATA_DIR/knowledge` artifact store 拥有 byte-for-byte source 和完整 MinerU ZIP、解包与派生产物。
- Qdrant point 是可重建的 derived retrieval index，不保存 source/ZIP bytes，也不是 catalog 或 publication 的事实源。collection schema 不匹配时 fail closed；provider、model、dimension 或 normalization 改变时必须明确 re-embed，不能在同一 named vector 下混写不兼容向量。
- 跨 PostgreSQL、artifact store 与 Qdrant 的 publish/delete 使用持久 checkpoint 或 journal 分步验证，不声称跨 store ACID transaction。

## Consequences

2026-11-06 多模态索引决策（历史）：采用同一共享集合下的文本与视觉命名向量，并以不同 generation 维护编码与 schema 变更。本次重构的检索投影遵循上述 2026-11-22 修订，实际运行接线以当前架构为准。

2026-09-12 model amendment（历史，已由上述 2026-11-06 amendment 取代）：用户批准将原先的 `google/gemini-embedding-2:batch` 改为普通版 `google/gemini-embedding-2`。真实 embeddings endpoint 对 batch 返回 HTTP 404，对普通版 text/image/mixed 返回 768 维。三 store、named vector、维度和 owner 不变；不增加自动 fallback，不沿用 batch 计费假设。当前尚无已发布 knowledge index；未来已有索引的模型变更仍须按上述 re-embed 规则处理。

- 不在 PostgreSQL 增加 document body、chunk body 或 vector columns。
- 不为每个 knowledge base 建立独立 collection。
- Agent Server 将权威发布快照应用于检索各路过滤与 BM25 统计范围，回读和交付时校验证据版本。Desktop 使用内部搜索与诊断入口。
- artifact store 必须保留完整事实源，使 Qdrant point 可验证、可重建；Qdrant payload 只保留安全 projection 和相对 artifact reference。
- publication 只有在 artifact、coverage 和 Qdrant point 都验证后，才能由 PostgreSQL transaction 原子切换 global generation 与同事务 operation receipt；删除必须记录精确 target 并分别验证外部 store cleanup。

## Rejected alternatives

- PostgreSQL-only：混合事务 metadata、大对象、chunk 和多种 vector，扩大备份与查询职责。
- Qdrant-only：不能提供 catalog、version switch、job checkpoint 与 deletion journal 的权威事务边界。
- 每知识库一个 collection：把用户资源数量映射为基础设施对象数量，增加 schema drift、迁移与清理风险。
- 双写后立即假定成功：跨 store partial failure 无法由单一 transaction 回滚。

## Evidence

- [全局知识库与多模态摄取 Spec](https://github.com/XIAOYUGAN666/Opendesign/blob/0e52981b257d09407c97ff9e038227abf64cf095/docs/superpowers/specs/2026-09-09-knowledge-base-ingestion-design.md)
- [目标 api-server 架构](../target-api-server.md)
- [api-server 架构](../../../apps/backend/docs/api.md)

本 ADR 接受存储与所有权边界；它不证明 knowledge module、Qdrant collection、provider integration 或检索已经实现。

## Status

Accepted — 2026-09-11
