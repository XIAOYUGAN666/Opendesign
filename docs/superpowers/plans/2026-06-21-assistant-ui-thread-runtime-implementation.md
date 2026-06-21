# assistant-ui Thread Runtime 与界面实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 使用 assistant-ui 官方 registry 组件构建完整的多会话聊天界面，并通过 LangGraph SDK 直连 `http://127.0.0.1:2024`。

**Architecture:** `useLangGraphRuntime` 负责单个 thread 的消息、流式事件、取消和 checkpoint 分支；`RemoteThreadListAdapter` 将 assistant-ui 的会话操作映射到 `client.threads.*`。自定义 stream adapter 只补齐官方 helper 尚未映射的顶层 `context.modelName`，消息、工具和中断事件仍使用 `@assistant-ui/react-langgraph` 的原生协议。

**Tech Stack:** React、TypeScript、Vite、assistant-ui、LangGraph SDK、Tailwind CSS 4、shadcn/Radix、lucide-react、Vitest、Testing Library

---

## 文件边界

- 修改 `apps/desktop-host/package.json`、`vite.config.ts`、`tsconfig.json`：样式、路径别名和测试环境。
- 创建 `apps/desktop-host/src/index.css`、`src/lib/utils.ts`：Tailwind 主题和 `cn()`。
- 由 CLI 创建 `src/components/ui/*`：Button、Tooltip、DropdownMenu、Dialog、AlertDialog、Sheet、Collapsible、ScrollArea。
- 由 assistant-ui registry 创建并按规格裁剪 `src/components/assistant-ui/*`：Thread、ThreadList、ToolFallback、MarkdownText、Reasoning、ModelSelector。
- 创建 `src/assistant/modelCatalog.ts`：六个稳定 UI 模型选项。
- 创建 `src/assistant/langgraph/client.ts`：唯一 LangGraph client 和常量。
- 创建 `src/assistant/langgraph/stream.ts`：run config 到顶层 context 的映射。
- 创建 `src/assistant/langgraph/threadAdapter.ts`：LangGraph Threads API adapter。
- 创建 `src/assistant/langgraph/checkpoints.ts`：edit/reload checkpoint 解析。
- 修改 `src/assistant/RuntimeProvider.tsx`：组合 runtime、load、adapter 和取消。
- 创建 `src/assistant/ThreadModelSelector.tsx`：thread 级模型恢复与 composer run config。
- 创建 `src/assistant/ThreadSidebar.tsx`、`src/assistant/AppShell.tsx`：桌面 sidebar 和移动 Sheet。
- 修改 `src/assistant/ThreadView.tsx`：改为 registry `Thread` 的薄入口。
- 创建对应 `src/test/*.test.ts(x)`。

### 任务 1：安装并固定 assistant-ui 官方组件基线

**文件：**
- 修改：`apps/desktop-host/package.json`
- 修改：`apps/desktop-host/package-lock.json`
- 修改：`apps/desktop-host/vite.config.ts`
- 修改：`apps/desktop-host/tsconfig.json`
- 修改：`apps/desktop-host/src/main.tsx`
- 创建：`apps/desktop-host/src/index.css`
- 创建：`apps/desktop-host/src/lib/utils.ts`
- 创建：`apps/desktop-host/components.json`
- 创建：`apps/desktop-host/src/components/ui/*`
- 创建：`apps/desktop-host/src/components/assistant-ui/*`
- 创建：`apps/desktop-host/src/test/setup.ts`

- [ ] **步骤 1：先添加组件基线检查测试**

创建 `src/test/registryBaseline.test.ts`，读取源码并验证不引入已废弃包，且 Thread、ToolFallback、ModelSelector 来自本地 registry 源文件：

```ts
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const root = resolve(import.meta.dirname, "../..");

describe("assistant-ui registry baseline", () => {
  it("keeps registry components local and excludes deprecated packages", () => {
    const pkg = readFileSync(resolve(root, "package.json"), "utf8");
    expect(pkg).toContain('"@assistant-ui/react"');
    expect(pkg).toContain('"@assistant-ui/react-langgraph"');
    expect(pkg).not.toContain("@assistant-ui/styles");
    expect(pkg).not.toContain("@assistant-ui/react-ui");
    for (const file of ["thread.tsx", "tool-fallback.tsx", "model-selector.tsx"]) {
      expect(() => readFileSync(resolve(root, "src/components/assistant-ui", file), "utf8")).not.toThrow();
    }
  });
});
```

