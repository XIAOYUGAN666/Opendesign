# api-server 架构

状态：Phase 1–3 Project/Workspace business vertical slice 的实现约束。当前实现状态以仓库根目录的 `docs/status.md`、代码、configuration 和新近测试为准。

## 职责和边界

api-server 是独立的本地 FastAPI business API。它拥有 Project catalog、受限的 managed/linked WorkspaceBinding、短期单次消费的 WorkspaceFolderIntent，以及 Agent 专用的 runtime-binding validation。Phase 3 进一步由它拥有 immutable WorkspaceSnapshot、每 Project 单写 WorkspaceRunLease、staged WorkspaceChangeSet、durable apply journal、冲突导出/放弃和本机恢复写回。它使用 PostgreSQL 保存业务状态；canonical local root 只存在于私有列和受限 service。

Knowledge 边界位于同一 deployable unit 的 `modules/knowledge`，与 `modules/projects` 并列。当前 runtime 已实现 compatibility-qualified provider policy、typed server-only settings、test-replaceable integration bundle、安全 capability health、Alembic `0005` 的 catalog/version/ingestion/deletion schema、公开 catalog/URL route，以及固定 `API_SERVER_DATA_DIR/knowledge` 下的流式 immutable artifact store、bounded ZIP extraction、Tauri-only 本机文件 intake 和公开 HTTPS URL intake。URL intake 的 CORS contract 显式允许必需的 `Idempotency-Key`；MinerU loader 同时接受 legacy flat content list 与官方 page-grouped structured content list，并在进入统一 normalization contract 前完成有界展平与结构校验。PostgreSQL 拥有 catalog、document/version、job、current-version switch 与 deletion journal；artifact store 拥有不可变 source/manifest 的写入和完整 MinerU 产物的安全保存边界；Qdrant 单一 `knowledge` collection 只保存可重建的三 named-vector retrieval index。api-server 是唯一 Qdrant application owner，未来 Agent retrieval 也必须通过 api-server，而不是由 Agent Server 直连。

Project service 是所有 Project、binding、intent 与 Workspace sync 业务不变量和 transaction 的 owner。route 只处理 HTTP 输入/输出，CRUD 不承担跨步骤业务规则。公开 HTTP schema 只返回安全 display data；Tauri 通过 internal API 发送原生 picker 所选的 raw path，且 raw path 不回到 WebView。Agent internal API 将有界 metadata collection 与逐项 raw bytes route 分离，每个接收端重新核对 path、length 和 SHA-256。

Tauri 拥有 api-server lifecycle、loopback readiness、native folder picker、private data-dir provisioning 和 Rust-private internal principal。Agent Server 不 import 本项目、不访问 Project database 或 Workspace path；它只通过受限 agent principal 使用 typed HTTP contract。Frontend 只通过受限 public principal 调用 public Project API，不接收 snapshot/storage/lease/journal data。

## 分层

依赖方向为：

```text
interfaces -> modules -> infrastructure
```

- `interfaces` 组合 FastAPI application、lifespan、middleware 与 route aggregator，不承载业务规则。
- `modules/projects` 拥有 Project aggregate 的 schemas、models、CRUD、service、public routes 与 internal routes；`workspace/` 负责 policy、immutable capture、private blob store、ChangeSet validation 和 journaled local apply。internal routes 仅服务 Tauri folder intent 与 Agent runtime binding/sync。
- `modules/knowledge` 拥有 global knowledge catalog、ingestion checkpoint、artifact、provider integration、coverage、publication 与 deletion rule；其 route 仍保持薄，模块不得迁入 Agent Server、Tauri 或独立 Python server。当前 [qualified provider policy](../src/modules/knowledge/provider_policy.py)、catalog/local-source service、[compatibility probes](../tests/compatibility/knowledge/README.md)、默认 worker composition、deletion coordinator 与独立 dependency lock分别提供配置、source acceptance、provider contract、可恢复 publication 和 verified deletion 证据。
- `infrastructure` 提供 settings、principal authentication、logging、SQLAlchemy session、migration health 与 database integration；它不依赖具体 Project rule。

## Phase 1–3 边界

