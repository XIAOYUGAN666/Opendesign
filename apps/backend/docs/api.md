# api-server 架构

## Workspace 身份与列表可见性

UI 称“项目”，代码实体为 `Workspace`，目录绑定为 `WorkspaceBinding`。`src/modules/workspaces/` 拥有 models、schemas、service 和 public/internal routes；内部文件事务位于 `filesystem/`。附件 scope 同样使用 `workspace_id`。`GET /api/v1/workspaces` 默认仅返回 `isListed=true`，完整目录显式传 `includeUnlisted=true`；`PATCH` 支持 name 与 isListed。隐藏列表入口不会归档、解除 binding、失效 lease 或停止执行。

`GET /api/internal/v1/workspaces/{id}/workspace-display` 只接受 Tauri principal，返回完整展示路径、ID 和 binding version。公开响应与 Agent binding/sync 不返回该路径。正式 Alembic `0008_unify_workspace_identity` 重命名表、列、约束并添加 `is_listed`，保留全部 UUID 和关系；0001–0007 历史版本保持原样。

状态：Phase 1–3 Workspace / WorkspaceBinding 与 Thread workspace-task business slice 的实现约束。当前实现成熟度以仓库根目录的 `docs/status.md`、代码、configuration 和新近测试为准。

## 职责和边界

### 聊天附件

`src/modules/attachments` 与 Workspace、Knowledge 并列。原件、封存、引用、提取任务和私有文件归 API；scope 校验由接口 composition 注入，不跨模块 import Workspace service。public principal 可上传/封存/下载；scope 登记、claim、目录和派生文件仅允许 Agent principal。Alembic `0007` 保存记录。

原件使用私有 UUID key，不以用户文件名拼本机路径；检查实际 bytes、hash 和可验证 MIME。封存与撤销共用行锁；重复 claim 幂等。仅失效 lease、超过 TTL、未封存且无引用的原件可清理。下载不触发解析。

MarkItDown 通过同一 Dockerfile 的 `attachments` target 运行于 API 拥有的一次性离线容器。任务持久化、过期可恢复、旧 attempt 不可发布；失败/空结果不伪造 ready。提取不调用 Knowledge、MinerU 或 Qdrant，见 [ADR 0016](../../../docs/architecture/adr/0016-use-local-chat-attachments.md)。

api-server 是独立的本地 FastAPI business API。它拥有 Workspace catalog、受限的 managed/linked WorkspaceBinding、短期单次消费的 WorkspaceFolderIntent，以及 Agent 专用的 runtime-binding validation。Workspace sync 由它拥有 immutable base snapshot、按 `(workspace_id, thread_id, binding_version)` 唯一的 WorkspaceTask/private overlay、Thread 内短期 WorkspaceRunLease、staged WorkspaceChangeSet、durable apply journal、冲突导出/放弃和本机恢复写回。不同 Thread 可以在同一 Workspace 上分别准备修改；本机 snapshot capture/apply 只在短文件事务中串行，并按逐路径基础 hash 检查冲突。它使用 PostgreSQL 保存业务状态；canonical local root 只存在于私有列和受限 service。

Knowledge 边界位于同一 deployable unit 的 `modules/knowledge`，与 `modules/workspaces` 并列。当前 runtime 已实现 compatibility-qualified provider policy、typed server-only settings、test-replaceable integration bundle、安全 capability health、Alembic `0010` 的 catalog/version/ingestion/deletion/chunk revision schema、公开 catalog/URL route，以及固定 `API_SERVER_DATA_DIR/knowledge` 下的流式 immutable artifact store、bounded ZIP extraction、Tauri-only 本机文件 intake 和公开 HTTPS URL intake。URL intake 的 CORS contract 显式允许必需的 `Idempotency-Key`；MinerU loader 读取已核定的官方 content list 与 page-grouped structured content list，并在进入统一 normalization contract 前完成有界展平与结构校验。PostgreSQL 拥有 catalog、document/version、job、current-version switch 与 deletion journal；artifact store 拥有不可变 source/manifest 的写入和完整 MinerU 产物的安全保存边界；Business API 负责 Qdrant 投影、写入和退役。兼容索引配置共享集合，正文全文与稠密向量在同一点，编译产物按类型独立查询。Agent Server 内的知识子智能体从 PostgreSQL 发布快照确定读取范围并用官方 SDK 直连 Qdrant。读取原件和证据仍使用该修订的 API 数据接口。

