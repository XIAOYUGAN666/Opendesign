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

api-server 是本机独立进程。它通过 PostgreSQL 保存项目身份、目录绑定及目录选择凭据，向 Agent 提供当前绑定验证，并在私有接口向 Tauri 提供所选目录。权限审批及原生进程由 [本机执行架构](../../../docs/architecture/adr/0021-local-execution-and-permission-profiles.md) 管理。

## 分层

依赖方向为：

```text
interfaces -> modules -> infrastructure
```

- `interfaces` 组合 FastAPI application、lifespan、middleware 与 route aggregator，不承载业务规则。
- `modules/knowledge` 拥有 global knowledge catalog、ingestion checkpoint、artifact、provider integration、coverage、publication 与 deletion rule；其 route 仍保持薄，模块不得迁入 Agent Server、Tauri 或独立 Python server。当前 [qualified provider policy](../src/modules/knowledge/provider_policy.py)、catalog/local-source service、[compatibility probes](../tests/compatibility/knowledge/README.md)、默认 worker composition、deletion coordinator 与独立 dependency lock分别提供配置、source acceptance、provider contract、可恢复 publication 和 verified deletion 证据。
- `infrastructure` 提供 settings、principal authentication、logging、SQLAlchemy session、migration health 与 database integration；它不依赖具体 Workspace rule。

[app_factory.py](../src/interfaces/api/app_factory.py) 的 lifespan 最外层负责释放本 App 创建的 SQLAlchemy AsyncEngine。[生命周期测试](../tests/integration/api/test_application_database_lifecycle.py) 使用真实临时 PostgreSQL，确认正常关闭与启动失败后的连接和连接池释放。测试夹具按例创建和删除独立数据库。

## 项目与目录

API 支持 managed 和 linked 工作区、列表可见性、重命名与重新绑定。重新绑定保留 Workspace ID，撤销上一版本并递增绑定版本。物理路径由目录选择入口和私有接口维护。空开发库使用 `alembic upgrade head` 建立，附件和知识库沿各自表结构持久化。

## Private blob storage

## Database operation

知识库当前迁移链包含 canonical/source/generation 元数据及旧开发 snapshot retirement。迁移和约束测试在唯一临时 PostgreSQL 数据库执行；真实开发库迁移必须另外核对当前 writer、revision、知识数据归属和非知识业务数据保留。开发语料删除通过业务 deletion coordinator 执行并保留 journal；不得使用独立硬编码表或 collection 清理器。未知来源或未授权数据必须阻止清理，外部原件始终不属于 artifact-store 清理范围。
