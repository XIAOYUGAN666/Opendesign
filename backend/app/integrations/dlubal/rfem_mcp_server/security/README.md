# RFEM MCP Security

**职责：** RFEM MCP Server 层面的认证、授权辅助和脚本沙箱，保护本地 RFEM 操作入口。

**禁止：** 不替代 OpenDesign 平台级用户权限，不保存租户角色，不实现产品侧 API Key 管理。

**依赖：** 可依赖 MCP Server 配置、基础安全库和 `app.platform` 中无业务含义的安全基础设施。

**启用条件：** MCP Server 需要校验调用方、限制脚本能力或隔离危险操作时使用。

