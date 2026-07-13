# RFEM MCP 执行与控制面加固设计

Owner: OpenDesign Team
Status: Approved / 已批准设计
Implementation: 未实现
Date: 2026-07-13
Scope: `apps/mcp-providers/dlubal-rfem`、`apps/desktop-host/src-tauri`、相关架构与验证文档
Related: `2026-07-07-rfem-mcp-official-tooling-alignment-design.md`、`2026-07-07-runtime-mcp-config-registry-design.md`

## 摘要

当前 `dlubal-rfem` 已经完成 Dlubal 官方最小工具面对齐，并符合 OpenDesign Windows 桌面主线：Tauri 管理本地 MCP provider 生命周期，Agent Server 只消费官方 MCP 配置和协议，RFEM provider 通过 FastMCP 暴露 `health_check`、`inspect_rfem_api`、`run_rfem_script`。

本设计不重新发明 RFEM connector、工具 schema、Agent workflow 或 MCP 协议。它保留 Dlubal 官方包中已经验证有价值的工具契约、每调用新建连接、串行访问、orientation helpers 和 protobuf descriptor introspection；同时修复官方包和当前本地实现共有的执行风险：同进程 `exec()`、不可终止的 daemon thread、进程级 `sys.stdout` 替换、无界输出、错误字符串和静默 Z-down 默认。

核心变化是把 RFEM 用户脚本放入 provider 私有、短生命周期、可终止的 worker 进程。Tauri 仍只把 MCP provider 作为生命周期单元管理，但为 provider 进程树增加 Windows 清理保证，并为 FastMCP visibility custom route 提供每次启动生成的本地控制凭据。Agent Server、官方 MCP config、FastMCP tool schema、annotations-driven HITL 和 `/mcp` 数据面保持不变。

本 spec 只描述已批准设计。实现、测试和真实 RFEM E2E 尚未完成，当前架构文档不得提前把这些能力描述为已落地。

## 审查基线与当前事实

设计基于以下当前实现：

- `dlubal_rfem_mcp/tools.py` 在 provider 进程中执行 `exec()`，用 daemon thread 等待固定 120 秒，并替换进程全局 `sys.stdout`。
- timeout 只停止等待，不终止执行线程；函数返回后会关闭连接并释放会话锁。
- `dlubal_rfem_mcp/sandbox.py` 是 AST denylist 和内置对象白名单。它允许 `getattr`、`setattr`、`type`、`object`，不能作为安全隔离边界。
- `dlubal_rfem_mcp/server.py` 的 runtime lazy cache 没有并发初始化保护。
- visibility POST 使用 Python truthiness 解析 `enabled`，字符串 `"false"` 会被解释为 `True`；GET/POST 都没有本地控制凭据。
- 工具失败主要作为普通字符串返回，因此 MCP client 可能看到 `is_error=false`；runtime traceback 可能直接返回调用方。
- `health_check` 当前不能精确区分未配置、RFEM 未安装、进程未运行、API 断连和执行繁忙。
- introspection 已经基本吸收官方实现，但仍使用 deprecated protobuf `FieldDescriptor.label`，首次失败会缓存到进程重启。
- 当前依赖锁定 FastMCP 3.4.2；FastMCP 3.4.3 包含 localhost Streamable HTTP Host/Origin 防护修复。
- 审查时 provider 测试基线为 `70 passed, 100 warnings`；100 条 warning 来自 protobuf deprecated accessor。该结果不是本设计实现完成的证据。

对照源码为 Dlubal MCP 1.0.6，审查时本地副本位于：

```text
D:\AI\Dlubal\dlubal_mcp-1.0.6\dlubal_mcp-1.0.6\dlubal_mcp
```

重点对照模块：

- `dlubal_mcp/rfem/tools.py`
- `dlubal_mcp/rfem/session.py`
- `dlubal_mcp/rfem/introspection/`
- `dlubal_mcp/core/sandbox.py`
- `dlubal_mcp/core/server.py`
- `dlubal_mcp/core/logging_config.py`
- `dlubal_mcp/core/auth.py`
- `dlubal_mcp/core/rate_limit.py`

当前架构事实源仍是 `docs/architecture/windows-desktop-agent-core-loop.md` 和当前代码；本 spec 与 Dlubal 1.0.6 源码都是设计输入，不能覆盖当前事实源。

## 官方依据

FastMCP 设计采用官方扩展点：

- Tool schema、structured output 和 `ToolError`：<https://gofastmcp.com/servers/tools>
- `mask_error_details`、`strict_input_validation` 和 server version：<https://gofastmcp.com/servers/server>
- `on_call_tool` 审计 middleware：<https://gofastmcp.com/servers/middleware>
- server-level component visibility：<https://gofastmcp.com/servers/visibility>
- in-memory client 测试：<https://gofastmcp.com/servers/testing>
- FastMCP changelog：<https://gofastmcp.com/changelog>

本设计不建立 FastMCP 之外的公开工具注册、schema、错误协议或 visibility 系统。

## Dlubal 官方对齐矩阵

