# 子智能体统一展示与只读侧栏 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. 本计划采用当前会话直接执行，不自行派发子智能体；只获得写 plan 授权时不得开始实施。

**Goal:** 主标题栏唯一入口选择当前会话的子智能体，在右侧以主页面同一套组件只读展示，退役专用证据回传链路，并将头部组件迁为 `ChatHeader`。

**Architecture:** 保持现有唯一 assistant-ui／LangChain runtime；主子共享同源 Run Activity 和 transcript，以真实 task／namespace 隔离数据和 UI 选择。知识 child 继续使用官方 `create_agent → CompiledSubAgent → task`，只返回正常文字；移除研究结果 JSON、引用验证与来源 UI。右侧仍是 App Router Parallel Route，通过窄 UI context 管理开闭与选择。

**Tech Stack:** Next.js static export、React、TypeScript、shadcn Base UI、assistant-ui、LangChain／LangGraph／Deep Agents、Jest、pytest、Playwright、Windows Tauri WebView。

**Spec:** [2026-10-28-subagent-sidebar-design.md](../specs/2026-10-28-subagent-sidebar-design.md)。执行前必须完整阅读，尤其 R11–R13 及 A01–A29；本计划不替代 spec。

日期：2026-10-28。状态：当前源码实施已完成；focused 验证与限制见文末实施交付记录。未提交或发布。

## Global Constraints

- 唯一入口在主标题栏右侧栏按钮左边；侧栏没有“子智能体”标签、选择框、加号或第二入口。
- 当前会话全部调用跨轮保留，当前选中分支内按真实调用区分失败、重试和同名任务；内部普通工具不增加数量。
- 子会话只读，不挂 Composer／发送／编辑／重新生成／独立 Stop／审批提交／模型选择；主区 `ApprovalPresentation` 保持唯一写入 owner。
- 主子共用消息、Run Activity、Reasoning、普通工具、错误、折叠、viewport 和滚动；不保留专用 `TaskMessage` 或结果面板。
- 全量退役 `KnowledgeResearchDraft`／`KnowledgeResearchResult`／`KnowledgeEvidenceValidationMiddleware`／`KnowledgeCitationsMiddleware`／知识 `SourcePresentation`，不只是隐藏 JSON。
- 保留检索、权限、snapshot、真实工具错误、私有视觉字节隔离／清理和服务端 state-write 防伪；消息归属 `SourceActivityRecord` 不属于被删除的知识来源协议。
- `chat/chat-header.tsx` 导出 `ChatHeader`；测试迁到 `chat/__tests__/chat-header.test.tsx`；移除指定 `components/chat/conversation/`，不留转发壳。
- 双栏阈值为聊天内容容器 `56rem`，初始主区 `60%`、右区 `40%`，最小分别 `24rem`、`22rem`；窄于阈值使用 Sheet。
- Popover 宽 `24rem`，最大高度为 `24rem` 与可用高度较小值；header 使用 `h-12`；沿用 semantic tokens。
- 验收 viewport：`1440×900`、`1024×768`、`1920×1080`、`390×844`；Windows 缩放 `100%/125%/150%`。390px 只作响应式回归。
- 不升级依赖，不新增 runtime／HTTP 协议／数据库／通用 panel 或 session framework；TS contract 从 Python authority 导出。
- 当前核对版本：Deep Agents `0.7.18`、LangChain `1.4.2`；Frontend `@assistant-ui/react 0.15.27`、`react-langchain 0.0.36`、`@langchain/react 1.0.32`、JS SDK `1.9.31`。执行前重新核对 package／lock／已安装版本。
- 保留 child 原有 `180s` 私有截止时间、`4` 次模型调用、`3` 次搜索上限；`max_concurrency=3` 和根模型熔断不因 UI 调整改变。私有图像原有 `3` 张、每张 `2,000,000` bytes、总计 `6,000,000` bytes 上限不变。
- 路径均相对 `D:\AI\Opendesign`；下文 `agent/` = `apps/backend/agent-server/`，`desktop/` = `apps/desktop/`。命令注明工作目录，不能在仓库根创建 Python environment。
- 不自动 stage／commit，不覆盖其他 tracked/untracked 工作；每个任务的 checkpoint 是 review-ready diff。用户另行授权提交后只 stage 本任务预期路径。

## Review Focus

1. 私有图像 lifecycle 当前寄居在将删除的 citations middleware；完成、异常、取消及三个并发调用都必须按实际调用清理，不能串字节。测试归 Task 1、3。
2. 官方 task 会把部分 child state（包括 `ui`）合并回父图；仅隔离视觉位置不能防止 root/child 记录混用。测试归 Task 4、5。
3. 临时 Thread ID 转 remote ID、namespace 从 discovery 占位提升为实际 execution namespace，都不能重复计数或选错同名任务。测试归 Task 6、7、8。
4. `ReadonlyThreadProvider` 本身不足以隐藏带 approval prompt 的动作、模型选择和根 Todo；只读 capability 必须贯穿共享组件。测试归 Task 5、9。
5. 新 E2E 放进目录不代表会运行；knowledge fixture 当前 `testMatch` 只包含一个文件，且进程／端口只能单 worker 串行使用。测试归 Task 11。

## 实施顺序与文件地图

保留一份总计划，因为证据回传、shared facts、共同 renderer 与 scoped 侧栏消费同一条运行链。分三段逐步验收，不把所有修改堆到最后：

```text
Task 1 → Task 2 → Task 3             证据回传退役，检索／文字答复仍可用
                      ↓
                   Task 4 → Task 5   同源 scoped facts 与共同只读展示
                                  ↓
                       Task 6 → Task 7 → Task 8 → Task 9 → Task 10
                                                          ↓
                                                       Task 11 → Task 12
```

