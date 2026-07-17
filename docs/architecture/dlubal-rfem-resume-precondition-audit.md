# Dlubal RFEM 恢复前置条件审计

状态：已审计（2026-07-17）。本文件只记录当前代码与自动化测试能够证明的边界；不是 RFEM 真实 E2E 验证，也不构成通用脚本的工程正确性证明。

## 固定结论

**结论：尚未完整满足 HITL 恢复后的全部前置条件安全要求。**

允许的发布声明：通用破坏性 RFEM 执行受审批门控和进程边界约束。

禁止的发布声明：Provider 会在恢复后独立验证预期 RFEM 模型/对象前置条件。

未来所需证据：单独设计的类型化变更契约 + 真实 RFEM 状态变化/恢复 E2E。

## 当前公开契约与执行链

公开 MCP 工具是 FastMCP 从 `run_rfem_script(code: str)` 的类型标注、`Field` 描述、`output_schema` 和 tool annotations 生成的单一 `code` 字段 schema。它不是对象 CRUD 或带模型/对象 ID 的变更 schema。`tools.py` 将该请求交给 `RfemScriptRunner.execute(code)`；runner 先执行 AST guardrail 和 single-flight gate，再启动一次性私有 worker。worker 为每次调用建立新的 RFEM API connection，读取 orientation 后运行传入脚本，并将受限的成功或错误 payload 返回给父进程。

FastMCP 的 `readOnlyHint`、`destructiveHint` 和 `idempotentHint` 是给客户端的行为提示，不是 Provider 内部安全强制机制。因此，当前 `readOnlyHint=False`、`destructiveHint=True`、`idempotentHint=False` 如实表达了该工具可改变外部系统、可能破坏数据且不能安全地盲目重复调用。

## 对设计文档第 16.3 节的逐项映射

| 16.3 要求 | 当前结论 | 精确证据与边界 |
| --- | --- | --- |
| 使用明确软件模型或对象 ID，避免隐式当前选择 | not proven | 公共 schema 只有任意 `code: str`；没有模型 ID 或对象 ID 字段。调用方可在脚本中自行查询或指定对象，但 Provider 不会解析或验证。 |
| 写入时确认目标仍存在 | not proven | `RfemScriptRunner` 和 worker 不知道脚本的目标；仅执行 AST 检查、worker 启动与协议解码。 |
| 验证必要前置条件 | not proven | worker 只验证 AST、连接与 orientation；没有任务特定的目标/模型/对象前置条件 schema 或执行器。 |
| 前置条件变化时安全失败 | not proven | 可在脚本里自行实现检查并 `raise`，但 Provider 不知道哪些条件必须检查，不能独立保证在变化时中止。 |
| 返回是否部分执行 | partially proven | 成功 payload 仅为 `status="completed"`，错误为受限 error；超时会终止 worker，连接或错误可能发生在外部 RFEM 已改变之后，当前没有完整的未执行/已完成/部分执行/未知分类。工具描述已要求先查询状态再重试。 |
| 不因审批等待期间状态变化而修改错误对象 | not proven | Agent Server 的 HITL 审批可阻止批准前的工具调用，但 Resume 后通常直接继续同一 tool call；该通用脚本工具不重查目标，也没有可比较的预期身份。 |
| 审批前查询、执行后只读验证 | partially proven | 这是 Agent 行为要求，不是 Provider 强制契约。`health_check` 是诊断，`inspect_rfem_api` 只反射已安装 API，不查询工程模型的业务状态；调用方必须自行编写读取/验证脚本。 |
| 执行边界的进程与并发保护 | proven | `script_runner.py` 的 AST guardrail、`ExecutionGate`、120 秒 deadline、worker terminate/kill/reap、受限 stdout/stderr 与错误协议；`worker.py` 的每调用 fresh connection 与 orientation fail-closed。它们不等于目标前置条件验证。 |

## 已证实的安全属性

- 输入先经过 AST guardrail；拒绝时不会启动 worker（`tests/test_script_runner.py::test_validator_rejection_does_not_start_worker`）。
- 全局执行为 single-flight；忙时拒绝而不排队（`tests/test_script_runner.py::test_gate_rejects_second_execution_without_queueing`）。
- 父进程有 deadline，并在 timeout 路径尝试终止、kill 和 reap worker（`script_runner.py::ProductionWorkerLauncher`；相应 timeout 测试）。
- worker 是 provider 私有的一次性进程，不是额外 MCP tool；每次 worker 中的 `RfemSession.connection()` 创建并关闭 fresh connection（`tests/test_session.py::test_session_opens_and_closes_a_fresh_connection_per_call`）。
- orientation 读取失败时，用户脚本不会执行（`tests/test_worker.py::test_orientation_failure_prevents_user_code`）。
- Public FastMCP description 明确要求调用方查询状态、在脚本内验证明确目标/前置条件、在 timeout/断连/错误后先查询再决定是否重试，并在成功后查询后置状态（`tests/test_app.py::test_run_rfem_script_description_matches_official_guidance`）。

## 不应作出的推断

- 单元测试使用 fake runner、fake session 或子进程 fixture；它们不能证明真实 RFEM 模型在恢复前后保持预期状态。
- `status="completed"` 仅说明 worker 返回了成功协议，不能证明脚本实现的工程后置条件满足。
- timeout、connection loss、worker protocol failure 和 user script error 都不能推断外部模型未被修改；外部状态必须重新查询。
- 当前没有可用的 rollback、事务、calculation cancellation、稳定 operation ID 或自动重试契约。

## 后续工作的前置条件

若要达到第 16.3 节完整要求，必须另行设计每类变更的类型化 MCP 输入 schema：明确模型/对象身份、期望版本或状态、可检查的前置条件、幂等/操作 ID、后置状态以及未执行/已完成/部分执行/未知的结果分类。随后必须在授权的真实 RFEM 环境中，覆盖审批等待、外部状态改变、Resume、写入和后置查询的 E2E 证据。该工作不在当前通用 `run_rfem_script` 工具的范围内。
