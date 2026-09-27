# 聊天附件完整流程 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> 本项目执行约束覆盖上面的通用推荐：用户已授权在当前会话、当前分支执行全部任务，使用 `superpowers:executing-plans`；不启动子代理、创建 worktree、stage 或 commit。每项完成后审查定向 diff，代替通用模板中的提交步骤。

**Goal:** 在现有 Project-bound Thread 接通本地优先的附件上传、持久引用、图片／文档阅读、MarkItDown 文本提取、原件工具处理、历史展示与下载。

**Architecture:** assistant-ui 管理 Composer 和消息，以官方 AttachmentAdapter 连接现有 API Server；API Server 拥有原件、派生 Markdown 与引用事务。Agent 经官方 middleware 和 API-backed BackendProtocol 读取文件，继续使用 Deep Agents 文件工具与现有惰性 E2B。前端在既有 UserFilePart 组合官方 File/Image，不新增附件组件体系。

**Tech Stack:** assistant-ui、React/Next static export、LangGraph SDK、FastAPI/Pydantic、SQLAlchemy/Alembic/PostgreSQL、Microsoft MarkItDown、Python 3.12 标准库、LangChain/Deep Agents/langchain-e2b。

**Spec:** [聊天附件完整流程设计](../specs/2026-09-27-chat-attachments-design.md)，重点为 §5–9 的行为、§11 官方复用审计、§12 兼容门禁与 §13 验收矩阵。

日期：2026-09-27。状态：**已进入实施与验证；未勾选项仍是验收要求，不代表已经通过**。当前实现与证据以 [当前状态](../../status.md) 和 owning tests 为准。

实施裁决：Task 4 使用 Microsoft 官方文档支持的 Docker 部署方式承载同一 MarkItDown Python library，复用 API 的 Dockerfile/lock。Windows 原生 subprocess 本身不能证明离线、内存和临时磁盘硬限制；不自研沙箱。见 [ADR 0016](../../architecture/adr/0016-use-local-chat-attachments.md)。Task 2 的 schema 单测实际名为 `test_attachment_schemas.py`，避免与 Knowledge 的 pytest 模块同名。

## 本轮交付核对

下表记录已落地内容与验收差额，原有步骤保留为完整要求，不能将尚未运行的每个矩阵项批量勾选。

| Task | 当前结果 | 证据或剩余项 |
| --- | --- | --- |
| 1 | 官方契约已接通 | 真实 converter/runtime、官方 binary tools、Chrome file-only/history 和真实 WebView 主/编辑 Composer；OS 输入矩阵仍未全覆盖 |
| 2–3 | API 存储、迁移、生命周期已落地 | 原件 hash/不可变键、seal/claim/cancel/TTL、并发恢复与真实临时 PostgreSQL；额外 multipart 超限在 spool 前拒绝 |
| 4–5 | 通用提取与持久任务已落地 | MarkItDown 0.1.8、8 类转换/拒绝与混合 PDF/公式局限样本、实际 Docker 资源/离线/清理、lease/retry/recovery；失败保留原件 |
| 6 | 生成契约/客户端已落地 | API/Agent OpenAPI export、datamodel-code-generator、openapi-typescript/Ajv drift checks 通过 |
| 7–8 | 官方 mount/middleware 已接通 | 真实 HTTP→官方 read_file；真实 create_deep_agent 顺序；媒体结果有预算；Office 提取等待共用 10 秒上限；未知模型不伪造媒体支持 |
| 9 | 既有 E2B 原件路线已接通 | generation/hash 校验、被脚本改动后的恢复、partial upload 阻止执行；真实 E2B 原件 round-trip。准备原件与已就绪派生 Markdown，保持独立路径并限制合计预算；派生副本有确定性测试 |
| 10–11 | 主/编辑 Composer 与历史展示已接通 | 单一 runtime、选择器 owner、上传中切换取消、官方 ID/send、编辑文件粘贴、按需文档下载和 Blob 清理。标准 XHR 上报实际字节进度，100% 后仍等待 API finalize；真实 Windows 多选与取消通过 |
| 12 | 跨服务与真实联合主链通过 | API 自有临时 PostgreSQL + 独立 Agent HTTP；另外真实 Tauri TXT/DOCX 联合链。Playwright attachment API double 不冒充真实后端 |
| 13 | 真实媒体/E2B/native 主链通过，矩阵未全完成 | GPT-5.4 Nano PNG/PDF、E2B；native picker/TXT/DOCX/download/正常 Agent 关闭恢复通过；其余 OS 输入、完整 app 重启与硬杀限制见原生清单 |
| 14 | 已运行回归并同步文档，完整门禁未全绿 | Jest 96 suites/439 tests、类型/生成/静态构建/文档检查通过；完整 API/Agent/ESLint/format/Playwright 有既有或范围外失败，不据此修改无关用户工作 |

原生证据与反例见 [验收清单](../../../apps/desktop/tests/e2e/chat-attachments-tauri-checklist.md)。已实现主链不等于全部验收或生产安装完成；未迁移日常数据库、未 stage/commit。

## Global Constraints

- 先阅读根与所改 unit 的 AGENTS.md、当前架构／测试说明；当前 source/config/tests 高于 spec/plan。保留全部无关 tracked/untracked 工作，包括现有 Composer references、Thread、MyAssistant 与测试夹具改动。
- Frontend 只呈现并提交意图；API 拥有业务存储；Agent 拥有 Thread/run/checkpoint；Tauri 保持 lifecycle/connection。跨 unit 只走明确 HTTP/SDK，不 import 其他 unit 或读取其私有文件。
- 保持唯一 `MyAssistant.tsx` runtime，显式注册 `adapters.attachments`；不创建第二 runtime、附件 store、消息 converter、文件工具、解析器或通用任务框架。
- 复用现有 `attachment.aui.tsx`、`file.tsx`、`image.tsx` 和 `thread.aui.tsx` 的 `UserFilePart`。不创建 `components/chat/attachments/`、`message-attachment-part.tsx`、额外 `lib/attachments/` 包装目录。
- 本地输入持久态为官方 `FileMessagePart`：`sourceType: "id"`，`data` 是 opaque attachment ID；不是厂商 file_id。上传消息不持久化原件 base64、Blob URL、临时端口 URL 或凭据。官方多模态 ToolMessage 可能保存 bytes，必须测量与限额。
- 原件私有根固定 `API_SERVER_DATA_DIR/attachments`；原件挂载 `/attachments/{id}/original/{safe_name}`，派生挂载 `/attachments/{id}/derived/{extraction_id}/content.md`。E2B 输入副本位于 `/workspace` 外。
- 采用 spec 的初始预算提案作为待验收默认：每消息 10 个附件、每文件 50 MiB、原件合计 100 MiB；无引用且未 seal 的临时上传 24 小时后可清理。API Settings 是唯一值来源；模型预算另算，不把这些值称为 provider 限额。
- 原件 uploading → ready → sealed → referenced，另有 failed/cancelled。sealed 不确定发送及 referenced 不按 TTL 删除；claim 以 `(thread_id, message_id, attachment_id)` 幂等，不虚构数据库与 checkpoint 的原子事务。
- MarkItDown 仅进入 API Server 独立依赖／lock，使用官方 Python library 和必要 `pdf,docx,pptx,xlsx,xls` extras；不默认 OCR、LLM 图片描述、Azure、插件、音视频扩展或任意归档转换。
- 图片继续直接阅读；工具可处理原件；聊天附件不自动进入 Knowledge/MinerU/Qdrant，不 import knowledge 私有 store/worker，不改变其解析策略。
- 初始兼容基线来自 spec：React adapter 0.15.22、react-langchain 0.0.33、Core 0.3.21、react-lexical 0.2.15；deepagents 0.7.18、langchain 1.4.2、langchain-core 1.6.4、langgraph 1.2.11、langchain-e2b 0.0.6。执行前核对 lock；现有 E2B override 不自动删除或扩大。
- API/Agent 使用各自 Python 3.12.10 环境；Desktop 使用 pnpm。不新建根 Python environment；API Windows Selector loop 不为附件改成 Proactor。
- 测试只用合成文件、pytest 临时存储和唯一临时 PostgreSQL。沿用 `API_SERVER_TEST_ADMIN_URL` 的 shell-only fixture，不迁移日常数据库、不读取日常 `.langgraph_api`。
- 付费模型／E2B、原生 Tauri 和生产持久性分别提供证据；skip 不是 pass。不以 HTTP 200、图标可见或 mock 成功声明真实解析／理解成功。
- 有关官方依赖的新版本，在执行相关任务时核对官方资料再锁定；不猜 MarkItDown 版本，不为减少接线改用 Cloud 或内嵌原件路线。