| 文件组 | Create／Move／Modify／Delete 与职责 | Task |
| --- | --- | --- |
| `agent/app/agent/params/subagents/knowledge_researcher/{visuals,middleware,tools,schemas,definition,prompts}.py` | 修改：保留视觉／检索／预算，删除引用封装与 Draft 输出，使用正常文字 | 1、3、4 |
| `agent/app/agent/params/subagents/knowledge_researcher/page_claims.py` | 删除：专用引用页码断言；不是删除 API 页码校验 | 3 |
| `agent/app/agent/params/middleware/knowledge_citations/{__init__,contract,middleware}.py` | 删除：先拆 visual lifecycle，再退役整个 citations package | 1、2 |
| `agent/app/agent/params/middleware/{factory,run_activity}.py` | 修改：窄视觉调用 middleware、同源 root／task facts | 1、2、4 |
| `agent/app/agent/params/{assembly.py,subagents/factory.py}` | 修改：实际装配 owner，传递已有 authority，注册共享过程；`subagents/__init__.py` 只是 re-export，不误当业务注册处 | 4 |
| `agent/app/agent/params/system_prompt/prompt.py`、`agent/app/security/auth.py`、`agent/app/agent/run_config.py` | 修改：正常答复规则、保留防伪、最终执行格式标记 | 2、3、4 |
| `agent/scripts/export_presentation_contracts.py`、`desktop/scripts/generate-presentation-contracts.mjs`、`desktop/src/lib/agent-server/generated/presentation-contract.ts` | 修改／重新生成：先删 sources，随后加入 scoped identity；不手改生成 TS | 2、4 |
| `desktop/src/components/chat/source-presentation.tsx`、`desktop/src/lib/agent-server/source-contract.ts` 及各自专属测试 | 删除：知识来源 renderer／parser／注册；保留普通 Markdown 链接 | 2 |
| `desktop/src/components/{MyAssistant.tsx,chat/run-activity-presentation.tsx,chat/task-presentation.tsx}` | 修改：同源 composition、原调用记录、数量入口和薄 scoped 绑定 | 2、5、7、8、9 |
| `desktop/src/components/assistant-ui/elements/thread.aui.tsx`、`desktop/src/lib/agent-server/run-activity-contract.ts` | 修改：共享只读 capability／viewport；同源记录校验 | 4、5、10 |
| `desktop/src/components/chat/conversation/conversation-header.tsx` 及原测试 | Move → `chat/chat-header.tsx`／`chat/__tests__/chat-header.test.tsx`；旧组件目录移除 | 6 |
| `desktop/src/components/chat/sidepanel/{sidepanel-context,sidepanel-header,sidepanel-content}.tsx` | context 新增；header/content 从 artifact 叶子迁移，只有容器／只读组合，没有新消息 UI | 6、8 |
| `desktop/src/app/(chat)/layout.tsx`、`(conversation)/layout.tsx` | 修改：使用 `ChatHeader`，组合同一 UI context；指定组件目录删除不等于擅自删除 Route Group | 6、8、10 |
| `desktop/src/app/(chat)/@artifact/{layout,page}.tsx` 及就近测试 | Move → `@sidepanel/`，公开 `/` URL 不变 | 8 |
| `desktop/src/components/chat/artifact/{artifact-header,artifact-empty}.tsx` 及就近测试 | Move → sidepanel 对应 owner；旧 artifact 占位组件目录移除 | 8 |
| `desktop/src/lib/chat/artifact-visibility-preference.ts` 及测试 | Move → `sidepanel-visibility-preference.ts`，只持久化 boolean | 6 |
| `agent/tests/fixtures/{knowledge_subagent_agent,knowledge_publication_server}.py`、Agent 相关测试／live 检查 | 修改：真实 task 普通文字、新 facts；去除仅属于退役协议的断言 | 1–4、11 |
| `agent/tests/evals/knowledge_retrieval/evaluators.py`、`agent/tests/evals/test_knowledge_retrieval_eval.py` | 修改：去除已失去依据的来源协议评分，不伪造 groundedness／retrieval relevance 分数 | 2、3 |
| `desktop/tests/e2e/{chat,tool-activity,knowledge-subagent}.spec.ts` | 修改：共同 renderer、唯一入口、真实 task identity 和只读断言 | 9、11 |
| `desktop/tests/e2e/subagent-sidebar.spec.ts` | 新增：跨轮次／切换／窄屏／焦点／关闭不取消 | 11 |
| `desktop/playwright.config.ts` | 修改：knowledge 模式显式收集新 sidebar spec，默认模式排除两份 knowledge specs | 11 |
| 长期 docs／AGENTS／原生 checklist | 修改真实已验证边界和目录；完整列表在 Task 12 | 12 |

实施前执行 `git status --short`、读取适用 AGENTS／architecture／testing。当前存在大量用户其他插件／Host 改动；不要 stash、clean、reset、批量 format 或创建覆盖它们的提交。新出现的同名目标文件先读其内容再协调。需要隔离工作树时，执行阶段再按 `using-git-worktrees` 处理，不在本次写 plan 阶段创建。

---

### Task 1: 先拆回私有图像调用生命周期

**Files:** Modify `agent/app/agent/params/subagents/knowledge_researcher/visuals.py`、`agent/app/agent/params/middleware/{factory.py,knowledge_citations/middleware.py}`；Test `agent/tests/agent/test_knowledge_researcher_visuals.py`、`test_knowledge_researcher_definition.py`。

**Interfaces:** 消费现有 `private_visual_session()`。在 `visuals.py` 导出 `KnowledgeVisualScopeMiddleware(*, knowledge_subagent_name: str | None)`，只通过官方 `awrap_tool_call(request, handler)` 为实际注册的知识 `task` 进入／退出私有 session；返回原始 `ToolMessage | Command`，不转换结果、改 status 或发布来源。

- [ ] **Step 1: 增加 RED 测试。** `test_visual_scope_survives_citations_removal`、`test_visual_scope_cleans_each_exit`、`test_concurrent_visual_scopes_do_not_share_bytes`：正常／异常／取消都清理各自缓存，非知识工具不启动 session；处理前后原 `Command.update`／tool-call ID 保持。三次并发中取消一项，另外两项还能看到各自图像。
- [ ] **Step 2: 在 Agent 目录运行 RED。** `uv run python -m pytest -q tests/agent/test_knowledge_researcher_visuals.py`；新增行为测试应因窄 middleware 尚未实现失败，不能因 import 路径错误伪造 RED。
- [ ] **Step 3: 实现窄 middleware。** factory 注册它；从 citations middleware 移走 `private_visual_session()`，其余引用逻辑暂由原 owner 执行，避免一条调用进入两次 cache session。
- [ ] **Step 3a: 迁移视觉测试的实际 owner。** `test_knowledge_researcher_visuals.py` 改为通过窄 middleware 验证 session 边界，删除它对 KnowledgeCitationsMiddleware 的 import；原异常／取消／并发／trace 断言全部保留，不能等 citations package 删除后才修 collection。
- [ ] **Step 4: 跑 focused GREEN。** `uv run python -m pytest -q tests/agent/test_knowledge_researcher_visuals.py tests/agent/test_knowledge_researcher_definition.py tests/agent/test_knowledge_citations_middleware.py`。保持当前业务输出，此任务只改变 lifecycle 的正确 owner。
- [ ] **Step 5: 检查 diff。** 只含职责拆分和有意义测试；无图片字节进入新状态、日志或异常文本。形成可独立审阅的 checkpoint，不自动提交。

### Task 2: 删除父来源发布协议与前端全部专用消费者

**Files:** Delete `agent/app/agent/params/middleware/knowledge_citations/` 三个文件；Modify `agent/app/agent/params/{middleware/factory.py,system_prompt/prompt.py}`、`agent/app/security/auth.py`、`agent/scripts/export_presentation_contracts.py`；Delete 两个 Desktop source 生产文件及 `chat/__tests__/source-presentation.test.tsx`、`lib/agent-server/__tests__/source-contract.test.ts`；Modify `desktop/src/components/MyAssistant.tsx`、生成脚本／TS；Modify evaluator 文件与 `agent/tests/agent/test_knowledge_{citations_contract,citations_middleware,publication,researcher_definition}.py`、`test_run_config.py`、`test_run_requests.py`、`agent/tests/evals/test_knowledge_retrieval_eval.py`、两份 knowledge fixtures、`agent/tests/live/test_knowledge_researcher_luna.py`、`desktop/src/components/__tests__/MyAssistant.test.tsx`。其中 citations contract／middleware 专属测试迁完有效断言后删除。

**Interfaces:** 仍保留 `PresentationContract.runActivity`／`RunActivityRecord`；删除 `PresentationContract.sources`。`extract_observed_agent_output(state: dict[str, Any]) -> dict[str, Any]` 改为读取真实 task ToolMessage 文字和最终文字／真实消息 ID，不再 `json.loads` 来源结果，不再 import retired constant。

- [ ] **Step 1: 写 RED。** Agent `test_parent_preserves_text_without_sources_ui`／`test_retired_source_fields_remain_untrusted`；Desktop `MyAssistant.test.tsx` 验证普通 Markdown 消息、无 Sources 注册。断言 `not any(item['name'] == 'sources' for item in state.get('ui', []))`；`validate_client_presentation_state({'ui': []})` 等既有伪造入口仍被拒绝。

  ```python
  assert not any(item["name"] == "sources" for item in state.get("ui", []))
  with pytest.raises(ValueError):
      validate_client_presentation_state({"ui": []})
  ```
