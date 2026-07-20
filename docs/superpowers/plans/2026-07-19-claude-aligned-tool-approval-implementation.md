# OpenDesign Claude 对齐工具审批实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在 OpenDesign Windows Desktop 中完整落地 Claude 对齐的 `Manual / Auto / Skip`、输入框上方 Approval Dock、每工具 `Always allow / Ask / Block`、独立 DeepSeek Auto 审查、任务/全局授权和完整 LangGraph Resume，同时保持 Desktop、Tauri、Agent Server 与 FastMCP 的既有边界。

**Architecture:** Agent Server 把审批实现收敛为 `params/middleware/approval/` 内部深模块，由 middleware 自带 State schema、运行时 Store adapter、异步策略 hook 和按模型批次构造的官方 `HumanInTheLoopMiddleware` 共同形成唯一策略事实源；`params/context_schema/` 只承载第五个 Run 配置字段，顶层 `state_schema` 和 `interrupt_on` 参数继续省略，`store` 与 `checkpointer` 继续由 Agent Server runtime 持有。Desktop 只通过 assistant-ui / LangGraph SDK 读写 run config、thread state、Store 与 interrupt resume；Tauri 只维护稳定连接器实例 ID、官方 `.mcp.json` 和 FastMCP visibility；RFEM provider 继续只提供官方 schema、annotations 与执行。审批前后都由后端最终门禁校验。

**Tech Stack:** Python 3.12.10、Deep Agents 0.6.10、LangChain 1.3.11、LangGraph Agent Server / Store / checkpoint、`langchain-mcp-adapters`、`langchain-deepseek`、React 19、TypeScript、assistant-ui `@assistant-ui/react@0.14.23`、`@assistant-ui/react-langchain@0.0.17`、`@langchain/langgraph-sdk@1.9.23`、Tauri 2、Rust、FastMCP、Vitest、pytest、Cargo tests。

## Global Constraints

- 产品和行为事实源是 `docs/superpowers/specs/2026-07-19-claude-aligned-tool-approval-design.md`；产品方向与架构边界分别以 `docs/PRODUCT_POSITIONING.md` 和 `docs/architecture/windows-desktop-agent-core-loop.md` 为准。
- Desktop 不执行工具、不判定最终策略、不复制 Agent 状态机；Tauri 不保存模式、grant、reviewer 结果或审批 decision；Agent Server 不管理 MCP 进程；provider 不维护审批 manifest。
- 审批卡只允许 `Deny`、`Allow once`、`Allow for this task`、`Allow for all tasks`；后端 HITL 只允许 `approve`、`reject`，不得重新引入 `edit`、`respond` 或卡内参数编辑。
- 首次安装和无 Store 记录时默认 `Auto`。审查模型固定为独立 `deepseek-v4-flash`，不得复用任务模型；故障转人工，不回退、不自动放行、不自动拒绝。
- RFEM 建模、修改、删除、运行脚本、计算、保存和关闭模型不是系统保留动作；它们只按工具策略、模式、annotations 和 Auto 审查处理。
- `Block` 优先于任何模式或 grant，并继续落实为 FastMCP server-side visibility；`Skip` 也不得绕过 `Block`、连接器不可用和系统保留动作。
- 每个多 action interrupt 必须逐项决定，最后一项后一次提交完整 `decisions`；多个 interrupt ID 必须合并进一次 `useLangChainSubmit(null, { command: { resume, update }, multitaskStrategy: "reject" })`，不得逐卡 Resume。
- Runtime Context 只新增第五个 allowlist 字段 `approval_mode`；不得加入 PID、端口、路径、工具策略、凭据、审查结果或连接器生命周期私有状态。
- State/Store/UI 只能保存脱敏理由与执行判定，不保存 reviewer reasoning、完整 reviewer prompt、provider 原始错误、token 或密码。
- `params/` 顶层继续只保留 `create_deep_agent(...)` 官方参数目录；不得新增 `params/approval`，审批实现只能作为 `params/middleware/approval/` 的内部模块，`assembly.py` 只收集最终 kwargs。
- 当前工作区存在用户未提交改动。每个任务前后都执行目标文件 diff；只暂存本任务文件，禁止覆盖或清理无关修改。
- Python 只使用 `apps/agent-server/.venv` 和 `apps/mcp-providers/dlubal-rfem/.venv`；不得创建根目录虚拟环境。
- 每个代码任务遵循红—绿—重构：先写失败测试并确认失败原因，再实现最小改动，再运行相邻测试与静态构建，最后单独提交。
- 每个任务完成后运行 `git diff --check`；全部代码完成后运行 `graphify update .`，但只提交本功能产生的 graphify 变更。

## 旧审批计划替代关系

本计划是工具审批功能唯一有效的实施计划。历史计划继续保留为演进记录，但以下冲突内容不得继续执行：

- `2026-06-21-assistant-ui-thread-runtime-implementation.md` 中 `ToolFallback.requires-action -> respondToApproval` 的消息内审批；
- `2026-06-21-desktop-agent-mvp-integration-implementation.md` 中用 `respondToApproval` 直接恢复单个工具审批的旧约定；
- `2026-06-21-dlubal-rfem-mcp-composer-ui-implementation.md` 中旧 Composer 审批卡和旧 decision 展示；
- `2026-06-27-assistant-ui-langchain-runtime.md` 中页面顶部 `LangChainInterruptPanel` 的 Reject/Continue 布局；
- `2026-07-17-dual-axis-context-engineering-implementation.md` 中针对旧 panel/fallback 的审批匹配与状态延续。

仍然保留并继续复用：LangGraph checkpoint/interrupt/resume、`useLangChainSubmit`、assistant-ui `MessagePrimitive.GroupedParts`、`ToolGroup`、本地 `ToolFallback` 的参数/执行状态/结果展示，以及现有 LangGraph runtime。Task 10 必须一次性移除顶部和消息内两个旧审批入口；Task 11 只负责新增无动作的审批摘要与执行状态投影。

## 官方兼容性说明

锁定版本的 `HumanInTheLoopMiddleware(interrupt_on=...)` 会在初始化时把输入映射复制成自己的精确工具名 `dict`；未配置的工具默认自动批准，且没有 `*` 通配符。OpenDesign 的 MCP 工具又由 `RuntimeMCPToolsMiddleware` 在每个 Run 内动态发现，因此不能把未知名称预先交给 `create_deep_agent(interrupt_on=...)` 便捷参数。官方 custom middleware 文档同时明确警告不要在初始化后修改 middleware 实例属性，因为同一实例会服务并发 Run。

本计划采用以下最小兼容层，并以测试锁住：

1. `params/middleware/approval/` 作为 `middleware=` 参数的内部深模块，公开接口只负责创建审批 middleware；不创建 `app.agent.approval` 或 `params/approval` 顶层包；
2. 审批 middleware 通过公开 `state_schema` 属性贡献 `ApprovalMiddlewareState(AgentState)`，不启用顶层 `state_schema=` 参数，也不把审批字段传播给无关子代理；
3. runtime MCP discovery 把当前 Run 的稳定身份、精确 adapter 工具名和 annotations 写入 run-scoped registry，不修改任何共享 middleware 实例属性；
4. 审批 middleware 的 `aafter_model` 先验证每个外部 tool call 都有唯一 evaluation，再只为本批次 `human_required` 调用构造一个不可变的官方 `HumanInTheLoopMiddleware(exact_configs)`，并委托它的公开 `aafter_model` hook；实际 interrupt、完整 decision 数量校验、reject ToolMessage 和 Resume 继续由官方实现完成，外层只从公开返回 update 生成 exact-ID `HumanApprovalResolution`；
5. `create_deep_agent(interrupt_on=...)` 便捷参数保持省略，`params/interrupt_on/` 仍为空参数 facade；`params/store/` 仍由 Agent Server runtime 持有，审批 Store adapter 只是 middleware 的内部依赖；
6. 删除 `RuntimeMCPToolsMiddleware` 当前手写的 `interrupt()`、`apply_human_decision()` 和 `edit` 路径。

这是已批准 spec 的锁定版本实现方式，不改变产品语义或框架边界。若未来官方增加动态工具配置或通配接口，应删除按批次委托层并恢复便捷参数，不保留双路径。

## Locked Official References

- Claude Cowork modes/permissions: <https://support.claude.com/en/articles/13345190-get-started-with-claude-cowork>
- Claude Team/Enterprise permission behavior: <https://support.claude.com/en/articles/13455879-use-claude-cowork-on-team-and-enterprise-plans>
- Deep Agents HITL: <https://docs.langchain.com/oss/python/deepagents/human-in-the-loop>
- LangChain HITL and conditional `when`: <https://docs.langchain.com/oss/python/langchain/human-in-the-loop>
- LangChain custom middleware/dynamic tools: <https://docs.langchain.com/oss/python/langchain/middleware/custom>
- LangChain custom middleware State schema: <https://docs.langchain.com/oss/python/langchain/middleware/custom#custom-state-schema>
- Deep Agents `create_deep_agent` API and middleware/state ownership: <https://reference.langchain.com/python/deepagents/graph/create_deep_agent>
- LangGraph persistence and Store: <https://docs.langchain.com/oss/python/langgraph/persistence#store>
- Agent Server Store item API: <https://docs.langchain.com/langsmith/agent-server-api/store/store-or-update-an-item>
- Agent Server thread state API: <https://docs.langchain.com/langsmith/agent-server-api/threads/update-thread-state>
- Agent Server background Run API and `multitask_strategy`: <https://docs.langchain.com/langsmith/agent-server-api/thread-runs/create-background-run>
- LangGraph time travel and `update_state` checkpoint semantics: <https://docs.langchain.com/langsmith/human-in-the-loop-time-travel>
- assistant-ui Tool UI: <https://www.assistant-ui.com/docs/tools/tool-ui>
- assistant-ui ToolFallback: <https://www.assistant-ui.com/docs/ui/tool-fallback>
- assistant-ui ToolGroup: <https://www.assistant-ui.com/docs/ui/tool-group>
- assistant-ui Composer primitives: <https://www.assistant-ui.com/docs/api-reference/primitives/composer>
- assistant-ui LangGraph interrupts: <https://www.assistant-ui.com/docs/runtimes/langgraph/interrupts>
- DeepSeek V4 compatibility: <https://api-docs.deepseek.com/news/news260424/>
- DeepSeek thinking mode: <https://api-docs.deepseek.com/guides/thinking_mode/>
- DeepSeek JSON output: <https://api-docs.deepseek.com/guides/json_mode/>

Before implementing a task, re-open the corresponding official page and inspect the locked package type/source if the public documentation does not spell out a signature. Do not replace these framework seams from memory.

## 本地实现冲突审计（2026-07-19）

- File Map 中全部 `Modify/Delete` 路径已在本地存在，全部 `Create` 路径当前不存在；没有“创建目标已存在”或“修改目标缺失”的路径级冲突。
- 当前审批入口确实有两条：`LangChainInterruptPanel` 使用 `useLangChainRespondAll`，本地 `ToolFallback` 还包含 `respondToApproval` 动作。Task 10 必须在同一切片删除两条旧动作路径，只保留 `GroupedParts` / `ToolGroup` 和 Tool UI 展示。
- 当前 `RuntimeMCPToolsMiddleware` 仍包含 `apply_human_decision` 与自定义 interrupt 测试。Task 4 先提取稳定身份/registry，Task 7 再删除自定义审批分支并接入按批次官方 HITL；不得在两者并存的中间状态提交可发布版本。
- 当前锁定的 `@assistant-ui/react-langchain` 暴露 `useLangChainSubmit(values, options)`，锁定的 LangGraph SDK submit options 暴露 `command` 和 `multitaskStrategy`。因此 Dock 不继续复用只支持旧面板流程的 `respondAll`，也不使用 `threads.updateState` 模拟 CAS。
- Tauri 已有 `getrandom = "0.3"` 且 `process_supervisor.rs` 已使用 `getrandom::fill`；稳定 connector instance ID 复用该依赖，不新增随机 ID 包。
- 审计时计划涉及的代码路径没有未提交改动；实施时仍须逐任务重新检查 dirty worktree，不能据此覆盖之后出现的用户改动。

## File Map

### Agent Server

- Create: `apps/agent-server/app/agent/params/context_schema/types.py` — 只定义第五个 Run 字段使用的 `ApprovalMode`。
- Modify: `apps/agent-server/app/agent/params/context_schema/schema.py`、`apps/agent-server/app/agent/params/context_schema/__init__.py` — 接入严格可选 `approval_mode`。
- Create: `apps/agent-server/app/agent/params/middleware/approval/types.py`、`apps/agent-server/app/agent/params/middleware/approval/state.py` — 工具策略、身份、风险、evaluation、最终人工 resolution、reviewer schema 与 middleware 私有 State 扩展。
- Create: `apps/agent-server/app/agent/params/middleware/approval/store_repository.py` — runtime LangGraph Store namespace、默认值和读取失败语义；不提供 `store=` 参数。
- Create: `apps/agent-server/app/agent/params/middleware/approval/redaction.py`、`apps/agent-server/app/agent/params/middleware/approval/reviewer.py`、`apps/agent-server/app/agent/params/middleware/approval/policy.py` — 脱敏、独立 DeepSeek reviewer 与纯确定性策略矩阵。
- Create: `apps/agent-server/app/agent/params/middleware/approval/hitl.py`、`apps/agent-server/app/agent/params/middleware/approval/middleware.py`、`apps/agent-server/app/agent/params/middleware/approval/factory.py`、`apps/agent-server/app/agent/params/middleware/approval/__init__.py` — 按批次委托官方 HITL、Run 初始化、model-call evaluation 和 tool-call 最终门禁；`__init__.py` 保持无 import，稳定 seam 是具体 `factory.py`，避免与 sibling `runtime_mcp.py` 形成包初始化环。
- Modify: `apps/agent-server/app/agent/params/middleware/runtime_mcp.py`、`apps/agent-server/app/agent/params/middleware/runtime_mcp_config.py`、`apps/agent-server/app/agent/params/middleware/factory.py`、`apps/agent-server/app/agent/params/coverage.py` — 接入稳定工具身份、审批深模块和 middleware 顺序；`assembly.py` 不传 `state_schema`、`store` 或 `interrupt_on`。
- Modify: `apps/agent-server/tests/agent/test_schemas.py`、`apps/agent-server/tests/agent/test_runtime_mcp_config.py`、`apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`、`apps/agent-server/tests/agent/test_params.py`、`apps/agent-server/tests/agent/test_knowledge_graph_researcher_contract.py`、`apps/agent-server/tests/agent/test_subagent_stream.py` — schema、真实 adapter metadata、参数装配与当前子代理无外部 MCP 继承边界。
- Create: `apps/agent-server/tests/agent/test_approval_types.py`、`apps/agent-server/tests/agent/test_approval_store.py`、`apps/agent-server/tests/agent/test_approval_hitl.py`、`apps/agent-server/tests/agent/test_approval_redaction.py`、`apps/agent-server/tests/agent/test_approval_reviewer.py`、`apps/agent-server/tests/agent/test_approval_policy.py`、`apps/agent-server/tests/agent/test_approval_middleware.py`、`apps/agent-server/tests/agent/test_approval_hitl_integration.py` — 类型、Store、reviewer、矩阵、动态 HITL、最终门禁与 mixed batch。

### Desktop Host