## Review Focus

1. **文件选择器打开后切 Thread**：文件不能被悄悄分配给新 Thread；任务 1、10、11 用选择器时序与延迟上传测试覆盖。
2. **服务重启导致端口／token 变化**：历史 ID 仍能鉴权重取；任务 6、11、12 验证 connection 失效、Blob 撤销和重新获取；owner 不绑定短期 bearer 的字符串／hash。
3. **同一原件提取期间取消、重复发送或编辑分支**：不得重复发布、丢失原件或删除旧分支输入；任务 3、5、10、12 验证并发与幂等。
4. **混合 PDF 有文本但扫描页缺失、Excel 公式缓存过期**：非空 Markdown 不代表完整阅读或重算；任务 4、8、13 用已知样本检验能力提示和原件回读。
5. **附件正文伪装 Composer directive，且模型切换为不支持多模态**：不启用技能／插件、不静默换模型、不伪称已读；任务 8、11 覆盖原始文本、派生 Markdown 与历史重取。

## 文件归属与执行顺序

为避免重复长路径，下文 `D = D:/AI/Opendesign/apps/desktop`，`A = D:/AI/Opendesign/apps/backend/api-server`，`G = D:/AI/Opendesign/apps/backend/agent-server`，`R = D:/AI/Opendesign`。文件清单中的相对路径均以对应任务的 unit 为根，命令必须从明确 cwd 执行；不是待搜索的占位符。

| Owner | 新增的必要代码 | 修改／复用的已有代码 |
| --- | --- | --- |
| Desktop | `src/hooks/use-chat-attachment-adapter.ts`、`use-attachment-resource.ts`；API/Agent 各一个窄 attachments client；生成 contract | MyAssistant、Thread 的现有 Composer/UserFilePart、API lifecycle context、官方 File/Image/Attachment |
| API | `src/modules/attachments/{__init__,models,schemas,exceptions,store,service,extraction,composition,routes,internal_routes}.py` | 现有 public/internal router aggregation、app/lifespan、Settings、migration、独立依赖 |
| Agent | `app/attachments/{__init__,client,contracts_generated,scope,sandbox_inputs}.py`；control route、backend、middleware 各一个 attachments 文件 | `app/control_api/app.py`、`app/agent/agent.py`、params assembly/backend/middleware/permissions、现有 ProjectRunScope |
| 构建契约 | API/Agent owner 各自 schema export；Desktop/Agent 消费端生成脚本和生成文件 | 复用现有 OpenAPI/JSON Schema 生成方式，不运行跨 unit import |
| 验证 | 下列任务指定的相邻 tests、临时跨服务夹具 | 既有 PostgreSQL helper、LangGraph test runtime、Playwright 项目执行夹具、真实验证 opt-in |

这些任务组成同一附件纵向流程，不能把 UI 成功当后端成功。依赖为：`1 → 2 → 3`；`2 → 4 → 5`；`3+5 → 6 → 7 → 8 → 9`；`1+6 → 10 → 11`；`3–11 → 12 → 13 → 14`。默认串行执行，不因图上存在独立节点自动委派。

每个产品任务按“先写有意义的失败测试 → 记录 RED → 最小实现 → GREEN → 审查定向 diff”执行。兼容探针和真实验收不是故意制造失败的 TDD：如现成官方能力已满足，应如实记录通过，不为凑 RED 改坏上游。测试代码块只展示关键断言，局部 fixture 在对应测试文件定义，不增加生产测试接口。

接口约定：Python 数据库 service、HTTP client、scope resolver 与 sandbox preparation 方法使用 `async def`，下文箭头表示 await 后的结果；store、纯能力检查和子进程内转换是同步函数。TypeScript client 的结果是对应生成类型的 Promise；signal/progress 是本地调用选项，不进入 HTTP authority。构建脚本输出的类型不能手改。

## 实施任务

### Task 1: 关闭官方 runtime、Lexical 与 backend 接缝的兼容门禁

**Files — D/G:**
- Create D: `src/components/__tests__/attachment-runtime-contract.test.tsx`、`src/components/assistant-ui/elements/__tests__/attachment-input-contract.test.tsx`。
- Create G: `tests/agent/test_attachment_framework_contract.py`。
- Read: D 官方安装包的 AttachmentAdapter/useStreamRuntime/converter，G 已安装 BackendProtocol/FilesystemMiddleware；现有 `test_e2b_backend_contract.py`。

**Interfaces:** 消费当前安装包真实公开 API；产出可重复执行的 contract tests 和所测版本记录，无新生产 API。

- [ ] **Step 1 — 写契约探针。** 测试 `file_id_survives_send_reload_and_edit`，在真实 useStreamRuntime/converter 组合中用可控 HTTP fixture 验证发送一次、ID/MIME/name 不变、reload 后走 File Parts。`explicit_attachment_adapter_enables_capability` 验证显式注册；不以 context-only 注册通过代替。
  ```ts
  expect(submittedFile).toMatchObject({ type: "file", source_type: "id", id: fileId });
  expect(submitCalls).toHaveLength(1);
  expect(reloadedFile).toMatchObject({ sourceType: "id", data: fileId });
  ```
