# Claude 对齐工具审批视觉基线

记录日期：2026-07-19

本文件只记录 Anthropic 当日公开帮助文档可验证的产品行为，以及 OpenDesign 自己的实现取舍；未访问 Claude Desktop 私有源码、遥测或未授权截图，也不复制 Anthropic 视觉资产。

公开来源：

- [Get started with Claude Cowork](https://support.claude.com/en/articles/13345190-get-started-with-claude-cowork)
- [Claude Cowork architecture overview](https://support.claude.com/en/articles/14479288-claude-cowork-architecture-overview)
- [Claude in Chrome permissions guide](https://support.claude.com/en/articles/12902446-claude-in-chrome-permissions-guide)

## 1. Composer mode trigger/menu

Claude Cowork 的公开说明定义三种会话级模式：逐次确认、自动审查的 Auto、以及跳过普通审批的 Skip。Auto 在每项动作前后台审查，持续遇到拦截会回到逐次询问；Skip 不再进行自动检查。公开文档确认该选择发生在消息输入区域，但没有为所有 Claude Desktop 版本承诺固定像素尺寸或控件间距。

OpenDesign 将模式触发器放在 `+` 附件按钮右侧、搜索按钮左侧，固定顺序为 `Manual / Auto / Skip`。选择器在 Run、待审批中断期间禁用；输入文本本身保持可编辑。

## 2. Single approval card

公开资料描述单次请求可被 Allow/Decline，并允许持久化 “Always allow” 权限；它没有公开一个可复刻的 Desktop 卡片 DOM 或视觉规格。Claude 的公开安全说明还表明，即使处于更宽松模式，一些敏感操作仍需要显式权限。

OpenDesign 的单卡紧贴 Composer 上方，按视觉与键盘顺序提供四个动作：`Deny`、`Allow once`、`Allow for this task`、`Allow for all tasks`。参数只读、脱敏，长对象和 RFEM 脚本默认折叠；修改参数必须拒绝后由用户向 Agent 说明调整方向。

## 3. Multiple stacked cards

Claude 公开文档说明可持续监控任务并在需要时回答问题，但未公开多工具审批卡的具体堆叠或批量提交 UI。

OpenDesign 采用紧凑的纵向卡片堆叠。每个待审批工具必须逐项决定；最后一项决定后，前端只提交一次完整 LangGraph `Command.resume` decision 映射。没有 “Allow all pending” 或 “Deny all pending” 按钮。

## 4. Connector per-tool permission row

Claude Cowork 公开列出了连接器工具权限三态：`Always allow`、`Needs approval`、`Blocked`。公开架构资料还说明组织可以关闭持久化 always-allow，从而要求每次权限门控调用重新审批。

OpenDesign 以本地连接器页的一行一个原生工具呈现 `始终允许 / 询问 / 阻止` 分段单选组：标题、原生名、单行描述和只读/写入/破坏性标签在左，三态在右。`Block` 行保持可见但降低强调；单选组支持左右/上下方向键并立即保存。

## 5. Auto status record

Claude 公开说明 Auto 会后台审查动作，阻止时会寻找安全替代路径或暂停询问；这意味着“自动审批结果”与“工具实际执行结果”是不同信息。

OpenDesign 在 Tool UI 中以次级简短状态记录 Auto/Skip 的自动允许或拦截，同时仍由真实 MCP 成功、失败、拒绝或取消状态决定执行结果展示。不会把自动允许错误显示成工具成功。

## 6. OpenDesign differences required by this spec

- OpenDesign 是 Windows 桌面工程应用：本地 FastMCP 工具可被 Tauri 隐藏，但审批策略、最终门禁和 Store 均由 Agent Server 持有。
- OpenDesign 对 `Block` 同时执行 Store 最终门禁与 FastMCP 可见性重放；后者只是降低暴露面，不是唯一安全控制。
- OpenDesign 只接受官方 HITL 的 `approve` / `reject`；不在审批卡提供编辑动作。
- OpenDesign 使用稳定 connector instance ID 和原生工具名保存策略，卸载后清理旧 ID 的策略；新安装不会继承旧实例权限。
- 公开 Claude 文档没有给出可合法复制的卡片像素、字体、图标或私有交互细节，因此本实现只对齐信息层级、动作范围、持久化语义和可访问性，而非逐像素仿制。
