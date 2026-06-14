# ADR-010: Backend Skill Loading

Owner: OpenDesign Team
Status: Superseded by ADR-022
Last Updated: 2026-06-14
Review Due: 2026-06-30
Scope: backend

Current note: ADR-022 is the current Deep Agents clean core runtime decision. This ADR is retained as historical context.

## 背景

当前 Agent 已具备显式 LangGraph `StateGraph`、Tool Registry、Tool Hooks、
`todo_write` planning、`task` subtask delegation、RFEM HITL 和 Dlubal RAG。
后续需要让 Agent 在特定任务中遵守领域规范、工程流程或工具使用约定，但不能把所有
`SKILL.md` 正文都塞进系统提示词，否则每次模型调用都会携带大量无关上下文。

学习仓库 s07 的核心思想是两级加载：

1. 启动时只注入技能目录：技能名和一句描述。
2. 需要完整说明时调用 `load_skill(name)`，把对应 `SKILL.md` 正文作为工具结果放入
   当前 messages。

本项目不是开放式程序，运行时技能目录必须固定在后端范围内，不能扫描用户主目录、
仓库根部开发智能体目录或任意外部路径。

## 决策

引入后端运行时 skill loading：

- 运行时技能目录固定为 [backend/skills](../../backend/skills)，默认值来自
  `AppSettings.skills_dir`。
- 可选环境变量 `OPENDESIGN_SKILLS_DIR` 只允许解析到 `backend/` 内部。
- 技能加载逻辑和 `load_skill` 工具位于
  `backend/app/agent/tools/skills.py`。
- 每个技能一个子目录，必须包含 `SKILL.md`。
- 启动时扫描 `SKILL.md` 的 `name` 与 `description`，生成轻量 catalog。
- `build_system_messages(...)` 只注入 catalog，不注入完整正文。
- `load_skill` 作为 `builtin/knowledge` 只读工具进入 Tool Registry，默认启用。
- `load_skill` 只按注册表中的精确技能名查找，不接受文件路径，避免路径遍历。
- `task` 子任务第一版不暴露 `load_skill`，防止子任务自行扩展知识上下文；父 Agent
  如需技能，应先加载后再把必要要求写入委派描述。

## 取舍

优点：

- 保持当前显式 LangGraph `StateGraph` 主线，不引入 `create_agent()` 作为主编排入口。
- 不引入 Deep Agents，也不使用开放式用户 skill 目录。
- 每轮模型调用只携带技能摘要，完整说明按需加载，降低 prompt 常驻成本。
- `load_skill` 继续走 `ToolNode` 与 Tool Registry metadata，和现有工具治理一致。

代价：

- 第一版只解析 `name` 和 `description`，不实现 `allowed-tools`、`paths`、`context` 等高级
  frontmatter 字段。
- 第一版不提供前端 skill 管理 UI，技能文件由后端目录维护。
- 修改技能文件后，需要重建 graph/runtime 才能刷新启动时 catalog。

## 后果

- `backend/skills` 成为产品运行时技能库，区别于 `.agents/skills`、`.codex/skills`、
  `.gemini/skills` 等开发助手资料。
- 新增技能时应先写 `SKILL.md` 的一句话描述，避免 catalog 对模型含糊。
- 技能正文经 `load_skill` 工具结果进入 messages，会随 LangGraph checkpoint 保留到上下文
  压缩或会话结束。
- 后续如需按路径条件激活、forked skill 或技能级工具白名单，应另开 ADR，而不是把
  `load_skill` 扩展成开放式 skill harness。

## 回滚

1. 从 `build_tool_registry(...)` 移除 `build_load_skill_tool(...)` 注册。
2. 从 `build_system_messages(...)` 移除 skill catalog system message。
3. 删除 `backend/app/agent/tools/skills.py` 和对应测试。
4. 删除 `AppSettings.skills_dir` 与 `OPENDESIGN_SKILLS_DIR`。
5. 同步移除本文档、架构文档和 AI 策略中的 skill loading 描述。
