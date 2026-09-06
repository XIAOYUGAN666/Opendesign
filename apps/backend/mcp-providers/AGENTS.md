# MCP Provider 作用域说明

适用于 apps/backend/mcp-providers/**。

- 每个 Provider 必须是独立 package，拥有 pyproject.toml、uv.lock、.venv、configuration 与 test；不得直接 import Agent Server、其他 Provider 或未来 business API。
- Provider 只适配真实工程软件 API，拥有 typed tool、Pydantic input/output、docstring、tag、risk annotation、session 与真实软件 error；不得维护重复 manifest/schema 或 Agent static tool list。
- 不得在 Provider 实现 Agent orchestration、model call、approval/HITL、checkpoint/thread/run、OpenDesign 业务数据、用户 authentication 或 Desktop process state。
- 当前 Desktop/Tauri 不管理 Provider process、port、control token 或 MCP config；Provider 只提供标准 MCP endpoint 与自身工具能力，不得反向管理 lifecycle 或新增私有管理 route。
- Agent Server 通过标准 MCP 在 runtime discovery/call 可见 tool。Provider 不得读取 LangGraph state，也不得把 Tauri 私有 command、cwd、env、PID 或 log 暴露为 tool contract。
- 保留 error 所属层：validation、connection、软件 API、worker、cleanup error 由 Provider 处理；不得压为通用 OpenDesign error，也不得泄露 credential、script body 或敏感 path。
- 修改 Provider 时在对应 package 运行全部 test。RFEM 命令：uv run --extra test python -m pytest -q（工作目录 apps/backend/mcp-providers/dlubal-rfem）。跨层 lifecycle/MCP discovery 变更还须在所属 Desktop 或 Agent Server project 验证。
- 文档必须区分已实现事实与目标。当前只有 dlubal-rfem；AST/input check 与 worker 是 guardrail，不是 OS sandbox；自动化 test 没有真实 RFEM E2E。
- 产品品牌可用于用户可见的 Provider 描述；environment variable、route、internal sentinel 和其他运行接口使用官方 contract 或职责名称，不添加产品前缀。
