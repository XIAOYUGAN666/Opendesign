# Chat UI Redesign Implementation Plan

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the main OpenDesign chat surface into the approved ChatGPT/shadcn-style layout while preserving the existing LangGraph `useStream` runtime.

**Architecture:** Keep `ChatLayout.tsx` as the stateful runtime container. Refactor local UI components around `ChatShell`, `ThreadSidebar`, `ConversationPane`, and `Composer`, with `Composer` owning only its menu UI state and all runtime mutations flowing through existing callbacks. Preserve the current `TaskBoard` component without redesigning it.

**Tech Stack:** React 18, TypeScript, Tailwind CSS, CSS modules-by-file, lucide-react, `@langchain/react`, Vitest, Testing Library, Vite.

---

## File Structure

Modify these files:

- `src/features/chat/components/ChatShell.tsx`: Own desktop sidebar collapse, mobile drawer open state, minimal header, assistant selector pill, and export button.
- `src/features/chat/components/ThreadSidebar.tsx`: Keep existing thread behaviors and adjust labels/structure for the shadcn-like desktop sidebar.
- `src/features/chat/components/Composer.tsx`: Replace always-visible capability controls with a local accessible Tools menu containing exactly three entries.
- `src/features/chat/components/ConversationPane.tsx`: Preserve message/runtime logic while adding stable hooks/classes for the new reading-mode message layout.
- `src/features/chat/chat.css`: Rework shell, header, conversation, empty state, message, and responsive layout styles.
- `src/features/chat/components/composer.css`: Rework composer, command menu, disabled plus button, send/stop button, and mobile behavior.
- `src/features/chat/components/thread-sidebar.css`: Rework sidebar visual density, history list, current session, and collapsed/drawer compatibility.
- `src/test/chat-layout.test.tsx`: Update tests for sidebar collapse, assistant selector pill, tools menu, no voice button, and preserved submit/stop behavior.
- `src/test/thread-sidebar.test.tsx`: Update tests for default full sidebar behaviors and preserved history/search/delete behavior.

Do not modify:

- `src/features/chat/ChatLayout.tsx` runtime logic unless a prop signature must change.
- `src/features/chat/components/TaskBoard.tsx` and `task-board.css`.
- Admin, connectors, backend, or package dependencies.

---

### Task 1: Shell And Header Behavior

**Files:**
- Modify: `src/test/chat-layout.test.tsx`
- Modify: `src/features/chat/components/ChatShell.tsx`
- Modify: `src/features/chat/chat.css`

- [ ] **Step 1: Write failing shell/header tests**

Add these tests inside `describe("Chat layout", () => { ... })` in `src/test/chat-layout.test.tsx` after the mobile entry point test:

```tsx
it("shows the desktop sidebar by default and collapses it from the header", async () => {
  render(<ChatLayout />);

  const shell = await screen.findByLabelText("OpenDesign chat");
  expect(shell).toHaveClass("is-sidebar-expanded");
  expect(screen.getByLabelText("会话侧边栏")).toBeInTheDocument();

  const toggle = screen.getByRole("button", { name: "隐藏会话栏" });
  expect(toggle).toHaveAttribute("aria-expanded", "true");

  fireEvent.click(toggle);

  expect(shell).toHaveClass("is-sidebar-collapsed");
  expect(toggle).toHaveAttribute("aria-expanded", "false");
  expect(screen.getByRole("button", { name: "显示会话栏" })).toBeInTheDocument();
});

it("renders a non-interactive assistant selector pill without fake model options", async () => {
  render(<ChatLayout />);

  const selector = await screen.findByTestId("assistant-selector-pill");
  expect(selector).toHaveTextContent("OpenDesign Agent");
  expect(selector).toHaveAttribute("aria-disabled", "true");
  expect(screen.queryByRole("option")).not.toBeInTheDocument();
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
npm run test -- src/test/chat-layout.test.tsx
```

Expected: FAIL because `OpenDesign chat`, `is-sidebar-expanded`, `隐藏会话栏`, `显示会话栏`, and `assistant-selector-pill` do not exist yet.

- [ ] **Step 3: Implement shell/header state and markup**

Replace `src/features/chat/components/ChatShell.tsx` with this implementation shape:

```tsx
import type { ReactNode } from "react";
import { useState } from "react";
import { Bot, Download, PanelLeftClose, PanelLeftOpen } from "lucide-react";

export type ChatShellProps = {
  activeThreadId: string | null;
  composer: ReactNode;
  conversation: ReactNode;
  isLoading: boolean;
  onExportConversation?: () => void;
  shortThreadId: (threadId: string | null) => string;
  sidebar: ReactNode;
  taskBoard: ReactNode;
};

export function ChatShell({
  composer,
  conversation,
  onExportConversation,
  sidebar,
  taskBoard,
}: ChatShellProps) {
  const [isDesktopSidebarExpanded, setIsDesktopSidebarExpanded] = useState(true);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const sidebarToggleLabel = isDesktopSidebarExpanded ? "隐藏会话栏" : "显示会话栏";

  return (
    <section
      className={`langgraph-chat-layout ${
        isDesktopSidebarExpanded ? "is-sidebar-expanded" : "is-sidebar-collapsed"
      } ${isMobileSidebarOpen ? "is-mobile-sidebar-open" : ""}`}
      aria-label="OpenDesign chat"
    >
      <div className="chat-sidebar-frame" aria-hidden={!isDesktopSidebarExpanded && !isMobileSidebarOpen}>
        {sidebar}
      </div>
      <button
        type="button"
        className="chat-sidebar-backdrop"
        aria-label="关闭会话栏"
        onClick={() => setIsMobileSidebarOpen(false)}
      />

      <main className="chat-main-content" aria-label="Conversation workspace">
        <header className="chat-header">
          <div className="chat-header-left">
            <button
              type="button"
              className="chat-header-icon-button chat-desktop-sidebar-toggle"
              aria-label={sidebarToggleLabel}
              aria-expanded={isDesktopSidebarExpanded}
              title={sidebarToggleLabel}
              onClick={() => setIsDesktopSidebarExpanded((expanded) => !expanded)}
            >
              {isDesktopSidebarExpanded ? <PanelLeftClose size={18} /> : <PanelLeftOpen size={18} />}
            </button>
            <button
              type="button"
              className="chat-header-icon-button chat-mobile-sidebar-button"
              aria-label="打开会话栏"
              title="打开会话栏"
              onClick={() => setIsMobileSidebarOpen(true)}
            >
              <PanelLeftOpen size={18} />
            </button>
            <div
              className="assistant-selector-pill"
              data-testid="assistant-selector-pill"
              aria-disabled="true"
            >
              <Bot size={16} />
              <span>OpenDesign Agent</span>
            </div>
          </div>

          <div className="chat-header-actions">
            {onExportConversation ? (
              <button
                type="button"
                className="chat-header-icon-button"
                aria-label="复制会话 Markdown"
                title="复制会话 Markdown"
                onClick={onExportConversation}
              >
                <Download size={16} />
              </button>
            ) : null}
          </div>
        </header>

        {conversation}
        {composer}
      </main>

      {taskBoard}
    </section>
  );
}
```