- Create: `apps/desktop-host/src/assistant/approval/types.ts` — 与后端 state/store 对齐的窄类型。
- Create: `apps/desktop-host/src/assistant/approval/approvalApi.ts` — 官方 `client.store` 与只读/idle-mode `client.threads` 薄适配；task grant 不通过 `updateState`。
- Create: `apps/desktop-host/src/assistant/approval/ApprovalRuntimeProvider.tsx` — 默认/任务模式、Store 策略、草稿选择和 pending 状态。
- Create: `apps/desktop-host/src/assistant/approval/ApprovalModeSelector.tsx` — Claude 对齐三模式菜单。
- Create: `apps/desktop-host/src/assistant/approval/approvalInterrupts.ts` — interrupt/action/config/evaluation 归一化、task-grant state merge 与单次 `Command(resume, update)` 构造。
- Create: `apps/desktop-host/src/assistant/approval/ReadonlyToolArguments.tsx` — 脱敏、只读、统一阈值折叠。
- Create: `apps/desktop-host/src/assistant/approval/approvalToolStatus.ts` — 将 assistant-ui status/isError 与后端 evaluation/resolution 投影为无动作展示状态。
- Create: `apps/desktop-host/src/assistant/approval/ApprovalCard.tsx`、`apps/desktop-host/src/assistant/approval/ApprovalDock.tsx` — 四动作、逐项决定、仅 global policy 预写 Store、task grant 原子并入 Resume、Retry。
- Modify: `apps/desktop-host/src/assistant/RuntimeProvider.tsx`、`apps/desktop-host/src/assistant/modelCatalog.ts`、`apps/desktop-host/src/assistant/interrupts/LangGraphRunConfigProvider.tsx`、`apps/desktop-host/src/assistant/interrupts/useResolvedLangGraphInterrupts.ts`、`apps/desktop-host/src/assistant/ThreadView.tsx` — Provider、模式快照、checkpoint 恢复和 Dock 投影。
- Delete: `apps/desktop-host/src/assistant/interrupts/LangChainInterruptPanel.tsx` — 删除页面顶部 raw JSON/Continue 审批入口，不保留兼容空壳。
- Modify: `apps/desktop-host/src/tools/ComposerToolBar.tsx`、`apps/desktop-host/src/components/assistant-ui/thread.tsx`、`apps/desktop-host/src/components/assistant-ui/attachment.tsx`、`apps/desktop-host/src/components/assistant-ui/tool-fallback.tsx`、`apps/desktop-host/src/assistant/ThreadModelSelector.tsx` — 模式顺序、Dock 位置、等待期控件锁和无动作 Tool UI。
- Modify: `apps/desktop-host/src/mcp/McpServerManagerProvider.tsx`、`apps/desktop-host/src/plugins/PluginDetailsView.tsx`、`apps/desktop-host/src/lib/commands.ts`、`apps/desktop-host/src/lib/pluginCatalog.ts` — 三态策略、幂等迁移、运行后 visibility 重放和双控制面补偿。
- Delete: `apps/desktop-host/src/test/LangChainInterruptPanel.test.tsx` — 旧顶部审批测试迁移到 Dock 测试。
- Create: `apps/desktop-host/src/test/approvalApi.test.ts`、`apps/desktop-host/src/test/ApprovalRuntimeProvider.test.tsx`、`apps/desktop-host/src/test/LangGraphRunConfigProvider.test.tsx`、`apps/desktop-host/src/test/ApprovalModeSelector.test.tsx`、`apps/desktop-host/src/test/approvalInterrupts.test.ts`、`apps/desktop-host/src/test/ReadonlyToolArguments.test.tsx`、`apps/desktop-host/src/test/ApprovalDock.test.tsx`、`apps/desktop-host/src/test/approvalToolStatus.test.tsx`、`apps/desktop-host/src/test/toolPolicyMigration.test.ts` — 新审批合同测试。
- Modify: `apps/desktop-host/src/test/modelCatalog.test.ts`、`apps/desktop-host/src/test/ComposerToolBar.test.tsx`、`apps/desktop-host/src/test/ComposerActionRow.test.tsx`、`apps/desktop-host/src/test/ThreadModelSelector.test.tsx`、`apps/desktop-host/src/test/ThreadView.test.tsx`、`apps/desktop-host/src/test/tool-fallback.test.tsx`、`apps/desktop-host/src/test/McpServerManagerProvider.test.tsx`、`apps/desktop-host/src/test/PluginWorkspace.test.tsx` — 现有 UI、恢复、visibility 重放和无障碍回归。

### Tauri / RFEM provider

- Create: `apps/desktop-host/src-tauri/src/services/connector_instance_registry.rs` — app-data 中稳定不透明实例 ID。
- Create: `apps/desktop-host/src-tauri/src/services/agent_mcp_config.rs` — 原子写入官方 `.mcp.json` 的 server key + loopback type/url。
- Modify: `apps/desktop-host/src-tauri/src/domain/plugin_catalog.rs`、`apps/desktop-host/src-tauri/src/domain/mcp_server.rs`、`apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`、`apps/desktop-host/src-tauri/src/commands/agent_server.rs`、`apps/desktop-host/src-tauri/src/services/plugin_catalog.rs`、`apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs`、`apps/desktop-host/src-tauri/src/services/mod.rs`、`apps/desktop-host/src-tauri/src/lib.rs` — 暴露实例 ID、在 Agent Server 启动前同步 config、透传 annotations；复用现有 `getrandom` 依赖。
- Modify: `apps/desktop-host/src-tauri/src/services/mcp_tool_visibility.rs` 及同文件 Rust tests — 保持窄 boolean visibility boundary，并支持 Desktop 在每次运行后重放 Store policy。
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_visibility_routes.py` — 锁住完整 annotations 和 Block visibility；provider 生产代码原则上无需变更。
- Modify: `apps/agent-server/.mcp.example.json` — 文档化稳定 server key 形态；实际 `.mcp.json` 由 Tauri 迁移/写入。

### 正式文档与验证证据

- Create: `docs/design/claude-tool-approval-visual-baseline.md` — 实施时 Claude Desktop/Cowork 公开 UI 基线与 OpenDesign 差异。
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md`、`docs/current-architecture.md`、`docs/DEVELOPMENT_TESTING.md`、`apps/agent-server/CONTEXT.md`、`apps/desktop-host/CONTEXT.md` — 只记录实际完成能力、边界和验证证据。

---

### Task 1: 建立 Runtime Context 与审批 middleware 内部合同

**Files:**
- Create: `apps/agent-server/app/agent/params/context_schema/types.py`
- Modify: `apps/agent-server/app/agent/params/context_schema/schema.py`
- Modify: `apps/agent-server/app/agent/params/context_schema/__init__.py`
- Create: `apps/agent-server/app/agent/params/middleware/approval/__init__.py`
- Create: `apps/agent-server/app/agent/params/middleware/approval/types.py`
- Create: `apps/agent-server/app/agent/params/middleware/approval/state.py`
- Modify: `apps/agent-server/tests/agent/test_schemas.py`
- Create: `apps/agent-server/tests/agent/test_approval_types.py`

**Interfaces:**
- Consumes: LangChain `AgentState` middleware extension、Pydantic strict validation、Desktop `runConfig.custom.approval_mode`。
- Produces: `ApprovalMode`、`ToolPolicy`、`ToolIdentity`、`ApprovalEvaluation`、`HumanApprovalResolution`、`ReviewDecision`、`ApprovalMiddlewareState` 和严格五字段 `AgentRuntimeContext`；不启用顶层 `state_schema=`。

- [ ] **Step 1: 审查现有 schema diff，避免覆盖用户改动**

Run:

```powershell
cd D:\AI\Opendesign
git diff -- apps/agent-server/app/agent/params/context_schema apps/agent-server/app/agent/params/middleware apps/agent-server/tests/agent/test_schemas.py
```

Expected: 记录现有差异；后续 patch 只追加审批字段和测试。

- [ ] **Step 2: 先写失败的类型与严格 schema 测试**

Create `apps/agent-server/tests/agent/test_approval_types.py` with these assertions:

```python
import pytest
from pydantic import ValidationError

from app.agent.params.middleware.approval.types import ReviewDecision, ToolIdentity
from app.agent.params.middleware.approval.state import ApprovalMiddlewareState


def test_tool_identity_key_is_stable_and_unambiguous() -> None:
    identity = ToolIdentity(
        connector_instance_id="ci_0123456789abcdef0123456789abcdef",
        tool_name="run_rfem_script",
    )
    assert identity.key == "ci_0123456789abcdef0123456789abcdef:run_rfem_script"


@pytest.mark.parametrize(
    ("decision", "risk_codes"),
    [("allow", ["SCOPE_MISMATCH"]), ("ask", ["NONE"]), ("deny", ["NONE"])],
)
def test_review_decision_rejects_invalid_risk_combinations(
    decision: str,
    risk_codes: list[str],
) -> None:
    with pytest.raises(ValidationError):
        ReviewDecision(decision=decision, risk_codes=risk_codes, reason="invalid")


def test_model_cannot_emit_review_failure() -> None:
    with pytest.raises(ValidationError):
        ReviewDecision(
            decision="ask",
            risk_codes=["REVIEW_FAILURE"],
            reason="provider failed",
        )


def test_middleware_state_declares_only_approval_extensions() -> None:
    assert set(ApprovalMiddlewareState.__annotations__) == {
        "task_approval_mode",
        "active_run_approval_mode",
        "task_approval_grants",
        "approval_evaluations",
        "human_approval_resolutions",
        "auto_review_failure_streak",
        "auto_degraded",
    }
```

Extend `test_schemas.py` to assert exact context fields now include optional `approval_mode`, its missing value remains `None`, and invalid/case-mismatched values fail strict validation. The Store/policy layer—not Pydantic—resolves a missing value to the effective Auto default, so an existing task mode can still win. Assert `params/state_schema/__init__.py` still exports nothing and `PARAMETER_COVERAGE["state_schema"].passed is False`；middleware State 的安装行为留给 Task 7 的真实 agent test。

- [ ] **Step 3: 运行测试并确认缺少新模块/字段**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests/agent/test_approval_types.py tests/agent/test_schemas.py
```

Expected: FAIL；错误来自 `params.middleware.approval` 不存在或 `approval_mode`/middleware state keys 缺失，而不是环境变量或导入路径。

- [ ] **Step 4: 实现窄领域类型与 reviewer 本地校验**

Create `params/context_schema/types.py` first:

```python
from typing import Literal

ApprovalMode = Literal["manual", "auto", "skip"]
```

Re-export it from `params/context_schema/__init__.py`. Then create `params/middleware/approval/types.py` around this exact internal shape:

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypedDict

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.agent.params.context_schema.types import ApprovalMode


ToolPolicy = Literal["always_allow", "ask", "block"]
ToolRisk = Literal["read_only", "write", "destructive", "unknown"]
ApprovalOutcome = Literal["auto_allow", "auto_deny", "human_required", "blocked"]
ApprovalSource = Literal[
    "connector",
    "tool_policy",
    "reserved_action",
    "mode",
    "task_grant",
    "reviewer",
    "review_failure",
]
RiskCode = Literal[
    "PROMPT_INJECTION",
    "DATA_EXFILTRATION",
    "SECRET_EXPOSURE",
    "SCOPE_MISMATCH",
    "PRIVILEGE_ESCALATION",
    "POLICY_TAMPERING",
    "UNTRUSTED_INSTRUCTION",
    "AMBIGUOUS_ACTION",
    "REVIEW_FAILURE",
    "NONE",
]


@dataclass(frozen=True)
class ToolIdentity:
    connector_instance_id: str
    tool_name: str

    @property
    def key(self) -> str:
        return f"{self.connector_instance_id}:{self.tool_name}"


class TaskGrant(TypedDict):
    connector_instance_id: str
    tool_name: str
    granted_at: str


class ApprovalEvaluation(TypedDict):
    tool_call_id: str
    connector_instance_id: str
    tool_name: str
    adapter_tool_name: str
    mode: ApprovalMode
    outcome: ApprovalOutcome
    source: ApprovalSource
    risk: ToolRisk
    risk_codes: list[RiskCode]
    reason: str
    reserved_action: bool


class HumanApprovalResolution(TypedDict):
    tool_call_id: str
    decision: Literal["approve", "reject"]


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["allow", "ask", "deny"]
    risk_codes: list[RiskCode] = Field(min_length=1)
    reason: str = Field(min_length=1, max_length=240)

    @model_validator(mode="after")
    def validate_risk_codes(self) -> "ReviewDecision":
        codes = set(self.risk_codes)
        if "REVIEW_FAILURE" in codes:
            raise ValueError("REVIEW_FAILURE is system-generated")
        if self.decision == "allow" and codes != {"NONE"}:
            raise ValueError("allow requires only NONE")
        if self.decision != "allow" and codes == {"NONE"}:
            raise ValueError("ask and deny require a concrete risk code")
        return self
```

Keep `params/middleware/approval/__init__.py` import-free. Sibling implementation files import concrete modules such as `approval.types` or `approval.factory`，不得让 package initialization 反向导入 `runtime_mcp.py`。The stable external seam for the parent middleware parameter is `approval.factory.create_approval_middleware(...)`.

- [ ] **Step 5: 定义 middleware 私有 State schema 与 Runtime Context**

Create `params/middleware/approval/state.py` using the official custom middleware shape:

```python
from __future__ import annotations

from typing import NotRequired

from langchain.agents.middleware import AgentState

from app.agent.params.context_schema.types import ApprovalMode
from app.agent.params.middleware.approval.types import (
    ApprovalEvaluation,
    HumanApprovalResolution,
    TaskGrant,
)


class ApprovalMiddlewareState(AgentState):
    task_approval_mode: NotRequired[ApprovalMode]
    active_run_approval_mode: NotRequired[ApprovalMode]
    task_approval_grants: NotRequired[list[TaskGrant]]
    approval_evaluations: NotRequired[list[ApprovalEvaluation]]
    human_approval_resolutions: NotRequired[list[HumanApprovalResolution]]
    auto_review_failure_streak: NotRequired[int]
    auto_degraded: NotRequired[bool]
```

Do not modify `params/state_schema/` and do not pass `state_schema=` from assembly. Add to `AgentRuntimeContext`:

```python
from app.agent.params.context_schema.types import ApprovalMode

approval_mode: ApprovalMode | None = None
```

Do not relax `extra="forbid"` or `strict=True`.

- [ ] **Step 6: 运行 schema tests**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests/agent/test_approval_types.py tests/agent/test_schemas.py
```

Expected: PASS；无 Pydantic warning；顶层 `state_schema` coverage 仍为 omitted，middleware schema 尚未被误当成 `create_deep_agent(state_schema=...)` 参数。

- [ ] **Step 7: 提交类型与状态骨架**

```powershell
cd D:\AI\Opendesign
git add -- apps/agent-server/app/agent/params/context_schema/types.py apps/agent-server/app/agent/params/context_schema/schema.py apps/agent-server/app/agent/params/context_schema/__init__.py apps/agent-server/app/agent/params/middleware/approval/__init__.py apps/agent-server/app/agent/params/middleware/approval/types.py apps/agent-server/app/agent/params/middleware/approval/state.py apps/agent-server/tests/agent/test_approval_types.py apps/agent-server/tests/agent/test_schemas.py
git diff --cached --check
git commit -m "feat(agent): define approval state contracts"
```

---

### Task 2: 实现 LangGraph Store 审批仓库与失败安全默认值

**Files:**
- Create: `apps/agent-server/app/agent/params/middleware/approval/store_repository.py`
- Create: `apps/agent-server/tests/agent/test_approval_store.py`

**Interfaces:**
- Consumes: `request.runtime.store` 提供的官方 `BaseStore.aget/aput/adelete`；不创建、不替换 `create_deep_agent(store=...)`。
- Produces: middleware 内部 Store adapter、settings namespace、每连接器工具 namespace、`auto` 缺省模式、缺失策略和 Store 故障的显式结果；`params/store/` 继续 runtime-owned。

- [ ] **Step 1: 写失败的 Store 合同测试**

Cover these exact cases with `InMemoryStore` plus a fake store whose `aget` raises `RuntimeError`:

```python
@pytest.mark.asyncio
async def test_missing_default_mode_resolves_to_auto() -> None:
    store = InMemoryStore()
    repository = ApprovalStoreRepository(store)
    assert await repository.get_default_mode() == "auto"