| 能力 | Dlubal MCP 1.0.6 | 本设计 | 决策 |
| --- | --- | --- | --- |
| RFEM 工具面 | `health_check`、`inspect_rfem_api`、`run_rfem_script` | 保持同一最小工具面 | 原样保留 |
| 脚本输入 | `code: str` | 保持 `code: str`，只补官方 FastMCP 参数描述 | 原样保留 |
| introspection 输入 | `query: str` | 保持 `query: str` | 原样保留 |
| 注入对象 | `app`、`rfem`、`common`、`math` | 保持 | 原样保留 |
| RFEM 连接 | 每次调用创建新的 `Application` | worker 每次调用创建新的 `Application` | 原样保留 |
| RFEM 并发 | 产品级串行锁 | provider 父进程单一执行门禁 | 保留串行不变量 |
| 连接重试 | 用户代码开始前最多 3 次、间隔 0.5 秒 | 保持相同默认值；用户代码开始后绝不重试 | 选择性吸收并收紧 |
| cleanup | best-effort close，关闭错误记 warning | 保留本地更安全的先 close、后释放门禁；关闭错误不覆盖成功结果 | 选择性吸收 |
| orientation helpers | `z_up`、`gravity_sign`、`z()`、`refresh_orientation()` | 保持 helper；无法读取方向时 fail closed | 保留接口，有意修正默认值 |
| API introspection | protobuf descriptor、Application reflection、limited rendering | 保持并补版本化 cache、确定性排序和字符预算 | 吸收并加固 |
| 脚本执行 | provider 进程内 `exec()` | provider 私有短生命周期 worker | 有意偏离 |
| timeout | daemon thread `join(120)`，不能终止 | terminate、wait/reap；确认退出后才释放门禁 | 有意偏离 |
| stdout | 修改 provider 全局 `sys.stdout` | 只在 worker 内捕获，父进程 stdout 不变 | 有意偏离 |
| 错误 | 普通成功字符串和完整 traceback | FastMCP `ToolError`、masked internal errors、structured success | 使用 FastMCP 官方语义 |
| 多产品 registry | RFEM/RSTAB/RSECTION 聚合 | RFEM 独立 provider | 不引入 |
| HTTP auth/rate limit | 自定义 Bearer/query key 和 token bucket | 只保护 OpenDesign 私有 visibility route；不复制官方实现 | 不引入 |
| legacy SSE/private route | 使用 FastMCP 私有字段 | 继续使用 FastMCP public custom route | 不引入 |
| FastMCP 2.x pins | 为 RFEM 内置 Python 环境设置 | OpenDesign 独立 Python 3.12.10/uv 环境使用 FastMCP 3 | 不引入 |

## 目标

1. 让 RFEM 脚本 timeout 和取消具备真实终止语义，不留下后台线程或 worker。
2. 让脚本输出、stderr、worker 数量和 IPC 响应有明确上限。
3. 把 AST sandbox 正确定位为前置 validator，不再宣称它构成安全边界。
4. 通过一个深模块集中执行门禁、worker 生命周期、RFEM 连接、orientation、deadline、结果和 cleanup。
5. 使用 FastMCP 官方错误、structured content、middleware、visibility 和 server 配置能力。
6. 保护 Desktop/Tauri 到 visibility custom route 的本地控制面，同时不改变 Agent Server 的 MCP 数据面。
7. 让 health 精确区分配置、安装、RFEM 进程、API 连接、执行繁忙和可见工具。
8. 保留 Dlubal 官方工具命名、注入对象、每调用新建连接和 introspection 行为。
9. 用测试锁定 timeout 后无 zombie、stdout 不污染、控制 token 不泄露和 MCP error 语义。
10. 保持真实 RFEM E2E 为独立、有明确证据的人工验收，不用 mock 测试替代。

## 非目标

本设计不实现：

- 能抵御任意恶意代码的完整 Windows sandbox。
- 用户代码的通用文件系统、注册表或网络隔离。
- 远程 MCP endpoint、OAuth 或 `/mcp` 数据面认证。
- per-session visibility 或第二套 Agent Server 工具过滤。
- 用户自管理任意 MCP server。
- RSTAB/RSECTION 多产品合包。
- RFEM 对象 CRUD tools、静态 Pydantic object schema tools 或私有 manifest。
- 自定义 Agent workflow、connector registry、domain selector 或业务 router。
- provider 自动启动 RFEM 6。
- 长生命周期 RFEM worker 或跨调用 `Application` 复用。
- worker PID、IPC、控制 token 或进程状态进入 MCP schema、UI snapshot 或 `.mcp.json`。
- 仅为发布 wheel 而增加 packaging/CLI 框架；当前继续使用 `python -m dlubal_rfem_mcp`。

## 实施里程碑

### P0：发布门禁

- provider-owned、短生命周期、可终止 worker。
- timeout 后 terminate、wait/reap 和 fail-closed 语义。
- bounded stdout/stderr 和单 worker 不变量。
- Tauri visibility control token 与严格请求模型。
- Tauri Windows provider 进程树清理。
- FastMCP 最低版本提升到 3.4.3。
- sandbox escape、timeout、zombie、stdout、visibility 和 lazy-init race 回归测试。

在 P0 未通过前，不得把 RFEM 脚本执行描述为隔离、可取消或安全。

### P1：正确性与可观测性

- FastMCP `ToolError` 和 `mask_error_details=True`。
- success structured content 与兼容文本 content。
- health 精确状态。
- orientation fail closed。
- cleanup warning 不覆盖成功结果。
- lazy runtime 初始化锁。
- FastMCP audit middleware。
- 只在用户代码开始前做连接重试。

### P2：契约与维护性

- `Annotated`/`Field` 参数说明和明确 annotations。
- introspection deprecation、cache、排序和字符预算修复。
- FastMCP provider version metadata。
- RFEM 安装目录自然版本排序。
- 删除没有生产 caller 的 provider RFEM launch/start 代码。
- 修正工具说明中 `run first` 与 `inspect first` 的冲突。
- 同步 README、架构、测试和完成度文档。

## 方案比较

### 方案 A：每调用短生命周期 worker

