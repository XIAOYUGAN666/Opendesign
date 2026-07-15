# Windows 桌面应用目录结构与开发方式

> 调研时间：2026-07-15。本文只引用 Microsoft、Tauri、Electron、Electron Forge 及其官方仓库的一手资料。

## 先说结论

Windows 桌面应用没有统一的标准目录。目录取决于 UI 框架、语言、进程模型和发布方式。官方空白模板通常很扁平；项目变大后，团队才会继续拆出页面、业务、数据、系统能力、测试和安装发布目录。

还要区分两种“目录”：

- 源码目录：开发者维护的项目、测试、资源、脚本和打包配置。
- 安装目录：构建后交付的 EXE、DLL、静态资源、运行时和卸载信息。MSIX 包还包含清单，并由 Windows 管理安装位置和包身份。[Microsoft：Windows 应用打包与部署](https://learn.microsoft.com/en-us/windows/win32/appxpkg/appx-portal)

## 各种技术栈共有的分层

一个稍具规模的桌面软件通常可以抽象为：

~~~text
MyDesktopApp/
├─ src/
│  ├─ presentation/       # 窗口、页面、组件、ViewModel
│  ├─ application/        # 用例、命令、工作流
│  ├─ domain/             # 核心模型和业务规则
│  ├─ infrastructure/     # 文件、数据库、HTTP、日志
│  └─ platform/           # Windows API、托盘、通知、进程、IPC
├─ assets/                # 图标、图片、字体、语言资源
├─ tests/                 # 单元、集成、UI/E2E 测试
├─ installer/             # MSIX、MSI、NSIS、签名与更新配置
├─ scripts/               # 开发、构建、发布脚本
├─ docs/
└─ build-or-dist/         # 生成目录，不手工维护
~~~

这是一种便于理解的通用归纳，不是某个框架强制的目录规范。小应用可以更扁平；大型应用常把进程边界和可独立测试的模块拆成独立项目。

## WinUI 3：现代 Windows 原生路线

Microsoft 当前建议新建 Windows-only 应用优先考虑 WinUI。WinUI 3 属于 Windows App SDK，支持 C# 和 C++。[Microsoft：Windows 开发常见问题](https://learn.microsoft.com/en-us/windows/apps/get-started/windows-developer-faq)

官方空白模板接近：

~~~text
MyWinUIApp/
├─ MyWinUIApp.csproj
├─ App.xaml
├─ App.xaml.cs
├─ MainWindow.xaml
├─ MainWindow.xaml.cs
├─ Assets/
├─ Package.appxmanifest
├─ bin/                   # 生成
└─ obj/                   # 生成
~~~

- App.xaml：全局颜色、样式和模板。
- App.xaml.cs：应用启动和生命周期，创建并激活窗口。
- MainWindow.xaml：声明式窗口 UI。
- MainWindow.xaml.cs：窗口的 C# code-behind。
- Assets：Logo、图片等媒体资源。
- Package.appxmanifest：发布者、图标、体系结构、能力和商店相关配置。

Microsoft 的 WinUI 教程对这些文件有逐项说明；项目变大后，官方教程也会继续加入 Views、Models、ViewModels 和 services，但这些并非空白模板强制目录。[Microsoft：WinUI Notes 项目结构](https://learn.microsoft.com/en-us/windows/apps/tutorials/winui-notes/project)

常见扩展方式：

~~~text
MyApp.sln
├─ src/
│  ├─ MyApp.Desktop/      # App、窗口、页面、资源、MSIX 清单
│  ├─ MyApp.Core/         # 业务模型和用例
│  └─ MyApp.Infrastructure/
└─ tests/
   ├─ MyApp.Core.Tests/
   └─ MyApp.UiTests/
~~~

WinUI 3 的常见开发流程是：Visual Studio 创建 Packaged 模板，编写 XAML/C#，F5 调试，Release 验证，再生成 MSIX。Single-project MSIX 可以在同一个 WinUI 项目内完成打包。[Microsoft：Single-project MSIX](https://learn.microsoft.com/en-us/windows/apps/windows-app-sdk/single-project-msix)

## WPF：成熟的 .NET Windows 路线

WPF 的最小模板与 WinUI 很像：

~~~text
MyWpfApp/
├─ MyWpfApp.csproj
├─ App.xaml
├─ App.xaml.cs
├─ MainWindow.xaml
├─ MainWindow.xaml.cs
├─ bin/                   # 生成
└─ obj/                   # 生成
~~~

App.xaml 定义应用资源和启动窗口，MainWindow.xaml 定义窗口，配套的 .xaml.cs 处理行为。当前 Microsoft 教程要求选择现代 .NET 的 “WPF Application”，不要误选旧的 “WPF Application (.NET Framework)”。[Microsoft：用 .NET 创建 WPF 应用](https://learn.microsoft.com/en-us/dotnet/desktop/wpf/get-started/create-app-visual-studio)

大型 WPF 项目常采用 MVVM，并拆成 Views、ViewModels、Models、Services、Resources/Themes 与独立测试项目。WPF 适合已有大量 .NET/WPF 资产、企业工具和成熟 Windows-only 产品；Microsoft 仍支持 WPF，并建议已有大量投入的项目可以继续使用它。[Microsoft：WPF 概览](https://learn.microsoft.com/en-us/dotnet/desktop/wpf/overview/)

## Tauri 2：Web UI + Rust 桌面宿主

Tauri 官方项目由可选的 JavaScript 前端和 src-tauri 中的 Rust/Cargo 项目组成：

~~~text
my-tauri-app/
├─ package.json
├─ index.html
├─ src/                       # HTML/CSS/JS/TS 前端
│  ├─ main.ts
│  ├─ components/
│  └─ features/
└─ src-tauri/                 # 本地高权限桌面宿主
   ├─ Cargo.toml
   ├─ Cargo.lock
   ├─ build.rs
   ├─ tauri.conf.json
   ├─ src/
   │  ├─ main.rs
   │  ├─ lib.rs
   │  ├─ commands/            # 项目扩大后常见的自定义拆分
   │  └─ services/
   ├─ capabilities/
   │  └─ default.json
   └─ icons/
~~~

其中 commands 和 services 是常见的扩展组织方式，不是官方模板强制目录。官方明确说明：tauri.conf.json 是主配置，capabilities 控制前端可调用的能力，icons 用于打包；构建时先生成前端静态文件，再编译 Rust 并将其打入应用。[Tauri：Project Structure](https://v2.tauri.app/start/project-structure/)

最重要的边界是：

~~~text
Web UI（低权限）
       │ 受控命令 / IPC
       ▼
Rust Core（文件、进程、数据库、托盘等高权限能力）
       │
       ▼
Windows / WebView2
~~~

开发时运行 tauri dev；发布时运行 tauri build。Windows 上可以生成 WiX MSI 或 NSIS setup.exe，并需要规划 WebView2、签名和更新策略。[Tauri：Windows Installer](https://v2.tauri.app/distribute/windows-installer/)

## Electron：Main + Preload + Renderer

Electron 官方的最小教程只有 package.json、main.js、preload.js、index.html 和 renderer.js。使用 Electron Forge 后，一个实际项目通常接近：

~~~text
my-electron-app/
├─ package.json
├─ forge.config.js
├─ src/
│  ├─ main/                    # Node.js 主进程、窗口、系统能力
│  │  └─ main.ts
│  ├─ preload/                 # 窄而受控的桥接 API
│  │  └─ preload.ts
│  ├─ renderer/                # Web UI
│  │  ├─ index.html
│  │  ├─ app.tsx
│  │  └─ components/
│  └─ shared/                  # IPC 类型和纯数据结构
├─ tests/
└─ out/                        # Forge 生成的应用和安装包
~~~

Electron 每个应用只有一个 main process；每个 BrowserWindow 通常有独立 renderer process。main 拥有 Node.js 和操作系统能力，renderer 按网页模型运行，preload 通过 contextBridge 暴露经过挑选的 API。[Electron：Process Model](https://www.electronjs.org/docs/latest/tutorial/process-model)

因此目录应体现安全边界：不要让 renderer 直接获得完整 Node.js 或 ipcRenderer 权限；文件、进程、窗口和更新操作放在 main，并用窄 IPC 合约调用。[Electron：Preload Scripts](https://www.electronjs.org/docs/latest/tutorial/tutorial-preload)

Electron Core 不内置完整分发工具，官方推荐 Electron Forge。npm run make 会先打包应用与 Electron binary，再由 Maker 生成安装包，输出通常在 out 目录；正式发布还应做代码签名。[Electron：Packaging Your Application](https://www.electronjs.org/docs/latest/tutorial/tutorial-packaging)

## 如何选

| 情况 | 优先了解 |
|---|---|
| 新建、只做 Windows、追求现代原生 UI | WinUI 3 |
| 维护 .NET 企业桌面软件或已有 WPF 资产 | WPF |
| 熟悉 React/Vue 等前端，又希望本地核心使用 Rust 和显式权限 | Tauri |
| 团队几乎全是 JS/TS，需要跨平台和一致 Chromium 环境 | Electron |

这不是性能排行榜。真正的决策还取决于系统集成深度、团队语言、包体、WebView/Chromium策略、更新方式、签名和长期维护能力。

## 看真实项目时重点观察什么

不要只数文件夹，应沿一次用户操作追踪：

1. 从哪个窗口、页面或组件接收事件？
2. UI 如何调用业务用例？
3. 哪层访问文件、数据库、网络和 Windows API？
4. 跨进程时 IPC 合约和权限放在哪里？
5. 错误、日志、测试如何覆盖这条路径？
6. 最后怎样构建、签名、生成安装器和更新？

两个适合研究的大型一方项目：

- VS Code：核心位于 src/vs，按 base、platform、editor、workbench、code 分层，扩展运行在独立 extension host 进程。[VS Code：Source Code Organization](https://github.com/microsoft/vscode/wiki/source-code-organization)
- PowerToys：Runner 是主可执行程序，负责托盘、模块生命周期、快捷键、更新与设置，并加载各工具模块。[PowerToys：Runner Architecture](https://github.com/microsoft/PowerToys/blob/main/doc/devdocs/core/runner.md)

## 建议的学习顺序

1. 先选一种栈，不要同时学四种。
2. 用官方脚手架创建空白程序，理解入口、窗口、资源、系统能力和生成目录。
3. 做一个小型本地笔记应用：列表、编辑、保存文件、设置、日志。
4. 再加入托盘、通知、单实例、自动更新中的一项。
5. 最后完成 Release 构建、安装器、签名和一台干净 Windows 虚拟机上的安装测试。

结合 OpenDesign 当前的技术主线，最直接的顺序是：先精读 Tauri Project Structure 和权限/进程边界，再用 Electron 的 main/preload/renderer 模型做对照，最后看 WinUI 3 理解 Windows 原生应用的 XAML、生命周期和 MSIX 体系。
