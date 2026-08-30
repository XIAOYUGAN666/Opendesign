# Changelog

本文件仅记录尚未发布、会影响用户使用或运维判断的显著变化。历史实现过程、内部重构和已过期计划应留在 Git 历史中。

## Unreleased

### Changed

- 文档体系重构为中文优先的长期事实源：产品、当前状态、架构、开发操作与路线图互相分离。
- OpenDesign 的产品定位明确为工程垂直领域通用智能体工作台；RFEM 是首个验证领域，不是产品边界。
- Workbench MVP 已形成唯一 `/workbench` Route：AppShell 提供 PrimarySidebar 与 RouteViewport，页面组合 assistant-ui 对话和可选的空 ArtifactPane。
- Desktop 开发启动改为由 Tauri-owned Agent Server lifecycle 自动启动、等待 readiness、报告安全状态并在退出时清理；模型与 Agent 配置仍由各自本地配置文件拥有。

### Added

- 新增文档治理检查：验证长期文档登记、内部链接、状态标签、AGENTS 指令链大小和未跟踪的 Graphify 缓存。
- 新增 assistant-ui LangChain React runtime 接入、Agent Server thread persistence/recovery 验证，以及 deterministic Workbench Playwright E2E。

### Fixed

- 文档明确区分已接通的 Desktop 聊天路径与尚未接通的 Tauri lifecycle control plane，避免把目标能力表述为已完成。
- 文档已校正为当前事实：ArtifactPane 仍为空框架，Settings/Plugins/Projects、完整 tool/approval UI、真实 model/Tauri smoke 和 production packaging 仍未完成。
