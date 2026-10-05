# Desktop Next.js App Router Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 `apps/desktop` 从当前 Vite-era 私有目录、`features` 与 Workbench 组合迁移为已经批准的 Next.js App Router 结构，同时保留已验证的聊天流式交互和 Tauri Agent Server lifecycle 行为，并让代码、测试、配置与全仓当前文档只描述同一套事实。

**Architecture:** `apps/desktop/src/app` 只保存唯一 Root Layout、Route Group、nested layouts、Parallel Route、page 与就近 `__tests__`。普通应用代码位于同级 `components`、`hooks`、`lib`、`stories`；全局产品组件归 `components/app`，聊天产品组件只归 `components/chat/conversation` 或 `components/chat/artifact`。`(chat)/layout.tsx` 直接用隐式 `children` 和 `@artifact` named slot 组合两个区域，并直接使用 shadcn Resizable；不创建 Workbench、panel/session framework 或泛化 Provider 层。

**Tech Stack:** Next.js 16 App Router、React 19、TypeScript、Tauri 2、pnpm 11、Tailwind CSS 4、shadcn/ui、next-themes、assistant-ui LangChain runtime、Jest/Testing Library、Storybook `@storybook/nextjs`、Playwright、LangGraph/pytest。

**Spec:** [`../specs/2026-09-03-desktop-nextjs-app-router-structure-design.md`](../specs/2026-09-03-desktop-nextjs-app-router-structure-design.md)

## Global Constraints

- 本计划实施前必须重新读取仓库根、`apps/desktop`、`apps/desktop/src`、`apps/desktop/src-tauri` 和 `apps/backend/agent-server` 的适用 `AGENTS.md`；后续规则变化时以最新文件为准。
- 当前 code、configuration 和实际 test 输出高于本计划。发现实现与计划假设不一致时，先更新已批准 spec 与本计划，再继续实施；不得静默偏航。
- 当前工作树已经包含用户修改：根 `AGENTS.md`、`.codex/**`、已删除的 `apps/desktop/docs/frontend-target-architecture.md` 和 `docs/superpowers/**`。不得 reset、restore、覆盖、格式化或提交无关修改。每个提交只显式 stage 本任务在该任务中实际修改的路径。
- 全程使用 pnpm；不得创建 `package-lock.json`，不得运行 npm 或 npx。官方 CLI 命令使用 `pnpm dlx ...@latest`，安装 project dependency 使用 `pnpm add`。
- `src/app` 保持 routing-only。除 `globals.css`、Next.js special files 和最近 `__tests__/` 外，不得放 product component、hook、state、story 或通用 lib。
- 不得创建 `_private`、`_bootstrap`、`_providers`、`_shell`、`_workbench`、`features`、`workbench`、`chat-panels`、`chat-session` 或泛化 `providers/`。
- 不新增 Settings、Plugins 或其他示例页面；本轮只迁移当前根聊天界面及 Artifact 占位。
- 整个 Desktop 只有 `src/app/layout.tsx` 一个包含 `html`/`body` 的 Root Layout；`(chat)` 是 nested layout，不是第二个 Root Layout。
- shadcn 与 assistant-ui 官方 registry 文件最终保持官方路径、文件名、扩展名和大小写。不得手工创建来源兼容副本，不得维护 provenance/hash 系统，不得修改官方生成文件来适配旧测试。当前 `thread.aui.tsx` 已存在由错误 alias 生成的 doubled imports；它必须在修正 alias 后通过 assistant-ui 官方 registry 项重新生成。当前 shadcn CLI 4.19.1 在根级 `components: "@/components"` alias 下会把 assistant-ui registry 的 `components/assistant-ui/elements/*` 展平到 `src/components/*`；CLI 完成后只允许把这些已生成文件机械移动到 registry 声明的嵌套目录，绝不改内容或保留副本。实施时还发现 registry 主线的 `tool-fallback.aui.tsx` 使用了已发布 `@assistant-ui/react@0.15.17` 尚未导出的 approval API；因此保留当前包契约下已有的官方文件内容，直到依赖与 registry 版本同步，不手工引入未发布 API。
- assistant-ui 入口固定为 `@/components/MyAssistant.tsx`，保留当前由 Tauri lifecycle 传入 `apiUrl` 与 `assistantId` 的 typed props，不改为未经验证的 public environment source。
- `next-themes` 是唯一主题状态 owner；删除自研 theme store/type。Root Layout 按 shadcn Next.js 方案使用 `attribute="class"`、`defaultTheme="system"`、`enableSystem`、`disableTransitionOnChange` 和 `suppressHydrationWarning`。
- Agent Server process、readiness、typed IPC、safe error 和 E2E seam 行为必须保留；只把 Frontend owner 从旧 Bootstrap/ControlPlane 名称迁到 `lib/agent-server` 与 `hooks/use-agent-server-lifecycle.ts`。Frontend 不接管 Tauri process supervision。
- `@artifact` 只实现标题和真实 Empty 占位。已确认删除旧的关闭/重新打开、记忆宽度和 compact overlay 状态；只保留 shadcn Resizable 的基础指针/键盘分隔条。
- Jest/component tests 必须放在最近 owner 的 `__tests__/`；Playwright 只放 `apps/desktop/tests/e2e`。不建立集中式 unit-test tree。
- `apps/desktop/public/` 必须创建且不得放 `.gitkeep` 或假资源。Git 不跟踪空目录，因此 E2E 静态资源门禁只有在用户放入至少一个真实资源后才能通过；实施者不得伪造资源来让测试变绿。
- 保持 `next.config.mjs` 的 `output: "export"` 与 Tauri `frontendDist: "../out"`。不得引入 Server Actions、运行时 Request Route Handler、Proxy、ISR、Intercepting Routes、无静态参数的动态 route 或默认 Image Optimization server。
- 每次改动先写/迁移失败测试，再写最小实现，再运行 focused test。官方 CLI 生成和纯重命名使用可执行结构/引用检查代替虚构 unit test。
- 每项“通过”必须来自本次真实命令输出。端口、credential、真实 Tauri window 或外部服务阻止验证时，记录精确 command、exit code/错误和“未验证”，不得改写为通过。
- 下文每个 commit checkpoint 只在实施会话已获得提交授权时执行；否则跳过 commit 命令，但不能跳过测试、diff 审查或任务边界。不得 stage 本任务开始前已经存在的用户修改。

## Official Contracts Used by This Plan

