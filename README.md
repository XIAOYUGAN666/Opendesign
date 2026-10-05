# OpenDesign

OpenDesign 是本地优先的智能体工作台，把工程师的意图转化为在工程软件中可审查、可恢复、可验证的操作与结果。

项目正在积极开发中。当前以结构工程的 RFEM 为验证垂直领域，长期方向是可复用的工程领域工作台。聊天路径和各本地运行单元已经存在，但由 Desktop 管理的运行时集成与独立 Windows 发行版尚未完成。

## 当前运行单元

- Desktop Host 提供工作台界面和本地进程控制面。
- Agent Server 负责任务执行、Runtime Context、工具选择、状态及 approval/resume 行为。
- 签名插件中的 MCP Provider 适配真实工程软件；当前唯一实现的 Provider 是 Dlubal RFEM。

## 开始开发

先阅读[开发环境](docs/development/setup.md)，再按[测试矩阵](docs/development/testing.md)验证所修改的单元。当前是多进程本地开发环境；实际执行的路径可能需要 RFEM 和模型凭据。

## 项目导览

- [产品](docs/product.md)：服务对象、目标价值与明确的非目标。
- [当前状态](docs/status.md)：有代码、配置和测试支撑的能力成熟度与已知限制。
- [当前架构](docs/architecture/overview.md)：运行时边界、通信方式和状态所有权。
- [目标架构](docs/architecture/target-architecture.md)：经接受的长期系统形态；不代表当前已经实现。
- [开发环境](docs/development/setup.md)：前置条件、环境和启动方法。
- [测试](docs/development/testing.md)：规范验证命令和最近审计快照。
- [文档治理](docs/governance.md)：事实源、文档类型、更新触发条件和淘汰规则。
- [文档地图](docs/README.md)：所有长期文档及其更新规则。
