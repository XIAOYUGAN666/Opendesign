# api-server 架构

状态：Phase 1–3 Project/Workspace business vertical slice 的实现约束。当前实现状态以仓库根目录的 `docs/status.md`、代码、configuration 和新近测试为准。

## 职责和边界

api-server 是独立的本地 FastAPI business API。它拥有 Project catalog、受限的 managed/linked WorkspaceBinding、短期单次消费的 WorkspaceFolderIntent，以及 Agent 专用的 runtime-binding validation。Phase 3 进一步由它拥有 immutable WorkspaceSnapshot、每 Project 单写 WorkspaceRunLease、staged WorkspaceChangeSet、durable apply journal、冲突导出/放弃和本机恢复写回。它使用 PostgreSQL 保存业务状态；canonical local root 只存在于私有列和受限 service。

已接受但尚未由 runtime code 证明的 knowledge 边界位于同一 deployable unit 的 `modules/knowledge`，与 `modules/projects` 并列。PostgreSQL 将拥有 catalog、document/version、job、current-version switch 与 deletion journal；`API_SERVER_DATA_DIR/knowledge` artifact store 将拥有不可变 source 和完整 MinerU 产物；Qdrant 单一 `knowledge` collection 将只保存可重建的三 named-vector retrieval index。api-server 是唯一 Qdrant application owner，未来 Agent retrieval 也必须通过 api-server，而不是由 Agent Server 直连。

Project service 是所有 Project、binding、intent 与 Workspace sync 业务不变量和 transaction 的 owner。route 只处理 HTTP 输入/输出，CRUD 不承担跨步骤业务规则。公开 HTTP schema 只返回安全 display data；Tauri 通过 internal API 发送原生 picker 所选的 raw path，且 raw path 不回到 WebView。Agent internal API 将有界 metadata collection 与逐项 raw bytes route 分离，每个接收端重新核对 path、length 和 SHA-256。

Tauri 拥有 api-server lifecycle、loopback readiness、native folder picker、private data-dir provisioning 和 Rust-private internal principal。Agent Server 不 import 本项目、不访问 Project database 或 Workspace path；它只通过受限 agent principal 使用 typed HTTP contract。Frontend 只通过受限 public principal 调用 public Project API，不接收 snapshot/storage/lease/journal data。

## 分层

依赖方向为：

```text
interfaces -> modules -> infrastructure
```

- `interfaces` 组合 FastAPI application、lifespan、middleware 与 route aggregator，不承载业务规则。
- `modules/projects` 拥有 Project aggregate 的 schemas、models、CRUD、service、public routes 与 internal routes；`workspace/` 负责 policy、immutable capture、private blob store、ChangeSet validation 和 journaled local apply。internal routes 仅服务 Tauri folder intent 与 Agent runtime binding/sync。
- `modules/knowledge` 将拥有 global knowledge catalog、ingestion checkpoint、artifact、provider integration、coverage、publication 与 deletion rule；其 route 仍保持薄，模块不得迁入 Agent Server、Tauri 或独立 Python server。目前只有未接入 runtime 的 [候选 provider policy](../src/modules/knowledge/provider_policy.py)；[compatibility probes](../tests/compatibility/knowledge/README.md) 与独立 dependency lock 是准备工作，不证明 ingestion 已实现。
- `infrastructure` 提供 settings、principal authentication、logging、SQLAlchemy session、migration health 与 database integration；它不依赖具体 Project rule。

## Phase 1–3 边界

当前实现覆盖 managed/linked create、catalog/detail、rename/sort/archive、folder intent、atomic relink、Agent runtime binding validation，以及 bounded snapshot/lease/ChangeSet/apply/recovery contract。`workspace_revision` 从 1 开始，仅在非空 ChangeSet 成功提交时于同一 transaction 递增一次；相同 Project 只允许一个 non-terminal lease。snapshot 捕获使用两遍枚举/内容校验，任何观察到的变更都 fail closed；本机 apply 前重新验证完整 staged result，冲突零覆盖并保留七天供 export/abandon。journal 只承诺 ChangeSet-level 可恢复提交，不声称多文件原子性。

api-server 不创建、连接或清理 E2B，不拥有 Agent generation mapping、model/tool execution 或 UI recovery presentation。user/account/RBAC、admin、cache、rate limit、task worker、permission profile 和 Approval Card 仍未实现；online generation 与 MCP/RFEM execution 也不属于本 unit。

Knowledge ingestion 尚未实现。依据 [ADR 0011](../../../../docs/architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md)，后续实现不得在 PostgreSQL 存储 document body/vector，不得按知识库创建 collection，也不得把 Qdrant schema、credential 或 unfiltered query/delete 暴露给其他 runtime。

## Private blob storage

`API_SERVER_DATA_DIR` 是启动时解析的既有 private directory；Tauri development launcher 为每个 app data root 提供该值。snapshot 与 changeset blobs 只能位于版本化的 `workspace-sync` opaque namespace，physical storage 会在 Windows packaged/redirection 情况下解析到与 Workspace target 同 volume 的私有根，以支持 same-volume replace。数据库只保存 opaque key；公开 response、error 和普通日志不得出现 data root、canonical Workspace root 或 resolved blob path。

## Database operation

依据 [ADR 0008](../../../../docs/architecture/adr/0008-use-operator-managed-postgresql-for-phase-1.md)，开发 migration 使用 operator-managed local PostgreSQL 18 的 `opendesign` database。它的 connection URL 只存在于 ignored local `.env`。integration test 通过 shell-only maintenance URL 在同一 instance 创建和删除 `api_server_test_<UUID>` 临时 database；fixture 拒绝将测试指向应用 database。Phase 3 real Tauri acceptance 使用独立的一次性容器/数据库和 Tauri app-local private data dir，未迁移或写入正式 database，完成后也未留下 `workspace-sync` 测试 blob。api-server、Tauri 和版本控制均不负责 PostgreSQL provisioning、credential、backup 或 restore。
