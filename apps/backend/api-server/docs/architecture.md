# api-server 架构

## Workspace 身份与列表可见性

UI 称“项目”，代码实体为 `Workspace`，目录绑定为 `WorkspaceBinding`。`src/modules/workspaces/` 拥有 models、schemas、service 和 public/internal routes；内部文件事务位于 `filesystem/`。附件 scope 同样使用 `workspace_id`。`GET /api/v1/workspaces` 默认仅返回 `isListed=true`，完整目录显式传 `includeUnlisted=true`；`PATCH` 支持 name 与 isListed。隐藏列表入口不会归档、解除 binding、失效 lease 或停止执行。

`GET /api/internal/v1/workspaces/{id}/workspace-display` 只接受 Tauri principal，返回完整展示路径、ID 和 binding version。公开响应与 Agent binding/sync 不返回该路径。正式 Alembic `0008_unify_workspace_identity` 重命名表、列、约束并添加 `is_listed`，保留全部 UUID 和关系；0001–0007 历史版本保持原样。

状态：Phase 1–3 Workspace / WorkspaceBinding 与 Thread workspace-task business slice 的实现约束。当前实现成熟度以仓库根目录的 `docs/status.md`、代码、configuration 和新近测试为准。

## 职责和边界

### 聊天附件

`src/modules/attachments` 与 Workspace、Knowledge 并列。原件、封存、引用、提取任务和私有文件归 API；scope 校验由接口 composition 注入，不跨模块 import Workspace service。public principal 可上传/封存/下载；scope 登记、claim、目录和派生文件仅允许 Agent principal。Alembic `0007` 保存记录。

原件使用私有 UUID key，不以用户文件名拼本机路径；检查实际 bytes、hash 和可验证 MIME。封存与撤销共用行锁；重复 claim 幂等。仅失效 lease、超过 TTL、未封存且无引用的原件可清理。下载不触发解析。

MarkItDown 通过同一 Dockerfile 的 `attachments` target 运行于 API 拥有的一次性离线容器。任务持久化、过期可恢复、旧 attempt 不可发布；失败/空结果不伪造 ready。提取不调用 Knowledge、MinerU 或 Qdrant，见 [ADR 0016](../../../../docs/architecture/adr/0016-use-local-chat-attachments.md)。

api-server 是独立的本地 FastAPI business API。它拥有 Workspace catalog、受限的 managed/linked WorkspaceBinding、短期单次消费的 WorkspaceFolderIntent，以及 Agent 专用的 runtime-binding validation。Workspace sync 由它拥有 immutable base snapshot、按 `(workspace_id, thread_id, binding_version)` 唯一的 WorkspaceTask/private overlay、Thread 内短期 WorkspaceRunLease、staged WorkspaceChangeSet、durable apply journal、冲突导出/放弃和本机恢复写回。不同 Thread 可以在同一 Workspace 上分别准备修改；本机 snapshot capture/apply 只在短文件事务中串行，并按逐路径基础 hash 检查冲突。它使用 PostgreSQL 保存业务状态；canonical local root 只存在于私有列和受限 service。

Knowledge 边界位于同一 deployable unit 的 `modules/knowledge`，与 `modules/workspaces` 并列。当前 runtime 已实现 compatibility-qualified provider policy、typed server-only settings、test-replaceable integration bundle、安全 capability health、Alembic `0010` 的 catalog/version/ingestion/deletion/chunk revision schema、公开 catalog/URL route，以及固定 `API_SERVER_DATA_DIR/knowledge` 下的流式 immutable artifact store、bounded ZIP extraction、Tauri-only 本机文件 intake 和公开 HTTPS URL intake。URL intake 的 CORS contract 显式允许必需的 `Idempotency-Key`；MinerU loader 读取已核定的官方 content list 与 page-grouped structured content list，并在进入统一 normalization contract 前完成有界展平与结构校验。PostgreSQL 拥有 catalog、document/version、job、current-version switch 与 deletion journal；artifact store 拥有不可变 source/manifest 的写入和完整 MinerU 产物的安全保存边界；Qdrant 单一 `knowledge` collection 只保存可重建的三 named-vector retrieval index。api-server 是唯一 Qdrant application owner，未来 Agent retrieval 也必须通过 api-server，而不是由 Agent Server 直连。