- [ ] **Step 2 — 验证输入公开接口。** 测试文件选择器打开期间 A→B、纯文件／混合文本粘贴、纯附件发送、上传中 Cancel；验证 `clipboardData.files` 进入 `aui.composer.addAttachment` 一次，文本一次。确认能够在公开事件时序捕获原 owner，不能假设 native picker 的返回总发生在原 Thread。
- [ ] **Step 3 — 验证 backend contract。** 使用真实官方 FilesystemMiddleware 与内存 IO double，测试分页及 binary ReadResult、图片／PDF tool block、CompositeBackend prefix 保持；不自写模拟 read_file 工具。测试 `test_binary_read_uses_official_tool_conversion` 断言标准 block 类型与已知 bytes 的 hash。
- [ ] **Step 4 — 运行。** D: `pnpm test -- --runInBand src/components/__tests__/attachment-runtime-contract.test.tsx src/components/assistant-ui/elements/__tests__/attachment-input-contract.test.tsx`；G: `uv run python -m pytest -q tests/agent/test_attachment_framework_contract.py tests/agent/test_e2b_backend_contract.py`。预期全部通过；任一公开接口缺口记录准确失败，暂停依赖任务，采用官方兼容版本方案经评审处理，不新增私有兼容层。
- [ ] **Step 5 — 审查。** 仅保留有回归价值的 probes；不从 node_modules 私有导出构建生产依赖，不改包源码、不覆盖当前 Thread。Task 12/13 仍须验证浏览器与真实 WebView 时序。

### Task 2: 建立 API 附件记录与不可变本地对象存储

**Files — A:**
- Create: `src/modules/attachments/{__init__,models,schemas,exceptions,store}.py`（大括号为同目录文件逐个展开，下同）。
- Create: `migrations/versions/0007_create_chat_attachments.py`；执行时先确认 head 仍是 `0006`，若已有其他迁移占用，按实际 head 重新生成唯一 revision，不能覆盖。
- Modify: `src/infrastructure/config/settings.py`、`migrations/env.py`（仅补 model metadata import）。
- Test: `tests/unit/modules/attachments/{test_store,test_schemas}.py`，`tests/integration/test_attachment_models.py`。

**Interfaces:** `schemas.py` 定义唯一 Pydantic authority：`AttachmentScope`（稳定 logical principal、Project UUID、binding version、Thread UUID）、`UploadRequest`、`AttachmentView`、`AttachmentPolicy`、`ExtractionView`、`ClaimRequest`、`AttachmentDirectory`。消息 ID 使用非空 `str`，不假设 LangChain ID 一定是 UUID。`store.py` 提供 `AttachmentStore.put(attachment_id: UUID, source: BinaryIO, *, max_bytes: int) -> StoredObject`、`open_verified(object_key: str, *, sha256: str) -> BinaryIO`；`StoredObject` 是 API 私有 locator/size/hash，不进入 public DTO。

- [ ] **Step 1 — 写失败测试。** `test_policy_defaults_and_exact_boundaries`、`test_store_rejects_escape_and_never_overwrites`、`test_migration_preserves_existing_projects_and_knowledge`。覆盖中文／同名、Windows 保留名、路径分隔符、伪 MIME、零字节；零字节可保存为原件，但不能伪造非空阅读结果。
  ```python
  assert policy.max_files_per_message == 10
  assert policy.max_file_bytes == 50 * 1024 * 1024
  assert policy.max_message_bytes == 100 * 1024 * 1024
  assert stored_a.object_key != stored_b.object_key  # 同名不同 ID
  ```
- [ ] **Step 2 — 跑 RED。** A: `uv run --frozen pytest tests/unit/modules/attachments/test_store.py tests/unit/modules/attachments/test_schemas.py tests/integration/test_attachment_models.py -q`。新 owner 尚不存在时应失败；PostgreSQL 缺配置造成 skip 需单独记录。
- [ ] **Step 3 — 实现 authority 与私有 store。** 用现有 Base、Pydantic、SQLAlchemy、Alembic；附件、message reference、extraction 三种记录分别约束唯一键。大小/hash 为服务端实际测量，客户端 MIME 仅提示；无法验证的二进制保持 octet-stream/tool-only，不假称可直接阅读。用标准库有界复制、临时文件和原子发布，不导入 Knowledge store。
- [ ] **Step 4 — 跑 GREEN。** 同 Step 2；临时 PostgreSQL 验证唯一约束、FK 与 upgrade，旧表数据仍在；单元验证越界 1 byte 拒绝、写失败不发布。测试直接构造阈值输入，无须提交大 binary fixture。
- [ ] **Step 5 — 审查。** schema 不泄露 object_key、host path、bearer；文件名只是显示字段。迁移只运行在 `tests/conftest.py` 提供的唯一临时数据库。

### Task 3: 接通上传、封存、引用、下载与有限清理事务

**Files — A:**
- Create: `src/modules/attachments/{service,routes,internal_routes,composition}.py`。
- Modify: `src/interfaces/api/v1/__init__.py`、`src/interfaces/api/internal/v1/__init__.py`、`src/infrastructure/app_factory.py`；按需扩展现有明确 CORS methods。
- Test: `tests/integration/{test_attachment_api,test_attachment_lifecycle,test_attachment_recovery}.py`。

**Interfaces:** `AttachmentService.create_upload(scope: AttachmentScope, request: UploadRequest) -> AttachmentView`、`finalize(attachment_id: UUID, source: BinaryIO) -> AttachmentView`、`seal(attachment_id: UUID) -> AttachmentView`、`claim(scope: AttachmentScope, request: ClaimRequest) -> tuple[AttachmentView, ...]`、`remove(attachment_id: UUID) -> None`、`cleanup_unsealed(now: datetime) -> int`。方法均在授权 service context 中调用，不能仅凭 UUID 访问。原件公共 GET/PUT、metadata GET/DELETE、seal POST 沿 spec；internal 前缀 `/api/internal/v1/attachments`，提供 uploads POST、claims POST、directory GET 与受保护 content GET。

- [ ] **Step 1 — 写失败测试。** `test_seal_remove_claim_races`、`test_claim_checks_message_aggregate_budget`、`test_uncertain_sealed_upload_survives_cleanup`、`test_content_requires_correct_principal`、`test_failed_finalize_never_becomes_ready`。
  ```python
  assert duplicate_claim.reference_count == 1
  assert sealed_after_25h.exists and referenced_after_restart.exists
  assert active_upload_after_25h.exists  # 活动 lease
  assert expired_unsealed_removed is True
  ```
