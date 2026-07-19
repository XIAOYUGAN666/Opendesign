# OpenDesign Desktop Model Selector 官方组合实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 Desktop Host 模型选择器升级为 assistant-ui 官方 “With search, provider filters + groups” 组合，并让新任务从 `DeepSeek V4 Flash + High` 的有效状态开始。

**Architecture:** 保持 `modelCatalog.ts` 为五个允许模型及其思考能力的事实源，新增纯展示型 `ThreadModelSelectorMenu` 负责官方 Model Selector 组合，现有 `ThreadModelSelector` 继续独占 `runConfig.custom`、线程 metadata 和 Web Search 的状态同步。同步固定版本的 assistant-ui registry 组件与 Logo 资源，但不采用默认包装器的 AI SDK `config.modelName` 数据链路。

**Tech Stack:** React 19、TypeScript、assistant-ui `@assistant-ui/react@0.14.23`、Base UI `@base-ui/react@1.6.0`、cmdk、Tailwind CSS 4、Vitest、Testing Library。

## Global Constraints

- 模型厂商只允许 `OpenAI` 和 `DeepSeek`；模型 ID、名称、顺序及强度列表不得改变。
- 新任务默认模型保持 `deepseek:deepseek-v4-flash`，默认思考强度改为 `high`。
- 严格保留 assistant-ui Sticky Selection：不兼容强度暂时省略，切回支持模型时恢复，不自动回落。
- 模型条目只展示厂商 Logo 和模型名称，不展示说明、副标题或上下文窗口。
- 运行配置只写入现有 `runConfig.custom` 严格字段；不得引入 `config.modelName`、`config.reasoningEffort` 或新的 context bridge。
- 不新增 npm 依赖，不修改 Agent Server、Tauri、MCP 或 Runtime Context schema。
- 上游 assistant-ui 源码固定到提交 `6153ff86b1a28a0a3984541fc910550ca0e022dd`；`model-selector.tsx` SHA-256 为 `4f11fcd5fee94fa2d3c6a4883aa242494adee98ca8b2cecbf122c969b127d852`，`logos.tsx` SHA-256 为 `63ecebfd780689f9af364ea107398dbaf0fc116df06989a8ce4a81d9cd6bea51`。
- DeepSeek SVG path 固定取自 Simple Icons 提交 `afd8c82919b41518f34973484a27780e3c6fb905`，不新增运行时品牌图标依赖。
- 当前工作区已有用户未提交改动。执行每个任务前后都要查看目标文件 diff；保留 `model-selector.tsx` 已有 `buttonInteractionClasses` 适配，并且不得覆盖架构/测试文档中的其他新增段落。
- 全量 Vitest 使用 `npm test -- --maxWorkers=1`；默认并发基线曾出现 fork worker 异常退出，但串行基线已验证为 42 个文件、139 个测试通过。

## File Map

- Create: `apps/desktop-host/src/components/assistant-ui/logos.tsx` — 官方 OpenAI Logo 与本地 DeepSeek Logo。
- Create: `apps/desktop-host/src/assistant/ThreadModelSelectorMenu.tsx` — 搜索、厂商筛选、分组、Logo/名称条目和 Thinking 行。
- Create: `apps/desktop-host/src/test/model-selector.test.tsx` — 官方 registry 组件的无障碍和键盘合同。
- Create: `apps/desktop-host/src/test/ThreadModelSelectorMenu.test.tsx` — OpenDesign 菜单组合的展示和筛选合同。
- Modify: `apps/desktop-host/src/components/assistant-ui/model-selector.tsx` — 同步固定版本官方实现并保留共享按钮样式。
- Modify: `apps/desktop-host/src/assistant/modelCatalog.ts` — 删除五个模型的 `description`。
- Modify: `apps/desktop-host/src/assistant/ThreadModelSelector.tsx` — 默认 `high`，接入纯展示菜单，保留运行配置职责。
- Modify: `apps/desktop-host/src/test/modelCatalog.test.ts`、`apps/desktop-host/src/test/ThreadModelSelector.test.tsx` — 默认值、无描述和 Sticky Selection 回归。
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md`、`docs/DEVELOPMENT_TESTING.md` — 当前行为和真实验证记录。

---

### Task 1: 同步官方 Model Selector registry 组件

**Files:**
- Modify: `apps/desktop-host/src/components/assistant-ui/model-selector.tsx:1-762`
- Create: `apps/desktop-host/src/test/model-selector.test.tsx`

**Interfaces:**
- Consumes: 项目现有 `Popover`、`Command`、`buttonInteractionClasses` 和 `@assistant-ui/react`。
- Produces: `ModelSelector.FocusAnchor`、支持 `searchable` 的 `ModelSelector.Content`、`aria-haspopup="listbox"` 触发器、radiogroup `ModelSelector.Effort` 和 `align` API。

- [ ] **Step 1: 保存并审查现有本地适配 diff**

Run:

```powershell
cd D:\AI\Opendesign
git diff -- apps/desktop-host/src/components/assistant-ui/model-selector.tsx
```

Expected: 只看到 `buttonInteractionClasses` 导入、触发器样式合并和 Thinking 强度按钮 hover 适配；把这三处视为必须保留的输入，不得直接覆盖。

- [ ] **Step 2: 编写官方无障碍合同的失败测试**

Create `apps/desktop-host/src/test/model-selector.test.tsx`:

```tsx
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ModelSelector } from "@/components/assistant-ui/model-selector";