- [ ] **Step 4: Add shell/header CSS**

In `src/features/chat/chat.css`, replace the top shell/header blocks from `.langgraph-chat-layout` through `.chat-header-id` with this CSS:

```css
.langgraph-chat-layout {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr) auto;
  height: 100%;
  width: 100%;
  overflow: hidden;
  background: #fff;
  color: #111827;
}

.langgraph-chat-layout.is-sidebar-collapsed {
  grid-template-columns: 0 minmax(0, 1fr) auto;
}

.chat-sidebar-frame {
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  transition: width 180ms ease, transform 180ms ease;
}

.langgraph-chat-layout.is-sidebar-collapsed .chat-sidebar-frame {
  width: 0;
  border-right: 0;
}

.chat-sidebar-backdrop {
  display: none;
}

.chat-main-content {
  display: flex;
  min-width: 0;
  min-height: 0;
  height: 100vh;
  flex-direction: column;
  background: #fff;
}

.chat-header {
  min-height: 56px;
  padding: 10px 18px;
  background: rgba(255, 255, 255, 0.96);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
}

.chat-header-left,
.chat-header-actions {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.chat-header-icon-button,
.assistant-scroll-bottom {
  width: 34px;
  height: 34px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  color: #52525b;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  text-decoration: none;
  transition: background-color 160ms ease, border-color 160ms ease, color 160ms ease;
}

.chat-header-icon-button:hover,
.assistant-scroll-bottom:hover {
  border-color: #e4e4e7;
  background: #f4f4f5;
  color: #18181b;
}

.chat-mobile-sidebar-button {
  display: none;
}

.assistant-selector-pill {
  min-width: 0;
  height: 34px;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border: 1px solid #e4e4e7;
  border-radius: 10px;
  background: #fff;
  color: #18181b;
  padding: 0 11px;
  font-size: 14px;
  font-weight: 600;
  line-height: 1;
  box-shadow: 0 1px 1px rgba(15, 23, 42, 0.03);
}
```

- [ ] **Step 5: Run tests to verify they pass**

Run:

```bash
npm run test -- src/test/chat-layout.test.tsx
```

Expected: PASS for the two new tests and no regressions in existing chat layout tests.

- [ ] **Step 6: Commit shell/header work**

Run:

```bash
git add src/test/chat-layout.test.tsx src/features/chat/components/ChatShell.tsx src/features/chat/chat.css
git commit -m "feat: add centered chat shell header"
```

---

### Task 2: Sidebar Structure And Styling

**Files:**
- Modify: `src/test/thread-sidebar.test.tsx`
- Modify: `src/features/chat/components/ThreadSidebar.tsx`
- Modify: `src/features/chat/components/thread-sidebar.css`

- [ ] **Step 1: Write failing sidebar semantic test**

Add this test to `src/test/thread-sidebar.test.tsx` after the navigation/current metadata test:

```tsx
it("labels the sidebar as the conversation sidebar and keeps core controls visible", async () => {
  render(<ChatLayout />);

  const sidebar = await screen.findByLabelText("会话侧边栏");
  expect(within(sidebar).getByText("OpenDesign")).toBeInTheDocument();
  expect(within(sidebar).getByRole("button", { name: "新聊天" })).toBeInTheDocument();
  expect(within(sidebar).getByRole("searchbox", { name: "搜索历史会话" })).toBeInTheDocument();
  expect(within(sidebar).getByRole("button", { name: "刷新历史会话" })).toBeInTheDocument();
});
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
npm run test -- src/test/thread-sidebar.test.tsx
```

Expected: FAIL because the sidebar currently uses `aria-label="Session controls"`, not `会话侧边栏`.

- [ ] **Step 3: Update sidebar aria label and move new-chat control into the header**

In `src/features/chat/components/ThreadSidebar.tsx`, make these exact structural changes.

Change the root aside:

```tsx
<aside className="chat-sider" aria-label="会话侧边栏">
```

Replace the current `sider-header` block with:

```tsx
<div className="sider-header">
  <div className="sider-brand">
    <div className="sider-brand-mark">OD</div>
    <div>
      <strong>OpenDesign</strong>
      <span>本地 Agent 工作台</span>
    </div>
  </div>
  <button type="button" className="new-chat-btn" onClick={onNewThread}>
    <Plus size={16} />
    <span>新聊天</span>
  </button>
</div>
```

Delete the old `new-chat-btn` block from `.sider-content`:

```tsx
<button type="button" className="new-chat-btn" onClick={onNewThread}>
  <Plus size={16} />
  <span>新聊天</span>
</button>
```

Do not remove the workspace nav, current session card, history expand/collapse, search, refresh, switch, or delete logic.

- [ ] **Step 4: Apply sidebar CSS refresh**

Replace `src/features/chat/components/thread-sidebar.css` with this structure, preserving selectors used by tests:

```css
.chat-sider {
  height: 100%;
  min-width: 0;
  border-right: 1px solid #e4e4e7;
  background: #f7f7f8;
  display: flex;
  flex-direction: column;
}

.sider-header {
  display: grid;
  gap: 12px;
  padding: 14px 12px 12px;
}

.sider-brand {
  display: grid;
  grid-template-columns: 30px minmax(0, 1fr);
  align-items: center;
  gap: 10px;
}

.sider-brand-mark {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: #18181b;
  color: #fafafa;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: "Fira Code", monospace;
  font-size: 11px;
  font-weight: 700;
}

.sider-brand strong {
  display: block;
  color: #18181b;
  font-size: 14px;
  font-weight: 700;
}

.sider-brand span {
  display: block;
  margin-top: 2px;
  color: #71717a;
  font-size: 11px;
}

.new-chat-btn {
  width: 100%;
  height: 36px;
  border: 1px solid #dedede;
  border-radius: 9px;
  background: #fff;
  color: #18181b;
  display: inline-flex;
  align-items: center;
  justify-content: flex-start;
  gap: 8px;
  padding: 0 12px;
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  box-shadow: 0 1px 1px rgba(15, 23, 42, 0.03);
  transition: background-color 160ms ease, border-color 160ms ease;
}

.new-chat-btn:hover {
  border-color: #d4d4d8;
  background: #fafafa;
}

.sider-content {
  display: flex;
  flex: 1;
  min-height: 0;
  flex-direction: column;
  gap: 10px;
  overflow: hidden;
  padding: 0 10px 12px;
}

.workspace-nav-list {
  display: grid;
  gap: 4px;
}

.workspace-nav-list a,
.thread-summary {
  border-radius: 8px;
}

.workspace-nav-list a {
  min-height: 34px;
  border: 1px solid transparent;
  color: #3f3f46;
  display: grid;
  grid-template-columns: 18px minmax(0, 1fr);
  align-items: center;
  gap: 9px;
  padding: 0 9px;
  text-decoration: none;
  font-size: 13px;
  font-weight: 600;
}

.workspace-nav-list a:hover,
.workspace-nav-list a[aria-current="page"] {
  border-color: #e4e4e7;
  background: #fff;
  color: #18181b;
}

.current-session-card {
  border: 1px solid #e4e4e7;
  border-radius: 10px;
  background: #fff;
  padding: 10px;
}

.current-session-card .sider-section-title {
  padding: 0;
  margin-bottom: 8px;
}

.current-session-card strong {
  display: block;
  color: #18181b;
  font-size: 13px;
  font-weight: 650;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.current-session-card dl {
  display: grid;
  gap: 7px;
  margin: 10px 0 0;
}

.current-session-card dl div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}

.current-session-card dt,
.sider-section-title,
.thread-history-group-label {
  color: #71717a;
  font-size: 11px;
  font-weight: 650;
}

.current-session-card dd {
  min-width: 0;
  margin: 0;
  color: #27272a;
  font-family: "Fira Code", monospace;
  font-size: 11px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.thread-history-region {
  display: flex;
  flex: 1;
  min-height: 0;
  flex-direction: column;
}

.sider-section-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.sider-section-toggle,
.sider-icon-btn {
  height: 32px;
  border-radius: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.sider-section-toggle {
  width: auto;
  min-width: 0;
  flex: 1;
  justify-content: flex-start;
  gap: 6px;
  border: 1px solid transparent;
  background: transparent;
  color: #52525b;
  padding: 0 6px;
  font: inherit;
  font-size: 12px;
  font-weight: 650;
}

.sider-icon-btn {
  width: 32px;
  border: 1px solid transparent;
  background: transparent;
  color: #71717a;
}

.sider-section-toggle:hover,
.sider-icon-btn:hover:not(:disabled) {
  border-color: #e4e4e7;
  background: #fff;
  color: #18181b;
}

.thread-search {
  min-height: 34px;
  border: 1px solid #e4e4e7;
  border-radius: 9px;
  background: #fff;
  color: #71717a;
  display: grid;
  grid-template-columns: 18px minmax(0, 1fr);
  align-items: center;
  gap: 7px;
  margin: 4px 0 8px;
  padding: 0 9px;
}

.thread-search input {
  min-width: 0;
  height: 32px;
  border: none;
  outline: none;
  background: transparent;
  color: #18181b;
  font: inherit;
  font-size: 12px;
}

.thread-list {
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.thread-history-scroll {
  height: 100%;
  min-height: 0;
  overflow-y: auto;
  padding-right: 2px;
  scrollbar-width: thin;
}

.thread-history-group {
  display: grid;
  gap: 3px;
  margin-bottom: 8px;
}

.thread-history-group-label {
  padding: 5px 8px 3px;
}

.thread-history-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 30px;
  align-items: center;
  gap: 3px;
  border-radius: 8px;
}

.thread-history-row:hover,
.thread-history-row:focus-within {
  background: #fff;
}

button.thread-summary {
  width: 100%;
  border: 1px solid transparent;
  background: transparent;
  color: #18181b;
  padding: 8px 7px;
  font: inherit;
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}

button.thread-summary:hover,
.thread-summary.is-active {
  border-color: #e4e4e7;
  background: #fff;
}

.thread-summary.is-active {
  box-shadow: inset 3px 0 0 #0891b2;
  font-weight: 650;
}

.thread-summary div,
.thread-summary span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.thread-summary span {
  display: block;
  margin-top: 3px;
  color: #71717a;
  font-size: 12px;
  font-weight: 450;
}

.thread-delete-btn {
  width: 28px;
  height: 28px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  color: #a1a1aa;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  opacity: 0;
}

.thread-history-row:hover .thread-delete-btn,
.thread-delete-btn:focus-visible {
  opacity: 1;
}

.thread-delete-btn:hover {
  border-color: #fecaca;
  background: #fef2f2;
  color: #b91c1c;
}

.thread-list-empty,
.thread-list-error {
  margin: 8px;
  color: #71717a;
  font-size: 12px;
  line-height: 1.45;
}

.thread-list-error {
  color: #b91c1c;
}
```

