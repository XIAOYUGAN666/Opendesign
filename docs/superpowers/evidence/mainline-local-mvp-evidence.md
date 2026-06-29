# LangChain OSS 主线本地 MVP 证据

日期：2026-06-28；补充验证：2026-06-29
分支：005-desktop-agent-product
基线提交：2c59eb50

## 本轮本地验证

| 区域 | 命令 | 结果 |
| --- | --- | --- |
| Agent Server eval | `cd D:\AI\Opendesign\apps\agent-server; uv run pytest tests/evals/test_agent_canaries.py -q` | 1 passed |
| Agent Server params package | `cd D:\AI\Opendesign\apps\agent-server; uv run pytest tests/agent/test_params.py tests/agent/test_agent_canary.py tests/agent/test_mcp.py tests/agent/test_mcp_missing_interrupt_contract.py tests/agent/test_models.py tests/agent/test_permissions.py tests/agent/test_schemas.py tests/agent/test_tools.py tests/agent/test_legacy_backend_removed.py -q` | 29 passed; verifies `app/agent/params/` is the `create_deep_agent` parameter adapter package, its root only contains `__init__.py` / `assembly.py` / `coverage.py` plus the 18 official parameter directories, and old parameter modules are removed |
| Agent Server full | `cd D:\AI\Opendesign\apps\agent-server; uv run python -m pytest -q` | 46 passed |
| Agent Server missing MCP interrupt | `cd D:\AI\Opendesign\apps\agent-server; uv run python -m pytest tests/agent/test_mcp_missing_interrupt_contract.py tests/agent/test_params.py -q` | 6 passed; middleware interrupts before agent execution when `context.enabled_mcp_servers` requests a server absent from official MCP config |
| Tool contracts | 无当前命令 | `packages/tool-contracts` 已删除；当前工具 schema、工具发现和调用协议来自 FastMCP / MCP / LangChain MCP adapter |
| Desktop renderer | `cd D:\AI\Opendesign\apps\desktop-host; npm test -- --run; npm run build` | 21 files / 37 tests passed; build passed with Vite chunk-size warning |
| Desktop Streamdown renderer | `cd D:\AI\Opendesign\apps\desktop-host; npm test -- --run src/components/assistant-ui/streamdown-text.test.tsx` | 1 file / 2 tests passed; verifies code/math/Mermaid/CJK plugins and safe defaults are passed to `StreamdownTextPrimitive` |
| Desktop ToolFallback states | `cd D:\AI\Opendesign\apps\desktop-host; npm test -- --run src/components/assistant-ui/tool-fallback.test.tsx` | 1 file / 4 tests passed; verifies running, complete, incomplete error, and requires-action approval/resume UI |
| Desktop interrupt resume panel | `cd D:\AI\Opendesign\apps\desktop-host; npm test -- --run src/assistant/interrupts/LangChainInterruptPanel.test.tsx` | 1 file / 1 test passed; verifies `Command({ resume })` submission through `useLangChainSubmit` |
| Desktop Host Rust | `cd D:\AI\Opendesign\apps\desktop-host\src-tauri; cargo test` | full cargo test passed |
| RFEM MCP package | `cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem; uv run --extra test python -m pytest -q` | 58 passed；真实 RFEM E2E 仍需本机 RFEM 环境 |
| RFEM MCP local readiness | `fastmcp.Client(mcp)` against package app with `OPENDESIGN_ENV_FILE=apps/agent-server/.env` | 18 tools enumerated; `dlubal_rfem_health_check` reported `rfemProcessRunning=false` / `rfemApiConnected=false`; `dlubal_rfem_start_rfem` blocked because `RFEM6.exe` was not found |
| LangGraph dev startup | `cd D:\AI\Opendesign\apps\agent-server; uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024` | `/docs` returned 200; assistants search exposed `graph_id=agent` |
| LangGraph context-first canary | SDK `threads.create` + `runs.stream` against `http://127.0.0.1:2024`, assistant graph `agent` | 18 stream events; `state_keys` included `structured_response`; no stream errors |
| LangGraph todo canary | SDK `threads.create` + `runs.stream` against `http://127.0.0.1:2024`, assistant graph `agent` | 12 stream events; `write_todos` tool call observed; `state_keys` included `todos` |
| Core loop smoke | `cd D:\AI\Opendesign; powershell -NoProfile -ExecutionPolicy Bypass -File scripts\smoke-core-loop.ps1` | agent gate 30 passed、desktop frontend 7 passed、Tauri MCP gate 8 passed；不再运行已删除的 tool-contracts tests |
| Mainline local smoke | `cd D:\AI\Opendesign; powershell -NoProfile -ExecutionPolicy Bypass -File scripts\smoke-mainline-local.ps1` | passed；Agent Server 48 passed、desktop 21 files / 37 tests passed、build passed with Vite chunk-size warning、cargo test/check passed、legacy scan passed |
| Smoke parser | PowerShell parser on `scripts\smoke-mainline-local.ps1` | no parse errors |
| Current-state grep | legacy-token scan over current source paths | smoke excludes generated `.langgraph_api`, `.venv`, `.run`, `.uv-cache` and `*.egg-info`; current source scan passed |
| Lockfile dependency check | `node` package dependency inspection + `npm ls assistant-stream --all` | app direct dependencies do not include `assistant-stream`, `@assistant-ui/react-langgraph`, or `@assistant-ui/react-markdown`; `assistant-stream` appears only through official assistant-ui packages |
| Graphify | `graphify update .` | graph rebuilt |

