# Docs 更新执行手册（给 Speckit）

更新时间：2026-03-29
适用对象：speckit.specify / speckit.plan / speckit.tasks / speckit.implement

## 1. 目的

将文档更新规范收敛到一个入口。每次任务执行收尾时，按本手册判断并更新 docs。

## 2. 使用方式（固定指令）

每次 Speckit 执行任务时，在提示词末尾附加：

1. 先读取 docs/DOCS_UPDATE_PLAYBOOK.md。
2. 每完成一次任务先读取 docs/DOCS_GOVERNANCE.md，确认治理门禁。
3. 按本手册的“变更触发矩阵”更新对应文档。
4. 在 docs/CHANGELOG.md 追加本次任务变更记录。
5. 完成本次任务对应代码提交（至少 git commit，并按协作策略执行 git push）。
6. 若文档缺失则按目录约定新建。
7. 输出本次更新了哪些文档，哪些未更新及原因。

## 3. 变更触发矩阵（最关键）

1. 改了接口、请求字段、错误码
- 必须更新：
  - docs/reference/api-agent-runtime.md
  - docs/reference/configuration.md（若配置受影响）

2. 改了模型路由、Prompt、工具策略、降级逻辑
- 必须更新：
  - docs/reference/ai-strategy.md
  - docs/reference/evaluation-standard.md
  - docs/decisions/（若涉及架构级取舍，新增 ADR）

3. 改了运行方式、启动参数、验证步骤
- 必须更新：
  - docs/tutorials/local-web-agent-quickstart.md
  - docs/runbooks/local-runtime-troubleshooting.md

4. 改了架构边界、模块职责、目录结构
- 必须更新：
  - docs/architecture/overview.md
  - docs/architecture/backend.md 或 docs/architecture/frontend-web.md 或 docs/architecture/frontend-tauri.md
  - docs/architecture/project-structure.md（若目录结构变化）
  - docs/decisions/（新增或更新 ADR）

5. 改了里程碑或阶段目标
- 必须更新：
  - specs/<feature-id>/plan.md（例如 specs/003-deep-agent-production/plan.md）

6. 出现线上故障或新增标准排障路径
- 必须更新：
  - docs/runbooks/incident-provider-unavailable.md（同类问题）
  - 或新增 docs/runbooks/incident-*.md

## 4. 最小更新清单（收尾必检）

每次任务结束至少检查以下 6 项：

- docs/reference/api-agent-runtime.md
- docs/reference/configuration.md
- docs/reference/ai-strategy.md
- docs/reference/evaluation-standard.md
- docs/architecture/overview.md
- docs/runbooks/local-runtime-troubleshooting.md

如“未受影响”，需在任务总结中明确写出未更新原因。
此外，必须确认本任务已在 docs/CHANGELOG.md 留痕，且已读取 docs/DOCS_GOVERNANCE.md。
此外，必须确认本任务已有对应 git commit 记录（按协作策略执行 push）。

## 5. 文档元数据规则

新增或大改文档时，补齐以下字段：

- Owner
- Status
- Last Updated
- Review Due
- Scope

## 6. 与其他文档关系

- docs/README.md：目录导航（给人快速找文档）
- docs/DOCS_GOVERNANCE.md：治理原则与门禁（规则来源）
- docs/DOCS_UPDATE_PLAYBOOK.md：执行入口（给 Speckit 落地）

本手册优先级：执行时优先按本手册定位要更新的文件；策略冲突时以 docs/DOCS_GOVERNANCE.md 为准。

## 7. 执行范围记录

- 2026-03-29 | Feature `004-build-assistant-ui` | Phase 1（T001-T008）
  - 范围：初始化依赖、测试骨架、运行配置占位、任务级验证检查点
  - 必检项：已读取 `docs/DOCS_GOVERNANCE.md`，并在任务组完成后更新 `docs/CHANGELOG.md`
- 2026-03-30 | Feature `005-desktop-agent-product` | Backfill（T001-T033 已完成任务）
  - 范围：回补 API/reference/architecture/tutorial/runbook 与 ADR 文档一致性
  - 必检项：已读取 `docs/DOCS_GOVERNANCE.md`，已更新 `docs/CHANGELOG.md`，并确认故事级 git commit 留痕