当前实现覆盖 managed/linked create、catalog/detail、rename/sort/archive、folder intent、atomic relink、Agent runtime binding validation，以及 bounded snapshot/lease/ChangeSet/apply/recovery contract。`workspace_revision` 从 1 开始，仅在非空 ChangeSet 成功提交时于同一 transaction 递增一次；相同 Project 只允许一个 non-terminal lease。snapshot 捕获使用两遍枚举/内容校验，任何观察到的变更都 fail closed；本机 apply 前重新验证完整 staged result，冲突零覆盖并保留七天供 export/abandon。journal 只承诺 ChangeSet-level 可恢复提交，不声称多文件原子性。

api-server 不创建、连接或清理 E2B，不拥有 Agent generation mapping、model/tool execution 或 UI recovery presentation。user/account/RBAC、admin、cache、rate limit、task worker、permission profile 和 Approval Card 仍未实现；online generation 与 MCP/RFEM execution 也不属于本 unit。

Knowledge catalog 已实现 public principal 保护的 policy、base create/list/detail/patch/delete、document read/delete、version read、URL intake 与 ingestion confirm routes。Tauri internal principal 可按原选择顺序提交最多 20 个本机路径；api-server 在响应前逐文件完成 regular-file/格式/签名/容量校验、流式复制与 hash、fsync/atomic artifact 发布和 PostgreSQL job/version transaction。幂等重试只读既有 job，不再打开原路径或下载 URL；同 base 的相同 identity/bytes 或已发布跨名称相同 bytes 返回 `duplicate_content`，跨 base 仍拥有独立 lifecycle。PDF 使用 pypdf 保页复制，以实测 200 页 ceiling、180 MiB target 和最多两页 overlap 生成 deterministic segment；`source-segments.json` 明确记录唯一 core owner 与 original/local page map。超过 5 段的 job 在任何 provider call 前持久进入 `awaiting_confirmation`，空 command 确认只推进同一 job；超限 Office/image 不做二进制切分或重编码。raw path 不进入 safe DTO/OpenAPI，24 小时以上且无 PostgreSQL job owner 的 UUID staging root 只会原子移入 quarantine。

公开 URL 只接受绝对 HTTPS，拒绝 userinfo、fragment、IP literal、非 443 端口及任一非公网 DNS answer。Direct file 每跳重新解析并只连接该跳已批准地址，禁用环境代理和自动解压/跳转，按 byte ceiling 流式进入 ArtifactStore 后复用本机文件签名、hash 与 PDF pipeline。query 只进入活动 job 的私有完整 URL 和 canonical hash；公开 DTO、display URL 与 manifest 均不回显。HTML 只记录待交给固定 MinerU crawler 的 `web_page` intent，不下载或代理正文；后续抓取发生在外部 provider，api-server 无法固定其 DNS 或 redirect，不能宣称与 direct file 相同的 SSRF 保证。

`MinerUClient` 使用官方 SDK 提交本机 segment，并用公开 v4 HTTP contract 保留 batch/data 或 task/data tagged identity。`MinerUParseStage` 在 PostgreSQL 中依次持久化 `mineru_submitted`、无内容的 `mineru_processing` 进度与 `artifacts_saved` checkpoint；确认前拒绝调用 provider，有有效完成 checkpoint 时验证 manifest 后不重提。本机 HTML 使用 SDK `html` 模型并记录官方 `MinerU-HTML` 身份，其他本机格式使用推荐 `vlm`；版本记录 `api-v4` contract，不再保留虚假 `pending` 元数据。每段 raw ZIP 和安全解包后的所有成员（包括未知文件）均进入 immutable artifact tree，content-list asset reference 也须存在且非空。provider 原始错误/URL 不进入公开错误；auth、rate limit、unavailable、parse/output failure 只在边界映射一次。默认 lifespan worker 已驱动各 stage，`/ok.capabilities` 只报告 configuration/composition readiness，而不声称具体 job 成功；Tauri 的 `pick_knowledge_files` 已接入同一 internal intake，真实 Windows picker 的取消、选择与发布已通过独立 smoke。依据 [ADR 0011](../../../../docs/architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md)，不得在 PostgreSQL 存储 document body/vector，不得按知识库创建 collection，也不得把 Qdrant schema、credential 或 unfiltered query/delete 暴露给其他 runtime。

