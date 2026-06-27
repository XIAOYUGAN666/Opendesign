# assistant-ui LangChain Runtime 实施计划

> **给 agentic workers：** 必须使用子技能 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans`，按任务逐项执行本计划。所有步骤使用 checkbox（`- [ ]`）语法方便跟踪。

**目标：** 把 desktop renderer 迁到 assistant-ui 官方 LangChain runtime，并移除 MVP 对 raw LangGraph adapter 和自定义 stream/thread protocol 的依赖。

**架构：** `apps/desktop-host/src/assistant/RuntimeProvider.tsx` 只负责 `AssistantRuntimeProvider + useStreamRuntime`。`components/assistant-ui` 下的 UI 资产继续保留，但 message text、reasoning、tools、todos、model selection 和 interrupts 都通过官方 assistant-ui 与 `@assistant-ui/react-langchain` hooks 接线。

**技术栈：** React、Vite、assistant-ui、`@assistant-ui/react-langchain`、`@langchain/react`、`@langchain/langgraph-sdk`、Streamdown、Tailwind v4、Vitest、Testing Library。

---

## 范围检查

本计划不实现后端模型校验，也不实现 MCP process management。它消费后端主线计划暴露出来的 backend allowlist 和官方 LangGraph Agent Server stream。

本计划会移除：

- `@assistant-ui/react-langgraph`
- 自定义 `langGraphStream.ts`
- 自定义 `langGraphThreads.ts`
- `@assistant-ui/react-markdown`
- `dynamic` / `Auto` model selector 选项

## 文件结构

- 修改：`apps/desktop-host/package.json`
- 修改：`apps/desktop-host/package-lock.json`
- 修改：`apps/desktop-host/src/assistant/RuntimeProvider.tsx`
- 删除：`apps/desktop-host/src/assistant/langGraphStream.ts`
- 删除：`apps/desktop-host/src/assistant/langGraphThreads.ts`
- 修改：`apps/desktop-host/src/assistant/modelCatalog.ts`
- 修改：`apps/desktop-host/src/assistant/ThreadModelSelector.tsx`
- 新建：`apps/desktop-host/src/assistant/todoList/DeepAgentTodoList.tsx`
- 新建：`apps/desktop-host/src/assistant/interrupts/LangChainInterruptPanel.tsx`
- 新建：`apps/desktop-host/src/components/assistant-ui/streamdown-text.tsx`
- 修改：`apps/desktop-host/src/components/assistant-ui/thread.tsx`
- 修改：`apps/desktop-host/src/App.tsx`
- 修改：`apps/desktop-host/src/index.css` 或当前 Tailwind 全局样式文件
- 新建或修改：`apps/desktop-host/src/assistant/*.test.tsx` 下的测试

## 任务 1：替换 Runtime 依赖

**文件：**
- 修改：`apps/desktop-host/package.json`
- 修改：`apps/desktop-host/package-lock.json`

- [ ] **步骤 1：写依赖测试**

新建 `apps/desktop-host/src/assistant/runtimeDependencies.test.ts`：

```ts
import packageJson from "../../package.json";

test("desktop renderer uses assistant-ui LangChain runtime packages", () => {
  expect(packageJson.dependencies["@assistant-ui/react-langchain"]).toBeDefined();
  expect(packageJson.dependencies["@langchain/react"]).toBeDefined();
  expect(packageJson.dependencies["@langchain/langgraph-sdk"]).toBeDefined();
  expect(packageJson.dependencies["@assistant-ui/react-streamdown"]).toBeDefined();
  expect(packageJson.dependencies.streamdown).toBeDefined();
  expect(packageJson.dependencies["@streamdown/code"]).toBeDefined();
  expect(packageJson.dependencies["@streamdown/math"]).toBeDefined();
  expect(packageJson.dependencies["@streamdown/mermaid"]).toBeDefined();
  expect(packageJson.dependencies["@streamdown/cjk"]).toBeDefined();
  expect(packageJson.dependencies.katex).toBeDefined();
  expect(packageJson.dependencies["@assistant-ui/react-langgraph"]).toBeUndefined();
  expect(packageJson.dependencies["@assistant-ui/react-markdown"]).toBeUndefined();
  expect(packageJson.dependencies["assistant-stream"]).toBeUndefined();
});
```

- [ ] **步骤 2：运行依赖测试，确认先失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- runtimeDependencies.test.ts
```

预期：失败，因为 `package.json` 仍然使用 `@assistant-ui/react-langgraph`、`@assistant-ui/react-markdown` 和 `assistant-stream`。

- [ ] **步骤 3：更新依赖**

运行：

```powershell
npm uninstall @assistant-ui/react-langgraph @assistant-ui/react-markdown assistant-stream remark-gfm
npm install @assistant-ui/react-langchain @langchain/react @assistant-ui/react-streamdown streamdown @streamdown/code @streamdown/math @streamdown/mermaid @streamdown/cjk katex
```

保留 `@langchain/langgraph-sdk`，因为官方 interrupt resume payload 仍需要使用 `Command`。

- [ ] **步骤 4：运行依赖测试**

运行：

```powershell
npm test -- runtimeDependencies.test.ts
```

预期：测试通过。

- [ ] **步骤 5：提交**

运行：

```powershell
git add apps/desktop-host/package.json apps/desktop-host/package-lock.json apps/desktop-host/src/assistant/runtimeDependencies.test.ts
git commit -m "chore(desktop): switch to assistant ui langchain packages"
```

## 任务 2：用 `useStreamRuntime` 替换 RuntimeProvider

**文件：**
- 修改：`apps/desktop-host/src/assistant/RuntimeProvider.tsx`
- 删除：`apps/desktop-host/src/assistant/langGraphStream.ts`
- 删除：`apps/desktop-host/src/assistant/langGraphThreads.ts`
- 新建：`apps/desktop-host/src/assistant/RuntimeProvider.test.tsx`

- [ ] **步骤 1：写 RuntimeProvider 测试**

新建 `apps/desktop-host/src/assistant/RuntimeProvider.test.tsx`：

```tsx
import { render } from "@testing-library/react";
import { vi } from "vitest";
import { RuntimeProvider } from "./RuntimeProvider";

vi.mock("@assistant-ui/react", () => ({
  AssistantRuntimeProvider: ({ children, runtime }: { children: React.ReactNode; runtime: unknown }) => (
    <div data-runtime={runtime ? "present" : "missing"}>{children}</div>
  ),
}));

const useStreamRuntime = vi.fn(() => ({ runtime: "langchain" }));

vi.mock("@assistant-ui/react-langchain", () => ({
  useStreamRuntime: (...args: unknown[]) => useStreamRuntime(...args),
}));

test("RuntimeProvider uses assistant-ui LangChain runtime", () => {
  render(
    <RuntimeProvider>
      <span>child</span>
    </RuntimeProvider>,
  );

  expect(useStreamRuntime).toHaveBeenCalledWith({
    apiUrl: "http://127.0.0.1:2024",
    assistantId: "agent",
  });
});
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
npm test -- RuntimeProvider.test.tsx
```

预期：失败，因为 `RuntimeProvider.tsx` 仍然 import `useLangGraphRuntime`。

- [ ] **步骤 3：替换 RuntimeProvider**

替换 `apps/desktop-host/src/assistant/RuntimeProvider.tsx`：

```tsx
import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import type { PropsWithChildren } from "react";

const DEFAULT_AGENT_API_URL = "http://127.0.0.1:2024";
const DEFAULT_ASSISTANT_ID = "agent";

export function RuntimeProvider({ children }: PropsWithChildren) {
  const runtime = useStreamRuntime({
    apiUrl: DEFAULT_AGENT_API_URL,
    assistantId: DEFAULT_ASSISTANT_ID,
  });

  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}
```

- [ ] **步骤 4：删除自定义 adapter 文件**

删除：

```txt
apps/desktop-host/src/assistant/langGraphStream.ts
apps/desktop-host/src/assistant/langGraphThreads.ts
```

- [ ] **步骤 5：运行 runtime 测试和类型构建**

运行：

```powershell
npm test -- RuntimeProvider.test.tsx
npm run build
```

预期：`RuntimeProvider.test.tsx` 通过。`npm run build` 如果失败，只允许因为仍有文件 import 已删除的自定义 adapter；这些 import 在后续步骤中清理。

- [ ] **步骤 6：提交**

运行：

```powershell
git add apps/desktop-host/src/assistant/RuntimeProvider.tsx apps/desktop-host/src/assistant/RuntimeProvider.test.tsx
git rm apps/desktop-host/src/assistant/langGraphStream.ts apps/desktop-host/src/assistant/langGraphThreads.ts
git commit -m "feat(desktop): use assistant ui langchain runtime"
```

## 任务 3：把 Model Selector 绑定到后端 allowlist 形状

**文件：**
- 修改：`apps/desktop-host/src/assistant/modelCatalog.ts`
- 修改：`apps/desktop-host/src/assistant/ThreadModelSelector.tsx`
- 新建：`apps/desktop-host/src/assistant/modelCatalog.test.ts`

- [ ] **步骤 1：写 model catalog 测试**

新建 `apps/desktop-host/src/assistant/modelCatalog.test.ts`：

```ts
import { DEFAULT_MODEL_ID, MODEL_OPTIONS, isModelId, modelRunConfig } from "./modelCatalog";

test("model catalog exposes only MVP allowlist models", () => {
  expect(MODEL_OPTIONS.map((model) => model.id)).toEqual([
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
  ]);
  expect(isModelId("dynamic")).toBe(false);
  expect(DEFAULT_MODEL_ID).toBe("openai:gpt-5.4-mini-2026-03-17");
});

test("model run config maps selector values to LangGraph context", () => {
  expect(modelRunConfig("openai:gpt-5.4-mini-2026-03-17", "medium")).toEqual({
    context: {
      model: "openai:gpt-5.4-mini-2026-03-17",
      reasoning_effort: "medium",
    },
  });
});
```

- [ ] **步骤 2：运行 model catalog 测试，确认先失败**

运行：

```powershell
npm test -- modelCatalog.test.ts
```

预期：失败，因为 `dynamic` 仍存在，且 run config 仍使用 `custom.context.modelName`。

- [ ] **步骤 3：替换 model catalog**

替换 `apps/desktop-host/src/assistant/modelCatalog.ts`：

```ts
export const MODEL_OPTIONS = [
  {
    id: "openai:gpt-5.4-2026-03-05",
    name: "GPT-5.4",
    description: "复杂工程任务",
    efforts: [
      { id: "none", name: "None" },
      { id: "low", name: "Low" },
      { id: "medium", name: "Medium" },
      { id: "high", name: "High" },
      { id: "xhigh", name: "XHigh" },
    ],
  },
  {
    id: "openai:gpt-5.4-mini-2026-03-17",
    name: "GPT-5.4 Mini",
    description: "默认通用模型",
    efforts: [
      { id: "none", name: "None" },
      { id: "low", name: "Low" },
      { id: "medium", name: "Medium" },
      { id: "high", name: "High" },
      { id: "xhigh", name: "XHigh" },
    ],
  },
  {
    id: "openai:gpt-5.4-nano-2026-03-17",
    name: "GPT-5.4 Nano",
    description: "低成本 smoke",
    efforts: [
      { id: "none", name: "None" },
      { id: "low", name: "Low" },
      { id: "medium", name: "Medium" },
      { id: "high", name: "High" },
    ],
  },
  { id: "deepseek:deepseek-v4-flash", name: "DeepSeek V4 Flash", description: "可选 provider smoke" },
  { id: "deepseek:deepseek-v4-pro", name: "DeepSeek V4 Pro", description: "手动高能力验证" },
] as const;

export type ModelId = (typeof MODEL_OPTIONS)[number]["id"];
export type ReasoningEffort = "none" | "low" | "medium" | "high" | "xhigh" | "max";
export const DEFAULT_MODEL_ID: ModelId = "openai:gpt-5.4-mini-2026-03-17";

export function isModelId(value: unknown): value is ModelId {
  return MODEL_OPTIONS.some((model) => model.id === value);
}

export function modelRunConfig(model: ModelId, reasoning_effort?: ReasoningEffort) {
  return {
    context: {
      model,
      ...(reasoning_effort ? { reasoning_effort } : {}),
    },
  } as const;
}
```

- [ ] **步骤 4：更新 ThreadModelSelector**

更新 `ThreadModelSelector.tsx`，不再持久化 `dynamic`，并通过官方 Model Selector 组件的值调用 `modelRunConfig(modelId, effort)`。如果当前本地 `ModelSelector` 已暴露 `onEffortChange`，直接接线；否则增加 wrapper state 维护 effort，并通过本地组件的 composable API 传入 `effort` / `onEffortChange`。

run config 形状必须是：

```ts
api.thread().composer().setRunConfig(modelRunConfig(nextModel, nextEffort));
```

- [ ] **步骤 5：运行测试**

运行：

```powershell
npm test -- modelCatalog.test.ts
npm run build
```

预期：测试通过，typecheck 确认 selector 集成无误。

- [ ] **步骤 6：提交**

运行：

```powershell
git add apps/desktop-host/src/assistant/modelCatalog.ts apps/desktop-host/src/assistant/ThreadModelSelector.tsx apps/desktop-host/src/assistant/modelCatalog.test.ts
git commit -m "feat(desktop): constrain model selector to backend allowlist"
```

## 任务 4：增加 Deep Agents Todo List 投影

**文件：**
- 新建：`apps/desktop-host/src/assistant/todoList/DeepAgentTodoList.tsx`
- 修改：`apps/desktop-host/src/App.tsx` 或 `apps/desktop-host/src/assistant/AssistantShell.tsx`
- 新建：`apps/desktop-host/src/assistant/todoList/DeepAgentTodoList.test.tsx`

- [ ] **步骤 1：写 todo list 测试**

新建 `apps/desktop-host/src/assistant/todoList/DeepAgentTodoList.test.tsx`：

```tsx
import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { DeepAgentTodoList } from "./DeepAgentTodoList";

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainState: () => [
    { content: "读取上下文", status: "completed" },
    { content: "生成计划", status: "in_progress" },
    { content: "等待审批", status: "pending" },
  ],
}));

test("renders todos from LangChain stream state", () => {
  render(<DeepAgentTodoList />);
  expect(screen.getByText("读取上下文")).toBeInTheDocument();
  expect(screen.getByText("生成计划")).toBeInTheDocument();
  expect(screen.getByText("等待审批")).toBeInTheDocument();
});
```

- [ ] **步骤 2：运行 todo 测试，确认先失败**

运行：

```powershell
npm test -- DeepAgentTodoList.test.tsx
```

预期：失败，因为 `DeepAgentTodoList` 不存在。

- [ ] **步骤 3：实现 todo list**

新建 `apps/desktop-host/src/assistant/todoList/DeepAgentTodoList.tsx`：

```tsx
import { useLangChainState } from "@assistant-ui/react-langchain";
import { CheckIcon, CircleIcon, LoaderCircleIcon } from "lucide-react";

type DeepAgentTodo = {
  content: string;
  status: "pending" | "in_progress" | "completed";
};

const statusIcon = {
  pending: <CircleIcon className="size-3.5" />,
  in_progress: <LoaderCircleIcon className="size-3.5 animate-spin" />,
  completed: <CheckIcon className="size-3.5" />,
} satisfies Record<DeepAgentTodo["status"], JSX.Element>;

export function DeepAgentTodoList() {
  const todos = useLangChainState<DeepAgentTodo[]>("todos", []);
  if (todos.length === 0) return null;

  return (
    <aside className="border-border/60 bg-background/95 w-72 shrink-0 border-l p-3">
      <div className="text-muted-foreground mb-2 text-xs font-medium">任务进度</div>
      <ol className="space-y-1.5">
        {todos.map((todo, index) => (
          <li key={`${todo.status}-${index}-${todo.content}`} className="flex min-w-0 items-start gap-2 text-sm">
            <span className="text-muted-foreground mt-0.5">{statusIcon[todo.status]}</span>
            <span className="min-w-0 flex-1 break-words">{todo.content}</span>
          </li>
        ))}
      </ol>
    </aside>
  );
}
```

- [ ] **步骤 4：挂载 todo list**

在 `AssistantShell.tsx` 或 `App.tsx` 中，把 `DeepAgentTodoList` 渲染到 `RuntimeProvider` 内、thread 旁边：

```tsx
<RuntimeProvider>
  <div className="flex h-full min-h-0">
    <ThreadView />
    <DeepAgentTodoList />
  </div>
</RuntimeProvider>
```

- [ ] **步骤 5：运行测试和构建**

运行：

```powershell
npm test -- DeepAgentTodoList.test.tsx
npm run build
```

预期：todo 测试和 build 通过。

- [ ] **步骤 6：提交**

运行：

```powershell
git add apps/desktop-host/src/assistant/todoList apps/desktop-host/src/App.tsx apps/desktop-host/src/assistant/AssistantShell.tsx
git commit -m "feat(desktop): render deep agents todo state"
```

## 任务 5：把 Markdown Text 迁到 Streamdown

**文件：**
- 新建：`apps/desktop-host/src/components/assistant-ui/streamdown-text.tsx`
- 修改：`apps/desktop-host/src/components/assistant-ui/thread.tsx`
- 修改：Tailwind 全局样式文件
- 删除：`apps/desktop-host/src/components/assistant-ui/markdown-text.tsx`

- [ ] **步骤 1：写 Streamdown import 测试**

新建 `apps/desktop-host/src/components/assistant-ui/streamdown-text.test.tsx`：

```tsx
import { render } from "@testing-library/react";
import { StreamdownText } from "./streamdown-text";

test("StreamdownText renders without throwing", () => {
  render(<StreamdownText />);
});
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
npm test -- streamdown-text.test.tsx
```

预期：失败，因为 `streamdown-text.tsx` 不存在。

- [ ] **步骤 3：实现 StreamdownText**

新建 `apps/desktop-host/src/components/assistant-ui/streamdown-text.tsx`：

```tsx
import { StreamdownTextPrimitive } from "@assistant-ui/react-streamdown";
import { cjk } from "@streamdown/cjk";
import { code } from "@streamdown/code";
import { math } from "@streamdown/math";
import { mermaid } from "@streamdown/mermaid";
import "katex/dist/katex.min.css";
import "streamdown/styles.css";

export function StreamdownText() {
  return (
    <StreamdownTextPrimitive
      caret="block"
      plugins={{ code, math, mermaid, cjk }}
      shikiTheme={["github-light", "github-dark"]}
      linkSafety={{ enabled: true }}
      security={{
        allowedProtocols: ["https", "http", "mailto"],
        allowDataImages: false,
      }}
    />
  );
}
```

- [ ] **步骤 4：替换 text renderer**

在 `components/assistant-ui/thread.tsx` 中加入：

```tsx
import { StreamdownText } from "@/components/assistant-ui/streamdown-text";
```

替换 `text` leaf：

```tsx
case "text":
  return <StreamdownText />;
```

删除旧 `MarkdownText` import。

- [ ] **步骤 5：增加 Tailwind sources**

在引入 Tailwind 的全局样式文件中增加：

```css
@source "../node_modules/streamdown/dist/*.js";
@source "../node_modules/@streamdown/code/dist/*.js";
@source "../node_modules/@streamdown/math/dist/*.js";
@source "../node_modules/@streamdown/mermaid/dist/*.js";
@source "../node_modules/@streamdown/cjk/dist/*.js";
```

- [ ] **步骤 6：删除 markdown renderer**

运行：

```powershell
git rm apps/desktop-host/src/components/assistant-ui/markdown-text.tsx
```

- [ ] **步骤 7：运行测试和构建**

运行：

```powershell
npm test -- streamdown-text.test.tsx
npm run build
```

预期：测试和 build 通过。

- [ ] **步骤 8：提交**

运行：

```powershell
git add apps/desktop-host/src/components/assistant-ui/streamdown-text.tsx apps/desktop-host/src/components/assistant-ui/thread.tsx apps/desktop-host/src/components/assistant-ui/streamdown-text.test.tsx apps/desktop-host/src/index.css
git commit -m "feat(desktop): render assistant text with streamdown"
```

## 任务 6：接入官方 Interrupt Hooks

**文件：**
- 新建：`apps/desktop-host/src/assistant/interrupts/LangChainInterruptPanel.tsx`
- 删除：`apps/desktop-host/src/assistant/interrupts/GovernanceApprovalPanel.tsx`
- 删除：`apps/desktop-host/src/assistant/interrupts/interruptPayload.ts`
- 新建：`apps/desktop-host/src/assistant/interrupts/LangChainInterruptPanel.test.tsx`

- [ ] **步骤 1：写 interrupt panel 测试**

新建 `apps/desktop-host/src/assistant/interrupts/LangChainInterruptPanel.test.tsx`：

```tsx
import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { LangChainInterruptPanel } from "./LangChainInterruptPanel";

const submit = vi.fn();

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainInterruptState: () => ({ value: { reason: "missing_mcp_server", server: "dlubal-rfem" } }),
  useLangChainSubmit: () => submit,
}));

vi.mock("@langchain/langgraph-sdk", () => ({
  Command: class Command {
    constructor(public value: unknown) {}
  },
}));

test("submits resume command for interrupt", () => {
  render(<LangChainInterruptPanel />);
  fireEvent.click(screen.getByRole("button", { name: "继续" }));
  expect(submit).toHaveBeenCalled();
});
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
npm test -- LangChainInterruptPanel.test.tsx
```

预期：失败，因为 panel 不存在。

- [ ] **步骤 3：实现官方 interrupt panel**

新建 `apps/desktop-host/src/assistant/interrupts/LangChainInterruptPanel.tsx`：

```tsx
import { Button } from "@/components/ui/button";
import { useLangChainInterruptState, useLangChainSubmit } from "@assistant-ui/react-langchain";
import { Command } from "@langchain/langgraph-sdk";

export function LangChainInterruptPanel() {
  const interrupt = useLangChainInterruptState();
  const submit = useLangChainSubmit();

  if (!interrupt) return null;

  return (
    <section className="border-border bg-background rounded-md border p-3 text-sm">
      <div className="mb-2 font-medium">需要确认</div>
      <pre className="bg-muted max-h-48 overflow-auto rounded p-2 text-xs">
        {JSON.stringify(interrupt.value, null, 2)}
      </pre>
      <div className="mt-3 flex justify-end gap-2">
        <Button
          type="button"
          variant="outline"
          onClick={() => submit(null, { command: new Command({ resume: { decision: "reject" } }) })}
        >
          拒绝
        </Button>
        <Button
          type="button"
          onClick={() => submit(null, { command: new Command({ resume: { decision: "approve" } }) })}
        >
          继续
        </Button>
      </div>
    </section>
  );
}
```

- [ ] **步骤 4：替换旧 governance approval panel**

在 assistant shell 中，把 `LangChainInterruptPanel` 渲染到 `RuntimeProvider` 内，并删除 `GovernanceApprovalPanel` import、JSX 和旧 `interruptPayload` 使用。不要修改旧 panel 形成兼容层；旧 governance approval UI 必须从当前主线移除。

运行：

```powershell
git rm apps/desktop-host/src/assistant/interrupts/GovernanceApprovalPanel.tsx
git rm apps/desktop-host/src/assistant/interrupts/interruptPayload.ts
```

- [ ] **步骤 5：运行测试和构建**

运行：

```powershell
npm test -- LangChainInterruptPanel.test.tsx
npm run build
```

预期：测试和 build 通过。

- [ ] **步骤 6：提交**

运行：

```powershell
git add apps/desktop-host/src/assistant/interrupts/LangChainInterruptPanel.tsx apps/desktop-host/src/assistant/interrupts/LangChainInterruptPanel.test.tsx apps/desktop-host/src/App.tsx apps/desktop-host/src/assistant/AssistantShell.tsx
git commit -m "feat(desktop): resume official langchain interrupts"
```

## 任务 7：完成 Thread UI 中文文案和官方 grouping

**文件：**
- 修改：`apps/desktop-host/src/components/assistant-ui/thread.tsx`

- [ ] **步骤 1：写文案扫描测试**

新建 `apps/desktop-host/src/components/assistant-ui/threadCopy.test.ts`：

```ts
import { readFileSync } from "node:fs";

test("thread copy is localized for MVP", () => {
  const source = readFileSync("src/components/assistant-ui/thread.tsx", "utf-8");
  for (const text of ["How can I help you today?", "Send a message...", "Copy", "Cancel", "Update", "Export as Markdown"]) {
    expect(source).not.toContain(text);
  }
});
```

- [ ] **步骤 2：运行文案测试，确认先失败**

运行：

```powershell
npm test -- threadCopy.test.ts
```

预期：失败，因为当前 thread UI 仍包含英文默认文案。

- [ ] **步骤 3：本地化文案**

在 `thread.tsx` 中替换可见英文字符串：

```txt
How can I help you today? -> 今天要处理什么？
Send a message... -> 输入消息...
Scroll to bottom -> 滚动到底部
Voice input -> 语音输入
Stop dictation -> 停止语音
Send message -> 发送
Stop generating -> 停止生成
Copy -> 复制
Refresh -> 重新生成
More -> 更多
Export as Markdown -> 导出 Markdown
Edit -> 编辑
Cancel -> 取消
Update -> 更新
Previous -> 上一个
Next -> 下一个
Assistant is working -> 助手正在处理
```

- [ ] **步骤 4：确认 GroupedParts 仍符合官方模式**

保留 `MessagePrimitive.GroupedParts`：

```tsx
groupBy={groupPartByType({
  reasoning: ["group-chainOfThought", "group-reasoning"],
  "tool-call": ["group-chainOfThought", "group-tool"],
  "standalone-tool-call": [],
})}
```

保留 group cases 渲染 `{children}`，leaf cases 渲染具体 part。

- [ ] **步骤 5：运行文案测试和构建**

运行：

```powershell
npm test -- threadCopy.test.ts
npm run build
```

预期：测试和 build 通过。

- [ ] **步骤 6：提交**

运行：

```powershell
git add apps/desktop-host/src/components/assistant-ui/thread.tsx apps/desktop-host/src/components/assistant-ui/threadCopy.test.ts
git commit -m "feat(desktop): localize official assistant thread ui"
```

## 任务 8：更新 Desktop Renderer 当前态文档

**文件：**
- 读取：`docs/DOCS_UPDATE_PLAYBOOK.md`
- 读取：`docs/DOCS_GOVERNANCE.md`
- 修改：`docs/architecture/windows-desktop-agent-core-loop.md`
- 修改：`docs/CHANGELOG.md`

- [ ] **步骤 1：确认文档更新范围**

运行：

```powershell
cd D:\AI\Opendesign
Get-Content -Raw docs/DOCS_UPDATE_PLAYBOOK.md
Get-Content -Raw docs/DOCS_GOVERNANCE.md
```

预期：确认 renderer 的运行时、UI、用户可见行为变化需要更新当前态架构文档和 `[未发布]` changelog。

- [ ] **步骤 2：更新 frontend runtime 架构说明**

在 `docs/architecture/windows-desktop-agent-core-loop.md` 的 desktop-host / frontend 相关段落中写入或更新这些事实：

```markdown
### assistant-ui LangChain Runtime

- Desktop renderer 使用 `@assistant-ui/react-langchain` 的 `useStreamRuntime` 连接 `http://127.0.0.1:2024`，`assistantId` 固定为 `agent`。
- 前端不再依赖 `@assistant-ui/react-langgraph`、`@assistant-ui/react-markdown`、`assistant-stream` 或自定义 LangGraph stream/thread adapter。
- Model Selector 只展示后端当前启用的 allowlist model id，并把选择写入 LangGraph `context.model` / `context.reasoning_effort`。
- assistant 文本使用 `@assistant-ui/react-streamdown` 和 Streamdown 插件渲染；reasoning 与 tool-call UI 使用 assistant-ui 官方 `MessagePrimitive.GroupedParts`、Reasoning、ToolGroup 和 ToolFallback。
- Deep Agents todo list 来自 LangChain stream state 的 `todos`，frontend 不维护自研 todo store。
- interrupt resume 使用 `@assistant-ui/react-langchain` 的 interrupt hooks 和 LangGraph SDK `Command(resume=...)`。
```

如果已有相关段落，更新旧事实，不重复新增同义段落。

- [ ] **步骤 3：更新 changelog**

在 `docs/CHANGELOG.md` 的 `[未发布]` 区追加：

```markdown
### 修改

- Desktop renderer 迁到 assistant-ui 官方 LangChain runtime，使用 `@assistant-ui/react-langchain` + `useStreamRuntime` 连接本地 Agent Server。
- assistant 文本渲染迁到 Streamdown，reasoning、tool-call、todo list、interrupt resume 和 Model Selector 使用官方 assistant-ui / LangChain hooks。
```

如果 `[未发布]` 下已经有 `### 修改`，把 bullet 加到已有小节。

- [ ] **步骤 4：扫描旧 runtime 描述**

运行：

```powershell
Select-String -Path docs/architecture/windows-desktop-agent-core-loop.md -Pattern '@assistant-ui/react-langgraph','@assistant-ui/react-markdown','assistant-stream','langGraphStream','langGraphThreads','dynamic model'
```

预期：没有把这些旧 runtime/adapter 描述为当前主线。允许出现“已移除”“不再依赖”这类明确否定说明。

- [ ] **步骤 5：提交文档更新**

运行：

```powershell
git add docs/architecture/windows-desktop-agent-core-loop.md docs/CHANGELOG.md
git commit -m "docs(desktop): document assistant ui langchain runtime"
```

## 最终验证

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- --run
npm run build
```

预期：

- 所有 Vitest 测试通过。
- TypeScript 和 Vite build 通过。
- `package.json` 中没有 `@assistant-ui/react-langgraph`、`@assistant-ui/react-markdown` 和 `assistant-stream`。

## 自检

- spec 第 8 节 runtime contract 由任务 1-2 覆盖。
- Model Selector MVP allowlist 由任务 3 覆盖。
- Deep Agents todo list frontend closure 由任务 4 覆盖。
- Streamdown 由任务 5 覆盖。
- 官方 interrupt state 和 `Command(resume=...)` submit 由任务 6 覆盖。
- Reasoning 和 ToolGroup 继续通过任务 7 中的官方 `MessagePrimitive.GroupedParts` 保留。
- 完成后的当前态文档更新由任务 8 覆盖，并引用 `docs/DOCS_UPDATE_PLAYBOOK.md` / `docs/DOCS_GOVERNANCE.md`。