- [ ] **Step 2: 跑 RED。** Agent：`uv run python -m pytest -q tests/agent/test_knowledge_publication.py tests/agent/test_run_config.py tests/agent/test_run_requests.py`；Desktop：`pnpm exec jest --runInBand --runTestsByPath src/components/__tests__/MyAssistant.test.tsx`。新增断言应暴露旧来源发布／注册。
- [ ] **Step 3: 删除生产链路及注册。** 父 prompt 不要求稳定 ID、证据数组或页码强制配对；改用普通文字结果。auth 在自己的 owner 内保留 `ui`／`structured_response`／保留 retired artifact 字段的注入拒绝，不为常量继续保留 citations package。`SourceActivityRecord`／消息归属字段不删除。
- [ ] **Step 4: 同步生成及真实消费者。** 删除知识 SourceDataUI／SourceTextPart／来源卡／parser；主消息恢复现有默认 Markdown。Agent exporter 只输出 Run Activity。在 Desktop 运行 `node scripts/generate-presentation-contracts.mjs` 和 `node scripts/generate-presentation-contracts.mjs --check`，再 `pnpm run typecheck`。
- [ ] **Step 5: 收敛旧 evaluator。** 保留明确标为 lexical fixture proxy 的 `answer_correctness`／`answer_relevance`；删除依赖任务来源 ledger／Sources UI 的 `groundedness`、`retrieval_relevance` 及对应旧断言。不把缺数据计为通过，不改 `cases.json`、API 检索 gold、语料或旧评测成绩。
- [ ] **Step 5a: 删除包前扫完整 imports。** 两份 knowledge fixture、definition 测试和 live Luna 测试中的 citations import／根注册一起换为原正常 task 加 Task 1 的窄视觉 middleware；此阶段 child Draft 尚在，不提前保留新旧协议双读分支。`uv run python -m pytest --collect-only -q` 必须无 retired import／collection error，skip 的 live 模块同样要能 import。
- [ ] **Step 6: 跑 GREEN 与 collection。** 上述 focused tests、`uv run python -m pytest -q tests/evals/test_knowledge_retrieval_eval.py`、Desktop MyAssistant 测试和生成 check 通过。仅退役功能专属 tests 可删除，原图像／防伪断言必须已迁回有效 owner。

### Task 3: 子研究员改为正常文字，删尽结果封装及来源 ledger

**Files:** Modify `agent/app/agent/params/subagents/knowledge_researcher/{definition,prompts,schemas,tools,middleware,visuals}.py`；Delete `page_claims.py`；Modify 同模块 Agent tool／scope／limits／visuals／definition／compatibility／prompt-security tests、`tests/fixtures/{knowledge_subagent_agent,knowledge_publication_server}.py`、`tests/agent/test_knowledge_subagent_fixture.py`、两份 knowledge live tests；Delete `test_knowledge_researcher_result.py`，拆迁 `test_knowledge_source_boundary.py`、`test_knowledge_researcher_evidence.py` 的有效保护后删除无职责文件；更新 eval extraction tests。

**Interfaces:** `create_knowledge_researcher(...) -> CompiledSubAgent` 不再设置 `response_format`。`KnowledgeSearchArtifact` 仅保留 `snapshot_id: SnapshotId`、`physical_attempts: int`（1–2），不含完整 sources。`EphemeralVisualCache.put(tool_call_id, parts, *, evidence: tuple[SafeEvidence, ...]) -> None` 私有保存当前响应的图像关联；`labels(tool_call_id: str) -> tuple[str, ...]` 只为当次模型请求提供文档／位置说明，不输出长 source ID 或维护父图 ledger。

- [ ] **Step 1: 写 RED。** `test_native_task_returns_last_nonempty_ai_text` 用真实官方 task 与确定性 child，断言 `task_result.content == '合成跨度为 12 米'`，child bound tools 只有 `search_knowledge`，无 `KnowledgeResearchDraft`，无 `structured_response`。`test_empty_search_returns_plain_limitation`／`test_tool_error_is_not_retrieval_empty` 覆盖空结果与真实 error；图像关联／snapshot 混用测试迁入 `test_knowledge_researcher_tool.py`、`test_knowledge_researcher_client.py`。

  ```python
  assert task_result.content == "合成跨度为 12 米"
  assert "structured_response" not in child_state
  assert "sources" not in search_artifact.model_dump()
  ```
- [ ] **Step 2: Agent RED。** `uv run python -m pytest -q tests/agent/test_knowledge_researcher_definition.py tests/agent/test_knowledge_researcher_tool.py tests/agent/test_knowledge_researcher_compatibility.py`。先记录旧 Draft／JSON 断言失败。
- [ ] **Step 3: 移除 ToolStrategy、Draft／Result、source_id_for／KnowledgeSource、证据校验 middleware／页码匹配器和强制来源 prompt。** 搜索工具输出文档名、真实页码、摘录和实际限制，不拼 hash 来源键。内部 snapshot／physical attempt 继续按同一查询 scope 校验。
- [ ] **Step 4: 保留独立保护。** `_sanitize_child_model_response`、deadline、真实 `ToolMessage.status`、安全错误、模型／搜索上限不删。图像在 API 响应的既有 typed 关联校验后放到私有 cache，请求后清理；移除仅给结果验证用的 consumed-source ledger，不把图像改存 artifact／checkpoint。
- [ ] **Step 5: 更新 fixture／live 检查源码。** 确定性 child 直接返回正常 AIMessage，parent 从真实 tool content 汇总；不保留解析旧研究 JSON 的兼容分支。live 只调整断言，除显式 opt-in 不发真实请求。
- [ ] **Step 6: GREEN。** Agent：`uv run python -m pytest -q tests/agent tests/evals/test_knowledge_retrieval_eval.py`。执行负面扫描：`rg -n 'KnowledgeResearchDraft|KnowledgeResearchResult|KnowledgeEvidenceValidationMiddleware|KnowledgeCitationsMiddleware|SourcePresentation|source_id_for' app tests scripts`；生产引用和旧断言应为零。保留 auth retired-field 拒绝用例／文档描述不能被误删。

### Task 4: 一个 Run Activity 契约支持 root 与真实 child scope

**Files:** Modify `agent/app/agent/params/middleware/run_activity.py`、`middleware/factory.py`、`subagents/factory.py`、`knowledge_researcher/{definition,middleware}.py`、`params/assembly.py`、`app/agent/run_config.py`；Modify exporter／生成 TS／`desktop/src/lib/agent-server/run-activity-contract.ts`／`desktop/src/components/chat/run-activity-presentation.tsx` 的根过滤；Test Agent `test_run_activity.py`、`test_params.py`、`test_params_package_boundaries.py`、`test_subagent_concurrency.py`、Desktop `run-activity-contract.test.ts`。

**Interfaces:**

- `ActivityIdentity.task_tool_call_id: str | None = None`，wire 为 `taskToolCallId`，长度 1–512；root omitted/null，child 为真实 task call ID。
- `RunActivityMiddleware(*, effective_run_context: EffectiveRunContext | None, scope: Literal['root','task'] = 'root')`；保留现有 hook signatures。
- `create_subagents_param(*, model_environment: ModelEnvironment, effective_run_context: EffectiveRunContext | None = None, skills_sources: Sequence[str] | None = None) -> list[SubAgent | CompiledSubAgent]`。
- `create_knowledge_researcher(..., effective_run_context: EffectiveRunContext | None = None)`；知识构造仍在自己的 definition 中。
- 最终执行标记定为 `agent-chat-20261028`；`schemaVersion` 仍为同一展示契约的 `1`，按 typed source 新增 scope 字段；不创建前端版本镜像。

- [ ] **Step 1: RED 测试。** `test_parent_and_two_children_keep_scoped_activity`、`test_child_ui_merged_to_parent_is_filtered`、`test_resume_preserves_child_call_identity_and_started_at`、`test_task_context_resets_after_cancel`。真实标准 task 并发，完成顺序颠倒；父 `taskToolCallId` 为空，两个 child 为实际 call IDs，消息分类与 terminal 不互相覆盖；重启／resume 不重置开始时间，未知终态不伪造取消。

  ```python
  task_ids = {item["props"].get("taskToolCallId") for item in records(state, "run")}
  assert task_ids == {None, "call-a", "call-b"}
  ```