Workspace service 是所有 Workspace、binding、intent 与 Workspace sync 业务不变量和 transaction 的 owner。route 只处理 HTTP 输入/输出，CRUD 不承担跨步骤业务规则。公开 HTTP schema 只返回安全 display data；Tauri 通过 internal API 发送原生 picker 所选的 raw path，且 raw path 不回到 WebView。Agent internal API 将有界 metadata collection 与逐项 raw bytes route 分离，每个接收端重新核对 path、length 和 SHA-256。

结束尚未完成的审批任务时，Agent 只能经受保护的 `POST /api/internal/v1/workspace-tasks/{task_id}/drafts/abandon` 请求 Workspace owner 放弃草稿。请求契约来自 [sync_schemas.py](../src/modules/workspaces/sync_schemas.py)，携带精确 logical Run、interrupt 和原封存 overlay version；它不提交 ChangeSet，也不执行本机工程写入。stage 创建另须显式提交 `leaseId`；[service.py](../src/modules/workspaces/service.py) 精确校验该 physical run lease 为 active，且 Workspace、Thread、binding ID 和 version 均属于 Task，再将 lease 外键保存到 stage。logical Run 标识冻结审批身份，可以跨多个 physical run；不能用于猜测或查询租约。幂等 body hash 包含 `leaseId`，同一 stage 身份换租约会冲突。

放弃沿既有 Workspace／binding／task 锁核对当前封存阶段、所有累计 stage 的持久租约锚点、同 Thread lease 和 ChangeSet，拒绝过期引用、未封存、执行中、apply／recovery 或结果未知状态。它只放弃本 Thread 当前未提交的累计 overlay，保留已经应用的文件与其他 Thread。事务同时记录 abandoned，并仅将精确 DraftReference 所指 stage 拥有的 interrupted lease 终止为 aborted，清除该租约 heartbeat；其他 lease、Thread 和已有 completed 事实不批量改写。随后删除该旧版本明确拥有的私有 blob key；清理未确认时返回 `cleanupComplete=false`，原精确请求可重试，不复活旧租约，也不通过前缀删除后来生成的数据。回执保留原封存 version，不能当作新的 task version。

前向 migration [0009](../migrations/versions/0009_allow_workspace_task_draft_abandon.py) 为既有 stage 增加 abandoned 状态和受原 Task expiry 约束的清理重试事实；没有新增任务系统。它已在唯一临时 PostgreSQL 数据库通过 [migration](../tests/integration/test_workspace_migrations.py) 和 [真实 HTTP／竞争测试](../tests/integration/test_workspaces_api.py)，不表示日常应用数据库已经迁移。Agent 的图结束、执行环境结算和插件资源释放仍由 Agent owner 分别确认，不能用本 API 回执替代。

前向 migration [0011](../migrations/versions/0011_bind_task_overlay_stage_lease.py) 增加 stage 的 nullable lease 外键；nullable 仅保留无法证明归属的历史行，新 stage 请求必须携带并持久绑定租约。迁移不猜测、不回填历史 anchor；任何累计 stage 缺失 anchor 都拒绝 abandon。迁移和两次暂停后的 stage／seal／abandon 回归使用唯一临时 PostgreSQL 数据库验证；日常库升级属于显式授权的维护动作，不由测试或启动过程擅自执行。