- [ ] **步骤 2：运行测试并确认 registry 文件缺失**

运行：`cd apps/desktop-host; npm test -- registryBaseline.test.ts`

预期：FAIL，原因是 `src/components/assistant-ui/thread.tsx` 等文件尚不存在。

- [ ] **步骤 3：安装运行时、样式和测试依赖**

运行：

```powershell
cd apps/desktop-host
npm install @assistant-ui/react-markdown assistant-stream lucide-react class-variance-authority clsx tailwind-merge tw-animate-css
npm install -D tailwindcss @tailwindcss/vite jsdom @testing-library/react @testing-library/user-event @testing-library/jest-dom
npx shadcn@latest init -d
npx shadcn@latest add button tooltip dropdown-menu dialog alert-dialog sheet collapsible scroll-area separator textarea
npx assistant-ui@latest add thread
npx assistant-ui@latest add thread-list
npx assistant-ui@latest add tool-fallback
npx assistant-ui@latest add tool-group
npx assistant-ui@latest add markdown-text
npx assistant-ui@latest add reasoning
npx assistant-ui@latest add model-selector
```

若 CLI 检测到 Vite 路径，registry 目标必须配置为 `src/components/assistant-ui`，shadcn 目标必须为 `src/components/ui`；不要安装 voice、attachment 或 assistant-cloud 组件。

- [ ] **步骤 4：配置 Vite、测试环境和系统主题**

`vite.config.ts` 使用以下结构：

```ts
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
  },
});
```

`src/test/setup.ts` 只导入 `@testing-library/jest-dom/vitest`。在 `main.tsx` 导入 `./index.css`。`index.css` 保留 shadcn 生成的亮/暗 token，使用 `@media (prefers-color-scheme: dark)` 自动映射暗色 token，不添加主题切换按钮，并把 `--radius` 限制为 `0.5rem`。
在 `package.json` 增加 `"engines": { "node": ">=20" }`，与当前 LangChain/assistant-ui 工具链的最低运行时一致。

- [ ] **步骤 5：运行基线测试和构建**

运行：`cd apps/desktop-host; npm test -- registryBaseline.test.ts`

预期：1 passed。

运行：`cd apps/desktop-host; npm run build`

预期：TypeScript 和 Vite 构建成功。

- [ ] **步骤 6：提交官方组件基线**

```powershell
git add apps/desktop-host/package.json apps/desktop-host/package-lock.json apps/desktop-host/vite.config.ts apps/desktop-host/tsconfig.json apps/desktop-host/components.json apps/desktop-host/src/main.tsx apps/desktop-host/src/index.css apps/desktop-host/src/lib/utils.ts apps/desktop-host/src/components apps/desktop-host/src/test/setup.ts apps/desktop-host/src/test/registryBaseline.test.ts
git commit -m "feat(desktop): add assistant-ui registry baseline"
```

### 任务 2：定义六个模型选项和 thread 级选择状态

**文件：**
- 创建：`apps/desktop-host/src/assistant/modelCatalog.ts`
- 创建：`apps/desktop-host/src/assistant/ThreadModelSelector.tsx`
- 替换草稿/创建：`apps/desktop-host/src/test/modelSelection.test.ts`
- 创建：`apps/desktop-host/src/test/ThreadModelSelector.test.tsx`

- [ ] **步骤 1：写六模型目录和 run config 的失败测试**

```ts
import { describe, expect, it } from "vitest";
import { DEFAULT_MODEL_ID, MODEL_OPTIONS, modelRunConfig } from "../assistant/modelCatalog";

describe("model catalog", () => {
  it("exposes Auto plus five concrete models", () => {
    expect(MODEL_OPTIONS.map((model) => model.id)).toEqual([
      "dynamic",
      "openai:gpt-5.4-2026-03-05",
      "openai:gpt-5.4-mini-2026-03-17",
      "openai:gpt-5.4-nano-2026-03-17",
      "deepseek:deepseek-v4-flash",
      "deepseek:deepseek-v4-pro",
    ]);
    expect(DEFAULT_MODEL_ID).toBe("dynamic");
  });

  it("puts modelName under composer custom context", () => {
    expect(modelRunConfig("deepseek:deepseek-v4-pro")).toEqual({
      custom: { context: { modelName: "deepseek:deepseek-v4-pro" } },
    });
  });
});
```

- [ ] **步骤 2：运行并确认模块缺失**

运行：`cd apps/desktop-host; npm test -- modelSelection.test.ts`

