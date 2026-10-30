# 分类工具 UI 原生验收

状态：Windows Tauri WebView 与真实 RFEM/Rhino 联合验收未执行。2026-10-30 环境检查未发现运行中的 OpenDesign 原生窗口；浏览器官方 Runtime 和真实 E2B 合成文件分别验证，不互相代替。

## 验收范围

- 使用一次性 Thread，记录当前代码、Windows 缩放、主题及 connector 版本；不记录 credential 或不必要本地路径。
- 在真实 WebView 展开命令、文件、查询、编辑、知识、计划、Task、MCP 和未知调用，核对已确认的中性色面板、输入与结果、复制、键盘和长内容滚动。100%/125%/150% 缩放及窄窗口分别检查。
- 运行中核对组和行同时 shimmer；减少运动时文字可见、动画停止。手动开闭跨 source 封口、审批恢复与外层折叠保持。断流历史不能持续假运行。
- 使用可丢弃沙箱文件验证 diff 刷新回放、连续编辑各自差异；差异不代表本机项目写回。审批仍只有一个决定入口，只读子会话无允许/拒绝动作。
- RFEM/Rhino 仅在用户明确授权的测试文档进行只读信息/视图读取，确认通用 MCP 类型图标、原生标题、双区参数/返回、媒体放大与失败反馈。禁止为验收 UI 修改正在使用的工程文档。

## 当前证据边界

- 产品浏览器：由 `tool-activity.spec.ts` 和其截图验证。
- 真实 E2B：由 `tests/live/test_file_change_capture.py` 验证完整前后像与冲突降级；权限/checkpoint 由独立集成测试验证。
- Windows WebView、缩放和真实工程 connector 调用：未执行，不计为通过。