- [ ] **Step 2: 跑 RED。** Agent `uv run python -m pytest -q tests/agent/test_run_activity.py tests/agent/test_subagent_concurrency.py`；Desktop `pnpm exec jest --runInBand --runTestsByPath src/lib/agent-server/__tests__/run-activity-contract.test.ts`。当前 nested guard／closed-key validator 应使新断言失败。
- [ ] **Step 3: 真实 invocation context。** 在原生已装配 `task` 的官方 tool middleware 边界建立调用期 ContextVar：保留 authority context、实际 call ID 与父调用链，finally reset；嵌套调用覆盖后恢复，不把模型 args 当权威身份。root 与 task 模式分别读自己的 context，缺 authority 时不发布假记录。不修改 CompiledSubAgent runnable 或官方返回 Command。
- [ ] **Step 4: 同源发布。** run UI ID／source UI ID 必须纳入 task scope，source message ID 保持真实。保留 child graph 的 `ui` reducer；允许官方 state-update 自然合并，消费者显式按 `taskToolCallId`／Thread／分支过滤。父异常／cancel teardown 不写 fake terminal；child 成功才发布自己的 complete。
- [ ] **Step 5: 全部实际 child 注册。** knowledge 通过自身 middleware 组装加入 task 模式；`subagents/factory.py` 为默认 general-purpose 使用官方 `GENERAL_PURPOSE_SUBAGENT` 的声明式 override，只增加同源 middleware 和原有 skills 来源，model／tools／permissions／backend 由原 framework 继承；不复制 harness 的 Filesystem／Summarization／Patch stack，不注册进程全局 model profile。测试比较 override 前后的可见工具与权限，不能意外扩大能力。`__init__.py` 仅维持 export。
- [ ] **Step 6: 同步 authority、validator 和根消费。** 生成 TS；parser 接受合法 scope、拒绝空／过长／未知字段；根 `RunActivityFactsProvider` 先过滤非 root 记录再建 maps。此步必须与新增 child `ui` 同时落地，避免 root map 被 child 同 logical Run 覆盖。更新执行 schema 准入测试，不修改真实历史。
- [ ] **Step 7: GREEN。** 跑上述 Agent／Desktop tests，`node scripts/generate-presentation-contracts.mjs --check`、`pnpm run typecheck`。增加 `test_default_general_purpose_emits_same_activity_without_extra_tools`，防止只为 knowledge 特例接线。

### Task 5: 提取同一 transcript 与只读 capability

**Files:** Modify `desktop/src/components/assistant-ui/elements/thread.aui.tsx`、`desktop/src/components/chat/run-activity-presentation.tsx`、`desktop/src/components/MyAssistant.tsx`；Test `thread.aui.test.tsx`、`thread-rendering.test.tsx`、`chat/__tests__/run-activity-presentation.test.tsx`、`components/__tests__/MyAssistant.test.tsx`。

**Interfaces:**

- `ThreadProps.readOnly?: boolean`，默认 false；同一 `ThreadRoot`／`ThreadMessage`／Viewport／工具 renderer。
- `ActivityScopeInput = { threadId: string; taskToolCallId: string | null; ui: readonly unknown[]; isRunning: boolean; isLoading: boolean; pending: boolean; error: unknown }`，位于 `run-activity-presentation.tsx`。
- `RunActivityFactsProvider({ children, input? }: PropsWithChildren<{ input?: ActivityScopeInput }>)`：root 无 input 时由单独 root reader 使用现有官方 hooks；child 显式 input，不能退回 root extras。
- `ChatTranscript(props: ThreadProps & { disclosure: RunActivityDisclosure; activityInput?: ActivityScopeInput; externallyOwnedToolCallIds?: ReadonlySet<string> })`，同文件导出；两个区域都调用它，内部统一组合 RootUserMessage／RootAssistantMessage／Run Activity 与 Thread。

- [ ] **Step 1: RED。** 同样的消息、reasoning、tool 及分类记录分别挂 main／readOnly ChatTranscript，断言消费同一消息组件、相同状态文案和折叠层级；child 无 textbox、发送、重新生成、独立 Stop、编辑、反馈写入、模型选择、根 Todo。带 `approval.prompt` 的 child 工具也不能出现允许／拒绝按钮，合法主审批仍恰好一份。
- [ ] **Step 2: 跑 RED。** Desktop `pnpm exec jest --runInBand --runTestsByPath src/components/assistant-ui/elements/__tests__/thread-rendering.test.tsx src/components/chat/__tests__/run-activity-presentation.test.tsx`。
- [ ] **Step 3: 在原 registry seam 开放只读模式和共同 composition。** 不复制 Thread、ToolFallback 或 message map。纯查看动作保留；可写动作必须从共同 capability 路径屏蔽，不能只隐藏按钮 CSS。`ThreadViewportControl` 的滚动能力保留，根 Todo／Composer interaction 只在 main 模式挂载。
- [ ] **Step 4: facts scope 分离。** 将当前 `useDerivedRunFacts` 分成 root hook reader 与接受显式 input 的共同派生；maps 只保存派生引用，不新增消息 store。保留真实消息来源、未分类流式文字、失败／取消不假完成等既有规则。
- [ ] **Step 5: MyAssistant 切换到 ChatTranscript。** 主模型、权限、Workspace preflight、Composer references 和唯一审批仍由原 owner 提供。去除旧重复 facts wrapper／重复 RunActivityHost，未锚定 activity 的展示不依赖必须存在 Composer。`task-presentation.tsx` 不 import 此模块的 renderer，避免 `run → task → run` 循环。
- [ ] **Step 6: GREEN。** 跑上述测试加 `thread.aui.test.tsx`／`MyAssistant.test.tsx`、`pnpm run typecheck`。这一步先证明共同组件可工作，不伪称右侧已接通。

### Task 6: 建立窄 UI context，并完成 ChatHeader 目录迁移

**Files:** Create `desktop/src/components/chat/sidepanel/sidepanel-context.tsx` 及 `__tests__/sidepanel-context.test.tsx`；Move header／test 至 `chat/chat-header.tsx`／`chat/__tests__/chat-header.test.tsx`；Move visibility helper／test 至 sidepanel 命名；Modify `(chat)/layout.tsx`、`(chat)/(conversation)/layout.tsx`、就近 layout tests。

**Interfaces:**

```ts
type TaskSelection = {
  connectionKey: string;
  threadId: string;
  ownerMessageId: string;
  parentTaskIds: readonly string[];
  toolCallId: string;
};
type SidePanelViewPreferences = {
  scrollTop: number;
  disclosure: ReadonlyMap<string, boolean>;
};
```

context 导出 `SidePanelProvider({ owner, children })`／`useSidePanel()`；`owner` 类型为 `{ connectionKey: string; threadId: string; remoteId?: string }`，`threadId` 是当前官方 main Thread item ID，remote ID 到达时只在同一 item 内提升别名。接口为 `open: boolean`、`selection: TaskSelection | null`、`setOpen(open: boolean): void`、`selectTask(selection: TaskSelection): void`、`clearSelection(): void`、`getViewPreferences(key: string): SidePanelViewPreferences`、`setViewPreferences(key: string, prefs: SidePanelViewPreferences): void`。只存 UI 选择、滚动与折叠，不能存 snapshot、messages、ui facts 或权限。

