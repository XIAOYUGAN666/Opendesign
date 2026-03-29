# Runbook: Provider Unavailable 故障处置

Owner: OpenDesign Team
Last Updated: 2026-03-29
Applies To: backend

## 1. 触发条件

出现以下任一情况：

- 任务执行返回 provider unavailable
- 模型调用持续超时
- 事件流中出现连续 error 且无 result

## 2. 影响范围

- Agent 任务无法正常完成
- 任务延迟显著上升

## 3. 快速诊断

1. 检查后端健康状态：`/health`
2. 检查模型相关配置是否生效
3. 检查最近配置或模型策略变更

## 4. 处置步骤

1. 确认 API Key 与网络可达性。
2. 临时切换到 fallback 模型策略。
3. 提高超时阈值到安全值并触发手动重试（不自动回退）。
4. 必要时通过配置版本回滚恢复到最近稳定配置。
5. 观察错误率是否恢复到阈值内。

## 5. 验证恢复

- 关键提示词可稳定返回 result。
- 超时率恢复到正常区间。

## 6. 回滚步骤

1. 回滚最近模型策略或配置变更。
2. 重启服务并复测 execute/status/retry。
3. 抽样验证 cancel/reconnect 路径可用。

## 7. 事后复盘

- 根因：
- 临时修复：
- 长期修复：
- 是否新增 ADR：是/否