审批拒绝剩余工具后，Agent 可携原精确 `DraftReference` 提交已经封存的累计文件草稿，无需再创建或连接 E2B。API 将该 sealed-data 提交与普通执行提交区分：普通提交仍要求当前 active lease 的真实 sandbox generation；sealed-data 提交只从精确 sealed stage 的持久租约锚点证明来源，要求原 lease 属于同 Task scope、已 interrupted、有真实正 generation 和封存之前的 committed snapshot。新短租约保持 `sandbox_generation=NULL`，必须拥有封存之后捕获、与 Task 当前 base 相同的有效 snapshot；ChangeSet 的 generation 只记录已验证的草稿内容来源，不宣称新租约拥有旧 E2B。stage／ChangeSet 发布之间重新锁定并验证这些事实，同 Thread 未结租约或 ChangeSet、缺失或错误来源、过期引用、旧 snapshot 和文件 hash 冲突仍 fail closed。精确 APPLIED／CONFLICTED 回执重试也重验原 stage 与来源 generation；不按最新 stage 代替、不增加迁移或第二个状态 owner。对应真实 PostgreSQL 回归见 [sealed draft commit](../tests/integration/test_workspace_sealed_draft_commit.py)。

Tauri 拥有 api-server lifecycle、loopback readiness、native folder picker、private data-dir provisioning 和 Rust-private internal principal。Agent Server 不 import 本项目、不访问 Workspace database 或 Workspace path；它只通过受限 agent principal 使用 typed HTTP contract。Frontend 只通过受限 public principal 调用 public Workspace API，不接收 snapshot/storage/lease/journal data。

## 分层

依赖方向为：

```text
interfaces -> modules -> infrastructure
```

- `interfaces` 组合 FastAPI application、lifespan、middleware 与 route aggregator，不承载业务规则。
- `modules/workspaces` 拥有 Workspace aggregate 的 schemas、models、CRUD、service、public routes 与 internal routes；`workspace/` 负责 policy、immutable capture、private blob store、ChangeSet validation 和 journaled local apply。internal routes 仅服务 Tauri folder intent 与 Agent runtime binding/sync。
- `modules/knowledge` 拥有 global knowledge catalog、ingestion checkpoint、artifact、provider integration、coverage、publication 与 deletion rule；其 route 仍保持薄，模块不得迁入 Agent Server、Tauri 或独立 Python server。当前 [qualified provider policy](../src/modules/knowledge/provider_policy.py)、catalog/local-source service、[compatibility probes](../tests/compatibility/knowledge/README.md)、默认 worker composition、deletion coordinator 与独立 dependency lock分别提供配置、source acceptance、provider contract、可恢复 publication 和 verified deletion 证据。
- `infrastructure` 提供 settings、principal authentication、logging、SQLAlchemy session、migration health 与 database integration；它不依赖具体 Workspace rule。

[app_factory.py](../src/infrastructure/app_factory.py) 的 lifespan 最外层负责释放本 App 创建的 SQLAlchemy AsyncEngine；正常关闭、启动异常或已有 service cleanup 异常都进入该 finally，不改变各服务的清理顺序。[生命周期测试](../tests/integration/test_application_database_lifecycle.py) 使用真实临时 PostgreSQL，确认对应连接和连接池释放。测试夹具按例创建并删除唯一数据库；[跨服务测试 helper](../tests/support/plugin_task_end_server.py) 也只清理自身 UUID 数据库，ready 文件删除失败仍须执行数据库清理并保留原错误，见 [Windows 回归](../tests/integration/test_plugin_task_end_fixture_cleanup.py)。这些隔离测试不迁移日常数据库、不访问在线 Knowledge 服务，也不代表真实工程软件验收。

## Phase 1–3 边界

当前实现覆盖 managed/linked create、catalog/detail、rename/sort/archive、folder intent、atomic relink、不可用 managed Workspace 到 linked 的恢复迁移、Agent runtime binding validation，以及 bounded snapshot/Thread task/overlay/lease/ChangeSet/apply/recovery contract。恢复迁移保留 Workspace identity，撤销旧 binding 并递增 binding version；旧的 managed 私有目录不由 relink 自动删除。`workspace_revision` 从 1 开始，仅在非空 ChangeSet 成功提交时于同一 transaction 递增一次；只有同一 Workspace Thread 允许一个 active run lease，不再用 Workspace-wide run lease 串行所有对话。Task overlay 使用 optimistic version；本机 apply 按触及路径的基础 hash 判断冲突，revision 前进本身不拒绝未变路径的提交。snapshot capture/apply 期间的 path/hash 校验 fail closed；冲突零覆盖并保留七天供 export/abandon。journal 只承诺 ChangeSet-level 可恢复提交，不声称多文件原子性。