const MODELS = [
  {
    id: "alpha",
    name: "Alpha",
    efforts: [
      { id: "high", name: "High" },
      { id: "max", name: "Max" },
    ],
  },
  { id: "beta", name: "Beta", efforts: true },
] as const;

function renderSelector() {
  return render(
    <ModelSelector.Root
      models={MODELS}
      defaultValue="alpha"
      defaultEffort="high"
      onValueChange={vi.fn()}
    >
      <ModelSelector.Trigger />
      <ModelSelector.Content searchable={false} />
    </ModelSelector.Root>,
  );
}

describe("ModelSelector registry component", () => {
  it("implements the official combobox/listbox focus contract", async () => {
    const user = userEvent.setup();
    renderSelector();

    const trigger = screen.getByRole("combobox");
    expect(trigger).toHaveAttribute("aria-haspopup", "listbox");

    trigger.focus();
    await user.keyboard("{ArrowDown}");

    const content = document.querySelector<HTMLElement>(
      '[data-slot="model-selector-content"]',
    );
    expect(content).toBeInTheDocument();
    if (!content) throw new Error("Model selector content did not open");

    expect(within(content).getByRole("listbox")).toBeInTheDocument();
    expect(
      content.querySelector('input[aria-label="Model"][readonly]'),
    ).toBeInTheDocument();
  });

  it("exposes reasoning effort as a keyboard-operable radiogroup", async () => {
    const user = userEvent.setup();
    renderSelector();
    await user.click(screen.getByRole("combobox"));

    const group = screen.getByRole("radiogroup", { name: "Thinking" });
    const high = within(group).getByRole("radio", { name: "High" });
    const max = within(group).getByRole("radio", { name: "Max" });

    expect(high).toHaveAttribute("data-checked");
    high.focus();
    await user.keyboard("{ArrowRight}");
    expect(max).toHaveAttribute("data-checked");
  });
});
```

- [ ] **Step 3: 运行测试并确认当前旧组件失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/model-selector.test.tsx
```

Expected: FAIL；至少缺少 `aria-haspopup="listbox"`、隐藏焦点输入或 `radiogroup` 合同之一。

- [ ] **Step 4: 获取并校验固定版本官方源码**

Read these exact sources without运行 shadcn overwrite（避免改写本地 `command.tsx` / `popover.tsx`）：

```text
https://raw.githubusercontent.com/assistant-ui/assistant-ui/6153ff86b1a28a0a3984541fc910550ca0e022dd/packages/ui/src/components/assistant-ui/model-selector.tsx
https://raw.githubusercontent.com/assistant-ui/assistant-ui/6153ff86b1a28a0a3984541fc910550ca0e022dd/apps/docs/components/docs/samples/model-selector.tsx
```

Use `apply_patch` to make the local file match the pinned 762-line `model-selector.tsx`; verify the fetched bytes against SHA-256 `4f11fcd5fee94fa2d3c6a4883aa242494adee98ca8b2cecbf122c969b127d852` before applying.

- [ ] **Step 5: 重新应用共享按钮样式，不改变官方行为**

Apply these local-only adaptations after the official sync:

