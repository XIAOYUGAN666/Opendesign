最后核实：2026-08-28

# 当前状态

本页根据仓库代码、配置和测试总结能力成熟度。它是导航证据，不承诺未验证的环境或外部工程系统一定可用。

## 状态图例

| 状态 | 含义 |
| --- | --- |
| 已实现并接通 | 代码存在、处于当前产品路径，且有可执行验证。 |
| 已实现但未接通 | 组件代码和测试存在，但当前用户路径尚未使用。 |
| 部分实现 | 只实现了一部分，或仍有实质边界未完成。 |
| 未实现 | 没有可验证的实现；只知道缺口或预期结果。 |

## 能力矩阵

| 能力 | 状态 | 当前证据 | 具体限制 |
| --- | --- | --- | --- |
| Desktop 交互 | 已实现并接通 | chat-runtime-provider.tsx 创建当前工作台使用的 assistant stream runtime 与 thread adapter。 | Agent Server 必须预先可达；React 路径不通过 Tauri 启动本地 runtime。 |
| Desktop/Tauri 生命周期 | 已实现但未接通 | lib.rs 注册 Agent 启动、RFEM Provider 安装、启动、停止、健康、可见性和日志命令。 | 当前 React 源码不调用这些命令；Agent 关闭与应用退出清理尚非完整对称 lifecycle。 |
| Agent Runtime | 已实现并接通 | langgraph.json 导出已编译的 agent；test_agent_export.py 验证其组装。 | 本地使用仍需独立健康的 server 与模型凭据；只导出一个 graph。 |
| Runtime Context / model 选择 | 已实现并接通 | schema.py 定义严格的单次运行 context；model-selector.tsx 提交支持的 model 与 reasoning 选项。 | context 仅含已实现字段和 model catalog；加载 graph 时两个 model-provider key 都必需。 |
| MCP discovery | 部分实现 | test_runtime_mcp_middleware.py 验证运行时发现、connector identity、隔离和执行路由。 | 仅支持经校验的 loopback HTTP/SSE；lifecycle UI 未接通，remote/authenticated MCP 被拒绝。 |
| HITL | 已实现并接通 | test_approval_hitl_integration.py 验证批量 interrupt/resume 与恢复后的 gate。 | 当前决策仅有 approve / reject；不支持原地编辑。 |
| RFEM Provider | 已实现但未接通 | test_app.py 验证 FastMCP app 及三个 Provider 自有 tool contract。 | 它是唯一 Provider；Desktop 用户路径不管理它；worker guardrail 不是 OS sandbox；测试不证明真实 RFEM 结果。 |
| Windows packaging | 部分实现 | tauri.conf.json 定义 Desktop build 输入，并将 bundle.active 设为 false。 | 缺少 production bundle、随包 runtime、安装、更新、迁移与恢复流程。 |
| 真实 RFEM E2E | 未实现 | Provider test suite 在无 live RFEM instance 的情况下测试 contract 与 adapter。 | 没有可重复证据证明真实用户意图到达 RFEM、执行经批准的操作并验证外部状态。 |
| Business API | 未实现 | apps/backend 只有 Agent Server 和 MCP Provider 单元，没有 business API 实现。 | 没有业务数据 service、database、authentication boundary 或 business-task API。 |

## 验证快照

以下是 2026-08-28 的审计基线，是当时证据而不是诊断；要主张当前健康状态，请按[测试](development/testing.md)重新执行命令。

- Agent：230 passed, 4 skipped
- Provider：129 passed
- Desktop TS、64 项测试和 build 通过
- cargo check 通过
- 完整 cargo test 中 mcp_command_tests 失败：0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND

因此，完整 Tauri suite 不标记为通过。该审计未确定测试二进制启动失败的原因。
