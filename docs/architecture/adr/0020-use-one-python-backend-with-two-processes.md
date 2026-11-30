# ADR 0020 · 统一 Python 后端并保留两个运行进程

状态：已接受。

## 背景

FastAPI 持有产品业务事务和私有数据。LangGraph Agent Server 提供官方 Thread、Run、流和 checkpoint。两者共同构成桌面后端，之前分别维护 Python manifest、锁、环境和测试。

Windows 上业务 API 的 psycopg 异步连接使用 Selector 事件循环，本地 Agent 的 MCP stdio 依赖异步子进程。生命周期和凭据边界需要独立。

## 决定

- `apps/backend/` 统一维护 Python 3.12.10、uv manifest、依赖锁和开发环境。`src/` 放置业务模块、Agent 能力，以及两个入口。
- FastAPI 从 `src.interfaces.api.main:app` 运行。Agent 由官方 LangGraph CLI 从同一后端目录启动，使用 `langgraph.json` 和定向的 Auth、HTTP、lifespan 扩展。
- Tauri 分别管理两个 loopback 进程。FastAPI 持有业务 PostgreSQL、私有路径与业务凭据，Agent 持有自己的运行配置、checkpoint 与 Store。进程协作沿 protected HTTP。
- MCP Connector 保持独立交付。外部操作和回执继续归 Connector，Agent 只保存工具派发和执行结果事实。

## 方案取舍

单一 HTTP 入口可以隐藏内部端口，但需要长期维护流转发、重连语义和角色映射。由 Agent Server 通过自定义 HTTP 加载业务 API 可以使用同一服务进程，但当前事件循环条件和故障范围随之耦合。两进程允许独立重启以及分别验证数据库和 stdio 路径。

当前持久化仍由各 owner 管理。迁移、恢复和外部操作的实测范围见[测试](../../development/testing.md)。启动和已有状态切换见[开发环境](../../development/setup.md)。
