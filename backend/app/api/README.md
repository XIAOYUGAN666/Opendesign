# API Shell

**职责：** FastAPI 应用创建、路由挂载、依赖注入、异常转换、健康检查和 HTTP 层请求/响应外壳。

**禁止：** 不实现业务逻辑，不直接访问 repository，不把智能体运行细节或第三方 SDK 逻辑写在这里。

**依赖：** 只能向下依赖 `app.agent`、`app.modules` 和 `app.platform`，通过各模块公开的 router 或 service 组装能力。

**启用条件：** 已启用。新增 HTTP 接口优先放到对应 `modules/<feature>/api.py`，这里只负责统一挂载。