- [ ] **Step 2 — 跑 RED。** A: `uv run --frozen pytest tests/integration/test_attachment_api.py tests/integration/test_attachment_lifecycle.py tests/integration/test_attachment_recovery.py -q`。
- [ ] **Step 3 — 实现薄 routes 与事务。** FastAPI UploadFile 消费 multipart；下载使用 FileResponse/StreamingResponse；三个 principal 不混用。composition 注入 Project availability/binding 校验 port，module 不直接 import projects。上传 actual bytes 限额与最终 hash 校验、封存/claim/remove 使用同一行锁；claim 检查整条消息数量和总大小。DELETE 只撤销可回收未封存记录，sealed/claimed 不确定项保留并返回安全 conflict。
- [ ] **Step 4 — 实现故障恢复。** 文件发布后 DB 提交前崩溃、DB 状态先写后内容丢失都不能返回 ready；清理只触及确定未 seal、无 reference、lease 失效且超过 24h 的对象。当前时间由 service 注入，测试不睡 24h。短期 token 轮换不改变稳定 logical principal。
- [ ] **Step 5 — 跑 GREEN 并审查。** 同 Step 2，必须真实 PostgreSQL 全部通过；并发多次运行无错误删除。API 只接受 Agent 登记的 scope，public 请求不能自行声明可信 Thread；原件完整性失败保留历史 ID 并报安全错误。

### Task 4: 验证并接入官方 MarkItDown 的本地转换边界

**Files — A:**
- Create: `src/modules/attachments/extraction.py`、`tests/unit/modules/attachments/{test_markitdown_conversion,test_extraction_process}.py`、`tests/fixtures/attachments/README.md` 与该目录的合成样本。
- Modify: `pyproject.toml`、`uv.lock`、`src/infrastructure/config/settings.py`。

**Interfaces:** `extract_document(source: BinaryIO, *, filename: str, mime_type: str) -> str` 只调用官方 MarkItDown stream API；`run_extraction_process(input_path: Path, output_path: Path, *, filename: str, mime_type: str, timeout_seconds: float) -> None` 是 API 私有执行函数，仅父进程传入经 store 验证的路径；不作为 HTTP/Agent tool。转换内容通过临时文件交付，错误映射到 Task 2 authority。

- [ ] **Step 1 — 固定依赖并建立真实样本测试。** 从官方发行记录选择与当前 Python/依赖兼容的稳定 MarkItDown，精确锁定版本及必要 extras。`test_real_conversion_matrix` 覆盖 DOCX/PPTX/XLSX/XLS/文本 PDF/HTML/EPUB 的已知中文和表格值；样本 README 写生成方式与 hash。没有真实 XLS 支持证据就不能在 capability 声明已支持。
- [ ] **Step 2 — 跑初始测试。** A: `uv run --frozen pytest tests/unit/modules/attachments/test_markitdown_conversion.py tests/unit/modules/attachments/test_extraction_process.py -q`。库接口／extras 不兼容是门禁失败，不写备用 parser。
- [ ] **Step 3 — 实现单次转换。** 一个 `MarkItDown(enable_plugins=False)`，调用 `convert_stream` 与锁定版本的官方格式提示／结果字段；UTF-8 文本不强制转换；禁止按任意 URI/path 调用宽泛 convert。无 OCR、LLM、Azure、宏、语音或通用 ZIP 执行。
- [ ] **Step 4 — 验证受限执行。** 固定当前 API Python 与本模块入口，标准库 `subprocess.run(shell=False, timeout=...)` 在线程中执行；最小环境，不继承 provider credentials，Windows 隐藏窗口。测试 `test_timeout_reaps_child_before_failure`、`test_child_has_no_provider_secrets`；检查实际 PID 已结束，不能只断言父请求超时。
  ```python
  assert timeout_error.category == "EXTRACTION_TIMEOUT"
  assert child_is_alive is False
  assert original_sha256_after == original_sha256_before
  assert "扫描图像中的已知标记" not in scan_markdown  # 未开启 OCR，不假称识别成功
  ```
- [ ] **Step 5 — 关闭平台约束门禁。** 在实际 Windows Selector/Python 环境证明 spec 要求的离线、内存、解包、输出、临时磁盘预算。`subprocess` 只提供调用／超时，不自动限制网络和内存；不能以 mock 网络调用或转换结束后检查输出大小代替硬资源约束。先检查可复用的成熟部署机制；若无法满足，提交明确的 spec 决策缺口并暂停任务 5 的产品启用，禁止自研沙箱或静默降低要求。原件传输等独立任务可继续。
- [ ] **Step 6 — 跑 GREEN 并审查。** 同 Step 2，加 `uv lock --check`。记录扫描／混合 PDF 与 Excel 公式缓存限制；不把非空结果当无损，不把缺依赖错误当“不支持原件上传”。这一步不调用付费服务。

### Task 5: 保存派生文件并实现按需提取、幂等缓存和重启恢复

**Files — A:** Modify `src/modules/attachments/{extraction,service,schemas,internal_routes,composition}.py` 与 `src/infrastructure/app_factory.py` 的既有 lifespan；Test `tests/integration/{test_attachment_extraction,test_attachment_extraction_recovery}.py`。

**Interfaces:** `ExtractionService.ensure(scope: AttachmentScope, attachment_id: UUID) -> ExtractionView`、`get(scope: AttachmentScope, extraction_id: UUID) -> ExtractionView`、`recover_pending() -> int`、`stop() -> None`。`ExtractionView.status` 的 authority 值固定为 `not_requested/pending/running/ready/empty/failed/unsupported`；成功才有 extraction ID 对应的可读派生路径。内部 `POST /attachments/{id}/extractions`、`GET /attachments/{id}/extractions/{extraction_id}` 与 `/content`（均在 internal 前缀下）读取状态／Markdown。

- [ ] **Step 1 — 写失败测试。** `test_duplicate_ensure_shares_job`、`test_version_or_profile_change_creates_new_result`、`test_restart_does_not_publish_partial_output`、`test_failed_conversion_preserves_original`、`test_caller_cancel_does_not_delete_shared_job`。
  ```python
  assert first.extraction_id == concurrent.extraction_id
  assert converter_calls == 1
  assert changed_profile.extraction_id != first.extraction_id
  assert markdown_before_publish.status_code == 409
  assert original_download_after_failure.status_code == 200
  ```
- [ ] **Step 2 — 跑 RED。** A: `uv run --frozen pytest tests/integration/test_attachment_extraction.py tests/integration/test_attachment_extraction_recovery.py -q`。
- [ ] **Step 3 — 实现任务与缓存。** DB 唯一键含 scope/attachment/source hash/version/profile；claim 与发布有事务保护，有限 background tasks 由现有 lifespan 管理。只有 Task 4 返回的完整输出经 hash/预算验证后才原子发布为 ready；空结果单列 empty，不生成假 Markdown。并发限制从 Settings 注入，用户不能传任意转换 profile。
- [ ] **Step 4 — 实现恢复与读取。** 重启核实 pending/running 与临时产物，按同一键有界重试，拒绝旧 worker 的过期发布；不使用内存队列作为唯一事实源。已发布文件随原件保留，失败临时输出可清理。GET/download 不触发提取；由 Agent ensure 触发，不自动开启新的 model run。
- [ ] **Step 5 — 跑 GREEN 并审查。** 同 Step 2；模拟每个发布边界崩溃、原件损坏、磁盘不足和跨 scope ID；验证无 Knowledge 调用／写入。没有通用 worker、broker、conversion registry 或独立 MCP。

