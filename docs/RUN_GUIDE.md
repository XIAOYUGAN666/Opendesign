# OpenDesign 启动说明

本指南用于帮助新同事在本机启动 OpenDesign（Web 模式与 Tauri 桌面模式）。

## 1. 环境要求

- Windows 10/11
- Node.js 18+
- Python 3.11+
- Rust（包含 cargo）
- Visual Studio Build Tools 2022（包含 C++ 工具链和 Windows SDK）

推荐安装项：

- 工作负载：使用 C++ 的桌面开发
- 组件：MSVC v143 x64/x86、Windows 10/11 SDK

## 2. 首次安装依赖

在仓库根目录执行：

```powershell
npm install
```

在 backend 目录执行：

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

## 3. 启动后端（FastAPI）

在 backend 目录执行：

```powershell
.\.venv\Scripts\uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

健康检查：

- 浏览器打开：http://127.0.0.1:8000/health
- 返回 `{"status":"ok"}` 代表后端正常。

## 4. 启动前端（Web 模式）

在仓库根目录执行：

```powershell
npm run dev
```

默认开发地址（Vite）：

- http://localhost:1420

## 5. 启动 Tauri 桌面模式

### 方案 A（推荐）

直接运行仓库内脚本（已自动注入 VS 开发环境和 cargo）：

```powershell
scripts\run-tauri-dev.cmd
```

### 方案 B（手动）

```cmd
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64
set PATH=%USERPROFILE%\.cargo\bin;%PATH%
cd /d <你的仓库路径>
npm run tauri dev
```

说明：

- 脚本 `scripts/run-tauri-dev.cmd` 当前写死仓库目录为 `D:\AI\Opendesign`。
- 如果你本地目录不同，请修改该脚本中的 `cd /d` 行。

## 6. RFEM MCP（可选，真实分析模式）

当前后端 RFEM 客户端默认走真实 MCP 通道（`RFEM_MCP_MODE=real`）。

如果你本机已安装 RFEM 6.13，可在 RFEM 安装目录启动 MCP Server：

```powershell
cd "D:\APP\Dlubal\Dlubal\RFEM 6.13\bin"
.\python.exe -m rfem_mcp_server
```

默认端点：

- http://127.0.0.1:8000/mcp

若仅做本地功能联调、不依赖真实 RFEM，可临时改为桩模式：

```powershell
$env:RFEM_MCP_MODE="stub"
```

## 7. 常见问题

### 7.1 tauri dev 报 link.exe not found

原因：MSVC 工具链未安装或未进入开发者命令环境。

处理：

1. 在 Visual Studio Installer 中为 Build Tools 补齐 C++ 工作负载。
2. 用 `scripts\run-tauri-dev.cmd` 启动。

### 7.2 tauri dev 报 Port 1420 is already in use

原因：上一次 Vite 进程残留。

处理：结束占用端口进程后重试。

### 7.3 后端测试

在 backend 目录执行：

```powershell
.\.venv\Scripts\python -m pytest -q
```

---

如需发布版打包，请在桌面模式可稳定启动后，再补充 sidecar 二进制打包流程（当前以开发联调为主）。