- [ ] **Step 5: Run sidebar tests**

Run:

```bash
npm run test -- src/test/thread-sidebar.test.tsx
```

Expected: PASS.

- [ ] **Step 6: Commit sidebar work**

Run:

```bash
git add src/test/thread-sidebar.test.tsx src/features/chat/components/ThreadSidebar.tsx src/features/chat/components/thread-sidebar.css
git commit -m "feat: refresh chat sidebar"
```

---

### Task 3: Composer Tools Menu

**Files:**
- Modify: `src/test/chat-layout.test.tsx`
- Modify: `src/features/chat/components/Composer.tsx`
- Modify: `src/features/chat/components/composer.css`

- [ ] **Step 1: Replace visible capability-controls test**

In `src/test/chat-layout.test.tsx`, replace the test named `shows thread-scoped web and Dlubal capability controls in chat` with:

```tsx
it("shows the three confirmed tools inside the composer tools menu", async () => {
  render(<ChatLayout />);

  expect(screen.getByRole("textbox", { name: "消息输入" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "语音输入" })).not.toBeInTheDocument();

  const toolsButton = await screen.findByRole("button", { name: "打开工具菜单" });
  expect(toolsButton).toHaveAttribute("aria-haspopup", "menu");
  expect(toolsButton).toHaveAttribute("aria-expanded", "false");

  fireEvent.click(toolsButton);

  const menu = screen.getByRole("menu", { name: "工具菜单" });
  expect(toolsButton).toHaveAttribute("aria-expanded", "true");
  expect(within(menu).getByRole("menuitemcheckbox", { name: /联网搜索/ })).toBeInTheDocument();
  expect(within(menu).getByRole("menuitemcheckbox", { name: /Dlubal 知识库/ })).toBeInTheDocument();
  expect(within(menu).getByRole("menuitem", { name: /连接器/ })).toHaveAttribute("href", "/connectors");
  expect(within(menu).queryByText("Create an image")).not.toBeInTheDocument();
  expect(within(menu).queryByText("Run deep research")).not.toBeInTheDocument();
  expect(within(menu).queryByText("Think longer")).not.toBeInTheDocument();
});
```

- [ ] **Step 2: Add capability toggle test through the menu**

Add this test after the submit web search test:

```tsx
it("toggles web search from the tools menu and keeps the menu open for another toggle", async () => {
  render(<ChatLayout />);

  fireEvent.click(await screen.findByRole("button", { name: "打开工具菜单" }));
  const menu = screen.getByRole("menu", { name: "工具菜单" });
  const webSearchItem = within(menu).getByRole("menuitemcheckbox", { name: /联网搜索/ });

  expect(webSearchItem).toHaveAttribute("aria-checked", "false");

  fireEvent.click(webSearchItem);

  expect(screen.getByRole("menu", { name: "工具菜单" })).toBeInTheDocument();
  expect(webSearchItem).toHaveAttribute("aria-checked", "true");

  fireEvent.change(screen.getByTestId("conversation-input"), {
    target: { value: "查一下 LangChain 文档" },
  });
  fireEvent.click(screen.getByTestId("conversation-send"));

  await waitFor(() => {
    expect(submitMock).toHaveBeenCalledWith(
      expect.objectContaining({
        messages: [{ type: "human", content: "查一下 LangChain 文档" }],
        web_search_enabled: true,
      }),
      expect.any(Object),
    );
  });
});
```

- [ ] **Step 3: Run tests to verify they fail**

Run:

```bash
npm run test -- src/test/chat-layout.test.tsx
```

Expected: FAIL because the current composer renders all capability controls inline and does not have a Tools menu.

- [ ] **Step 4: Implement local Tools menu in Composer**

Replace `src/features/chat/components/Composer.tsx` with this implementation:

```tsx
import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import type { FormEvent, KeyboardEvent } from "react";
import {
  BookOpen,
  Cable,
  Check,
  ChevronDown,
  Globe2,
  Loader2,
  Plus,
  SendHorizontal,
  SlidersHorizontal,
  Square,
} from "lucide-react";

import type { ThreadCapabilities } from "../../admin/api";
import "./composer.css";

export type ComposerProps = {
  capabilities: ThreadCapabilities;
  dlubalStatus: string;
  draft: string;
  isLoading: boolean;
  isStopping: boolean;
  knowledgeStatusMessage: string;
  onDraftChange: (value: string) => void;
  onKeyDown: (event: KeyboardEvent<HTMLTextAreaElement>) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onToggleCapability: (key: keyof ThreadCapabilities) => void | Promise<void>;
};

export function Composer({
  capabilities,
  dlubalStatus,
  draft,
  isLoading,
  isStopping,
  knowledgeStatusMessage,
  onDraftChange,
  onKeyDown,
  onSubmit,
  onToggleCapability,
}: ComposerProps) {
  const inputId = useId();
  const menuId = useId();
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);
  const toolsButtonRef = useRef<HTMLButtonElement | null>(null);
  const [isToolsOpen, setIsToolsOpen] = useState(false);
  const hasDraft = draft.trim().length > 0;
  const isStopAction = isLoading && !hasDraft;
  const submitLabel = isStopping ? "正在停止" : isStopAction ? "停止生成" : "发送";

  useLayoutEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) {
      return;
    }
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 170)}px`;
  }, [draft]);

  useEffect(() => {
    if (!isToolsOpen) {
      return;
    }

    function onPointerDown(event: PointerEvent): void {
      const target = event.target as Node;
      if (menuRef.current?.contains(target) || toolsButtonRef.current?.contains(target)) {
        return;
      }
      setIsToolsOpen(false);
    }

    function onDocumentKeyDown(event: globalThis.KeyboardEvent): void {
      if (event.key === "Escape") {
        setIsToolsOpen(false);
        toolsButtonRef.current?.focus();
      }
    }

    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onDocumentKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onDocumentKeyDown);
    };
  }, [isToolsOpen]);

  return (
    <form className="assistant-composer" data-testid="composer-shell" onSubmit={onSubmit}>
      <div className="assistant-composer-box">
        <label className="assistant-sr-only" htmlFor={inputId}>
          消息输入
        </label>
        <textarea
          id={inputId}
          ref={textareaRef}
          data-testid="conversation-input"
          value={draft}
          rows={1}
          aria-label="消息输入"
          onKeyDown={onKeyDown}
          onChange={(event) => onDraftChange(event.target.value)}
          placeholder="发送消息...（@ 以提及，/ 用于命令）"
        />
        <div className="assistant-composer-footer">
          <button
            type="button"
            className="assistant-plus-button"
            aria-label="添加附件暂不可用"
            title="添加附件暂不可用"
            disabled
          >
            <Plus size={18} />
          </button>
          <div className="assistant-composer-actions">
            <div className="assistant-tools-menu-wrap">
              <button
                ref={toolsButtonRef}
                type="button"
                className="assistant-tools-button"
                aria-label="打开工具菜单"
                aria-haspopup="menu"
                aria-expanded={isToolsOpen}
                aria-controls={isToolsOpen ? menuId : undefined}
                onClick={() => setIsToolsOpen((open) => !open)}
              >
                <SlidersHorizontal size={16} />
                <span>Tools</span>
                <ChevronDown size={14} />
              </button>
              {isToolsOpen ? (
                <div
                  ref={menuRef}
                  id={menuId}
                  className="assistant-tools-menu"
                  role="menu"
                  aria-label="工具菜单"
                >
                  <button
                    type="button"
                    role="menuitemcheckbox"
                    aria-checked={capabilities.web_search_enabled}
                    className={`assistant-tool-menu-item ${
                      capabilities.web_search_enabled ? "is-enabled" : ""
                    }`}
                    onClick={() => void onToggleCapability("web_search_enabled")}
                  >
                    <Globe2 size={17} />
                    <span>联网搜索</span>
                    {capabilities.web_search_enabled ? <Check size={16} /> : null}
                  </button>
                  <button
                    type="button"
                    role="menuitemcheckbox"
                    aria-checked={capabilities.dlubal_knowledge_enabled}
                    className={`assistant-tool-menu-item ${
                      capabilities.dlubal_knowledge_enabled ? "is-enabled" : ""
                    }`}
                    onClick={() => void onToggleCapability("dlubal_knowledge_enabled")}
                  >
                    <BookOpen size={17} />
                    <span>Dlubal 知识库</span>
                    <strong>{dlubalStatus}</strong>
                    {capabilities.dlubal_knowledge_enabled ? <Check size={16} /> : null}
                  </button>
                  <a
                    role="menuitem"
                    className="assistant-tool-menu-item"
                    href="/connectors"
                    onClick={() => setIsToolsOpen(false)}
                  >
                    <Cable size={17} />
                    <span>连接器</span>
                    <strong>工业软件</strong>
                  </a>
                </div>
              ) : null}
            </div>
            <button
              className={`assistant-send-button ${isStopAction ? "is-stop" : ""}`}
              data-testid="conversation-send"
              type="submit"
              disabled={isStopping || (!isStopAction && !hasDraft)}
              aria-label={submitLabel}
              title={submitLabel}
            >
              {isStopping ? (
                <Loader2 size={17} className="assistant-spin" />
              ) : isStopAction ? (
                <Square size={16} />
              ) : (
                <SendHorizontal size={17} />
              )}
            </button>
          </div>
        </div>
      </div>
      {knowledgeStatusMessage ? (
        <div className="composer-tool-warning" role="alert">
          {knowledgeStatusMessage}
        </div>
      ) : null}
    </form>
  );
}
```

- [ ] **Step 5: Replace composer CSS**

Replace `src/features/chat/components/composer.css` with:

```css
.assistant-composer {
  flex: 0 0 auto;
  padding: 10px 32px 20px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0), #fff 22%);
}

.assistant-composer-box {
  width: min(100%, 760px);
  margin: 0 auto;
  min-height: 92px;
  border: 1px solid #d4d4d8;
  border-radius: 26px;
  background: #fff;
  display: grid;
  grid-template-rows: minmax(38px, auto) 36px;
  gap: 8px;
  padding: 12px 14px 10px;
  box-shadow: 0 10px 30px rgba(15, 23, 42, 0.08);
  transition: border-color 160ms ease, box-shadow 160ms ease;
}

.assistant-composer-box:focus-within {
  border-color: #a1a1aa;
  box-shadow: 0 0 0 3px rgba(8, 145, 178, 0.12), 0 10px 30px rgba(15, 23, 42, 0.08);
}

.assistant-composer textarea {
  min-height: 34px;
  max-height: 170px;
  resize: none;
  border: none;
  outline: none;
  padding: 4px 6px;
  color: #18181b;
  background: transparent;
  font: inherit;
  font-size: 15px;
  line-height: 1.45;
}

.assistant-composer textarea::placeholder {
  color: #8a8a92;
}

.assistant-composer-footer,
.assistant-composer-actions {
  display: flex;
  align-items: center;
}

.assistant-composer-footer {
  justify-content: space-between;
  gap: 10px;
}

.assistant-composer-actions {
  gap: 8px;
}

.assistant-plus-button,
.assistant-send-button,
.assistant-tools-button {
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font: inherit;
}

.assistant-plus-button {
  width: 32px;
  height: 32px;
  border: 1px solid transparent;
  background: transparent;
  color: #52525b;
}

.assistant-plus-button:disabled {
  cursor: not-allowed;
  opacity: 0.48;
}

.assistant-tools-menu-wrap {
  position: relative;
}

.assistant-tools-button {
  height: 32px;
  gap: 7px;
  border: 1px solid transparent;
  background: transparent;
  color: #3f3f46;
  padding: 0 10px;
  cursor: pointer;
  font-size: 13px;
  font-weight: 600;
}