```tsx
import { buttonInteractionClasses } from "@/components/ui/button";

export const modelSelectorTriggerVariants = cva(
  cn(
    "focus-visible:ring-ring/50 flex w-fit items-center justify-between gap-2 overflow-hidden rounded-md text-sm whitespace-nowrap outline-none focus-visible:ring-2 disabled:cursor-not-allowed disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-3.5",
    buttonInteractionClasses,
  ),
  {
    variants: {
      variant: {
        outline:
          "border-input hover:bg-accent hover:text-accent-foreground border bg-transparent",
        ghost: "hover:bg-accent hover:text-accent-foreground",
        muted: "bg-secondary text-secondary-foreground hover:bg-secondary/80",
      },
      size: {
        default: "h-9 px-3 py-2",
        sm: "h-8 px-2.5 py-1.5 text-xs",
        lg: "h-10 px-4 py-2.5",
      },
    },
    defaultVariants: {
      variant: "outline",
      size: "default",
    },
  },
);
```

For each official `Radio.Root`, merge the same interaction class without changing Base UI radio state:

```tsx
className={cn(
  buttonInteractionClasses,
  "focus-visible:ring-ring/50 text-muted-foreground hover:bg-muted hover:text-foreground rounded-md px-2 py-1 text-xs outline-none focus-visible:ring-2",
  "data-checked:bg-accent data-checked:text-accent-foreground data-checked:font-medium",
)}
```

- [ ] **Step 6: 运行 registry 合同测试与类型构建**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/model-selector.test.tsx
npm run build
```

Expected: 1 个测试文件、2 个测试通过；TypeScript 与 Vite 构建退出码为 0。

- [ ] **Step 7: 提交独立 registry 同步**

```powershell
cd D:\AI\Opendesign
git add -- apps/desktop-host/src/components/assistant-ui/model-selector.tsx apps/desktop-host/src/test/model-selector.test.tsx
git diff --cached --check
git commit -m "feat(desktop): sync official model selector"
```

Expected: 暂存区不包含其他工作区文件；提交仅包含官方组件同步、既有按钮样式适配和对应合同测试。

---

### Task 2: 建立 OpenAI/DeepSeek 官方组合菜单

**Files:**
- Create: `apps/desktop-host/src/components/assistant-ui/logos.tsx`
- Create: `apps/desktop-host/src/assistant/ThreadModelSelectorMenu.tsx`
- Modify: `apps/desktop-host/src/assistant/modelCatalog.ts:1-56`
- Modify: `apps/desktop-host/src/test/modelCatalog.test.ts:9-56`
- Create: `apps/desktop-host/src/test/ThreadModelSelectorMenu.test.tsx`

**Interfaces:**
- Consumes: `MODEL_OPTIONS`, `ModelId`, `ReasoningEffort` 与 Task 1 的官方复合组件。
- Produces: `ThreadModelSelectorMenuProps` 和 `ThreadModelSelectorMenu`，供 Task 3 的运行配置容器使用。

- [ ] **Step 1: 先写目录与菜单失败测试**

Extend the allowlist test in `modelCatalog.test.ts`:

```ts
expect(MODEL_OPTIONS.every((model) => !("description" in model))).toBe(true);
```

Create `apps/desktop-host/src/test/ThreadModelSelectorMenu.test.tsx`:

```tsx
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ThreadModelSelectorMenu } from "@/assistant/ThreadModelSelectorMenu";

function renderMenu() {
  const onValueChange = vi.fn();
  const onEffortChange = vi.fn();
  render(
    <ThreadModelSelectorMenu
      value="deepseek:deepseek-v4-flash"
      effort="high"
      onValueChange={onValueChange}
      onEffortChange={onEffortChange}
    />,
  );
  return { onValueChange, onEffortChange };
}

function openContent() {
  const content = document.querySelector<HTMLElement>(
    '[data-slot="model-selector-content"]',
  );
  if (!content) throw new Error("Model selector content did not open");
  return content;
}