### Task 6: 生成跨服务契约，接通 Agent scope 与前后端窄 HTTP client

**Files — A:** Create `scripts/export_attachments_openapi.py`，生成 `schema/attachments-public.openapi.json`、`schema/attachments-internal.openapi.json`。

**Files — G:** Create `app/attachments/{__init__,scope,client}.py`、生成 `contracts_generated.py`；`app/control_api/attachments.py`；`scripts/export_attachment_control_openapi.py`、`scripts/generate_attachment_contracts.py`；生成 `schema/attachment-control.openapi.json`；Modify `app/control_api/app.py`、`pyproject.toml`、`uv.lock`（仅生成工具所需 dev dependency）。Test `tests/agent/test_attachment_scope.py`、`test_attachment_client.py`、`test_attachment_control_api.py`。

**Files — D:** Create `scripts/generate-attachment-contracts.mjs`、`src/lib/api-server/attachments-client.ts`、`src/lib/agent-server/attachments-client.ts`，在两目录各生成 `attachments-contract.generated.ts`／`attachments.schema.generated.json`；Modify `package.json` 增加 generate/check scripts。Test 两目录相邻 `__tests__/attachments-client.test.ts`。

**Interfaces:** G `resolve_attachment_scope(thread_id: UUID) -> AttachmentScope` 读取真实 Thread metadata 与现有 runtime-binding；G `AttachmentClient` 提供 `create_upload(scope, request)`、`claim(scope, request)`、`metadata(scope,id)`、`download(scope,id)`、`directory(scope)`、`ensure_extraction(scope,id)`、`extraction_status(scope,id,extraction_id)`。参数/结果取生成类型；bytes 用有界 HTTP 流。Agent UI routes 为 `POST /attachments/uploads`、`GET /attachments/capabilities`，Pydantic 请求/响应 authority 定义在控制 route。D `AttachmentsClient.upload(id, file, {signal,onProgress})`、`metadata(id)`、`download(id,{signal})`、`seal(id,{signal})`、`remove(id)`；`AttachmentControlClient.createUpload(threadId, request)`／`capabilities(threadId, selection)`。public client 不持有 internal token。

