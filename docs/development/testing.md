# 测试

最后核实：2026-08-28

在拥有依赖的 deployable unit 内运行测试。下表是当前规范的本地验证集合；mocked Provider test 不等同于真实 RFEM end-to-end run。

| 单元 | 工作目录 | 预期范围 | 命令 |
| --- | --- | --- | --- |
| Agent Server | apps/backend/agent-server | Graph export、Runtime Context、middleware、HITL、MCP adapter 与失败路径 | uv run python -m pytest -q |
| RFEM Provider | apps/backend/mcp-providers/dlubal-rfem | FastMCP contract、validation、lifecycle 与 RFEM adapter | uv run --extra test python -m pytest -q |
| Desktop frontend | apps/desktop | TypeScript check、Vitest behavior 与 production Vite build | npm run typecheck；npm test；npm run build |
| Tauri host | apps/desktop/src-tauri | Rust compile 与本地 control-plane test | cargo check；cargo test |

~~~powershell
cd apps/backend/agent-server
uv run python -m pytest -q
~~~

~~~powershell
cd apps/backend/mcp-providers/dlubal-rfem
uv run --extra test python -m pytest -q
~~~

~~~powershell
cd apps/desktop
npm run typecheck
npm test
npm run build
~~~

~~~powershell
cd apps/desktop/src-tauri
cargo check
cargo test
~~~

## 验证快照

下列结果来自 2026-08-28 仓库审计，不是追加式实现日志。主张当前健康状态前，须针对当前代码重跑上述矩阵。

| 单元与命令 | 快照结果 |
| --- | --- |
| Agent Server pytest | 230 passed, 4 skipped |
| RFEM Provider pytest | 129 passed |
| Desktop typecheck | Passed |
| Desktop tests | 25 files, 64 tests passed |
| Desktop build | Passed；Vite 报告 large-chunk warning |
| Tauri check | Passed |
| Tauri tests | 未完全通过：mcp_command_tests 以 0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND 退出 |

Tauri 结果是审计机器上尚未解决的 test-binary startup failure。它不能证明完整 Rust suite 通过，本文档也不推测根因。
