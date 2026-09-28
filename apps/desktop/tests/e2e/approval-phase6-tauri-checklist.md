# Phase 6 real Tauri Approval Card checklist

> Status: **真实 Tauri Approval/受控重启已通过；Phase 6 已按受控生命周期边界完成**。本记录只写真实 Tauri
> WebView 的可复核观察，不把 deterministic browser、HTTP matrix 或 live
> E2B harness 当作完整 WebView 恢复证据。

## Run boundary and safety

- [x] 验收日期：2026-09-12；时间范围约为 10:47–12:24 CST；branch
      `005-desktop-agent-product`；记录时 HEAD 为 `a5b33af384b1`。当前 worktree
      含有用户并发的 API/knowledge/documentation 变更；本轮未 stage、commit、
      reset、clean、merge 或 push。
- [x] 使用一次性 PostgreSQL 容器/数据库、Tauri app-local API data directory
      和 owner-marked OS temporary Workspace。所有目标在启动前按绝对路径核对；
      没有使用 operator database、日常 Workspace 或其数据目录。
- [x] Agent 测试状态使用唯一的
      `%TEMP%\\opendesign-phase6-agent-<run-id>` 目录，配置文件位于该目录内；
      debug-only `TAURI_TEST_MODE=1` seam 验证 direct temporary child 后，以
      `uv --project <repository-agent-root> ...` 启动，子进程 CWD 保持在临时目录。
      未读取、复制、清空或覆盖
      `apps/backend/agent-server/.langgraph_api`。
- [x] 真实应用通过 `pnpm run tauri dev` 启动 API/Agent/Next；debug
      `tauri-plugin-mcp-bridge` 在 `127.0.0.1:9223` 连接，plugin/server version
      均为 `0.13.0`。bridge 只用于 WebView/窗口/IPC inspection，不是业务 approval
      transport。
- [x] Workspace 创建所需的 Windows native folder picker 由 PowerShell UIAutomation
      自动填写精确临时目录并确认；不是 Computer Use 证据。其余 WebView 操作由
      Tauri MCP 自动执行。

## Ask presentation and actions

- [x] Ask profile 下真实 Workspace Thread 显示了待确认区域、离线 E2B 说明、
      安全的 `/workspace` 相对命令摘要，以及“拒绝 / 在本对话中允许 / 允许一次”
      三类操作。没有显示 token、sandbox id、数据库 URL 或宿主机 raw path。
- [x] 在待审批 Thread 切换到“新对话”后，该 Thread 没有显示 approval card，
      Composer 仍因未选择 Workspace 而不可发送；切回原 Thread 后原 card 重新可见。
      这证明了当前 Thread 过滤和同进程 rehydration 的局部行为。
- [x] 选择“拒绝”后 card 消失且没有产生 Workspace output；host-side 临时
      Workspace 只保留 owner marker 与 `input.txt`，目标 output 不存在。后续由
      该 unresolved 状态触发的审批也逐项拒绝，未观察到越权写入。
- [x] 在新鲜 Thread 选择“允许一次”后，真实离线 E2B 写入一次精确结果：
      `output.txt` 为 `42\n`、大小 3 bytes；UI 回复“已完成”。host-side 检查
      确认 input/output 均在 owner-marked temporary Workspace 内，未出现无关文件。
- [x] 2026-09-12 首轮 Thread 提交曾停在“正在提交”；2026-09-13 follow-up 已定位并
      修复：protocol-v2 `input.respond` 没有 durability 参数，且当时 Agent API 将它作为
      async run；当前 auth-first boundary 在完成当前 interrupt/identity 校验后，转为官方
      `POST /threads/{thread_id}/runs` + `durability="sync"`。真实 WebView 选择 Thread 后，
      当前动作与第二个相同动作均执行，最终 checkpoint 为 1 个服务端 grant、0 个 pending
      action、0 个 interrupt，Workspace 精确新增两行。
- [ ] 真实模型没有提供可安全重复的多 action/parallel action acceptance；该项仅由
      deterministic browser/backend tests 覆盖。

## Restart and durability boundary

- [x] 留有真实 pending approval 时关闭窗口并重启 Tauri；重启前后使用同一临时
      Agent state/config boundary，没有创建新的验收目录来冒充恢复。窗口关闭后
      目标端口与 repo-owned Tauri/Agent/Next process count 为 0。
- [x] 2026-09-13 follow-up 修复了重启后 UI 空白：`useStreamRuntime` 的 inline
      `defaultHeaders` 每次 Ready runtime rerender 都创建新对象，按官方 controller
      dependency 语义重建 LangGraph Client/StreamController 并丢失已 hydrate 的显示状态。
      headers 按 access token memoize 后，重启并打开原 Thread 立即恢复 transcript 与同一
      pending card；对应 RED/GREEN regression 为 `MyAssistant.test.tsx` 5/5。
