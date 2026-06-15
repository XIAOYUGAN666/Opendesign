# 管理员前端模块

负责人：OpenDesign Team
状态：使用中
最后更新：2026-06-15

本模块提供本机管理员工作台，其中知识库页面负责来源管理、解析任务、检索测试和默认参数配置。

## 目录职责

- `pages/AdminPage.tsx`：管理员首页。
- `pages/KnowledgeAdminPage.tsx`：知识库页面入口。
- `knowledge/`：知识库工作台组件、类型、桌面文件选择和 API。
- `api.ts`：聊天页面使用的知识库状态和会话能力接口。

## API 地址

管理 API 地址按以下顺序解析：

1. `VITE_OPENDESIGN_ADMIN_API_URL`
2. `VITE_LANGGRAPH_API_URL`
3. `http://127.0.0.1:2024`

## 本机角色检查

`src/main.tsx` 仅在以下条件满足时渲染 `/admin*` 页面：

```js
localStorage.getItem("app_role") === "admin"
```

这只是本机工作台的页面入口检查，不是生产环境身份认证。

## 当前后端接口

- `/api/admin/knowledge/sources`
- `/api/admin/knowledge/files/upload`
- `/api/admin/knowledge/files/import-paths`
- `/api/admin/knowledge/directories`
- `/api/admin/knowledge/urls`
- `/api/admin/knowledge/jobs`
- `/api/admin/knowledge/logs`
- `/api/admin/knowledge/config`
- `/api/admin/knowledge/retrieval-test`
- `/api/admin/knowledge/status`
- `/api/threads/{thread_id}/capabilities`
