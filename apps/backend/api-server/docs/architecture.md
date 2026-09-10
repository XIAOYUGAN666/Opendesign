# api-server 架构

状态：Phase 1/2 Project business vertical slice 的实现约束。当前实现状态以仓库根目录的 `docs/status.md`、代码、configuration 和新近测试为准。

## 职责和边界

api-server 是独立的本地 FastAPI business API。它拥有 Project catalog、受限的 managed/linked WorkspaceBinding，以及短期、单次消费的 WorkspaceFolderIntent；Phase 2 另外提供 Agent 专用的 runtime-binding validation 和 system `legacy-default` ensure route。它使用 PostgreSQL 保存业务状态；canonical local root 只存在于私有列和受限内部 service。

Project service 是所有 Project、binding 与 intent 业务不变量和 transaction 的 owner。route 只处理 HTTP 输入/输出，CRUD 不承担跨步骤业务规则。公开 HTTP schema 只返回安全 display data；Tauri 通过 internal API 发送原生 picker 所选的 raw path，且 raw path 不回到 WebView。

Tauri 拥有 api-server lifecycle、loopback readiness、native folder picker 和 Rust-private internal principal。Agent Server 不 import 本项目、不访问 Project database 或 Workspace path；只有 api-server ready 后，Tauri 才能向它注入已验证的 API URL。Frontend 只通过受限的 public principal 调用 public Project API。

## 分层

依赖方向为：

```text
interfaces -> modules -> infrastructure
```

- `interfaces` 组合 FastAPI application、lifespan、middleware 与 route aggregator，不承载业务规则。
- `modules/projects` 拥有 Project aggregate 的 schemas、models、CRUD、service、public routes 与 internal routes；internal routes 仅服务 Tauri folder intent、Agent runtime binding 和 system project migration。
- `infrastructure` 提供 settings、principal authentication、logging、SQLAlchemy session、migration health 与 database integration；它不依赖具体 Project rule。

## Phase 1/2 边界

本阶段实现 managed/linked create、catalog/detail、rename/sort/archive、folder intent、atomic relink、Agent runtime binding validation 和 `legacy-default` system project ensure。它不实现 WorkspaceSnapshot、WorkspaceRunLease、WorkspaceChangeSet、apply journal、E2B production access、user/account/RBAC、admin、cache、rate limit 或 task worker。这些仍是目标架构中的后续能力，必须以新的计划、当前代码和可执行验证为依据。

## Database operation

依据 [ADR 0008](../../../../docs/architecture/adr/0008-use-operator-managed-postgresql-for-phase-1.md)，开发 migration 使用 operator-managed local PostgreSQL 18 的 `opendesign` database。它的 connection URL 只存在于 ignored local `.env`。integration test 通过 shell-only maintenance URL 在同一 instance 创建和删除 `api_server_test_<UUID>` 临时 database；fixture 拒绝将测试指向应用 database。api-server、Tauri 和版本控制均不负责 PostgreSQL provisioning、credential、backup 或 restore。
