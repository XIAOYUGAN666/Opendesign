# RFEM MCP Official Tooling Alignment Design

日期：2026-07-07  
状态：已确认，待实现计划  
范围：`apps/mcp-providers/dlubal-rfem`、`apps/desktop-host/src-tauri`、相关架构文档

## 目标

将第一方 `dlubal-rfem` MCP provider 的入口、工具命名、工具审计、RFEM 脚本提示和 introspection 回归覆盖对齐到 Dlubal 官方包的可借鉴部分，同时保持 OpenDesign 当前 Windows 桌面主线边界：

- MCP server 仍是 Tauri/Desktop 管理的本地子进程。
- Desktop/Tauri 继续采集 MCP 子进程 stdout/stderr 和生命周期日志。
- Agent Server 仍固定连接 `http://127.0.0.1:8765/mcp`，并通过 MCP `tools/list` runtime discovery 获取当前可见工具。
- 本轮不引入 HTTP API key middleware、rate limit、诊断 CLI、远程 MCP endpoint 或用户自管理 MCP。

## 非目标

本阶段不实现：

- HTTP API key middleware。
- MCP HTTP rate limit。
- 本地诊断 CLI。
- Agent Server MCP endpoint 配置改造。
- Agent Server 预注册 RFEM tools。
- 对象 CRUD tools、Pydantic schema tools 或私有 tool manifest。
- RSTAB/RSECTION 多产品合包。
- 旧工具名 alias 或兼容 shim。
- 顶层 `server.py` 兼容入口。

## 架构原则

1. `dlubal-rfem` 仍是独立 FastMCP provider 包，schema、tools、annotations、tags 和调用协议来自 FastMCP/MCP。
2. Tauri Desktop Host 只负责本地 MCP 子进程安装、启动、停止、健康检查、端口和日志采集，不执行模型推理或 Agent 编排。
3. Agent Server 不消费 Desktop/Tauri 的 process state，不读取 RFEM MCP command、cwd、env、port 或 process id。
4. RFEM MCP tool naming 本轮改为官方短名，并作为新的 provider contract；旧 `dlubal_rfem_*` 工具名从 tool list 中删除，不保留 alias。
5. 官方 Dlubal 包中的认证、限流、多产品 registry 和诊断 CLI 不进入本轮实现。

## 入口迁移

当前顶层 `apps/mcp-providers/dlubal-rfem/server.py` 只是 thin launcher。第一版改为标准包内入口：

```txt
apps/mcp-providers/dlubal-rfem/
  pyproject.toml
  dlubal_rfem_mcp/
    __main__.py
    logging_config.py
    server.py
    tools.py
```

实现要求：

- 删除顶层 `apps/mcp-providers/dlubal-rfem/server.py`，不保留兼容 shim。
- 新增 `dlubal_rfem_mcp/__main__.py`，作为唯一进程入口。
- `__main__.py` 读取 `PORT` 环境变量，默认 `8765`。
- `__main__.py` 启动 FastMCP HTTP transport，保持：
  - host: `127.0.0.1`
  - path: `/mcp`
  - endpoint shape: `http://127.0.0.1:$PORT/mcp`
- Tauri launch spec 从 `python server.py` 改为 `python -m dlubal_rfem_mcp`。
- Tauri package completeness / installed 判定不再检查顶层 `server.py`，改为检查包内入口和必要包文件。

入口伪代码：

```python
from __future__ import annotations

import os

from .logging_config import setup_logging
from .server import mcp


def main() -> None:
    setup_logging()
    mcp.run(
        transport="http",
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "8765")),
        path="/mcp",
    )


if __name__ == "__main__":
    main()
```

## 工具命名

RFEM MCP provider 的公开工具名改为官方短名：

| 旧工具名 | 新工具名 |
| --- | --- |
| `dlubal_rfem_health_check` | `health_check` |
| `dlubal_rfem_run_rfem_script` | `run_rfem_script` |
| `dlubal_rfem_inspect_rfem_api` | `inspect_rfem_api` |

实现要求：

- `TOOL_NAMES == ("health_check", "run_rfem_script", "inspect_rfem_api")`。
- `TOOL_DEFINITIONS` 只包含新工具名。
- FastMCP `/mcp` 的 `tools/list` 只暴露新工具名。
- `/opendesign/visibility/tools` 继续返回 provider 全量工具和 `enabled` 状态，但 `name` 和 `key` 使用新工具名，例如 `tool:run_rfem_script`。
- disable/enable visibility 控制只接受新工具名或新 key。
- 不保留旧工具名 alias，避免工具列表中出现两套命名。

