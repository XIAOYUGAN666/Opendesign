# Conversations

**职责：** 会话产品元数据、`thread_id` 映射和会话级能力配置。

**禁止：** 不实现或复制 Agent Server threads、runs、checkpoints、streaming 和 interrupts。

**依赖：** 只能依赖 `app.integrations` 和 `app.platform`。

**启用条件：** 已启用会话能力设置；完整会话目录在接入账号和项目归属后扩展。
