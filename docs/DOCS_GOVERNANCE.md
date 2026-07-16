# 文档治理

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-16
Scope: Windows desktop agent mainline

## 产品定位文档

`docs/PRODUCT_POSITIONING.md` 是产品方向事实源，定义 OpenDesign 为什么存在、面向谁、v1 应开发什么以及哪些方向不应擅自引入。

它不声明代码完成状态。当前实现、运行路径和验证结果仍以当前架构文档和实际代码为准。

新增产品能力、改变用户核心对象、引入新的工作区/项目/记忆/连接器概念，或调整跨软件 Cowork 定位时，必须先更新并评审产品定位文档，不能只在实现计划或历史 Spec 中改变方向。

## 当前态文档

当前态文档必须描述新主线：

- `apps/desktop-host`
- `apps/agent-server`
- `apps/mcp-providers`
- `scripts/smoke-mainline-local.ps1`
- `scripts/smoke-core-loop.ps1`

产品方向事实来源是 `docs/PRODUCT_POSITIONING.md`；架构事实来源是 `docs/architecture/windows-desktop-agent-core-loop.md`。

## 架构决策记录

系统级 ADR 存放在 `docs/adr/`，文件名使用递增编号：

```txt
docs/adr/0001-short-title.md
docs/adr/0002-short-title.md
```

ADR 记录已经形成的架构决策和取舍；如果 ADR 与当前代码或当前架构文档冲突，应更新 ADR 或重新记录 superseded 决策，而不是继续引用旧路径。

## 历史文档

以下目录可以保留历史背景，但不能作为当前运行态事实来源：

- `docs/superpowers/specs`
- `docs/superpowers/plans`
- `docs/CHANGELOG.md`

如果历史文档和当前代码冲突，以当前代码和 `docs/architecture/windows-desktop-agent-core-loop.md` 为准。

## 提交要求

- 改动架构边界时同步更新架构文档。
- 改动验证方式时同步更新 `docs/DOCS_UPDATE_PLAYBOOK.md`。
- 改动 MCP server、工具策略、官方 MCP config 或验证方式时同步更新对应 `apps/mcp-providers`、Agent Server、Desktop Host 和当前态文档。
- 不要在当前态文档中引用已经删除的旧路径。
