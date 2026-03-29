# Quickstart：assistant-ui 生产化集成验证

## 1. 目标

在本地环境完成 assistant-ui 风格助理界面的端到端闭环验证：

1. 可发起任务并看到流式响应。
2. 可接收并展示工具执行事件。
3. 可执行失败重试（手动触发，不自动模型回退）。
4. 可验证同会话队列串行和取消当前任务。
5. 可验证附件动态裁剪反馈路径。

## 2. 前置条件

- Node.js 18+
- Python 3.11+
- `backend/.venv` 已创建并安装依赖
- `.env` 中已配置有效模型密钥

## 3. 启动步骤

### 3.1 启动后端

```powershell
Set-Location backend
.\.venv\Scripts\python -m uvicorn main:app --env-file .env --host 127.0.0.1 --port 8000
```

健康检查：

- `http://127.0.0.1:8000/health` 返回 `{"status":"ok"}`

### 3.2 启动前端

```powershell
Set-Location ..
npm install
npm run dev
```

访问：

- `http://localhost:1420`

## 4. 验证场景

### 场景 A：主流程

1. 创建会话并发送问题。
2. 检查 2 秒内出现可见响应占位。
3. 检查响应流完成并写入历史。

### 场景 B：队列串行与取消

1. 在同会话连续发送两条消息。
2. 验证第二条进入队列且显示排队状态。
3. 执行“取消当前任务”，验证 `cancel_ack` 与状态回写。

### 场景 C：失败与手动重试

1. 构造模型调用失败（例如无效模型配置）。
2. 验证系统返回失败状态且不自动回退。
3. 点击重试后确认任务重新执行。

### 场景 D：附件动态裁剪

1. 上传超大或非常规格式附件。
2. 验证后端返回裁剪/降级说明与处理状态。
3. 验证失败时有可操作提示与审计事件。

### 场景 E：访问控制

1. 使用非会话创建者身份访问目标会话。
2. 验证访问拒绝与审计记录。

## 5. 真实 E2E 收口

- 使用真实模型执行 >= 30 轮混合会话（文本 + 工具 + 附件）。
- 覆盖断线恢复、重试、取消、访问控制、数据保留策略抽样校验。
- 输出验收记录：
  - 首响时间分布
  - 恢复时长
  - 失败类型统计
  - 阻断问题清单（必须为 0）

## 6. 文档与留痕

任务收尾必须执行：

1. 更新 `docs/CHANGELOG.md`。
2. 读取 `docs/DOCS_GOVERNANCE.md` 并更新受影响 docs。
3. 记录 Docs by LangChain MCP 查询证据（关键词、链接、结论）。

## 8. 阶段 6 当前验证记录（2026-03-29）

- 后端测试集：`python -m pytest backend/tests/contract backend/tests/integration backend/tests/performance -q` 通过（18 passed）。
- 前端集成：`npm run test:integration` 通过（3 files passed / 6 tests passed）。
- 前端 E2E：`npm run test:e2e` 在未启用真实运行时环境下跳过（3 skipped）。
- 真实依赖 30 轮：`python specs/004-build-assistant-ui/evidence/run_t055_real_30r.py` 执行完成，汇总结果为 `30/30 completed`。
- 30 轮证据文件：`specs/004-build-assistant-ui/evidence/t055-real-e2e-30r-20260329.json`。
- 保留期生命周期验证：`pytest backend/tests/integration/test_retention_lifecycle.py -q` 通过（1 passed）。

说明：T055 与 T056 已完成并留痕，当前记录可作为阶段 6 发布前验收证据。

## 7. 阶段 1 任务级检查点（T001-T008）

- T001: `docs/DOCS_UPDATE_PLAYBOOK.md` 已追加本次执行范围记录。
- T002: `specs/004-build-assistant-ui/research.md` 已记录 Docs by LangChain MCP 检索证据。
- T003: `package.json` 已加入 assistant-ui 相关依赖。
- T004: `package.json` 已加入前端 integration/E2E 测试脚本。
- T005: `backend/.env.example` 已提供队列/保留期/附件策略配置占位。
- T006: 已创建后端 contract/integration 测试骨架文件。
- T007: 已创建前端 integration/E2E 测试骨架文件。
- T008: 当前文档已包含任务级检查点，可用于阶段验收。
