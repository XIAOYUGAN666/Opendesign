# Dlubal RFEM MCP Provider

这是当前唯一实现的工程软件 Provider。它将本机 Dlubal RFEM 6 Python API 适配为 FastMCP HTTP server；不编排 Agent，也不安装、启动或监督自身 process。跨层职责见[Provider 架构](../docs/architecture.md)。

## 前置条件

- Windows 与可用的 Dlubal RFEM 6 安装；
- 仓库约定的 Python 3.12.10 与 uv；package metadata 允许 Python >=3.12；
- package 自己的 dependency environment，其中锁定 dlubal.api==2.14.13；
- 用于连接 RFEM API 的 key。若要让 health_check 报告 API connected 或执行 run_rfem_script，RFEM 6 必须运行；inspect_rfem_api 只反射已安装 API，不要求 RFEM process。

## 配置与启动

从 template 建立本地、Git 忽略的 .env：

~~~powershell
cd apps/backend/mcp-providers/dlubal-rfem
Copy-Item .env.example .env
$env:OPENDESIGN_ENV_FILE = (Resolve-Path .env).Path
uv sync --extra test
uv run python -m dlubal_rfem_mcp
~~~

server 监听 127.0.0.1，使用 PORT（默认 8765），MCP path 为 /mcp。Desktop 启动时会设置 port、OPENDESIGN_ENV_FILE 和私有 control token；不要将 lifecycle field 写进 Agent MCP config。

| Variable | Default | 用途 |
| --- | --- | --- |
| DLUBAL_RFEM_API_KEY | empty | RFEM API key；为空时尝试 Dlubal 官方 config.ini。 |
| DLUBAL_RFEM_API_KEY_NAME | default | 官方 config.ini 的 [api_keys] key name。 |
| DLUBAL_RFEM_API_URL | localhost | RFEM API host。 |
| DLUBAL_RFEM_API_PORT | 9000 | RFEM API port。 |
| DLUBAL_RFEM_EXE_PATH | standard install path or discovered install | 可选 RFEM executable path。 |

官方 key fallback 先查 %LOCALAPPDATA%\\Dlubal\\api\\config.ini，再查实际 RFEM 安装目录的 Lib\\site-packages\\dlubal\\api\\config.ini。加载 RFEM connection setting 时，OPENDESIGN_ENV_FILE 必须指向存在的 environment file；process environment 的 DLUBAL_RFEM_* 可以覆盖它。不要把真实 key 写入 source、Agent Server environment 或文档。

## 三个 tool

| Tool | contract 与使用 |
| --- | --- |
| health_check | 只读检查 Provider configuration、RFEM installation/process/API 和 execution gate，并返回 declared/visible tool；不是 Tauri readiness 的替代。 |
| inspect_rfem_api | 只读查询本机 API 的 class、field、enum、relation 或 app.* method signature；不连接 RFEM。 |
| run_rfem_script | 对 RFEM 执行真实 read/write。Provider 将其标为 non-read-only、destructive、non-idempotent，并在一次性 worker 中运行。 |

当 class/field/enum/method name 或 signature 不确定时，先调用 inspect_rfem_api，再将确认的 identifier 用于 run_rfem_script。write 前还应查询 target model/object/precondition；timeout、disconnect 或 error 后外部 state 可能未知，必须重新查询后再决定是否 retry。success response 也不等于工程 postcondition 已验证。

## Visibility、approval 与限制

FastMCP 启动时三个 tool 都可见。Desktop/Tauri 可通过 bearer-protected /opendesign/visibility/tools 在当前 Provider process 切换 tool；disabled 项从 MCP tools/list 消失。该 setting 当前不 persistent，Provider restart 会重建 app。

visibility 只控制 Agent 能否 discovery tool。run_rfem_script 是否执行仍由 Agent Server approval/HITL policy 决定；control token 不传给私有 worker。

- run_rfem_script 先做 AST/input validation，再进入 single-flight、一次性 private worker；busy request 不排队。
- parent deadline 为 120 秒；user stdout 最多 262144 bytes，worker stderr 最多 65536 bytes；timeout 会尝试 terminate/kill/reap。
- 每次 worker 使用 fresh RFEM connection；方向识别失败时 fail closed；connection close failure 只添加 connectionCleanupFailed warning。
- AST/input check 与 private worker 是 guardrail，不是 OS sandbox；没有 CPU/memory quota、RFEM rollback 或 calculation cancellation。

## 验证

~~~powershell
cd apps/backend/mcp-providers/dlubal-rfem
uv run --extra test python -m pytest -q
~~~

自动化 test 覆盖 FastMCP tool list、schema/annotation/tag、visibility route、setting、session、introspection、AST guardrail、runner 与 worker failure path。它们不连接真实 RFEM instance，因此没有自动化的真实 RFEM end-to-end 证据。