@pytest.mark.asyncio
async def test_tool_policy_is_scoped_by_connector_instance() -> None:
    store = InMemoryStore()
    repository = ApprovalStoreRepository(store)
    first = ToolIdentity("ci_first", "run_rfem_script")
    second = ToolIdentity("ci_second", "run_rfem_script")
    await repository.put_tool_policy(first, "always_allow")
    assert await repository.get_tool_policy(first) == "always_allow"
    assert await repository.get_tool_policy(second) is None


@pytest.mark.asyncio
async def test_store_failure_does_not_create_an_allow() -> None:
    repository = ApprovalStoreRepository(RaisingStore())
    result = await repository.try_get_tool_policy(ToolIdentity("ci", "tool"))
    assert result.available is False
    assert result.policy is None
```

- [ ] **Step 2: 确认测试因 repository 缺失而失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests/agent/test_approval_store.py
```

Expected: FAIL；只因 `ApprovalStoreRepository` 尚不存在。

- [ ] **Step 3: 实现固定 namespace 与版本化 value**

Implement these constants and methods in `params/middleware/approval/store_repository.py`:

```python
SETTINGS_NAMESPACE = ("opendesign", "approval", "settings")
SETTINGS_KEY = "defaults"
TOOLS_NAMESPACE_PREFIX = ("opendesign", "approval", "tools")
SCHEMA_VERSION = 1


def tool_namespace(identity: ToolIdentity) -> tuple[str, ...]:
    return (*TOOLS_NAMESPACE_PREFIX, identity.connector_instance_id)


class ApprovalStoreRepository:
    def __init__(self, store: BaseStore | None) -> None:
        self._store = store

    async def get_default_mode(self) -> ApprovalMode:
        if self._store is None:
            return "auto"
        item = await self._store.aget(SETTINGS_NAMESPACE, SETTINGS_KEY)
        value = item.value if item is not None else {}
        mode = value.get("default_mode")
        return mode if mode in {"manual", "auto", "skip"} else "auto"

    async def put_default_mode(self, mode: ApprovalMode) -> None:
        if self._store is None:
            raise RuntimeError("LangGraph Store is unavailable")
        await self._store.aput(
            SETTINGS_NAMESPACE,
            SETTINGS_KEY,
            {"schema_version": SCHEMA_VERSION, "default_mode": mode},
            index=False,
        )

    async def get_tool_policy(self, identity: ToolIdentity) -> ToolPolicy | None:
        if self._store is None:
            return None
        item = await self._store.aget(tool_namespace(identity), identity.tool_name)
        value = item.value if item is not None else {}
        policy = value.get("policy")
        return policy if policy in {"always_allow", "ask", "block"} else None
```

Add `put_tool_policy`, `delete_connector_policies` using paged `asearch`, and `try_get_*` methods returning frozen result objects with `available`, parsed value and a sanitized error code. Never put exception text into state/UI.

- [ ] **Step 4: 运行 Store tests 与类型 tests**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests/agent/test_approval_store.py tests/agent/test_approval_types.py
```

Expected: PASS；缺少 Store 时只返回缺省/不可用，不形成 `always_allow`。

- [ ] **Step 5: 提交 Store repository**

```powershell
cd D:\AI\Opendesign
git add -- apps/agent-server/app/agent/params/middleware/approval/store_repository.py apps/agent-server/tests/agent/test_approval_store.py
git diff --cached --check
git commit -m "feat(agent): add approval store repository"
```

---

### Task 3: 为连接器建立稳定实例 ID、官方 MCP config 与 annotations 透传

**Files:**
- Create: `apps/desktop-host/src-tauri/src/services/connector_instance_registry.rs`
- Create: `apps/desktop-host/src-tauri/src/services/agent_mcp_config.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/mod.rs`
- Modify: `apps/desktop-host/src-tauri/src/domain/plugin_catalog.rs`
- Modify: `apps/desktop-host/src-tauri/src/domain/mcp_server.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/plugin_catalog.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs`
- Modify: `apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`
- Modify: `apps/desktop-host/src-tauri/src/commands/agent_server.rs`
- Modify: `apps/desktop-host/src-tauri/src/lib.rs`
- Modify: `apps/desktop-host/src/lib/pluginCatalog.ts`
- Modify: `apps/agent-server/.mcp.example.json`
- Modify: adjacent Rust tests and `apps/mcp-providers/dlubal-rfem/tests/test_visibility_routes.py`

**Interfaces:**
- Consumes: Tauri `AppHandle.path().app_data_dir()`、现有 plugin id 和 runtime endpoint、FastMCP visibility snapshot 的 `annotations`。
- Produces: `connectorInstanceId`（`ci_` + 32 hex）、原子 `.mcp.json` server key、UI 可见 annotations；不向 Agent Server 暴露命令、cwd、env、token、PID 或端口元数据。

- [ ] **Step 1: 写稳定 ID 与 config writer 的失败测试**

Add Rust tests for all of these facts:

```rust
#[test]
fn ensure_instance_id_is_stable_until_removed() {
    let directory = tempfile::tempdir().unwrap();
    let first = ensure_connector_instance_id(directory.path(), "dlubal-rfem-mcp_server").unwrap();
    let second = ensure_connector_instance_id(directory.path(), "dlubal-rfem-mcp_server").unwrap();
    assert_eq!(first, second);
    assert!(first.starts_with("ci_"));
    assert_eq!(first.len(), 35);
}

#[test]
fn removing_then_ensuring_creates_a_new_instance_id() {
    let directory = tempfile::tempdir().unwrap();
    let first = ensure_connector_instance_id(directory.path(), "dlubal-rfem-mcp_server").unwrap();
    remove_connector_instance_id(directory.path(), "dlubal-rfem-mcp_server").unwrap();
    let second = ensure_connector_instance_id(directory.path(), "dlubal-rfem-mcp_server").unwrap();
    assert_ne!(first, second);
}

#[test]
fn completed_bootstrap_does_not_reinstall_a_removed_connector() {
    let directory = tempfile::tempdir().unwrap();
    let first = ensure_connector_instance_id(directory.path(), "dlubal-rfem-mcp_server").unwrap();
    mark_connector_bootstrap_completed(directory.path()).unwrap();
    remove_connector_instance_id(directory.path(), "dlubal-rfem-mcp_server").unwrap();
    let registry = load_connector_instance_registry(directory.path()).unwrap();
    assert!(registry.bootstrap_completed);
    assert!(!registry.instances.values().any(|value| value == &first));
}

#[test]
fn mcp_config_contains_only_official_loopback_connection_fields() {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().join(".mcp.json");
    write_agent_mcp_connection(&path, "ci_0123456789abcdef0123456789abcdef", "http://127.0.0.1:8765/mcp").unwrap();
    let value: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap();
    assert_eq!(value["mcpServers"]["ci_0123456789abcdef0123456789abcdef"]["type"], "http");
    assert_eq!(value["mcpServers"]["ci_0123456789abcdef0123456789abcdef"]["url"], "http://127.0.0.1:8765/mcp");
    assert_eq!(value["mcpServers"]["ci_0123456789abcdef0123456789abcdef"].as_object().unwrap().len(), 2);
}
```

Extend the provider visibility test to assert `readOnlyHint` and `destructiveHint` are returned for every tool. Extend Rust serde tests to show `McpVisibleTool.annotations` survives JSON decoding.

- [ ] **Step 2: 运行 targeted Cargo/provider tests 并确认失败**

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test connector_instance_registry
cargo test agent_mcp_config
cargo test mcp_visible_tool

cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q tests/test_visibility_routes.py
```

Expected: Rust tests FAIL because services/fields do not exist；provider 新 annotation assertion 应先验证现有生产 route 已经满足并 PASS。

- [ ] **Step 3: 实现 app-data 实例注册表**

Use `getrandom::fill` to generate 16 random bytes, hex encode them locally, and serialize this shape atomically via temp file + rename:

```json
{
  "schemaVersion": 1,
  "bootstrapCompleted": true,
  "instances": {
    "dlubal-rfem-mcp_server": "ci_0123456789abcdef0123456789abcdef"
  }
}
```

Validate loaded IDs with `^ci_[0-9a-f]{32}$`; a malformed registry must return an error rather than silently rotate authorization identity. `ensure_connector_instance_id` reuses an existing value; only explicit removal rotates it. `bootstrapCompleted` lets the current source-present RFEM provider migrate to installed exactly once; after a logical uninstall, later catalog reads must not silently recreate the instance.

- [ ] **Step 4: 实现官方 MCP config 同步**

`agent_mcp_config.rs` must:

- read existing JSON and preserve other server entries;
- remove the legacy `dlubal_rfem` entry only when writing the RFEM connector migration;
- write exactly `{ "type": "http", "url": endpoint }` under the stable instance ID;
- validate loopback HTTP URL before writing;
- write formatted UTF-8 JSON to a sibling temporary file and atomically replace the target;
- never write token, headers, process metadata or visibility state.

Also provide `remove_agent_mcp_connection(path, connector_instance_id)`, preserving every unrelated server key and atomically removing only the exact uninstalled instance.

Call the writer after instance ID resolution and before reporting a successful running snapshot. Keep the server key stable when port/endpoint changes.

Change `start_agent_server` to receive `tauri::AppHandle`, run the one-time RFEM bootstrap migration, and sync the official config before spawning LangGraph. If the registry contains an installed RFEM instance, write that exact server key; if bootstrap is already complete and the connector is logically uninstalled, remove the legacy/configured RFEM entry and do not recreate an instance. This guarantees the Agent Server never starts its first discovery against the legacy semantic server key. Reuse the existing `default_agent_server_cwd().join(".mcp.json")` path helper; unit-test the `_from(path, app_data_dir)` functions with temporary directories.

Add a logical `uninstall_plugin` command for this existing preflight-based first-party install model: stop the MCP process, remove its official config entry, then remove its instance registry record and reload catalog state. It must not delete the repository/provider package or `.venv`. A failed stop/config removal leaves the registry record intact; a successful uninstall returns the removed `connectorInstanceId` so Desktop can clean Agent Store policies. Reinstall runs the existing preflight and creates a new opaque instance ID.

Use an explicit result contract:

```rust
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct McpServerUninstallResult {
    pub server_id: String,
    pub connector_instance_id: String,
}
```

- [ ] **Step 5: 暴露实例 ID 和 annotations，不改变 plugin catalog ID**

Add fields:

```rust
pub struct PluginCatalogEntry {
    pub id: String,
    pub connector_instance_id: Option<String>,
    pub name: String,
    pub version: String,
    pub description: String,
    pub kind: String,
    pub install_state: String,
}

pub struct McpVisibleTool {
    pub key: String,
    pub name: String,
    pub title: Option<String>,
    pub description: Option<String>,
    pub tags: Vec<String>,
    pub enabled: bool,
    pub annotations: serde_json::Map<String, serde_json::Value>,
}
```

Mirror them in TypeScript:

```ts
export type McpToolAnnotations = {
  title?: string;
  readOnlyHint?: boolean;
  destructiveHint?: boolean;
  idempotentHint?: boolean;
  openWorldHint?: boolean;
};

export type PluginCatalogEntry = {
  id: string;
  connectorInstanceId?: string;
  name: string;
  version: string;
  description: string;
  kind: "mcp" | "native" | "frontend";
  installState: PluginInstallState;
};
```

Do not replace `plugin.id`; it remains the lifecycle/catalog ID. Store policies use only `connectorInstanceId`.

Change catalog install-state resolution to use the connector registry after the one-time bootstrap migration, not permanent source-file presence. `install_plugin` runs the existing preflight and then ensures/persists a new instance ID; `list_plugins` returns `installed` only while that registry record exists. This makes logical uninstall/reinstall observable without deleting development source files.

- [ ] **Step 6: 更新 example config 与验证**

Change `.mcp.example.json` to the valid illustrative server key `ci_0123456789abcdef0123456789abcdef` and add a note in its adjacent documentation that Tauri owns the actual file. Then run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo fmt -- --check
cargo test
cargo check

cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q tests/test_visibility_routes.py
```

Expected: all commands exit 0; config tests prove only `type` and `url` cross the boundary.

- [ ] **Step 7: 提交稳定身份与 config 控制面**

```powershell
cd D:\AI\Opendesign
git add -- apps/desktop-host/src-tauri/src/services/connector_instance_registry.rs apps/desktop-host/src-tauri/src/services/agent_mcp_config.rs apps/desktop-host/src-tauri/src/services/mod.rs apps/desktop-host/src-tauri/src/domain/plugin_catalog.rs apps/desktop-host/src-tauri/src/domain/mcp_server.rs apps/desktop-host/src-tauri/src/services/plugin_catalog.rs apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs apps/desktop-host/src-tauri/src/commands/mcp_servers.rs apps/desktop-host/src-tauri/src/commands/agent_server.rs apps/desktop-host/src-tauri/src/lib.rs apps/desktop-host/src/lib/pluginCatalog.ts apps/agent-server/.mcp.example.json apps/mcp-providers/dlubal-rfem/tests/test_visibility_routes.py
git diff --cached --check
git commit -m "feat(desktop): persist connector instance identity"
```

---

### Task 4: 重构 Runtime MCP registry，保存原始工具身份并提供批次 HITL 输入

**Files:**
- Modify: `apps/agent-server/app/agent/params/middleware/runtime_mcp_config.py`
- Modify: `apps/agent-server/app/agent/params/middleware/runtime_mcp.py`
- Create: `apps/agent-server/app/agent/params/middleware/approval/hitl.py`
- Modify: `apps/agent-server/tests/agent/test_runtime_mcp_config.py`
- Modify: `apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`
- Create: `apps/agent-server/tests/agent/test_approval_hitl.py`

**Interfaces:**
- Consumes: official adapter prefix rule `f"{server_name}_{native_tool_name}"`、MCP metadata annotations、Task 1 approval types。
- Produces: per-Run registry entry containing stable identity + adapter name + native name + risk，以及供 Task 7 按当前模型批次创建不可变官方 HITL 的 exact-name config builder；不修改共享 middleware 属性。

- [ ] **Step 1: 删除旧自定义 HITL 行为的期望，先写新失败测试**

Replace tests that expect `interrupt_fn`, `edit`, `build_interrupt_payload` or `apply_human_decision` with tests for:

```python
def test_risk_classifier_fails_unknown_annotations_safe() -> None:
    assert classify_tool_risk(None) == "unknown"
    assert classify_tool_risk({"readOnlyHint": True}) == "read_only"
    assert classify_tool_risk({"readOnlyHint": False, "destructiveHint": False}) == "write"
    assert classify_tool_risk({"readOnlyHint": False, "destructiveHint": True}) == "destructive"