Workspace service 是所有 Workspace、binding、intent 与 Workspace sync 业务不变量和 transaction 的 owner。route 只处理 HTTP 输入/输出，CRUD 不承担跨步骤业务规则。公开 HTTP schema 只返回安全 display data；Tauri 通过 internal API 发送原生 picker 所选的 raw path，且 raw path 不回到 WebView。Agent internal API 将有界 metadata collection 与逐项 raw bytes route 分离，每个接收端重新核对 path、length 和 SHA-256。

结束尚未完成的审批任务时，Agent 只能经受保护的 `POST /api/internal/v1/workspace-tasks/{task_id}/drafts/abandon` 请求 Workspace owner 放弃草稿。请求契约来自 [sync_schemas.py](../src/modules/workspaces/sync_schemas.py)，携带精确 logical Run、interrupt 和原封存 overlay version；它不提交 ChangeSet，也不执行本机工程写入。stage 创建另须显式提交 `leaseId`；[service.py](../src/modules/workspaces/service.py) 精确校验该 physical run lease 为 active，且 Workspace、Thread、binding ID 和 version 均属于 Task，再将 lease 外键保存到 stage。logical Run 标识冻结审批身份，可以跨多个 physical run；不能用于猜测或查询租约。幂等 body hash 包含 `leaseId`，同一 stage 身份换租约会冲突。

放弃沿既有 Workspace／binding／task 锁核对当前封存阶段、所有累计 stage 的持久租约锚点、同 Thread lease 和 ChangeSet，拒绝过期引用、未封存、执行中、apply／recovery 或结果未知状态。它只放弃本 Thread 当前未提交的累计 overlay，保留已经应用的文件与其他 Thread。事务同时记录 abandoned，并仅将精确 DraftReference 所指 stage 拥有的 interrupted lease 终止为 aborted，清除该租约 heartbeat；其他 lease、Thread 和已有 completed 事实不批量改写。随后删除该旧版本明确拥有的私有 blob key；清理未确认时返回 `cleanupComplete=false`，原精确请求可重试，不复活旧租约，也不通过前缀删除后来生成的数据。回执保留原封存 version，不能当作新的 task version。

普通 ChangeSet 登记先锁定 Workspace 和当前 binding，再锁定 run lease。提交与放弃草稿由同一所有者顺序协调，避免登记 ChangeSet 时的外键锁与草稿事务互相等待。

前向 migration [0009](../migrations/versions/0009_allow_workspace_task_draft_abandon.py) 为既有 stage 增加 abandoned 状态和受原 Task expiry 约束的清理重试事实；没有新增任务系统。它已在唯一临时 PostgreSQL 数据库通过 [migration](../tests/integration/workspaces/test_workspace_migrations.py) 和 [真实 HTTP／竞争测试](../tests/integration/workspaces/test_workspaces_api.py)，不表示日常应用数据库已经迁移。Agent 的图结束、执行环境结算和插件资源释放仍由 Agent owner 分别确认，不能用本 API 回执替代。

前向 migration [0011](../migrations/versions/0011_bind_task_overlay_stage_lease.py) 增加 stage 的 nullable lease 外键；nullable 仅保留无法证明归属的历史行，新 stage 请求必须携带并持久绑定租约。迁移不猜测、不回填历史 anchor；任何累计 stage 缺失 anchor 都拒绝 abandon。迁移和两次暂停后的 stage／seal／abandon 回归使用唯一临时 PostgreSQL 数据库验证；日常库升级属于显式授权的维护动作，不由测试或启动过程擅自执行。

