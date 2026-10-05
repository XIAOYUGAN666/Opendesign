# 插件安装状态持久化与真实进度反馈实施计划

本计划将共享插件层的安装任务改为由 Tauri Host 持有的异步 operation，并让 Rhino 与 Dlubal RFEM 详情页共享根级运行时投影。

## 实施顺序

1. 由 Rust `schemars` 生成 `HostContractV2` 与 `PluginOperationV2`，增加 `operationInterrupted`，修正 `retry_plugin` 的返回契约。
2. 增加 package-neutral operation registry：原子/校验快照、最多 32 条记录、requestId 幂等、package busy、防旧 revision 事件和启动恢复。
3. 将安装命令改为快速创建 queued operation，后台任务执行下载、解压、校验、发布、激活和 reconcile；支持真实字节进度、取消与退出清理。
4. 保留当前安装安全路径、下载代理、超时、签名源和旧 Installer journal 兼容性，并把 operation UUID 贯穿下载临时文件、staging 和 journal。
5. 在 `ApiServerProvider` 内、`MyAssistantProvider` 外挂载单例 `PluginRuntimeProvider`，全局订阅 lifecycle 与 operation 事件，页面重新挂载时按 operationId rehydrate。
6. 使用现有 shadcn/ui `Progress`、`Spinner`、`Alert`、`Badge` 组成共享 `PluginOperationProgress`，下载 determinate，其余运行阶段 indeterminate。
7. 增加 Rust、Jest、Playwright 和真实 Tauri 验收记录；更新架构、工程规范、状态文档，并运行 `graphify update .`。

## 约束

不使用 localStorage、Zustand、Redux、Tauri Store 或新增 ACL；不自动启动/关闭/重启 Rhino；不 stage、不 commit，也不覆盖工作区已有修改。
