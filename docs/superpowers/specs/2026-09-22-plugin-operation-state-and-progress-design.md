# 插件安装状态与进度设计

## 目标

Rhino 与 Dlubal RFEM 的安装、更新任务由 Tauri PluginManager 统一托管。任务状态不属于详情页，React 只保存 Host 状态的展示投影，因此页面切换不会丢失阶段、字节进度或终态结果。

## 权威边界

- Tauri `PluginManager` 是 operation 的唯一事实源，负责任务生命周期、取消、持久化和重启恢复。
- Tauri Command 用于创建、查询和取消 operation；`plugin-operation` 事件只传递完整的小型状态快照。
- 根级 `PluginRuntimeProvider` 只维护插件快照与 operation 投影，并按 `revision` 丢弃旧事件。
- 详情页只负责展示和发起 typed action，不拥有安装事实状态。

## 恢复与安全

每个 operation 写入 `app-data/plugins/operations/<operation-id>.json`，通过现有校验快照机制提交。启动时先恢复 Installer journal，再恢复 operation records：已精确提交的目标 release 变为 `succeeded/completed`，其余活动任务变为 `failed/operationInterrupted`，并清理下载临时文件与 staging。损坏记录 fail closed，不激活任何制品。

## 进度语义

下载阶段使用签名目录的 `archive_length` 与实际写入字节；解压、校验、发布、激活和 reconcile 阶段使用不确定 Progress 与 Spinner，不伪造百分比。取消请求先设置 `cancelRequested`，只有后台任务真正退出后才进入 `cancelled`。

## 非目标

不引入断点续传、新状态管理依赖或新的 Tauri ACL；不改变 Agent attachment、Provider 工具契约、Rhino 启动权和 RFEM/Rhino 工程软件行为。