## Per-Tool 审计日志

本轮采用官方包的审计思路，但适配 OpenDesign 本地边界。

新增 `dlubal_rfem_mcp/logging_config.py`：

- `JSONFormatter`：输出结构化 JSON log line。
- `setup_logging()`：配置 root logger 输出到 stdout，降低 noisy third-party logger 级别。
- `log_tool_call(tool_name: str, duration_ms: float, success: bool)`：记录工具调用审计事件。

审计范围：

- 审计 `run_rfem_script`。
- 审计 `inspect_rfem_api`。
- 不审计 `health_check`。

审计字段：

```json
{
  "timestamp": "2026-07-07T00:00:00+00:00",
  "level": "INFO",
  "logger": "dlubal_rfem_mcp.audit",
  "message": "Tool call: run_rfem_script (123ms, ok)",
  "tool_name": "run_rfem_script",
  "duration_ms": 123,
  "success": true
}
```

安全要求：

- 不记录 RFEM script `code`。
- 不记录 RFEM API key、OpenDesign env file 内容或 Dlubal `config.ini` 内容。
- 不记录用户 prompt。
- 不记录 RFEM model/object 详情。
- 不记录 client IP。
- 第一版不记录 `error_kind`；失败原因仍通过工具返回文本体现。

调用行为：

- `run_rfem_script` 在 sandbox reject、timeout、runtime error、RFEM connection error 和成功路径都调用 `log_tool_call()`。
- `inspect_rfem_api` 在成功和失败路径都调用 `log_tool_call()`。
- `duration_ms` 使用 `time.monotonic()` 计算。
- 日志输出到 stdout，由 Desktop/Tauri 现有 MCP 子进程日志采集自然捕获。

## `run_rfem_script` 工具描述

`run_rfem_script` 的工具描述第一版完整按官方 RFEM 描述迁入，目标是减少模型生成 RFEM gRPC Python 脚本时的常见错误。

必须包含：

- 该工具执行 Python code against RFEM 6。
- 应先使用 `inspect_rfem_api` 查询本机安装 API 的精确 class、field、enum 和 app method signature。
- 可用对象：`app`、`rfem`、`common`、`math`。
- 不需要 import 或 with block。
- protobuf/gRPC 关键数据类型提醒：
  - `definition_nodes`、`nodes`、`members` 等 relation/repeated fields 必须是 int list，例如 `[1, 2]`，不能是字符串。
  - enum fields 使用精确 label string。
  - load direction 等常见 enum 必须按 inspect 结果复制。
- 官方简支梁完整示例。

适配要求：

- 描述中引用工具名时使用新短名 `inspect_rfem_api`，不使用旧 `dlubal_rfem_inspect_rfem_api`。
- 描述中仍说明实际执行时预注入 `app`、`rfem`、`common`、`math`。
- 工具 schema 仍来自 FastMCP function signature 和 description，不引入私有 schema。

## 坐标轴方向 Preamble

第一版完全按官方 `_ORIENTATION_PREAMBLE` 行为引入。

执行 `run_rfem_script` 时，在用户脚本前拼接 orientation preamble。该 preamble：

- 尝试通过 `app.get_base_data()` 判断全局坐标轴方向。
- 设置 `z_up`。
- 设置 `gravity_sign`。
- 设置 `z(h)` helper。
- 定义 `refresh_orientation()`。
- 自动打印 orientation 行，例如 `[Z-axis: UP, gravity_sign=-1]`。

行为变化：

- 即使用户脚本没有任何 `print()`，成功执行后也会因为 preamble 产生 orientation 输出。
- 现有测试中对 `"Command executed. (No textual output)"` 或精确 output 文本的断言必须更新。
- 该输出变化是本轮有意行为，用于与官方 RFEM MCP 脚本体验一致。

## Introspection 回归测试

当前 introspection 实现基本吸收了官方 RFEM API reflection 能力。本轮补齐官方包中更具体的回归测试场景，防止后续回退。

新增或补齐以下 6 个测试：

