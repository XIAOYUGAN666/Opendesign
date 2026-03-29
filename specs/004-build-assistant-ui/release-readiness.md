# Release Readiness Report: assistant-ui 生产化

更新时间：2026-03-29
分支：004-build-assistant-ui

## 1. 范围

本报告覆盖 `specs/004-build-assistant-ui/tasks.md` 阶段 1-6 的收口状态，重点评估上线阻断项。

## 2. 已完成能力

- US1：assistant-ui 主界面、流式输出、历史恢复、会话访问控制。
- US2：显式取消、断线恢复、手动重试、队列位次、稳定性指标。
- US3：配置版本发布/激活/回滚、配置审计轨迹、前后端配置面板联动。

## 3. 测试与验证结果

- 后端：`pytest backend/tests/contract backend/tests/integration backend/tests/performance -q`，`17 passed`。
- 前端集成：`npm run test:integration`，`3 files passed / 6 tests passed`。
- 前端 E2E：`npm run test:e2e`，当前环境 `3 skipped`（未启用真实依赖环境）。

## 4. 上线阻断项

1. 真实依赖 E2E 30 轮验证未完成（任务 T055）。
2. 保留期生命周期任务与审计记录的专用集成验证未完成（任务 T056）。

## 5. 风险评估

- 功能风险：中。主流程与稳定性能力已通过自动化回归，但真实环境长跑未覆盖。
- 运维风险：中。Provider 故障与恢复路径有 runbook，但需在真实环境完成 30 轮演练。
- 合规风险：低。文档、变更日志与任务清单均已同步。

## 6. 结论

当前版本具备预发布条件，但未满足正式上线门槛。建议先完成 T055/T056 后再执行发布。

## 7. 建议行动

1. 在真实模型环境执行 >=30 轮 E2E 并补充证据到 `quickstart.md`。
2. 补充 retention lifecycle + 审计记录集成测试并纳入后端回归。
3. 完成阻断项后复核本报告并更新状态为可发布。