每次 `run_rfem_script` 启动一个 provider 私有 Python worker。worker 创建 RFEM 连接、执行一段脚本、返回一个结果并退出。

优点：

- worker 可以强制终止并回收。
- 用户代码不能破坏 provider 主进程的 Python globals、线程或 stdout。
- 每次调用状态干净，与 Dlubal 官方 per-call fresh connection 一致。
- 失败和 timeout 后恢复路径简单。

代价：

- 每次调用产生一次 Python 进程启动和 Dlubal import 开销。
- 需要一个很小的私有 IPC envelope。

本设计选择方案 A。

### 方案 B：常驻单 worker

常驻 worker 可以减少进程启动开销，但会带来跨调用状态污染、worker restart、连接复用、心跳和额外进程监督。当前没有性能证据证明这些复杂度必要，因此拒绝。

### 方案 C：继续使用线程并加强 AST

线程不能被 Python 安全强制终止，AST denylist 也不能成为真实隔离边界。该方案无法满足 P0，因此拒绝。

## 架构边界

### Desktop/Tauri

Desktop/Tauri 继续负责：

- provider install/start/stop/readiness/port/process。
- provider stdout/stderr/lifecycle log。
- provider 外层 Windows 进程树清理。
- 每次 provider 启动的 visibility control token。
- 调用 visibility custom route 时添加控制 header。

Desktop/Tauri 不负责：

- 执行 RFEM 脚本。
- 直接注册、查询或终止单个 worker PID。
- 生成 MCP tool schema。
- 保存 worker IPC 或脚本结果。
- 实现第二套 HITL。

### RFEM MCP provider

Provider 负责：

- FastMCP server 和三个公开工具。
- AST validation。
- 单一执行门禁。
- worker 创建、IPC、deadline、终止、wait/reap。
- worker 内 RFEM 连接、orientation、执行和 cleanup。
- FastMCP structured result、`ToolError` 和 audit middleware。
- visibility route 的 token 校验和严格请求体。

Worker 是 provider 的私有实现，不是第二个 MCP server。

### Agent Server

Agent Server 保持不变：

- 只从 `apps/agent-server/.mcp.json` 读取官方 `mcpServers` 连接配置。
- 只通过 MCP `tools/list` 发现 provider 当前可见工具。
- 只通过 FastMCP annotations 派生 runtime MCP HITL policy。
- 不读取 control token、worker PID、process id、command、cwd、env 或 Tauri runtime state。

`.mcp.json` 不增加 headers、auth、visibility 或 worker 字段。control token 只保护 `/opendesign/visibility/tools`，不保护 `/mcp` 数据面。

## 主数据流

```mermaid
sequenceDiagram
    participant Agent as "Agent Server MCP client"
    participant MCP as "FastMCP tool adapter"
    participant Runner as "RfemScriptRunner"
    participant Worker as "One-shot worker"
    participant RFEM as "RFEM Application"

    Agent->>MCP: run_rfem_script(code)
    MCP->>Runner: execute(code)
    Runner->>Runner: validate + acquire execution gate
    Runner->>Worker: spawn + one JSON request
    Worker->>RFEM: create fresh Application
    Worker->>RFEM: read base data / orientation
    Worker->>Worker: execute with bounded stdout
    Worker->>RFEM: best-effort close
    Worker-->>Runner: one JSON response + exit
    Runner->>Runner: wait/reap + release gate
    Runner-->>MCP: ScriptExecutionResult or domain error
    MCP-->>Agent: ToolResult or ToolError
```

Timeout 路径：

```text
deadline reached
 -> terminate worker
 -> wait for exit
 -> if still alive, force kill
 -> wait/reap
 -> release execution gate only after confirmed exit
 -> raise ScriptTimedOut as ToolError
```

该语义只保证本地 worker 已终止并回收。它不保证撤销已经提交给 RFEM 的模型变更，也不保证取消 RFEM 进程内部已经开始的计算；transaction、rollback 和 RFEM-side cancellation 仍是非目标。

如果 provider 无法确认 worker 已退出，runner 进入 faulted 状态，拒绝后续脚本调用并返回“需要重启 provider”的安全错误。它不得释放门禁并假装可以继续执行。

## `RfemScriptRunner` 深模块

### 外部 interface

工具适配层只依赖：

```python
execute(code: str) -> ScriptExecutionResult
```

调用方不需要知道：

- worker command、PID 或 IPC。
- API key 或 `Settings`。
- RFEM `Application` 创建方式。
- lock、queue、thread 或 subprocess。
- stdout/stderr 捕获方式。
- retry、orientation、timeout 和 cleanup 顺序。

### 内部 seam

Runner 内部允许一个真实变化点：worker launcher。

- production adapter：启动当前 `.venv` 的 `python -m dlubal_rfem_mcp.worker`。
- test adapter：返回确定性结果，模拟 timeout、crash、cleanup failure 和超限输出。

production 和 test 两个 adapter 使该 seam 有真实用途。内部 adapter 不暴露给 FastMCP tool schema，也不演变为 provider plugin framework。

### 建议文件布局

```text
dlubal_rfem_mcp/
  script_runner.py   # deep module、结果/错误、production launcher
  worker.py          # 私有一次性进程入口
  tools.py           # FastMCP adapter
  session.py         # fresh Application 与 best-effort cleanup
  sandbox.py         # AST validator；不再承担安全声明
```

除非实现规模证明必要，不新增通用 `runtime/`、`connectors/`、`protocols/` 或 `models/` 层。结果和错误类型应留在拥有其不变量的模块附近。

## Worker 与私有 IPC

Worker 使用当前 provider Python executable 启动：