审批拒绝剩余工具后，Agent 可携原精确 `DraftReference` 提交已经封存的累计文件草稿，无需再创建或连接 E2B。API 将该 sealed-data 提交与普通执行提交区分：普通提交仍要求当前 active lease 的真实 sandbox generation；sealed-data 提交只从精确 sealed stage 的持久租约锚点证明来源，要求原 lease 属于同 Task scope、已 interrupted、有真实正 generation 和封存之前的 committed snapshot。新短租约保持 `sandbox_generation=NULL`，必须拥有封存之后捕获、与 Task 当前 base 相同的有效 snapshot；ChangeSet 的 generation 只记录已验证的草稿内容来源，不宣称新租约拥有旧 E2B。stage／ChangeSet 发布之间重新锁定并验证这些事实，同 Thread 未结租约或 ChangeSet、缺失或错误来源、过期引用、旧 snapshot 和文件 hash 冲突仍 fail closed。精确 APPLIED／CONFLICTED 回执重试也重验原 stage 与来源 generation；不按最新 stage 代替、不增加迁移或第二个状态 owner。对应真实 PostgreSQL 回归见 [sealed draft commit](../tests/integration/workspaces/test_workspace_sealed_draft_commit.py)。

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

[app_factory.py](../src/interfaces/api/app_factory.py) 的 lifespan 最外层负责释放本 App 创建的 SQLAlchemy AsyncEngine；正常关闭、启动异常或已有 service cleanup 异常都进入该 finally，不改变各服务的清理顺序。[生命周期测试](../tests/integration/api/test_application_database_lifecycle.py) 使用真实临时 PostgreSQL，确认对应连接和连接池释放。测试夹具按例创建并删除唯一数据库；[跨服务测试 helper](../tests/support/plugin_task_end_server.py) 也只清理自身 UUID 数据库，ready 文件删除失败仍须执行数据库清理并保留原错误，见 [Windows 回归](../tests/integration/api/test_plugin_task_end_fixture_cleanup.py)。这些隔离测试不迁移日常数据库、不访问在线 Knowledge 服务，也不代表真实工程软件验收。

## Phase 1–3 边界

当前实现覆盖 managed/linked create、catalog/detail、rename/sort/archive、folder intent、atomic relink、不可用 managed Workspace 到 linked 的恢复迁移、Agent runtime binding validation，以及 bounded snapshot/Thread task/overlay/lease/ChangeSet/apply/recovery contract。恢复迁移保留 Workspace identity，撤销旧 binding 并递增 binding version；旧的 managed 私有目录不由 relink 自动删除。`workspace_revision` 从 1 开始，仅在非空 ChangeSet 成功提交时于同一 transaction 递增一次；只有同一 Workspace Thread 允许一个 active run lease，不再用 Workspace-wide run lease 串行所有对话。Task overlay 使用 optimistic version；本机 apply 按触及路径的基础 hash 判断冲突，revision 前进本身不拒绝未变路径的提交。snapshot capture/apply 期间的 path/hash 校验 fail closed；冲突零覆盖并保留七天供 export/abandon。journal 只承诺 ChangeSet-level 可恢复提交，不声称多文件原子性。

api-server 不创建、连接或清理 E2B，不拥有 Agent generation mapping、model/tool execution 或 UI recovery presentation。user/account/RBAC、admin、cache、rate limit、task worker、permission profile 和 Approval Card 仍未实现；online generation 与 MCP/RFEM execution 也不属于本 unit。

Knowledge catalog 已实现 public principal 保护的 policy、base create/list/detail/patch/delete、document read/patch/delete、version read、URL intake、ingestion cancel/retry 和分块管理 routes。Tauri internal principal 可按原选择顺序提交最多 20 个本机路径；api-server 在响应前逐文件完成 regular-file/格式/签名/容量校验、流式复制与 hash、fsync/atomic artifact 发布和 PostgreSQL job/version transaction。幂等重试只读既有 job，不再打开原路径或下载 URL；同名普通上传新增独立文档。明确指定替换目标时保留文档身份并创建修订，历史引用可继续按原修订访问原件。PDF 使用 pypdf 保页复制，以实测 200 页 ceiling、180 MiB target 和最多两页 overlap 生成 deterministic segment；`source-segments.json` 明确记录唯一 core owner 与 original/local page map。所有合格 PDF 分段在受理后自动推进，保存原页映射并自动合并，不再有确认门；超限 Office/image 不做二进制切分或重编码。raw path 不进入 safe DTO/OpenAPI，24 小时以上且无 PostgreSQL job owner 的 UUID staging root 只会原子移入 quarantine。