## Agent Server

命令：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest -q
uv run langgraph dev --no-browser
```

结果：

- pytest：46 passed。
- Agent Server API URL：`http://127.0.0.1:2024`。
- Docs URL：`http://127.0.0.1:2024/docs`。
- Studio URL：`https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2024`。
- Real run blocker 修复：`make_agent` 不再在 ASGI runtime 中调用 `Path.cwd()`；model middleware 使用 LangGraph `get_config()` 写入 trace metadata。

## Desktop Renderer

命令：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
```

结果：

- Vitest：21 files / 37 tests passed。
- Build：passed；Vite emitted chunk-size warning only。

## Desktop Host Rust

命令：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
```

结果：

- Cargo tests：passed。
- `cargo check`：passed。

## RFEM MCP Package

命令：

```powershell
cd D:\AI\Opendesign\apps\mcp-servers\dlubal-rfem
uv run --extra test python -m pytest -q
```

结果：

- pytest：58 passed。
- Local RFEM readiness：MCP app enumerated 18 tools, but true RFEM E2E is blocked on this machine because no RFEM/Dlubal process is running and `RFEM6.exe` was not found. See `docs/superpowers/evidence/dlubal-rfem-mcp-e2e-local-attempt-2026-06-28.md`.

## Canary Runs

| Canary | thread_id | assistant_id | context.model | LangSmith root run id / trace URL | 结果 |
| --- | --- | --- | --- | --- | --- |
| model selector default OpenAI | 019f0bae-7b3c-7f91-b06f-f0631ee11003 | agent | openai:gpt-5.4-mini-2026-03-17 | https://smith.langchain.com/o/0b9ff7bf-49a4-4765-bab5-56358e76b7e9/projects/p/af65adea-0f3d-491e-8157-5459f477bf40/r/019f0bae-7b3e-77c3-8b48-753cee048203?trace_id=019f0bae-7b3e-77c3-8b48-753cee048203&start_time=2026-06-28T00:43:34.133098 | Agent Server runtime model selection and trace metadata verified |
| todo list write_todos | 019f0bb2-273c-7341-80c8-c095516ab7fe | agent | openai:gpt-5.4-mini-2026-03-17 | https://smith.langchain.com/o/0b9ff7bf-49a4-4765-bab5-56358e76b7e9/projects/p/af65adea-0f3d-491e-8157-5459f477bf40/r/019f0bb2-273e-7ba0-8621-468bda0c0bb9?trace_id=019f0bb2-273e-7ba0-8621-468bda0c0bb9&start_time=2026-06-28T00:47:34.954297 | real SDK run passed; `write_todos` observed; `todos` state has 3 items |
| Streamdown code/math/Mermaid/CJK | 019f0bf6-436b-72c0-91db-5e220644dcfe | fe096781-5601-53d2-b2f6-0d3403f7e9ca | openai:gpt-5.4-mini-2026-03-17 | https://smith.langchain.com/o/0b9ff7bf-49a4-4765-bab5-56358e76b7e9/projects/p/af65adea-0f3d-491e-8157-5459f477bf40/r/019f0bf6-436e-7bb2-a5ea-2ee038e0b161?trace_id=019f0bf6-436e-7bb2-a5ea-2ee038e0b161&start_time=2026-06-28T02:01:57.307257 | real SDK run passed; `structured_response.known_facts` contained TypeScript code fence, LaTeX display math, Mermaid fence, and CJK text; frontend plugin test passed |
| reasoning output supported model | 019f0bef-20f4-7220-96b9-c584558ef24d | fe096781-5601-53d2-b2f6-0d3403f7e9ca | openai:gpt-5.4-mini-2026-03-17 / low | https://smith.langchain.com/o/0b9ff7bf-49a4-4765-bab5-56358e76b7e9/projects/p/af65adea-0f3d-491e-8157-5459f477bf40/r/019f0bef-20f7-7190-a71e-537ab2ef065c?trace_id=019f0bef-20f7-7190-a71e-537ab2ef065c&start_time=2026-06-28T01:54:11.202240 | real SDK run passed; 12 stream events; root and ChatOpenAI child runs recorded `reasoning_effort=low` |
| tool running/complete/error/requires-action | 019f0bb2-273c-7341-80c8-c095516ab7fe | fe096781-5601-53d2-b2f6-0d3403f7e9ca | openai:gpt-5.4-mini-2026-03-17 | https://smith.langchain.com/o/0b9ff7bf-49a4-4765-bab5-56358e76b7e9/projects/p/af65adea-0f3d-491e-8157-5459f477bf40/r/019f0bb2-273e-7ba0-8621-468bda0c0bb9?trace_id=019f0bb2-273e-7ba0-8621-468bda0c0bb9&start_time=2026-06-28T00:47:34.954297 | real SDK run observed `write_todos` tool completion; frontend ToolFallback test covers running, complete result, incomplete error, and requires-action approval/resume states |
| LangGraph interrupt resume | 019f0bfe-8dec-7822-8ed5-b237b8c6ff7b | fe096781-5601-53d2-b2f6-0d3403f7e9ca | openai:gpt-5.4-mini-2026-03-17 | interrupt: https://smith.langchain.com/o/0b9ff7bf-49a4-4765-bab5-56358e76b7e9/projects/p/af65adea-0f3d-491e-8157-5459f477bf40/r/019f0bfe-8df0-7680-b09f-73dfd6b2eb63?trace_id=019f0bfe-8df0-7680-b09f-73dfd6b2eb63&start_time=2026-06-28T02:11:01.569556; resume: https://smith.langchain.com/o/0b9ff7bf-49a4-4765-bab5-56358e76b7e9/projects/p/af65adea-0f3d-491e-8157-5459f477bf40/r/019f0bfe-9fba-7640-b316-fbd519eb8c5c?trace_id=019f0bfe-9fba-7640-b316-fbd519eb8c5c&start_time=2026-06-28T02:11:05.380122 | real SDK run interrupted on `dlubal_rfem_update_canary`; resume command `{decisions:[{type:"approve"}]}` completed; tool result `updated 42 to approved-by-hitl` observed |
| Deep Agents HITL interrupt_on | 019f0bfe-8dec-7822-8ed5-b237b8c6ff7b | fe096781-5601-53d2-b2f6-0d3403f7e9ca | openai:gpt-5.4-mini-2026-03-17 + temporary official MCP config | https://smith.langchain.com/o/0b9ff7bf-49a4-4765-bab5-56358e76b7e9/projects/p/af65adea-0f3d-491e-8157-5459f477bf40/r/019f0bfe-8df0-7680-b09f-73dfd6b2eb63?trace_id=019f0bfe-8df0-7680-b09f-73dfd6b2eb63&start_time=2026-06-28T02:11:01.569556 | `create_interrupt_on` applied to MCP tool prefix `dlubal_rfem_update_`; interrupt value contained action request args and review config `allowed_decisions=["approve","edit","reject"]` |
| missing MCP server config interrupt | 019f0c13-3697-7531-9214-923dafb8b9b7 | fe096781-5601-53d2-b2f6-0d3403f7e9ca | openai:gpt-5.4-mini-2026-03-17 / `enabled_mcp_servers=["dlubal-rfem"]` with empty official MCP config | https://smith.langchain.com/o/0b9ff7bf-49a4-4765-bab5-56358e76b7e9/projects/p/af65adea-0f3d-491e-8157-5459f477bf40/r/019f0c13-369b-7372-b6f3-1a45225608ce?trace_id=019f0c13-369b-7372-b6f3-1a45225608ce&start_time=2026-06-28T02:33:35.369151 | real SDK run reached `MissingMcpServerConfigMiddleware.before_agent`; thread state contained interrupt value `{type:"missing_mcp_server_config", server:"dlubal-rfem", required_action:"install_start_or_authorize_mcp_server"}` and resume payload template `http://127.0.0.1:<port>/mcp` |
| context-first artifact eval | 019f0bae-7b3c-7f91-b06f-f0631ee11003 | agent | openai:gpt-5.4-mini-2026-03-17 | https://smith.langchain.com/o/0b9ff7bf-49a4-4765-bab5-56358e76b7e9/projects/p/af65adea-0f3d-491e-8157-5459f477bf40/r/019f0bae-7b3e-77c3-8b48-753cee048203?trace_id=019f0bae-7b3e-77c3-8b48-753cee048203&start_time=2026-06-28T00:43:34.133098 | real SDK run passed; 18 stream events; `structured_response` present |