```text
python -m dlubal_rfem_mcp.worker
```

父进程通过 stdin 发送一个 JSON request，worker 通过 stdout 返回一个 JSON response。每个 worker 只处理一个 request，然后退出。IPC 是 provider 内部实现细节，不是 MCP、tool schema 或跨产品协议。

要求：

- request 只包含脚本代码和非敏感执行选项。
- API key 不写入 request；worker 通过现有 `OPENDESIGN_ENV_FILE`/官方 config 读取设置。
- `OPENDESIGN_MCP_CONTROL_TOKEN` 必须从 worker 环境中删除。
- worker 的 protocol stdout 与用户脚本 stdout 分离。
- worker stderr 被父进程持续 drain，避免 pipe deadlock；默认不原样返回客户端。
- response 只允许一个受 Pydantic 校验的 JSON object。
- 非法、空、重复或超限 response 视为 `WorkerProtocolError`。
- 父进程必须在所有路径调用 wait/reap。

第一版安全保证是可终止、主进程隔离、输出有界和进程树可回收。它不声称限制 worker 对用户文件系统或 loopback 以外网络的访问。

## 执行门禁、deadline 与资源上限

- provider 同时最多有一个 RFEM script worker。
- execution gate 不建立长队列；已有脚本运行时，新调用立即得到 `RfemBusy`。
- 120 秒 deadline 从 worker spawn 前开始，覆盖 import、连接、orientation、用户代码和 cleanup。
- timeout 后先 terminate，等待最多 2 秒；仍未退出则 force kill，并再次 wait/reap。
- 只有确认 worker 退出后才能释放 execution gate。
- stdout 以 UTF-8 bytes 计，最多保留 262,144 bytes。
- 超出 stdout 上限时停止继续缓存，设置 `stdoutTruncated=true`，并在文本 content 末尾追加截断说明。
- worker stderr 最多保留 65,536 bytes，仅供脱敏故障日志使用。
- stdout 限制必须在写入时执行，不能先写入无界 `StringIO` 再截断。
- 第一版不设置未经真实 RFEM 数据验证的硬内存上限；内存/CPU Job Object quotas 需要独立基准证据后再设计。

## AST validator 与执行安全声明

`sandbox.py` 保留为快速、可读的输入 guardrail：

- 拒绝 `import`、`from ... import`、`with` 和当前明确禁止的直接名称。
- 提供与 Dlubal 官方脚本体验兼容的有限 builtins。
- 在启动 worker 前报告明显错误，避免无意义连接。

它不得：

- 命名或描述为完整安全 sandbox。
- 依赖字符串属性 denylist 证明隔离。
- 作为允许跳过 worker 进程的理由。
- 对 `getattr`、module globals 或 Python object graph 作无法兑现的安全承诺。

测试必须保留已知 reflection escape corpus，用来证明 validator 不是安全边界，而不是通过不断扩大 denylist 营造安全假象。

## RFEM 连接、重试与 cleanup

Worker 内每次调用创建新的 Dlubal `Application`：

- 默认最多尝试 3 次。
- 默认连接重试间隔 0.5 秒。
- 重试只发生在用户代码开始前。
- 一旦用户代码开始，任何异常都直接结束本次调用；绝不自动重放脚本。
- 连接参数继续来自当前 `Settings` 和官方 config fallback。

Cleanup 顺序：

1. 用户代码完成或失败。
2. 尝试 `close_connection()`。
3. close failure 记录脱敏 warning，但不覆盖已完成脚本结果。
4. worker 发出最终 response。
5. worker 退出。
6. 父进程 wait/reap。
7. 父进程释放 execution gate。

该顺序保留当前本地实现“先 close、后释放”的正确性，同时吸收官方实现“close failure 不覆盖结果”的 best-effort 行为。

## Orientation

继续提供 Dlubal 官方体验中的：

- `z_up`
- `gravity_sign`
- `z(h)`
- `refresh_orientation()`
- stdout orientation 行

行为收紧：

- 用户代码执行前必须成功读取 `app.get_base_data()` 并确定 global axes orientation。
- 无法确定时返回 `OrientationUnavailable`；用户代码不执行。
- 不再把任何异常静默解释为 Z-down。
- `refresh_orientation()` 失败时抛出脚本异常，不静默改变为 Z-down。

这是相对 Dlubal 1.0.6 的有意正确性修复，因为静默方向假设可能改变结构建模结果。

## 成功结果与 MCP structured content

`ScriptExecutionResult` 的外部 JSON 形态：

```json
{
  "status": "completed",
  "stdout": "[Z-axis: UP, gravity_sign=-1]\n...",
  "stdoutTruncated": false,
  "durationMs": 1234,
  "orientation": "zUp",
  "warnings": []
}
```

字段要求：

- `status` 第一版只有 `completed`；失败走 MCP error channel，不伪装成 success envelope。
- `stdout` 不超过 262,144 UTF-8 bytes。
- `stdoutTruncated` 明确说明是否截断。
- `durationMs` 覆盖 worker spawn 到 confirmed exit。
- `orientation` 只有 `zUp` 或 `zDown`；未知方向不是成功结果。
- `warnings` 只使用稳定、非敏感 code，例如 `connectionCleanupFailed`。

FastMCP tool 返回 `ToolResult`：

- `content` 保持模型可读文本：有输出时为 `Output:\n...`，无输出时为 `Command executed. (No textual output)`。
- `structured_content` 使用上述模型。
- 截断时，文本 content 末尾追加 `[Output truncated at 262144 bytes]`。

