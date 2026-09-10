# ADR 0008：Phase 1 使用 operator-managed PostgreSQL

## Context

Phase 1 原计划以项目 Compose 的 PostgreSQL 17.6 供开发使用，并以 Testcontainers 建立 integration test database。operator 已为 OpenDesign 创建并管理一个本机 PostgreSQL 18.6 容器和 `opendesign` database，且希望它成为正式软件的数据库基础。

在 Windows Docker Desktop 上，Testcontainers PostgreSQL module 的 container-internal `psql` readiness probe 持续卡住，虽然 PostgreSQL 已报告 ready。继续保留第二个 17.6 database 会制造不必要的跨 major-version schema validation 路径，并增加开发数据迁移时遗漏差异的风险。

## Decision

Phase 1 的开发 database 使用 operator-managed loopback PostgreSQL 18.6 中的 `opendesign` database。`DATABASE_URL` 只保存在 api-server 的 ignored local `.env`，不进入 Tauri parent environment、版本控制、log 或 public contract。

integration test 使用同一 PostgreSQL instance，但只能通过 process environment 中的 `API_SERVER_TEST_ADMIN_URL` 连接 `postgres` 或 `template1` maintenance database。test fixture 为每个 test session 创建随机命名的 `api_server_test_<UUID>` 空 database，并在 finally cleanup 中终止该库连接后删除它。fixture 明确拒绝以 `opendesign` 或其他 application database 作为测试 target。

Phase 1 不启动项目 Compose PostgreSQL，不使用 Testcontainers，也不自动安装、升级、备份或恢复 operator-managed PostgreSQL。Alembic 是唯一 schema migration mechanism；api-server startup 只验证 connection 与 revision head，不自动 migration。

## Consequences

开发、migration 与正式运行在同一 PostgreSQL major version 上验证，避免从 Phase 1 的 17.6 环境再迁移到 18.x。代价是 operator 必须管理容器 lifecycle、backup、credential 与 test role 的 create/drop database permission；integration test 必须显式提供短期 maintenance connection，且绝不应被指向 production application database。

这项决策只改变 Phase 1 的本机开发和 integration verification path。production installer、remote hosting、high availability、backup/restore automation 仍不在 Phase 1 范围内。

## Rejected alternatives

- 继续使用项目 Compose PostgreSQL 17.6：会让开发和正式目标跨 major version，增加无益的迁移风险。
- 继续使用 Testcontainers：Windows Docker Desktop 的 readiness probe 已阻塞 Phase 1 真实 migration verification。
- 在 `opendesign` 中运行 integration tests：测试 migration 和 fixture data 可能污染正式应用 schema/data。
- SQLite 或 mock repository：不能验证 PostgreSQL-specific constraint、index 或 Alembic behavior。

## Status

Accepted — 2026-09-09