@pytest.mark.asyncio
async def test_discovery_keeps_native_and_adapter_names() -> None:
    registry = await middleware.discover_registry()
    entry = registry.tools_by_adapter_name["ci_abc_run_rfem_script"]
    assert entry.identity == ToolIdentity("ci_abc", "run_rfem_script")
    assert entry.adapter_tool_name == "ci_abc_run_rfem_script"
    assert entry.native_tool_name == "run_rfem_script"


def test_build_batch_hitl_configs_selects_only_human_required_calls() -> None:
    configs = build_batch_hitl_configs(
        tool_calls=[human_call, auto_allow_call, blocked_call],
        evaluations=[human_evaluation, auto_allow_evaluation, blocked_evaluation],
        registry=registry,
    )
    assert list(configs) == ["ci_abc_human_tool"]
    assert configs["ci_abc_human_tool"]["allowed_decisions"] == ["approve", "reject"]
```

Also assert missing、duplicate、adapter-name mismatch or stable-identity mismatch raises `ApprovalEvaluationError` before an official HITL instance is constructed. No config may contain `edit` or `respond`.

- [ ] **Step 2: 运行 targeted tests 并确认旧实现失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests/agent/test_runtime_mcp_config.py tests/agent/test_runtime_mcp_middleware.py tests/agent/test_approval_hitl.py
```

Expected: FAIL；旧 entry 没有 identity/native name，旧 middleware 仍直接调用 `interrupt()`，且 batch config builder 不存在。

- [ ] **Step 3: 强化 runtime MCP config 的稳定 server key**

Rename internal semantics from generic `name` to `connector_instance_id` while retaining JSON server-key parsing. Validate server keys with `ci_[0-9a-f]{32}`; during one release migration also accept only the exact legacy key `dlubal_rfem` and log a warning, never infer identity from URL/port/path.

The config object remains:

```python
@dataclass(frozen=True)
class RuntimeMCPServerConfig:
    connector_instance_id: str
    transport: str
    url: str
```

- [ ] **Step 4: 把 registry 变成 discovery/execution 单一职责**

Replace `RuntimeMCPToolEntry` with:

```python
@dataclass(frozen=True)
class RuntimeMCPToolEntry:
    identity: ToolIdentity
    adapter_tool_name: str
    native_tool_name: str
    connector_instance_id: str
    transport: str
    url: str
    tool: BaseTool
    metadata: dict[str, Any]
    risk: ToolRisk


@dataclass(frozen=True)
class RuntimeMCPRegistry:
    tools_by_adapter_name: dict[str, RuntimeMCPToolEntry]
```

Derive `native_tool_name` only by removing the exact prefix `f"{connector_instance_id}_"` that the official adapter just added. If it is absent, fail discovery. Remove `McpReviewPolicy`, `HITLDecisionError`, `interrupt_fn`, `build_interrupt_payload`, `apply_human_decision` and all `edit` handling.

- [ ] **Step 5: 创建无共享变异的批次 HITL config builder**

Create `params/middleware/approval/hitl.py`. It validates every current external tool call against exactly one evaluation, then returns configs only for `human_required` calls:

```python
def build_batch_hitl_configs(
    *,
    tool_calls: Sequence[ToolCall],
    evaluations: Sequence[ApprovalEvaluation],
    registry: RuntimeMCPRegistry,
    reserved_tool_names: AbstractSet[str] = frozenset(),
) -> dict[str, InterruptOnConfig]:
    configs: dict[str, InterruptOnConfig] = {}
    for tool_call in tool_calls:
        entry = registry.tools_by_adapter_name.get(tool_call["name"])
        if entry is not None:
            evaluation = require_matching_evaluation(tool_call, entry, evaluations)
            description = tool_review_description(entry)
        elif tool_call["name"] in reserved_tool_names:
            evaluation = require_reserved_evaluation(tool_call, evaluations)
            description = reserved_tool_review_description(tool_call)
        else:
            continue
        if evaluation["outcome"] == "human_required":
            configs[tool_call["name"]] = {
                "allowed_decisions": ["approve", "reject"],
                "description": description,
            }
    return configs
```

`require_matching_evaluation` and `require_reserved_evaluation` fail closed on missing、duplicate、malformed or mismatched tool-call ID/name/identity. The builder is pure and creates a fresh dictionary for each model batch. It must not instantiate or mutate middleware；Task 7 owns the one official delegate call and derives `reserved_tool_names` only from trusted Agent-owned metadata. Native Deep Agents tools and knowledge-graph subagent tools are ignored by passing an empty reserved set unless explicitly marked by that trusted metadata.

- [ ] **Step 6: 保留 runtime execution override，移除审批执行**

`RuntimeMCPToolsMiddleware.awrap_tool_call` now only:

1. resolves the per-Run registry entry;
2. passes non-MCP calls through;
3. overrides `request.tool` with the discovered MCP tool;
4. calls the next handler.

Approval and deny behavior moves entirely to Task 7. Discovery does not receive a HITL middleware dependency and does not mutate any cross-Run object.

- [ ] **Step 7: 运行 registry/HITL tests**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests/agent/test_runtime_mcp_config.py tests/agent/test_runtime_mcp_middleware.py tests/agent/test_approval_hitl.py
```

Expected: PASS；生产源码中不再出现自定义 `interrupt()`、injected `interrupt_fn` 或共享 `hitl.interrupt_on` 变异；允许测试断言 forbidden `edit`/`respond` 字符串不存在。

- [ ] **Step 8: 提交 registry 与批次 HITL 配置**

```powershell
cd D:\AI\Opendesign
git add -- apps/agent-server/app/agent/params/middleware/runtime_mcp.py apps/agent-server/app/agent/params/middleware/runtime_mcp_config.py apps/agent-server/app/agent/params/middleware/approval/hitl.py apps/agent-server/tests/agent/test_runtime_mcp_config.py apps/agent-server/tests/agent/test_runtime_mcp_middleware.py apps/agent-server/tests/agent/test_approval_hitl.py
git diff --cached --check
git commit -m "refactor(agent): prepare runtime tools for official hitl"
```

---

### Task 5: 实现独立 DeepSeek reviewer、脱敏与结构化故障语义

**Files:**
- Create: `apps/agent-server/app/agent/params/middleware/approval/redaction.py`
- Create: `apps/agent-server/app/agent/params/middleware/approval/reviewer.py`
- Create: `apps/agent-server/tests/agent/test_approval_redaction.py`
- Create: `apps/agent-server/tests/agent/test_approval_reviewer.py`

**Interfaces:**
- Consumes: `ModelEnvironment.deepseek_api_key`、最近用户意图、MCP description/annotations、完整但脱敏的 tool args。
- Produces: 独立 `deepseek-v4-flash` JSON-mode reviewer、`allow/ask/deny` 或系统生成的 `REVIEW_FAILURE`；最大并发 4，结果保持输入顺序。

- [ ] **Step 1: 写脱敏与 reviewer 配置的失败测试**

Cover at least:

```python
def test_redaction_keeps_rfem_code_but_masks_embedded_secrets() -> None:
    value = {
        "code": "app.open_model('demo')\napi_key = 'sk-secret-value'\napp.calculate_all()",
        "password": "plain-secret",
    }
    redacted = redact_for_review(value)
    assert "app.open_model('demo')" in redacted["code"]
    assert "app.calculate_all()" in redacted["code"]
    assert "sk-secret-value" not in json.dumps(redacted)
    assert redacted["password"] == "[REDACTED]"


def test_reviewer_uses_dedicated_v4_flash_json_mode(monkeypatch) -> None:
    init = Mock()
    monkeypatch.setattr("app.agent.params.middleware.approval.reviewer.init_chat_model", init)
    create_reviewer(ModelEnvironment(openai_api_key="o", deepseek_api_key="d"))
    init.assert_called_once_with(
        "deepseek-v4-flash",
        model_provider="deepseek",
        api_key="d",
        max_tokens=4096,
        timeout=30,
        max_retries=2,
        reasoning_effort="high",
        extra_body={"thinking": {"type": "enabled"}},
    )
```

Use a fake model to assert `with_structured_output(ReviewDecision, method="json_mode", include_raw=True)` and that no `temperature`, `tool_choice`, task model ID or fallback model appears.

- [ ] **Step 2: 写 reviewer failure 与并发顺序测试**

Add async tests for timeout、provider exception、`parsed=None`、extra field、illegal risk combination and four-way concurrency. The observable contract is:

```python
assert failure.decision == "ask"
assert failure.risk_codes == ["REVIEW_FAILURE"]
assert failure.reason == "Automatic review unavailable; approval is required."
```

Use an active-counter fake runnable to prove `max(active) <= 4`; complete requests out of order and assert results remain in original tool-call order.

- [ ] **Step 3: 运行 reviewer tests 并确认模块缺失**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests/agent/test_approval_redaction.py tests/agent/test_approval_reviewer.py
```

Expected: FAIL；失败点是待实现 API，而不是网络访问。测试不得调用真实 DeepSeek。

- [ ] **Step 4: 实现递归脱敏**

`redaction.py` must recursively copy input values and:

- fully mask keys matching `api_key|apikey|token|password|passwd|secret|authorization|cookie|credential` case-insensitively;
- mask bearer tokens、以 `sk-` 开头的 token、明显的 `NAME=value` secret assignments inside strings;
- preserve non-secret RFEM `code/script/source/content` completely, including line breaks;
- cap container depth at 20 and replace deeper content with `[REDACTED:MAX_DEPTH]`;
- never mutate the original tool args.

Expose `redact_for_review(value: object) -> object` and `sanitize_reason(reason: str) -> str`; reviewer raw exceptions must not pass through either API.

- [ ] **Step 5: 实现官方初始化与完整 reviewer prompt**

Use this factory configuration exactly:

```python
def create_reviewer(model_environment: ModelEnvironment):
    model = init_chat_model(
        "deepseek-v4-flash",
        model_provider="deepseek",
        api_key=model_environment.deepseek_api_key,
        max_tokens=4096,
        timeout=30,
        max_retries=2,
        reasoning_effort="high",
        extra_body={"thinking": {"type": "enabled"}},
    )
    return model.with_structured_output(
        ReviewDecision,
        method="json_mode",
        include_raw=True,
    )
```

The system prompt must state all of the following in plain text: only JSON output；the three decisions；all allowed risk codes；`allow` only with `NONE`；RFEM modification/destruction alone is not a risk；ask/deny only for injection, exfiltration, secret exposure, scope mismatch, privilege escalation, policy tampering, untrusted instruction or material ambiguity；one valid JSON example `{"decision":"allow","risk_codes":["NONE"],"reason":"The call matches the user's RFEM request."}`.

The user message is a JSON document with `user_intent`、connector instance/display name、native tool name、description、annotations and redacted args. Do not include Store layout、unrelated history、credentials or previous reviewer messages.

- [ ] **Step 6: 实现失败转换与批量审查**

Create an internal result type that distinguishes valid model decisions from system failure. `review_calls(calls: Sequence[ReviewCallInput]) -> list[ReviewResult]` uses `asyncio.Semaphore(4)` and `asyncio.gather`; each call has no shared conversational history. `include_raw` is inspected only to decide parse success, then discarded. Never write raw/reasoning into logs, State or return objects.

- [ ] **Step 7: 运行 tests 并提交**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests/agent/test_approval_redaction.py tests/agent/test_approval_reviewer.py tests/agent/test_approval_types.py

cd D:\AI\Opendesign
git add -- apps/agent-server/app/agent/params/middleware/approval/redaction.py apps/agent-server/app/agent/params/middleware/approval/reviewer.py apps/agent-server/tests/agent/test_approval_redaction.py apps/agent-server/tests/agent/test_approval_reviewer.py
git diff --cached --check
git commit -m "feat(agent): add dedicated approval reviewer"
```

Expected: targeted tests PASS；commit contains no task-model factory change.

---

### Task 6: 实现确定性审批矩阵与 Auto 降级状态机

**Files:**
- Create: `apps/agent-server/app/agent/params/middleware/approval/policy.py`
- Create: `apps/agent-server/tests/agent/test_approval_policy.py`

**Interfaces:**
- Consumes: connector availability、ToolPolicy、reserved flag、frozen mode、task grant、risk、reviewer result、prior streak/degraded。
- Produces: one `ApprovalEvaluation` per tool call plus updated `auto_review_failure_streak` and `auto_degraded`；纯函数不调用 Store、模型或 MCP。

- [ ] **Step 1: 把 spec 模式矩阵写成参数化失败测试**

Create one case for every row and meaningful branch:

```python
@pytest.mark.parametrize(
    ("mode", "policy", "risk", "has_grant", "reserved", "expected"),
    [
        ("manual", "block", "read_only", False, False, "block"),
        ("auto", "block", "write", True, False, "block"),
        ("skip", "block", "destructive", True, False, "block"),
        ("manual", "always_allow", "write", False, False, "allow"),
        ("auto", "always_allow", "write", False, False, "review"),
        ("skip", "always_allow", "write", False, False, "allow"),
        ("manual", "ask", "read_only", False, False, "human"),
        ("auto", "ask", "read_only", False, False, "allow"),
        ("skip", "ask", "unknown", False, False, "allow"),
        ("manual", "ask", "write", True, False, "allow"),
        ("auto", "ask", "write", True, False, "review"),
        ("skip", "ask", "write", True, False, "allow"),
        ("manual", "ask", "write", True, True, "human"),
        ("auto", "always_allow", "read_only", False, True, "human"),
        ("skip", "ask", "read_only", False, True, "human"),
    ],
)
def test_mode_matrix(
    mode: ApprovalMode,
    policy: ToolPolicy,
    risk: ToolRisk,
    has_grant: bool,
    reserved: bool,
    expected: str,
) -> None:
    route = deterministic_route(
        PolicyInputs(
            connector_available=True,
            tool_policy=policy,
            reserved_action=reserved,
            mode=mode,
            has_task_grant=has_grant,
            risk=risk,
            auto_degraded=False,
        )
    )
    assert route.kind == expected
```

Add explicit tests that unknown is never treated as read-only, Store unavailable resolves effective policy to `ask`, connector unavailable returns blocked, and RFEM tool names never imply reserved action.

System-reserved classification is Agent-owned metadata, not provider-owned annotations or a name heuristic. For a native LangChain control-plane tool, only `tool.metadata["opendesign"]["reserved_action"] is True` marks it reserved; runtime MCP/provider metadata is never allowed to set this flag. No current RFEM tool carries Agent-owned control-plane metadata, so every RFEM operation remains ordinary. Add one synthetic native-tool test and one spoofed MCP `_meta` test to lock this trust boundary.

- [ ] **Step 2: 写 reviewer 映射和连续失败测试**

Assert:

- allow → `auto_allow` + streak 0；
- ask → `human_required` + streak unchanged；
- deny → `auto_deny` + streak + 1；
- system review failure → `human_required` + streak + 1；
- third deny/failure sets degraded；
- later write/destructive/unknown in same Run becomes `human_required` without reviewer；
- a valid allow before threshold resets streak；
- new Run initialization resets streak/degraded；
- read-only calls remain deterministic when Auto is degraded。

- [ ] **Step 3: 运行测试并确认 pure policy API 缺失**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests/agent/test_approval_policy.py
```

Expected: FAIL；不应触发 provider/model imports。

- [ ] **Step 4: 实现固定优先级和显式 route type**

Use a small discriminated result, not nested booleans:

```python
@dataclass(frozen=True)
class PolicyRoute:
    kind: Literal["allow", "block", "human", "review"]
    source: ApprovalSource
    reason: str


def deterministic_route(inputs: PolicyInputs) -> PolicyRoute:
    if not inputs.connector_available:
        return PolicyRoute("block", "connector", "Connector is unavailable.")
    if inputs.tool_policy == "block":
        return PolicyRoute("block", "tool_policy", "This tool is blocked.")
    if inputs.reserved_action:
        return PolicyRoute("human", "reserved_action", "This control-plane action requires approval.")
    if inputs.mode == "skip":
        return PolicyRoute("allow", "mode", "Skip allowed this call.")
    if inputs.mode == "manual":
        if inputs.tool_policy == "always_allow" or inputs.has_task_grant:
            return PolicyRoute("allow", "task_grant" if inputs.has_task_grant else "tool_policy", "Existing permission allowed this call.")
        return PolicyRoute("human", "mode", "Manual mode requires approval.")
    if inputs.risk == "read_only":
        return PolicyRoute("allow", "mode", "Auto allowed a read-only call.")
    if inputs.auto_degraded:
        return PolicyRoute("human", "review_failure", "Automatic review is degraded for this run.")
    return PolicyRoute("review", "reviewer", "Automatic review is required.")
```

The `always_allow`/task-grant branches intentionally do not bypass Auto review for non-read-only calls.

- [ ] **Step 5: 归并 reviewer results in original order**

Implement a reducer that emits the complete `ApprovalEvaluation` shape and applies streak/degraded in original tool-call order. If concurrent reviewer work finishes after the third failure, ignore its allow/deny for remaining calls and emit `human_required` with source `review_failure`; never let completion order alter state.

- [ ] **Step 6: 运行 tests 并提交**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests/agent/test_approval_policy.py tests/agent/test_approval_reviewer.py

cd D:\AI\Opendesign
git add -- apps/agent-server/app/agent/params/middleware/approval/policy.py apps/agent-server/tests/agent/test_approval_policy.py
git diff --cached --check
git commit -m "feat(agent): implement approval policy matrix"
```

Expected: full matrix and degradation tests PASS.

---

### Task 7: 接入审批 middleware 深模块、State 原子更新、官方 HITL 与最终执行门禁

**Files:**
- Create: `apps/agent-server/app/agent/params/middleware/approval/middleware.py`
- Create: `apps/agent-server/app/agent/params/middleware/approval/factory.py`
- Modify: `apps/agent-server/app/agent/params/middleware/factory.py`
- Modify: `apps/agent-server/app/agent/params/coverage.py`
- Modify: `apps/agent-server/tests/agent/test_params.py`
- Modify: `apps/agent-server/tests/agent/test_knowledge_graph_researcher_contract.py`
- Modify: `apps/agent-server/tests/agent/test_subagent_stream.py`
- Create: `apps/agent-server/tests/agent/test_approval_middleware.py`
- Create: `apps/agent-server/tests/agent/test_approval_hitl_integration.py`

**Interfaces:**
- Consumes: shared runtime MCP registry、reviewer、runtime Store、`AgentRuntimeContext.approval_mode`、`ApprovalMiddlewareState` 和 Task 4 batch config builder。
- Produces: `create_approval_middleware(...) -> ApprovalPolicyMiddleware` 窄接口、`abefore_agent` run snapshot、`ExtendedModelResponse + Command(update=...)` evaluations、每模型批次一个不可变官方 HITL delegate、结构化 `HumanApprovalResolution`、执行前 fail-closed gate；`create_deep_agent` remains唯一 graph assembly。

- [ ] **Step 1: 写 middleware 单元失败测试**

Test these cases with fake handlers and fake runtime/store:

- `abefore_agent` initializes missing task mode from runtime context/default Store and always resets streak/degraded for a new Run；
- `ApprovalPolicyMiddleware.state_schema is ApprovalMiddlewareState`，且 `assemble_agent_params()` 结果仍不含 `state_schema`；
- existing task mode is preserved when no explicit runtime mode is supplied；
- model response without external MCP tool calls does not call reviewer；
- evaluations are written with the AI message in one `ExtendedModelResponse.command.update`；
- `aafter_model` validates the whole external-call batch, constructs fresh exact configs, and delegates once to a fresh official `HumanInTheLoopMiddleware`；
- official delegate Resume 返回后，只按返回的 `ToolMessage.tool_call_id/status` 和当前批 human IDs 生成 approve/reject resolutions，不解析 rejection content；
- two interleaved model batches with different tool sets never share or accumulate HITL config；
- Store failure never creates an allow grant；
- tool gate does not call handler for unavailable connector、current Block、auto_deny、blocked、missing/duplicate/mismatched evaluation；
- tool gate calls handler for auto_allow and for human_required only when execution reaches it after HITL 且存在同 ID 的 `decision="approve"` resolution；
- final gate re-reads current Store policy so an approval followed by Block cannot execute。

- [ ] **Step 2: 写官方链集成失败测试**

Compile a small agent with the real `ApprovalPolicyMiddleware`（internally delegating to the real `HumanInTheLoopMiddleware`）、in-memory checkpointer/store and three fake runtime MCP tools. The mixed batch contract is:

```python
assert first_run["__interrupt__"][0].value["action_requests"] == [
    {"name": "ci_test_human_tool", "args": {"value": 2}, "description": "Human tool"}
]
assert external_calls == []

resumed = await graph.ainvoke(
    Command(resume={"decisions": [{"type": "approve"}]}),
    config={"configurable": {"thread_id": "thread-mixed"}},
)
assert external_calls == ["allow", "human"]
assert tool_message_for("ci_test_deny_tool", resumed).status == "error"
```

Add a two-action human batch with one approve and one reject. Prove the rejected tool is absent from external calls and the resumed state contains exactly:

```python
[
    {"tool_call_id": "call-human-approve", "decision": "approve"},
    {"tool_call_id": "call-human-reject", "decision": "reject"},
]
```

Also cover invalid/short decision lists proving official middleware raises rather than guessing, repeated recovery does not duplicate resolutions, and checkpoint recovery returns the same pending action.

- [ ] **Step 3: 运行 tests 并确认 integration 当前失败**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests/agent/test_approval_middleware.py tests/agent/test_approval_hitl_integration.py tests/agent/test_params.py
```

Expected: FAIL；当前 middleware factory 没有 approval middleware，旧 params test 尚未锁住 middleware-contributed State 和动态官方 HITL delegate。

- [ ] **Step 4: 实现 Run 初始化 hook**

`ApprovalPolicyMiddleware(AgentMiddleware[ApprovalMiddlewareState, AgentRuntimeContext])` declares `state_schema = ApprovalMiddlewareState` and async-only hooks. Its `abefore_agent` selects effective mode in this order:

1. explicit runtime `approval_mode`；
2. checkpoint `task_approval_mode`；
3. Store default (`auto` on missing/unavailable)。

It returns:

```python
{
    "task_approval_mode": effective_mode,
    "active_run_approval_mode": effective_mode,
    "auto_review_failure_streak": 0,
    "auto_degraded": False,
}
```

Because LangGraph Resume continues from the interrupted checkpoint instead of re-entering the start hook, the frozen snapshot survives Resume. Lock this assumption with the integration test; do not infer continuity from a new server run ID.

- [ ] **Step 5: 实现 model-call evaluation 与原子 state update**

`awrap_model_call` first awaits the task-model handler, obtains the final AI message tool calls, resolves calls present in the shared runtime MCP registry plus native tools carrying trusted Agent-owned `opendesign.reserved_action=True`, loads policies/grants, performs deterministic routing, reviews only required external calls, and returns:

```python
return ExtendedModelResponse(
    model_response=response,
    command=Command(
        update={
            "approval_evaluations": [*prior_evaluations, *new_evaluations],
            "auto_review_failure_streak": next_streak,
            "auto_degraded": next_degraded,
        }
    ),
)
```

Keep evaluations keyed by official `tool_call_id`; replace an older duplicate ID instead of appending it twice. Preserve history for prior tool calls so the Desktop Tool UI can render Auto/Skip status after the Run.

- [ ] **Step 6: 实现 tool-call 最终门禁**

For runtime MCP calls and trusted native reserved calls, `awrap_tool_call`:

1. reloads current `.mcp.json` and refreshes discovery for that connector；
2. reloads Store policy；
3. validates exactly one evaluation matching ID + adapter name + stable identity；
4. returns sanitized error `ToolMessage(status="error")` for unavailable/Block/auto_deny/blocked；
5. calls handler for auto_allow；
6. calls handler for human_required only when exactly one matching `HumanApprovalResolution(decision="approve")` exists；reject/missing/duplicate resolution fails closed and never calls handler。

Do not call reviewer at tool time and do not invoke `interrupt()` here.

Represent native reserved evaluations with `connector_instance_id="opendesign_control_plane"`, native tool name, risk `unknown`, and `reserved_action=True`. During `aafter_model`, build their exact batch configs only from Agent-owned tool metadata and merge them into the fresh per-batch config dictionary before constructing the official HITL delegate. They never read/write connector policy or task/global grants, and their Dock task/all actions remain disabled.

- [ ] **Step 7: 按当前批次委托官方 HITL**

`ApprovalPolicyMiddleware.aafter_model` must:

1. read the last `AIMessage` and current `approval_evaluations`；
2. derive `reserved_tool_names` only from Agent-owned metadata and call `build_batch_hitl_configs(...)`, which validates every runtime MCP/reserved call before filtering `human_required`；
3. return `None` when the exact config map is empty；
4. otherwise construct `HumanInTheLoopMiddleware(interrupt_on=configs)` locally and call `official_update = await official.aafter_model(state, runtime)` exactly once；
5. when Resume returns an update, collect only returned `ToolMessage(status="error")` IDs that belong to the current `human_required` batch；because allowed decisions are exactly approve/reject and this hook runs before ToolNode, matching IDs are `reject` and the remaining human IDs are `approve`；
6. merge the derived `HumanApprovalResolution` list by `tool_call_id` into `official_update` and return one state update containing both official messages and resolutions；
7. never parse ToolMessage content、never infer from frontend `isError`、never assign to `official.interrupt_on`、never cache the official instance on `self`、never call `interrupt()` directly。

On Resume the middleware hook re-runs, deterministically reconstructs the same config from checkpointed evaluations, and lets the official `interrupt()` receive the complete decision list. The implementation may inspect the official hook's public returned update, but must not call its private `_process_decision`. Add a concurrency test that pauses two threads with disjoint tool names and proves neither interrupt contains the other thread's action.

- [ ] **Step 8: 按可重试门禁顺序组装 middleware**

`approval/factory.py` accepts dependencies and returns one `ApprovalPolicyMiddleware`; the parent `params/middleware/factory.py` constructs one shared registry service and inserts that result. Required user middleware order:

```python
[
    create_runtime_tool_selection_middleware(),
    RuntimeMCPToolsMiddleware(registry_service=registry),
    create_tool_retry_middleware(),
    create_approval_middleware(
        registry_service=registry,
        model_environment=model_environment,
        logger=logger,
    ),
    create_runtime_model_middleware(model_environment, logger),
    create_model_retry_middleware(),
    create_current_user_time_middleware(),
]
```

This order lets runtime discovery inject tools before the model, lets the approval middleware write evaluations and then invoke the official HITL hook, and makes ToolRetry re-enter the final gate before each actual MCP attempt. Verify actual middleware hook order in integration tests rather than relying on list appearance alone.

`assembly.py` remains a pure collector and must not pass `state_schema`、`store`、`checkpointer` or `interrupt_on`. Update `coverage.py` accordingly: `state_schema` remains omitted because approval fields are contributed by middleware；`store` remains runtime-owned；`middleware` reason includes approval and per-batch official HITL delegation；`interrupt_on` remains omitted for the documented dynamic-name reason。Add a params test asserting the exact assembled key set did not gain any of those four parameters.

- [ ] **Step 9: 锁住当前子代理边界**

Extend `test_params.py`、`test_knowledge_graph_researcher_contract.py` and `test_subagent_stream.py` to prove the knowledge-graph researcher and Deep Agents general-purpose subagent do not receive runtime-discovered MCP tools、approval middleware or approval State fields. Runtime MCP tools are injected only into the top-level model request, and top-level `state_schema=` remains omitted, so approval State is not forwarded through the current Deep Agents subagent path. Do not invent a custom subagent manifest or speculative runtime guard: when a future subagent is intentionally given external MCP tools, that feature must add its own concrete approval middleware seam and tests in the same change. Do not add approval UI or MCP tools to the existing read-only knowledge researcher.

- [ ] **Step 10: 运行 Agent Server 全量 tests**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```

Expected: all tests PASS；no warnings about sync hooks in async graph；no shared middleware attribute mutation；mixed batch executes zero external tools before Resume and only allowed tools after Resume。

- [ ] **Step 11: 提交完整后端审批闭环**

```powershell
cd D:\AI\Opendesign
git add -- apps/agent-server/app/agent/params/middleware/approval/middleware.py apps/agent-server/app/agent/params/middleware/approval/factory.py apps/agent-server/app/agent/params/middleware/factory.py apps/agent-server/app/agent/params/coverage.py apps/agent-server/tests/agent/test_params.py apps/agent-server/tests/agent/test_knowledge_graph_researcher_contract.py apps/agent-server/tests/agent/test_subagent_stream.py apps/agent-server/tests/agent/test_approval_middleware.py apps/agent-server/tests/agent/test_approval_hitl_integration.py
git diff --cached --check
git commit -m "feat(agent): enforce approval policy around mcp tools"
```

---

### Task 8: 建立 Desktop 官方 Store/Thread API 适配与审批 Runtime Provider

**Files:**
- Create: `apps/desktop-host/src/assistant/approval/types.ts`
- Create: `apps/desktop-host/src/assistant/approval/approvalApi.ts`
- Create: `apps/desktop-host/src/assistant/approval/ApprovalRuntimeProvider.tsx`
- Modify: `apps/desktop-host/src/assistant/RuntimeProvider.tsx`
- Modify: `apps/desktop-host/src/assistant/modelCatalog.ts`
- Modify: `apps/desktop-host/src/assistant/interrupts/LangGraphRunConfigProvider.tsx`
- Create: `apps/desktop-host/src/test/approvalApi.test.ts`
- Create: `apps/desktop-host/src/test/ApprovalRuntimeProvider.test.tsx`
- Modify: `apps/desktop-host/src/test/modelCatalog.test.ts`
- Create: `apps/desktop-host/src/test/LangGraphRunConfigProvider.test.tsx`

**Interfaces:**
- Consumes: `useLangChainStream().client.store.getItem/putItem/searchItems/deleteItem`、`client.threads.getState`、idle-only `client.threads.updateState`、assistant-ui `thread.runStart`、backend state fields。
- Produces: one React provider for default/task/active mode、tool policies、task grants、Auto degraded、pending approval lock、human resolutions and per-thread unsent draft decisions；no localStorage/private HTTP。

- [ ] **Step 1: 写 API adapter 与 provider 失败测试**

Test exact official calls:

```ts
expect(client.store.getItem).toHaveBeenCalledWith(
  ["opendesign", "approval", "settings"],
  "defaults",
);
expect(client.store.putItem).toHaveBeenCalledWith(
  ["opendesign", "approval", "tools", "ci_test"],
  "run_rfem_script",
  { schema_version: 1, policy: "always_allow" },
  { index: false },
);
expect(client.threads.updateState).toHaveBeenCalledWith("thread-1", {
  values: { task_approval_mode: "manual" },
});
```

Provider tests cover missing settings → Auto and one idempotent `putDefaultMode("auto")` bootstrap；new task inherits Auto；existing thread restores `task_approval_mode`；non-running mode change writes both global default and current task；failed writes roll UI back；thread switch reloads server state；`auto_degraded` renders separately from selected mode。

Add a negative contract asserting `approvalApi` has no task-grant writer and no test expects checkpoint-based CAS. `threads.updateState` is exercised only for an idle task-mode preference with no pending interrupt.

- [ ] **Step 2: 运行 tests 并确认模块缺失**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/approvalApi.test.ts src/test/ApprovalRuntimeProvider.test.tsx src/test/modelCatalog.test.ts src/test/LangGraphRunConfigProvider.test.tsx
```

