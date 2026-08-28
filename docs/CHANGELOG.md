# Changelog

本文件仅记录尚未发布、会影响用户使用或运维判断的显著变化。历史实现过程、内部重构和已过期计划应留在 Git 历史中。

## Unreleased

### Changed

- 文档体系重构为中文优先的长期事实源：产品、当前状态、架构、开发操作与路线图互相分离。
- OpenDesign 的产品定位明确为工程垂直领域通用智能体工作台；RFEM 是首个验证领域，不是产品边界。

### Added

- 新增文档治理检查：验证长期文档登记、内部链接、状态标签、AGENTS 指令链大小和未跟踪的 Graphify 缓存。

### Fixed

- 文档明确区分已接通的 Desktop 聊天路径与尚未接通的 Tauri lifecycle control plane，避免把目标能力表述为已完成。