api-server 不创建、连接或清理 E2B，不拥有 Agent generation mapping、model/tool execution 或 UI recovery presentation。user/account/RBAC、admin、cache、rate limit、task worker、permission profile 和 Approval Card 仍未实现；online generation 与 MCP/RFEM execution 也不属于本 unit。

Knowledge catalog 已实现 public principal 保护的 policy、base create/list/detail/patch/delete、document read/patch/delete、version read、URL intake、ingestion cancel/retry 和分块管理 routes。Tauri internal principal 可按原选择顺序提交最多 20 个本机路径；api-server 在响应前逐文件完成 regular-file/格式/签名/容量校验、流式复制与 hash、fsync/atomic artifact 发布和 PostgreSQL job/version transaction。幂等重试只读既有 job，不再打开原路径或下载 URL；同 base 的相同 identity/bytes 或已发布跨名称相同 bytes 返回 `duplicate_content`，跨 base 仍拥有独立 lifecycle。PDF 使用 pypdf 保页复制，以实测 200 页 ceiling、180 MiB target 和最多两页 overlap 生成 deterministic segment；`source-segments.json` 明确记录唯一 core owner 与 original/local page map。所有合格 PDF 分段在受理后自动推进，保存原页映射并自动合并，不再有确认门；超限 Office/image 不做二进制切分或重编码。raw path 不进入 safe DTO/OpenAPI，24 小时以上且无 PostgreSQL job owner 的 UUID staging root 只会原子移入 quarantine。

公开 URL 只接受绝对 HTTPS，拒绝 userinfo、fragment、IP literal、非 443 端口及任一非公网 DNS answer。Direct file 每跳重新解析并只连接该跳已批准地址，禁用环境代理和自动解压/跳转，按 byte ceiling 流式进入 ArtifactStore 后复用本机文件签名、hash 与 PDF pipeline。query 只进入活动 job 的私有完整 URL 和 canonical hash；公开 DTO、display URL 与 manifest 均不回显。HTML 只记录待交给固定 MinerU crawler 的 `web_page` intent，不下载或代理正文；后续抓取发生在外部 provider，api-server 无法固定其 DNS 或 redirect，不能宣称与 direct file 相同的 SSRF 保证。

`MinerUClient` 使用官方 SDK 提交本机 segment，并用公开 v4 HTTP contract 保留 batch/data 或 task/data tagged identity。`MinerUParseStage` 在 PostgreSQL 中依次持久化 `mineru_submitted`、无内容的 `mineru_processing` 进度与 `artifacts_saved` checkpoint；取消或过期 generation 拒绝提交/发布，有有效完成 checkpoint 时验证 manifest 后不重提。本机 HTML 使用 SDK `html` 模型并记录官方 `MinerU-HTML` 身份，其他本机格式使用推荐 `vlm`；版本记录 `api-v4` contract，不再保留虚假 `pending` 元数据。每段 raw ZIP 和安全解包后的所有成员（包括未知文件）均进入 immutable artifact tree，content-list asset reference 也须存在且非空。provider 原始错误/URL 不进入公开错误；auth、rate limit、unavailable、parse/output failure 只在边界映射一次。默认 lifespan worker 已驱动各 stage，`/ok.capabilities` 只报告 configuration/composition readiness，而不声称具体 job 成功；Tauri 的 `pick_knowledge_files` 已接入同一 internal intake，真实 Windows picker 的取消、选择与发布已通过独立 smoke。依据 [ADR 0011](../../../../docs/architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md)，不得在 PostgreSQL 存储 document body/vector，不得按知识库创建 collection，也不得把 Qdrant schema、credential 或 unfiltered query/delete 暴露给其他 runtime。