由于函数实际返回 `ToolResult`，tool decorator 必须显式传入 `ScriptExecutionResult.model_json_schema(by_alias=True)` 作为 `output_schema`；不能依赖 `ToolResult` return annotation 自动推导业务 schema。structured content 必须通过该 schema 校验。

这样既保留当前 Agent 的文本消费体验，也提供官方 MCP output schema/structured content。

`inspect_rfem_api` 继续返回文本，因为它本身是面向模型的渐进式 API 说明。它的失败改走 `ToolError`。

## 错误语义

FastMCP server 设置 `mask_error_details=True`。只有明确安全、可操作的 domain error 通过 `ToolError` 返回；其他异常由 FastMCP 遮蔽。

| Domain error | Client message | 不变量 |
| --- | --- | --- |
| `ScriptRejected` | validator 拒绝原因和允许对象提示 | worker 未启动 |
| `RfemBusy` | RFEM 正在执行另一请求，请稍后重试 | 不排队、不创建第二 worker |
| `RfemUnavailable` | 检查 RFEM 6 是否运行及 API 配置 | 不返回 API key、path 或 traceback |
| `OrientationUnavailable` | 无法确定 global axes，脚本未执行 | 不静默 Z-down |
| `ScriptTimedOut` | 脚本超过 120 秒并已终止 | 返回前 worker 已 confirmed exited |
| `UserScriptError` | 异常类型和最多 2,048 字符的安全消息 | 不返回完整 traceback |
| `WorkerProtocolError` | RFEM script worker failed | 内部细节只进脱敏日志 |
| `WorkerTerminationFailed` | provider 需要重启 | runner 进入 faulted，拒绝新脚本 |

用户脚本异常消息需要去除明显的 API key、env file 绝对路径和 worker command；完整 traceback 不进入 MCP response。内部日志可以记录异常类型和脱敏 stack location，但不得记录脚本正文、RFEM object 数据或 secret。

## Health 模型

`health_check` 必须能够在 RFEM 未配置或未运行时成功返回诊断，而不是因 `Settings.load()` 失败而直接变成工具异常。

外部结果：

```json
{
  "serverVersion": "0.3.0",
  "configured": true,
  "rfemInstalled": true,
  "rfemProcessRunning": true,
  "apiStatus": "connected",
  "executionStatus": "idle",
  "declaredTools": ["health_check", "run_rfem_script", "inspect_rfem_api"],
  "visibleTools": ["health_check", "run_rfem_script", "inspect_rfem_api"]
}
```

枚举：

- `apiStatus`: `connected | disconnected | busy | unconfigured`
- `executionStatus`: `idle | busy | faulted`

规则：

- 配置不可用时：`configured=false`、`apiStatus=unconfigured`。
- execution gate 被占用时：不新建 RFEM probe connection，返回 `apiStatus=busy`、`executionStatus=busy`。
- runner 无法确认旧 worker 已退出时：`executionStatus=faulted`。
- `declaredTools` 来自 provider contract。
- `visibleTools` 来自当前 FastMCP server-level visibility。
- health 不返回 executable path、env file、API key name/value、PID 或 worker metadata。
- health 不写 per-tool audit record。

Tauri readiness 与 provider health 仍是两个概念：

- Tauri readiness 只证明 provider 进程完成 MCP initialize/tools/list。
- provider `health_check` 描述 RFEM 配置、安装、进程、API 和执行状态。

RFEM 不可达时 MCP provider 仍应启动，以便 `health_check` 和 `inspect_rfem_api` 提供诊断。

## Visibility 本地控制面

### Token 生命周期

Tauri 每次实际 spawn 一个新的第一方 MCP provider 进程时：

1. 使用操作系统安全随机源生成 32 bytes token。
2. 仅在 Tauri 私有 tracked-process state 中保存 token。
3. 通过 `OPENDESIGN_MCP_CONTROL_TOKEN` 注入 provider 进程。
4. visibility GET/POST 使用 `Authorization: Bearer <token>`。
5. stop、进程退出或启动失败时删除 token。

Token 不得：

- 写入 `.env`、`.mcp.json`、UI state、snapshot、日志或错误消息。
- 传给 Agent Server。
- 传给脚本 worker。
- 复用 Dlubal API key。
- 通过 query string 发送。

### Provider 校验

- GET 和 POST 都必须校验 token。
- 使用 `secrets.compare_digest()` 或等价恒定时间比较。
- 缺少或错误 token 统一返回 HTTP 401，不返回 visibility snapshot。
- provider 未配置 control token 时 custom route 返回 HTTP 503；MCP `/mcp` endpoint 仍可运行。
- token 只保护 custom route，不改变 `/mcp` 的 MCP client contract。

### POST 请求模型

请求继续兼容现有 `toolName` 或 `key` 输入，但必须恰好提供其中一个：

```json
{
  "toolName": "run_rfem_script",
  "enabled": false
}
```

要求：

- `enabled` 使用 Pydantic `StrictBool`；只接受 JSON `true`/`false`。
- 缺少 `enabled`、字符串 `"false"`、数字、null、未知字段或同时提供 `toolName`/`key` 返回 HTTP 400。
- 未知工具返回 HTTP 400 和不含 secret 的错误。
- 成功后继续返回 provider 全量工具及 server-level `enabled` snapshot。
- disable 后工具必须从 FastMCP `tools/list` 消失且不可调用。

## Tauri 进程树

当前 Tauri 只跟踪并 kill 直接 provider child。引入 worker 后，Tauri 必须把 provider 作为 Windows process tree 生命周期单元管理。

设计要求：