- [x] follow-up 使用同一个唯一 Agent 状态目录；正常关闭日志明确出现
      `Stopping dev persistence flush loop` 与 `flush loop exiting`。重启后的 `/state`
      为 200、checkpoint 存在、pending interrupt 可见；未读取、复制、清空或覆盖仓库内
      `.langgraph_api`。
- [x] 恢复后直接提交 approval（没有先点击“恢复远程工作”）成功重连原 generation 1；
      Workspace 只有一条 completed lease 和一个 generation 记录，没有 replacement generation。
      “恢复远程工作”会先终结 interrupted lease，随后旧 approval 按设计以
      `SANDBOX_SESSION_LOST` fail closed，因此它不是 approval resume 的前置步骤。
- [x] 在真实 WebView 同一事件循环连续触发两次“允许一次”，随后第二个业务动作仍单独
      待批；拒绝第二项后总计恰好 3 个 success run（initial + once + deny），Workspace
      只新增 1 行。该验收未注入生产 delay hook，也未调用私有 runtime API。

## Cleanup and final gate

- [x] 关闭 Tauri 后，`3000`、`3001`、`2024`、`50061`、`9223` 无 listener；本轮
      拥有的 Tauri/Agent/Next child process count 为 0。并发存在的 API pytest
      process 属于用户工作区的其他任务，未被读取或终止，不计为本轮 residue。窗口
      关闭触发的 pnpm 外层退出码 `4294967295` 已记录为限制，而非成功 shutdown 证据。
- [x] post-check 后仅删除本次 run 的 exact disposable database/container、API data
      directory 和三个 owner-marked temporary Workspace，以及临时 Agent state
      directory；全部确认不存在。再次确认仓库 `.langgraph_api` 仍存在但未读取、未写入。
- [x] **Final gate：Phase 6 于 2026-09-14 按受控生命周期边界完成。** Ask deny/once/thread、跨受控进程重启的
      pending-card hydration、same-generation resume 与 real duplicate acceptance
      均已有真实 Tauri WebView 证据。任意硬杀/主机崩溃时，本地开发
      in-memory runtime 的 10 秒后台 file flush 不能提供“最后一次 checkpoint 必不丢”的
      crash guarantee；该保证已移入独立的 production-persistence 范围，不再作为 Phase 6
      blocker，也不能用受控 shutdown 证据冒充。

## Related non-WebView evidence

- [x] Agent full suite：`486 passed, 40 skipped, 1 warning`；隔离 PostgreSQL/
      Agent HTTP matrix：`26 passed, 1 warning`；这些结果覆盖严格 response、
      restart/race/grant/reconnect contract，但不是本清单的 WebView completion。
- [x] Approval browser suite：standard `25 passed`、browser-mode `14 passed`、
      public compatibility `6 passed`；real offline E2B approval `1 passed`，
      real reviewer `1 passed`。Store-seam fault tests 也不等于整进程 crash proof。

## 2026-09-13 follow-up evidence

- [x] Branch `005-desktop-agent-product`，记录时 HEAD `42a499a1f189`；全程当前会话、
      当前分支，无 subagent/worktree/stage/commit/reset/clean/merge/push。
- [x] `langgraph-api` 从锁内 `0.10.0` 升至 `0.14.0`，兼容当前
      `langgraph-cli 0.4.31`；升级本身没有为 protocol-v2 `input.respond` 增加 durability，
      因而 durability 仍由 Agent-owned resume boundary 落到官方 runs contract。
- [x] 最终完整 Agent suite：`488 passed, 40 skipped, 1 warning`；Desktop Jest
      `71 suites / 275 tests`、standard Playwright `27/27`、browser-mode `15/15`、
      compatibility `6/6`；Tauri fmt/Clippy/test/check 全绿（lib 42 passed、1 ignored）。
- [x] Tauri checkpoint 完成态为 6 messages、0 tasks、0 interrupts、1 Thread grant、
      0 pending actions；两次 Thread-grant action 的文件为 18 bytes/2 lines，快速重复
      follow-up 完成后为 27 bytes/3 lines。这里记录内容计数与 hash 级事实，不记录 token、
      sandbox id、数据库凭据或宿主 Workspace 规范路径。
- [x] 最终正常关闭再次出现 persistence flush/exit；`3000/3001/2024/50061/9223`
      listener 为 0。3 个精确测试数据库、1 个专用容器以及 6 个已核对位于 `%TEMP%`
      且以 `opendesign-phase6-` 开头的目录均已删除；post-check 为 0 个残留目标。
