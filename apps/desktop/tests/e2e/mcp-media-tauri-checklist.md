# MCP 图片与 Rhino 原生验收清单

状态：本轮未执行。标准浏览器与合成 MCP 结果只证明确定性 UI/Agent 链路，不证明真实 Provider 识图或 Rhino 连接。

## 隔离与证据记录

- 使用一次性测试 Thread 和可丢弃 Rhino 文档；确认没有在运行中的用户工程文件上执行建模或写入操作。
- 记录 Desktop/Agent commit、Composer 模型、Rhino connector 发布版本、模型/connector 配置是否可用，以及开始和结束时间。不得记录 API key、原始 base64 或不必要的本地绝对路径。
- 保留用户可审查的聊天截图和无敏感信息的工具调用/结果状态；对每次结论注明它来自 UI、Agent checkpoint、Provider 回复或 Rhino 窗口。

## 实际操作

- 在 Windows Tauri WebView 打开一个 Rhino 测试视图，要求模型调用只读 viewport capture 工具并描述视图中实际存在的对象、位置或颜色。确认工具结果显示图片预览，模型说明与 Rhino 视图一致。
- 关闭并重新打开同一 Thread；确认历史工具仍能预览图片，UI 没有输出完整 base64。
- 再运行一次可控图片交付失败案例。确认工具状态显示失败和明确交付原因、原图仍可查看，随后 Agent 能调用另一只读工具并给出回复；确认没有重新执行已完成的 capture。
- 用另一种支持的模型重新发起一次只读 capture，确认模型选择在新请求生效，旧工具结果及错误仍属于原调用。
- 对错误文本、图片预览、放大、Escape 返回焦点、窄窗口和浅/深主题做可见检查。若无法安全触发 provider 交付失败，记录为未执行，不人为伪造真实 Provider 错误。

## 结果

- Provider/模型：未执行。
- Tauri WebView：未执行。
- Rhino 真实视图识图：未执行。
- 失败后继续与历史重开：未执行。
- 限制或环境问题：待原生验收时填写。