- [ ] **Step 1: 迁移现有测试并增加有意义状态测试。** `selecting_task_opens_panel`、`closing_panel_does_not_submit_or_cancel`、`thread_alias_promotion_keeps_same_selection`、`connection_change_cannot_restore_other_selection`；模拟同一 runtime 由临时 ID 获得 remote ID，不按标题关联，不复制 backend state。
- [ ] **Step 2: RED。** Desktop `pnpm exec jest --runInBand --runTestsByPath src/components/chat/__tests__/chat-header.test.tsx src/components/chat/sidepanel/__tests__/sidepanel-context.test.tsx`。先因新 context 行为未实现失败；文件移动本身不单独写镜像测试。
- [ ] **Step 3: 实现唯一 UI owner。** layout 只组合 provider，不另持一份相同 selection。连接／Thread 身份从既有 runtime 传入，context 不 import MyAssistant。UI map 以连接＋真实 Thread 归属隔离；同一 runtime 的 remote ID 提升仅迁移 UI 偏好。实际选中分支不再包含调用时清除选择。
- [ ] **Step 4: 完成 header 命名与 imports。** 导出 `ChatHeader`／内部 `ReadyChatHeader`；原 ArtifactVisibility context 从 header 移出，layout 和 route 使用新 owner；现有 loading／empty／项目恢复 gate 不改变。旧 conversation 组件和测试全部移动后移除该目录，不动 Route Group 页面。
- [ ] **Step 5: helper 仅保存 boolean。** 新 key 精确为 `chat.sidepanel-visibility.v1`；保留原 helper 的验证／无 storage 容错，不读取／清扫旧 artifact key，不持久化 selected task、prompt 或返回。
- [ ] **Step 6: GREEN。** 以上测试、`src/app/(chat)/__tests__/layout.test.tsx`、迁移后 helper tests、`pnpm run typecheck`。检查旧 header import／re-export 为零，`Test-Path src/components/chat/conversation` 为 false。

### Task 7: 官方发现投影与标题栏唯一选择框

**Files:** Modify `desktop/src/components/chat/task-presentation.tsx`、`chat/chat-header.tsx`、`(chat)/layout.tsx`；Test `chat/__tests__/task-presentation.test.tsx`、`chat-header.test.tsx`。

**Interfaces:** 在 task 文件导出 `TaskPresentationProvider({ connectionKey, children })`、`useTaskIndex()` 和 `SubagentSelector()`。index 为 `loading | unavailable | ready` 的只读派生；ready 含按消息顺序的 entries，每项引用官方 discovery snapshot、TaskSelection、名称／摘要／深度、关联的真实 task 状态／权威 timing。`taskSelectionKey(selection: TaskSelection): string` 对连接／Thread／owner／父链／call ID 做确定性编码，**不包含会提升的 namespace**。

- [ ] **Step 1: RED。** `counts_three_calls_across_two_turns`、`deduplicates_stream_history_and_namespace_promotion`、`does_not_count_internal_search_or_mcp_app`、`same_name_duplicate_local_ids_keep_owner_scope`。实际官方 snapshots／native 原消息引用用于发现和 owner 关联；discovery 只有一条占位记录时不能伪造三条任务。
- [ ] **Step 1a: 明确合法重复与歧义边界。** 重复 local ID 用例使用不同 child 内部的工具／消息 ID，不伪造框架要求唯一的原生委派 call ID。若真实输入无法唯一关联 owner，index 必须 unavailable，不按名称／数组位置猜配。
- [ ] **Step 2: RED。** `pnpm exec jest --runInBand --runTestsByPath src/components/chat/__tests__/task-presentation.test.tsx src/components/chat/__tests__/chat-header.test.tsx`；旧实现应缺少新 count／selector 行为。
- [ ] **Step 3: 实现纯展示 index。** 使用同一根 stream／`useLangChainSubagents`／官方任务及原调用消息引用；snapshot.namespace 只作为当前 selector target，不按 `tools:<id>` 手拼路径。只读引用比较和 memo 派生，不累积任务 registry。记录歧义／读取不完整时 unavailable，不将部分数量当总数或显示上一 Thread 的 0。
- [ ] **Step 4: SubagentSelector 使用现有 Popover／Button／Item／ScrollArea。** 每行名称一行、摘要最多两行、同名稳定序号、状态文字／图标和整行打开动作；状态变化不排序。N=0 隐藏，loading 不闪旧数字；数据行只有真实 metadata。入口紧邻 PanelRight 左侧，原项目恢复控件放在二者之前。
- [ ] **Step 5: 接 UI context。** `selectTask` 收起菜单并打开侧栏；当前选中项再次点击仍可打开，不提交运行。不存在标题栏以外的 selector。纯展示 projection provider 包在两个区域共同范围内，且位于既有根 runtime 之下。
- [ ] **Step 6: GREEN。** 列表超过四项仍全部可滚达，键盘／Escape／当前选中标记、1024px 长标题不挤掉开关，且只开菜单不挂载任何新增 scoped 详情 reader。

### Task 8: Scoped 只读适配接入 @sidepanel，复用 ChatTranscript

**Files:** Move `@artifact/{layout,page}.tsx` 及测试至 `@sidepanel/`；Move artifact 叶子与测试至 `sidepanel-header.tsx`／`sidepanel-content.tsx`；Modify `task-presentation.tsx`、`(chat)/layout.tsx`；Test task／sidepanel／route tests。

**Interfaces:** `ScopedTaskMessages({ selection, children })` 是 task 文件中的薄绑定，`children(scope)` 接收 `{ activityInput: ActivityScopeInput; phase: 'loading' | 'ready' | 'unconfirmed'; retryRead: () => void }`。它在已捕获的根 stream 上调用官方 `useMessages(stream, target)`／`useValues(stream, target)`，仅 transcript 子树挂 `ReadonlyThreadProvider`。`sidepanel-content.tsx` 在此 children 内组合 Task 5 的 `ChatTranscript(readOnly=true)`；task 文件不反向 import run renderer。

- [ ] **Step 1: RED。** `sidebar_uses_shared_transcript_with_exact_child_scope`、`late_a_cannot_replace_selected_b`、`namespace_promotion_keeps_selection`、`closing_view_releases_only_view_subscription`。child state `ui` 与 messages 同 scope；root／其他 child 的 marker 即使由官方合并进入数组也必须过滤。
- [ ] **Step 2: RED。** 跑 `task-presentation.test.tsx`／新 `sidepanel-content.test.tsx` 和迁移后的 `@sidepanel` route tests。
- [ ] **Step 3: 迁移 reader，删除 TaskMessage／独立 TaskCard result 组合。** 使用现有官方 converter；真实 ToolMessage error 补读按同一 child call ID 保留。registered Tool UI／MCP App 优先级照旧。没有 target 时给准确不可读状态，不从父 JSON 重建 transcript。
- [ ] **Step 4: readiness 与重读。** `useValues` 到达真实 scoped snapshot 是读取回执；初始空数组不代表空历史。10 秒仍无回执显示“会话暂未加载完成”，这是本地读取未确认，不伪装后端运行失败。仅在当前身份仍匹配时重挂选中 scoped reader 重新订阅，不调用根 reload、submit、cancel 或额外业务检索。现有 `useChannelEffect.onError` 仅报告回调异常，不能误当网络错误接口。
- [ ] **Step 5: route／容器迁移。** named slot 改为 `sidepanel`，路由 layout 只组合内容。header 为普通任务标题、只读说明／真实状态和关闭，无 tab／菜单／加号。无选择时 Empty 明确引导从主标题栏选择，关闭无运行副作用。
- [ ] **Step 6: GREEN。** 特别测试快速完成之后首次展开，以及刷新后首次展开，真实工具参数／返回与最后文字答复必须存在；不能放慢 fixture 或只检查 HumanMessage／父最终答案。

### Task 9: 主区只剩原生委派工具记录，移除 TaskTray

**Files:** Modify `desktop/src/components/chat/{task-presentation,run-activity-presentation}.tsx`；Test 对应 task／run-activity tests、`MyAssistant.test.tsx`。

**Interfaces:** 保留 `TaskGroupContent` 的原索引 scope；其已识别原生委派项渲染“调用子智能体 · {name}”，仅允许查看父输入参数，不提供打开侧栏动作、不渲染 child status／time／result。普通工具继续交给同一个正常 ToolFallback。

