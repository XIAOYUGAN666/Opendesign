# 配置参考

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-03-30
Review Due: 2026-04-15
Scope: cross-cutting

## 1. 后端关键配置（.env）

### 鉴权与租户

- `AGENT_API_KEY`：服务接口鉴权密钥
- `AGENT_ALLOWED_TENANT`：允许的租户标识
- `AGENT_ALLOWED_CLIENT`：允许的客户端标识
- `AGENT_API_SCOPES`：API 作用域白名单（含 `agent:admin`）

### 模型与路由

- `MODEL_PROVIDER_DEFAULT`：默认模型路由
- `DEFAULT_MODEL`：默认模型标识
- `MODEL_AUTO_FALLBACK`：生产要求关闭自动回退

### Chat Runtime（Spec 005）

- `CHAT_RUN_INLINE`：chat v1 运行是否内联执行（`1` 内联，`0` 异步任务）
- `MCP_SERVERS_JSON`：MCP 服务配置，chat v1 的 `web_research` 需在此声明
- `EVENT_STREAM_WINDOW_SIZE`：chat 事件窗口大小（默认 300）

### 超时相关

- `OPENAI_TIMEOUT_SECONDS`
- `OPENAI_COMPLEX_TIMEOUT_SECONDS`
- `OPENAI_GPT5_MIN_TIMEOUT_SECONDS`

### 队列与保留期

- `AGENT_ALLOW_CANCEL_CURRENT`：是否允许取消当前执行任务
- `SESSION_RETENTION_HOT_DAYS`：热数据保留天数（默认 180）
- `SESSION_RETENTION_DELETE_DAYS`：删除阈值天数（默认 365）

### 状态与检查点持久化

- `RUN_STATE_BACKEND`：`memory` 或 `sqlite`
- `RUN_STATE_SQLITE_PATH`：运行态 sqlite 路径
- `CHECKPOINTER_BACKEND`：LangGraph checkpointer 后端（`memory` 或 `sqlite`）
- `CHECKPOINTER_SQLITE_PATH`：checkpointer sqlite 路径
- `THREAD_CHECKPOINT_BACKEND`：thread 维度 checkpoint 仓储后端
- `THREAD_CHECKPOINT_SQLITE_PATH`：thread checkpoint sqlite 路径
- `AUDIT_BACKEND`：审计存储后端（`memory` 或 `sqlite`）
- `AUDIT_SQLITE_PATH`：审计 sqlite 路径

### 附件策略

- `ATTACHMENT_DYNAMIC_CLIP_ENABLED`
- `ATTACHMENT_SCAN_REQUIRED`
- `ATTACHMENT_CLIP_MAX_INPUT_CHARS`
- `ATTACHMENT_CLIP_MAX_FILE_BYTES`

## 2. 前端关键配置（VITE_）

- `VITE_AGENT_API_KEY`
- `VITE_AGENT_TENANT_ID`
- `VITE_AGENT_CLIENT_ID`

说明：chat v1 当前由同一后端鉴权头策略复用，前端若直接调用 `/api/v1/chat/*` 仍需保证对应请求头可用。

用于本地开发时覆盖默认请求头。

## 3. 变更规则

1. 新增配置必须补充默认值与风险说明。
2. 配置变更必须更新运行手册与回滚说明。
3. 涉及生产风险的配置应先灰度验证。
4. 影响新会话配置生效范围的变更需记录配置版本与审计轨迹。

## 4. 回滚原则

- 出现明显故障时，优先回滚最近配置改动。
- 回滚后执行健康检查与关键路径验证。