describe("ThreadModelSelectorMenu", () => {
  it("shows the default logo, model, High, provider groups, and no subtitles", async () => {
    const user = userEvent.setup();
    renderMenu();

    const trigger = screen.getByRole("combobox");
    expect(trigger).toHaveTextContent("DeepSeek V4 Flash");
    expect(trigger).toHaveTextContent("High");
    expect(trigger.querySelector('[data-provider-logo="deepseek"]')).toBeInTheDocument();

    await user.click(trigger);
    const content = openContent();
    expect(within(content).getByPlaceholderText("Search models...")).toBeInTheDocument();
    expect(within(content).getAllByText("OpenAI")).toHaveLength(2);
    expect(within(content).getAllByText("DeepSeek")).toHaveLength(2);
    for (const subtitle of [
      "复杂工程任务",
      "通用快速模型",
      "低成本 smoke",
      "可选 provider smoke",
      "手动高能力验证",
    ]) {
      expect(within(content).queryByText(subtitle)).not.toBeInTheDocument();
    }
  });

  it("composes search with multi-provider filters", async () => {
    const user = userEvent.setup();
    renderMenu();
    await user.click(screen.getByRole("combobox"));
    const content = openContent();

    await user.click(within(content).getByRole("button", { name: "OpenAI" }));
    expect(within(content).getByText("GPT-5.4")).toBeInTheDocument();
    expect(within(content).queryByText("DeepSeek V4 Pro")).not.toBeInTheDocument();

    const search = within(content).getByPlaceholderText("Search models...");
    await user.type(search, "DeepSeek");
    expect(within(content).getByText("No models found.")).toBeInTheDocument();
  });

  it("returns the selected allowlist model id", async () => {
    const user = userEvent.setup();
    const { onValueChange } = renderMenu();
    await user.click(screen.getByRole("combobox"));
    const content = openContent();

    await user.click(within(content).getByText("GPT-5.4 Nano"));
    expect(onValueChange).toHaveBeenCalledWith(
      "openai:gpt-5.4-nano-2026-03-17",
    );
  });
});
```

- [ ] **Step 2: 运行测试并确认缺少菜单与描述仍存在**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/modelCatalog.test.ts src/test/ThreadModelSelectorMenu.test.tsx
```

Expected: FAIL；`ThreadModelSelectorMenu` 尚不存在，且模型目录仍包含 `description`。

- [ ] **Step 3: 添加官方 OpenAI Logo 与 DeepSeek Logo**

Copy the exact official file from:

```text
https://raw.githubusercontent.com/assistant-ui/assistant-ui/6153ff86b1a28a0a3984541fc910550ca0e022dd/packages/ui/src/components/assistant-ui/logos.tsx
```

Verify SHA-256 `63ecebfd780689f9af364ea107398dbaf0fc116df06989a8ce4a81d9cd6bea51`, then append this component and include it in the export list:

```tsx
function DeepSeekLogo(props: LogoProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      xmlns="http://www.w3.org/2000/svg"
      fill="currentColor"
      aria-hidden="true"
      {...props}
    >
      <path d="M23.748 4.651c-.254-.124-.364.113-.512.233-.051.04-.094.09-.137.137-.372.397-.806.657-1.373.626-.829-.046-1.537.214-2.163.848-.133-.782-.575-1.248-1.247-1.548-.352-.155-.708-.311-.955-.65-.172-.24-.219-.509-.305-.774-.055-.16-.11-.323-.293-.35-.2-.031-.278.136-.356.276-.313.572-.434 1.202-.422 1.84.027 1.436.633 2.58 1.838 3.393.137.094.172.187.129.323-.082.28-.18.553-.266.833-.055.179-.137.218-.328.14a5.5 5.5 0 0 1-1.737-1.179c-.857-.828-1.631-1.743-2.597-2.46a12 12 0 0 0-.689-.47c-.985-.957.13-1.743.387-1.836.27-.098.094-.433-.778-.428-.872.003-1.67.295-2.687.685a3 3 0 0 1-.465.136 9.6 9.6 0 0 0-2.883-.101c-1.885.21-3.39 1.1-4.497 2.622C.082 8.776-.231 10.854.152 13.02c.403 2.284 1.568 4.175 3.36 5.653 1.857 1.533 3.997 2.284 6.438 2.14 1.482-.085 3.132-.284 4.994-1.86.47.234.962.328 1.78.398.629.058 1.235-.031 1.705-.129.735-.155.684-.836.418-.961-2.155-1.004-1.682-.595-2.112-.926 1.095-1.295 2.768-3.598 3.284-6.733.05-.346.115-.834.108-1.114-.004-.171.035-.238.23-.257a4.2 4.2 0 0 0 1.545-.475c1.397-.763 1.96-2.016 2.093-3.517.02-.23-.004-.467-.247-.588M11.58 18.168c-2.088-1.642-3.101-2.183-3.52-2.16-.39.024-.32.472-.234.763.09.288.207.487.371.74.114.167.192.416-.113.603-.673.416-1.842-.14-1.897-.168-1.361-.801-2.5-1.86-3.301-3.306-.775-1.393-1.225-2.888-1.299-4.482-.02-.385.094-.522.477-.592a4.7 4.7 0 0 1 1.53-.038c2.131.311 3.946 1.264 5.467 2.774.868.86 1.525 1.887 2.202 2.89.72 1.066 1.494 2.082 2.48 2.915.348.291.626.513.892.677-.802.09-2.14.109-3.055-.615zm1.001-6.44a.306.306 0 0 1 .415-.287.3.3 0 0 1 .113.074.3.3 0 0 1 .086.214c0 .17-.136.307-.308.307a.303.303 0 0 1-.306-.307m3.11 1.596c-.2.081-.4.151-.591.16a1.25 1.25 0 0 1-.798-.254c-.274-.23-.47-.358-.551-.758a1.7 1.7 0 0 1 .015-.588c.07-.327-.007-.537-.238-.727-.188-.156-.426-.199-.689-.199a.6.6 0 0 1-.254-.078.253.253 0 0 1-.114-.358 1 1 0 0 1 .192-.21c.356-.202.767-.136 1.146.016.352.144.618.408 1.001.782.392.451.462.576.685.915.176.264.336.536.446.848.066.194-.02.353-.25.45" />
    </svg>
  );
}

export { ClaudeLogo, OpenAILogo, GeminiLogo, DeepSeekLogo };
```