- [ ] **Step 1: RED。** 同一根消息含 reasoning、普通工具、两个原生 task；断言原始顺序／ID 不变，主区无 child spinner／成功失败图标／耗时／嵌套文字／JSON／打开按钮。footer 无 task-tray，Todo、主审批和最终回答仍可用。
- [ ] **Step 2: RED。** `pnpm exec jest --runInBand --runTestsByPath src/components/chat/__tests__/task-presentation.test.tsx src/components/chat/__tests__/run-activity-presentation.test.tsx src/components/__tests__/MyAssistant.test.tsx`。
- [ ] **Step 3: 更换 product mount。** TaskGroupContent 使用原索引＋原调用 scope；RunActivityHost 不再挂 TaskTray。移除死绑定／未使用 imports；不删除通用官方 TaskCard／TaskTray registry 文件，不用 CSS 隐藏继续工作的专用 UI。
- [ ] **Step 4: 贯穿只读边界。** child 再委派时也是相同简洁工具记录；普通 child 工具含 approval prompt 时不出现可提交动作。主区原 getOwnedApprovalToolCallIds／ApprovalPresentation 关联保持，不能因 task 卡消失而丢失可处理审批。
- [ ] **Step 5: GREEN。** 同时验证 registered Tool UI／MCP App 不被 task 分类劫持；根 Run Activity、两个轮次答案和原始消息归属没有被机械 source 清理误删。

### Task 10: 双栏／窄屏、焦点和独立阅读位置

**Files:** Modify `desktop/src/app/(chat)/layout.tsx`、sidepanel context／content／header、`thread.aui.tsx` 的同源 viewport props、相关 layout／thread／sidepanel tests。

**Interfaces:** 共享 Thread 增加可选 `viewportState?: { initialScrollTop: number; onScrollPositionChange: (top: number) => void }`，只用于 UI 阅读位置；真正的流式跟随／回到最新继续由官方 viewport 控制。`SidePanelViewPreferences` 按 TaskSelection key 保存本次应用内的 scroll／disclosure，不持久化内容。

- [ ] **Step 1: RED。** `uses_content_width_not_window_width_for_sheet`、`resize_mounts_one_scoped_view`、`restores_each_selected_view_without_moving_root`、`closing_returns_focus_to_header_toggle`。覆盖左导航打开但 viewport 仍较宽、正在阅读上方时 token 到达、菜单选中／外部关闭／Escape。
- [ ] **Step 2: RED。** 跑 `(chat)/__tests__/layout.test.tsx`、`sidepanel-context.test.tsx`、`sidepanel-content.test.tsx`、`thread-rendering.test.tsx`。
- [ ] **Step 3: 实现尺寸。** 使用现有 Resizable／Sheet；内容容器宽度以 layout ref 的 ResizeObserver 测量，与根 rem 尺寸比较，不只调用 viewport `use-mobile`。达到 `56rem` 双栏 60/40 和 24/22rem 下限；未达到用右 Sheet。两种模式条件挂载同一 slot，不同时 mount 两份 child。
- [ ] **Step 4: 保留官方滚动。** 在共享 Viewport 的公开 ref／onScroll seam 中仅保存／一次恢复 offset；不写第二套 stick-to-bottom／消息高度缓存。用户上滚后不拉底，“回到最新”复用同组件；恢复前等当前 scoped snapshot 到达。
- [ ] **Step 5: 焦点与尺寸细节。** 选择后焦点到任务标题；关闭到主标题栏开关；宽屏侧栏不圈焦点，Sheet 用原组件管理。Popover 24rem／可用最大尺寸、长字／代码局部滚动、主题和 motion-reduce 都沿用既有 token／行为。
- [ ] **Step 6: GREEN。** 上述交互测试通过；实际 browser 渲染和 Windows 缩放留到 Task 11–12，不能用 jsdom 尺寸 mock 证明视觉验收。

### Task 11: 真实协议 fixture 下的完整 Browser 回归

**Files:** Modify `desktop/tests/e2e/{chat,tool-activity,knowledge-subagent}.spec.ts`、Create `subagent-sidebar.spec.ts`；Modify `desktop/playwright.config.ts`、Agent knowledge／publication fixtures 与 `test_knowledge_subagent_fixture.py`；必要的 fixture 模式只进现有测试配置，不改生产权限。

**Interfaces:** knowledge 模式 `testMatch` 精确收集 `['knowledge-subagent.spec.ts','subagent-sidebar.spec.ts']`；非 knowledge 模式将两者加入 `testIgnore`。继续 `workers: 1`、`fullyParallel: false`，现有 fixture 端口 `8123/8124` 不并行共享。

- [ ] **Step 1: 加 RED 浏览器场景。** 新 spec 至少覆盖：`counts_all_turns_and_keeps_retries`、`selects_same_name_children_without_leakage`、`completed_before_first_open_has_tool_history`、`reload_restores_child_history`、`closing_sidebar_does_not_cancel_parent`、`readonly_child_never_submits`、`narrow_sheet_and_keyboard_focus`、`scroll_is_independent`。请求监听断言查看操作不产生 run／Respond／END／cancel。

  ```ts
  await expect(page.getByRole("button", { name: "3 个子智能体", exact: true })).toBeVisible();
  const sidebar = page.getByRole("complementary", { name: "子智能体会话" });
  await expect(sidebar.getByRole("textbox")).toHaveCount(0);
  await expect(page.locator('[data-slot="aui_task-tray"]')).toHaveCount(0);
  ```

  宽屏侧栏 `aside` 的可访问名称固定为“子智能体会话”；窄屏 Sheet 使用相同可读标题与自身 dialog role，不用宽屏 role 断言掩盖模态差别。
- [ ] **Step 2: 先验证 collection。** Desktop 运行 `pnpm exec cross-env KNOWLEDGE_E2E_FIXTURE=1 playwright test --list`，列表必须包含两份 knowledge／sidebar specs；再 `pnpm exec playwright test --list`，默认列表不能误收它们。修正匹配后才运行 RED，避免“零测试通过”。
- [ ] **Step 3: 迁移旧 browser assertions。** 删除来源卡／Draft tool／task-tray 的预期，但保留真正的搜索参数、返回、安全错误、非知识 inspector、同名三调用、快速完成竞争和重启历史身份断言。请求／工具证据来自真实 fixture 协议，不从页面假文本推断。
- [ ] **Step 4: 按本计划跑 GREEN。** Desktop `pnpm run test:e2e:knowledge`，以及 `pnpm exec playwright test chat.spec.ts tool-activity.spec.ts`。同一测试服务串行使用；需要独立 Next 输出时沿现有 NEXT_DIST_DIR 配置做测试自有目录，不能终止日常服务或占用它的缓存。
- [ ] **Step 5: 同尺寸视觉检查。** 四种 spec viewport、浅／深主题分别核对入口位置、无右侧标签、主子相同过程样式、主区无证据封装、长列表／长文不遮挡；检查 browser console。截图／临时 QA 文件放仓库外，记录缺陷并修正，不增加永久假 UI。
- [ ] **Step 6: 结果边界。** 此任务只证明确定性 browser／协议链，真实 Tauri／模型／知识服务还需 Task 12，不将 fixture 的绿色结果写成 production acceptance。

### Task 12: 全量门禁、原生／live 检查与长期文档交付

**Files:** Modify `apps/desktop/{AGENTS.md,src/AGENTS.md,docs/README.md,docs/architecture.md,docs/frontend-engineering.md,docs/design-system.md}`、`apps/backend/agent-server/docs/architecture.md`、`app/agent/params/README.md`；Modify `docs/{status.md,CHANGELOG.md,development/testing.md,architecture/overview.md,architecture/target-architecture.md}`；Modify `desktop/tests/e2e/official-assistant-ui-tauri-checklist.md`。只有目标方向变化才改 target，不写实现流水账。

**Interfaces:** 以 spec A01–A29 和下面 coverage 表为交付 contract；本计划的 checkbox 只在实际完成后勾选。