公开 URL 只接受绝对 HTTPS，拒绝 userinfo、fragment、IP literal、非 443 端口及任一非公网 DNS answer。Direct file 每跳重新解析并只连接该跳已批准地址，禁用环境代理和自动解压/跳转，按 byte ceiling 流式进入 ArtifactStore 后复用本机文件签名、hash 与 PDF pipeline。query 只进入活动 job 的私有完整 URL 和 canonical hash；公开 DTO、display URL 与 manifest 均不回显。HTML 只记录待交给固定 MinerU crawler 的 `web_page` intent，不下载或代理正文；后续抓取发生在外部 provider，api-server 无法固定其 DNS 或 redirect，不能宣称与 direct file 相同的 SSRF 保证。

API 的格式注册表同时生成选档 policy 和解析路由。公网 URL 经现有 DNS 钉扎、重定向与容量边界获取一次，存为不可变源快照，再经文件上传接口提交 MinerU。网页使用 `MinerU-HTML`，其余格式使用 `vlm`。API 保存去查询参数的展示地址及 URL identity hash。Office 原生读取保留段落、幻灯片对象和备注、工作表与单元格公式及缓存值。旧 Office 的定位来自云端转换件时记录来源和覆盖缺口。HTML 仅在源快照支持的情况下绑定锚点，解析时不执行内容。独立图像及可信区域资产由确定性解码器生成 PNG 视觉表示。未映射的动画帧、缺失资产和未知来源位置记录为覆盖缺口。

`MinerUClient` 使用官方 SDK 批量提交同一解析模型的已验证文件和分段，并用公开 v4 HTTP contract 一次查询批次、按 data identity 归属每项结果。并发就绪的上传可共享批次，任务分别记录回执。已保存的分段从核验过的本机产物恢复，下载使用本轮已验证的解析结果。`MinerUParseStage` 在 PostgreSQL 中依次持久化 `mineru_submitted`、无内容的 `mineru_processing` 进度与 `artifacts_saved` checkpoint；取消或过期 generation 拒绝提交/发布，有有效完成 checkpoint 时验证 manifest 后不重提。本机 HTML 使用 SDK `html` 模型并记录官方 `MinerU-HTML` 身份，其他本机格式默认使用 `vlm`。PDF 分段收到 MinerU 明确要求重试的解析失败，或轮询结束时仍在解析且至少 90 秒未推进时，改用 `pipeline` 重新提交该段一次，持久化解析模型与新回执，保留其他段的回执和产物。解析进度按 MinerU 返回的已解析页数计算。轮询按统一的时间预算结束，避免仍在推进的任务提前耗尽固定轮询次数。PDF 重叠页保留各段原始解析产物，由核心页所属的段生成正文。完全位于重叠区的合并关系无需进入正文，内容不一致时也不建立无法验证的关联。归一化失败后，显式重试可从已保存的产物继续。分块识别 MinerU 结构化产物中的空段落和空目录布局，仅为有内容的块生成检索文本。其他分块失败记录为可重试状态，并保留归一化检查点。版本记录 `api-v4` contract，不再保留虚假 `pending` 元数据。每段 raw ZIP 和安全解包后的所有成员（包括未知文件）均进入 immutable artifact tree，content-list asset reference 也须存在且非空。provider 原始错误/URL 不进入公开错误；auth、rate limit、unavailable、parse/output failure 只在边界映射一次。默认 lifespan worker 已驱动各 stage，`/ok.capabilities` 只报告 configuration/composition readiness，而不声称具体 job 成功；Tauri 的 `pick_knowledge_files` 已接入同一 internal intake，真实 Windows picker 的取消、选择与发布已通过独立 smoke。依据 [ADR 0011](../../../docs/architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md)，不得在 PostgreSQL 存储 document body/vector，不得按知识库创建 collection，也不得把 Qdrant schema、credential 或 unfiltered query/delete 暴露给其他 runtime。