- [ ] **Step 4: 删除模型描述，保持能力目录不变**

Remove only the five `description` properties from `MODEL_OPTIONS`. Do not alter the surrounding `id`, `name`, `efforts`, `INITIAL_MODEL_ID`, types, or run-config helpers.

- [ ] **Step 5: 实现纯展示型官方组合菜单**

Create `apps/desktop-host/src/assistant/ThreadModelSelectorMenu.tsx`:

```tsx
import { useState, type KeyboardEvent, type ReactNode } from "react";
import { ToggleGroup } from "@base-ui/react/toggle-group";
import { Toggle } from "@base-ui/react/toggle";
import {
  ModelSelector,
  type ModelOption,
} from "@/components/assistant-ui/model-selector";
import {
  DeepSeekLogo,
  OpenAILogo,
} from "@/components/assistant-ui/logos";
import { cn } from "@/lib/utils";
import {
  MODEL_OPTIONS,
  type ModelId,
  type ReasoningEffort,
} from "./modelCatalog";

type ModelProvider = "openai" | "deepseek";

const PROVIDERS: Record<
  ModelProvider,
  { name: string; icon: ReactNode }
> = {
  openai: {
    name: "OpenAI",
    icon: <OpenAILogo data-provider-logo="openai" />,
  },
  deepseek: {
    name: "DeepSeek",
    icon: <DeepSeekLogo data-provider-logo="deepseek" />,
  },
};

const PROVIDER_ORDER: readonly ModelProvider[] = ["openai", "deepseek"];

function providerOf(modelId: ModelId): ModelProvider {
  return modelId.startsWith("openai:") ? "openai" : "deepseek";
}

const MODEL_SELECTOR_MODELS: readonly ModelOption[] = MODEL_OPTIONS.map(
  (model) => {
    const provider = providerOf(model.id);
    return {
      ...model,
      icon: PROVIDERS[provider].icon,
      keywords: [PROVIDERS[provider].name],
    };
  },
);

const MODEL_GROUPS = PROVIDER_ORDER.map((provider) => ({
  provider,
  name: PROVIDERS[provider].name,
  models: MODEL_SELECTOR_MODELS.filter(
    (model) => providerOf(model.id as ModelId) === provider,
  ),
}));

export type ThreadModelSelectorMenuProps = {
  value: ModelId;
  effort: ReasoningEffort;
  onValueChange(value: string): void;
  onEffortChange(effort: string): void;
};

export function ThreadModelSelectorMenu({
  value,
  effort,
  onValueChange,
  onEffortChange,
}: ThreadModelSelectorMenuProps) {
  const [providerFilter, setProviderFilter] = useState<
    ReadonlySet<ModelProvider>
  >(new Set());
  const visibleGroups = MODEL_GROUPS.filter(
    ({ provider }) =>
      providerFilter.size === 0 || providerFilter.has(provider),
  );

  const handleFilterKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (
      event.key === "Enter" ||
      event.key === "Home" ||
      event.key === "End"
    ) {
      event.stopPropagation();
    }
    if (event.key === "ArrowUp" || event.key === "ArrowDown") {
      event.currentTarget
        .closest("[cmdk-root]")
        ?.querySelector<HTMLInputElement>("[cmdk-input]")
        ?.focus();
    }
  };

  return (
    <ModelSelector.Root
      models={MODEL_SELECTOR_MODELS}
      value={value}
      onValueChange={onValueChange}
      effort={effort}
      onEffortChange={onEffortChange}
    >
      <ModelSelector.Trigger size="sm" className="min-w-0 max-w-48" />
      <ModelSelector.Content align="end">
        <ModelSelector.Search placeholder="Search models..." />
        <ToggleGroup
          multiple
          value={[...providerFilter]}
          onValueChange={(next) =>
            setProviderFilter(new Set(next as ModelProvider[]))
          }
          aria-label="Filter by provider"
          className="flex flex-wrap gap-1 border-b px-3 py-2"
          onKeyDown={handleFilterKeyDown}
        >
          {PROVIDER_ORDER.map((provider) => (
            <Toggle
              key={provider}
              value={provider}
              className={cn(
                "rounded-full border px-2 py-0.5 text-xs transition-colors",
                "text-muted-foreground hover:text-foreground",
                "data-pressed:bg-accent data-pressed:text-accent-foreground data-pressed:border-transparent",
              )}
            >
              {PROVIDERS[provider].name}
            </Toggle>
          ))}
        </ToggleGroup>
        <ModelSelector.List>
          <ModelSelector.Empty />
          {visibleGroups.map(({ provider, name, models }) => (
            <ModelSelector.Group key={provider} heading={name}>
              {models.map((model) => (
                <ModelSelector.Item key={model.id} model={model} />
              ))}
            </ModelSelector.Group>
          ))}
        </ModelSelector.List>
        <ModelSelector.Effort label="Thinking" />
      </ModelSelector.Content>
    </ModelSelector.Root>
  );
}
```

