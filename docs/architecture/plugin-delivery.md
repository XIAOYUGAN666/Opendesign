# 官方插件交付

OpenDesign 从唯一官方市场安装经发行签名授权的 portable 包。RFEM、Rhino 和其他软件的检测、依赖、连接及组件清理归各自的插件包。源码和制品发行在独立 [opendesign-plugins](https://github.com/XIAOYUGAN666/opendesign-plugins) 仓库。主程序从市场下载制品，运行时无需插件仓库 checkout。

## 职责与寿命

- **Agent Server** 拥有市场、版本缓存、安装操作、普通配置、启用和审批偏好、Skills 与 Thread 的 MCP 会话。安装入口验证发行签名、归档摘要、文件清单和包声明，再提交版本。签名脚本以短生命周期子进程执行，用版本化 JSONL 返回进度、选项和结果。包返回候选项后退出。用户选定后通过新进程继续同一操作。
- **Desktop Frontend** 在现有目录、详情与设置弹窗提交用户操作，使用认证 Agent HTTP。加号改全局启用偏好，`@` 引用插件，`/` 可选技能，`/mcp` 读取当前 Thread 已有状态。
- **Tauri Core** 保留固定 Agent/API 生命周期和 Windows Credential Manager 的窄写入入口。签名槽位由 Agent 校验。前端获取凭据是否已保存，密钥不进入普通 Agent HTTP 或模型上下文。
- **插件包** 声明本地 stdio 或远程 HTTPS MCP、设置和随包技能。依赖、原生组件和诊断逻辑封装在对应制品中。远程 OAuth 在本机 Agent 与服务商之间完成。

首次启用回执、本机组件准备和当前 Thread MCP 就绪各自表示不同阶段。普通开关只提交偏好。安装步骤失败时继续原设置操作，首次启用失败时只重试保存偏好。更新和卸载在插件页直接开始；旧 Run 的工具如果在派发前失效，返回常规工具错误。卸载清除包缓存、偏好、凭据和私有数据，外部组件仅清理由该安装独占且能确认归属的部分。

## Run 与审批

插件设置沿用详情弹窗。签名包可通过 `setup.diagnostics` 声明保存后执行的 `diagnose` 步骤，通过 `setup.credentialSlots` 为普通权限的 `prepare` 或 `diagnose` 绑定一个已声明槽位。Agent Server 用一次性匿名管道交付该凭据。组件准备脚本可取消，从同一安装操作继续时先核对已执行的步骤。首次启用失败后的重试直接保存偏好。

Windows 上已派发的调用可以继续使用原文件。卸载清除安装记录和偏好，并为重装分配新的缓存及私有数据路径。Agent Server 持久记录待清理路径，文件释放后自动清理，应用重启后继续。

创建或恢复 Thread 时后台准备 MCP。普通消息使用已就绪的能力，显式引用插件时可等所引用包的已启用 Server。Run 冻结偏好版本、Skill 内容和工具合同。审批恢复使用原进程的 Run scope，派发前核对当前插件版本和工具合同。进程重启后历史仍可读，原审批失效。

## 验证

设计决策见 [ADR 0019](adr/0019-use-agent-owned-plugin-runtime.md)，测试实况和正式市场状态见[当前状态](../status.md)与[实施计划](../superpowers/plans/2026-11-14-codex-style-plugin-runtime.md)。独立包回归、真实 Tauri WebView、真实软件工具调用及正式市场分发分别记录。