Normalizer 按 `content_list_v2 → content_list → middle → derived` 选择每段权威 raw boundary；低优先级表示只补充 bbox/page size 等缺失结构，不改写所选 `raw_block` 或 canonical hash。segment-local page 经显式 map 回原始页，只有 core owner 生成 canonical block，overlap observation 进入 coverage warning。嵌套 caption/footnote 形成稳定 parent-linked child block；未知类型保留 raw object，可提取文本/asset，否则以 `mineru_output_unsupported` fail closed。`derived/normalized-blocks.jsonl`、`manifests/coverage.json` 与 stage manifest 均采用 canonical UTF-8 JSON 和 immutable artifact write；初始 ledger 的 chunk/point/vector 为空且状态为 `pending`，不能据此宣称检索已发布。

Chunker 先用官方 `MarkdownHeaderTextSplitter` 保留 section metadata，再用 `RecursiveCharacterTextSplitter.from_tiktoken_encoder()` 和 OpenAI `cl100k_base` 对超长 section 执行 800/120 token baseline；相容的短 block 只在同一 section/format 内合并。table、formula、code、list、auxiliary 和 visual boundary 不进入普通文本拼接；超长 table 仅按行组拆分并重复 caption/column header，视觉 asset 仍由后续独立 point 负责。chunk UUID、前后链、block IDs、页区间与 bbox 均确定性生成；`derived/chunks.jsonl`、`manifests/coverage.chunked.json` 和 chunking manifest 是 immutable stage snapshot，空视觉文本只能以显式 `visual_point_pending` 保持未完成。真实 MinerU 原始 `text=""` 且无其他内容或资产的文本 item 在 normalizer 中可能表现为 `text=None`；它保留 raw/hash/coverage，标记 `empty_source_text` 并作为非 content-bearing 边界不伪造 chunk/point。额外 raw 字段、隐藏正文或非空边界仍 fail closed。

Embedding stage 只把 chunk 正文与最小 section context 交给固定 OpenAI `text-embedding-3-small` 1536 维模型，并用本机 FastEmbed `Qdrant/bm25` 产生排序、有限值的 sparse vector；image/chart/table/formula 各自形成独立的 OpenRouter `google/gemini-embedding-2` 768 维 input，不合并无关 boundary。所有 provider batch 必须保持 input hash/attribution order 并完整返回，partial、维度错误、非有限值、asset hash 不符或 cache hash 不符均 fail closed。向量只存在内存和 `knowledge/staging/{job_id}/embedding-batches` 的 permission-restricted atomic recovery cache，cache 不进入 artifact manifest；若 cache 已原子写入但 checkpoint 尚未提交，重启会以 input hash 验证并复用；Qdrant slots 与 coverage 验证后删除 cache。OpenAI、OpenRouter 和 MinerU 使用由 server Settings 固定的跨 job semaphore，UI 无法改变并发。

Qdrant integration 仅协调一个 application-global `knowledge` collection：两个 cosine dense named vectors（1536/768）、一个 IDF sparse vector，以及在首批 point 前创建的 knowledge-base tenant、document、version、point-kind 与 page indexes。现有 collection 任一 schema/index 不匹配即 `qdrant_schema_mismatch`，不会自动删除、重建或升级。Indexing stage 从 hash-verified embedding batch 生成确定性 UUID 和显式 payload model；absolute locator、URL、data/base64、credential 与超大 raw leaf 只以 SHA-256/JSON-pointer redaction provenance 投影，超大 searchable text 必须先由完整 chunk content 覆盖，禁止截断。写入使用中央 policy 的 64 points、8 MiB request 与实例级两个并发 writer，等待 acknowledgement 后按 point ID 回读并核对 knowledge base、version 和完整 named-vector slots。只有 coverage gate 与 PostgreSQL 原子 current-version switch 成功后才发布；Qdrant provider 合同本身仍不等于具体产品 job 已发布或可查询。

检索实现沿用同一个 API Server 的 Qdrant owner，通过 agent principal 保护且不进入 public OpenAPI 的 `POST /api/internal/v1/knowledge/search` 提供窄读取接口。服务在 PostgreSQL 冻结 explicit current-version snapshot，生成固定三个 named-vector query，执行同一 tenant/version filter 下的 Qdrant prefetch/RRF，验证并有界 hydrate manifest 证据，再重新校验 current version；变更或跨 snapshot 结果安全失败，不回退为无过滤查询。查询、证据正文、base/document 标识、原始 locator 与图片 bytes 不进入普通日志。当前代码与独立真实 provider、Qdrant、PostgreSQL 测试证明接口和边界；一次隔离的真实 GB 55001-2021 PDF MinerU→三向量→PostgreSQL 发布→scoped search 跑通，16 个连续查询均成功，15 个标注 PDF 页级出处中 14 个返回了该页，p95 查询延迟 1881.7 ms。第二份 2025 胶合木手册的真实摄取暴露九处 MinerU 空 table boundary（没有 `table_body`、`img_path` 或 asset，PDF 第 10 页的一处视觉上有表格区域）；coverage gate 以 `coverage_incomplete` 安全终止，没有发布第二份文档或形成双文档检索指标。该单文档页级指标不等于 chunk Recall、Agent grounded answer 或五 profile × 三次多文档质量验收；release profile baseline 仍未选定。

