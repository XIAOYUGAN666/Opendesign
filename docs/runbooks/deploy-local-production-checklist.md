# Runbook: 本地生产链路发布前检查清单

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-19
Review Due: 2026-06-15
Scope: cross-cutting

## 1. 触发条件

准备执行发布前最终验证或关键版本交付。

## 2. 影响范围

覆盖前端、后端、配置与最小运行链路。

## 3. 快速诊断

1. 确认分支状态与文档状态一致。
2. 确认关键环境变量完整。
3. 确认后端健康检查通过。
4. 确认 chat v1 必要请求头可用（`X-Role: user`、`X-User-Id`）。

## 4. 处置步骤

1. 执行后端启动与 `/health` 验证。
2. 执行前端启动并验证 `/api` 与 `/ws/v1/chat` 代理。
3. 执行一次 chat v1 最小闭环：create session -> create run -> get run。
4. 连续执行两轮 chat run，确认第二轮结果具备上下文连续性并返回 citations。
5. 检查关键日志是否有持续 error。
6. 核对本次变更是否同步文档与 ADR。

## 5. 验证恢复

- 页面可提交 chat run 并收到事件流。
- 状态查询、取消与重试接口可用。
- chat v1 第二轮返回 `status=completed` 且 `citations` 非空。
- 无阻断级错误。

## 6. 发布前 DoD 清单

- [ ] US1/US2 关键测试通过（`test_us1_answer_with_citations_mock.py`、`test_us2_multi_turn_context_mock.py`、`us2-multi-turn-context.test.tsx`）
- [ ] `docs/CHANGELOG.md` 已记录本次发布面变更
- [ ] `docs/architecture/`、`docs/reference/`、`docs/runbooks/` 已完成最小更新清单
- [ ] 本次变更存在对应 git commit 且提交信息可追溯
- [ ] US5 重试链路通过（含 `RETRY_IN_PROGRESS` 冲突语义）
- [ ] US6 断线恢复通过（含 `resume_ack` 与终态去重）
- [ ] 管理端仅保留 `/admin` 空壳页，无 `/api/v1/admin/*` 后端接口
- [ ] US10 角色隔离通过（普通用户不显示管理员入口）
- [ ] Phase 13 性能测试通过（首事件延迟与恢复耗时在阈值内）
- [ ] Phase 13 真实链路 E2E 已执行或明确记录跳过原因与执行窗口

## 7. 回滚步骤

1. 回滚到上一稳定版本。
2. 恢复上一版本配置。
3. 重新执行 chat v1 最小闭环验证。
5. 验证 user 角色不显示管理员入口，避免回滚后权限穿透。

## 8. 事后复盘

- 本次检查遗漏项：
- 下次优化建议：
- 是否需要新增 runbook：是/否