预期：FAIL，提示无法解析 `modelCatalog`。

- [ ] **步骤 3：实现稳定目录和类型守卫**

```ts
export const MODEL_OPTIONS = [
  { id: "dynamic", name: "Auto", description: "按任务复杂度自动选择 DeepSeek" },
  { id: "openai:gpt-5.4-2026-03-05", name: "GPT-5.4", description: "复杂工程任务" },
  { id: "openai:gpt-5.4-mini-2026-03-17", name: "GPT-5.4 Mini", description: "通用任务" },
  { id: "openai:gpt-5.4-nano-2026-03-17", name: "GPT-5.4 Nano", description: "快速轻量任务" },
  { id: "deepseek:deepseek-v4-flash", name: "DeepSeek V4 Flash", description: "快速分析" },
  { id: "deepseek:deepseek-v4-pro", name: "DeepSeek V4 Pro", description: "深度推理" },
] as const;

export type ModelId = (typeof MODEL_OPTIONS)[number]["id"];
export const DEFAULT_MODEL_ID: ModelId = "dynamic";

export function isModelId(value: unknown): value is ModelId {
  return MODEL_OPTIONS.some((model) => model.id === value);
}

export function modelRunConfig(modelName: ModelId) {
  return { custom: { context: { modelName } } } as const;
}
```

- [ ] **步骤 4：实现 `ThreadModelSelector`**

组件必须使用 registry `ModelSelector` 的 `variant="outline"`。从 `s.threadListItem.custom?.last_model` 恢复值，缺失或非法时回退 `dynamic`；每次 thread ID 改变时调用 `api.thread().composer().setRunConfig(modelRunConfig(value))`。用户选择后同时更新 composer run config 和 `api.threads().item({ id }).updateCustom({ ...existingCustom, last_model: value })`，保证不覆盖其他 custom 字段。

关键更新函数固定为：

```ts
const applyModel = (next: ModelId) => {
  setValue(next);
  api.thread().composer().setRunConfig(modelRunConfig(next));
  const state = api.threads().item({ id: threadId }).getState();
  if (state.status !== "new") {
    api.threads().item({ id: threadId }).updateCustom({
      ...state.custom,
      last_model: next,
    });
  }
};
```

- [ ] **步骤 5：组件测试覆盖默认值、切换和历史恢复**

用一个最小 fake assistant-ui store 渲染组件，断言新 thread 显示 `Auto`，历史 metadata 为 `deepseek:deepseek-v4-pro` 时显示 `DeepSeek V4 Pro`，选择 GPT-5.4 Mini 后调用 `setRunConfig` 和 `updateCustom`。所有测试使用可访问名称查找 trigger，不使用 CSS 选择器。

- [ ] **步骤 6：运行测试并提交**

运行：`cd apps/desktop-host; npm test -- modelSelection.test.ts ThreadModelSelector.test.tsx`

预期：模型目录和组件测试全部通过。

```powershell
git add apps/desktop-host/src/assistant/modelCatalog.ts apps/desktop-host/src/assistant/ThreadModelSelector.tsx apps/desktop-host/src/test/modelSelection.test.ts apps/desktop-host/src/test/ThreadModelSelector.test.tsx
git commit -m "feat(desktop): add thread model selector"
```

### 任务 3：把模型选择发送为 LangGraph 顶层 context

**文件：**
- 创建：`apps/desktop-host/src/assistant/langgraph/client.ts`
- 创建：`apps/desktop-host/src/assistant/langgraph/threadMetadata.ts`
- 创建：`apps/desktop-host/src/assistant/langgraph/stream.ts`
- 替换草稿/创建：`apps/desktop-host/src/test/langGraphRunPayload.test.ts`

- [ ] **步骤 1：写 payload 映射测试**

测试 fake client 的 `runs.stream` 参数，要求 thread 初始化后形成以下 payload：

```ts
expect(client.runs.stream).toHaveBeenCalledWith("thread-1", "agent", {
  input: { messages },
  streamMode: ["messages", "updates", "custom"],
  onDisconnect: "cancel",
  multitaskStrategy: "reject",
  context: { modelName: "deepseek:deepseek-v4-pro" },
  metadata: { requested_model: "deepseek:deepseek-v4-pro" },
  config: { custom: { context: { modelName: "deepseek:deepseek-v4-pro" } } },
  signal,
});
```