- [ ] **Step 6: 运行菜单与目录测试**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/modelCatalog.test.ts src/test/ThreadModelSelectorMenu.test.tsx
```

Expected: 2 个测试文件、7 个测试通过（现有目录 4 个测试 + 新菜单 3 个测试）。

- [ ] **Step 7: 提交目录与菜单切片**

```powershell
cd D:\AI\Opendesign
git add -- apps/desktop-host/src/components/assistant-ui/logos.tsx apps/desktop-host/src/assistant/ThreadModelSelectorMenu.tsx apps/desktop-host/src/assistant/modelCatalog.ts apps/desktop-host/src/test/modelCatalog.test.ts apps/desktop-host/src/test/ThreadModelSelectorMenu.test.tsx
git diff --cached --check
git commit -m "feat(desktop): compose provider model menu"
```

Expected: 提交只包含 Logo、纯展示菜单、删除描述和对应测试；五个模型 ID 与强度列表的 diff 保持不变。

---

### Task 3: 修复默认 High 并保留官方 Sticky 运行配置

**Files:**
- Modify: `apps/desktop-host/src/assistant/ThreadModelSelector.tsx:1-216`
- Modify: `apps/desktop-host/src/test/ThreadModelSelector.test.tsx:1-240`

**Interfaces:**
- Consumes: Task 2 的 `ThreadModelSelectorMenuProps`。
- Produces: 新任务首次 `setRunConfig` 包含 `{ model: "deepseek:deepseek-v4-flash", reasoning_effort: "high" }`；模型切换继续使用 `resolveModelEffort`。

- [ ] **Step 1: 把运行配置测试切换到纯展示菜单 mock**

Replace the existing `ModelSelector` UI mock with:

```tsx
vi.mock("@/assistant/ThreadModelSelectorMenu", () => ({
  ThreadModelSelectorMenu: ({
    effort,
    onEffortChange,
    onValueChange,
    value,
  }: {
    effort: string;
    onEffortChange(value: string): void;
    onValueChange(value: string): void;
    value: string;
  }) => (
    <>
      <select
        aria-label="Model"
        value={value}
        onChange={(event) => onValueChange(event.currentTarget.value)}
      >
        <option value="openai:gpt-5.4-2026-03-05">GPT-5.4</option>
        <option value="openai:gpt-5.4-mini-2026-03-17">GPT-5.4 Mini</option>
        <option value="openai:gpt-5.4-nano-2026-03-17">GPT-5.4 Nano</option>
        <option value="deepseek:deepseek-v4-flash">DeepSeek V4 Flash</option>
        <option value="deepseek:deepseek-v4-pro">DeepSeek V4 Pro</option>
      </select>
      <select
        aria-label="Reasoning effort"
        value={effort}
        onChange={(event) => onEffortChange(event.currentTarget.value)}
      >
        {[
          "none",
          "low",
          "medium",
          "high",
          "xhigh",
          "max",
        ].map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
      </select>
    </>
  ),
}));
```

Do not mock `resolveModelEffort`; use the real official helper from Task 1.

- [ ] **Step 2: 更新默认值断言并增加 Sticky Selection 回归测试**

Change every initial DeepSeek expectation from omitted/`medium` to `high`, including:

```tsx
expect(screen.getByLabelText("Reasoning effort")).toHaveValue("high");
await waitFor(() => {
  expect(setRunConfig).toHaveBeenCalledWith(
    modelRunConfig("deepseek:deepseek-v4-flash", "high"),
  );
});
```

Add this test:

```tsx
it("keeps unsupported effort sticky and omits it until the model supports it again", async () => {
  const user = userEvent.setup();
  const { api, setRunConfig } = createSelectorApi({ status: "new" });

  render(
    <ThreadModelSelectorView
      api={api}
      currentRunConfig={modelRunConfig("deepseek:deepseek-v4-flash", "high")}
      threadCustom={undefined}
      threadId="sticky-thread"
      threadStatus="new"
    />,
  );

  await user.selectOptions(screen.getByLabelText("Reasoning effort"), "max");
  expect(setRunConfig).toHaveBeenLastCalledWith(
    modelRunConfig("deepseek:deepseek-v4-flash", "max"),
  );

  await user.selectOptions(
    screen.getByLabelText("Model"),
    "openai:gpt-5.4-2026-03-05",
  );
  expect(setRunConfig).toHaveBeenLastCalledWith(
    modelRunConfig("openai:gpt-5.4-2026-03-05"),
  );

  await user.selectOptions(
    screen.getByLabelText("Model"),
    "deepseek:deepseek-v4-flash",
  );
  expect(setRunConfig).toHaveBeenLastCalledWith(
    modelRunConfig("deepseek:deepseek-v4-flash", "max"),
  );
});
```

- [ ] **Step 3: 运行测试并确认旧默认值失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/ThreadModelSelector.test.tsx
```

Expected: FAIL；旧实现初始化为 `medium`，默认 DeepSeek 运行配置省略强度。

- [ ] **Step 4: 接入菜单并把默认强度改为 High**

In `ThreadModelSelector.tsx`, keep `resolveModelEffort` imported from the official registry component, add the menu import, and change only the default constant plus render boundary:

```tsx
import { ThreadModelSelectorMenu } from "./ThreadModelSelectorMenu";

const DEFAULT_REASONING_EFFORT: ReasoningEffort = "high";

// inside ThreadModelSelectorView return
return (
  <ThreadModelSelectorMenu
    effort={reasoningEffort}
    onEffortChange={applyReasoningEffort}
    onValueChange={applyModel}
    value={modelId}
  />
);
```

Remove the old default `<ModelSelector ... />` render only. Do not change `persistThreadModel`, `searchEnabled`, thread promotion, `setRunConfig`, timezone, or metadata merge logic.

- [ ] **Step 5: 运行运行配置回归测试**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/ThreadModelSelector.test.tsx src/test/modelSelection.test.ts src/test/ComposerToolBar.test.tsx
```

Expected: 3 个测试文件全部通过；`ThreadModelSelector.test.tsx` 为 8 个测试，Sticky 回归确认跨厂家不兼容时省略、切回后恢复。

- [ ] **Step 6: 提交运行配置切片**

```powershell
cd D:\AI\Opendesign
git add -- apps/desktop-host/src/assistant/ThreadModelSelector.tsx apps/desktop-host/src/test/ThreadModelSelector.test.tsx
git diff --cached --check
git commit -m "fix(desktop): default model reasoning to high"
```

Expected: 不包含 Agent Server 或 Runtime Context schema 变更。

---

### Task 4: 完成自动化、视觉验收与文档同步

**Files:**
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md:71`
- Modify: `docs/DEVELOPMENT_TESTING.md:400-end`

**Interfaces:**
- Consumes: Tasks 1-3 的最终 UI 与运行配置行为。
- Produces: 当前架构事实与可复现验证记录；不新增运行时接口。

- [ ] **Step 1: 运行聚焦功能测试**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/test/model-selector.test.tsx src/test/modelCatalog.test.ts src/test/ThreadModelSelectorMenu.test.tsx src/test/ThreadModelSelector.test.tsx
```

Expected: 4 个测试文件、17 个测试通过。

- [ ] **Step 2: 运行串行全量测试和生产构建**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- --maxWorkers=1
npm run build
```

Expected: 44 个测试文件、145 个测试通过；构建退出码为 0。若文件/测试总数因已合并的无关工作变化，只接受“所有已收集测试通过且无 unhandled error”，并把终端实际计数写入文档。

- [ ] **Step 3: 在真实 composer 布局做浏览器验收**

Start the Desktop Host preview using the project workflow, then verify at 1440×900 and 620×800 in both light and dark themes:

1. 新任务触发器同时显示 DeepSeek Logo、`DeepSeek V4 Flash` 和 `High`。
2. 触发器为官方 outline 风格，弹出层向右侧 composer 边缘对齐且不遮挡发送按钮。
3. 搜索 `Flash` 只保留 DeepSeek Flash；清空搜索恢复全部条目。
4. 单选 OpenAI 标签只显示 3 个 OpenAI 模型；再选 DeepSeek 同时显示两个分组；清空标签仍显示全部。
5. 五个模型行只包含 Logo 与名称，不出现原五条说明。
6. Tab、方向键、Home、End、Enter 和 Escape 可完成列表与 Thinking 行导航。
7. 选择 `Max` 后切到 OpenAI，触发器暂不显示强度；切回 DeepSeek 后 `Max` 恢复。

Expected: 所有检查通过，控制台不新增 Model Selector、Base UI 或 cmdk 错误。真实 Agent Server 未运行导致的既有 `127.0.0.1:2024` 连接失败不算本功能回归。

- [ ] **Step 4: 更新当前架构事实**

Append to the existing Model Selector bullet in `windows-desktop-agent-core-loop.md` without replacing unrelated dirty sections:

```markdown
选择器界面采用 assistant-ui 官方 “With search, provider filters + groups” 组合，只显示 OpenAI/DeepSeek 两个厂商、五个允许模型的 Logo 与名称；新任务默认 `DeepSeek V4 Flash + High`。思考强度遵循官方 Sticky Selection：不兼容值暂不写入 `reasoning_effort`，切回支持模型后恢复。厂商筛选仅为 renderer 展示状态，不进入线程 metadata、Runtime Context 或 Agent Server。
```

- [ ] **Step 5: 记录实际验证结果**

Append a `### Desktop Model Selector 官方组合（2026-07-18）` section to `DEVELOPMENT_TESTING.md`. Include the exact focused-test count, exact serial full-test count, build result, tested viewport/theme matrix, and the seven browser acceptance results from Step 3. Do not claim a browser check that was not actually executed; record its blocking condition instead.

- [ ] **Step 6: 最终范围和差异审计**

Run:

```powershell
cd D:\AI\Opendesign
git diff --check
git status --short
git diff -- apps/desktop-host/src/assistant/modelCatalog.ts apps/desktop-host/src/assistant/ThreadModelSelector.tsx apps/desktop-host/src/assistant/ThreadModelSelectorMenu.tsx apps/desktop-host/src/components/assistant-ui/model-selector.tsx apps/desktop-host/src/components/assistant-ui/logos.tsx apps/desktop-host/src/test/model-selector.test.tsx apps/desktop-host/src/test/modelCatalog.test.ts apps/desktop-host/src/test/ThreadModelSelectorMenu.test.tsx apps/desktop-host/src/test/ThreadModelSelector.test.tsx docs/architecture/windows-desktop-agent-core-loop.md docs/DEVELOPMENT_TESTING.md
```

Expected: 无 whitespace error；运行代码差异只属于 Model Selector；架构与测试文档保留原有未提交内容并仅新增本功能段落。

- [ ] **Step 7: 提交文档与最终验收记录**

Because both documentation files already contain unrelated user changes, stage only the new Model Selector hunks and inspect the index before committing:

```powershell
cd D:\AI\Opendesign
git add -p -- docs/architecture/windows-desktop-agent-core-loop.md docs/DEVELOPMENT_TESTING.md
git diff --cached --check
git diff --cached
git commit -m "docs: record official model selector behavior"
```

Expected: cached diff contains only the Model Selector architecture sentence and its verification section; unrelated history/sidebar/theme documentation remains unstaged.

---

## Final Acceptance

- 新任务无需用户点击即可显示并发送 `DeepSeek V4 Flash + High`。
- UI 使用 assistant-ui 固定版本官方组件、搜索、厂商多选筛选、OpenAI/DeepSeek 分组与 Thinking radiogroup。
- 五个模型 ID、顺序和强度列表不变，所有模型行只含 Logo 与名称。
- Sticky Selection、线程模型 metadata、Web Search、IANA 时区和 run freeze 语义均有回归证据。
- 聚焦测试、串行全量测试、构建与已记录的浏览器验收均通过；未执行项目不得描述为已验证。
