# 文档治理

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28
Scope: Windows desktop agent mainline

## 当前态文档

当前态文档必须描述新主线：

- `apps/desktop-host`
- `apps/agent-server`
- `packages/mcp-servers`
- `packages/tool-contracts`
- `scripts/smoke-mainline-local.ps1`
- `scripts/smoke-core-loop.ps1`

架构事实来源是 `docs/architecture/windows-desktop-agent-core-loop.md`。

## 历史文档

以下目录可以保留历史背景，但不能作为当前运行态事实来源：

- `docs/decisions`
- `docs/superpowers/specs`
- `docs/superpowers/plans`
- `docs/CHANGELOG.md`

如果历史文档和当前代码冲突，以当前代码和 `docs/architecture/windows-desktop-agent-core-loop.md` 为准。

## 提交要求

- 改动架构边界时同步更新架构文档。
- 改动验证方式时同步更新 `docs/DOCS_UPDATE_PLAYBOOK.md`。
- 改动 MCP manifest、plugin manifest、permission policy、interrupt payload 或 eval schema 时同步更新 `packages/tool-contracts` 示例。
- 不要在当前态文档中引用已经删除的旧路径。