再覆盖缺失/非法 run config 回退 `dynamic`，以及 `checkpointId` 映射成 `{ checkpoint_id: "cp-1" }`。
fake `threads.get` 返回已有 `title` 和 `archived`；断言 run 前调用 `threads.update`，结果只改 `last_model`，不覆盖其他 metadata。

- [ ] **步骤 2：运行并确认旧 helper 只发送 config**

运行：`cd apps/desktop-host; npm test -- langGraphRunPayload.test.ts`

预期：FAIL；当前 `unstable_createLangGraphStream` 不发送顶层 `context`。

- [ ] **步骤 3：实现唯一 client 和 custom stream**

`client.ts`：

```ts
import { Client } from "@langchain/langgraph-sdk";

export const LANGGRAPH_API_URL = "http://127.0.0.1:2024";
export const AGENT_GRAPH_ID = "agent";
export const TITLE_GRAPH_ID = "title";
export const langGraphClient = new Client({ apiUrl: LANGGRAPH_API_URL });
```

先在 `threadMetadata.ts` 定义默认 metadata 和无损更新 helper：

```ts
export const DEFAULT_THREAD_METADATA = {
  title: "New Chat",
  archived: false,
  last_model: "dynamic",
  title_generated: false,
} as const;

export async function mergeThreadMetadata(
  client: Pick<Client, "threads">,
  threadId: string,
  patch: Record<string, unknown>,
) {
  const thread = await client.threads.get(threadId);
  await client.threads.update(threadId, {
    metadata: { ...DEFAULT_THREAD_METADATA, ...thread.metadata, ...patch },
  });
}
```

`stream.ts` 按 `unstable_createLangGraphStream` 当前实现保持事件协议一致，只增加 context、metadata、`last_model` 持久化和 `multitaskStrategy: "reject"`：

```ts
export function createAgentStream(client: Pick<Client, "runs" | "threads">): LangGraphStreamCallback<LangChainMessage> {
  return async (messages, config) => {
    const { externalId } = await config.initialize();
    if (!externalId) throw new Error("Thread has not been initialized.");
    const modelName = readModelId(config.runConfig);
    await mergeThreadMetadata(client, externalId, { last_model: modelName });
    return client.runs.stream(externalId, AGENT_GRAPH_ID, {
      input: messages.length ? { messages } : null,
      streamMode: ["messages", "updates", "custom"],
      signal: config.abortSignal,
      onDisconnect: "cancel",
      multitaskStrategy: "reject",
      context: { modelName },
      metadata: { requested_model: modelName },
      ...(config.command && { command: config.command }),
      ...(config.checkpointId && { checkpoint: { checkpoint_id: config.checkpointId } }),
      ...(config.runConfig !== undefined && { config: config.runConfig }),
    });
  };
}
```

`readModelId` 只接受 `runConfig.custom.context.modelName` 中的六个稳定 ID，其他输入返回 `dynamic`。

- [ ] **步骤 4：运行 payload 测试并提交**

运行：`cd apps/desktop-host; npm test -- langGraphRunPayload.test.ts`

预期：全部通过。

```powershell
git add apps/desktop-host/src/assistant/langgraph/client.ts apps/desktop-host/src/assistant/langgraph/threadMetadata.ts apps/desktop-host/src/assistant/langgraph/stream.ts apps/desktop-host/src/test/langGraphRunPayload.test.ts
git commit -m "feat(desktop): send LangGraph model context"
```

### 任务 4：实现 LangGraph RemoteThreadListAdapter

**文件：**
- 修改：`apps/desktop-host/src/assistant/langgraph/threadMetadata.ts`
- 创建：`apps/desktop-host/src/assistant/langgraph/threadAdapter.ts`
- 创建：`apps/desktop-host/src/test/threadAdapter.test.ts`

- [ ] **步骤 1：写 metadata 映射、分页和合并测试**

测试以下固定契约：

```ts
expect(mapThread(apiThread)).toEqual({
  remoteId: "thread-1",
  externalId: "thread-1",
  title: "RFEM 分析",
  status: "regular",
  lastMessageAt: new Date("2026-06-21T10:00:00Z"),
  custom: { last_model: "dynamic" },
});
```

`list()` 使用 `limit: 51, offset: 0, sortBy: "updated_at", sortOrder: "desc"`，只返回前 50 条并给出 `nextCursor: "50"`。`rename`、`archive`、`unarchive`、`updateCustom` 都必须先 `get` 再 merge metadata。`delete` 必须先调用：

```ts
client.runs.cancelMany({
  threadId: "thread-1",
  status: "all",
  action: "interrupt",
});
```