PDF 分块构建按文档读取和核验源字节一次，并复用页数和页码标签。百炼图片向量请求按接口的独立向量模式合并最多十张同类图片，并限制编码后的请求大小。按返回的索引逐图归属，接口拒绝输入时只拆分被拒绝的批次。文本向量按单条模型输入限制和整批请求字节上限组批，每批最多十条。百炼返回免费额度耗尽时按模型记录该类别，并短时合并后续失败结果，避免每个分区重复请求。同一分区的提供方请求复用已校验的任务范围，每次请求仍查询当前归属、取消状态、目录修订和分区回执。索引写入为每个分区持久化已回读验证的回执。后续阶段复用已核验的批次回执。摄取日志只保存封存清单的摘要，完整清单由索引代记录持有。发布事务仍核验目标产物和目录修订。普通上传只写入和核验候选文档修订。已发布且有效的修订从原目录继承资产及覆盖回执，不重读正文或写向量。并发发布改变目录时，候选修订按稳定 point ID 保留已核验的批次，重新生成目录元数据后再发布。独立构建期间校验目标所有者和 attempt，封存及发布校验目录 revision、mutation watermark 和全部成员可见性。首次从旧物理索引切换时，使用已保存的 canonical 产物构建共享索引。入库阶段遇到未预期的中断时保存可重试状态和实际恢复阶段，并在边界隐藏原始错误。文档详情从已持久化的浏览投影读取计数。

当前知识写入以 `SourceRevision → CanonicalRevision → IndexGeneration` 为唯一数据主线。原件按完整字节 SHA 去重，原始 MinerU ZIP、成员和归一化正文保留在 private artifact store；PostgreSQL 只存归属、引用、校验和、任务和事务元数据，不存正文或向量。`knowledge_generation_catalog` 的映射是唯一发布指针；旧 version/chunk snapshot 表和 `current_version_id` 已由开发态迁移移除，公开 `currentVersionId` 仅表示 canonical revision 的展示 ID。

每个 canonical revision 保存已核验的浏览元数据，库详情用它取得分块数和来源覆盖状态。常规分块浏览先计算筛选、分面和页范围，再从已校验的 manifest 读取该页正文。显式全文搜索仍逐块匹配正文。迁移前发布的修订在首次读取时按 manifest 校验正文并补齐浏览元数据。发布与修订继续核验完整产物。打开 PDF 原件或请求字节范围时，API 通过数据库里的修订和来源定位文件，检查路径归属和大小后按需读取。ETag 使用写入时记录的 SHA-256。

分块列表与原始分块的 `source-view` 共用 `pageSize` 契约，可选 20、50、100、150，默认 20。原始分块按选定的页长计算定位所在的页，并回传实际使用的页长。

PDF 覆盖核验保留全部物理页。原件证明内容流缺失或为空且没有批注的页面可以没有解析块。旧发布记录若只包含漏页缺口，目录按修订读取并校验原件 SHA-256，以同一规则复核这些页。复核结果以不可变原件引用及页号为键在内存中有界缓存。恢复旧版本中断的构建时，API 重新计算完整预期字节，仅复用完全匹配的不可变表示清单。其他缺口和已发布记录仍保留。

Normalizer 按 `content_list_v2 → content_list → middle/layout → derived` 选择权威边界。跨页续表、续段只有在页、bbox、owner/span 标记一致时关联；未解析和歧义记录为缺口。canonical body 保存原始 raw/hash、页或原生位置、父子关系、编辑来源和有效状态。共同的 effective-content 投影供初次入库、编辑、重建、禁用、删除和 rollback 使用；修改后的语义不能继续交付过时的整页或区域像素，未确认的聚合片段不得假装完整正文。

`representation/` 构建结构正文、section/navigation、页面和区域视觉表示，原文通过 measured artifact 引用保存。durable representation manifest 只保存引用和校验信息，不再次内嵌整本文字；共用 loader 在使用前验证所属关系、完整 SHA 和 input digest，再恢复完整正文。清单保持 8 MB metadata 上限，provider/index 分区仍分别限制对象数、输入与请求字节。`source-spans-dual-envelope-v2` 按模型预算将超长表格和公式的检索文本拆成可嵌入片段，所有片段仍引用同一原始块及其页码。完整原文和精确定位继续由 canonical revision 提供。已发布索引保留其构建时的配置和覆盖结果，新配置须经重新发布才能应用到这些索引。仍无法送入模型或索引的输入记录 attributed coverage gap。