.assistant-tools-button:hover,
.assistant-tools-button[aria-expanded="true"] {
  border-color: #e4e4e7;
  background: #f4f4f5;
  color: #18181b;
}

.assistant-tools-menu {
  position: absolute;
  right: 0;
  bottom: calc(100% + 8px);
  z-index: 30;
  width: 248px;
  border: 1px solid #e4e4e7;
  border-radius: 14px;
  background: #fff;
  padding: 7px;
  box-shadow: 0 18px 40px rgba(15, 23, 42, 0.16);
}

.assistant-tool-menu-item {
  width: 100%;
  min-height: 38px;
  border: 1px solid transparent;
  border-radius: 9px;
  background: transparent;
  color: #18181b;
  display: grid;
  grid-template-columns: 20px minmax(0, 1fr) auto;
  align-items: center;
  gap: 9px;
  padding: 7px 9px;
  font: inherit;
  font-size: 13px;
  font-weight: 500;
  text-align: left;
  text-decoration: none;
  cursor: pointer;
}

.assistant-tool-menu-item:hover,
.assistant-tool-menu-item:focus-visible {
  border-color: #eeeeef;
  background: #f4f4f5;
}

.assistant-tool-menu-item.is-enabled {
  color: #075985;
  background: #ecfeff;
}

.assistant-tool-menu-item strong {
  color: #71717a;
  font-size: 11px;
  font-weight: 600;
}

.assistant-send-button {
  width: 34px;
  height: 34px;
  border: none;
  background: #18181b;
  color: #fff;
  cursor: pointer;
  transition: background-color 160ms ease, color 160ms ease;
}

.assistant-send-button:hover:not(:disabled) {
  background: #27272a;
}

.assistant-send-button.is-stop {
  background: #dc2626;
}

.assistant-send-button.is-stop:hover:not(:disabled) {
  background: #b91c1c;
}

.assistant-send-button:disabled {
  background: #e4e4e7;
  color: #a1a1aa;
  cursor: not-allowed;
}

.composer-tool-warning {
  width: min(100%, 760px);
  margin: 8px auto 0;
  border: 1px solid #fed7aa;
  border-radius: 9px;
  background: #fff7ed;
  color: #9a3412;
  padding: 8px 10px;
  font-size: 12px;
  line-height: 1.45;
}

@media (max-width: 720px) {
  .assistant-composer {
    padding: 8px 12px 14px;
  }

  .assistant-composer-box {
    min-height: 88px;
    border-radius: 22px;
  }

  .assistant-tools-menu {
    right: -44px;
    width: min(248px, calc(100vw - 28px));
  }
}
```

- [ ] **Step 6: Run composer-focused tests**

Run:

```bash
npm run test -- src/test/chat-layout.test.tsx
```

Expected: PASS.

- [ ] **Step 7: Commit composer work**

Run:

```bash
git add src/test/chat-layout.test.tsx src/features/chat/components/Composer.tsx src/features/chat/components/composer.css
git commit -m "feat: add chat composer tools menu"
```

---

### Task 4: Conversation Reading Mode

**Files:**
- Modify: `src/test/chat-layout.test.tsx`
- Modify: `src/features/chat/components/ConversationPane.tsx`
- Modify: `src/features/chat/chat.css`

- [ ] **Step 1: Add message layout tests**

Add these tests near the existing user/assistant Markdown test in `src/test/chat-layout.test.tsx`:

```tsx
it("renders user messages as right-aligned light bubbles", async () => {
  streamMocks.stream.messages = [
    { id: "human-one", type: "human", content: "请解释 useEffect" },
  ] as never;

  render(<ChatLayout />);

  const row = await screen.findByTestId("conversation-message-item");
  expect(row).toHaveClass("is-user");
  expect(row).toHaveClass("is-chatgpt-bubble-row");
  expect(within(row).getByTestId("user-message-bubble")).toHaveTextContent("请解释 useEffect");
});