然后调用 `client.threads.delete("thread-1")`。

- [ ] **步骤 2：运行并确认 adapter 模块缺失**

运行：`cd apps/desktop-host; npm test -- threadAdapter.test.ts`

预期：FAIL，无法解析 `threadAdapter`。

- [ ] **步骤 3：实现 metadata schema 和无损更新 helper**

复用任务 3 已创建的 `DEFAULT_THREAD_METADATA` 和 `mergeThreadMetadata`，并在该文件新增 `mapThread`。`mapThread` 对非法 metadata 使用默认值，`archived === true` 映射为 `archived`，`updated_at` 存在时转为 `Date`。

- [ ] **步骤 4：实现 adapter 全部方法**

`createLangGraphThreadAdapter(client)` 必须返回完整 `RemoteThreadListAdapter`：

- `initialize(threadId)` 调用 `threads.create({ threadId, graphId: "agent", metadata: DEFAULT_THREAD_METADATA })`。
- `fetch` 调用 `threads.get` 并映射。
- `list` 使用 51 条探测下一页，cursor 解析失败时回退 offset 0。
- `rename` merge `title`。
- `updateCustom` 只接受合法 `last_model`，merge `last_model`。
- `archive`/`unarchive` merge `archived`。
- `delete` 先 cancelMany，再物理删除。
- `generateTitle` 在步骤 5 实现。

- [ ] **步骤 5：实现非阻塞 title adapter**

先读取 thread metadata；若 `title_generated === true`，直接把已有 `title` 包装为 `AssistantStream` 返回，不再次调用模型。否则从 `ThreadMessage[]` 中取首条 user 文本并调用：

```ts
const result = await client.runs.wait(null, TITLE_GRAPH_ID, {
  input: { messages: [{ role: "user", content: firstUserText }] },
});
const title = typeof result.title === "string" ? result.title : "New Chat";
await mergeThreadMetadata(client, remoteId, {
  title,
  title_generated: true,
});
return createAssistantStream((controller) => controller.appendText(title));
```

该方法由 assistant-ui 首条消息后的 title generation 流程调用，不进入主 agent stream。测试同时断言 `title_generated=true` 时不调用 title graph；失败时 title graph 已返回后端 fallback，前端不再实现第二套标题算法。

- [ ] **步骤 6：运行 adapter 测试并提交**

运行：`cd apps/desktop-host; npm test -- threadAdapter.test.ts`

预期：映射、分页、合并、标题和删除顺序全部通过。

```powershell
git add apps/desktop-host/src/assistant/langgraph/threadMetadata.ts apps/desktop-host/src/assistant/langgraph/threadAdapter.ts apps/desktop-host/src/test/threadAdapter.test.ts
git commit -m "feat(desktop): persist LangGraph thread history"
```

### 任务 5：接入 load、取消和 checkpoint 分支

**文件：**
- 创建：`apps/desktop-host/src/assistant/langgraph/checkpoints.ts`
- 修改：`apps/desktop-host/src/assistant/RuntimeProvider.tsx`
- 创建：`apps/desktop-host/src/test/checkpoints.test.ts`
- 创建：`apps/desktop-host/src/test/RuntimeProvider.test.tsx`

- [ ] **步骤 1：写 checkpoint 精确匹配测试**

给定倒序 history，其中每个 state 的 `values.messages` 具有稳定 ID，要求 `findCheckpointId(history, parentMessages)` 返回消息 ID 序列完全相同的 state 的 `checkpoint.checkpoint_id`；不匹配返回 `null`，不得静默使用最新 checkpoint。

```ts
expect(findCheckpointId(history, [{ id: "u1" }, { id: "a1" }])).toBe("cp-2");
expect(findCheckpointId(history, [{ id: "missing" }])).toBeNull();
```

- [ ] **步骤 2：运行并确认 checkpoint helper 缺失**

运行：`cd apps/desktop-host; npm test -- checkpoints.test.ts`

预期：FAIL，无法解析 `checkpoints`。

- [ ] **步骤 3：实现 checkpoint helper**

```ts
export function findCheckpointId(
  history: ThreadState<{ messages?: LangChainMessage[] }>[],
  parentMessages: LangChainMessage[],
): string | null {
  const wanted = parentMessages.map((message) => message.id).filter(Boolean);
  for (const state of history) {
    const ids = (state.values.messages ?? []).map((message) => message.id).filter(Boolean);
    if (ids.length === wanted.length && ids.every((id, index) => id === wanted[index])) {
      return state.checkpoint.checkpoint_id;
    }
  }
  return null;
}
```

