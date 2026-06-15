# Workflows

**职责：** 自动化定义、触发条件、`cron_id` 映射和后台运行的业务视图。

**禁止：** 不自建线程、run、cron 执行器或 Deep Agents todo 系统。

**依赖：** 可依赖 `app.integrations.langgraph_server` 和 `app.platform`。

**启用条件：** 用户需要定时、事件触发或可复用自动化流程时实现。