Normalizer 按 `content_list_v2 → content_list → middle → derived` 选择每段权威 raw boundary；loader 同时读取官方云 ZIP 的 `layout.json`（相当于开源版 `middle.json`），只在页、bbox、首尾 block 与合并标记吻合时把空续表/续段关联到前页的非空 owner，不改写所选 `raw_block` 或 canonical hash。文字合并还要求 owner span 明确带 `cross_page=true`；缺失、歧义或不完整的证据 fail closed。segment-local page 经显式 map 回原始页，只有 core owner 生成 canonical block，overlap observation 进入 coverage warning。嵌套 caption/footnote 形成稳定 parent-linked child block；顶层类型按已核定 producer 的完整 16 类，经 `classification.py` 唯一映射为七类应用 payload；caption/footnote 归父内容，不重复成为独立类别。没有 unknown 分类，也不按首个分块推断全文。`derived/normalized-blocks.jsonl`、`manifests/coverage.json` 与 stage manifest 均采用 canonical UTF-8 JSON 和 immutable artifact write；初始 ledger 的 chunk/point/vector 为空且状态为 `pending`，不能据此宣称检索已发布。

Chunker 先用官方 `MarkdownHeaderTextSplitter` 保留 section metadata，再用 `RecursiveCharacterTextSplitter.from_tiktoken_encoder()` 和 OpenAI `cl100k_base` 对超长 section 执行 800/120 token baseline；相容的短 block 只在同一 section/format/point kind 内合并。table、formula、code、list、auxiliary 和 visual boundary 不进入普通文本拼接；超长 table 仅按行组拆分并重复 caption/column header，视觉 asset 仍由后续独立 point 负责。经验证的跨页续表/续段不产生空 chunk 或重复正文，而是随 owner chunk 保留续页 block ID、bbox 与 page range，并在 coverage ledger 标记对应合并 warning；无对应 owner chunk 仍失败。chunk UUID、前后链、block IDs、页区间与 bbox 均确定性生成；`derived/chunks.jsonl`、`manifests/coverage.chunked.json` 和 chunking manifest 是 immutable stage snapshot，空视觉文本只能以显式 `visual_point_pending` 保持未完成。真实 MinerU 原始 `text=""` 且无其他内容或资产的文本 item 在 normalizer 中可能表现为 `text=None`；它保留 raw/hash/coverage，标记 `empty_source_text` 并作为非 content-bearing 边界不伪造 chunk/point。额外 raw 字段、隐藏正文或非空边界仍 fail closed。

Embedding stage 只把 chunk 正文与最小 section context 交给固定 OpenAI `text-embedding-3-small` 1536 维模型，并用本机 FastEmbed `Qdrant/bm25` 产生排序、有限值的 sparse vector；image/chart/table/formula 各自形成独立的 OpenRouter `google/gemini-embedding-2` 768 维 input，不合并无关 boundary。所有 provider batch 必须保持 input hash/attribution order 并完整返回，partial、维度错误、非有限值、asset hash 不符或 cache hash 不符均 fail closed。向量只存在内存和 `knowledge/staging/{job_id}/embedding-batches` 的 permission-restricted atomic recovery cache，cache 不进入 artifact manifest；若 cache 已原子写入但 checkpoint 尚未提交，重启会以 input hash 验证并复用；Qdrant slots 与 coverage 验证后删除 cache。OpenAI、OpenRouter 和 MinerU 使用由 server Settings 固定的跨 job semaphore，UI 无法改变并发。

Qdrant integration 仅协调一个 application-global `knowledge` collection：两个 cosine dense named vectors（1536/768）、一个 IDF sparse vector，以及在首批 point 前创建的 knowledge-base tenant、document、version、point-kind 与 page indexes。现有 collection 任一 schema/index 不匹配即 `qdrant_schema_mismatch`，不会自动删除、重建或升级。Indexing stage 从 hash-verified embedding batch 生成确定性 UUID 和显式 payload model；absolute locator、URL、data/base64、credential 与超大 raw leaf 只以 SHA-256/JSON-pointer redaction provenance 投影，超大 searchable text 必须先由完整 chunk content 覆盖，禁止截断。写入使用中央 policy 的 64 points、8 MiB request 与实例级两个并发 writer，等待 acknowledgement 后按 point ID 回读并核对 knowledge base、version 和完整 named-vector slots。只有 coverage gate 与 PostgreSQL 原子 current-version switch 成功后才发布；Qdrant provider 合同本身仍不等于具体产品 job 已发布或可查询。