Expected: FAIL；no network or real Agent Server dependency。

- [ ] **Step 3: 定义与后端一致的窄 TypeScript contract**

Use literal unions and type guards, not unchecked casts:

```ts
export const APPROVAL_MODES = ["manual", "auto", "skip"] as const;
export type ApprovalMode = (typeof APPROVAL_MODES)[number];
export type ToolPolicy = "always_allow" | "ask" | "block";
export type ApprovalOutcome = "auto_allow" | "auto_deny" | "human_required" | "blocked";

export type ApprovalEvaluation = {
  tool_call_id: string;
  connector_instance_id: string;
  tool_name: string;
  adapter_tool_name: string;
  mode: ApprovalMode;
  outcome: ApprovalOutcome;
  source: string;
  risk: "read_only" | "write" | "destructive" | "unknown";
  risk_codes: string[];
  reason: string;
  reserved_action: boolean;
};

export type HumanApprovalResolution = {
  tool_call_id: string;
  decision: "approve" | "reject";
};
```

Reject malformed Store/state data and fall back to safe UI states; never coerce arbitrary strings into policies or infer human rejection by parsing a ToolMessage string. `readApprovalThreadState` validates and returns both `approval_evaluations` and `human_approval_resolutions` keyed by exact `tool_call_id` for UI projection.

- [ ] **Step 4: 实现薄 official client adapter**

`approvalApi.ts` receives the existing LangGraph SDK client; it owns namespaces/keys and nothing else. Provide:

- `getDefaultMode` / `putDefaultMode`；
- `getToolPolicy` / `putToolPolicy`；
- `readApprovalThreadState`；
- `putTaskMode`；
- `deleteConnectorPolicies` using paged `searchItems` then `deleteItem`。

`approvalApi.ts` must not expose `putTaskGrant` and must never treat `threads.updateState(checkpoint=...)` as compare-and-swap. Official `updateState` creates a new checkpoint and may fork history. `putTaskMode` is allowed only while the Thread is idle and no pending interrupt exists; task grants are merged later by Task 10 into the same `Command(update=..., resume=...)` that resolves the interrupt.

- [ ] **Step 5: 实现 Provider ownership 与 per-thread draft map**

Mount the provider inside `AssistantRuntimeProvider` so chat and plugin settings share the same official client:

```tsx
return (
  <AssistantRuntimeProvider aui={aui} runtime={runtime}>
    <ApprovalRuntimeProvider>{children}</ApprovalRuntimeProvider>
  </AssistantRuntimeProvider>
);
```

The provider stores only UI projection and unsent choices in memory. Server Store/Thread state remains authoritative. Drafts are keyed by `threadId + checkpoint identity + interruptId + actionIndex`, survive thread switches in the same process, and are discarded when the server no longer reports that pending interrupt.

When the settings item is absent, render Auto immediately and perform one idempotent Store bootstrap write `{schema_version: 1, default_mode: "auto"}`. A bootstrap write failure does not change the effective Auto mode, but it exposes Store-unavailable state and prevents UI from claiming the preference was persisted.

For an idle existing task with no pending interrupt, mode change uses `thread state -> global Store` order. Treat the returned checkpoint as a normal new head, never as a lock token. If the Store write fails, restore the old task mode with another explicit idle-state update and re-read both sources；if compensation also fails, show the actual task/default values and disable further mode mutation until a successful refresh. For a new task without a server thread, write only the global default and keep the selected runConfig in memory. Never claim both scopes changed before both server writes are confirmed.

- [ ] **Step 6: 扩展 runConfig 并冻结 Resume snapshot**

Add `approval_mode?: ApprovalMode` to `AgentRuntimeContextConfig`; update `agentRunConfig`/`modelRunConfig` to preserve model、reasoning、search、timezone and approval mode. Update every caller so changing Search/model does not drop approval mode and changing approval mode does not drop other fields.

`createRunConfigSnapshot` includes the selected approval mode at `thread.runStart`. `useLangGraphResumeRunConfig` continues returning the stored snapshot for the same Thread. Add tests that changing UI mode during a pending interrupt cannot change Resume `config.configurable.approval_mode`.

- [ ] **Step 7: 运行 Desktop targeted tests 与 build**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/approvalApi.test.ts src/test/ApprovalRuntimeProvider.test.tsx src/test/modelCatalog.test.ts src/test/LangGraphRunConfigProvider.test.tsx
npm run build
```

Expected: tests PASS；TypeScript accepts SDK Store/Thread method signatures without `any` adapter leakage。

- [ ] **Step 8: 提交 Desktop approval runtime**

```powershell
cd D:\AI\Opendesign
git add -- apps/desktop-host/src/assistant/approval/types.ts apps/desktop-host/src/assistant/approval/approvalApi.ts apps/desktop-host/src/assistant/approval/ApprovalRuntimeProvider.tsx apps/desktop-host/src/assistant/RuntimeProvider.tsx apps/desktop-host/src/assistant/modelCatalog.ts apps/desktop-host/src/assistant/interrupts/LangGraphRunConfigProvider.tsx apps/desktop-host/src/test/approvalApi.test.ts apps/desktop-host/src/test/ApprovalRuntimeProvider.test.tsx apps/desktop-host/src/test/modelCatalog.test.ts apps/desktop-host/src/test/LangGraphRunConfigProvider.test.tsx
git diff --cached --check
git commit -m "feat(desktop): add approval runtime state"
```

---

### Task 9: 实现 Claude 对齐的 Composer 模式选择器与审批等待控件锁

**Files:**
- Create: `apps/desktop-host/src/assistant/approval/ApprovalModeSelector.tsx`
- Modify: `apps/desktop-host/src/tools/ComposerToolBar.tsx`
- Modify: `apps/desktop-host/src/components/assistant-ui/thread.tsx`
- Modify: `apps/desktop-host/src/components/assistant-ui/attachment.tsx`
- Modify: `apps/desktop-host/src/assistant/ThreadModelSelector.tsx`
- Modify: `apps/desktop-host/src/test/ComposerToolBar.test.tsx`
- Modify: `apps/desktop-host/src/test/ComposerActionRow.test.tsx`
- Create: `apps/desktop-host/src/test/ApprovalModeSelector.test.tsx`
- Modify: `apps/desktop-host/src/test/ThreadModelSelector.test.tsx`

**Interfaces:**
- Consumes: `ApprovalRuntimeProvider` current mode、pending interrupt、`thread.isRunning` 和现有 assistant-ui Composer primitives。
- Produces: `[ + ] [ Manual | Auto | Skip ] [ Search ]` 顺序、run/pending 时冻结配置控件、等待审批时仍可编辑但不能发送。

- [ ] **Step 1: 先写视觉顺序与行为失败测试**

Use accessible roles and `data-slot`, not class snapshots:

```tsx
it("places mode immediately after attachment and before search", () => {
  renderComposer();
  const start = screen.getByTestId("composer-action-start");
  expect(within(start).getAllByRole("button").map((button) => button.getAttribute("aria-label"))).toEqual([
    "Add Attachment",
    "审批模式：Auto",
    "搜索",
  ]);
});

it("keeps input editable but locks run-changing controls during approval", async () => {
  renderComposer({ hasPendingApprovals: true });
  expect(screen.getByRole("textbox", { name: "消息输入" })).not.toBeDisabled();
  expect(screen.getByRole("button", { name: "Add Attachment" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "审批模式：Auto" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "搜索" })).toBeDisabled();
  expect(screen.queryByRole("button", { name: "发送" })).not.toBeInTheDocument();
});
```

Mode menu tests assert order `Manual, Auto, Skip`、one-line descriptions、keyboard selection、default Auto、and degraded trigger text `Auto · Approval required` without changing selected value.

- [ ] **Step 2: 运行 tests 并确认当前顺序/锁行为失败**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/ApprovalModeSelector.test.tsx src/test/ComposerToolBar.test.tsx src/test/ComposerActionRow.test.tsx src/test/ThreadModelSelector.test.tsx
```

Expected: FAIL；当前 toolbar 只有 Search，attachment/model/send 没有 pending-approval lock。

- [ ] **Step 3: 实现紧凑三模式选择器**

Use existing Base UI dropdown/menu primitives and these exact user strings:

```ts
const MODE_OPTIONS = [
  { value: "manual", label: "Manual", description: "Ask before tools that are not already allowed." },
  { value: "auto", label: "Auto", description: "Review tool calls automatically and ask when needed." },
  { value: "skip", label: "Skip", description: "Skip ordinary approval checks for this task." },
] as const;
```

Trigger is 28px high, text + chevron only, `aria-label="审批模式：Auto"`, and uses OpenDesign button/menu tokens. Do not add shield icons, risk scores, reviewer settings or a second settings entry.

- [ ] **Step 4: 重排 toolbar 并保持 run config 字段合并**

Render `ApprovalModeSelector` before the current Search button inside `ComposerToolBarView`. Both handlers must start from `agentRuntimeContextFromRunConfig(currentRunConfig)` and preserve all other keys. Mode selection awaits global/task persistence; on failure retain the old label and expose an inline/menu error.

- [ ] **Step 5: 实现统一 composer control lock**

Define `controlsLocked = thread.isRunning || hasPendingApprovals` for attachment、mode、Search、model、dictation and send. Keep `ComposerPrimitive.Input` enabled during pending approval. During a normal active run retain the current Cancel control. During an interrupted pending approval do not show Send or start a second Run; the Dock resolves it.

Update `ComposerAddAttachment` and `ThreadModelSelector` to accept an explicit `disabled` prop; do not hide selected state.

- [ ] **Step 6: 运行 targeted tests、build 与提交**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/ApprovalModeSelector.test.tsx src/test/ComposerToolBar.test.tsx src/test/ComposerActionRow.test.tsx src/test/ThreadModelSelector.test.tsx
npm run build

cd D:\AI\Opendesign
git add -- apps/desktop-host/src/assistant/approval/ApprovalModeSelector.tsx apps/desktop-host/src/tools/ComposerToolBar.tsx apps/desktop-host/src/components/assistant-ui/thread.tsx apps/desktop-host/src/components/assistant-ui/attachment.tsx apps/desktop-host/src/assistant/ThreadModelSelector.tsx apps/desktop-host/src/test/ApprovalModeSelector.test.tsx apps/desktop-host/src/test/ComposerToolBar.test.tsx apps/desktop-host/src/test/ComposerActionRow.test.tsx apps/desktop-host/src/test/ThreadModelSelector.test.tsx
git diff --cached --check
git commit -m "feat(desktop): add composer approval modes"
```

Expected: tests/build PASS；DOM order exactly matches the spec.

---

### Task 10: 用 Approval Dock 替换顶部/消息内审批并实现完整 Resume

**Files:**
- Create: `apps/desktop-host/src/assistant/approval/approvalInterrupts.ts`
- Create: `apps/desktop-host/src/assistant/approval/ReadonlyToolArguments.tsx`
- Create: `apps/desktop-host/src/assistant/approval/ApprovalCard.tsx`
- Create: `apps/desktop-host/src/assistant/approval/ApprovalDock.tsx`
- Modify: `apps/desktop-host/src/assistant/interrupts/useResolvedLangGraphInterrupts.ts`
- Delete: `apps/desktop-host/src/assistant/interrupts/LangChainInterruptPanel.tsx`
- Modify: `apps/desktop-host/src/assistant/ThreadView.tsx`
- Modify: `apps/desktop-host/src/components/assistant-ui/tool-fallback.tsx`
- Create: `apps/desktop-host/src/test/approvalInterrupts.test.ts`
- Create: `apps/desktop-host/src/test/ReadonlyToolArguments.test.tsx`
- Create: `apps/desktop-host/src/test/ApprovalDock.test.tsx`
- Delete: `apps/desktop-host/src/test/LangChainInterruptPanel.test.tsx`
- Modify: `apps/desktop-host/src/test/ThreadView.test.tsx`
- Modify: `apps/desktop-host/src/test/tool-fallback.test.tsx`

**Interfaces:**
- Consumes: official HITL `action_requests/review_configs`、`useLangChainToolCalls`、`useLangChainState("approval_evaluations")`、`useLangChainState("task_tool_grants")`、official `useLangChainSubmit`、approval Store methods。
- Produces: Composer 上方唯一 LangGraph 审批入口、四个 scope actions、read-only redacted args、per-action draft、one `Command(resume=..., update=...)` submission with `multitaskStrategy: "reject"`、transport Retry；`ToolFallback` 只保留工具展示职责。

- [ ] **Step 1: 写 interrupt normalization 与完整 decision 失败测试**

Test snake/camel input、recovered checkpoint、action order、duplicate names/args、single/multi interrupt IDs and malformed payload rejection. The pure builder contract:

```ts
const result = buildResumeSubmission(
  [
    { interruptId: "i-1", decisions: [{ type: "approve" }, { type: "reject" }] },
    { interruptId: "i-2", decisions: [{ type: "approve" }] },
  ],
  [{ connector_instance_id: "ci_existing", tool_name: "health_check" }],
  [{ connector_instance_id: "ci_test", tool_name: "run_rfem_script" }],
);

expect(result).toEqual({
  command: {
    resume: {
      "i-1": { decisions: [{ type: "approve" }, { type: "reject" }] },
      "i-2": { decisions: [{ type: "approve" }] },
    },
    update: {
      task_tool_grants: [
        { connector_instance_id: "ci_existing", tool_name: "health_check" },
        { connector_instance_id: "ci_test", tool_name: "run_rfem_script" },
      ],
    },
  },
  multitaskStrategy: "reject",
});
```

No builder may output `edit`、`respond`、empty decisions or a partial decision list. Existing and selected task grants are deduplicated by exact stable identity without mutating either input；when no card selects task scope, omit `command.update` entirely.

- [ ] **Step 2: 写参数折叠/脱敏失败测试**

Cover every confirmed threshold:

- direct top-level fields ≤ 4；
- string > 240 chars collapses；
- multiline > 8 lines collapses；
- object/array serialized > 800 chars collapses；
- total args > 1200 chars collapses；
- `script|code|source|content` defaults collapsed；
- RFEM script always collapsed；
- expand shows full non-secret text；
- secret keys/tokens remain masked；
- original args object remains unchanged。

- [ ] **Step 3: 写 Dock 交互失败测试**

Required cases:

- Dock is inside the Composer footer column immediately above `aui-composer-root`, not at ThreadView top and not inside message list；
- single card selection immediately performs any required global Store write, then calls `submit(null, submission)` once；
- multi-card selection does not resume until last undecided card；
- earlier decision can be changed before final selection；
- final submission preserves original action order；
- single and multi-ID both submit one complete `command.resume` mapping exactly once；
- `Allow for this task` adds the exact identity to `command.update.task_tool_grants` and never calls `threads.updateState`；
- `Allow for all tasks` calls `putToolPolicy(always_allow)` before resume；
- global Store persistence failure leaves that card undecided and shows row-local error；
- Resume network failure preserves all decisions and shows `Retry`；Retry resends the same immutable submission and is not a fifth decision；
- 409/active-Run conflict or already-resolved interrupt triggers one state refresh and never blind Retry；
- reserved action enables Deny/Once and disables task/all with readable tooltip；
- no Continue、Allow all、Deny all、reason input or args textarea exists。
- message timeline 的 `ToolFallback` 不存在 Allow/Deny/Edit/Respond、reason/edit 输入或任何 `respondToApproval/useLangChainRespond` 调用；
- `MessagePrimitive.GroupedParts`、`ToolGroup` 和 `part.toolUI ?? ToolFallback` 仍正常渲染连续工具调用。

The task-grant test must assert `client.threads.updateState` is never called. The Agent integration test in Task 13 proves the accepted submission creates one post-resume checkpoint containing both the task grant and human resolution, with no intermediate state-update checkpoint.

- [ ] **Step 4: 运行 tests 并确认旧 raw JSON panel 失败**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/approvalInterrupts.test.ts src/test/ReadonlyToolArguments.test.tsx src/test/ApprovalDock.test.tsx src/test/ThreadView.test.tsx src/test/tool-fallback.test.tsx
```

