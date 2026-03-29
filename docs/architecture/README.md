# Architecture

本目录用于保存系统架构相关文档，聚焦“系统如何设计与运行”。

当前文档：

- `overview.md`：系统总览与边界
- `backend.md`：后端架构
- `frontend-web.md`：Web 前端细化
- `frontend-tauri.md`：Desktop 壳层架构
- `tech-stack.md`：技术栈说明
- `project-structure.md`：项目目录结构说明

维护建议：

1. 改动模块边界、通信协议、目录结构时同步更新。
2. 架构级取舍同步写入 `../decisions/`。
3. 重要里程碑变更应同步到对应规范文档（如 `specs/` 与 `docs/CHANGELOG.md`）。