检索实现沿用同一个 API Server 的 Qdrant owner，通过 agent principal 保护且不进入 public OpenAPI 的 `POST /api/internal/v1/knowledge/search` 提供窄读取接口。服务在 PostgreSQL 冻结 explicit current-version snapshot，生成固定三个 named-vector query，执行同一 tenant/version filter 下的 Qdrant prefetch/RRF，验证并有界 hydrate manifest 证据，再重新校验 current version；变更或跨 snapshot 结果安全失败，不回退为无过滤查询。Qdrant 候选的 `page_range` 经一致性校验后进入安全证据，跨页引用不再被收缩为单页。查询、证据正文、base/document 标识、原始 locator 与图片 bytes 不进入普通日志。2026-09-16 两份原始 SHA 不变的 GB 55001-2021 与 2025 胶合木手册 PDF 在一次性 PostgreSQL/Qdrant 1.19.1 上经云 MinerU→三向量→发布→scoped search 完成：27/27 查询可用，25 个标注 PDF 页级出处中 22 个返回该页，p95 端到端 API 搜索 3448.87 ms，双文档 selected scope 返回两个知识库的证据。此前手册 `coverage_incomplete` 是历史的安全拒绝，严格续页 owner 修正后的新云解析能发布；这不证明所有表格单元格正确。五种 Qdrant 分支组合各三次页级代理对比已记录在评测基线，重复查询复用 embedding、没有 point-key gold/测量 provider 成本、真实版本 churn 或 Luna/原生 Tauri 答案，所以 release profile 仍为 `not_selected`。

Task 15 orchestration 已提供严格 stage transition/checkpoint schema、PostgreSQL row-lock 加 session advisory-lock 的单 job claim、coverage verifier、原子 current-version switch、去重且有界 shutdown 的进程内 worker，以及公开 status/retry contract。配置完整时 FastAPI lifespan 创建并关闭一次默认 MinerU→normalize→chunk→embed→Qdrant worker；配置缺失时 catalog 保持可用而 ingestion capability 明确要求配置。fake-provider + 真实 PostgreSQL 测试覆盖六个 stage commit 后的进程崩溃、并发恢复 claim、cache 删除边界与最终发布；云 provider live contract 也已独立通过，但真实 MinerU→产品 `knowledge` collection 的 destructive vertical slice 仍是 release gate，不能由两类证据拼接替代。
其中既有 MinerU stage 会在自己的事务中持久化 submission、processing 与 artifacts-saved 状态；pipeline 只接受其返回的已验证目标 stage，若数据库处于其他 stage 仍 fail closed，避免把合法恢复误判为并发冲突或放宽任意跨阶段推进。
恢复执行前，pipeline 的必需 checkpoint verifier 会重新验证当前 stage 完整 checkpoint 声明的 immutable artifact 路径、长度和 SHA-256；需要 embedding cache 的 stage 还要求唯一 job-owned hash 匹配文件。coverage 已验证并删除 cache 后，历史 embedding checkpoint 不会反向要求该临时文件复活。验证失败持久化为 `artifact_integrity_failed`，不会继续调用 provider 或 Qdrant。

Deletion coordinator 在任何 external mutation 前以 PostgreSQL transaction 冻结 base/document、全部 version roots 与该范围全部 ingestion staging roots，并将写入关闭；同 scope 的 transaction advisory lock 防止重复 journal，job advisory lock 串行恢复。活动 ingestion 先进入安全 terminal state，已终态任务保持原状态，删除流程等待其 pipeline session lock 释放，再执行带 base/document filter 的 Qdrant delete、`wait=true` acknowledgement 与 exact count=0 验证。之后只解析 journal 中严格匹配 owner UUID 的 `artifacts/{base}/{document}/{version}` 和 `staging/{job}`，拒绝 link/path escape，并幂等移除。各外部步骤的完成位单独提交；失败只暴露 `delete_incomplete`，重启先恢复 deletion 再恢复 ingestion，最终 transaction 才墓碑 document/base 和清空 current version。公开重复 DELETE 重放同一安全 journal view。