- tracked state 从裸 `Child` 深化为同时拥有 child、Windows Job Object handle 和 control token 的私有结构。
- provider child 被分配到带 `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` 的 Job Object。
- Job Object 分配必须在 MCP readiness 对外成功前完成，且 provider/worker 不使用 breakaway flags 绕过进程树。
- 显式 stop：终止 provider、等待退出、关闭 Job Object、确认 descendants 被清理。
- provider 意外退出：监督任务关闭 Job Object，不能留下 worker descendants。
- Tauri 不暴露或单独管理 worker PID。
- 非 Windows 测试 adapter 可以退化为直接 child kill/wait；当前产品验收以 Windows 行为为准。

本 spec 不要求第一版为 worker 设置未经基准验证的 memory/CPU quota。Job Object 的第一目标是进程树回收。

## FastMCP server 配置

Provider 创建 FastMCP 时设置：

```python
FastMCP(
    PROVIDER_ID,
    version=SERVER_VERSION,
    mask_error_details=True,
    strict_input_validation=True,
    instructions=...,
)
```

依赖约束更新为：

```toml
fastmcp>=3.4.3,<4
```

`uv.lock` 必须锁定经 provider 测试验证的 3.4.3 或更高 3.x 版本。不得为复制 Dlubal 1.0.6 的内置环境而降回 FastMCP 2.x。

当前没有 wheel/console-script 需求，因此本 spec 不增加 hatchling 或通用 CLI。`SERVER_VERSION` 继续作为 provider runtime metadata 的当前事实源，并传给 FastMCP；只有未来建立正式 wheel 发布流程时，才单独设计 package metadata 单一来源。

## Audit middleware

删除各工具分支手工重复的 `log_tool_call()` 调用，改用 FastMCP `on_call_tool` middleware 统一记录：

- `tool_name`
- MCP request/call id（存在时）
- 参数 key 形态的 schema hash
- `completed | empty | error | failed`
- 安全的 error kind
- duration milliseconds

不记录：

- `code`、`query` 值或任何原始 arguments。
- stdout、structured content 或 traceback。
- API key、control token、env file、RFEM object/model 数据。
- client IP。

`health_check` 继续排除 per-tool audit。provider/worker lifecycle 可以单独记录不含脚本内容的事件，例如 `worker_started`、`worker_timed_out`、`worker_reaped`、`worker_faulted`。

## Tool schema、annotations 与说明

- `code` 和 `query` 使用 `Annotated[str, Field(description=...)]` 提供输入说明。
- 第一版不在缺少真实脚本分布证据时增加任意 code 字符数上限。
- `health_check` 和 `inspect_rfem_api` 明确：
  - `readOnlyHint=True`
  - `destructiveHint=False`
  - `idempotentHint=True`
  - `openWorldHint=True`
- `run_rfem_script` 保持：
  - `readOnlyHint=False`
  - `destructiveHint=True`
  - `idempotentHint=False`
  - `openWorldHint=True`
- tags 和三个短工具名保持不变。
- 工具说明统一为：“API identifier 或 signature 不确定时先调用 `inspect_rfem_api`；实际 RFEM 操作使用 `run_rfem_script`。”
- 删除“`run_rfem_script` 是所有 RFEM 交互 FIRST tool”与“先 inspect”的矛盾。

annotations 仍是 Agent Server runtime MCP HITL policy 的唯一风险事实源；provider、Tauri 和 worker 不实现第二套审批。

## Lazy runtime 初始化

`create_app()` 保持 lazy secret/settings load，但 runtime bundle 初始化必须线程安全：

- 使用 provider 进程内 lock 保护首次构造。
- 两个并发首次请求只能观察到一个 settings/runner/health bundle。
- 构造成功后缓存同一 bundle。
- 构造失败不缓存失败对象，后续请求可以在配置修复后重试。
- 不为了修复竞态而在 module import 时读取 API key。

Runtime bundle 至少拥有共享 execution gate、`RfemScriptRunner` 和 health probe；FastMCP tools 不自行创建第二把 RFEM 执行锁。

## Introspection 加固

现有 descriptor/reflection 设计继续作为本机安装版本的 API 事实源。改进范围：

- 用 protobuf 非 deprecated repeated-field API 替换 `FieldDescriptor.label`。
- 输出排序确定性化，使相同安装版本和 query 得到稳定结果。
- 最终文本增加 32,768 字符硬预算；截断时给出继续 drill-down 的提示。
- cache key 包含已安装 `dlubal.api` 版本。
- 测试提供私有 cache reset；不新增公开 MCP reset tool。
- 首次 import/index failure 不永久缓存为成功索引；配置或依赖修复后允许重试。
- 依赖缺失和空索引测试必须失败或明确验证 error，不再用整组 skip 隐藏回归。
- 保留官方已知 RFEM schema 陷阱回归：relation fields、enum、keyword-only method signature、tree-table helpers。

## 配置、安装发现与死代码

- `Settings` 继续使用 Pydantic Settings 和 `SecretStr`，不建立自研配置框架。
- API key 继续从显式 OpenDesign env file、进程环境和官方 Dlubal `config.ini` 路径获取。
- health 的配置 probe 不返回 secret 或具体 path。
- RFEM 安装目录 fallback 使用 numeric natural sort，不能用反向字符串排序选择“最新”版本。
- 在实现前再次确认生产 call sites；若 `start_rfem()`、`launch_rfem()` 仍只有测试 caller，则删除实现和对应实现级测试。
- Provider 只连接已经运行的 RFEM，符合 Dlubal 官方 README 和当前 Tauri/provider 职责。

## 兼容与迁移

保持兼容：