- [ ] **步骤 4：重建 RuntimeProvider**

`RuntimeProvider` 使用 `langGraphClient`、`createAgentStream` 和单例 `createLangGraphThreadAdapter`，并配置：

```ts
const runtime = useLangGraphRuntime({
  stream,
  unstable_threadListAdapter: threadListAdapter,
  unstable_allowCancellation: true,
  unstable_enableMessageQueue: false,
  load: async (threadId, { signal } = { signal: new AbortController().signal }) => {
    const state = await client.threads.getState<{ messages?: LangChainMessage[] }>(
      threadId,
      undefined,
      { signal },
    );
    return {
      messages: state.values.messages ?? [],
      interrupts: state.tasks[0]?.interrupts,
    };
  },
  getCheckpointId: async (threadId, parentMessages) => {
    const history = await client.threads.getHistory<{ messages?: LangChainMessage[] }>(threadId);
    return findCheckpointId(history, parentMessages);
  },
});
```

保留 `AssistantRuntimeProvider`。断线错误通过 runtime `eventHandlers.onError` 写入连接状态 store，后续集成计划负责可视化和重连。

- [ ] **步骤 5：运行 checkpoint/runtime 测试并提交**

运行：`cd apps/desktop-host; npm test -- checkpoints.test.ts RuntimeProvider.test.tsx`

预期：load 返回 messages/interrupts，edit/reload 能取得 checkpoint，取消能力为 true。

```powershell
git add apps/desktop-host/src/assistant/langgraph/checkpoints.ts apps/desktop-host/src/assistant/RuntimeProvider.tsx apps/desktop-host/src/test/checkpoints.test.ts apps/desktop-host/src/test/RuntimeProvider.test.tsx
git commit -m "feat(desktop): enable LangGraph thread branching"
```

### 任务 6：构建 desktop sidebar、移动 Sheet 和 thread 操作

**文件：**
- 创建：`apps/desktop-host/src/assistant/ThreadSidebar.tsx`
- 创建：`apps/desktop-host/src/assistant/AppShell.tsx`
- 创建：`apps/desktop-host/src/test/ThreadSidebar.test.tsx`

- [ ] **步骤 1：写 thread list 行为测试**

使用 assistant-ui fake runtime 渲染 `ThreadSidebar`，覆盖：New Chat、regular 列表、Archived 折叠区、当前项 `aria-current="page"`、rename、archive、unarchive 和 delete confirmation。删除/归档当前 thread 后断言切换到同一位置附近的 regular thread；regular 为空时调用 `switchToNewThread()`。

- [ ] **步骤 2：运行并确认组件缺失**

运行：`cd apps/desktop-host; npm test -- ThreadSidebar.test.tsx`

预期：FAIL，无法解析 `ThreadSidebar`。

- [ ] **步骤 3：实现 thread item 命令语义**

使用 `ThreadListPrimitive.Root/New/Items` 和 `ThreadListItemPrimitive.Root/Trigger/Title`。操作按钮用 lucide `Pencil`、`Archive`、`ArchiveRestore`、`Trash2`，全部包裹 Tooltip 并提供 `aria-label`。删除使用 shadcn `AlertDialog`，确认按钮文案为“永久删除”；rename 使用 Dialog 输入框，Enter 保存、Escape 取消并恢复焦点。

归档/删除当前项前先计算候选：

```ts
function nextRegularThread(ids: readonly string[], currentId: string) {
  const index = ids.indexOf(currentId);
  const remaining = ids.filter((id) => id !== currentId);
  return remaining[Math.min(Math.max(index, 0), remaining.length - 1)];
}
```

调用 item 操作后，有候选则 `switchToThread(candidate)`，否则 `switchToNewThread()`。

- [ ] **步骤 4：实现响应式 AppShell**

桌面宽度 `>= 768px` 时显示可折叠 280px sidebar，折叠后固定 52px 图标栏；移动端使用 shadcn Sheet。主区域 header 显示 `s.threadListItem.title ?? "New Chat"`，只保留打开会话列表按钮，不显示 Share。结构必须是单层布局，sidebar 和 thread 主区不是嵌套 card。

- [ ] **步骤 5：运行 sidebar 测试并提交**

运行：`cd apps/desktop-host; npm test -- ThreadSidebar.test.tsx`

预期：所有 thread 操作、确认和 fallback 切换通过。