文本使用官方 LangChain splitter 与 `cl100k_base`：当前生产 profile 为 1024 token、128 overlap，同时约束 NFD UTF-8 payload 8064 字节和 framing reserve。Markdown header metadata 通过原文跨度对齐，保留原空白、代码、控制字符和字面 special token。完整公式、表头、条件和表格单行不因软预算被拆坏。profile 绑定 parser/normalizer、渲染、splitter/tokenizer、内容投影与 manifest 编码版本。

北京百炼默认使用 `qwen3.7-flash` 生成文本增强、图片描述和编译产物。默认混合索引与文档编译聚类使用 `qwen3.7-text-embedding-flash` 1024 维。查询跟随已发布索引的编码设置，已有索引在重建前保留原编码。历史表示索引合同仍保留 `text-embedding-v4` 2048 维及 `qwen3-vl-embedding` 2560 维。文本重排适配器使用 `qwen3.7-text-rerank`，视觉重排仍使用 `qwen3-vl-rerank`。多语言 BM25 由 Qdrant 提供。

所有文档修订使用同一个 Qdrant collection，两个 dense named vector 和 native text/exact indexes 由一个 Qdrant owner 管理。物理 point ID 由 canonical revision、profile 和 representation ID 派生。创建前后验证 server capability 和完整实际 schema，只恢复带本模块 preparation marker 的自有中断创建。写入采用最多 64 points、8 MiB 请求和跨任务共享的两个 writer，ack 后回读核对 ID、scope、payload 和向量。查询和词频统计限定知识库、profile 和当前授权修订。删除按知识库及目标文档一次精确清理该文档的全部历史点，再以相同条件计数归零。

构建新代时，已有 canonical revision 可以复用当前已发布代中同一 profile 的表示清单。该清单来自 PostgreSQL 发布回执，并在复用前核对版本、所有权及文件摘要。完整匹配的 Qdrant point 可复用向量，复用前核对该代 schema、精确 payload、输入摘要和向量槽位。缺项的分区使用当前云端模型重新计算。新代仍独立写入和回读验证，切换后才对查询可见。

`GenerationCoordinator` 冻结全局 canonical map，保留禁用或此前失败但仍有效的头，独立计算可见成员。每个外部批次前重新检查 operation/attempt、scope 和 high-water mark。cache 只有任务 checkpoint 中绑定的 receipt 才可信，孤立文件不能以自带 hash 获得恢复资格；index 与整套 immutable asset closure 验证后，以同一个 PostgreSQL transaction 发布 catalog 和任务/操作 receipt。明确的 retained-generation rollback 同样经过当前范围和完整 closure 验证，不能复活已删除内容。

同一个 lifespan 只创建一个 ArtifactStore、Service、provider bundle、generation/revision/deletion owner 和 worker。worker 使用同一有界队列做 deletion 优先、UUID 分页恢复及摄取/修订调度，不在 readiness 阶段同步执行全部外部删除。重复的 operation 通知会合并并在当前执行后核对权威非终态，避免 claim 竞争吞掉唤醒。部分启动失败、重复取消和退出通过 AsyncExitStack 完成关闭，engine 最后释放；注入的 provider 保持调用方所有权。

单文档和选中文档批量删除共用删除协调器。PostgreSQL 在受理事务内锁定 catalog，核对库、文档和预期 revision，持久化每个目标的删除回执及批量逐项受理结果，同时关闭目标写入和可见性。整个批次在一次提交后生效。目录、预览、下载及研究授权排除 deleting、delete_failed 和 deleted。知识库实体继续保留，删除全部文档后仍可上传。删除任务与完成回执有独立读取接口，Desktop 使用它展示清理进度和按文档重试。

文档删除保留当前已发布索引代及其不可变清单。检索以授权上下文的文档修订集合约束向量、关键词、精确匹配及融合，关键词统计也应用相同的文档范围。删除与研究请求的边界是 PostgreSQL 提交。研究读取和搜索交付前再次验证上下文，若删除已提交且成员发生变化，返回上下文失效。已完成最后一次授权的响应可能继续送达，已经开始的公开文件流也可能读完。此后的新访问重新经过权限检查。

后台使用文档索引和带范围条件的 JSONB 索引发现目标的历史代、任务和保留空间。排空旧写入后，按库、文档删除共享索引中的全部历史点并精确计数至零。清理前使用持久化产物白名单，完成后验证受管路径和缓存不存在。进程恢复读取回执继续，重复受理复用同一回执。其他文档的 Qdrant 点和受管目录继续由原代服务。外部原件不属于受管清理范围。删除整个知识库的入口仍使用独立的整库清理语义。

