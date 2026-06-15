# Product Modules

`modules` 按用户可理解的产品能力组织，不按数据库表、框架或技术层分组。

| 模块 | 职责 |
| --- | --- |
| `accounts` | 用户、组织、工作区、成员、角色、API Key |
| `projects` | 项目及项目资源归属 |
| `agents` | 智能体配置、版本和 `assistant_id` 映射 |
| `conversations` | 会话元数据、`thread_id` 映射和会话能力配置 |
| `memory` | 记忆范围、保留、查询、删除和导出策略 |
| `knowledge` | 知识源、索引、检索和 RAG tools |
| `attachments` | 用户上传的输入附件 |
| `artifacts` | 智能体生成的报告、模型和文件 |
| `connectors` | MCP 连接器目录、配置、profiles 和运行状态 |
| `workflows` | 自动化、触发器、定时运行和后台工作映射 |
| `approvals` | HITL 待审批视图、`run_id` 映射和审批审计 |
| `skills` | 技能目录、版本和工作区安装关系 |
| `evaluations` | 用户反馈、数据集和评测配置 |
| `notifications` | 站内通知和外部消息投递 |
| `audit` | 租户级安全、工具调用和合规审计 |
| `usage` | 用量、配额、套餐、订阅和计费 |
| `marketplace` | 智能体、技能和连接器的发布与安装 |

未启用模块只保留 `README.md` 与 `__init__.py`。满足各模块 README 中的启用条件后，再按 `api.py`、`service.py`、`models.py`、`repository.py`、`tools.py` 的顺序增加必要文件。