```powershell
git add apps/desktop-host/src/assistant/ThreadSidebar.tsx apps/desktop-host/src/assistant/AppShell.tsx apps/desktop-host/src/test/ThreadSidebar.test.tsx
git commit -m "feat(desktop): add responsive thread history"
```

### 任务 7：按 base.tsx 行为基线裁剪 Thread Component

**文件：**
- 修改：`apps/desktop-host/src/components/assistant-ui/thread.tsx`
- 修改：`apps/desktop-host/src/components/assistant-ui/tool-fallback.tsx`
- 修改：`apps/desktop-host/src/assistant/ThreadView.tsx`
- 修改：`apps/desktop-host/src/lib/commands.ts`
- 删除：`apps/desktop-host/src/assistant/interrupts/ApprovalCard.tsx`
- 删除：`apps/desktop-host/src/assistant/interrupts/interruptPayload.ts`
- 删除：`apps/desktop-host/src/test/approvalPayload.test.ts`
- 创建：`apps/desktop-host/src/assistant/suggestions.ts`
- 创建：`apps/desktop-host/src/test/ThreadView.test.tsx`

- [ ] **步骤 1：写保留能力和排除能力测试**

渲染空 thread，断言有四类 suggestion、文本 composer、Auto selector 和 Send。运行中断言 Send 被 Stop 替代。渲染 user/assistant/tool/reasoning/error 消息，断言 Edit、Copy、Reload、Export Markdown、BranchPicker、时间、Reasoning 折叠区和 ToolFallback 状态存在。断言页面不存在语音、附件、Share、quote、slash command 和 mention 控件。

- [ ] **步骤 2：运行并确认当前最小 ThreadView 不满足基线**

运行：`cd apps/desktop-host; npm test -- ThreadView.test.tsx`

预期：FAIL；当前页面只显示 role 和简单 composer。

- [ ] **步骤 3：定义 OpenDesign suggestions**

```ts
export const SUGGESTIONS = [
  { category: "搜索", prompt: "搜索最新的结构工程规范变化，并列出来源。" },
  { category: "模型", prompt: "说明当前 RFEM 模型中最值得优先检查的建模假设。" },
  { category: "分析", prompt: "分析这个工程问题的关键风险、未知量和验证步骤。" },
  { category: "规划", prompt: "为当前 OpenDesign 任务制定可执行的分步计划。" },
] as const;
```

Suggestions 使用 `ThreadPrimitive.Suggestions`，点击后直接发送 prompt，不先把文本填入 composer。

- [ ] **步骤 4：裁剪 registry Thread**

保留 registry 组件的 `ThreadPrimitive.Root/Viewport/Messages/ScrollToBottom`、auto-scroll 和 `aria-live`。消息 parts 使用当前 `GroupedParts` API，把相邻 reasoning/tool parts 组合成官方 Reasoning 与 ToolGroup：

```tsx
<MessagePrimitive.GroupedParts
  groupBy={groupPartByType({
    reasoning: ["group-chainOfThought", "group-reasoning"],
    "tool-call": ["group-chainOfThought", "group-tool"],
  })}
>
  {({ part, children }) => {
    if (part.type === "group-chainOfThought") return <div className="my-2">{children}</div>;
    if (part.type === "group-reasoning") {
      const running = part.status.type === "running";
      return <ReasoningRoot defaultOpen={running}><ReasoningTrigger active={running} /><ReasoningContent><ReasoningText>{children}</ReasoningText></ReasoningContent></ReasoningRoot>;
    }
    if (part.type === "group-tool") {
      return <ToolGroupRoot><ToolGroupTrigger count={part.indices.length} active={part.status.type === "running"} /><ToolGroupContent>{children}</ToolGroupContent></ToolGroupRoot>;
    }
    if (part.type === "text") return <MarkdownText />;
    if (part.type === "reasoning") return <Reasoning {...part} />;
    if (part.type === "tool-call") return part.toolUI ?? <ToolFallback {...part} />;
    return null;
  }}
</MessagePrimitive.GroupedParts>
```

Assistant action bar 包含 Copy、Reload、ExportMarkdown；User action bar 包含 Edit。两类消息都用 `BranchPickerPrimitive`，仅在 branchCount > 1 时显示。`MessagePrimitive.Error` 显示错误内容和 Reload。时间使用 `<time dateTime={createdAt.toISOString()}>`，格式化为系统 locale 的时分；没有 reasoning part 时不渲染空折叠区。

