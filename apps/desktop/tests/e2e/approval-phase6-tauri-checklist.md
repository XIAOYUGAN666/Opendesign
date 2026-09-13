# Phase 6 real Tauri Approval Card checklist

> Status: **部分通过 / Phase 6 保持 Open**。本记录只写本次真实 Tauri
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
- [x] Project 创建所需的 Windows native folder picker 由 PowerShell UIAutomation
      自动填写精确临时目录并确认；不是 Computer Use 证据。其余 WebView 操作由
      Tauri MCP 自动执行。

## Ask presentation and actions

- [x] Ask profile 下真实 Project Thread 显示了待确认区域、离线 E2B 说明、
      安全的 `/workspace` 相对命令摘要，以及“拒绝 / 在本对话中允许 / 允许一次”
      三类操作。没有显示 token、sandbox id、数据库 URL 或宿主机 raw path。
- [x] 在待审批 Thread 切换到“新对话”后，该 Thread 没有显示 approval card，
      Composer 仍因未选择 Project 而不可发送；切回原 Thread 后原 card 重新可见。
      这证明了当前 Thread 过滤和同进程 rehydration 的局部行为。
- [x] 选择“拒绝”后 card 消失且没有产生 Workspace output；host-side 临时
      Workspace 只保留 owner marker 与 `input.txt`，目标 output 不存在。后续由
      该 unresolved 状态触发的审批也逐项拒绝，未观察到越权写入。
- [x] 在新鲜 Thread 选择“允许一次”后，真实离线 E2B 写入一次精确结果：
      `output.txt` 为 `42\n`、大小 3 bytes；UI 回复“已完成”。host-side 检查
      确认 input/output 均在 owner-marked temporary Workspace 内，未出现无关文件。
- [ ] Thread grant 未通过：选中“在本对话中允许：仅在本对话的当前离线执行上下文
      中允许这一精确操作”后，UI 长时间停留在“正在提交审批决定…”，没有确认
      grant checkpoint，也没有产生目标文件。因此不能宣称 Thread grant 成功。
- [ ] 真实模型没有提供可安全重复的多 action/parallel action acceptance；该项仅由
      deterministic browser/backend tests 覆盖。

## Restart and durability boundary

- [x] 留有真实 pending approval 时关闭窗口并重启 Tauri；重启前后使用同一临时
      Agent state/config boundary，没有创建新的验收目录来冒充恢复。窗口关闭后
      目标端口与 repo-owned Tauri/Agent/Next process count 为 0。
- [ ] 重启后 sidebar 能看到历史 Thread，但打开原 Thread 没有恢复 transcript 或
      approval card；Composer 没有回到同一 pending decision。对同一 run 的 safe
      `/threads/{id}` metadata/value snapshot 仍可见，而 `/state`/history UI 读取
      为空，说明当前 in-memory operation record 与 checkpoint hydration 不一致。
- [ ] 临时 Agent `.langgraph_api` 中没有观察到本次图运行新增的可恢复 checkpoint
      payload；因此没有把 operation file 的存在误判成 durable checkpoint。未触碰
      仓库内 `.langgraph_api`。
- [ ] 由于 pending card 未在重启后恢复，不能证明“同一 offline generation
      reconnect、零新建 generation、同一 interrupt id resume”。跨进程 HTTP/Agent
      26-case matrix 的 restart 通过仍保留为独立证据，不能替代本项。
- [ ] 本轮未将生产 delay hook 或私有 API 注入用于制造 double-click race；real
      Tauri rapid duplicate acceptance 未宣称通过。

## Cleanup and final gate

- [x] 关闭 Tauri 后，`3000`、`3001`、`2024`、`50061`、`9223` 无 listener；本轮
      拥有的 Tauri/Agent/Next child process count 为 0。并发存在的 API pytest
      process 属于用户工作区的其他任务，未被读取或终止，不计为本轮 residue。窗口
      关闭触发的 pnpm 外层退出码 `4294967295` 已记录为限制，而非成功 shutdown 证据。
- [x] post-check 后仅删除本次 run 的 exact disposable database/container、API data
      directory 和三个 owner-marked temporary Workspace，以及临时 Agent state
      directory；全部确认不存在。再次确认仓库 `.langgraph_api` 仍存在但未读取、未写入。
- [ ] **Final gate：Phase 6 保持 Open。** Ask deny/once 的真实 WebView 证据通过，
      但 Thread grant、跨进程 pending-card hydration、same-generation resume 与
      real duplicate acceptance 缺少通过证据；Task 13/14 不得标记完成。

## Related non-WebView evidence

- [x] Agent full suite：`486 passed, 40 skipped, 1 warning`；隔离 PostgreSQL/
      Agent HTTP matrix：`26 passed, 1 warning`；这些结果覆盖严格 response、
      restart/race/grant/reconnect contract，但不是本清单的 WebView completion。
- [x] Approval browser suite：standard `25 passed`、browser-mode `14 passed`、
      public compatibility `6 passed`；real offline E2B approval `1 passed`，
      real reviewer `1 passed`。Store-seam fault tests 也不等于整进程 crash proof。