- [ ] **Step 1 — 写失败测试。** 伪造 Thread/binding、未授权 public→internal、过期 connection、非 JSON/错误字段、超大响应、请求取消；`test_restart_rotates_connection_not_logical_owner` 验证重启后仍能读取原件。
- [ ] **Step 2 — 生成 authority。** API 从真实 routers/Pydantic 导出 public/internal 两份，public OpenAPI 不收录 internal routes；Agent 控制 contract 从自己的 Pydantic 导出，不复制 API 数据结构。Desktop 使用已有 openapi-typescript/JSON Schema/Ajv；Agent 使用 Pydantic 官方文档列出的 datamodel-code-generator 生成模型，不手写第二份 schema。生成脚本仅调用成熟生成器，支持 `--check`；构建时读取其他 unit 的 schema 文件允许，生产 runtime 禁止跨 unit import。
- [ ] **Step 3 — 跑 RED。** G: `uv run python -m pytest -q tests/agent/test_attachment_scope.py tests/agent/test_attachment_client.py tests/agent/test_attachment_control_api.py`；D: `pnpm test -- --runInBand src/lib/api-server/__tests__/attachments-client.test.ts src/lib/agent-server/__tests__/attachments-client.test.ts`。
- [ ] **Step 4 — 实现窄 HTTP 接线。** 复用现有 API/Agent connection、principal、timeout/error 边界和 httpx/fetch/XHR；本次不重构通用 transport。scope 不取客户端 Project 为真，查询现有 Thread authority；control route 不创建第二份 Thread。model capability DTO 由 Task 8 的同一检查函数填充，之前保持 unknown/tool-only。
- [ ] **Step 5 — 跑 GREEN 与生成检查。** 同 Step 3；A: `uv run --frozen python scripts/export_attachments_openapi.py --check`；G: `uv run python scripts/export_attachment_control_openapi.py --check`、`uv run python scripts/generate_attachment_contracts.py --check`；D: `pnpm run check:attachment-contracts`。首次生成在这些脚本省略 `--check`，只写列出的产物。
- [ ] **Step 6 — 审查。** 错误包含安全 category，不暴露 response body、raw path、token；owner authority 增字段后的消费者 drift 检查必须失败。参考 [FastAPI SDK 生成](https://fastapi.tiangolo.com/advanced/generate-clients/)、[Pydantic 代码生成](https://docs.pydantic.dev/latest/integrations/datamodel_code_generator/)，不是自研 schema compiler。

### Task 7: 将原件与派生 Markdown 挂到官方只读 BackendProtocol

**Files — G:** Create `app/agent/params/backend/attachments.py`；Modify `app/agent/params/backend/factory.py`、`app/agent/params/assembly.py`、`app/agent/agent.py`、`app/agent/params/permissions/factory.py`、`app/agent/params/middleware/approval/normalizer.py`；Test `tests/agent/test_attachment_backend.py`、现有 `tests/agent/test_params.py`。

**Interfaces:** `AttachmentBackend(BackendProtocol)` 消费 `AttachmentClient` 与 immutable `AttachmentScope`，使用官方 ls/read/glob/grep/download_files 及 async 对应签名和结果类型。`create_backend_param`／`assemble_agent_params` 新增可选 `attachment_backend: BackendProtocol | None = None` keyword；缺省不影响现有 callers。`/attachments/` 为 CompositeBackend 独立只读 route，不新建工具。

- [ ] **Step 1 — 写失败测试。** `test_attachment_read_is_paginated_without_e2b`、`test_original_and_derived_names_do_not_collide`、`test_all_mutations_are_denied`、`test_foreign_scope_and_traversal_are_rejected`；读取输出必须经过真实官方 FilesystemMiddleware。
  ```python
  assert execution_scope.started is False
  assert original_path != derived_path
  assert write_result.error is not None
  assert "原件第 2 行" in paged_tool_result
  ```
- [ ] **Step 2 — 跑 RED。** G: `uv run python -m pytest -q tests/agent/test_attachment_backend.py tests/agent/test_params.py`。
- [ ] **Step 3 — 实现 adapter。** 按 API 权威目录映射 original/derived 路径；利用官方分页／内容／搜索辅助函数和标准库路径语义，二进制由官方 FileData/ReadResult 表示。缺失、未发布派生、损坏返回官方结构化错误，不伪造空文件；请求有界，不把整份文档塞 checkpoint。
- [ ] **Step 4 — 装配与权限。** 真实 scope 由 agent 入口经 assembly 注入，不建立全局“当前 Thread”。挂载同步进入 `is_local_backend_path` 和权限/normalizer 规则；官方 FilesystemPermission 精确允许 read，仍通过当前审批 gate。根目录聚合不能意外初始化 E2B；若官方 CompositeBackend 会访问惰性默认 backend，测试明确锁定无需 workspace 的 `/attachments/` 操作。
- [ ] **Step 5 — 跑 GREEN 并审查。** 同 Step 2；扩展 Task 1 二进制测试。搜索只读已授权文本，binary 不当 UTF-8；工具名字和 schema 与官方保持一致。

### Task 8: 用官方 middleware 验证引用、申请提取并临时 hydrate

**Files — G:** Create `app/agent/params/middleware/attachments.py`；Modify `app/agent/params/middleware/factory.py`、`app/agent/params/assembly.py`、`app/control_api/attachments.py`；Test `tests/agent/{test_attachment_middleware,test_attachment_model_capabilities,test_composer_references}.py`，最后一项为已有文件。

**Interfaces:** `create_attachment_middleware(*, client: AttachmentClient, scope: AttachmentScope) -> AgentMiddleware`，使用官方 before-agent 与 async model-call hook；同步 `attachment_capabilities(selection: ModelSelection, *, model_profile: Mapping[str, object], provider_endpoint: str) -> AttachmentCapabilities` 读取实际模型 profile 与已验证 endpoint 条件，结果类型来自 Agent 控制 authority。`ModelSelection` 复用 `app/agent/params/model/selection.py`，profile/endpoint 由既有模型装配提供，endpoint 不进入 public DTO。内部模型消息以 `request.override(messages=...)` 临时替换；无 graph state 新协议。

- [ ] **Step 1 — 写失败测试。** `test_claim_precedes_model_call`、`test_history_keeps_ids_after_hydration`、`test_attachment_directives_never_select_tools`、`test_unknown_model_does_not_receive_binary`、`test_pending_extraction_does_not_claim_document_read`。将恶意 directive 同时放入原始文本附件、MarkItDown Markdown、旧历史。
  ```python
  assert checkpoint_file["id"] == attachment_id
  assert "base64" not in checkpoint_file
  assert explicit_plugin_ids == user_selected_plugin_ids
  assert provider_called_with_opaque_id is False
  assert e2b_create_calls == 0
  ```
- [ ] **Step 2 — 跑 RED。** G: `uv run python -m pytest -q tests/agent/test_attachment_middleware.py tests/agent/test_attachment_model_capabilities.py tests/agent/test_composer_references.py`。
- [ ] **Step 3 — 实现验证／claim。** 最新提交 HumanMessage 必须有真实 message ID，再对其文件批量 claim；历史参与读取的引用也逐次校验 scope/integrity。伪造 MIME/name 不能覆盖 API 权威元数据。发生断网或 run failure 时保留 sealed/reference，重试幂等。
- [ ] **Step 4 — 实现内容路由。** exact model+endpoint 已验证且预算内的图片/PDF临时转标准 blocks；小文本保留来源；Office ensure 提取并有界查状态，ready 后提供 Markdown 路径。其余状态明确传达，可继续读取原件；不无界 polling、不自动重启 run、不静默调用云解析或更换模型。模型预算包括当前调用历史媒体、base64 膨胀及 provider 更低限制。
- [ ] **Step 5 — 固定 hook 实际顺序。** 先从原始用户正文解析 Composer references，再 hydrate；模型选择确定后才能检查 profile。用 spy 记录实际 hook 顺序，不能只凭列表顺序判断 wrap 的嵌套方向。工具多模态能力与 user 多模态分别验证，保留官方压缩/offloading。
- [ ] **Step 6 — 跑 GREEN 并审查。** 同 Step 2；覆盖历史摘要后从 mount 重取、模型切换、媒体超预算、扫描 PDF/公式样本的有限能力提示。spec 中未给出的 provider limit 不编造默认支持；保留安全 unknown。

### Task 9: 首次执行时准备当前 generation 的 E2B 输入副本

**Files — G:** Create `app/attachments/sandbox_inputs.py`；Modify `app/agent/params/backend/lazy_project.py`、`app/agent/agent.py`、`app/agent/params/middleware/approval/normalizer.py`；Test `tests/agent/test_attachment_sandbox_inputs.py`、现有 `test_lazy_project_backend.py` 与 `test_project_session_middleware.py`。

**Interfaces:** `prepare_attachment_inputs(*, client: AttachmentClient, scope: AttachmentScope, backend: SandboxBackendProtocol, generation: int, attachment_ids: Sequence[UUID]) -> None`；在现有 session/generation 已准备且授权执行即将发生时调用官方 `aupload_files()`。缓存完成标记必须含 attachment hash + generation，仅在当前 run/session 内存在，不是持久原件 owner。

- [ ] **Step 1 — 写失败测试。** `test_first_execute_prepares_inputs_once`、`test_generation_change_reuploads`、`test_partial_upload_prevents_execute`、`test_workspace_changeset_excludes_attachment_inputs`、`test_script_receives_original_workbook_not_markdown`。
  ```python
  assert all(path.startswith("/attachments/") for path, _ in uploaded)
  assert not any(path.startswith("/workspace/") for path, _ in uploaded)
  assert execute_calls_after_failed_upload == 0
  assert generation_2_upload_count == len(required_inputs)
  ```
- [ ] **Step 2 — 跑 RED。** G: `uv run python -m pytest -q tests/agent/test_attachment_sandbox_inputs.py tests/agent/test_lazy_project_backend.py tests/agent/test_project_session_middleware.py`。
- [ ] **Step 3 — 实现副本准备。** 使用当前 session.managed.backend，保持已有 factory/lock、offline/online profile、审批恢复与 reconcile。每次真正执行前核对所需输入的副本 hash，缺失／被脚本改变则恢复；同名不同 ID 隔离。需要 Markdown 时复制已发布派生对象，不替换原件。
- [ ] **Step 4 — 扩展精确只读输入权限。** normalizer 允许这些虚拟输入路径，不放开任意 `/` 或 host path。用户明确要求生成／修改文件时输出到既有 Workspace/ChangeSet；readonly mount 不声称能够限制沙箱 shell 的全部写行为。
- [ ] **Step 5 — 跑 GREEN 并审查。** 同 Step 2；确认看图／API mount／MarkItDown 均不创建 E2B，审批拒绝不启动未授权命令，generation 变化不能沿用旧完成标记。

### Task 10: 在唯一 runtime 注册官方 AttachmentAdapter 的应用实现

**Files — D:** Create `src/hooks/use-chat-attachment-adapter.ts`、`src/hooks/__tests__/use-chat-attachment-adapter.test.tsx`；Modify `src/components/MyAssistant.tsx`、现有 `src/components/__tests__/MyAssistant.test.tsx`。

**Interfaces:** `useChatAttachmentAdapter(options: AttachmentAdapterOptions): AttachmentAdapter`，返回库的真实类型。options 含 Task 6 两个 clients、服务端 policy 与 `captureOwner` 回调；`captureOwner` 在 add 第一个同步步骤捕获公开 Thread item/Project，再 initialize 这个 item，返回固定 owner。send/remove 以 attachment ID 找回 owner，不读取全局新 Thread。短期句柄不作为 message metadata 提交。

- [ ] **Step 1 — 写失败测试。** `pins_upload_to_original_thread`、`send_returns_official_id_part_once`、`cancel_during_upload_restores_composer`、`remove_cannot_delete_sealed_or_referenced`、`rejects_eleventh_file_and_over_budget_batch`。
  ```ts
  expect(result.content[0]).toMatchObject({ type: "file", sourceType: "id", data: upload.id });
  expect(api.seal).toHaveBeenCalledTimes(1);
  expect(runtimeSubmitCalls).toHaveLength(1);
  expect(ownerOfCompletedUpload).toEqual(threadA);
  ```
- [ ] **Step 2 — 跑 RED。** D: `pnpm test -- --runInBand src/hooks/__tests__/use-chat-attachment-adapter.test.tsx src/components/__tests__/MyAssistant.test.tsx`。
- [ ] **Step 3 — 实现官方生命周期。** add 经 control 登记后 XHR 上传、AsyncGenerator 输出真实 progress/官方状态；send seal 后返回 File part，接 AbortSignal；remove 取消 IO 并请求受保护撤销。所有 MIME families 共用这一原件策略，不建多个无差异 adapter。上传 100% 不等于 API finalize 完成。
- [ ] **Step 4 — 显式装配。** MyAssistant 唯一 useStreamRuntime 的 `adapters.attachments` 传稳定实例，复用现有 API provider/Agent connection。公开 owner resolver 不在 provider 外使用尚不可用的 attachment context，不依赖 per-thread adapter context 自动合并。初始化新 Thread 不启动 model/E2B。
- [ ] **Step 5 — 跑 GREEN 与 Task 1 probes。** 在迟到响应、A→B→A、上传失败、发送结果不明、重复 send、纯附件消息、edit/branch 下验证只有官方 runtime submit，未改变的历史 ID 不重传。检查 UI 大小预算从 DTO 读取，没有第二常量表或持久上传 store。

### Task 11: 接通三种文件入口、官方历史 File/Image 与鉴权下载

**Files — D:** Create `src/hooks/use-attachment-resource.ts`、`src/hooks/__tests__/use-attachment-resource.test.tsx`；Modify `src/components/assistant-ui/elements/thread.aui.tsx`；Create `src/components/assistant-ui/elements/__tests__/attachment-presentation.test.tsx`；Extend Task 1 input tests。官方 file/image/attachment/use-attachment-src 源码仅复用。

**Interfaces:** `useAttachmentResource(part: FileMessagePart): AttachmentResource` 仅管理安全 metadata、`previewUrl`、loading/error 和 `download(): Promise<void>`；类型在该 hook 定义，不承载消息状态。连接来自已有 provider；对非应用 ID 保留原官方 File 行为。既有 `UserFilePart` 消费结果并组合官方组件，原始 part 不变。

- [ ] **Step 1 — 写失败测试。** `revokes_blob_on_thread_or_connection_change`、`does_not_prefetch_large_documents`、`keeps_filename_on_missing_file`、`renders_official_file_after_reload`、`paste_preserves_text_file_and_directives_once`。
  ```ts
  expect(originalPart.sourceType).toBe("id");
  expect(originalPart.data).toBe(attachmentId);
  expect(api.download).not.toHaveBeenCalled(); // 仅显示文档卡片
  expect(revokeObjectURL).toHaveBeenCalledWith(previousPreviewUrl);
  ```
- [ ] **Step 2 — 跑 RED。** D: `pnpm test -- --runInBand src/hooks/__tests__/use-attachment-resource.test.tsx src/components/assistant-ui/elements/__tests__/attachment-presentation.test.tsx src/components/assistant-ui/elements/__tests__/attachment-input-contract.test.tsx`。
- [ ] **Step 3 — 接输入。** 继续官方 AddAttachment/Dropzone/ComposerAttachments；主与编辑 Composer 都接公开 paste capture，并调用官方 addAttachment；纯文本/混合文本/IME/Enter/Ctrl+Enter 不重复处理。选择器开始捕获 owner，完成时变更则取消本次选择。公开接口不满足时依 Task 1 gate，不写 Lexical 私有插件。
- [ ] **Step 4 — 接消息资源。** UserFilePart 直接复用 File/Image 和必要官方子组件，图片 Blob 支持放大；文档按用户下载动作获取原件。loading/failure 用现有官方控件表现，保留 filename/错误；public token 只进请求头，不放 href。元数据提取状态来自 API，可见且处理中才有界刷新，切 Thread/unmount 停止请求。
- [ ] **Step 5 — 跑 GREEN 并审查。** 同 Step 2，加既有 Composer references 测试；保证首次发送／reload 不重复卡片、history 分支不丢 ID、上下文纯 props 投影。没有新附件组件目录、额外 viewer、provider 或模型调用。

### Task 12: 以真实 HTTP、临时 PostgreSQL 和官方 runtime 验证完整链路

**Files — G:** Create `tests/integration/test_chat_attachments.py`、`tests/fixtures/attachment_agent.py`、`tests/fixtures/attachment.langgraph.json`、`tests/fixtures/attachment_http_app.py`、`tests/fixtures/start_attachment_e2e.ps1`；复用现有 project execution fixture 的启动/隔离方式，不复制其生产规则。

**Files — D:** Create `tests/e2e/attachments.spec.ts`；Modify `playwright.config.ts`（增加测试 opt-in fixture 分支，保留已有分支）；不修改日常端口/状态目录。

**Interfaces:** 新夹具启动真实 API routes/store、LangGraph app 与正式附件 middleware/backend；仅 model 与 E2B provider boundary 使用可控 double。Playwright 通过 `ATTACHMENTS_E2E_FIXTURE=1` 启动夹具，所有 child 用任务所有的端口、data dir、数据库和 checkpoint 目录。

- [ ] **Step 1 — 写失败链路测试。** `test_upload_run_reload_download_hash`、`test_api_restart_keeps_historical_reference`、`test_branch_and_concurrent_claim_preserve_original`、`test_docx_extract_then_read_without_e2b`、`test_generation_reset_restores_original_input`。主链实际传输合成文件，禁止三层分别 mock 后拼接成功。
- [ ] **Step 2 — 启动隔离栈。** 通过 API 自身解释器执行其 `tests/support/postgres.py` helper 来建唯一临时库、运行 migrations；G 的 runner 不 import API 私有模块。API/Agent 为独立进程，Pydantic/HTTP validation 均启用。fixture 检查路径边界，绝不清空／借用日常 `.langgraph_api` 或数据库。
- [ ] **Step 3 — 跑集成。** G: `uv run python -m pytest -q tests/integration/test_chat_attachments.py`。D: 设置 `$env:ATTACHMENTS_E2E_FIXTURE = "1"` 后运行 `pnpm exec playwright test tests/e2e/attachments.spec.ts`，结束移除本次新增 env；fixture 正常关闭并按其精确资源记录清理。
- [ ] **Step 4 — 覆盖异常。** 真正中断上传连接、服务受控重启并轮换测试 connection、模拟写文件/DB 两侧失败；UI 发送重试仍只引用原 ID，API upload/seal/claim 记录与 checkpoint 一致。验证 opaque ID 不直接进入 provider、转换失败仍能原件下载、无 Knowledge ingestion 和 Workspace 输入污染。
- [ ] **Step 5 — 审查证据。** hash 和真实 DB rows/checkpoint assertions 为主，截图只辅助 UI；元数据、原件、派生、ToolMessage 大小分别测量。跳过 PostgreSQL 的结果不计作本任务完成。

### Task 13: 单独验证真实模型、E2B 与 Windows Tauri

**Files — G:** Create `tests/live/test_attachment_model_inputs.py`、`tests/live/test_attachment_e2b_inputs.py`；Modify `pyproject.toml` 注册 `live_attachments` marker。**Files — R:** 更新 `docs/development/testing.md` 中附件原生验收与证据；不另建检查清单文件。

**Interfaces:** live tests 复用正式 client/middleware/backend，模型选择取当前实际目录，记录 exact model/provider/endpoint/version；新增 `RUN_ATTACHMENT_LIVE_TESTS=1` 为附件专项 opt-in，E2B 还需既有 `RUN_E2B_LIVE_TESTS=1` 和有效凭据。

- [ ] **Step 1 — 建立可判定样本。** 合成图片含确定图形/数字、PDF 含已知中文/表格/扫描页、Excel 含公式与已知缓存值；用户输入模态与 read_file tool-result 分开测试。以已知内容校验，不以“回答看起来正常”通过。
- [ ] **Step 2 — 执行已获授权的外部验证。** G: `uv run --env-file .env --frozen python -m pytest -q -m live_attachments tests/live/test_attachment_model_inputs.py tests/live/test_attachment_e2b_inputs.py`。只在相应 opt-in 已明确允许且凭据就绪时执行；否则保留未验证项，不自动开启付费资源。只操作本次合成文件和精确 E2B generation。
- [ ] **Step 3 — 验证 Tauri。** 复用测试指南既有隔离 debug/state-dir seam，实际检查 Windows 多选/取消、拖放、截图和混合粘贴、跨 Thread 选择器、图片放大、文档下载、取消上传、关闭重启后重取。默认 launcher 若会触及日常状态，不能直接借用。
- [ ] **Step 4 — 记录边界。** 原生 WebView 事件失败、模型不支持某模态、转换遗漏、资源策略不满足，各归实际 owner；不能以模型目录名或上传成功覆盖失败。未执行项留待验收，不更改用户模型目录来凑成功。

### Task 14: 全量回归、官方复用审查与长期文档收口

**Files — R/D/A/G:** Modify `docs/status.md`、`docs/architecture/overview.md`、`docs/development/testing.md`、D `docs/architecture.md`／`docs/frontend-engineering.md`、A/G 各 `docs/architecture.md`。Create R `docs/architecture/adr/0016-chat-attachment-storage.md` 记录本地 owner/mount/reference 保留边界；执行时先核对 ADR 编号，若占用取下一个可用号，不覆盖其他任务。长期文档与 ADR 登记同步 `docs/README.md` 和 `docs/architecture/adr/README.md`。

**Interfaces:** 产出真实状态与证据层次；spec/plan 不替代当前架构。任务只有相关 gate 通过才勾选，实际运行结果不回填成未执行的泛化主张。

- [ ] **Step 1 — 完成官方复用与 scope 审查。** 按 spec §11.1 查没有第二上传 store、消息 converter、附件卡片、文件工具、解析器、Knowledge 调用或通用任务系统；对 Task 6 生成文件执行 drift checks。当前已有无关格式问题不顺带全仓修复。
- [ ] **Step 2 — 跑 Desktop 必需门禁。** cwd D：`pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`；另运行 Task 12 附件 opt-in E2E。静态导出保持有效，不新增 Next 服务端 routes。
- [ ] **Step 3 — 跑后端必需门禁。** cwd G：`uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings`，再 `uv run python -m pytest -q`。cwd A：`uv run --frozen pytest tests/unit -q`、`uv run --frozen pytest tests/integration -q`、`uv run --frozen pytest -q`、`uv run --frozen ruff format --check src tests`、`uv run --frozen ruff check src tests`、`uv run --frozen mypy src`、`uv lock --check`。缺外部资源的 skip 单列。
- [ ] **Step 4 — 写长期事实。** 区分“实现／确定性／跨服务 PostgreSQL／真实模型与 E2B／Tauri／全量门禁／生产持久性”；同步 public/internal HTTP 与 owner。未通过 Task 4 平台约束或 Task 13 的对应能力继续标未验证，不写完整支持。
- [ ] **Step 5 — 跑文档与图谱检查。** cwd R：`pwsh -NoProfile -File scripts/check-docs.ps1`、受影响路径 `git diff --check`；产品代码已修改后执行 `graphify update .`。Tauri 若有实际修改，另按其 AGENTS 跑 cargo 门禁；不能以预计无需改 Rust 免除原生验收。
- [ ] **Step 6 — 交付。** 查看 `git status --short` 与定向 diff，列改动、通过项和未验证项。用户未授权时不 stage/commit、不创建 worktree；完成本计划不等于允许自动发布或迁移日常数据。

## Spec 覆盖与计划自审

| Spec 部分 | 执行任务 |
| --- | --- |
| §1–4 官方路线、owner、数据流 | 1、2、6、7、14 |
| §5 官方消息引用、历史、编辑 | 1、8、10、11、12 |
| §6 add/send/remove、三个入口、Thread 归属 | 1、3、10、11、13 |
| §7 原件、鉴权、事务、保留与 MarkItDown | 2–6、12 |
| §8 模型能力、hydration、directive 来源隔离 | 8、11、13 |
| §9 只读工具与 E2B generation | 7、9、12、13 |
| §10 格式承诺与限制 | 4、5、8、13 |
| §11 最小官方接线与项目结构 | 全部任务，14 最终审计 |
| §12–14 兼容、测试与证据分层 | 1、4、12–14 |
| §15 文档边界 | 14 |

计划自审结果：五项 Review Focus 均落到具名测试；前后端只消费 authority 生成 contract；已列实际需要改动的 assembly、control app、router aggregation 与生成脚本，避免只有 leaf 文件而无装配入口。任务 1 的 picker/Lexical、任务 4 的转换平台约束及任务 13 的外部验收仍是明确门禁，不是在规划阶段假定已通过。本文不执行产品测试、安装、迁移或任何实现步骤。
