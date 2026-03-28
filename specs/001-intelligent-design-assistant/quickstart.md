# Quickstart Guide: OpenDesign 木结构设计助手 (MVP)

## 快速启动开发环境

### 前置要求
1. 安装 Dlubal RFEM 6 (v6.13+) 并确保授权有效。
2. 安装 Node.js 18+ 和 Rust 工具链。
3. 安装 Python 3.11+。

### 1. 启动 RFEM MCP Server
1. 打开 RFEM 6 桌面软件
2. 在设置中开启 "MCP Server" 或 "XML-RPC Server" 功能，记下监听端口（默认通常为 8081）

### 2. 初始化后端 (FastAPI + LangGraph)
```bash
cd backend
python -m venv venv
source venv/Scripts/activate # Windows
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env，填入 OPENAI_API_KEY 和 NEO4J_URI
uvicorn app.main:app --reload --port 8008
```

### 3. 初始化前端与桌面壳 (Tauri + React)
```bash
cd src-tauri/.. # Repo root
npm install
npm run tauri dev
```
前端将热加载并建立与 `ws://localhost:8008/ws/chat` 的连接，此时即可在桌面窗口中发送自然语言测试指令。

### 4. 开发阶段测试策略（允许 Mock）

在功能开发中可以先用 Mock 数据完成接口联调与 UI 验证，以提升迭代速度。

### 5. 最终阶段验收策略（必须真实 E2E）

在任务标记完成之前，必须执行真实依赖与真实数据的端到端跑通：

1. 切换到真实依赖（例如 RFEM MCP real 模式）。
2. 执行完整用户链路并确认结果可复现。
3. 保留验收记录（命令、输入、输出摘要与异常处理结果）。
4. 仅当真实链路稳定通过时，才可认定为生产可落地成果。
