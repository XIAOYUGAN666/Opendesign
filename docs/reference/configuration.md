# 配置参考

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-03-29
Review Due: 2026-04-15
Scope: cross-cutting

## 1. 后端关键配置（.env）

### 鉴权与租户

- `AGENT_API_KEY`：服务接口鉴权密钥
- `AGENT_ALLOWED_TENANT`：允许的租户标识
- `AGENT_ALLOWED_CLIENT`：允许的客户端标识

### 模型与路由

- `MODEL_PROVIDER_DEFAULT`：默认模型路由
- `DEFAULT_MODEL`：默认模型标识

### 超时相关

- `OPENAI_TIMEOUT_SECONDS`
- `OPENAI_COMPLEX_TIMEOUT_SECONDS`
- `OPENAI_GPT5_MIN_TIMEOUT_SECONDS`

## 2. 前端关键配置（VITE_）

- `VITE_AGENT_API_KEY`
- `VITE_AGENT_TENANT_ID`
- `VITE_AGENT_CLIENT_ID`

用于本地开发时覆盖默认请求头。

## 3. 变更规则

1. 新增配置必须补充默认值与风险说明。
2. 配置变更必须更新运行手册与回滚说明。
3. 涉及生产风险的配置应先灰度验证。

## 4. 回滚原则

- 出现明显故障时，优先回滚最近配置改动。
- 回滚后执行健康检查与关键路径验证。