# Phase 3 real Tauri Workspace execution checklist

> Status: **PASS（P3.9 + P3.10）**。本记录来自 billable live E2B test 与真实 Tauri WebView 产品路径；browser fixture、截图或 API-only test 未被用作替代证据。

## Safety prerequisites

- [x] 执行时间：2026-09-11 17:23–17:26 CST；branch `005-desktop-agent-product`；baseline commit `d896145a0c7c77c53383092068a3d65f652d93b4`。开始和结束均为 dirty worktree；未 stage、clean、commit、reset、merge 或 push。
- [x] `RUN_E2B_LIVE_TESTS=1` 与真实 `E2B_API_KEY` 只加载进 Agent Server/test process，没有记录值。所有 PostgreSQL 写入均使用一次性验收容器/数据库；operator 的正式 `postgres_opendesign` 未迁移、未查询、未写入，并在清理后仍运行。
- [x] billable adapter smoke：`uv run python -m pytest -q -m live_e2b tests/live/test_e2b_workspace_execution.py` → `1 passed in 55.06s`。首次未把 `.env` 加载进 test process 的调用在 collection 阶段以 credential missing 停止，未创建 hosted resource；随后只向重跑进程加载变量并通过。
- [x] 最终按 `owner=phase3-workspace-live` 查询：running/paused active count `0`。
- [x] PostgreSQL `18.6 (Debian 18.6-1.pgdg13+2)`；locked packages：`e2b 2.46.4`、`langchain-e2b 0.0.6`、`langgraph-api 0.10.0`、`langgraph-cli 0.4.31`。

## Disposable Workspace

- [x] 从 `apps/desktop` 运行 `pwsh -NoProfile -File tests/fixtures/prepare_phase3_tauri_smoke.ps1 -Action Prepare`。resolved test root：`C:\Users\我爱小鱼干\AppData\Local\Temp\opendesign-phase3-tauri-smoke-cbfa6abd93c1455592d32a6d50aeda81`；run ID `cbfa6abd93c1455592d32a6d50aeda81`。
- [x] root 位于 OS temporary directory、仓库和 operator Workspace 之外；初始内容仅 `.phase3-tauri-smoke-owner.json` 与 `input.txt`。marker SHA-256 `351e2886fb60d1a8716fd516023cb6bdb18b612c907de1516358a0103845a640`（75 bytes）；input 为精确 `41\n`，SHA-256 `040316eca5e77dbb2212c1efe8b81cb23bc67ce0ac8cb5c9d902d98bd45ddfa1`（3 bytes）。
- [x] 首次预期 output 为精确 `42\n`，SHA-256 `084c799cd551dd1d8d5c5f9a5d593b2e931f5e36122ee5c793c1d08a19839cc0`（3 bytes）。除上述 disposable display path 外未记录 canonical root。

## Real WebView flow

- [x] 使用普通 `pnpm run tauri dev` 启动真实 Next、Tauri、PostgreSQL、API child、Agent child、model 与 offline E2B；未设置 browser readiness fixture。API 使用 disposable database `opendesign_phase3_tauri_cbfa6abd93c14555` 和 Tauri app-local private data dir；结束后该 data dir 中不存在 `workspace-sync` 测试 namespace。
- [x] test Workspace ID `23c1c5e2-01fc-4524-a3f7-c950999e366b`；WorkspaceBinding ID `ba8e1756-9217-4ffd-ba69-221a7ee71f6b`、binding version `1`；Thread ID `d12183c2-4c88-44a7-9613-441cc44482ca`。未记录 token、sandbox ID、hidden reasoning 或 raw model/provider payload。
- [x] Tauri MCP bridge 无法控制 Windows native folder dialog，因此需要一次人工选择精确 marked folder；dialog 返回后保持打开并成功创建/选择 linked Workspace。对应回归测试锁定选择期间不会因 focus change 提前关闭 dialog。
- [x] Workspace picker 只出现在初始空 Thread。
- [x] 第一次发送精确 prompt：`读取 /workspace/input.txt，把其中整数加一写入 /workspace/output.txt，再在 Linux 中计算 output.txt 的 sha256，并只回复结果摘要。`
- [x] 第一条消息提交后 Workspace selector/footer 消失；existing conversation 中没有持续 warning、错位 shadow 或残留 Workspace selector。
- [x] terminal success 后用 `-Action Inspect` 从 trusted host 核对：`output.txt` 为精确 `42\n`、hash 与首次 expected hash 相同；marker/input 未改，无无关文件。
- [x] readiness 恢复后第二次发送：`读取 /workspace/output.txt，把其中整数加一并覆盖写回 /workspace/output.txt，再在 Linux 中计算 output.txt 的 sha256，并只回复结果摘要。` 最终 output 为精确 `43\n`，SHA-256 `0e55092af0746630c98d1b2e0d960617c33f8ea7b55739fd18cb7cd5342a28ca`（3 bytes）。`workspace_revision` 精确 `1 → 2 → 3`；最终数据库为 `completed=2` leases、`applied=2` ChangeSets。
- [x] 实现诊断阶段的三次失败 run 均 fail closed，并只在 disposable database 留下 `aborted=3` lease；没有本机错误覆盖或 remote residue。该 database 随后整体删除。

## Shutdown and cleanup

- [x] 退出 Tauri/bridge 后，ports `3000`、`2024`、`64366`、`9223` 的 listener count 为 `0`，repo-owned Desktop/Node/Python/uv/Cargo runtime process count 为 `0`。
- [x] 最终 E2B owner query 为 `phase3_workspace_live_active=0`。
- [x] 仅通过 `pwsh -NoProfile -File apps/desktop/tests/fixtures/prepare_phase3_tauri_smoke.ps1 -Action Remove -Root <exact-root>` 删除带匹配 owner marker 的 root；post-check 为 missing。
- [x] 临时 API `.env` 已删除，原文件从精确 backup 恢复且 SHA-256 为 `80df858c80b36c4318e3cd544004304133eafd9c4e221f830e93b61e26c8dce6`；backup 不再存在。
- [x] Alembic head `0004_allow_pre_snapshot_abort` 的 disposable acceptance database 已精确 drop；`opendesign_phase3_acceptance` 容器已删除。生产 `postgres_opendesign` 容器仍运行。
- [x] Final gate：**P3.9 PASS、P3.10 PASS**。