## 旧主线硬删除记录

| 区域 | 状态 | 证据 |
| --- | --- | --- |
| 后端旧 graph/routing/model/control-plane | 已删除 | `test_legacy_backend_removed.py` |
| 前端旧 adapter、approval 和 manager surface | 已删除 | `legacyFrontendRemoved.test.ts` |
| 桌面壳旧本地 agent 控制面 | 已删除 | `legacy_desktop_surface_removed_tests.rs` |
| Tool contracts 旧 schema/examples | 已删除 | `packages/tool-contracts` 已从当前代码树删除；当前态 docs 不再把它列为事实入口 |
| 当前态 docs/smoke 旧主线引用 | 已清理 | grep gate |

## 验收清单

- `apps/agent-server/langgraph.json` 使用 `./app/agent/agent.py:make_agent`。
- Frontend 使用 `@assistant-ui/react-langchain`。
- Frontend 从 LangChain state 渲染 `todos`。
- Model Selector 只暴露 backend allowlist models。
- Agent Server 只消费 official MCP config。
- Desktop Host 只管理本地 MCP process lifecycle，不向 Agent Server 暴露旧控制面。
- LangSmith trace metadata 已通过 context-first canary 记录 `thread_id`、`assistant_id` 和 `context.model`；HITL resume 和 missing MCP config interrupt 已完成真实 SDK canary；RFEM 手动 canary 受本机缺少 RFEM6.exe 阻塞，需安装/配置 RFEM 后按模板补齐。

