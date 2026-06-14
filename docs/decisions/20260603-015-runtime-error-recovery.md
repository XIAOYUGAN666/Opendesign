# ADR-015: Runtime Error Recovery

Owner: OpenDesign Team
Status: Superseded by ADR-022
Last Updated: 2026-06-14
Review Due: 2026-06-30
Scope: backend

Current note: ADR-022 is the current Deep Agents clean core runtime decision. This ADR is retained as historical context.

## 背景

学习仓库 `s11_error_recovery` 的核心思想是：模型调用失败或输出不完整时，不应直接让
Agent 崩溃，而应按错误类型恢复。常见路径包括输出 token 截断、上下文超限、429 限流、
529 过载和网络抖动。

LangChain 官方建议用 model retry / fallback middleware 处理模型瞬态错误；LangGraph
官方建议按错误类型分层处理，瞬态错误由系统自动重试，LLM 可恢复错误反馈回循环，
未知错误继续冒泡。OpenDesign 当前主线是显式 LangGraph `StateGraph`，因此恢复逻辑应
落在现有模型节点与 runtime/modeling 边界，而不是迁移到 `create_agent()` middleware。

## 决策

在现有 `StateGraph` 内新增模型恢复层：

- 新增 [backend/app/agent/runtime/recovery.py](../../backend/app/agent/runtime/recovery.py)，
  集中处理错误分类、Retry-After 提取、指数退避 + jitter、输出截断检测和续写提示。
- [backend/app/agent/runtime/modeling.py](../../backend/app/agent/runtime/modeling.py) 的
  `ainvoke_with_retry(...)` 只自动重试可恢复的模型瞬态错误：429、529、timeout、
  connection error 和 5xx。
- `ainvoke_with_retry(...)` 不重试 context length 错误，避免延迟 `nodes.py` 的
  reactive compact 路径。
- `backend/app/agent/nodes.py` 在收到 `AIMessage` 后检查
  provider metadata 中的 `finish_reason` / `stop_reason`。
- 第一次输出截断时，不把截断内容写入 graph state，而是临时用 `max_tokens=64000`
  重试同一输入。
- 升级后仍截断时，模型节点把截断片段和 continuation prompt 加入本地模型输入，最多
  续写 3 次。
- 最终返回前合并截断片段和最后响应，graph state 只写入用户可见的最终 `AIMessage`。
- 保持 graph 拓扑不变，不引入 LangGraph node-level `error_handler`，也不引入 Deep Agents。

## 取舍

优点：

- 与 LangGraph 的“按错误类型处理”建议一致，同时保留现有节点内 reactive compact。
- 与 LangChain model retry / fallback 的语义一致，但不切换到 `create_agent()`。
- 输出截断作为 response-level 事件处理，避免把“成功但不完整”的 `AIMessage` 当异常。
- 未知错误继续冒泡，便于开发阶段发现真实缺陷。

代价：

- 第一版没有把恢复事件写入单独 observability sink，只通过测试和文档约束行为。
- 输出 token 升级使用固定 `64000`，后续如需按 provider 配置，应通过
  `MODEL_POLICY_JSON.model_params` 或新增受控配置实现。
- LangGraph `RetryPolicy/error_handler` 暂不接入主 agent node；未来如果需要补偿分支，
  应单独建 ADR 和测试。

## 后果

- 新模型 provider 接入时必须确认其截断原因是否写入 `AIMessage.response_metadata`，
  并补充 `is_output_token_limit_response(...)` 测试。
- Provider 429/529/5xx 异常格式变化时，应优先扩展 `recovery.py` 的分类测试。
- Context length 仍由 `nodes.py` 的 reactive compact 处理，不应在 `ainvoke_with_retry(...)`
  中普通重试。
- Tool execution retry 仍不属于本 ADR 范围；工具错误继续通过 ToolNode hooks 和已有工具策略处理。

## 回滚

1. 删除 [backend/app/agent/runtime/recovery.py](../../backend/app/agent/runtime/recovery.py)。
2. 将 [backend/app/agent/runtime/modeling.py](../../backend/app/agent/runtime/modeling.py) 的
   `ainvoke_with_retry(...)` 恢复为固定 delay/backoff 的简单重试。
3. 移除 `backend/app/agent/nodes.py` 中的输出截断检测、
   continuation prompt 和响应合并逻辑。
4. 删除 `test_model_recovery.py` 与输出截断相关 agent tests。