新发布和成员变更排除已撤销文档。删除推进 mutation watermark，基于旧快照的写入和发布需重新核对，旧代回滚仍需精确匹配 watermark 与可见性。开发态迁移 `6d10b7fe2063` 只添加查询索引。新删除协议在开发语料上验证，历史文档删除中间状态不作为升级兼容合同。覆盖缺口携带 canonical revision 身份，文档状态由本修订的缺口和原文清单判定。

API 的 [research context](../src/modules/knowledge/research.py) 通过 Agent internal HTTP 为当前 Thread、Run 和工具调用签发有期限的读取句柄。PostgreSQL 固定目录 revision、知识库范围、文档与 source/canonical revision、index generation 与 profile。每次校验复查当前范围和已有删除/可见性 journal。等价索引换代保留原句柄，内容变更或删除使相关句柄失效。到期后仅在宽限期内且精确复验证据成功时签发新句柄。恢复后的目录高水位必须覆盖配置的最低水位，并有完整的已提交 journal 事实。相关回归见 [research context 集成测试](../tests/integration/knowledge/test_research_context.py)。

Agent internal [精确读接口](../src/modules/knowledge/internal_routes.py) 接受句柄和位置、canonical block 引用或印刷页标签。它从已验证的 canonical 产物读取正文、表格、公式和关联证据。正文分块响应使用同次加载的 canonical 表格生成与返回文本相对的源位置偏移，只有原表正文能在分块中唯一匹配时才提供该偏移。浏览分页绑定句柄与查询条件，聚合以 canonical block 为单位。引用图像时从对应 generation 校验表示身份、哈希和 PNG 字节，通过独立响应返回。授权和可见性在读取前后复查。查询图片沿现有附件 owner 复查 Thread 和绑定范围。

[多阶段检索](../src/agent/subagents/knowledge_researcher/retrieval/engine.py) 在已配置的 API 内对固定 generation 并行执行 BM25、文本向量、视觉向量和精确条件召回。BM25 统计按知识库隔离。页、段和区域候选先解析成核对过的 canonical 证据，按分支和重排名次融合，再保留子问题覆盖。分支超时或原文缺失会明确标记部分结果。当前研究子图使用业务 API 提供的发布范围，并读取对应版本的索引与原文。

验证证据由当前 tests 提供：[实际摄取](../tests/integration/knowledge/test_actual_ingestion.py)、[全局发布](../tests/integration/knowledge/test_generation_coordinator.py)、[组合恢复](../tests/integration/knowledge/test_default_ingestion_pipeline.py)、[多模态组合与删除](../tests/integration/knowledge/test_knowledge_e2e.py)、[精确读取](../tests/integration/knowledge/test_knowledge_read_auth.py)、[native Qdrant gate](../tests/compatibility/knowledge/test_generation_qdrant_live.py)。合成 provider + 真实临时 PostgreSQL、真实 Qdrant primitive、云 provider 和原生 Tauri 是不同证据层级。子图交付和全格式原生验收仍待实施。

## Private blob storage

`API_SERVER_DATA_DIR` 是启动时解析的既有 private directory；Tauri development launcher 为每个 app data root 提供该值。snapshot 与 changeset blobs 只能位于版本化的 `workspace-sync` opaque namespace，physical storage 会在 Windows packaged/redirection 情况下解析到与 Workspace target 同 volume 的私有根，以支持 same-volume replace。数据库只保存 opaque key；公开 response、error 和普通日志不得出现 data root、canonical Workspace root 或 resolved blob path。

## Database operation

知识库当前迁移链包含 canonical/source/generation 元数据及旧开发 snapshot retirement。迁移和约束测试在唯一临时 PostgreSQL 数据库执行；真实开发库迁移必须另外核对当前 writer、revision、知识数据归属和非知识业务数据保留。开发语料删除通过业务 deletion coordinator 执行并保留 journal；不得使用独立硬编码表或 collection 清理器。未知来源或未授权数据必须阻止清理，外部原件始终不属于 artifact-store 清理范围。