- 三个 MCP 工具名不变。
- `code`/`query` 输入名称和字符串类型不变。
- `run_rfem_script` 继续提供人类/模型可读 text content。
- `app`、`rfem`、`common`、`math` 和 orientation helpers 保持。
- Tauri visibility snapshot shape 保持。
- `.mcp.json` 和 Agent Server runtime registry 不变。
- annotations-driven HITL 不变。

有意行为变化：

- 真正失败的 tool result 变为 MCP error，而不是成功字符串。
- timeout 后脚本不再后台继续。
- orientation 读取失败不再默认 Z-down。
- visibility GET/POST 需要 Tauri control token。
- visibility `enabled` 不再做 truthy coercion。
- stdout 超过 262,144 bytes 会截断。
- 并发脚本调用立即得到 busy，而不是长时间等待。

迁移不提供旧错误字符串兼容 shim。Agent Server 使用 `langchain-mcp-adapters` 的正常 tool error 路径处理 MCP errors，不需要 RFEM 专用解析器。

## 测试设计

### Provider module tests

`RfemScriptRunner` interface tests：

- 正常 worker 完成并返回 structured result。
- 同时只启动一个 worker。
- gate 被占用时立即返回 `RfemBusy`。
- timeout 后 worker 已退出且被 reap。
- timeout 后下一次调用可以正常运行。
- termination 无法确认时 runner 进入 faulted 并拒绝新调用。
- worker crash、非法 JSON、空 response、重复 response 映射为 protocol error。
- stdout 保持在 262,144 bytes 内并设置截断标志。
- stderr drain 不发生 pipe deadlock。
- provider 主进程 `sys.stdout` 在成功、失败和 timeout 后都不变。
- control token 未进入 worker environment。

RFEM/session tests：

- 每次执行创建 fresh Application。
- 连接创建最多重试 3 次。
- 用户代码开始后不重试。
- close 发生在 worker 退出前。
- close failure 不覆盖成功结果。
- orientation 读取失败时用户代码未执行。
- `refresh_orientation()` 失败不静默改成 Z-down。

FastMCP contract tests：

- tools/list 仍只有三个工具。
- annotations、tags、输入 schema 和 output schema 正确。
- success 同时含 text content 和 structured content。
- validator、busy、unavailable、orientation、timeout、runtime 和 inspector failure 的 `is_error=true`。
- internal exception details 被 mask。
- audit middleware 不记录 code/query/output/API key/control token。
- health 不写 per-tool audit。
- provider version metadata 等于 `SERVER_VERSION`。
- 两个并发首次调用只初始化一个 runtime bundle。

Visibility ASGI/HTTP tests：

- 无 token 和错误 token 返回 401 且不含 snapshot。
- 未配置 token 返回 503，MCP tools/list 仍可用。
- 正确 token 的 GET 返回 snapshot。
- 正确 token 的 POST 可以 enable/disable。
- JSON `false` 正确禁用工具。
- 字符串 `"false"`、缺失 enabled、数字、null、未知字段返回 400。
- disabled tool 不在 tools/list 且不可调用。
- token 不出现在 body、error 或日志中。

Validator tests：

- 保留当前允许的官方脚本表面。
- 保留 reflection/dunder escape corpus；payload 可以被 validator 拒绝或被 worker 隔离，但测试不得把“AST 已拒绝所有 escape”当作安全验收条件。
- 对进入 worker 的 escape payload，验证它不能污染 provider 主进程、绕过 deadline 或留下未回收 worker。
- 真正隔离保证通过 worker 生命周期测试验证，而不是 AST denylist 数量。

Introspection tests：

- protobuf deprecation warning 作为错误处理。
- cache 按 Dlubal API version 分隔并可在测试中 reset。
- import/index failure 不永久毒化 cache。
- 输出稳定排序和 32,768 字符预算。
- 官方 relation/enum/method/helper 回归案例继续通过。

### Tauri tests

- 每次 provider start 生成新的 32-byte-equivalent token。
- token 注入 provider env，但不进入 snapshot/log。
- visibility client 发送 Authorization Bearer header。
- stop/exit/start failure 清除 token。
- provider tracked state 拥有 child、Job Object 和 token，但只向 UI 序列化既有 snapshot。
- 显式 stop 清理 provider 和 descendants。
- provider 意外退出后 descendants 被清理。
- visibility 401/503/400 被转换为清晰的 Tauri error。
- 现有 launch spec、install、readiness 和 plugin catalog tests 继续通过。

### Agent Server regression tests

本设计不修改 Agent Server 生产代码。回归需要证明：

- `.mcp.json` 仍只有 loopback type/url。
- loader 仍拒绝 headers/auth/command/env。
- runtime discovery 仍以 tools/list 当前可见工具为准。
- `ToolError` 沿 `langchain-mcp-adapters` 正常 tool-message 路径处理。
- annotations-driven HITL 对 `run_rfem_script` 仍要求 approve/reject。
- 原生工具和其他 MCP provider 不受影响。

### 真实 RFEM E2E

真实 RFEM E2E 需要 Windows 本机 RFEM 6、有效 API key 和人工证据。至少验证：

1. provider 在 RFEM 未运行时仍可启动，health/inspect 可调用。
2. RFEM 启动并配置后 health 返回 connected。
3. `inspect_rfem_api` 返回当前安装版本的真实字段/enum/method。
4. 一个不修改模型的脚本通过 worker 完成并返回 orientation/structured content。
5. worker 完成后 Dlubal connection 已关闭且没有残留 worker。
6. provider stop 后没有 provider descendants。
7. HITL approve/reject 仍沿 Agent Server/assistant-ui 官方 resume 路径。