- [ ] **Step 1: 全量 Agent。** 在 Agent 目录依次执行 `uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings`、`uv run python -m pytest -q`。pytest collection 不得依赖已删除的 citations／Draft 包；跳过的 live 项按真实输出记录。
- [ ] **Step 2: 全量 Desktop。** 在 Desktop 目录执行 `node scripts/generate-presentation-contracts.mjs --check`、`pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`、`pnpm run test:e2e:knowledge`。每条命令单独记录 exit/result；不要用后一个 exit 覆盖前一失败，也不要批量格式化用户改动。
- [ ] **Step 3: 原生与真实服务。** 使用测试自有数据／Thread／状态目录完成 Windows Tauri WebView、100/125/150% 缩放、主子并行／刷新／只读／关闭不取消。真实 Luna synthetic opt-in 使用原有 `RUN_KNOWLEDGE_RESEARCHER_LUNA_LIVE_TESTS`，现有语料 opt-in 使用 `RUN_KNOWLEDGE_EXISTING_AGENT_LIVE`；不打印凭据，不改正常项目／数据库，不擅自启动付费 probe。无相应已授权环境时逐项标为未执行，不能勾选原生／live 验收。
- [ ] **Step 4: 退役与目录扫描。** `rg` 在 production source 中不再找到知识 Draft／Result／Citations／SourcePresentation／page_claims／source-contract／SourceDataUI／TaskMessage 生产引用；保留运行消息归属、auth 拒绝测试和历史文档不是失败。`Test-Path` 验证指定 chat/conversation 组件目录与旧 artifact 组件／slot 已移除；普通 `(conversation)` Route Group 仍存在并使用 ChatHeader。
- [ ] **Step 5: 同步长期 docs。** 新行为与每层实际证据同一 change 更新；只列当前能力与限制，不把子过程界面正常当作检索质量修复。不恢复被删除的引用机器核验／来源卡主张。准确记录执行格式、数据未迁移、source_message_id 仍属消息归属的区别。
- [ ] **Step 6: 根门禁。** `graphify update .`、`pwsh -NoProfile -File scripts/check-docs.ps1`、`pwsh -NoProfile -File scripts/tests/check-docs.ps1`，以及所有受影响路径的 `git diff --check`。Graphify 结果属 ignored cache，不 stage。文档 checker 的既有长文件 warning 与真实失败分开报告。
- [ ] **Step 7: 最终人工审阅。** 核对下面 coverage、测试实际 collection、依赖／lock 无意外改变、shared renderer 无复制、只读无隐藏写动作、ui scope 无错配、视觉 cache 无敏感 bytes 泄露。只把本任务清单交付；授权提交前检查 `git status --short` 和 staged diff，不替其他任务提交。

## Spec coverage 与完成定义

| Spec | 直接实施／验证任务 |
| --- | --- |
| R1、R2；A01–A03 | 6、7、10、11 |
| R3；A04、A08、A14、A16、A20、A21 | 4、6、7、8、11 |
| R4；A06、A07、A22 | 2、7、9、11 |
| R5；A05、A15、A17、A18 | 5、8、10、11 |
| R6；A09、A10、A21、A24 | 3、4、5、7、8 |
| R7；A08、A13–A16 | 6、7、8、10、11 |
| R8；A11、A12、A22 | 5、8、9、11 |
| R9、R10；A02、A17–A19 | 6、8、10、11、12 |
| R11；A20、A23、A24 | 4、5、8、9、11 |
| R12；A25–A27、A29 | 1、2、3、4、11、12 |
| R13；A28 | 6、12 |

完成必须同时满足：预期文件清单与删除链路齐全；root／child 使用同一组件；A01–A29 各自有对应证据或明确未完成项；全量失败／跳过原因已披露。不得用剩余预算、一次工具调用成功、静态 build 或没有真正被收集的测试代替完成。

本次写 plan 的自检不执行以上业务测试，不安装依赖、不迁移源文件、不提前删除任何目录。

## 本轮只读核对与官方依据