## 文档更新记录

| 文档 | 是否更新 | 摘要或无需更新原因 |
| --- | --- | --- |
| `docs/architecture/windows-desktop-agent-core-loop.md` | 是 | 收口到 LangChain OSS mainline 和 MCP lifecycle 边界。 |
| `docs/architecture/desktop-host-tauri-architecture.md` | 是 | 改为本地 MCP server lifecycle 控制面。 |
| `docs/current-architecture.md` | 是 | 重写为四层新主线摘要。 |
| `docs/DEVELOPMENT_TESTING.md` | 是 | 替换手动联调和 smoke 步骤。 |
| `docs/CHANGELOG.md` | 是 | 记录 contracts/docs/smoke cleanup。 |
| `docs/DOCS_UPDATE_PLAYBOOK.md` | 是 | 更新事实入口和推荐验证命令。 |
| `apps/mcp-servers/dlubal-rfem/README.md` | 是 | 描述 FastMCP server、Desktop Host lifecycle 和 official MCP config 边界。 |
| `packages/tool-contracts` schema/examples | 是 | 当前已删除；MCP schema/tool list/call contract 改由 FastMCP / MCP / LangChain MCP adapter 负责。 |
| 其他当前态文档 | 是 | 总览、架构索引、Agent Server、frontend 和 contract 文档已同步。 |