在这些步骤实际执行并记录前，真实 RFEM E2E 状态必须写为未完成或 blocked。

## Planned verification

以下命令是实现后的计划验证，不是本 spec 已执行结果。

Provider：

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
```

Agent Server regression：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_mcp.py tests/agent/test_runtime_mcp_middleware.py -q
uv run python -m pytest -q
```

Tauri：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test mcp_tool_visibility_tests
cargo test --test mcp_server_runtime_tests
cargo test --test rfem_runtime_tests
cargo test
cargo check
```

主线 smoke 与图谱：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
graphify update .
```

如 Windows Job Object integration test 受本机 test-binary startup 问题阻塞，必须记录具体命令、编译结果、启动错误和未验证行为；不得仅凭 `cargo check` 宣称进程树清理已完成。

## 验收标准

### Provider

1. `tools/list` 仍只暴露 `health_check`、`inspect_rfem_api`、`run_rfem_script`。
2. `run_rfem_script` 不在 provider 主进程执行用户代码。
3. timeout 返回前 worker 已被终止并 reap；没有后台线程或 worker 继续操作 RFEM。
4. provider 主进程 stdout 在所有脚本路径保持不变。
5. stdout 在写入时受 262,144-byte 上限约束。
6. 同时最多一个 script worker；并发调用得到 MCP busy error。
7. orientation 未知时用户代码没有执行。
8. 用户代码开始后没有自动 retry。
9. 成功返回 text content 和 structured content；失败返回 MCP error。
10. internal traceback、API key、control token、env path 和脚本正文不进入 client response/audit。
11. health 区分 configured、installed、running、connected/disconnected/busy 和 visible tools。
12. lazy runtime 并发初始化只产生一个 execution gate/runner。
13. FastMCP 版本不低于 3.4.3，并启用 provider version、strict validation 和 error masking。
14. introspection 测试不再产生 `FieldDescriptor.label` deprecation warnings。

### Tauri

15. visibility GET/POST 只有持有本次 provider 启动 token 的 Tauri 控制面可调用。
16. token 不写入 `.mcp.json`、UI snapshot、日志或 worker env。
17. JSON 字符串 `"false"` 被拒绝，JSON boolean `false` 正确禁用工具。
18. stop 或 provider 意外退出后，provider 进程树没有残留 descendants。
19. Tauri 不直接暴露或管理 worker PID。

### Agent Server 与 HITL

20. Agent Server 生产代码不增加 RFEM worker/control-token 专用路径。
21. `.mcp.json` 不增加 headers、auth、worker 或 visibility 字段。
22. runtime MCP tools 仍只从 tools/list 发现。
23. `run_rfem_script` 仍由 destructive annotation 触发官方 HITL approve/reject。

### 文档与证据

24. 当前架构、provider README 和开发测试文档区分已实现、未完成和真实 RFEM E2E。
25. 实际验证命令、通过数、warnings 和阻塞条件被记录。
26. 没有把 AST validator 或 worker 描述为完整恶意代码 sandbox。
27. 没有新增自定义 MCP manifest、tool-contract、workflow router 或多产品 registry。

## 实现后文档更新

实现与验证完成后同步更新：

- `apps/mcp-providers/dlubal-rfem/README.md`
- `docs/architecture/windows-desktop-agent-core-loop.md`
- `docs/architecture/mcp-providers-architecture.md`
- `docs/architecture/desktop-host-tauri-architecture.md`
- `docs/architecture/agent-server-architecture.md`
- `docs/current-architecture.md`
- `docs/DEVELOPMENT_TESTING.md`
- 相关 `CONTEXT.md`

文档必须明确：

- provider worker 是私有短生命周期实现。
- Tauri 只管理 provider 外层进程树和 control token。
- Agent Server MCP config 与 HITL 边界没有改变。
- AST validator 不是安全 sandbox。
- FastMCP/MCP error、structured content 和 visibility 仍使用官方能力。
- 真实 RFEM E2E 的实际状态和证据。

只有相应代码、测试和验证真正完成后，才能在当前架构事实源中把能力标为已完成。

## 未完成项与后续工作

以下事项继续保持未完成或需要单独设计：

- 对恶意 Python 代码的完整 Windows restricted-token/file/network sandbox。
- worker memory/CPU Job Object quotas 的真实 RFEM 基准。
- remote MCP auth/OAuth。
- per-session visibility。
- 用户自管理 MCP。
- RFEM transactional rollback、dry-run 或模型变更预览。
- RSTAB/RSECTION provider。
- 正式 wheel/console script 发布流程。
- 真实 RFEM E2E 自动化环境。

这些事项不得被本 spec 的 worker、token 或 mock tests 描述为已经完成。

## 防止过度自研的约束

实现评审时必须拒绝以下扩张：

- 在 FastMCP schema 之外再维护工具 manifest。
- 把 worker IPC 提升为跨 provider 公共协议。
- 为三个工具建立通用 connector/runtime framework。
- 在 Agent Server `params/` 中加入 RFEM workflow 或 worker 管理。
- 在 Tauri 中执行 RFEM 脚本或解析 RFEM tool schema。
- 复制 Dlubal 官方多产品 registry、query-string key、rate limiter 或 legacy SSE。
- 为假设中的未来 worker/backend 创建没有第二个 adapter 的抽象层。
- 为没有当前 caller 的 CLI、wheel 或远程部署增加配置。

本设计允许的新增深模块只有 `RfemScriptRunner` 及其 production/test worker adapters；其他代码继续沿现有 FastMCP、Tauri process supervisor、Pydantic Settings 和 Agent Server MCP adapter seam 落地。