1. `inspect_rfem_api("concrete addon")` 能搜到 `concrete_design_active`。
2. `inspect_rfem_api("rfem.loading.LoadCase.ActionCategory office")` 能通过 qualified enum path 返回 office 相关 enum value。
3. `inspect_rfem_api("delete_object")` 显示 `delete_object(obj...)` 签名，不暗示 `object_type=` / `no=` kwargs。
4. `inspect_rfem_api("CoordinateSystemType local")` 能返回 `COORDINATE_SYSTEM_TYPE_LOCAL`。
5. `inspect_rfem_api("get_value_by_path")` 能发现 `common.tree_table.get_value_by_path` helper 及 `path` 参数。
6. `inspect_rfem_api("tree table")` 主题搜索能找到 `get_value_by_path` 或 `get_values_by_key`。

这些测试继续沿用现有 skip 机制：当本机 `dlubal.api.rfem` 不可用或 index 为空时跳过。

## 测试计划

Python MCP package：

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
```

重点覆盖：

- 三个短工具名 contract。
- FastMCP app 只暴露 `health_check`、`run_rfem_script`、`inspect_rfem_api`。
- annotations 和 tags 仍存在。
- visibility snapshot 使用新工具名和 `tool:<name>` key。
- disable/enable 新工具名后，MCP `tools/list` 行为正确。
- disabled short-name tool 不可调用。
- `run_rfem_script` 成功、sandbox reject、runtime error、timeout/connection failure 路径记录审计日志。
- `inspect_rfem_api` 成功和失败路径记录审计日志。
- `health_check` 不记录审计日志。
- 审计日志不包含脚本内容、API key、prompt。
- `run_rfem_script` 输出包含官方 orientation preamble 输出。
- 工具描述包含官方 RFEM 关键数据类型和完整示例。
- `python -m dlubal_rfem_mcp` 入口覆盖原顶层 `server.py` 启动功能。

Tauri/Desktop Host：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo check --tests
cargo test --test rfem_runtime_tests
cargo test --test plugin_catalog_tests
```

重点覆盖：

- RFEM runtime launch spec 参数为 `["-m", "dlubal_rfem_mcp"]`。
- launch spec 仍传 `OPENDESIGN_ENV_FILE`、`PORT` 和 `PYTHONUNBUFFERED=1`。
- package completeness 不再依赖顶层 `server.py`。
- plugin catalog installed 判定同步到包内入口。

如实现触及 Agent Server MCP tests，再补充：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_mcp.py tests/agent/test_runtime_mcp_middleware.py -q
```

## 文档计划

实现时同步更新：

- `apps/mcp-providers/dlubal-rfem/README.md`
  - 工具名改为 `health_check`、`run_rfem_script`、`inspect_rfem_api`。
  - 入口改为 `python -m dlubal_rfem_mcp`。
  - 说明审计日志只覆盖 `run_rfem_script` 和 `inspect_rfem_api`。
  - 说明本轮不做认证/限流和诊断 CLI。
- `docs/architecture/windows-desktop-agent-core-loop.md`
  - 更新 RFEM 当前工具面。
  - 更新 Desktop/Tauri 启动入口说明。
  - 保持 Agent Server 固定 endpoint 和 runtime MCP discovery 边界。
- 其他 architecture/current docs
  - 搜索并替换旧工具名和顶层 `server.py` 入口事实。
  - 明确对象 CRUD / Pydantic schema tools 仍未恢复。

## 验收标准

1. 顶层 `apps/mcp-providers/dlubal-rfem/server.py` 被删除，Desktop/Tauri 不再依赖它。
2. `python -m dlubal_rfem_mcp` 能启动同一个本地 FastMCP HTTP endpoint。
3. MCP `tools/list` 只返回 `health_check`、`run_rfem_script`、`inspect_rfem_api`。
4. `run_rfem_script` 和 `inspect_rfem_api` 每次调用都输出不含敏感内容的结构化审计日志。
5. `health_check` 不输出 per-tool 审计日志。
6. `run_rfem_script` 使用官方完整描述和官方 orientation preamble 行为。
7. 6 个官方 introspection 回归场景被测试覆盖。
8. Tauri runtime、plugin catalog 和相关测试不再检查顶层 `server.py`。
9. 文档不再声称 RFEM MCP 工具名带 `dlubal_rfem_` 前缀。
10. 认证/限流、诊断 CLI、remote MCP、自管理 MCP 和 CRUD/Pydantic tools 仍明确为非目标或后续能力。