- [ ] **步骤 5：实现 composer 和 ToolFallback**

Composer 只保留自动增高 `ComposerPrimitive.Input`、`ThreadModelSelector`、Send 和 Cancel。使用 `AuiIf` 在 running 时只显示 `ComposerPrimitive.Cancel`，固定 40x40 按钮尺寸避免布局跳动。ToolFallback 保持官方 registry 的 running/complete/incomplete/requires-action 状态映射、可折叠 args/result；`requires-action` 直接使用 `ToolCallMessagePartProps.respondToApproval({ approved: true|false })`，不再通过 Tauri command 转发中断。不为 Tavily 创建专用组件，删除旧的自研 ApprovalCard/payload 和 `commands.ts` 中的 `resumeInterrupt`。

- [ ] **步骤 6：让 ThreadView 成为 registry Thread 薄入口**

```tsx
import { Thread } from "@/components/assistant-ui/thread";

export function ThreadView() {
  return <Thread className="h-full min-h-0" />;
}
```

- [ ] **步骤 7：运行 Thread 测试并提交**

运行：`cd apps/desktop-host; npm test -- ThreadView.test.tsx`

预期：保留能力全部存在，排除能力全部不存在，Stop/Send 状态互斥。

```powershell
git add apps/desktop-host/src/components/assistant-ui/thread.tsx apps/desktop-host/src/components/assistant-ui/tool-fallback.tsx apps/desktop-host/src/assistant/ThreadView.tsx apps/desktop-host/src/assistant/interrupts apps/desktop-host/src/assistant/suggestions.ts apps/desktop-host/src/lib/commands.ts apps/desktop-host/src/test/approvalPayload.test.ts apps/desktop-host/src/test/ThreadView.test.tsx
git commit -m "feat(desktop): build assistant-ui thread experience"
```

### 任务 8：完成可访问性、滚动和前端回归门禁

**文件：**
- 修改：`apps/desktop-host/src/App.tsx`
- 创建：`apps/desktop-host/src/test/accessibility.test.tsx`
- 创建：`apps/desktop-host/src/test/scrollBehavior.test.tsx`

- [ ] **步骤 1：写键盘、焦点和滚动测试**

覆盖 ModelSelector 键盘选择、sidebar 菜单 Escape 关闭、rename/delete Dialog 关闭后的 trigger 焦点恢复、composer 的 accessible name、图标按钮的 `aria-label`、assistant 流式区域的 `aria-live="polite"`。模拟用户位于底部时追加 chunk，断言保持底部；模拟用户向上滚动后追加 chunk，断言不强拉并显示 ScrollToBottom。

- [ ] **步骤 2：将 App 接到 RuntimeProvider 和 AppShell**

Agent Server 启动状态仍由下一份集成计划完善；此处在 runtime 可用分支中使用：

```tsx
<RuntimeProvider>
  <AppShell>
    <ThreadView />
  </AppShell>
</RuntimeProvider>
```

MCP registry 设置入口移入 sidebar 底部菜单，不能与主 Thread 并排占用消息区域。

- [ ] **步骤 3：运行完整前端测试**

运行：`cd apps/desktop-host; npm test`

预期：全部 Vitest 测试通过，无未处理 promise rejection。

- [ ] **步骤 4：运行类型检查和生产构建**

运行：`cd apps/desktop-host; npm run build`

预期：`tsc` 与 Vite 构建成功，没有 deprecated assistant-ui API 造成的类型错误。

- [ ] **步骤 5：提交前端门禁**

```powershell
git add apps/desktop-host/src/App.tsx apps/desktop-host/src/test/accessibility.test.tsx apps/desktop-host/src/test/scrollBehavior.test.tsx
git commit -m "test(desktop): cover chat accessibility and scrolling"
```

## 前端完成门禁

- [ ] `npm test` 全部通过。
- [ ] `npm run build` 全部通过。
- [ ] 六个模型选项存在，新 thread 默认 Auto，历史 thread 恢复 `last_model`。
- [ ] run payload 使用顶层 `context.modelName`，而不是把模型 ID 仅放在 LangGraph `config`。
- [ ] thread list、title、archive、restore、delete 和 pagination 均由 LangGraph Threads API 支持。
- [ ] Edit/Reload 使用 checkpoint ID 在同一 thread 中分支。
- [ ] 所有未知工具统一由官方 ToolFallback 渲染。
- [ ] UI 不包含语音、附件、Share、quote、slash command 或 mention 控件。