后续在另一套已发布的隔离原生库上，对手册 PDF 第 24 页的正确 point-key 做了显式只读诊断：点存在于 Qdrant；短问句在默认三路/单路前八条均未命中，单路 text dense 放宽至前 30 条可命中而三路放宽仍漏；不预填答案、仅加“胶合木构件/受力/计算”术语的问句在默认前八条即命中正确点。真实 Luna 经测试专用 API 的同题回答与原生 Tauri 同题回答均匹配该页出处。它证明 query adaptation 在这一题比改全局融合更有效，不构成全部查询的 point-key gold 或 release profile 选择；API 仍固定自己的 scoped snapshot、Qdrant filter 与 RRF，不把 Qdrant 读取权限移入子代理。

## Private blob storage

`API_SERVER_DATA_DIR` 是启动时解析的既有 private directory；Tauri development launcher 为每个 app data root 提供该值。snapshot 与 changeset blobs 只能位于版本化的 `workspace-sync` opaque namespace，physical storage 会在 Windows packaged/redirection 情况下解析到与 Workspace target 同 volume 的私有根，以支持 same-volume replace。数据库只保存 opaque key；公开 response、error 和普通日志不得出现 data root、canonical Workspace root 或 resolved blob path。

## Database operation

知识库分块管理的 DDL `0010` 增加文档 enabled/revision、attempt generation 与取消时间，
以及稳定分块身份、按版本分块内容和持久化 mutation 三张表。分块行含稳定阅读顺序和
版本内唯一内容资产 ID，较大正文由受控 JSON 资产读取。迁移测试在独立空库验证单 head、
往返升级、复合归属与 revision 约束和 Workspace 保留。
开发语料删除由同一业务 deletion coordinator 执行并保留 journal；不得使用独立的硬编码表或 collection 清理器。旧测试语料的托管源副本清理前必须先核对保留原件，未知归属应阻止清理。

CanonicalBlock 的 `content_sha256` 是其 `artifact_ref` 指向的完整正文文件字节 SHA-256；发布要求该路径、作用域和摘要与已逐字节校验的 generation asset 一致。Task 3 生产正文时须遵守此契约，完整语义规范化仍属后续工作。

Canonical 和 generation 的 PostgreSQL 数据模型提供 source/canonical 身份、typed location、不可变快照与 generation manifest；发布事务按 catalog revision 和 high-water mark CAS 切换指针，校验 manifest、映射和受控资产，并保留旧代以便回滚。此事务目前仅为内部原语，尚未接入现有摄取、检索、全部 mutation/删除屏障或新的向量发布链；因此不能以该 schema 或事务宣称跨存储一致性和生产 readiness。后续接线必须使所有内容和可见性变更参与 durable journal/high-water mark，并覆盖各代资产删除与保留。

当前分块管理 public routes 已接入同一持久化 worker。候选版本在锁外准备；发布用短事务
比较 current-version，目标 revision 未变时可重放到新版本。已验证表示由不可变管理清单
缓存，跨目标竞争不重复生成未变表示；取消或过期 ingestion generation 不可发布。
session advisory claim 必须在同一物理连接解锁，不能先 commit 将连接交回池；该 claim 不持 catalog/document 行锁。删除屏障用短次 `pg_try_advisory_lock` 探测并在等待间释放连接，避免占满连接池后阻碍原 owner 写入终态。并发测试覆盖两连接池、删除与候选发布竞争及跨目标 CAS/rebase。