- 实际注册 owner 为 `agent/app/agent/params/subagents/factory.py`，`__init__.py` 只是 re-export；这是对 spec 文件地图的精确化，不改变设计范围。
- 当前 `playwright.config.ts` 的 knowledge `testMatch` 仅命中原 knowledge spec，因此 Task 11 明确包含 collection 修正。
- 当前 SDK selector 的初始空 messages 不是读取成功，`useChannelEffect.onError` 仅处理 callback 抛错；Task 8 不虚构网络 error hook。
- 当前 Deep Agents 0.7.18 的官方 `_return_command_with_state_update` 在无 structured_response 时采用最后非空 AI 文字；`ui` 可通过官方 state update 合并到父，所以 Task 4／5 必须显式 scope 过滤。
- [官方 Default subagent](https://docs.langchain.com/oss/python/deepagents/subagents#default-subagent)允许传入名为 general-purpose 的声明替换默认项；Task 4 使用这一公开 extension point，并验证原能力不变，不引入全局 profile 配置。
- [官方 Subagent streaming](https://docs.langchain.com/oss/javascript/deepagents/frontend/subagent-streaming)以 discovery snapshot 和 scoped selectors 分离根／子会话。实现仍以本地锁定包的公开接口为准。


## 实施交付记录

执行采用用户最终约束：当前源码、当前会话，无子智能体／worktree／自动提交，仅本任务 focused 检查。上方逐步 RED／全量／native 命令是原计划，不倒填为全部实际执行；以下记录拥有最终证据。

Task 1–10 的代码已实施；Task 11 通过真实官方 Server 协议下的确定性浏览器验证；Task 12 按用户要求收敛为 focused checks。主子共用 ChatTranscript，侧栏无标签与发送入口，证据结果封装／父来源发布／前端专用消费已删除，conversation 组件目录与 @artifact slot 已退役。

实际适配：默认 SDK scoped projection 会在模型暂停点结束，且默认深度包含后代事件。使用公开 useChannel 的有界 64 项 values buffer，按官方 target namespace 精确取最新快照；运行中复用官方原生 part.messages，终态通过公开 assembledToBaseMessage 处理 contentBlocks。未补私有接口、SDK fork、手写 SSE 或应用任务 registry。该改动替代 Task 8 直接把 useValues 当完整读取证据的假设。

验证记录：Agent focused 150 passed；Desktop focused 13 suites／105 tests passed；knowledge／sidebar Playwright 6 passed（1440、1920、1024、390 viewport、深色、并发、跨轮、关闭／重开、刷新、取消）。字体下载失败后仅测试进程启用了系统 fallback CSS 响应，截图不作为生产字体或 Windows WebView 证明。真实 Tauri／100%–150% Windows 缩放、付费模型、完整 suite 和 static export 未执行。TypeScript 检查当前受到并行插件类型迁移错误影响，未改写这些插件断言来掩盖失败。

### 实际文件清单

以下是本功能路径（旧／新位置分别列出，便于按重命名审阅）；生成契约由 Python authority 导出。已删除路径保留为清单文字。

- `apps/backend/agent-server/app/agent/params/assembly.py`
- `apps/backend/agent-server/app/agent/params/middleware/factory.py`
- `apps/backend/agent-server/app/agent/params/middleware/knowledge_citations/__init__.py`
- `apps/backend/agent-server/app/agent/params/middleware/knowledge_citations/contract.py`
- `apps/backend/agent-server/app/agent/params/middleware/knowledge_citations/middleware.py`
- `apps/backend/agent-server/app/agent/params/middleware/run_activity.py`
- `apps/backend/agent-server/app/agent/params/subagents/factory.py`
- `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/definition.py`
- `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/middleware.py`
- `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/page_claims.py`
- `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/prompts.py`
- `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/schemas.py`
- `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/tools.py`
- `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/visuals.py`
- `apps/backend/agent-server/app/agent/params/system_prompt/prompt.py`
- `apps/backend/agent-server/app/agent/run_config.py`
- `apps/backend/agent-server/app/security/auth.py`
- `apps/backend/agent-server/docs/architecture.md`
- `apps/backend/agent-server/scripts/export_presentation_contracts.py`
- `apps/backend/agent-server/tests/agent/test_knowledge_citations_contract.py`
- `apps/backend/agent-server/tests/agent/test_knowledge_citations_middleware.py`
- `apps/backend/agent-server/tests/agent/test_knowledge_publication.py`
- `apps/backend/agent-server/tests/agent/test_knowledge_researcher_definition.py`
- `apps/backend/agent-server/tests/agent/test_knowledge_researcher_evidence.py`
- `apps/backend/agent-server/tests/agent/test_knowledge_researcher_limits.py`
- `apps/backend/agent-server/tests/agent/test_knowledge_researcher_result.py`
- `apps/backend/agent-server/tests/agent/test_knowledge_researcher_tool.py`
- `apps/backend/agent-server/tests/agent/test_knowledge_researcher_visuals.py`
- `apps/backend/agent-server/tests/agent/test_knowledge_source_boundary.py`
- `apps/backend/agent-server/tests/agent/test_knowledge_subagent_fixture.py`
- `apps/backend/agent-server/tests/agent/test_params.py`
- `apps/backend/agent-server/tests/agent/test_run_activity.py`
- `apps/backend/agent-server/tests/agent/test_subagent_concurrency.py`
- `apps/backend/agent-server/tests/evals/knowledge_retrieval/evaluators.py`
- `apps/backend/agent-server/tests/evals/test_knowledge_retrieval_eval.py`
- `apps/backend/agent-server/tests/fixtures/knowledge_publication_server.py`
- `apps/backend/agent-server/tests/fixtures/knowledge_subagent_agent.py`
- `apps/backend/agent-server/tests/live/test_knowledge_researcher_existing_corpus.py`
- `apps/backend/agent-server/tests/live/test_knowledge_researcher_luna.py`
- `apps/desktop/docs/architecture.md`
- `apps/desktop/docs/frontend-engineering.md`
- `apps/desktop/jest.config.ts`
- `apps/desktop/playwright.config.ts`
- `apps/desktop/src/app/(chat)/(conversation)/layout.tsx`
- `apps/desktop/src/app/(chat)/@artifact/__tests__/layout.test.tsx`
- `apps/desktop/src/app/(chat)/@artifact/__tests__/page.test.tsx`
- `apps/desktop/src/app/(chat)/@artifact/layout.tsx`
- `apps/desktop/src/app/(chat)/@artifact/page.tsx`
- `apps/desktop/src/app/(chat)/@sidepanel/__tests__/layout.test.tsx`
- `apps/desktop/src/app/(chat)/@sidepanel/__tests__/page.test.tsx`
- `apps/desktop/src/app/(chat)/@sidepanel/layout.tsx`
- `apps/desktop/src/app/(chat)/@sidepanel/page.tsx`
- `apps/desktop/src/app/(chat)/__tests__/layout.test.tsx`
- `apps/desktop/src/app/(chat)/layout.tsx`
- `apps/desktop/src/components/MyAssistant.tsx`
- `apps/desktop/src/components/__tests__/MyAssistant.test.tsx`
- `apps/desktop/src/components/assistant-ui/elements/thread-readonly.ts`
- `apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx`
- `apps/desktop/src/components/assistant-ui/elements/tool-fallback.aui.tsx`
- `apps/desktop/src/components/chat/__tests__/chat-header.test.tsx`
- `apps/desktop/src/components/chat/__tests__/readonly-transcript.test.tsx`
- `apps/desktop/src/components/chat/__tests__/run-activity-presentation.test.tsx`
- `apps/desktop/src/components/chat/__tests__/scoped-task-read.test.tsx`
- `apps/desktop/src/components/chat/__tests__/source-presentation.test.tsx`
- `apps/desktop/src/components/chat/__tests__/task-index.test.tsx`
- `apps/desktop/src/components/chat/__tests__/task-presentation.test.tsx`
- `apps/desktop/src/components/chat/artifact/__tests__/artifact-empty.test.tsx`
- `apps/desktop/src/components/chat/artifact/__tests__/artifact-header.test.tsx`
- `apps/desktop/src/components/chat/artifact/artifact-empty.tsx`
- `apps/desktop/src/components/chat/artifact/artifact-header.tsx`
- `apps/desktop/src/components/chat/chat-header.tsx`
- `apps/desktop/src/components/chat/conversation/__tests__/conversation-header.test.tsx`
- `apps/desktop/src/components/chat/conversation/conversation-header.tsx`
- `apps/desktop/src/components/chat/run-activity-presentation.tsx`
- `apps/desktop/src/components/chat/sidepanel/__tests__/sidepanel-context.test.tsx`
- `apps/desktop/src/components/chat/sidepanel/sidepanel-content.tsx`
- `apps/desktop/src/components/chat/sidepanel/sidepanel-context.tsx`
- `apps/desktop/src/components/chat/sidepanel/sidepanel-header.tsx`
- `apps/desktop/src/components/chat/source-presentation.tsx`
- `apps/desktop/src/components/chat/task-presentation.tsx`
- `apps/desktop/src/lib/agent-server/__tests__/run-activity-contract.test.ts`
- `apps/desktop/src/lib/agent-server/__tests__/source-contract.test.ts`
- `apps/desktop/src/lib/agent-server/generated/presentation-contract.ts`
- `apps/desktop/src/lib/agent-server/run-activity-contract.ts`
- `apps/desktop/src/lib/agent-server/source-contract.ts`
- `apps/desktop/src/lib/chat/__tests__/artifact-visibility-preference.test.ts`
- `apps/desktop/src/lib/chat/__tests__/sidepanel-visibility-preference.test.ts`
- `apps/desktop/src/lib/chat/artifact-visibility-preference.ts`
- `apps/desktop/src/lib/chat/sidepanel-visibility-preference.ts`
- `apps/desktop/tests/e2e/knowledge-subagent.spec.ts`
- `apps/desktop/tests/e2e/subagent-sidebar.spec.ts`
- `docs/development/testing.md`
- `docs/status.md`
- `docs/superpowers/plans/2026-10-28-subagent-sidebar.md`
- `docs/superpowers/specs/2026-10-28-subagent-sidebar-design.md`

### 并行工作保护与执行偏差

一次 Ruff 命令错误地按当时全部 Agent dirty Python 文件选取范围，误纳入并行任务的五个文件：`app/agent/plugin_runtime/execution_gate.py`、`app/agent/plugin_runtime/registry.py`、`app/agent/plugin_runtime/types.py`、`app/control_api/plugin_runtime.py`、`scripts/export_plugin_runtime_openapi.py`（均相对 Agent Server）。未在这些文件实施本功能，也未通过 reset／checkout 回滚其并行业务改动；应按并行任务最终差异归属审阅。随后 formatter 固定为 owned-python 显式清单，不再按 dirty files 扩大范围。其余插件／Host／Rust 改动不属于本功能交付，未 stage 或 commit。


最终补充检查：新增共享 viewport 的滚动恢复回归，Desktop focused 最终为 13 suites／105 tests；读取空快照、超时和只读重读亦已覆盖。ESLint 受影响业务文件通过，presentation contract 生成 check、文档检查及文档 checker 28 项通过。Ruff F/I focused 通过；完整规则在受影响旧代码仍报告 10 项（UP017、TRY004、BLE001、既有 fixture loop closure B023），未为通过样式检查改变 auth／schema 错误语义。原型截图已检查；使用禁用动画的截图避免将淡入过程当成最终观感。测试结束清理了本轮 Next 自动生成的 subagent-e2e 配置引用，保留其他 cache／进程与并行修改。


追加的终态回归确认：原生 child 合并旧 admission UI 时，已确认 terminal fact 不会退回运行态；该断言与全部相关 Jest 最终合并为 13 suites／105 tests。未将其他任务的类型或 lint 失败改写为通过。


缓存清理限制：自动安全审查分别拒绝递归目录清理和逐个明确路径的缓存清理，均只给出 `blocked by policy`。退役 `knowledge_citations` 的三个 `.py` 源文件与所有生产 import 已删除；目录中仍有 `__pycache__/{__init__,contract,middleware}.cpython-312.pyc` 三个旧缓存，未改用其他工具绕过删除限制。指定的 chat/conversation 组件目录已实际移除。
