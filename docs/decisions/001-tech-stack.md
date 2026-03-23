# ADR-001: 技术栈选型

**日期**：2026-03-21  
**状态**：✅ 已接受

---

## 背景

需要开发一款基于 LangChain/LangGraph 的 Windows 生产级桌面 AI 对话应用。需要选择合适的前端框架、桌面框架、前后端通信方式和打包方案。

## 决策

| 方面 | 选择 | 备选方案 |
|------|------|---------|
| 桌面框架 | **Tauri v2** | Electron, PyQt |
| 前端框架 | **React + TypeScript** | Vue, Svelte |
| UI 组件库 | **Ant Design 5.x** | Shadcn/UI, MUI |
| 状态管理 | **Zustand** | Redux Toolkit, Jotai |
| 后端框架 | **FastAPI** | Flask, Django |
| AI 框架 | **LangChain + LangGraph** | — |
| 前后端通信 | **WebSocket + REST API** | SSE, gRPC |
| Python 打包 | **PyInstaller** | Nuitka |

## 理由

### Tauri v2 > Electron
- 安装包体积：~10MB vs ~150MB+
- 内存占用更低
- Rust 核心更安全
- Tauri v2 已稳定发布

### React > Vue/Svelte
- 生态最成熟，Ant Design 支持最好
- TypeScript 支持最完善
- 社区资源丰富，AI 辅助开发时生成代码质量更高

### Ant Design > Shadcn/UI
- 开箱即用，组件丰富
- 中文文档完善
- 不需要额外配置 TailwindCSS

### WebSocket > SSE
- 支持双向通信（用户发送 + AI 流式回复）
- LangGraph 的 `astream_events` 天然适合 WebSocket 推送

### PyInstaller > Nuitka
- 配置更简单，社区资源多
- Nuitka 编译慢，初期不需要极致性能

## 代价

- Tauri 需要 Rust 工具链（但开发者无需写 Rust 代码，模板即可）
- PyInstaller 打包的 exe 启动稍慢（~2-3 秒）
- Zustand 在极复杂状态下不如 Redux 灵活（当前需求足够）

## 相关文档

- [PLAN.md](../PLAN.md) — 完整开发计划
- [architecture/overview.md](../architecture/overview.md) — 架构概览