独立 PostgreSQL/vector double 测试之外，真实 MinerU、OpenAI/OpenRouter 与 Qdrant 的当前模型摄取→编辑→检索→全部禁用验证已通过；Tauri MCP 验证了实际完整 PDF 和分块页面。Windows 文件对话框仍是未完成的实际操作验收，详情见[测试规范](../../../../docs/development/testing.md#知识库管理与分块修订验证)。

初次摄取保留 intake 的 `manifests/artifacts.json`；发布另封存
`manifests/publication.json`，版本 hash 绑定该完整清单。真实来源、解析资产、管理内容和
预览在发布前校验，不能将仅含 intake 的清单当完整资产授权。原件 SHA 不随修订变化。
完整 PDF / 原始图片 / 已清洗完整 HTML 预览独立于分块筛选；Office 没有合格完整派生
预览时明确 unavailable，可下载原件。媒体请求按库、文档、版本、资产 UUID 校验，
支持单段 Range；HTML 不加载外链或执行文档脚本。原始路径和私有向量缓存不进入 public DTO。

依据 [ADR 0008](../../../../docs/architecture/adr/0008-use-operator-managed-postgresql-for-phase-1.md)，开发 migration 使用 operator-managed local PostgreSQL 18 的 `opendesign` database。它的 connection URL 只存在于 ignored local `.env`。integration test 通过 shell-only maintenance URL 在同一 instance 创建和删除 `api_server_test_<UUID>` 临时 database；fixture 拒绝将测试指向应用 database。Phase 3 real Tauri acceptance 使用独立的一次性容器/数据库和 Tauri app-local private data dir，未迁移或写入正式 database，完成后也未留下 `workspace-sync` 测试 blob。api-server、Tauri 和版本控制均不负责 PostgreSQL provisioning、credential、backup 或 restore。

### Beijing provider preparation

The API owns private Beijing Model Studio settings and a direct HTTP adapter for
`text-embedding-v4` (2048), `qwen3-vl-embedding` (2560), `qwen3-rerank` and
`qwen3-vl-rerank`. The API-root `.env` and `.env.bailian.local` are resolved
independently of the process working directory, with process environment taking
precedence. Image bytes are validated and passed as HTTPS inline data only for
the duration of a call. This adapter is preparation for the new knowledge stack;
the existing worker and its readiness remain on their existing integration bundle
until the later production wiring. An explicit synthetic live probe verifies the
four provider contracts, not end-to-end knowledge retrieval.

The Beijing adapter applies separate input guards: the published per-item limits
are 8192 tokens for text embedding, 32000 for visual embedding text, 4000 for
text rerank, and 8000 for visual rerank. For text it upper-bounds byte-level BPE
content tokens with the UTF-8 length of its canonical decomposition, reserving
128 tokens per item for framing; the aggregate text-embedding budget is 8192,
and local text-rerank budget is 16000. Rerank accounting charges the query for
each document. Visual rerank reserves the full 8000-token per-item allowance for
an image and uses the published 120000-token request ceiling. Image tokens and
provider-side template tokens are not measured locally: the reserve is a guard,
not proof of the cloud's actual tokenization. An over-limit cloud rejection is
reported as a safe request error rather than retried or called complete. Exact
serialized UTF-8 JSON, including the repeated query and inline Base64, must fit
8,000,000 bytes before sending; oversized items fail without truncation. See the
[embedding limits](https://help.aliyun.com/zh/model-studio/embedding),
[rerank limits](https://help.aliyun.com/zh/model-studio/text-rerank-api), and
[Qwen byte-level tokenizer implementation](https://github.com/huggingface/transformers/blob/main/src/transformers/models/qwen2/tokenization_qwen2.py).

The visual embedding API supports an optional `instruct` parameter, but does not
specify a query/document task type. This adapter uses the same official default
without instruction for either visual role; the `query` argument denotes the
caller role and does not claim an optimized or different provider encoding.
Text embedding continues to send the official `text_type` query/document value.
Returned batches expose bounded model, request and retry counts, and validated
usage counters; an absent or invalid provider counter remains unknown. They do
not contain provider response bodies, endpoints, credentials or input content.