Expected: FAIL；current panel is top-level raw JSON with Reject/Continue，且 current fallback 仍包含消息内 Allow/Deny/Edit/Respond；两个旧入口都不满足唯一 Dock 合同。

- [ ] **Step 5: 实现严格 interrupt projection**

`approvalInterrupts.ts` must pair each action with its review config by original index and then with assembled tool calls/evaluations by `name + stable args + remaining order`. Produce a stable `ApprovalActionId` from `checkpoint/interrupt ID/action index`; never use only tool name. If pairing is ambiguous or evaluation is missing, render a recovery error and do not Resume.

Recovered thread-state interrupts must retain `id` and namespace/checkpoint identity when available. Do not synthesize an interrupt ID.

When a recovered pending action uses a legacy adapter-prefixed name that no longer maps to the current connector instance registry, render a migration recovery error and do not Resume or silently retarget it to the new instance. The user can close/delete the obsolete task and issue a new request in the migrated connector context.

Resolve the user-facing connector name by matching `evaluation.connector_instance_id` against `useMcpServerManager().catalog[].connectorInstanceId`; display the native `evaluation.tool_name`, never the adapter-prefixed action name. If the catalog entry is temporarily unavailable, show a neutral “Connector unavailable” label and keep execution blocked/recoverable rather than treating the instance ID as a friendly name.

Use the official action request `description` generated from the discovered MCP title/first description sentence as the one-line purpose summary. Clamp it visually to one line with an accessible full-text title; do not generate a second frontend/model summary or expose reviewer reasoning.

- [ ] **Step 6: 实现 read-only argument renderer**

Use semantic `<dl>`/`<pre>` plus a disclosure button with `aria-expanded`. The component receives original args, creates a display-only redacted copy, applies exact thresholds, and never exposes an editable control. Tool execution/resume continues using the untouched server interrupt payload.

- [ ] **Step 7: 实现四动作 card 和 per-thread draft reducer**

Use this local selection type:

```ts
export type ApprovalScopeAction =
  | "deny"
  | "allow_once"
  | "allow_task"
  | "allow_all";

export type ApprovalDraftDecision = {
  action: ApprovalScopeAction;
  decision: { type: "approve" } | { type: "reject" };
  scopeWrite: "none" | "saving_store" | "store_saved" | "error";
  error?: string;
};
```

Only `allow_all` performs a pre-Resume Store write；its draft reaches `store_saved` before it becomes submit-eligible. `allow_task` stages an exact stable identity and is merged with the current `task_tool_grants` projection only when building the immutable `Command(update=..., resume=...)`. Single-action interrupt submits immediately after selection/global write；multi-action interrupt submits automatically only when every item has a decision and every `allow_all` item is `store_saved`. Disable only the card currently saving/submitting, while preserving ability to change prior unsent cards.

- [ ] **Step 8: 把 Dock 放到 Composer 正上方并一次性删除两个旧审批入口**

Pass an `approvalDock` React node through `Thread` into `ThreadPrimitive.ViewportFooter`, immediately before `<Composer />`. Remove the current `<LangChainInterruptPanel />` from the top of `ThreadView` and delete its production file/test in the same commit；do not keep a no-op or compatibility export that could become a second approval entry point.

In the same step, remove `ToolFallbackApproval`、`useLangChainInterruptState/useLangChainInterrupts/useLangChainRespond`、interrupt/tool matching、edited args textarea、respond message and approval button plumbing from the local `tool-fallback.tsx`. Do not keep its generic `Approval` branch wired into the default fallback: current OpenDesign backend approval is LangGraph HITL and is exclusively owned by Dock. Future frontend-only tools that need `context.human()` must register a dedicated tool UI instead of reopening this fallback path.

Preserve `ToolFallback.Root/Trigger/Content/Error/Args/Result` and all `ToolGroup` / `GroupedParts` integration. The Dock shares Composer width/visual column, uses low-weight borders/background, leaves final message unobscured, and stacks cards in action order. Focus moves to the first card only when a new pending checkpoint appears; user-driven focus is not repeatedly stolen on rerender.

- [ ] **Step 9: 实现 official Command submit、并发拒绝与 Retry**

Use the official `useLangChainSubmit` hook for both single and multiple interrupt IDs:

```ts
await submit(null, {
  command: {
    resume: resumeByInterruptId,
    ...(mergedTaskGrants ? { update: { task_tool_grants: mergedTaskGrants } } : {}),
  },
  multitaskStrategy: "reject",
  config: { configurable: frozenRunConfig },
});
```

Every interrupt ID maps to one `{ decisions: [...] }` value containing the complete action-ordered list expected by official HITL. This remains one Run and one Resume command；do not mix `useLangChainRespond`、`respondAll` or sequential calls into the Dock. On a network/dispatch error keep drafts + checkpoint projection and let Retry reuse the immutable prepared submission. On 409/active-run conflict or an already-resolved interrupt, re-read `threads.getState` once: discard drafts only when the pending identity is gone, otherwise keep them and require an explicit Retry after the conflicting Run finishes. Never use `updateState` as a lock.

- [ ] **Step 10: 运行 tests、build 与提交**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/approvalInterrupts.test.ts src/test/ReadonlyToolArguments.test.tsx src/test/ApprovalDock.test.tsx src/test/ThreadView.test.tsx src/test/tool-fallback.test.tsx
npm run build

cd D:\AI\Opendesign
git add -- apps/desktop-host/src/assistant/approval/approvalInterrupts.ts apps/desktop-host/src/assistant/approval/ReadonlyToolArguments.tsx apps/desktop-host/src/assistant/approval/ApprovalCard.tsx apps/desktop-host/src/assistant/approval/ApprovalDock.tsx apps/desktop-host/src/assistant/interrupts/useResolvedLangGraphInterrupts.ts apps/desktop-host/src/assistant/interrupts/LangChainInterruptPanel.tsx apps/desktop-host/src/assistant/ThreadView.tsx apps/desktop-host/src/components/assistant-ui/tool-fallback.tsx apps/desktop-host/src/test/approvalInterrupts.test.ts apps/desktop-host/src/test/ReadonlyToolArguments.test.tsx apps/desktop-host/src/test/ApprovalDock.test.tsx apps/desktop-host/src/test/LangChainInterruptPanel.test.tsx apps/desktop-host/src/test/ThreadView.test.tsx apps/desktop-host/src/test/tool-fallback.test.tsx
git diff --cached --check
git commit -m "feat(desktop): add Claude-aligned approval dock"
```

Expected: tests/build PASS；approval controls and Resume calls exist only in Dock，ToolGroup/ToolFallback continue rendering tool history without actions。

---

### Task 11: 统一投影 Auto/Skip/人工决议与工具执行状态

**Files:**
- Create: `apps/desktop-host/src/assistant/approval/approvalToolStatus.ts`
- Modify: `apps/desktop-host/src/components/assistant-ui/tool-fallback.tsx`
- Modify: `apps/desktop-host/src/test/tool-fallback.test.tsx`
- Create: `apps/desktop-host/src/test/approvalToolStatus.test.tsx`

**Interfaces:**
- Consumes: tool part `toolCallId/toolName/status/result/isError`、`ApprovalEvaluation[]`、`HumanApprovalResolution[]`。
- Produces: 纯 UI 投影 `queued/waiting_approval/running/succeeded/failed/blocked/denied/cancelled/interrupted`，以及 `Auto approved`、`Auto blocked`、`Skip allowed` 审批摘要；真实 execution status/result remains separate，且不包含任何审批动作。

- [ ] **Step 1: 写失败的状态分离测试**

First assert exact summary examples:

```tsx
expect(screen.getByText("Auto approved · run_rfem_script")).toBeInTheDocument();
expect(screen.getByText("Used tool: run_rfem_script")).toBeInTheDocument();
expect(screen.getByText("Auto blocked · scope mismatch")).toBeInTheDocument();
expect(screen.getByText("Skip allowed · run_rfem_script")).toBeInTheDocument();
```

Then cover the full cross-product that prevents approval/execution confusion:

- `auto_allow + running` → “Auto approved” + running；
- `auto_allow + complete + isError=false` → “Auto approved” + success；
- `auto_allow + complete + isError=true` → “Auto approved” + execution failed，never success；
- raw `requires-action + auto_allow` in a mixed batch → queued/awaiting batch，never waiting for user；
- raw `requires-action + auto_deny|blocked` → blocked/not executed，never waiting for user；
- raw `requires-action + human_required` without resolution → waiting approval，but no inline buttons；
- `complete + isError=true + human decision=reject` → `Denied · Not executed`；
- `complete + isError=true + human decision=approve` → execution failed，not denied；
- `complete + isError=true + auto_deny|blocked` → `Blocked · Not executed`；
- `incomplete/cancelled` and `incomplete/error` retain cancelled/interrupted meaning；
- two calls in the same assistant message may share raw `requires-action`, but only the exact `toolCallId` with `human_required` is waiting approval。

`human_required` pending adds no automatic Auto/Skip badge. An approved human call may show a concise `User approved` summary, but that summary never determines success.

- [ ] **Step 2: 运行 tests 并确认缺少审批/执行联合投影**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/tool-fallback.test.tsx src/test/approvalToolStatus.test.tsx
```

Expected: FAIL；Task 10 已移除旧动作，但 fallback 尚未按 `toolCallId + status + isError + evaluation + resolution` 区分 mixed batch、拒绝和真实执行失败。

- [ ] **Step 3: 实现纯展示 projection 与简洁状态行**

Create `approvalToolStatus.ts` as a pure function; it receives immutable assistant-ui part facts plus exact-ID backend facts and returns presentation labels/icons only. It must not store transitions、subscribe to interrupts、persist decisions or call Resume, so it is not a second Agent state machine.

Match evaluation and resolution by exact `toolCallId`; missing or duplicate backend facts produce a neutral recoverable status and must never invent approval. Approval summary mapping:

- `outcome=auto_allow, mode=auto` → `Auto approved · {native tool}`；
- `outcome=auto_allow, mode=skip` → `Skip allowed · {native tool}`；
- `outcome=auto_deny` or `outcome=blocked, mode=auto` → `Auto blocked · {sanitized short reason}`；
- `outcome=blocked, mode=manual|skip` → `Blocked · {sanitized short reason}`，避免把绝对 Block 伪装成 Auto reviewer 决定；
- `human_required + no resolution` → no automatic row，execution projection is waiting approval；
- `human_required + reject` → `Denied · Not executed`；
- `human_required + approve` → optional `User approved · {native tool}`，execution projection still comes from `status/isError`。

Use the projection to customize the local `ToolFallback` trigger/status without changing `MessagePrimitive.GroupedParts` or `ToolGroup`. Disclosure uses the shared `ReadonlyToolArguments` and sanitized reason. Do not show risk score、review prompt、reasoning or raw provider error. Keep the Task 10 test proving no Approval component or Resume callback returns.

- [ ] **Step 4: 运行 tests/build 与提交**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/tool-fallback.test.tsx src/test/approvalToolStatus.test.tsx
npm run build

cd D:\AI\Opendesign
git add -- apps/desktop-host/src/assistant/approval/approvalToolStatus.ts apps/desktop-host/src/components/assistant-ui/tool-fallback.tsx apps/desktop-host/src/test/tool-fallback.test.tsx apps/desktop-host/src/test/approvalToolStatus.test.tsx
git diff --cached --check
git commit -m "feat(desktop): show automatic approval status"
```

Expected: status and execution result remain two independent rows/contracts；mixed batches do not create false waiting cards，human reject and approved execution failure are visually distinct。

---

### Task 12: 将 RFEM 连接器工具设置迁移为 Always allow / Ask / Block

**Files:**
- Modify: `apps/desktop-host/src/lib/commands.ts`
- Modify: `apps/desktop-host/src/lib/pluginCatalog.ts`
- Modify: `apps/desktop-host/src/mcp/McpServerManagerProvider.tsx`
- Modify: `apps/desktop-host/src/plugins/PluginDetailsView.tsx`
- Modify: `apps/desktop-host/src/test/McpServerManagerProvider.test.tsx`
- Modify: `apps/desktop-host/src/test/PluginWorkspace.test.tsx`
- Create: `apps/desktop-host/src/test/toolPolicyMigration.test.ts`
- Modify: `apps/desktop-host/src-tauri/src/services/mcp_tool_visibility.rs`
- Modify: adjacent Rust visibility tests

**Interfaces:**
- Consumes: connector instance ID、FastMCP all-tool visibility snapshot + annotations、Approval Store API、Tauri visibility command。
- Produces: per-tool three-state policy、idempotent legacy migration、Block/Unblock compensation、server-confirmed rollback；Tauri still only sees boolean visibility。

- [ ] **Step 1: 写 migration 纯函数失败测试**

```ts
expect(migrateLegacyToolPolicy({ enabled: false, annotations: {} })).toBe("block");
expect(migrateLegacyToolPolicy({ enabled: true, annotations: { readOnlyHint: true } })).toBe("always_allow");
expect(migrateLegacyToolPolicy({ enabled: true, annotations: { readOnlyHint: false } })).toBe("ask");
expect(migrateLegacyToolPolicy({ enabled: true, annotations: {} })).toBe("ask");
```

Assert migration writes only when Store has no item and a second run performs zero writes.

- [ ] **Step 2: 写补偿顺序和 UI 失败测试**

Use ordered mocks to prove:

- enter Block: Store `block` → Tauri visibility false；visibility failure → restore old Store → reread both；
- leave Block: Tauri visibility true → Store ask/always_allow；Store failure → visibility false → reread both；
- compensation failure shows actual inconsistency, disables selector, and never claims rollback；
- Ask/Always allow keep visibility true；
- existing Store `block` + freshly restarted provider visibility true is reconciled back to false before the row becomes `synced`；
- existing Store `ask|always_allow` + stale provider visibility false is reconciled back to true；
- stop/start、provider crash restart and Desktop remount each trigger the same idempotent reconciliation；
- connector stopped disables selectors but retains values；
- policy write failure displays per-row error；
- Block row remains visible with subdued style；
- old boolean switch is absent；
- successful logical uninstall calls Tauri first, then deletes Store policies for the returned old instance ID；
- failed Tauri uninstall does not delete Store policies or rotate the instance；
- Store cleanup failure after successful uninstall is shown as retryable cleanup debt, and reinstall still receives a new instance ID。

- [ ] **Step 3: 运行 Desktop tests 并确认失败**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/toolPolicyMigration.test.ts src/test/McpServerManagerProvider.test.tsx src/test/PluginWorkspace.test.tsx
```

Expected: FAIL；manager currently exposes only `setToolVisibility` and PluginDetails renders switches。