- [Next.js Project Structure — Store project files outside of `app`](https://nextjs.org/docs/app/getting-started/project-structure#store-project-files-outside-of-app)
- [Next.js Project Structure — Route Groups](https://nextjs.org/docs/app/getting-started/project-structure#organize-routes-without-affecting-the-url-path)
- [Next.js Parallel Routes](https://nextjs.org/docs/app/api-reference/file-conventions/parallel-routes)
- [Next.js Static Exports](https://nextjs.org/docs/app/guides/static-exports)
- [Next.js `public` folder](https://nextjs.org/docs/app/api-reference/file-conventions/public-folder)
- [shadcn/ui Dark Mode — Next.js](https://ui.shadcn.com/docs/dark-mode/next)
- [shadcn/ui Sidebar](https://ui.shadcn.com/docs/components/sidebar)
- [shadcn/ui Resizable](https://ui.shadcn.com/docs/components/resizable)
- [assistant-ui LangGraph Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)

## Final Source Ownership Map

```text
apps/desktop/
├── public/                                      # 用户真实静态资源；不放占位文件
├── src/
│   ├── app/
│   │   ├── globals.css
│   │   ├── layout.tsx                          # 唯一 Root Layout + 全局 Desktop shell
│   │   ├── __tests__/
│   │   │   └── layout.test.tsx
│   │   └── (chat)/
│   │       ├── layout.tsx                      # children + @artifact + shadcn Resizable
│   │       ├── __tests__/
│   │       │   └── layout.test.tsx
│   │       ├── (conversation)/
│   │       │   ├── layout.tsx
│   │       │   ├── page.tsx                    # URL `/` 的唯一普通 page owner
│   │       │   └── __tests__/
│   │       │       ├── layout.test.tsx
│   │       │       └── page.test.tsx
│   │       └── @artifact/
│   │           ├── layout.tsx
│   │           ├── page.tsx
│   │           └── __tests__/
│   │               ├── layout.test.tsx
│   │               └── page.test.tsx
│   ├── components/
│   │   ├── MyAssistant.tsx
│   │   ├── theme-provider.tsx
│   │   ├── mode-toggle.tsx
│   │   ├── __tests__/
│   │   │   ├── MyAssistant.test.tsx
│   │   │   ├── theme-provider.test.tsx
│   │   │   └── mode-toggle.test.tsx
│   │   ├── assistant-ui/elements/              # 现有 assistant-ui registry 文件原样保留
│   │   ├── app/
│   │   │   ├── title-bar.tsx
│   │   │   ├── window-controls.ts
│   │   │   ├── primary-sidebar.tsx
│   │   │   └── __tests__/
│   │   │       ├── title-bar.test.tsx
│   │   │       ├── window-controls.test.ts
│   │   │       └── primary-sidebar.test.tsx
│   │   ├── chat/
│   │   │   ├── conversation/
│   │   │   │   ├── conversation-header.tsx
│   │   │   │   └── __tests__/conversation-header.test.tsx
│   │   │   └── artifact/
│   │   │       ├── artifact-header.tsx
│   │   │       ├── artifact-empty.tsx
│   │   │       └── __tests__/
│   │   │           ├── artifact-header.test.tsx
│   │   │           └── artifact-empty.test.tsx
│   │   └── ui/                                 # shadcn registry output
│   ├── hooks/
│   │   ├── use-attachment-src.ts               # assistant-ui 官方 dependency
│   │   ├── use-copy-to-clipboard.ts            # assistant-ui 官方 dependency
│   │   ├── use-mobile.ts                       # shadcn Sidebar 官方 dependency
│   │   ├── use-agent-server-lifecycle.ts
│   │   └── __tests__/use-agent-server-lifecycle.test.tsx
│   ├── lib/
│   │   ├── agent-server/
│   │   │   ├── agent-server-lifecycle.ts
│   │   │   ├── e2e-agent-server-lifecycle.ts
│   │   │   └── __tests__/
│   │   │       ├── agent-server-lifecycle.test.ts
│   │   │       └── e2e-agent-server-lifecycle.test.ts
│   │   ├── range.ts
│   │   └── utils.ts
│   └── stories/chat-layout.stories.tsx
└── tests/e2e/chat.spec.ts
```

## Task 1: Freeze the Baseline and Establish Official Registry Paths

**Files:**

- Modify: `.gitignore`
- Modify: `apps/desktop/components.json`
- Modify: `apps/desktop/tsconfig.json`
- Modify: `apps/desktop/package.json`
- Modify: `apps/desktop/pnpm-lock.yaml`
- Create through shadcn CLI: `apps/desktop/src/components/ui/alert.tsx`
- Create through shadcn CLI: `apps/desktop/src/components/ui/dropdown-menu.tsx`
- Create through shadcn CLI: `apps/desktop/src/components/ui/empty.tsx`
- Create through shadcn CLI: `apps/desktop/src/components/ui/input.tsx`
- Create through shadcn CLI: `apps/desktop/src/components/ui/resizable.tsx`
- Create through shadcn CLI: `apps/desktop/src/components/ui/separator.tsx`
- Create through shadcn CLI: `apps/desktop/src/components/ui/sheet.tsx`
- Create through shadcn CLI: `apps/desktop/src/components/ui/sidebar.tsx`
- Create through shadcn CLI: `apps/desktop/src/components/ui/spinner.tsx`
- Create through shadcn CLI: `apps/desktop/src/hooks/use-mobile.ts`
- Regenerate through the official assistant-ui registry: `apps/desktop/src/components/assistant-ui/elements/**`
- Regenerate official dependencies when listed by that registry item: `apps/desktop/src/hooks/use-attachment-src.ts`
- Regenerate official dependencies when listed by that registry item: `apps/desktop/src/hooks/use-copy-to-clipboard.ts`
- Create locally: `apps/desktop/public/`

**Interfaces:**

- `components.json` aliases are exactly `components: "@/components"`, `ui: "@/components/ui"`, `hooks: "@/hooks"`, `lib: "@/lib"`, `utils: "@/lib/utils"`.
- `@/*` remains the only TypeScript source alias; the doubled assistant-ui compatibility alias is removed.
- `next-themes` becomes a direct Desktop dependency.
- Existing shadcn core files are not overwritten by the core-component install. The affected assistant-ui registry item is deliberately regenerated after a reviewed dry run because its current doubled import path is invalid once the compatibility alias is removed. With shadcn CLI 4.19.1, the root alias materializes the registry files one directory too high; the plan therefore includes a content-preserving mechanical move into the official `components/assistant-ui/elements` path.

- [ ] **Step 1: Record the protected dirty-worktree baseline.**

Run from repository root:

```powershell
git status --short
git diff -- .codex AGENTS.md apps/desktop/docs/frontend-target-architecture.md
git ls-files --others --exclude-standard -- docs/superpowers
```

Save the output in the execution notes. Treat every listed pre-existing path as user-owned. In particular, keep the existing deletion of `apps/desktop/docs/frontend-target-architecture.md`; do not restore it just to delete it again later.

- [ ] **Step 2: Demonstrate the current registry/config contract is red.**

Run from `apps/desktop`:

```powershell
$config = Get-Content -LiteralPath components.json -Raw | ConvertFrom-Json
if ($config.aliases.components -ne '@/components') { throw "components alias is not yet official" }
if (-not (Test-Path -LiteralPath 'src/components/ui/sidebar.tsx')) { throw "shadcn Sidebar is not yet installed" }
if (-not (Test-Path -LiteralPath 'src/hooks/use-mobile.ts')) { throw "shadcn use-mobile hook is not yet installed" }
```

Expected: the command fails on the current `@/components/assistant-ui/elements` alias and/or missing official files. This is the pre-change contract failure.

- [ ] **Step 3: Correct aliases and generated-file policy before invoking the CLI.**

Use `apply_patch` to:

1. change only `components.json.aliases.components` to `@/components` while retaining the current assistant-ui registry URL and `src/app/globals.css` Tailwind entry;
2. remove `@/components/assistant-ui/elements/assistant-ui/elements/*` from `tsconfig.json.paths` while retaining `@/*: ["./src/*"]`;
3. add `next-env.d.ts` to the repository `.gitignore` beside other Next.js generated output.

Then verify:

```powershell
pnpm exec shadcn info --json
```

The output must report Next.js, `srcDirectory: true`, RSC/TypeScript/Tailwind v4, and the corrected aliases. If the installed CLI reports a different current official filename or dependency than this plan, update the spec and plan before generating files.

- [ ] **Step 4: Install the official theme dependency and preview shadcn changes.**

Run from `apps/desktop`:

```powershell
pnpm add next-themes
pnpm dlx shadcn@latest add alert dropdown-menu empty input resizable separator sheet sidebar spinner --dry-run
pnpm dlx shadcn@latest add @assistant-ui/thread --dry-run
```

Review both dry runs. The core shadcn run must add the listed missing components plus `src/hooks/use-mobile.ts`; identical existing Button/Skeleton/Tooltip files must be skipped, not overwritten. The assistant-ui dry run must report the current CLI behavior explicitly: registry file contents come from the official item, hook dependencies resolve under `src/hooks`, and the CLI may report `src/components/<file>` even though `shadcn view` declares `components/assistant-ui/elements/<file>`. If the registry item/file list or content differs, update the spec and plan before writing.

- [ ] **Step 5: Generate the official shadcn source.**

Run:

```powershell
pnpm dlx shadcn@latest add alert dropdown-menu empty input resizable separator sheet sidebar spinner --yes
pnpm dlx shadcn@latest add @assistant-ui/thread --yes --overwrite
```

`--overwrite` is intentionally limited to the reviewed assistant-ui registry run so the existing invalid generated imports are replaced by current official output. With the observed CLI flattening, move only the generated assistant-ui files from `src/components` into `src/components/assistant-ui/elements` after generation, preserving bytes and official basenames. Abort if the dry run includes an OpenDesign-owned file outside the expected registry files, the two official hooks, or official `components/ui` dependencies not already reviewed.

Immediately review source ownership by path rather than adding custom metadata:

```powershell
git diff -- src/components/assistant-ui/elements src/components/ui src/hooks/use-attachment-src.ts src/hooks/use-copy-to-clipboard.ts src/hooks/use-mobile.ts components.json package.json pnpm-lock.yaml
rg -n "@/components/assistant-ui/elements/assistant-ui/elements" src tsconfig.json components.json
```

Expected: the duplicated import path has zero matches, all assistant-ui registry files are under `src/components/assistant-ui/elements`, and no duplicate root copies remain. Official output is accepted as generated source; do not hand-edit it for OpenDesign layout behavior.

- [ ] **Step 6: Create the real public source directory without a placeholder.**

Run from repository root:

```powershell
New-Item -ItemType Directory -Path 'apps/desktop/public' -Force | Out-Null
if (-not (Test-Path -LiteralPath 'apps/desktop/public' -PathType Container)) { throw 'public directory was not created' }
if (Test-Path -LiteralPath 'apps/desktop/public/.gitkeep') { throw 'public must not contain a placeholder' }
```

Record that an empty directory is present locally but cannot be represented in Git until the user adds a real asset. Do not solve this Git limitation with `.gitkeep`, a generated blank image, or a README served as a public asset.

- [ ] **Step 7: Verify the configuration slice.**

Run from `apps/desktop`:

```powershell
pnpm run typecheck
pnpm run lint
pnpm run format:check
```

Also run:

```powershell
$config = Get-Content -LiteralPath components.json -Raw | ConvertFrom-Json
$expected = @{
  components = '@/components'
  ui = '@/components/ui'
  hooks = '@/hooks'
  lib = '@/lib'
  utils = '@/lib/utils'
}
foreach ($entry in $expected.GetEnumerator()) {
  if ($config.aliases.($entry.Key) -ne $entry.Value) { throw "invalid alias: $($entry.Key)" }
}
if (Test-Path -LiteralPath 'package-lock.json') { throw 'package-lock.json is forbidden' }
```

- [ ] **Step 8: Commit the registry baseline if commits are authorized.**

Stage only the paths listed in this task; do not stage the empty `public/` or any pre-existing user path:

```powershell
git add -- .gitignore apps/desktop/components.json apps/desktop/tsconfig.json apps/desktop/package.json apps/desktop/pnpm-lock.yaml apps/desktop/src/components/assistant-ui/elements apps/desktop/src/components/ui apps/desktop/src/hooks/use-attachment-src.ts apps/desktop/src/hooks/use-copy-to-clipboard.ts apps/desktop/src/hooks/use-mobile.ts
git diff --cached --check
git commit -m "chore(desktop): align official component registry paths"
```

## Task 2: Replace the Custom Theme Store with the Official shadcn Next.js Pattern

**Files:**

- Create: `apps/desktop/src/components/theme-provider.tsx`
- Create: `apps/desktop/src/components/mode-toggle.tsx`
- Create: `apps/desktop/src/components/__tests__/theme-provider.test.tsx`
- Create: `apps/desktop/src/components/__tests__/mode-toggle.test.tsx`
- Keep temporarily: `apps/desktop/src/app/_providers/theme-provider.tsx`
- Keep temporarily: `apps/desktop/src/stores/theme-store.ts`
- Keep temporarily: `apps/desktop/src/types/theme.ts`

**Interfaces:**

```ts
export function ThemeProvider(
  props: React.ComponentProps<typeof NextThemesProvider>,
): React.ReactElement;

export function ModeToggle(): React.ReactElement;
```

`ModeToggle` presents exactly three user choices mapped to `setTheme("light")`, `setTheme("dark")`, and `setTheme("system")`.

- [ ] **Step 1: Write failing ThemeProvider tests.**

Create `src/components/__tests__/theme-provider.test.tsx`. Mock `next-themes` at the module boundary and assert that:

1. children render;
2. `attribute="class"`, `defaultTheme="system"`, `enableSystem`, and `disableTransitionOnChange` pass through unchanged;
3. the wrapper does not import `@/stores/theme-store`.

Run:

```powershell
pnpm exec jest --runInBand --runTestsByPath src/components/__tests__/theme-provider.test.tsx
```

Expected: FAIL because `@/components/theme-provider` does not exist.

- [ ] **Step 2: Implement the official ThemeProvider file.**

Create exactly `src/components/theme-provider.tsx`:

```tsx
"use client";

import * as React from "react";
import { ThemeProvider as NextThemesProvider } from "next-themes";

export function ThemeProvider({
  children,
  ...props
}: React.ComponentProps<typeof NextThemesProvider>) {
  return <NextThemesProvider {...props}>{children}</NextThemesProvider>;
}
```

Run the focused test and require PASS.

- [ ] **Step 3: Write failing ModeToggle interaction tests.**

Create `src/components/__tests__/mode-toggle.test.tsx`. Mock `useTheme` with a stable `setTheme` spy, render `ModeToggle`, open the button named `切换主题`, and click each menu item. Assert calls in this order:

```ts
expect(setTheme).toHaveBeenNthCalledWith(1, "light");
expect(setTheme).toHaveBeenNthCalledWith(2, "dark");
expect(setTheme).toHaveBeenNthCalledWith(3, "system");
```

Run:

```powershell
pnpm exec jest --runInBand --runTestsByPath src/components/__tests__/mode-toggle.test.tsx
```

Expected: FAIL because `@/components/mode-toggle` does not exist.

- [ ] **Step 4: Implement ModeToggle from the shadcn Next.js example.**

Create `src/components/mode-toggle.tsx` with the official composition shape: a client component using `Sun`, `Moon`, shadcn `Button`, shadcn `DropdownMenu*`, and `useTheme`. Use these exact actions and accessible labels:

```tsx
"use client";

import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export function ModeToggle() {
  const { setTheme } = useTheme();

  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={<Button aria-label="切换主题" size="icon" variant="ghost" />}>
        <Sun aria-hidden="true" className="size-4 scale-100 rotate-0 transition-all dark:scale-0 dark:-rotate-90" />
        <Moon aria-hidden="true" className="absolute size-4 scale-0 rotate-90 transition-all dark:scale-100 dark:rotate-0" />
        <span className="sr-only">切换主题</span>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem onClick={() => setTheme("light")}>浅色</DropdownMenuItem>
        <DropdownMenuItem onClick={() => setTheme("dark")}>深色</DropdownMenuItem>
        <DropdownMenuItem onClick={() => setTheme("system")}>跟随系统</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
```

The current generated Base UI shadcn component uses its generated trigger API as the source of truth. If its exact trigger composition differs, retain the same official generated API and the exact behavior/accessibility contract above; do not patch the registry file.

- [ ] **Step 5: Run the complete theme slice.**

```powershell
pnpm exec jest --runInBand --runTestsByPath src/components/__tests__/theme-provider.test.tsx src/components/__tests__/mode-toggle.test.tsx
pnpm run typecheck
pnpm run lint
```

Do not delete the old theme files yet; the current Root composition still imports them until Task 5 performs the atomic route switch.

- [ ] **Step 6: Commit the official theme components if authorized.**

```powershell
git add -- apps/desktop/src/components/theme-provider.tsx apps/desktop/src/components/mode-toggle.tsx apps/desktop/src/components/__tests__/theme-provider.test.tsx apps/desktop/src/components/__tests__/mode-toggle.test.tsx
git diff --cached --check
git commit -m "feat(desktop): add official theme controls"
```

## Task 3: Move Agent Server Lifecycle to Its Real `lib` and `hook` Owners

**Files:**

- Create: `apps/desktop/src/lib/agent-server/agent-server-lifecycle.ts`
- Create: `apps/desktop/src/lib/agent-server/e2e-agent-server-lifecycle.ts`
- Create: `apps/desktop/src/lib/agent-server/__tests__/agent-server-lifecycle.test.ts`
- Create: `apps/desktop/src/lib/agent-server/__tests__/e2e-agent-server-lifecycle.test.ts`
- Create: `apps/desktop/src/hooks/use-agent-server-lifecycle.ts`
- Create: `apps/desktop/src/hooks/__tests__/use-agent-server-lifecycle.test.tsx`
- Read/migrate tests from: `apps/desktop/src/app/_bootstrap/__tests__/*`
- Keep old `_bootstrap` files temporarily until Task 5 switches all consumers.

**Interfaces:**

```ts
export type AgentServerLifecycleClient = {
  start(): Promise<AgentServerConnection>;
  getStatus(): Promise<AgentServerLifecycleSnapshot>;
  stop(): Promise<void>;
  subscribe(
    listener: (snapshot: AgentServerLifecycleSnapshot) => void,
  ): Promise<() => void>;
};

export function createTauriAgentServerLifecycleClient(): AgentServerLifecycleClient;

export type AgentServerLifecycleSelectionOptions = {
  readonly e2eEnabled: string | undefined;
  readonly e2eAgentServerUrl: unknown;
  readonly loadE2eClient?: () => Promise<E2eAgentServerLifecycleModule>;
};

export async function createAgentServerLifecycleClient(
  options: AgentServerLifecycleSelectionOptions,
): Promise<AgentServerLifecycleClient>;

export type AgentServerLifecycleState =
  | { readonly phase: "selectingClient" }
  | { readonly phase: "booting" }
  | { readonly phase: "startingAgentServer" }
  | { readonly phase: "waitingForReadiness" }
  | { readonly phase: "ready"; readonly connection: AgentServerConnection }
  | { readonly phase: "failed"; readonly error: AgentServerPublicError };

export type UseAgentServerLifecycleResult = {
  readonly state: AgentServerLifecycleState;
  readonly retry: () => Promise<void>;
};

export function useAgentServerLifecycle(
  options?: UseAgentServerLifecycleOptions,
): UseAgentServerLifecycleResult;
```

- [ ] **Step 1: Migrate the typed-client tests first and make them fail at the new path.**

Copy the assertions—not the old architecture names—from:

- `_bootstrap/__tests__/agent-server-control-plane.test.ts`;
- `_bootstrap/__tests__/control-plane-selection.test.ts`;
- `_bootstrap/__tests__/e2e-agent-server-control-plane.test.ts`.

The new `agent-server-lifecycle.test.ts` must cover:

1. exact-key connection validation;
2. loopback-only HTTP URL and port range;
3. assistant ID validation;
4. safe public error validation;
5. every lifecycle snapshot variant;
6. invalid Tauri response fallback categories;
7. `start_agent_server`, `get_agent_server_status`, `stop_agent_server` and lifecycle-event calls;
8. explicit `NEXT_PUBLIC_OPENDESIGN_E2E=1` plus validated loopback URL selection;
9. invalid/missing E2E config falling back to the Tauri client;
10. dynamic E2E module loading only for the validated E2E branch.

The E2E lifecycle test must preserve browser-only fixture start/status/stop/subscribe behavior.

Run:

```powershell
pnpm exec jest --runInBand --runTestsByPath src/lib/agent-server/__tests__/agent-server-lifecycle.test.ts src/lib/agent-server/__tests__/e2e-agent-server-lifecycle.test.ts
```

Expected: FAIL because the target modules do not exist.

- [ ] **Step 2: Move the typed boundary without changing behavior.**

Use the current `_bootstrap/agent-server-control-plane.ts` as the implementation source. Create `lib/agent-server/agent-server-lifecycle.ts` and apply this complete rename table:

| Old symbol | New symbol |
| --- | --- |
| `AgentServerControlPlane` | `AgentServerLifecycleClient` |
| `createTauriAgentServerControlPlane` | `createTauriAgentServerLifecycleClient` |
| `ControlPlaneSelectionOptions` | `AgentServerLifecycleSelectionOptions` |
| `createAgentServerControlPlane` | `createAgentServerLifecycleClient` |
| `E2EControlPlaneModule` | `E2eAgentServerLifecycleModule` |
| `loadE2EControlPlane` | `loadE2eClient` |
| `createE2eAgentServerControlPlane` | `createE2eAgentServerLifecycleClient` |

Merge the current selection function into this same file because the approved target tree has no third selection module. Keep the existing exact validation, safe error conversion, Tauri command names, event name, explicit E2E flag, loopback validation and lazy dynamic import. Only user-facing fallback messages may replace “control plane” with “Agent Server lifecycle”.

Create `e2e-agent-server-lifecycle.ts` from the current E2E implementation, changing only imports/exports and architecture terminology. Do not change its deterministic behavior.

Run the two focused lib tests and require PASS.

- [ ] **Step 3: Write the lifecycle hook tests before extracting the old Provider state machine.**

Create `hooks/__tests__/use-agent-server-lifecycle.test.tsx`. Use `renderHook`, deferred promises and a fake `AgentServerLifecycleClient`. Migrate all meaningful assertions from `desktop-bootstrap-provider.test.tsx` and `desktop-client-root.test.tsx`, with these required cases:

1. `selectingClient` while the async client factory is unresolved;
2. subscription is established before `getStatus`;
3. stopped status starts the server exactly once;
4. starting/waiting snapshots become visible phases;
5. ready exposes the validated connection;
6. safe failure exposes category/message/retryable;
7. simultaneous retry calls return the same Promise and invoke one recovery;
8. ready during retry resolves the retry Promise;
9. failed during retry rejects it with the public error;
10. stale async completions cannot overwrite a newer lifecycle event;
11. unmount unsubscribes and rejects a pending retry without calling `stop`;
12. E2E/Tauri client selection failure becomes a retryable `serverExited` failure.

Run:

```powershell
pnpm exec jest --runInBand --runTestsByPath src/hooks/__tests__/use-agent-server-lifecycle.test.tsx
```

Expected: FAIL because the hook does not exist.

- [ ] **Step 4: Extract the state machine into the hook, not a Provider or Context.**

Create `hooks/use-agent-server-lifecycle.ts` as a client module. Move the current Provider's operation counter, subscription-first bootstrap, stale-result protection, retry deduplication and cleanup into the hook. The default factory is:

```ts
const defaultClientFactory = () =>
  createAgentServerLifecycleClient({
    e2eEnabled: process.env.NEXT_PUBLIC_OPENDESIGN_E2E,
    e2eAgentServerUrl:
      process.env.NEXT_PUBLIC_OPENDESIGN_E2E_AGENT_SERVER_URL,
  });
```

Expose a test seam only at the concrete dependency:

```ts
export type UseAgentServerLifecycleOptions = {
  readonly createClient?: () => Promise<AgentServerLifecycleClient>;
};
```

Do not export a React Context, Provider, “bootstrap model”, control-plane abstraction or application root wrapper. The page that owns the conversation consumes this hook directly.

- [ ] **Step 5: Prove parity with the old lifecycle behavior.**

Run:

```powershell
pnpm exec jest --runInBand --runTestsByPath src/lib/agent-server/__tests__/agent-server-lifecycle.test.ts src/lib/agent-server/__tests__/e2e-agent-server-lifecycle.test.ts src/hooks/__tests__/use-agent-server-lifecycle.test.tsx
pnpm run typecheck
pnpm run lint
```

Search the new files:

```powershell
rg -n "ControlPlane|control plane|Bootstrap|Provider|Context" src/lib/agent-server src/hooks/use-agent-server-lifecycle.ts src/hooks/__tests__/use-agent-server-lifecycle.test.tsx
```

Expected: zero architecture-name matches. A type name from an external library is not expected in this slice.

- [ ] **Step 6: Commit the new lifecycle owners if authorized.**

```powershell
git add -- apps/desktop/src/lib/agent-server apps/desktop/src/hooks/use-agent-server-lifecycle.ts apps/desktop/src/hooks/__tests__/use-agent-server-lifecycle.test.tsx
git diff --cached --check
git commit -m "refactor(desktop): move agent lifecycle outside app routes"
```

## Task 4: Create the Official and Product Component Owners

**Files:**

- Create: `apps/desktop/src/components/MyAssistant.tsx`
- Create: `apps/desktop/src/components/__tests__/MyAssistant.test.tsx`
- Create: `apps/desktop/src/components/app/title-bar.tsx`
- Create: `apps/desktop/src/components/app/window-controls.ts`
- Create: `apps/desktop/src/components/app/primary-sidebar.tsx`
- Create: `apps/desktop/src/components/app/__tests__/title-bar.test.tsx`
- Create: `apps/desktop/src/components/app/__tests__/window-controls.test.ts`
- Create: `apps/desktop/src/components/app/__tests__/primary-sidebar.test.tsx`
- Create: `apps/desktop/src/components/chat/conversation/conversation-header.tsx`
- Create: `apps/desktop/src/components/chat/conversation/__tests__/conversation-header.test.tsx`
- Create: `apps/desktop/src/components/chat/artifact/artifact-header.tsx`
- Create: `apps/desktop/src/components/chat/artifact/artifact-empty.tsx`
- Create: `apps/desktop/src/components/chat/artifact/__tests__/artifact-header.test.tsx`
- Create: `apps/desktop/src/components/chat/artifact/__tests__/artifact-empty.test.tsx`
- Keep old source files temporarily until Task 5 switches route ownership.

**Interfaces:**

```ts
export type MyAssistantProps = {
  apiUrl: string;
  assistantId: string;
};

export type TitleBarProps = {
  readonly controls?: WindowControls;
};

export function PrimarySidebar(): React.ReactElement;
export function ConversationHeader(): React.ReactElement;
export function ArtifactHeader(): React.ReactElement;
export function ArtifactEmpty(): React.ReactElement;
```

- [ ] **Step 1: Move the MyAssistant contract test to the official location and make it fail.**

Create `components/__tests__/MyAssistant.test.tsx` from the current feature test. It must mock `useStreamRuntime`, `AssistantRuntimeProvider` and `Thread`, then assert:

```ts
expect(useStreamRuntime).toHaveBeenCalledWith({
  apiUrl: "http://127.0.0.1:8123",
  assistantId: "agent",
});
```

It must also prove the returned runtime reaches `AssistantRuntimeProvider` and `Thread` renders once. Run the new test and expect module-not-found failure.

- [ ] **Step 2: Move MyAssistant without redesigning assistant-ui.**

Create `components/MyAssistant.tsx` with the current validated code and exact official imports:

```tsx
"use client";

import { Thread } from "@/components/assistant-ui/elements/thread.aui";
import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";

export type MyAssistantProps = {
  apiUrl: string;
  assistantId: string;
};

export function MyAssistant({ apiUrl, assistantId }: MyAssistantProps) {
  const runtime = useStreamRuntime({ apiUrl, assistantId });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <Thread />
    </AssistantRuntimeProvider>
  );
}
```

Run the focused test and require PASS. Do not create `AssistantRuntimeProvider.tsx`, an agent-server connection component, or a wrapper beneath `components/chat`.

- [ ] **Step 3: Migrate the global-component tests to `components/app/__tests__`.**

Write the new tests before the target files. Preserve all current WindowControls security/no-op/Tauri-dynamic-import cases. The TitleBar test must additionally assert that the theme button named `切换主题` appears before the minimize/maximize/close buttons in DOM order. The PrimarySidebar test must render inside generated `SidebarProvider` and assert:

1. `主导航` exists;
2. only the current Chat navigation item exists and is active;
3. the official Sidebar trigger toggles expanded/collapsed state;
4. no Settings or Plugins entries are invented.

Run and expect target-module failures:

```powershell
pnpm exec jest --runInBand --runTestsByPath src/components/app/__tests__/window-controls.test.ts src/components/app/__tests__/title-bar.test.tsx src/components/app/__tests__/primary-sidebar.test.tsx
```

- [ ] **Step 4: Move WindowControls and TitleBar, then compose ModeToggle.**

Create `components/app/window-controls.ts` by moving the current adapter unchanged: browser-safe no-op, Tauri-only dynamic import, maximize subscription, and no leaked local error detail.

Create `components/app/title-bar.tsx` from the current component with these deliberate changes only:

1. add `"use client"` because Root Layout imports it directly;
2. import WindowControls from `@/components/app/window-controls`;
3. import and render `ModeToggle` immediately before the window-control buttons;
4. retain `data-tauri-drag-region`, accessible button names and injected `controls` test seam.

Run the WindowControls and TitleBar tests and require PASS.

- [ ] **Step 5: Replace the custom sidebar framework with a product composition of the official Sidebar.**

Create `components/app/primary-sidebar.tsx` as a client component. Import the generated primitives from `@/components/ui/sidebar` and compose only:

```text
Sidebar(collapsible="icon", aria-label="主导航")
├── SidebarHeader
│   └── SidebarTrigger
└── SidebarContent
    └── SidebarGroup
        ├── SidebarGroupLabel: OpenDesign
        └── SidebarMenu
            └── SidebarMenuItem
                └── SidebarMenuButton(isActive, tooltip="Chat")
                    ├── MessageSquare
                    └── Chat
```

There is no generic `header/navigation/content/footer` prop API and no separate `sidebar-header.tsx`. Product-specific content belongs directly in this global application component; responsive/collapse behavior remains owned by the generated shadcn Sidebar and `use-mobile.ts`.

Run `primary-sidebar.test.tsx` and require PASS.

- [ ] **Step 6: Write the Conversation and Artifact leaf tests.**

Create tests first with these exact contracts:

- `ConversationHeader` renders a heading named `Chat` inside a header, with no artifact-open/close control.
- `ArtifactHeader` renders a heading named `产物` inside a header.
- `ArtifactEmpty` directly renders the generated shadcn Empty composition and exposes `尚无产物` plus `对话产生的文件和可审查结果将在这里显示。`.
- Neither artifact component accepts an `open`, width, compact-layout or panel-state prop.

Run all three files and expect missing-module failures.

- [ ] **Step 7: Implement only the product leaves needed by the route layouts.**

Implement `ConversationHeader` and `ArtifactHeader` as stateless semantic headers. Implement `ArtifactEmpty` using the generated `Empty`, `EmptyHeader`, `EmptyTitle`, and `EmptyDescription` exports; do not reproduce Empty styling in custom markup and do not create `ArtifactPane`/`ArtifactViewport` replacements.

Run:

```powershell
pnpm exec jest --runInBand --runTestsByPath src/components/chat/conversation/__tests__/conversation-header.test.tsx src/components/chat/artifact/__tests__/artifact-header.test.tsx src/components/chat/artifact/__tests__/artifact-empty.test.tsx
pnpm run typecheck
pnpm run lint
```

- [ ] **Step 8: Verify component ownership before route switching.**

```powershell
$chatDirectories = Get-ChildItem -LiteralPath 'src/components/chat' -Directory | Select-Object -ExpandProperty Name | Sort-Object
if (($chatDirectories -join ',') -ne 'artifact,conversation') { throw "components/chat has an invalid owner" }
rg -n "Workbench|chat-panels|chat-session|ArtifactPane|ArtifactViewport" src/components/app src/components/chat src/components/MyAssistant.tsx
```

Expected: the ownership check passes and the search has zero matches.

- [ ] **Step 9: Commit the new component owners if authorized.**

```powershell
git add -- apps/desktop/src/components/MyAssistant.tsx apps/desktop/src/components/__tests__/MyAssistant.test.tsx apps/desktop/src/components/app apps/desktop/src/components/chat
git diff --cached --check
git commit -m "refactor(desktop): define app and chat component owners"
```

## Task 5: Atomically Switch to the Nested App Router and Remove the Old Architecture

**Files:**

- Modify: `apps/desktop/jest.setup.ts`
- Modify: `apps/desktop/eslint.config.js`
- Modify: `apps/desktop/src/app/layout.tsx`
- Replace: `apps/desktop/src/app/__tests__/app-router-root.test.tsx` with `apps/desktop/src/app/__tests__/layout.test.tsx`
- Create: `apps/desktop/src/app/(chat)/layout.tsx`
- Create: `apps/desktop/src/app/(chat)/__tests__/layout.test.tsx`
- Create: `apps/desktop/src/app/(chat)/(conversation)/layout.tsx`
- Create: `apps/desktop/src/app/(chat)/(conversation)/page.tsx`
- Create: `apps/desktop/src/app/(chat)/(conversation)/__tests__/layout.test.tsx`
- Create: `apps/desktop/src/app/(chat)/(conversation)/__tests__/page.test.tsx`
- Create: `apps/desktop/src/app/(chat)/@artifact/layout.tsx`
- Create: `apps/desktop/src/app/(chat)/@artifact/page.tsx`
- Create: `apps/desktop/src/app/(chat)/@artifact/__tests__/layout.test.tsx`
- Create: `apps/desktop/src/app/(chat)/@artifact/__tests__/page.test.tsx`
- Delete: `apps/desktop/src/app/page.tsx`
- Delete: `apps/desktop/src/app/_bootstrap/**`
- Delete: `apps/desktop/src/app/_providers/**`
- Delete: `apps/desktop/src/app/_shell/**`
- Delete: `apps/desktop/src/app/_workbench/**`
- Delete: `apps/desktop/src/features/**`
- Delete: `apps/desktop/src/stores/theme-store.ts`
- Delete: `apps/desktop/src/stores/__tests__/theme-store.test.ts`
- Delete: `apps/desktop/src/types/theme.ts`

**Interfaces:**

```ts
export default function RootLayout(props: { children: React.ReactNode }): React.ReactElement;

export default function ChatLayout(props: {
  children: React.ReactNode;
  artifact: React.ReactNode;
}): React.ReactElement;

export default function ConversationLayout(props: {
  children: React.ReactNode;
}): React.ReactElement;

export default function ConversationPage(): React.ReactElement;

export default function ArtifactLayout(props: {
  children: React.ReactNode;
}): React.ReactElement;

export default function ArtifactPage(): React.ReactElement;
```

There is no `default.tsx` in `@artifact` at this stage: `/` has a concrete artifact `page.tsx`, there is no alternate slot state to recover on hard navigation, and static export must stay deterministic. Add a fallback later only when a real unmatched slot route exists.

- [ ] **Step 1: Make the react-resizable-panels Jest mock preserve the official wrapper contract.**

The current global mock drops children, ARIA attributes and separator semantics. Update `jest.setup.ts` so `Group`, `Panel`, and `Separator` each spread the remaining DOM-compatible props, preserve children, and forward refs where the actual wrapper expects them. The separator mock must render `role="separator"` and retain `aria-label`; tests must not patch `components/ui/resizable.tsx`.

Run the existing Jest suite once and record any current failures before route changes:

```powershell
pnpm test
```

- [ ] **Step 2: Write the Root Layout test before changing the root.**

Create `app/__tests__/layout.test.tsx` and remove the old architecture-named root test in the same patch. Render `RootLayout` with a `route child` sentinel while mocking only client/environment boundaries. Assert:

1. document language is `zh-CN`;
2. hydration warning suppression remains on `html`;
3. ThemeProvider receives the approved shadcn options;
4. TitleBar and PrimarySidebar persist around the route child;
5. the route viewport is the only application `main` landmark;
6. Root Layout does not import `DesktopClientRoot`, `AppProviders` or `AppShell`.

Run:

```powershell
pnpm exec jest --runInBand --runTestsByPath src/app/__tests__/layout.test.tsx
```

Expected: FAIL against the current root composition.

- [ ] **Step 3: Implement the single Root Layout as the global Desktop shell.**

Use this composition boundary in `app/layout.tsx`:

```tsx
import type { Metadata } from "next";
import type { ReactNode } from "react";

import { ThemeProvider } from "@/components/theme-provider";
import { PrimarySidebar } from "@/components/app/primary-sidebar";
import { TitleBar } from "@/components/app/title-bar";
import {
  SidebarInset,
  SidebarProvider,
} from "@/components/ui/sidebar";
import "@/app/globals.css";

export const metadata: Metadata = {
  title: "OpenDesign",
  description: "OpenDesign 本地优先智能体工作台",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="zh-CN" suppressHydrationWarning>
      <body>
        <ThemeProvider
          attribute="class"
          defaultTheme="system"
          disableTransitionOnChange
          enableSystem
        >
          <div className="flex h-dvh min-h-0 flex-col overflow-hidden bg-background text-foreground">
            <TitleBar />
            <SidebarProvider className="min-h-0 flex-1">
              <PrimarySidebar />
              <SidebarInset
                aria-label="应用内容"
                className="min-h-0 min-w-0 overflow-hidden"
              >
                {children}
              </SidebarInset>
            </SidebarProvider>
          </div>
        </ThemeProvider>
      </body>
    </html>
  );
}
```

Use the generated Sidebar exports exactly. If `SidebarInset` or `SidebarProvider` has a newer official prop signature, adapt only this composition and update the test; never change the registry component. Run the Root Layout test and require PASS.

- [ ] **Step 4: Write the Chat Layout slot test before implementation.**

Create `(chat)/__tests__/layout.test.tsx`. Render the default export with distinct `conversation child` and `artifact slot` sentinels. Assert:

1. both render simultaneously;
2. the conversation sentinel occurs before the artifact sentinel;
3. there is one separator named `调整对话与产物区域宽度`;
4. the layout imports `ResizablePanelGroup`, `ResizablePanel`, and `ResizableHandle` from `@/components/ui/resizable`;
5. there is no close/reopen button, remembered width, overlay, Context or responsive-state hook.

Run and expect module-not-found failure.

- [ ] **Step 5: Implement the named-slot layout directly with shadcn Resizable.**

Create `(chat)/layout.tsx`. Its only props are `children` and `artifact`; compose them as:

```tsx
import type { ReactNode } from "react";

import {
  ResizableHandle,
  ResizablePanel,
  ResizablePanelGroup,
} from "@/components/ui/resizable";

export default function ChatLayout({
  children,
  artifact,
}: {
  children: ReactNode;
  artifact: ReactNode;
}) {
  return (
    <div className="h-full min-h-0 min-w-0 overflow-hidden">
      <ResizablePanelGroup className="h-full" orientation="horizontal">
        <ResizablePanel defaultSize={70} minSize={40}>
          {children}
        </ResizablePanel>
        <ResizableHandle
          aria-label="调整对话与产物区域宽度"
          withHandle
        />
        <ResizablePanel defaultSize={30} minSize={20}>
          {artifact}
        </ResizablePanel>
      </ResizablePanelGroup>
    </div>
  );
}
```

Use the generated wrapper's current official orientation/size prop types if they differ from the snippet, preserving the same two-slot layout and accessible separator contract. Do not add local state. Run the Chat Layout test and require PASS.

- [ ] **Step 6: Write Conversation Layout and Page tests before their files.**

The Conversation Layout test asserts a `region` named `对话区域`, `ConversationHeader`, and its child in a full-height flex column.

The Conversation Page test mocks `useAgentServerLifecycle` and `MyAssistant`, then covers every state:

| Hook state | Required rendering |
| --- | --- |
| `selectingClient` | status `正在初始化桌面连接…` |
| `booting` | status `正在初始化 Agent Server…` |
| `startingAgentServer` | status `正在启动 Agent Server…` |
| `waitingForReadiness` | status `正在等待 Agent Server 就绪…` |
| `failed`, retryable | shadcn Alert with safe message and `重试` Button |
| `failed`, not retryable | shadcn Alert with safe message and no retry Button |
| `ready` | `MyAssistant` receives exactly the connection URL and assistant ID |

The retry test clicks once and asserts the hook's retry function is called once; the page does not implement recovery itself.

Run both tests and expect missing modules.

- [ ] **Step 7: Implement the Conversation route boundary.**

Create `(conversation)/layout.tsx` as a server-compatible layout that directly composes `ConversationHeader` and `{children}` in a `section aria-label="对话区域"`.

Create `(conversation)/page.tsx` with `"use client"`; call `useAgentServerLifecycle()` exactly once. Render `Spinner` for nonterminal phases, `Alert`/`Button` for failure, and this ready branch:

```tsx
<MyAssistant
  apiUrl={state.connection.agentServerUrl}
  assistantId={state.connection.assistantId}
/>
```

Do not create a ChatSession component, runtime Provider file, connection component or route wrapper. Run both focused tests and require PASS.

- [ ] **Step 8: Write and implement the Artifact slot route tests.**

Write tests first:

- `@artifact/layout.test.tsx` asserts an `aside` named `产物区域`, `ArtifactHeader`, and child content.
- `@artifact/page.test.tsx` asserts the default page directly renders `ArtifactEmpty`.

Run and expect missing modules. Then create:

- `@artifact/layout.tsx`: semantic `aside`, `ArtifactHeader`, scroll/overflow-safe child viewport;
- `@artifact/page.tsx`: only `return <ArtifactEmpty />`.

Run both tests and require PASS. Do not add an Artifact business feature, close state, viewport abstraction or `default.tsx`.

- [ ] **Step 9: Update source-boundary lint rules before deleting the old tree.**

Replace the Vite-era `restrictedPathZones` in `eslint.config.js` with these ownership zones:

```js
const restrictedPathZones = [
  {
    target: [
      "./src/components",
      "./src/hooks",
      "./src/lib",
      "./src/stories",
    ],
    from: "./src/app",
    message: "Outside-app code must not depend on App Router composition.",
  },
  {
    target: "./src/components/app",
    from: "./src/components/chat",
    message: "Global app components must not depend on chat product components.",
  },
  {
    target: "./src/components/chat/conversation",
    from: "./src/components/chat/artifact",
    message: "Conversation components must not depend on Artifact components.",
  },
  {
    target: "./src/components/chat/artifact",
    from: "./src/components/chat/conversation",
    message: "Artifact components must not depend on Conversation components.",
  },
];
```

Retain the `@/` parent-relative import rule. Retain upstream ignores for `components/assistant-ui/elements/**`, `components/ui/**`, `use-attachment-src.ts`, and `use-copy-to-clipboard.ts`; add only generated `src/hooks/use-mobile.ts` to that upstream list. Do not exclude OpenDesign-owned app/chat/lifecycle source from lint.

- [ ] **Step 10: Delete old owners in one reviewed patch.**

After all new focused tests pass, use `apply_patch` to delete every tracked file under:

```text
apps/desktop/src/app/_bootstrap/
apps/desktop/src/app/_private/
apps/desktop/src/app/_providers/
apps/desktop/src/app/_shell/
apps/desktop/src/app/_workbench/
apps/desktop/src/features/
```

Also delete:

```text
apps/desktop/src/app/page.tsx
apps/desktop/src/stores/theme-store.ts
apps/desktop/src/stores/__tests__/theme-store.test.ts
apps/desktop/src/types/theme.ts
```

Do not remove `zustand` from `package.json`: the official `src/hooks/use-attachment-src.ts` imports `zustand/react/shallow`, so the dependency remains real.

- [ ] **Step 11: Prove the route switch is structurally complete.**

Run from `apps/desktop`:

```powershell
$forbidden = @(
  'src/features',
  'src/app/_bootstrap',
  'src/app/_private',
  'src/app/_providers',
  'src/app/_shell',
  'src/app/_workbench'
)
foreach ($path in $forbidden) {
  if (Test-Path -LiteralPath $path) { throw "forbidden path remains: $path" }
}

$rootLayouts = @(rg -l "<html|<body" src/app -g 'layout.tsx')
if ($rootLayouts.Count -ne 1 -or $rootLayouts[0].Replace('\','/') -ne 'src/app/layout.tsx') {
  throw "Desktop must have exactly one Root Layout"
}

$ordinaryPages = @(rg --files src/app -g 'page.tsx')
if ($ordinaryPages.Count -ne 2) { throw "Expected conversation and artifact page owners" }

rg -n "Workbench|workbench|chat-panels|chat-session|DesktopClientRoot|AppProviders|AppShell|ArtifactPane|ArtifactViewport" src tests eslint.config.js jest.setup.ts
```

Expected: all structural assertions pass and the final search has zero matches.

- [ ] **Step 12: Run the complete Frontend unit/build gate after the atomic switch.**

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
if (-not (Test-Path -LiteralPath 'out/index.html' -PathType Leaf)) { throw 'static export index is missing' }
```

The build must show the `/` route and produce `out/index.html`. No Next server feature may be added to make the build pass.

- [ ] **Step 13: Commit the App Router switch if authorized.**

Stage only changed Desktop source/config files from this task:

```powershell
git add -A -- apps/desktop/src/app apps/desktop/src/features apps/desktop/src/stores apps/desktop/src/types apps/desktop/jest.setup.ts apps/desktop/eslint.config.js
git diff --cached --check
git diff --cached --name-status
git commit -m "refactor(desktop): compose chat with app router layouts"
```

Verify the staged list contains the intended deletes and additions and none of the task-start dirty paths.

## Task 6: Rename the Deterministic Agent Fixture Without Changing Its Owner or Behavior

**Files:**

- Rename: `apps/backend/agent-server/tests/fixtures/start_workbench_e2e.ps1` → `apps/backend/agent-server/tests/fixtures/start_chat_e2e.ps1`
- Rename: `apps/backend/agent-server/tests/fixtures/workbench.langgraph.json` → `apps/backend/agent-server/tests/fixtures/chat.langgraph.json`
- Rename: `apps/backend/agent-server/tests/fixtures/workbench_deterministic_agent.py` → `apps/backend/agent-server/tests/fixtures/deterministic_chat_agent.py`
- Rename: `apps/backend/agent-server/tests/integration/test_workbench_persistence.py` → `apps/backend/agent-server/tests/integration/test_agent_server_persistence.py`
- Modify: `apps/backend/agent-server/tests/test_langgraph_config.py`
- Modify later in Task 7: `apps/desktop/playwright.config.ts`

**Interfaces:**

- The deterministic graph still exposes assistant ID `agent` at the same loopback server contract.
- The persistence test still proves Agent Server thread/message persistence across server restart; it does not claim Frontend Thread List or resume UI.
- Only names/import/config references change in this task.

- [ ] **Step 1: Enumerate every old fixture reference before moving files.**

Run from repository root:

```powershell
rg -n "start_workbench_e2e|workbench\.langgraph|workbench_deterministic_agent|test_workbench_persistence|test_workbench_graph_uses_the_stable_agent_id" --glob '!docs/superpowers/**' --glob '!docs/CHANGELOG.md'
```

Save the complete result. Every code/config/test result must be consumed by the rename; current long-lived docs are updated in Task 9.

- [ ] **Step 2: Rename exact files with verified literal paths.**

From repository root, first verify that all four sources are files and all four destinations are absent. Then use PowerShell `Move-Item -LiteralPath` for each exact source/destination pair. Do not construct paths from globs and do not move a directory.

- [ ] **Step 3: Update behavior-neutral references.**

Use `apply_patch` to:

1. point `start_chat_e2e.ps1` at `chat.langgraph.json`;
2. point `chat.langgraph.json` at `deterministic_chat_agent.py` with the same graph export;
3. update imports/module references inside the renamed Python test/fixture;
4. rename `test_workbench_graph_uses_the_stable_agent_id` to `test_agent_graph_uses_the_stable_agent_id` without changing its assertion;
5. replace UI-specific descriptions in the persistence test with Agent Server ownership language.

Do not change graph behavior, persistence assertions, ports, assistant ID or runtime dependency.

- [ ] **Step 4: Run focused Agent Server tests.**

Run from `apps/backend/agent-server`:

```powershell
uv run python -m pytest -q tests/test_langgraph_config.py tests/integration/test_agent_server_persistence.py
```

Require PASS. Then run the local owner-required focused suite:

```powershell
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
```

- [ ] **Step 5: Prove old fixture names are absent from code/config/test.**

```powershell
rg -n "start_workbench_e2e|workbench\.langgraph|workbench_deterministic_agent|test_workbench_persistence|test_workbench_graph_uses_the_stable_agent_id" apps/backend/agent-server apps/desktop --glob '!**/docs/**'
```

Expected: zero matches. Generic historical text is not evaluated here.

- [ ] **Step 6: Commit the behavior-neutral fixture rename if authorized.**

```powershell
git add -A -- apps/backend/agent-server/tests/fixtures apps/backend/agent-server/tests/integration apps/backend/agent-server/tests/test_langgraph_config.py
git diff --cached --check
git diff --cached --name-status
git commit -m "test(agent-server): rename deterministic chat fixture"
```

## Task 7: Rebuild Storybook and Playwright Around the Final Chat Layout

**Files:**

- Create: `apps/desktop/src/stories/chat-layout.stories.tsx`
- Rename: `apps/desktop/tests/e2e/workbench-mvp.spec.ts` → `apps/desktop/tests/e2e/chat.spec.ts`
- Modify: `apps/desktop/playwright.config.ts`
- Read: `apps/desktop/public/**` after the user supplies at least one real resource

**Interfaces:**

- Storybook demonstrates the final global shell plus Conversation/Artifact arrangement without importing from `src/app`.
- Playwright retains deterministic stream, Stop, cancellation, second send and single-run-count assertions.
- Playwright replaces old pane close/reopen/width-memory assertions with persistent shell, simultaneous named-slot regions, keyboard resizing, theme persistence/system behavior and a real `public/` resource request.

- [ ] **Step 1: Create a route-independent Storybook composition.**

Create `src/stories/chat-layout.stories.tsx` with title `Desktop/Chat Layout` and fullscreen layout. It may import only:

- `ThemeProvider`;
- `TitleBar`, `PrimarySidebar` and an injected safe `WindowControls` fixture;
- generated `SidebarProvider`/`SidebarInset`;
- generated Resizable primitives;
- `ConversationHeader`, `ArtifactHeader` and `ArtifactEmpty`.

Use a static Conversation body stating that the runtime supplies the chat surface. Do not import `src/app/**`, `MyAssistant`, lifecycle code or a real Agent Server. Provide Light and Dark stories by using Storybook class/theme parameters already supported by the current preview; do not rebuild the deleted compact overlay or artifact close state.

- [ ] **Step 2: Build Storybook before touching E2E.**

Run from `apps/desktop`:

```powershell
pnpm run build-storybook
```

Require PASS and inspect the output for unresolved old imports. Then search:

```powershell
rg -n "Workbench|workbench|ArtifactPane|compact|overlay" src/stories
```

Expected: zero matches.

- [ ] **Step 3: Rename the Playwright spec and update the launcher path.**

Verify the source exists and destination does not, then rename with exact literal paths. Update `playwright.config.ts` from `start_workbench_e2e.ps1` to `start_chat_e2e.ps1`; keep ports `3000` and `8123`, `workers: 1`, `fullyParallel: false`, explicit E2E environment values and no server reuse.

Run:

```powershell
pnpm exec playwright test --list
```

Expected: the renamed `chat.spec.ts` is discovered, but its assertions are not yet considered final.

- [ ] **Step 4: Rewrite the layout portion of the chat E2E first.**

Keep the current request counter and deterministic streamed answer. Replace old Workbench selectors with these final accessible contracts:

```text
banner/window title: 窗口标题栏
navigation: 主导航
main: 应用内容
region: 对话区域
complementary: 产物区域
separator: 调整对话与产物区域宽度
```

Assert Title Bar and Primary Sidebar remain visible, Conversation and Artifact render together, and the Artifact Empty text is present. Focus the separator, press an arrow key appropriate for a horizontal group, and prove one panel's bounding width changes. Delete all assertions for artifact close/reopen, remembered width, compact overlay and `data-remembered-width`.

- [ ] **Step 5: Preserve the assistant-ui runtime behavior test.**

Within the same deterministic test, retain the existing sequence:

1. load `/` and wait for the Message input;
2. send the first message;
3. observe partial text before the full deterministic answer;
4. assert exactly one run-start request;
5. click official Stop and wait for composer recovery;
6. send a second message;
7. see user content and the full deterministic answer;
8. assert the composer clears and total run-start requests equal two.

Selectors continue to use assistant-ui's current accessible roles/names. Do not modify generated Elements to make the old selector pass.

- [ ] **Step 6: Add Light/Dark/System persistence coverage.**

Add a separate test that:

1. opens `切换主题` and selects `深色`;
2. asserts the root `html` has class `dark`;
3. reloads and asserts `dark` persists;
4. changes emulated media to dark, selects `跟随系统`, and asserts dark;
5. changes emulated media to light and asserts the dark class is removed;
6. selects `浅色`, reloads, and asserts light remains selected independently of system.

Use Playwright `page.emulateMedia({ colorScheme: ... })`; do not inspect next-themes internals beyond the browser-visible class and persistence behavior.

- [ ] **Step 7: Add a real-public-resource test with no fabricated asset.**

At the top of `chat.spec.ts`, use Node `fs`/`path` to recursively locate the first regular file under project-root `public/`, derive its URL relative to that directory, URL-encode each segment, and request it with Playwright's `request` fixture. The test must fail with this explicit message when no file exists:

```text
apps/desktop/public must contain at least one user-supplied real static resource
```

Assert the response is successful and non-empty. Do not add a generated asset, `.gitkeep`, fake text file or served README to satisfy this test. This makes the user's real resource an explicit acceptance dependency instead of hiding it.

- [ ] **Step 8: Run deterministic E2E with port preflight.**

From `apps/desktop`, inspect ports without terminating unrelated processes:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 3000,8123 -ErrorAction SilentlyContinue |
  Select-Object LocalAddress,LocalPort,OwningProcess
```

If either port belongs to an unrelated process, report the exact PID/port and leave E2E unverified; do not kill it. If clear, run:

```powershell
pnpm run test:e2e
```

Require PASS for chat, layout, theme and public-resource tests. If the only failure is the explicit no-real-resource gate, keep it red and request the promised real asset rather than weakening the assertion.

- [ ] **Step 9: Commit Storybook/E2E changes if authorized.**

```powershell
git add -A -- apps/desktop/src/stories apps/desktop/tests/e2e apps/desktop/playwright.config.ts
git diff --cached --check
git diff --cached --name-status
git commit -m "test(desktop): verify the app router chat layout"
```

If a real public asset was supplied during implementation, stage it only after confirming with the user that it belongs in the repository.

## Task 8: Turn Removal of Vite-Era Guidance into a Tested Documentation Gate

**Files:**

- Modify: `scripts/check-docs.ps1`
- Modify: `scripts/tests/check-docs.ps1`

**Interfaces:**

- `apps/desktop/docs/frontend-target-architecture.md` is no longer a required document and must be rejected if current guidance links to it.
- Current OpenDesign guidance cannot reintroduce Vite/React Router/Vitest, old Desktop private directories, `src/features`, old application-shell classes, old fixture/test filenames or the obsolete target-document path.
- `docs/CHANGELOG.md` and `docs/superpowers/**` remain explicit historical/task-record exclusions.

- [ ] **Step 1: Write failing checker regression cases first.**

In `scripts/tests/check-docs.ps1`:

1. remove `apps/desktop/docs/frontend-target-architecture.md` from the fixture's required-document list;
2. add `Assert-NotContains`;
3. ensure `New-ValidFixture` initializes Git and tracks its fixture files before invoking the checker;
4. assert a valid fixture passes without the deleted document;
5. assert the checker's output does not demand the deleted document;
6. add one table-driven failure case for each forbidden pattern family below;
7. add a passing case where the same terms occur in `docs/CHANGELOG.md` as past-tense history;
8. add a passing case where migration comparisons occur in `docs/superpowers/specs/example.md`.

Run from repository root:

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
```

Expected: FAIL until the production checker implements the new gate.

- [ ] **Step 2: Define exact forbidden current-guidance pattern families.**

Use a named ordered map in `scripts/check-docs.ps1` so diagnostics identify the violated contract:

```powershell
$obsoleteDesktopGuidancePatterns = [ordered]@{
  'obsolete Desktop target document' = 'frontend-target-architecture\.md'
  'obsolete Desktop feature directory' = 'src[/\\]features|src/features'
  'obsolete Desktop private directory' = '(^|[/\\])_(private|bootstrap|providers|shell|workbench)([/\\]|$)'
  'obsolete Desktop public location' = 'src[/\\]public|src/public'
  'obsolete Desktop dependency direction' = 'app\s*(?:→|->)\s*features\s*(?:→|->)\s*shared'
  'obsolete Desktop shell abstraction' = '\b(DesktopClientRoot|AppProviders|AppShell|ArtifactPane|ArtifactViewport)\b'
  'obsolete Desktop fixture name' = '\b(start_workbench_e2e\.ps1|workbench\.langgraph\.json|workbench_deterministic_agent\.py|test_workbench_persistence\.py|workbench-mvp\.spec\.ts)\b'
  'obsolete Desktop framework guidance' = '\b(Vite|Vitest|React Router)\b|\bVITE_[A-Z0-9_]+\b|vite\.config\.'
}
```

Do not hard-ban the natural-language Chinese word “工作台” across product prose. Code/source and current technical guidance are instead protected by the concrete old names and paths above; manual audit handles ambiguous prose.

- [ ] **Step 3: Implement tracked current-guidance discovery and exclusions.**

Build the scan set from Git-tracked OpenDesign-owned text files, restricted to:

- root/current `README*.md` and `AGENTS.md`;
- `docs/**/*.md`;
- `apps/**/*.md`;
- `apps/desktop/src/**/*.{ts,tsx}`;
- `apps/desktop/tests/**/*.{ts,tsx}`;
- Desktop root `*.{js,mjs,ts,json}` config;
- `apps/backend/agent-server/tests/**/*.{py,json,ps1}`;
- `scripts/**/*.{ps1,md}`.

Exclude only:

- `docs/CHANGELOG.md`;
- `docs/superpowers/**`;
- generated/cache/vendor paths already outside the scan set.

Read each tracked file with `Get-Content -Raw`; apply every regex and report `obsolete Desktop guidance: <label>: <path>`. Continue collecting violations so one run reports all conflicts. Keep existing required-document, registration, link, portability, instruction-budget and Graphify checks unchanged.

- [ ] **Step 4: Remove the obsolete required-document entry.**

Delete `apps/desktop/docs/frontend-target-architecture.md` from `$requiredDocuments` in both scripts. Do not add a replacement document with a synonymous name. The permanent facts remain split among Desktop architecture, Frontend engineering, Design System and repository target architecture.

- [ ] **Step 5: Make every checker regression test pass.**

Run:

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
```

Require all existing tests plus the new valid/deleted-document/legacy-pattern/exclusion cases to pass. Then run the production checker and expect it to fail at this stage only on real current documents that Task 9 must rewrite:

```powershell
pwsh -NoProfile -File scripts/check-docs.ps1
```

Capture the complete violation list; it is the minimum input to Task 9, not a reason to weaken the patterns.

- [ ] **Step 6: Commit the executable documentation contract if authorized.**

```powershell
git add -- scripts/check-docs.ps1 scripts/tests/check-docs.ps1
git diff --cached --check
git commit -m "test(docs): reject obsolete desktop guidance"
```

## Task 9: Rewrite Every Conflicting Current Document from the Final Implementation

**Files that must change if the implementation matches this plan:**

- Modify: `apps/desktop/AGENTS.md`
- Modify: `apps/desktop/src/AGENTS.md`
- Modify: `apps/desktop/README.md`
- Modify: `apps/desktop/docs/README.md`
- Modify: `apps/desktop/docs/architecture.md`
- Modify: `apps/desktop/docs/design-system.md`
- Modify: `apps/desktop/docs/frontend-engineering.md`
- Keep deleted: `apps/desktop/docs/frontend-target-architecture.md`
- Modify: `docs/README.md`
- Modify: `docs/architecture/overview.md`
- Modify: `docs/architecture/target-architecture.md`
- Modify: `docs/status.md`
- Modify: `docs/development/setup.md`
- Modify: `docs/development/testing.md`
- Modify: `docs/development/troubleshooting.md`
- Modify: `apps/backend/agent-server/docs/architecture.md`
- Modify historical wording only where needed: `docs/CHANGELOG.md`

**Files that must be opened and semantically audited even if no search term matches:**

- `AGENTS.md`
- `README.md`
- `docs/product.md`
- `docs/roadmap.md`
- `docs/governance.md`
- `docs/architecture/target-api-server.md`
- `docs/architecture/adr/README.md`
- every ADR under `docs/architecture/adr/`
- `apps/desktop/docs/tauri-engineering.md`
- `apps/desktop/src-tauri/AGENTS.md`
- `apps/backend/agent-server/AGENTS.md`
- `apps/backend/agent-server/docs/README.md`
- all MCP Provider architecture/README/AGENTS documents registered by the checker

**Interfaces:**

- Current architecture claims cite final source/config/test paths, never the spec alone.
- Target documents describe direction and do not claim unverified current capability.
- Status uses only the repository's four approved labels and records actual verification limits.
- No active navigation or checker entry points to the deleted Desktop target document.

- [ ] **Step 1: Produce a tracked-file conflict inventory after code migration.**

Run from repository root:

```powershell
git ls-files -- '*.md' '*.ps1' '*.ts' '*.tsx' '*.js' '*.mjs' '*.json' |
  Where-Object { $_ -notlike 'docs/superpowers/*' -and $_ -ne 'docs/CHANGELOG.md' } |
  ForEach-Object {
    if (Test-Path -LiteralPath $_ -PathType Leaf) {
      Select-String -LiteralPath $_ -Pattern 'Vite','Vitest','React Router','src/features','src/public','_private','_bootstrap','_providers','_shell','_workbench','DesktopClientRoot','AppProviders','AppShell','Workbench','ArtifactPane','frontend-target-architecture.md','VITE_','vite.config','workbench-mvp','start_workbench_e2e','workbench.langgraph','workbench_deterministic_agent','test_workbench_persistence'
    }
  }
```

Classify every match as rewrite, delete/stale reference, or allowed natural-language product description. Do not classify a current technical instruction as history merely to avoid editing it.

- [ ] **Step 2: Rewrite the Desktop-scoped instructions and entry points.**

Update `apps/desktop/AGENTS.md` and `apps/desktop/src/AGENTS.md` to require:

- `src/app` routing-only;
- outside-app `components`/`hooks`/`lib`/`stories` owners;
- the one Root Layout plus `(chat)/(conversation)` and `@artifact` route structure;
- official shadcn/assistant-ui path preservation;
- nearest `__tests__` and Playwright-only `tests/e2e`;
- `next-themes`, static export and Tauri `out/` boundaries;
- the final focused/full commands that really exist.

Update `apps/desktop/README.md` and `apps/desktop/docs/README.md` to describe only current startup/build/test paths and navigate to the three lasting Desktop facts: architecture, Frontend engineering and Design System. Remove every link/name for the deleted target document.

- [ ] **Step 3: Rewrite the three Desktop long-lived architecture/engineering documents.**

Use final code—not the plan—as evidence:

- `architecture.md`: current Root Layout, nested/parallel route composition, lifecycle hook/lib, Tauri IPC, assistant runtime, static `out/` boundary and actual limitations;
- `frontend-engineering.md`: full final source tree, import directions, Client Component boundaries, official-file contract, nearest tests, Storybook/E2E layout, pnpm commands and forbidden obsolete abstractions;
- `design-system.md`: Tailwind/shadcn semantic tokens, next-themes Light/Dark/System, official `components/ui`, official `components/assistant-ui/elements`, global `components/app`, chat `conversation`/`artifact`, and how OpenDesign composition differs from upstream source ownership.

Do not reproduce an entire version-sensitive API manual; link to official docs for evolving APIs and document only repository decisions/evidence.

- [ ] **Step 4: Update repository-level architecture and status.**

Update:

- `docs/architecture/overview.md` from AppShell/Workbench to the verified Root Layout → Chat Layout → Conversation/Artifact composition;
- `docs/architecture/target-architecture.md` from `app → features → shared` to routing-only `src/app` plus outside-app owners;
- `docs/status.md` paths and capability names to final files/tests, preserving the four status labels and marking only actually verified behaviors “已实现并接通”;
- `docs/README.md` navigation and registered-document listing, removing the deleted file;
- `apps/backend/agent-server/docs/architecture.md` references from the old Workbench persistence test to `test_agent_server_persistence.py` and its true Agent Server ownership.

Do not claim Settings, Plugins, multi-thread resume, real model/Tauri smoke, artifact business content or production installer capability unless current evidence proves it.

- [ ] **Step 5: Update operational documentation.**

Update:

- `docs/development/setup.md`: pnpm/Next App Router/Tauri static export startup, supported `NEXT_PUBLIC_OPENDESIGN_E2E*` test seam only where relevant, and no Vite comparison guidance;
- `docs/development/testing.md`: final `__tests__` owners, `chat.spec.ts`, `start_chat_e2e.ps1`, lifecycle hook/lib, theme, named slots, static export and unchanged owner command sets;
- `docs/development/troubleshooting.md`: current Next/Tauri ports, `out/`, lifecycle and deterministic E2E diagnoses without Vite-era variable names;
- `docs/CHANGELOG.md`: retain old names only as clearly past-tense historical facts and add the migration outcome after it has actually completed.

- [ ] **Step 6: Perform the mandatory semantic audit list.**

Open every file listed in this task's audit-only section and compare each Desktop reference to final code/config/test. Leave a file byte-identical when it has no conflict. Record a checklist of reviewed paths in the implementation result; do not create another permanent architecture document merely to record the audit.

If root `AGENTS.md` still contains only correct owner boundaries and current links, preserve the user's existing modification. If an actual conflict requires editing it, show the overlap before patching and keep unrelated user text intact.

- [ ] **Step 7: Eliminate all deleted-document inbound references.**

Run:

```powershell
rg -n "apps/desktop/docs/frontend-target-architecture\.md|frontend-target-architecture\.md" --glob '!docs/superpowers/**' --glob '!docs/CHANGELOG.md' --glob '!scripts/check-docs.ps1' --glob '!scripts/tests/check-docs.ps1'
```

Expected: zero matches in current code, config and current documentation. The checker scripts intentionally retain the deleted filename in regression fixtures and are excluded from this audit. Confirm the file itself remains absent:

```powershell
if (Test-Path -LiteralPath 'apps/desktop/docs/frontend-target-architecture.md') { throw 'obsolete target document must remain deleted' }
```

- [ ] **Step 8: Make the documentation gate green.**

Run:

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check -- '*.md' 'scripts/*.ps1' 'scripts/tests/*.ps1'
```

Require PASS. Review every remaining manual-search match, including “Workbench” in the Changelog/spec, and verify it is allowed history/task context rather than current guidance.

- [ ] **Step 9: Commit current-document truth if authorized.**

Build an explicit path list from only the documents actually changed in this task, including the already approved deletion only if it has not already been committed. Before committing:

```powershell
git diff --cached --check
git diff --cached --name-status
```

Then commit:

```powershell
git commit -m "docs: align desktop guidance with app router"
```

Never use `git add -A` at repository root because the starting worktree contains unrelated user changes.

## Task 10: Run the Full Cross-Owner Verification and Close the Migration

**Files:**

- Modify only if evidence requires correction: `docs/status.md`
- Update generated local graph: `graphify-out/**` (Git-ignored; never stage)
- No new production source is planned in this task.

**Interfaces:**

- Completion means code, configuration, unit/component tests, deterministic E2E, static export, Tauri check, Agent Server tests, Storybook and documentation gates have actual recorded outcomes.
- A failed or externally blocked command remains a named limitation; it cannot be converted into a pass by prose.

- [ ] **Step 1: Recheck the final working-tree scope.**

From repository root:

```powershell
git status --short
git diff --name-status
git diff --check
```

Compare against the initial dirty-worktree record. Confirm unrelated `.codex/**` and root `AGENTS.md` edits remain untouched unless Task 9 documented an unavoidable, reviewed overlap.

- [ ] **Step 2: Run the full Desktop Frontend gate in owner order.**

From `apps/desktop`:

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run build-storybook
pnpm run test:e2e
```

After build:

```powershell
if (-not (Test-Path -LiteralPath 'out/index.html' -PathType Leaf)) { throw 'out/index.html missing' }
if (-not (Test-Path -LiteralPath 'out/_next' -PathType Container)) { throw 'out/_next missing' }
```

Record each command independently. If Playwright is blocked by ports or the promised real public asset is still absent, report that exact acceptance item as unverified/blocked; all earlier successful commands retain their real status.

- [ ] **Step 3: Run the complete Agent Server test suite.**

From `apps/backend/agent-server`:

```powershell
uv run python -m pytest -q
```

This is required because fixture/config/integration-test paths changed. Record any live/external limitation exactly as emitted; do not substitute the focused suite for the required full suite.

- [ ] **Step 4: Verify the unchanged Tauri boundary still consumes the static export.**

First assert configuration from repository root:

```powershell
$nextConfig = Get-Content -LiteralPath 'apps/desktop/next.config.mjs' -Raw
$tauriConfig = Get-Content -LiteralPath 'apps/desktop/src-tauri/tauri.conf.json' -Raw | ConvertFrom-Json
if ($nextConfig -notmatch 'output\s*:\s*["'']export["'']') { throw 'Next static export is not configured' }
if ($tauriConfig.build.frontendDist -ne '../out') { throw 'Tauri frontendDist drifted' }
```

Then run from `apps/desktop/src-tauri`:

```powershell
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

The plan does not authorize changing Rust behavior merely to silence a pre-existing environment-specific failure. Report exact failures and preserve the owner boundary.

- [ ] **Step 5: Run documentation and legacy-structure gates.**

From repository root:

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1

$forbiddenPaths = @(
  'apps/desktop/src/features',
  'apps/desktop/src/app/_private',
  'apps/desktop/src/app/_bootstrap',
  'apps/desktop/src/app/_providers',
  'apps/desktop/src/app/_shell',
  'apps/desktop/src/app/_workbench',
  'apps/desktop/src/public',
  'apps/desktop/docs/frontend-target-architecture.md'
)
foreach ($path in $forbiddenPaths) {
  if (Test-Path -LiteralPath $path) { throw "forbidden path remains: $path" }
}
if (-not (Test-Path -LiteralPath 'apps/desktop/public' -PathType Container)) {
  throw 'apps/desktop/public is missing'
}

rg -n "DesktopClientRoot|AppProviders|AppShell|ArtifactPane|ArtifactViewport|chat-panels|chat-session|start_workbench_e2e|workbench\.langgraph|workbench_deterministic_agent|test_workbench_persistence|workbench-mvp" --glob '!docs/superpowers/**' --glob '!docs/CHANGELOG.md'
git diff --check
```

Expected: path assertions pass and the final `rg` has zero matches.

- [ ] **Step 6: Verify official source placement and package-manager hygiene.**

From `apps/desktop`:

```powershell
pnpm exec shadcn info --json
rg -n "@/components/assistant-ui/elements/assistant-ui/elements" src tsconfig.json components.json
rg -n 'from\s+["'']@/app' src/components src/hooks src/lib src/stories
```

From repository root:

```powershell
$unexpectedLocks = Get-ChildItem -LiteralPath . -Filter 'package-lock.json' -File -Recurse -ErrorAction SilentlyContinue |
  Where-Object { $_.FullName -notmatch '[\\/]node_modules[\\/]' }
if ($unexpectedLocks) { throw "package-lock.json remains: $($unexpectedLocks.FullName -join ', ')" }
```

Expected: corrected aliases, zero doubled imports, zero outside-app imports from `@/app`, and no npm lockfile.

- [ ] **Step 7: Refresh Graphify only after source is final.**

Run from repository root:

```powershell
graphify update .
```

Then query the resulting graph for Root Layout, Chat Layout, Conversation Page, Artifact slot and Agent Server lifecycle ownership. Treat Graphify as navigation: if it disagrees with source/config/test, report the graph issue and keep current files authoritative. `graphify-out/**` remains ignored and must not be staged.

- [ ] **Step 8: Reconcile status prose with actual evidence.**

If any final result differs from what `docs/status.md` claims, patch only the affected rows/limitations and rerun both documentation commands. Do not edit status dates or labels merely to suggest completion.

- [ ] **Step 9: Perform the final staged-diff safety check and optional final commit.**

If commits are authorized:

```powershell
git status --short
git diff --cached --name-status
git diff --cached --check
```

Stage only any final evidence-driven documentation correction, never `.codex/**`, `graphify-out/**`, or unrelated root changes. Commit with:

```powershell
git commit -m "chore(desktop): complete app router migration"
```

Skip this commit when no tracked correction remains.

- [ ] **Step 10: Report completion against the spec, not just task count.**

The implementation handoff must include:

1. final absolute links to Root Layout, Chat Layout, Conversation Page, Artifact slot, global/chat components, lifecycle hook/lib and long-lived docs;
2. the final source tree and proof the old paths are absent;
3. every command run with pass/fail/blocked status;
4. the real public asset used by E2E, or the explicit unresolved no-asset gate;
5. retained static-export/Tauri constraints;
6. the exact list of audit-only documents reviewed unchanged;
7. confirmation that unrelated starting worktree changes were preserved;
8. any remaining external smoke not performed, especially real Tauri window/model credentials.

Do not mark the migration complete if a required spec acceptance item remains unimplemented. A runtime-only external check may be reported unverified, but missing code, missing current-document migration, a red deterministic test or a missing required real public asset remains unfinished work.

## Spec Acceptance Coverage

| Spec §16 acceptance item | Implemented/verified by |
| --- | --- |
| 1. Final tree; no renamed old framework | Tasks 4–5, Task 10 Steps 1/5 |
| 2. One Root Layout; nested Chat Layout | Task 5 Steps 2–5, Task 10 Step 5 |
| 3. Direct `children` + `artifact` slot props | Task 5 Steps 4–5 |
| 4. Conversation page ownership | Task 5 Steps 6–7 |
| 5. Artifact slot/page ownership | Task 5 Step 8 |
| 6. No chat-panels/chat-session | Task 4 Step 8, Task 5 Step 11, Task 10 Step 5 |
| 7. Official MyAssistant location/composition | Task 4 Steps 1–2, Task 10 Step 6 |
| 8. Routing-only `src/app` | Task 5 Steps 9–11 |
| 9. Global vs Conversation/Artifact component owners | Task 4 Steps 3–8 |
| 10. Narrow lifecycle lib + hook | Task 3, Task 5 Steps 6–7 |
| 11. next-themes Light/Dark/System | Tasks 1–2, Task 5 Steps 2–3, Task 7 Step 6 |
| 12. Project-root `public/` | Task 1 Step 6, Task 7 Step 7, Task 10 Steps 2/5 |
| 13. Official Sidebar/Resizable | Task 1 Steps 4–5, Task 4 Step 5, Task 5 Steps 4–5 |
| 14. Official source path/name/case and aliases | Task 1, Task 10 Step 6 |
| 15. Static export/Tauri `out/` | Task 5 Step 12, Task 10 Steps 2/4 |
| 16. Nearest `__tests__`; Playwright-only E2E tree | Tasks 2–5, Task 7 |
| 17. Deleted old target document and all inbound links | Task 8, Task 9 Steps 2/7 |
| 18. All current README/AGENTS/architecture/status/development references audited | Task 9 Steps 1–6 |
| 19. No current Vite/private-folder/old-shell guidance | Task 8 Steps 1–5, Task 9 Steps 1–8 |
| 20. Every tracked-text hit classified | Task 9 Steps 1/6/8 |
| 21. Checker and checker tests prevent regression | Task 8, Task 9 Step 8, Task 10 Step 5 |
| 22. Code/config/test/docs agree; evidence limitations explicit | Task 9 Step 8, all of Task 10 |