Task 15 orchestration 已提供严格 stage transition/checkpoint schema、PostgreSQL row-lock 加 session advisory-lock 的单 job claim、coverage verifier、原子 current-version switch、去重且有界 shutdown 的进程内 worker，以及公开 status/retry contract。配置完整时 FastAPI lifespan 创建并关闭一次默认 MinerU→normalize→chunk→embed→Qdrant worker；配置缺失时 catalog 保持可用而 ingestion capability 明确要求配置。fake-provider + 真实 PostgreSQL 测试覆盖六个 stage commit 后的进程崩溃、并发恢复 claim、cache 删除边界与最终发布；云 provider live contract 也已独立通过，但真实 MinerU→产品 `knowledge` collection 的 destructive vertical slice 仍是 release gate，不能由两类证据拼接替代。
其中既有 MinerU stage 会在自己的事务中持久化 submission、processing 与 artifacts-saved 状态；pipeline 只接受其返回的已验证目标 stage，若数据库处于其他 stage 仍 fail closed，避免把合法恢复误判为并发冲突或放宽任意跨阶段推进。
恢复执行前，pipeline 的必需 checkpoint verifier 会重新验证当前 stage 完整 checkpoint 声明的 immutable artifact 路径、长度和 SHA-256；需要 embedding cache 的 stage 还要求唯一 job-owned hash 匹配文件。coverage 已验证并删除 cache 后，历史 embedding checkpoint 不会反向要求该临时文件复活。验证失败持久化为 `artifact_integrity_failed`，不会继续调用 provider 或 Qdrant。

Deletion coordinator 在任何 external mutation 前以 PostgreSQL transaction 冻结 base/document、全部 version roots 与活动 ingestion staging roots，并将写入关闭；同 scope 的 transaction advisory lock 防止重复 journal，job advisory lock 串行恢复。活动 ingestion 先进入安全 terminal state，删除流程等待其 pipeline session lock 释放，再执行带 base/document filter 的 Qdrant delete、`wait=true` acknowledgement 与 exact count=0 验证。之后只解析 journal 中严格匹配 owner UUID 的 `artifacts/{base}/{document}/{version}` 和 `staging/{job}`，拒绝 link/path escape，并幂等移除。各外部步骤的完成位单独提交；失败只暴露 `delete_incomplete`，重启先恢复 deletion 再恢复 ingestion，最终 transaction 才墓碑 document/base 和清空 current version。公开重复 DELETE 重放同一安全 journal view。

## Private blob storage

`API_SERVER_DATA_DIR` 是启动时解析的既有 private directory；Tauri development launcher 为每个 app data root 提供该值。snapshot 与 changeset blobs 只能位于版本化的 `workspace-sync` opaque namespace，physical storage 会在 Windows packaged/redirection 情况下解析到与 Workspace target 同 volume 的私有根，以支持 same-volume replace。数据库只保存 opaque key；公开 response、error 和普通日志不得出现 data root、canonical Workspace root 或 resolved blob path。

## Database operation

依据 [ADR 0008](../../../../docs/architecture/adr/0008-use-operator-managed-postgresql-for-phase-1.md)，开发 migration 使用 operator-managed local PostgreSQL 18 的 `opendesign` database。它的 connection URL 只存在于 ignored local `.env`。integration test 通过 shell-only maintenance URL 在同一 instance 创建和删除 `api_server_test_<UUID>` 临时 database；fixture 拒绝将测试指向应用 database。Phase 3 real Tauri acceptance 使用独立的一次性容器/数据库和 Tauri app-local private data dir，未迁移或写入正式 database，完成后也未留下 `workspace-sync` 测试 blob。api-server、Tauri 和版本控制均不负责 PostgreSQL provisioning、credential、backup 或 restore。
