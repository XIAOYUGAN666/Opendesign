# Memory

**职责：** 用户、工作区和智能体记忆的治理、保留策略、查询、导出与删除。

**禁止：** 不重写 Deep Agents memory middleware，不保存 thread checkpoint。

**依赖：** 可依赖 LangGraph Store 适配器和 `app.platform`。

**启用条件：** 需要记忆管理 UI、合规删除或跨作用域记忆策略时实现。