it("renders assistant messages in reading mode without a card wrapper", async () => {
  streamMocks.stream.messages = [
    { id: "ai-one", type: "ai", content: "## 解释\n\nReact 会在渲染后运行 effect。" },
  ] as never;

  render(<ChatLayout />);

  const row = await screen.findByTestId("conversation-message-item");
  expect(row).toHaveClass("is-assistant");
  expect(row).toHaveClass("is-reading-mode-row");
  expect(within(row).getByRole("heading", { name: "解释" })).toBeInTheDocument();
  expect(within(row).queryByTestId("user-message-bubble")).not.toBeInTheDocument();
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run:

```bash
npm run test -- src/test/chat-layout.test.tsx
```

Expected: FAIL because `is-chatgpt-bubble-row`, `is-reading-mode-row`, and `user-message-bubble` do not exist yet.

- [ ] **Step 3: Update ConversationPane message classes**

In `src/features/chat/components/ConversationPane.tsx`, change each message row and user content render to:

```tsx
<li
  key={messageKey}
  className={`assistant-message-row ${isUser ? "is-user is-chatgpt-bubble-row" : "is-assistant is-reading-mode-row"}`}
  data-testid="conversation-message-item"
>
  {isAssistant ? <div className="assistant-message-avatar">OD</div> : null}
  <article className="assistant-message">
    {isAssistant ? (
      <header className="assistant-message-header">
        <span>OpenDesign</span>
      </header>
    ) : null}
    {content.trim() ? (
      <div className="assistant-message-content">
        {isAssistant ? (
          <MarkdownMessage content={content} />
        ) : (
          <div data-testid="user-message-bubble" className="assistant-user-bubble">
            <PlainTextMessage content={content} />
          </div>
        )}
      </div>
    ) : null}
    {isAssistant ? <ToolCallList toolCalls={messageToolCalls} /> : null}
  </article>
</li>
```

Keep the existing filtering and tool-call logic around this block. The key change is that user rows no longer render an avatar or header, and assistant rows keep the avatar/header.

- [ ] **Step 4: Replace conversation layout CSS sections**

In `src/features/chat/chat.css`, replace the conversation and message sections from `.assistant-thread-body` through `.assistant-plain-text` with:

```css
.assistant-thread-body {
  display: flex;
  flex: 1;
  min-height: 0;
}

.assistant-thread-main {
  position: relative;
  display: flex;
  flex: 1 1 auto;
  width: 100%;
  min-width: 0;
  min-height: 0;
  flex-direction: column;
  background: #fff;
}

.assistant-thread-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 30px clamp(16px, 4vw, 56px) 24px;
}

.conversation-canvas {
  width: min(100%, 760px);
  margin: 0 auto;
}

.assistant-empty-state {
  max-width: 560px;
  margin: 15vh auto 0;
  color: #18181b;
}

.assistant-empty-mark {
  display: none;
}

.assistant-empty-state h2 {
  margin: 0 0 6px;
  font-size: 28px;
  line-height: 1.2;
  font-weight: 750;
  color: #18181b;
}

.assistant-empty-state p {
  margin: 0;
  font-size: 18px;
  color: #71717a;
}

.assistant-empty-actions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-top: 110px;
}

.assistant-empty-actions button {
  min-height: 58px;
  border: 1px solid #e4e4e7;
  border-radius: 18px;
  background: #fff;
  color: #18181b;
  padding: 0 16px;
  font: inherit;
  font-size: 13px;
  font-weight: 650;
  text-align: left;
  cursor: pointer;
}

.assistant-empty-actions button:hover {
  border-color: #d4d4d8;
  background: #fafafa;
}

.assistant-scroll-bottom {
  position: absolute;
  right: 24px;
  bottom: 18px;
  width: auto;
  gap: 6px;
  padding: 0 10px;
  box-shadow: 0 8px 20px rgba(15, 23, 42, 0.12);
  font-size: 12px;
  font-weight: 700;
}

.assistant-message-list {
  width: 100%;
  max-width: none;
  margin: 0;
  padding: 0;
  list-style: none;
}

.assistant-message-row {
  margin: 0 0 24px;
  animation: slide-up 0.22s ease-out forwards;
}

.assistant-message-row.is-reading-mode-row {
  display: grid;
  grid-template-columns: 30px minmax(0, 1fr);
  gap: 12px;
}

.assistant-message-row.is-chatgpt-bubble-row {
  display: flex;
  justify-content: flex-end;
}

.assistant-message-avatar {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: #18181b;
  color: #fafafa;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: "Fira Code", monospace;
  font-size: 10px;
  font-weight: 700;
}

.assistant-message {
  min-width: 0;
  max-width: 100%;
}

.assistant-message-row.is-chatgpt-bubble-row .assistant-message {
  max-width: min(82%, 640px);
}

.assistant-message-header {
  min-height: 24px;
  display: flex;
  align-items: center;
  color: #18181b;
  font-size: 13px;
  font-weight: 700;
}

.assistant-message-content {
  color: #18181b;
  font-size: 15px;
  line-height: 1.72;
  overflow-x: auto;
  overflow-wrap: anywhere;
}

.assistant-user-bubble {
  border-radius: 20px;
  background: #f4f4f5;
  color: #18181b;
  padding: 10px 14px;
}

.assistant-plain-text {
  max-width: 86ch;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
```

Keep the existing Markdown table/code/list CSS below this block, but update code block borders to neutral if needed:

```css
.assistant-markdown pre {
  margin: 12px 0;
  overflow-x: auto;
  border: 1px solid #27272a;
  border-radius: 10px;
  background: #18181b;
  padding: 12px;
}
```

- [ ] **Step 5: Run conversation tests**

Run:

```bash
npm run test -- src/test/chat-layout.test.tsx src/test/markdown-message.test.tsx src/test/run-events.test.tsx
```

Expected: PASS. `run-events.test.tsx` may need expected header text updates if Task 1 removed `工作台`; if it fails only on that assertion, update the assertion to look for `assistant-selector-pill` text `OpenDesign Agent` instead.

- [ ] **Step 6: Commit conversation work**

Run:

```bash
git add src/test/chat-layout.test.tsx src/features/chat/components/ConversationPane.tsx src/features/chat/chat.css
git commit -m "feat: add chat reading mode messages"
```

---

### Task 5: Responsive Layout And Regression Polish

**Files:**
- Modify: `src/features/chat/chat.css`
- Modify: `src/features/chat/components/composer.css`
- Modify: `src/test/chat-layout.test.tsx`

- [ ] **Step 1: Add mobile drawer semantic test**

Add this test to `src/test/chat-layout.test.tsx` near the shell/header tests:

```tsx
it("opens and closes the mobile sidebar drawer from header controls", async () => {
  render(<ChatLayout />);

  const shell = await screen.findByLabelText("OpenDesign chat");
  expect(shell).not.toHaveClass("is-mobile-sidebar-open");

  fireEvent.click(screen.getByRole("button", { name: "打开会话栏" }));
  expect(shell).toHaveClass("is-mobile-sidebar-open");

  fireEvent.click(screen.getByRole("button", { name: "关闭会话栏" }));
  expect(shell).not.toHaveClass("is-mobile-sidebar-open");
});
```

- [ ] **Step 2: Run test to verify it fails or exposes hidden mobile button**

Run:

```bash
npm run test -- src/test/chat-layout.test.tsx
```

Expected: The test should PASS if Task 1 already added the mobile button and backdrop. If it fails because the mobile button is hidden by CSS but still in the DOM, adjust only the query if necessary; do not add a second mobile control.

- [ ] **Step 3: Add responsive CSS**

Append or replace the responsive blocks in `src/features/chat/chat.css` with:

```css
@media (max-width: 1100px) {
  .langgraph-chat-layout {
    grid-template-columns: 260px minmax(0, 1fr) auto;
  }

  .conversation-canvas,
  .assistant-composer-box,
  .composer-tool-warning {
    width: min(100%, 720px);
  }
}

@media (max-width: 900px) {
  .langgraph-chat-layout,
  .langgraph-chat-layout.is-sidebar-collapsed,
  .langgraph-chat-layout.is-sidebar-expanded {
    grid-template-columns: minmax(0, 1fr);
  }

  .chat-sidebar-frame {
    position: fixed;
    inset: 0 auto 0 0;
    z-index: 50;
    width: min(280px, calc(100vw - 56px));
    transform: translateX(-100%);
    transition: transform 180ms ease;
  }

  .langgraph-chat-layout.is-mobile-sidebar-open .chat-sidebar-frame {
    transform: translateX(0);
  }

  .langgraph-chat-layout.is-mobile-sidebar-open .chat-sidebar-backdrop {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 45;
    border: none;
    background: rgba(24, 24, 27, 0.28);
    cursor: pointer;
  }

  .chat-sidebar-frame .chat-sider {
    height: 100%;
  }

  .chat-desktop-sidebar-toggle {
    display: none;
  }

  .chat-mobile-sidebar-button {
    display: inline-flex;
  }
}

@media (max-width: 720px) {
  .chat-header {
    padding: 8px 10px;
  }

  .assistant-selector-pill {
    max-width: calc(100vw - 128px);
  }

  .assistant-selector-pill span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .assistant-thread-scroll {
    padding: 22px 12px 16px;
  }

  .conversation-canvas {
    width: 100%;
  }

  .assistant-empty-state {
    margin-top: 10vh;
  }

  .assistant-empty-state h2 {
    font-size: 24px;
  }

  .assistant-empty-state p {
    font-size: 16px;
  }

  .assistant-empty-actions {
    grid-template-columns: 1fr;
    margin-top: 56px;
  }

  .assistant-message-row.is-reading-mode-row {
    grid-template-columns: 26px minmax(0, 1fr);
    gap: 9px;
  }

  .assistant-message-avatar {
    width: 26px;
    height: 26px;
  }

  .assistant-message-row.is-chatgpt-bubble-row .assistant-message {
    max-width: 92%;
  }

  .assistant-scroll-bottom {
    right: 14px;
    bottom: 14px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .assistant-spin,
  .assistant-message-row,
  .chat-sidebar-frame {
    animation: none;
    transition: none;
  }
}
```

- [ ] **Step 4: Run full frontend tests**

Run:

```bash
npm run test
```

Expected: PASS across all existing frontend tests. If admin/connectors tests fail because of unrelated local environment fetch mocks, capture the exact failure and fix only if caused by this chat UI work.

- [ ] **Step 5: Run production build**

Run:

```bash
npm run build
```

Expected: TypeScript build and Vite build complete with exit code 0.

- [ ] **Step 6: Commit responsive polish**

Run:

```bash
git add src/test/chat-layout.test.tsx src/features/chat/chat.css src/features/chat/components/composer.css
git commit -m "feat: polish chat responsive layout"
```

---

### Task 6: Visual And Runtime Smoke Verification

**Files:**
- No source changes expected unless verification reveals a defect.

- [ ] **Step 1: Start the frontend dev server**

Run:

```bash
npm run dev
```

Expected: Vite serves the app on `http://127.0.0.1:1420/`. If port `1420` is occupied, run `npm run dev -- --port 1421`.

- [ ] **Step 2: Inspect desktop viewport**

Open the app at `http://127.0.0.1:1420/` and verify:

```text
Desktop checklist:
- Full left conversation sidebar is visible by default.
- Header sidebar button collapses and expands the sidebar.
- Main conversation column stays centered.
- Assistant selector pill reads OpenDesign Agent and has no fake model menu.
- Composer has disabled plus, Tools button, and round send/stop button.
- Tools menu has exactly 联网搜索, Dlubal 知识库, 连接器.
- No voice input button exists.
```

- [ ] **Step 3: Inspect mobile viewport**

Use browser responsive mode around `390px` width and verify:

```text
Mobile checklist:
- Sidebar is hidden by default.
- Header mobile sidebar button opens drawer.
- Backdrop closes drawer.
- Composer controls do not overlap.
- Long message text and code blocks stay within viewport.
```

- [ ] **Step 4: Run chat smoke test when LangGraph server is available**

If the local LangGraph server is already running on `http://127.0.0.1:2024`, send a short message:

```text
你好，简短回复。
```

Expected:

```text
- User message appears as a right-aligned light bubble.
- Assistant reply streams into the reading-mode area.
- Submit button becomes stop button while loading.
- No runtime error alert appears.
```

If the LangGraph server is not running, record this in the final handoff and do not block the UI-only implementation on backend availability.

- [ ] **Step 5: Final guard checks**

Run:

```bash
git diff -- package.json package-lock.json
```

Expected: no diff, proving no `assistant-ui` package or new dependency was added.

Run:

```bash
git status --short
```

Expected: only intended source/test files are modified. `.superpowers/` may remain untracked from the design companion and must not be staged.

- [ ] **Step 6: Commit verification fixes if any were needed**

If visual verification required source changes, commit them:

```bash
git add src/test/chat-layout.test.tsx src/test/thread-sidebar.test.tsx src/features/chat/components/ChatShell.tsx src/features/chat/components/ThreadSidebar.tsx src/features/chat/components/Composer.tsx src/features/chat/components/ConversationPane.tsx src/features/chat/chat.css src/features/chat/components/composer.css src/features/chat/components/thread-sidebar.css
git commit -m "fix: resolve chat UI verification issues"
```

If no source changes were needed, do not create an empty commit.

---

## Spec Coverage Map

- Main chat screen: Tasks 1, 4, 5, 6.
- Left conversation sidebar: Tasks 1, 2, 5.
- Minimal header and assistant selector pill: Task 1.
- Command-menu composer: Task 3.
- Three-item tools menu: Task 3.
- No voice button: Task 3 and Task 6.
- User bubble and assistant reading mode: Task 4.
- Neutral shadcn/ChatGPT visual system with cyan accents: Tasks 1-5.
- Existing runtime preserved: Tasks 3, 4, 5 tests plus Task 6 smoke verification.
- No `assistant-ui` dependency: Task 6 final guard.