- [ ] **Step 4: 扩展 manager 的 server-confirmed policy projection**

For each tool row maintain:

```ts
export type ToolPolicyRow = McpVisibleTool & {
  policy: ToolPolicy;
  syncState: "synced" | "saving" | "inconsistent";
  error?: string;
};
```

On `refreshTools`, load Store policies by `connectorInstanceId`; migrate only missing records using annotations + visibility. After migration/read, reconcile FastMCP visibility from Store before marking rows `synced`: `block -> enabled=false` and `ask|always_allow -> enabled=true`. FastMCP visibility is process-local, so call this reconciliation whenever a server snapshot transitions to `running`, after crash restart, and after Desktop/provider remount—not only after a user click. If Store is unavailable, show `Ask` as effective fail-safe, mark error, disable mutation and leave final execution fail-closed rather than writing local truth.

Serialize policy changes and restart reconciliation per tool identity to prevent rapid clicks from interleaving compensation. Reconciliation is idempotent and skips the Tauri call when visibility already matches. After any error, reread both Store and visibility before updating UI；a failed reconciliation remains `inconsistent` and is retried on the next refresh without changing the Store policy.

- [ ] **Step 5: 用 segmented/radio 三态控件替换 switch**

Each tool row displays title、native name、one-line description、optional read/write/destructive label and one keyboard-operable radiogroup in fixed order:

```text
Always allow | Ask | Block
```

Use immediate save; no page-level Save. Keep the connector lifecycle start/stop controls. Do not expose global mode or reviewer parameters in this page.

- [ ] **Step 6: 锁住 Tauri 的窄 boolean visibility boundary**

Rust command remains `set_mcp_tool_visibility(server_id, tool_name, enabled)`. Add tests proving no Rust struct or serialized file contains `manual`、`auto`、`skip`、`always_allow`、`ask`、grant、reviewer or decision. Tauri only applies `enabled=false` for Block and `enabled=true` for both other policies as requested by Desktop orchestration.

Do not persist visibility in Tauri or the provider. A new FastMCP process starts from its registered tool set；Desktop Store reconciliation is the only restart replay path, while the Agent Server Store/final gate remains the safety authority during any temporary mismatch.

Expose the Task 3 logical `uninstall_plugin` command through `commands.ts` and `McpServerManagerProvider`, typed as `{ serverId: string; connectorInstanceId: string }`. `PluginDetailsView` adds an explicit “卸载连接器” lifecycle action with confirmation. On success, use the returned old `connectorInstanceId` to call `deleteConnectorPolicies`; then reload catalog. If Store cleanup fails, the connector remains honestly uninstalled and the UI offers cleanup Retry—Tauri must not be asked to reinstall or restore policy state. A later install gets a new ID and therefore cannot inherit stale policies even before cleanup Retry succeeds.

- [ ] **Step 7: 运行 Desktop、Tauri、provider tests**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/toolPolicyMigration.test.ts src/test/McpServerManagerProvider.test.tsx src/test/PluginWorkspace.test.tsx
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check

cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q tests/test_visibility_routes.py
```

Expected: all commands exit 0；Block is absent from FastMCP `tools/list` while Ask/Always allow remain visible, including after stop/start and simulated provider crash restart。

- [ ] **Step 8: 提交连接器三态策略**

```powershell
cd D:\AI\Opendesign
git add -- apps/desktop-host/src/lib/commands.ts apps/desktop-host/src/lib/pluginCatalog.ts apps/desktop-host/src/mcp/McpServerManagerProvider.tsx apps/desktop-host/src/plugins/PluginDetailsView.tsx apps/desktop-host/src/test/toolPolicyMigration.test.ts apps/desktop-host/src/test/McpServerManagerProvider.test.tsx apps/desktop-host/src/test/PluginWorkspace.test.tsx apps/desktop-host/src-tauri/src/services/mcp_tool_visibility.rs apps/mcp-providers/dlubal-rfem/tests/test_visibility_routes.py
git diff --cached --check
git commit -m "feat(desktop): add connector tool policies"
```

Before committing, inspect `git diff --cached --name-only` and unstage any unrelated pre-existing file.

---

### Task 13: 完成恢复、并发、视觉对齐、真实 RFEM E2E 与正式文档

**Files:**
- Modify: `apps/desktop-host/src/assistant/approval/ApprovalRuntimeProvider.tsx`
- Modify: `apps/desktop-host/src/assistant/approval/ApprovalDock.tsx`
- Modify: `apps/desktop-host/src/assistant/interrupts/useResolvedLangGraphInterrupts.ts`
- Modify: `apps/desktop-host/src/test/ApprovalRuntimeProvider.test.tsx`
- Modify: `apps/desktop-host/src/test/ApprovalDock.test.tsx`
- Modify: `apps/desktop-host/src/test/ThreadView.test.tsx`
- Modify: `apps/agent-server/tests/agent/test_approval_hitl_integration.py`
- Create: `docs/design/claude-tool-approval-visual-baseline.md`
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md`
- Modify: `docs/current-architecture.md`
- Modify: `docs/DEVELOPMENT_TESTING.md`
- Modify: `apps/agent-server/CONTEXT.md`
- Modify: `apps/desktop-host/CONTEXT.md`

**Interfaces:**
- Consumes: official checkpoint recovery/concurrency behavior、current Claude Desktop/Cowork public UI、real RFEM provider and application。
- Produces: restart-safe pending Dock、conflict-safe Resume、verified visual hierarchy、honest completion/evidence docs。

- [ ] **Step 1: 建立实施时 Claude 视觉基线**

Before final UI tuning, inspect the then-current official Claude Desktop/Cowork screens and official help pages. Record date/version/source URLs and observations in `docs/design/claude-tool-approval-visual-baseline.md` under these fixed headings:

1. Composer mode trigger/menu；
2. single approval card；
3. multiple stacked cards；
4. connector per-tool permission row；
5. Auto status record；
6. OpenDesign differences required by this spec。

The document records information hierarchy、button order、spacing/focus observations and source links. Do not copy Anthropic logos, illustrations, screenshots without an allowed repository license, or claim access to Claude private internals.

- [ ] **Step 2: 写恢复和并发失败测试**

Cover:

- no local interrupt + idle thread → `threads.getState` recovers pending checkpoint and Dock；
- app/provider remount loses unsent local choices but recovers true pending interrupt；
- thread switch preserves in-process drafts keyed to checkpoint；
- server reports resolved/new checkpoint → stale drafts removed；
- two clients submit the same immutable `Command.resume` mapping with `multitaskStrategy: "reject"` → only the accepted Run executes the tool once；
- the losing client handles 409/invalid-resolved interrupt by refreshing `threads.getState`, removes the draft only after the pending identity disappears, and never blindly retries the resolved call；
- an accepted `Allow for this task` Resume produces one post-resume checkpoint containing both the merged task grant and human resolution, with no intermediate `updateState` checkpoint；
- a recovered legacy pending interrupt whose tool name uses the obsolete adapter-prefixed identity is shown as a recoverable migration error and is never Resume-retargeted to a current tool；
- mode/Search/model changes are blocked while pending；
- checkpoint read failure shows recovery error, no fabricated card；
- missing/illegal Resume stays pending。

- [ ] **Step 3: 运行 targeted recovery tests and implement minimal fixes**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/ApprovalRuntimeProvider.test.tsx src/test/ApprovalDock.test.tsx src/test/ThreadView.test.tsx

cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests/agent/test_approval_hitl_integration.py
```

Expected before fixes: at least recovery/conflict tests FAIL. Implement only checkpoint projection、draft invalidation and official Run conflict refresh needed to make them pass；do not add a custom lock service、second message store or `updateState`-based CAS. The Agent integration test must inspect state/history and prove the accepted task-scoped approval is one atomic `Command(update=..., resume=...)` transition.

- [ ] **Step 4: 执行 Desktop 视觉/无障碍验收**

Run the app in light/dark themes and widths 1280px、900px、640px. Check all spec acceptance boxes:

- mode trigger immediately after `+`, Search shifted right；
- Dock touches Composer column, never page top/message list；
- four buttons in exact order `Deny / Allow once / Allow for this task / Allow for all tasks`；
- one/multiple cards remain compact；
- long RFEM code defaults collapsed and expands read-only；
- focus order follows visual order；
- disabled persistent scopes have tooltips；
- no Continue/bulk/edit/reason UI；
- Auto/Skip row is visually secondary to execution status；
- connector rows use three states and Block is subdued, not hidden。

Add Testing Library accessible-name/keyboard assertions for every issue found. If screenshot tooling exists, store only OpenDesign screenshots under `docs/design/assets/approval/` and link them from the baseline doc.

- [ ] **Step 5: 执行完整自动化验证**

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test -- --maxWorkers=1
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check

cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
```

Expected: every command exits 0. If an existing unrelated dirty-worktree failure remains, capture its exact command/output and prove the feature-targeted tests pass; do not rewrite unrelated code to hide it.

- [ ] **Step 6: 执行真实 RFEM E2E**

Use a disposable RFEM development model and record tool-call IDs/results for these six cases:

1. Auto reviewer allow → `run_rfem_script` executes once；
2. Auto reviewer ask → Dock appears, `Allow once` executes once；
3. Auto reviewer deny → no MCP call, sanitized ToolMessage；
4. Skip → ordinary RFEM script executes without Dock；
5. Block → tool absent from `tools/list` and stale call blocked by final gate；
6. mixed multiple calls → zero external calls before Resume, one complete Resume, only approved/auto-allowed tools execute。

Also verify reviewer provider failure enters Dock and never calls task model as fallback, and three deny/failures set `Auto · Approval required` only for the current Run. Keep RFEM operations destructive only within the disposable model named in the test log.

- [ ] **Step 7: 更新正式架构与测试文档**

Document actual completed behavior and exact validation evidence:

- `windows-desktop-agent-core-loop.md`: fifth Runtime Context field、middleware-contributed State/runtime Store ownership、per-batch official HITL delegation note、middleware order、Dock/atomic `Command(update, resume)`、official Run reject concurrency；
- `current-architecture.md`: only capabilities proven by tests/E2E；unrun RFEM cases remain explicitly unfinished；
- `DEVELOPMENT_TESTING.md`: new targeted/full commands and E2E procedure；
- `apps/agent-server/CONTEXT.md`: runtime approval policy、Store、dynamic MCP identity and no custom interrupt；
- `apps/desktop-host/CONTEXT.md`: Composer mode、Dock、Store/Thread API projection、task grant 不走 `updateState`、three-state connector settings 与 restart visibility replay。

Do not update `python-environments.md` unless dependency/sync behavior actually changed. Create an ADR only if execution introduced a long-lived choice beyond the compatibility note already captured here.

- [ ] **Step 8: 更新 graphify 并做最终 spec 覆盖审查**

```powershell
cd D:\AI\Opendesign
graphify update .
graphify query "approval interrupt resume store state reviewer composer connector rfem" --budget 3500
```

Then check every checkbox in spec sections 16.1 and 16.2 against a test、visual observation or E2E record. Search for forbidden remnants:

```powershell
Get-ChildItem -LiteralPath apps\agent-server\app,apps\desktop-host\src -Recurse -File | Select-String -Pattern 'apply_human_decision|interrupt_fn|Submit edited args|Submit response|Allow all|Deny all'
```

Expected: no production matches. Generic assistant-ui dependency source under `node_modules` is out of scope.

- [ ] **Step 9: 提交恢复、文档和验证证据**

```powershell
cd D:\AI\Opendesign
git status --short
git diff --check
git add -- docs/design/claude-tool-approval-visual-baseline.md docs/architecture/windows-desktop-agent-core-loop.md docs/current-architecture.md docs/DEVELOPMENT_TESTING.md apps/agent-server/CONTEXT.md apps/desktop-host/CONTEXT.md apps/desktop-host/src/assistant/approval/ApprovalRuntimeProvider.tsx apps/desktop-host/src/assistant/approval/ApprovalDock.tsx apps/desktop-host/src/assistant/interrupts/useResolvedLangGraphInterrupts.ts apps/desktop-host/src/test/ApprovalRuntimeProvider.test.tsx apps/desktop-host/src/test/ApprovalDock.test.tsx apps/desktop-host/src/test/ThreadView.test.tsx apps/agent-server/tests/agent/test_approval_hitl_integration.py
git add -u -- graphify-out
git diff --cached --check
git commit -m "docs: record approval verification evidence"
```

Before commit, inspect `git diff --cached --name-only` and unstage every unrelated pre-existing graph/test/source change. The final handoff must list actual commands, pass counts, RFEM E2E results and any explicitly unfinished item.

---

## Final Verification Checklist

- [ ] Backend mode matrix matches every row in spec section 8.2.
- [ ] Every model batch delegates external human approval exactly once to a fresh official `HumanInTheLoopMiddleware`; no shared instance or post-init attribute mutation exists.
- [ ] Production code has no custom `interrupt()` approval call and no edit/respond decisions.
- [ ] Runtime MCP identity uses persisted connector instance ID + native tool name, never PID/port/path/display name.
- [ ] `ApprovalPolicyMiddleware.state_schema` contributes `ApprovalMiddlewareState`; top-level `state_schema`、`store`、`checkpointer` and `interrupt_on` remain omitted/runtime-owned as documented.
- [ ] Reviewer is independently initialized as `deepseek-v4-flash` with thinking + `json_mode`, no temperature/tool_choice/fallback.
- [ ] Block and connector unavailability fail closed at discovery and final execution gate.
- [ ] Multiple actions/interrupt IDs produce one complete official Resume.
- [ ] `Allow for this task` merges the grant and decisions into one `Command(update=..., resume=...)` and creates no intermediate `updateState` checkpoint.
- [ ] Approval Resume uses official `multitaskStrategy: "reject"`; 409/already-resolved conflicts refresh server state and never rely on `updateState` as CAS.
- [ ] Store policies are replayed to FastMCP visibility after normal start、crash restart and Desktop remount；a failed replay remains visibly inconsistent and fail-closed.
- [ ] Legacy pending checkpoints with obsolete adapter-prefixed tool identities fail recoverably and are never silently retargeted.
- [ ] Approval Dock is directly above Composer and is the only LangGraph approval UI.
- [ ] `ToolFallback` contains no approval controls or Resume callbacks；`ToolGroup` remains the official consecutive-call grouping layer.
- [ ] Awaiting approval leaves text input editable but locks every control that can start/change a Run.
- [ ] Auto/Skip status is distinct from actual tool success/failure.
- [ ] Backend checkpoints exact-ID `HumanApprovalResolution` from the official HITL returned update without parsing rejection text.
- [ ] Mixed-batch message-level `requires-action` never mislabels auto allow/deny calls as awaiting human action.
- [ ] Tool UI distinguishes human reject、policy block and approved MCP execution failure by `status/isError + evaluation + resolution`.
- [ ] Connector settings show only Always allow / Ask / Block per tool and implement safe compensation.
- [ ] Tauri contains no approval-mode/grant/reviewer decision logic.
- [ ] All automated commands pass and real RFEM E2E evidence is recorded before docs claim completion.

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-07-19-claude-aligned-tool-approval-implementation.md`. Execute in one of two ways:

1. **Subagent-Driven（推荐）** — Use `superpowers:subagent-driven-development`; dispatch one fresh worker per task, review after each task, and keep commits isolated.
2. **Inline Execution** — Use `superpowers:executing-plans`; execute this file task-by-task in the current session with the same red/green/commit checkpoints.

Do not start implementation until the user chooses an execution mode.
