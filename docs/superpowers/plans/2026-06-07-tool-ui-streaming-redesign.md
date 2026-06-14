# Tool UI And Streaming Redesign Implementation Plan

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the chat tool-call and streaming status UI into a local assistant-ui-style ToolGroup/ToolFallback structure while preserving the current LangGraph runtime.

**Architecture:** Keep `ChatLayout.tsx` as the runtime owner. Refactor `ToolTimeline.tsx` into a collapsible local tool group with dedicated renderers and a fallback, then narrow `RunEventsPanel.tsx` so approvals and unassigned tools use the same grouped surface. Keep parsing helpers in `src/features/chat/lib/toolCalls.ts`.

**Tech Stack:** React 18, TypeScript, lucide-react, CSS files under the chat feature, Vitest, Testing Library, Vite.

---

## File Structure

- Modify `src/features/chat/components/ToolTimeline.tsx`: add local ToolGroup behavior, default-open logic, compact argument summaries, unknown-tool fallback copy, and accessible raw-data disclosure labels.
- Modify `src/features/chat/components/tool-timeline.css`: replace the current tiny scrollbar-only file with group/card/disclosure styling.
- Modify `src/features/chat/components/RunEventsPanel.tsx`: wrap active approvals in a grouped requires-action surface and make the operational status header compact.
- Modify `src/features/chat/components/run-events-panel.css`: style the compact run status and approval group without heavy panel chrome.
- Modify `src/test/tool-timeline.test.tsx`: assert grouped calls, collapse/expand, fallback behavior, status accessibility, and no raw JSON by default.
- Modify `src/test/run-events.test.tsx`: assert compact run state, grouped approval UI, preserved approval response behavior, and consumed interrupt handling.
- Do not modify `package.json` except to verify no `assistant-ui` dependency was added.

---

### Task 1: Local ToolGroup Tests And Shell

**Files:**
- Modify: `src/test/tool-timeline.test.tsx`
- Modify: `src/features/chat/components/ToolTimeline.tsx`
- Modify: `src/features/chat/components/tool-timeline.css`

- [ ] **Step 1: Write failing tests for grouped tool calls**

Add these tests near the start of `describe("Tool timeline", () => { ... })` after the first smoke test:

```tsx
it("groups consecutive tool calls behind an accessible local ToolGroup trigger", async () => {
  streamMocks.stream.toolCalls = [
    assembledToolCall({
      name: "search_dlubal_knowledge",
      callId: "tool-call-group-dlubal",
      input: { query: "RFEM 6 荷载组合", k: 5 },
      output: {
        status: "ready",
        query: "RFEM 6 荷载组合",
        hits: [{ citation: "RFEM6用户手册.pdf p.12" }],
        error: null,
      },
      status: "finished",
    }),
    assembledToolCall({
      name: "tavily_search",
      callId: "tool-call-group-running",
      input: { query: "RFEM 6 load combinations" },
      output: undefined,
      status: "running",
    }),
    assembledToolCall({
      name: "custom_business_tool",
      callId: "tool-call-group-fallback",
      input: { account_id: "acct-1" },
      output: { status: "ok", value: 42 },
      status: "finished",
    }),
  ];

  render(<ChatLayout />);

  const group = await screen.findByTestId("local-tool-group");
  const trigger = within(group).getByRole("button", { name: /3 个工具调用/ });
  expect(trigger).toHaveAttribute("aria-expanded", "true");
  expect(within(group).getByText("1 运行中")).toBeInTheDocument();
  expect(within(group).getByText("2 完成")).toBeInTheDocument();
  expect(within(group).getByLabelText("工具组运行中")).toBeInTheDocument();
});

it("collapses and expands completed local ToolGroups", async () => {
  streamMocks.stream.toolCalls = [
    assembledToolCall({
      name: "tavily_search",
      callId: "tool-call-collapse-1",
      input: { query: "南京 当前资讯" },
      output: { summary: "南京约 28°C。" },
      status: "finished",
    }),
  ];

  render(<ChatLayout />);

  const group = await screen.findByTestId("local-tool-group");
  const trigger = within(group).getByRole("button", { name: /1 个工具调用/ });
  expect(trigger).toHaveAttribute("aria-expanded", "true");
  expect(within(group).getByText(/28°C/)).toBeInTheDocument();

  fireEvent.click(trigger);

  expect(trigger).toHaveAttribute("aria-expanded", "false");
  expect(within(group).queryByText(/28°C/)).not.toBeInTheDocument();

  fireEvent.click(trigger);

  expect(trigger).toHaveAttribute("aria-expanded", "true");
  expect(within(group).getByText(/28°C/)).toBeInTheDocument();
});
```

- [ ] **Step 2: Run the focused tests and verify failure**

Run:

```bash
npm run test -- src/test/tool-timeline.test.tsx
```

Expected: FAIL because `local-tool-group`, group trigger buttons, collapse behavior, and `工具组运行中` are not implemented.

- [ ] **Step 3: Implement LocalToolGroup in `ToolTimeline.tsx`**

Replace the current `ToolCallList` implementation with this shape while keeping existing `ToolCallCard`, `useToolStatusCounts`, and renderer helpers:

```tsx
function hasActiveTool(counts: Record<ToolCallDisplayStatus, number>): boolean {
  return counts.running > 0 || counts.waiting > 0 || counts.error > 0;
}

function toolGroupLabel(count: number): string {
  return `${count} 个工具调用`;
}

export function ToolCallList({
  toolCalls,
  title = "工具调用",
}: {
  toolCalls: ToolCallView[];
  title?: string;
}) {
  const counts = useToolStatusCounts(toolCalls);
  const active = hasActiveTool(counts);
  const contentId = useId();
  const [open, setOpen] = useState(true);

  if (toolCalls.length === 0) {
    return null;
  }

  return (
    <section
      className={`message-tool-group ${active ? "is-active" : "is-complete"}`}
      data-testid="local-tool-group"
      data-active={active ? "true" : "false"}
    >
      <button
        type="button"
        className="message-tool-group-trigger"
        aria-expanded={open}
        aria-controls={contentId}
        onClick={() => setOpen((current) => !current)}
      >
        <span
          className="message-tool-group-loader"
          aria-label={active ? "工具组运行中" : "工具组已完成"}
          aria-live="polite"
        >
          {active ? <Loader2 size={15} className="assistant-spin" /> : <CheckCircle2 size={15} />}
        </span>
        <span className="message-tool-group-title">{toolGroupLabel(toolCalls.length)}</span>
        <span className="message-tool-group-context">{title}</span>
        <span className="message-tool-group-counts">
          {counts.running > 0 ? <span className="status-badge is-running">{counts.running} 运行中</span> : null}
          {counts.waiting > 0 ? <span className="status-badge is-waiting">{counts.waiting} 等待</span> : null}
          {counts.finished > 0 ? <span className="status-badge is-completed">{counts.finished} 完成</span> : null}
          {counts.error > 0 ? <span className="status-badge is-error">{counts.error} 失败</span> : null}
        </span>
        <ChevronDown
          size={15}
          className={`message-tool-group-chevron ${open ? "is-open" : ""}`}
          aria-hidden="true"
        />
      </button>
      {open ? (
        <ol id={contentId} className="message-tool-group-content">
          {toolCalls.map((toolCall) => (
            <ToolCallCard key={toolCall.callId} toolCall={toolCall} />
          ))}
        </ol>
      ) : null}
    </section>
  );
}
```

- [ ] **Step 4: Add LocalToolGroup CSS**

Replace `src/features/chat/components/tool-timeline.css` with group styles that match the existing neutral chat design:

```css
.message-tool-group {
  width: min(100%, 920px);
  margin-top: 12px;
  border: 1px solid #e4e4e7;
  border-radius: 12px;
  background: #fff;
  box-shadow: 0 1px 2px rgba(24, 24, 27, 0.04);
  overflow: hidden;
}

.message-tool-group.is-active {
  border-color: #a5f3fc;
}

.message-tool-group-trigger {
  width: 100%;
  min-height: 42px;
  border: 0;
  background: transparent;
  color: #18181b;
  padding: 8px 12px;
  display: flex;
  align-items: center;
  gap: 8px;
  text-align: left;
  cursor: pointer;
}

.message-tool-group-trigger:focus-visible {
  outline: 2px solid #0891b2;
  outline-offset: -2px;
}

.message-tool-group-loader {
  width: 20px;
  height: 20px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #0891b2;
  flex: 0 0 auto;
}

.message-tool-group-title {
  font-size: 13px;
  font-weight: 750;
}

.message-tool-group-context {
  color: #71717a;
  font-size: 12px;
}

.message-tool-group-counts {
  margin-left: auto;
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 6px;
}

.message-tool-group-chevron {
  color: #71717a;
  transition: transform 180ms ease;
}

.message-tool-group-chevron.is-open {
  transform: rotate(180deg);
}

.message-tool-group-content {
  margin: 0;
  padding: 10px;
  list-style: none;
  display: grid;
  gap: 9px;
  border-top: 1px solid #f1f1f3;
}

.message-tool-stack pre,
.message-tool-group pre {
  scrollbar-width: thin;
  scrollbar-color: #94a3b8 #0f172a;
}

.message-tool-stack pre::-webkit-scrollbar,
.message-tool-group pre::-webkit-scrollbar {
  height: 8px;
  width: 8px;
}

.message-tool-stack pre::-webkit-scrollbar-thumb,
.message-tool-group pre::-webkit-scrollbar-thumb {
  border-radius: 999px;
  background: #94a3b8;
}

.message-tool-stack pre::-webkit-scrollbar-track,
.message-tool-group pre::-webkit-scrollbar-track {
  background: #0f172a;
}
```

- [ ] **Step 5: Run Task 1 tests**

Run:

```bash
npm run test -- src/test/tool-timeline.test.tsx
```

Expected: the new group tests pass. Any failures from old raw-data or fallback assertions are handled in Task 2 and Task 4.

---

### Task 2: Summary Density And Fallback

**Files:**
- Modify: `src/test/tool-timeline.test.tsx`
- Modify: `src/features/chat/components/ToolTimeline.tsx`
- Modify: `src/features/chat/components/tool-timeline.css`

- [ ] **Step 1: Update tests for compact args and fallback**

Change the unknown-tool test to require fallback copy and hidden raw JSON by default:

```tsx
it("uses the generic fallback for unknown tools without dumping raw JSON by default", async () => {
  streamMocks.stream.toolCalls = [
    assembledToolCall({
      name: "custom_business_tool",
      callId: "tool-call-custom-business",
      input: { account_id: "acct-1" },
      output: { status: "ok", value: 42 },
    }),
  ];

  render(<ChatLayout />);

  const conversation = await screen.findByTestId("conversation-message-list");
  expect(within(conversation).getByText("custom_business_tool")).toBeInTheDocument();
  expect(within(conversation).getByText("使用了未配置专属界面的工具。")).toBeInTheDocument();
  expect(within(conversation).queryByText(/"value": 42/)).not.toBeInTheDocument();

  fireEvent.click(within(conversation).getByRole("button", { name: /查看原始数据/ }));

  expect(within(conversation).getByText(/"value": 42/)).toBeInTheDocument();
  expect(within(conversation).queryByTestId("dlubal-tool-summary")).not.toBeInTheDocument();
});
```

Add a compact argument assertion to an existing search test:

```tsx
expect(within(conversation).getByText("参数摘要")).toBeInTheDocument();
expect(within(conversation).queryByText(/"query":/)).not.toBeInTheDocument();
```

- [ ] **Step 2: Run the focused tests and verify failure**

Run:

```bash
npm run test -- src/test/tool-timeline.test.tsx
```

Expected: FAIL because current input preview and fallback still expose code blocks in the default card body.

- [ ] **Step 3: Replace `ToolInputPreview` with compact args**

In `ToolTimeline.tsx`, replace `ToolInputPreview` with:

```tsx
function toolArgEntries(input: unknown): Array<[string, string]> {
  if (!isRecord(input)) {
    return [];
  }
  return Object.entries(input)
    .filter(([, value]) => hasMeaningfulValue(value))
    .slice(0, 3)
    .map(([key, value]) => [key, truncateText(String(typeof value === "string" ? value : formatToolValue(value)), 96)]);
}

function ToolArgsSummary({ input }: { input: unknown }) {
  const entries = toolArgEntries(input);

  return (
    <section className="tool-args-summary">
      <div className="tool-section-label">
        <Braces size={13} />
        <span>参数摘要</span>
      </div>
      {isProbablyMalformedJson(input) ? (
        <span className="tool-warning">
          <AlertTriangle size={12} />
          参数不是有效 JSON，已按文本展示。
        </span>
      ) : null}
      {entries.length > 0 ? (
        <dl>
          {entries.map(([key, value]) => (
            <div key={key}>
              <dt>{key}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      ) : (
        <p>此工具调用没有传入参数。</p>
      )}
    </section>
  );
}
```

Update `ToolCallCard` body to call:

```tsx
<ToolArgsSummary input={snapshot.input} />
<ToolResultSummary snapshot={snapshot} />
```

- [ ] **Step 4: Add local fallback summary**

Replace the generic `hasResult` branch in `ToolResultSummary` with:

```tsx
if (hasResult) {
  return (
    <section className="tool-fallback-summary" data-testid="tool-fallback-summary">
      <span className="tool-section-label">
        <Wrench size={13} />
        <span>通用工具</span>
      </span>
      <p>使用了未配置专属界面的工具。</p>
      {snapshot.status === "error" ? (
        <p className="tool-error-text">{String(snapshot.error ?? snapshot.output ?? "工具调用失败")}</p>
      ) : null}
    </section>
  );
}
```

Keep `ToolCallRawData` as the place where full result JSON appears.

- [ ] **Step 5: Rename raw disclosure text**

In `ToolCallRawData`, change the disclosure text:

```tsx
{open ? "隐藏原始数据" : "查看原始数据"}
```

Keep the copy buttons labelled `复制输入` and `复制输出`.

- [ ] **Step 6: Add compact summary CSS**

Append to `tool-timeline.css`:

```css
.tool-args-summary,
.tool-fallback-summary {
  display: grid;
  gap: 8px;
  border: 1px solid #e4e4e7;
  border-radius: 9px;
  background: #fff;
  padding: 10px;
}

.tool-section-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: #71717a;
  font-size: 11px;
  font-weight: 800;
  text-transform: uppercase;
}

.tool-args-summary dl {
  margin: 0;
  display: grid;
  gap: 6px;
}

.tool-args-summary dl > div {
  display: grid;
  grid-template-columns: 72px minmax(0, 1fr);
  gap: 8px;
  font-size: 12px;
}

.tool-args-summary dt {
  color: #71717a;
  font-weight: 750;
}

.tool-args-summary dd {
  margin: 0;
  min-width: 0;
  color: #18181b;
  overflow-wrap: anywhere;
}

.tool-args-summary p,
.tool-fallback-summary p {
  margin: 0;
  color: #52525b;
  font-size: 12px;
  line-height: 1.5;
}

.tool-warning {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: #b45309;
  font-size: 12px;
  font-weight: 650;
}

.tool-error-text {
  color: #b91c1c !important;
  font-weight: 650;
}
```

- [ ] **Step 7: Run Task 2 tests**

Run:

```bash
npm run test -- src/test/tool-timeline.test.tsx
```

Expected: compact args and fallback assertions pass.

---

### Task 3: Approval As Requires-Action Group

**Files:**
- Modify: `src/test/run-events.test.tsx`
- Modify: `src/features/chat/components/RunEventsPanel.tsx`
- Modify: `src/features/chat/components/run-events-panel.css`

- [ ] **Step 1: Update approval tests**

In `submits edited MCP approval args from the interrupt card`, add:

```tsx
const approvalGroup = await screen.findByTestId("tool-approval-group");
expect(within(approvalGroup).getByRole("button", { name: /1 个工具调用/ })).toHaveAttribute(
  "aria-expanded",
  "true",
);
expect(within(approvalGroup).getByText("需要确认")).toBeInTheDocument();
```

Keep the existing `tool-approval-card`, textarea, and button assertions.

Update the first run-events test to expect compact wording:

```tsx
expect(within(runEvents).getByText("执行状态")).toBeInTheDocument();
expect(within(runEvents).queryByText("运行状态")).not.toBeInTheDocument();
expect(within(runEvents).getByText("流式生成中")).toBeInTheDocument();
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
npm run test -- src/test/run-events.test.tsx
```

Expected: FAIL because approval is not wrapped in `tool-approval-group` and the header still says `运行状态`.

- [ ] **Step 3: Add `ApprovalToolGroup` in `RunEventsPanel.tsx`**

Above `export function RunEventsPanel`, add:

```tsx
type ApprovalToolGroupProps = {
  activeInterrupt: InterruptView;
  approvalAllows: (decision: "approve" | "edit" | "reject") => boolean;
  approvalDraftArgs: string;
  approvalDraftError: string;
  isApprovalSubmitting: boolean;
  onApprovalDraftChange: (value: string) => void;
  onRespondToApproval: (type: "approve" | "edit" | "reject") => void;
};

function ApprovalToolGroup({
  activeInterrupt,
  approvalAllows,
  approvalDraftArgs,
  approvalDraftError,
  isApprovalSubmitting,
  onApprovalDraftChange,
  onRespondToApproval,
}: ApprovalToolGroupProps) {
  const contentId = useId();
  const [open, setOpen] = useState(true);

  return (
    <section className="approval-tool-group" data-testid="tool-approval-group">
      <button
        type="button"
        className="approval-tool-group-trigger"
        aria-expanded={open}
        aria-controls={contentId}
        onClick={() => setOpen((current) => !current)}
      >
        <ShieldAlert size={15} aria-hidden="true" />
        <span>1 个工具调用</span>
        <span className="status-badge is-waiting">需要确认</span>
      </button>
      {open ? (
        <div id={contentId}>
          <ApprovalCard
            activeInterrupt={activeInterrupt}
            approvalAllows={approvalAllows}
            approvalDraftArgs={approvalDraftArgs}
            approvalDraftError={approvalDraftError}
            isApprovalSubmitting={isApprovalSubmitting}
            onApprovalDraftChange={onApprovalDraftChange}
            onRespondToApproval={onRespondToApproval}
          />
        </div>
      ) : null}
    </section>
  );
}
```

Move the existing approval card JSX into an `ApprovalCard` helper with the same props. Preserve `data-testid="tool-approval-card"` and all button labels.

- [ ] **Step 4: Compact the run header**

In the `RunEventsPanel` header, change:

```tsx
<span>运行状态</span>
```

to:

```tsx
<span>执行状态</span>
```

Replace the inline approval card block with:

```tsx
{activeInterrupt ? (
  <ApprovalToolGroup
    activeInterrupt={activeInterrupt}
    approvalAllows={approvalAllows}
    approvalDraftArgs={approvalDraftArgs}
    approvalDraftError={approvalDraftError}
    isApprovalSubmitting={isApprovalSubmitting}
    onApprovalDraftChange={onApprovalDraftChange}
    onRespondToApproval={onRespondToApproval}
  />
) : null}
```

- [ ] **Step 5: Add approval group CSS**

Append to `run-events-panel.css`:

```css
.approval-tool-group {
  border: 1px solid #f59e0b;
  border-radius: 12px;
  background: #fff;
  overflow: hidden;
}

.approval-tool-group-trigger {
  width: 100%;
  min-height: 42px;
  border: 0;
  background: #fffbeb;
  color: #92400e;
  padding: 8px 12px;
  display: flex;
  align-items: center;
  gap: 8px;
  font: inherit;
  font-size: 13px;
  font-weight: 750;
  cursor: pointer;
}

.approval-tool-group-trigger:focus-visible {
  outline: 2px solid #0891b2;
  outline-offset: -2px;
}

.approval-tool-group .approval-card {
  border: 0;
  border-top: 1px solid #fde68a;
  border-radius: 0;
}
```

- [ ] **Step 6: Run Task 3 tests**

Run:

```bash
npm run test -- src/test/run-events.test.tsx
```

Expected: run-events and approval tests pass.

---

### Task 4: Preserve Existing Dedicated Renderers And Message-Derived Tool Calls

**Files:**
- Modify: `src/test/tool-timeline.test.tsx`
- Modify: `src/features/chat/components/ToolTimeline.tsx`

- [ ] **Step 1: Update existing assertions for renamed disclosure**

Replace old button queries:

```tsx
getByRole("button", { name: /展开输入与结果/ })
```

with:

```tsx
getByRole("button", { name: /查看原始数据/ })
```

Keep the copy input/output assertions unchanged.

- [ ] **Step 2: Ensure message-derived tools still group**

Add this assertion to the message-derived tool call test after `conversation` is found:

```tsx
const group = within(conversation).getByTestId("local-tool-group");
expect(within(group).getByRole("button", { name: /1 个工具调用/ })).toBeInTheDocument();
```

- [ ] **Step 3: Run focused tests**

Run:

```bash
npm run test -- src/test/tool-timeline.test.tsx
```

Expected: all `tool-timeline` tests pass.

---

### Task 5: Verification And Dependency Guard

**Files:**
- Modify only if needed: `src/test/tool-timeline.test.tsx`, `src/test/run-events.test.tsx`, chat component files

- [ ] **Step 1: Run focused regression tests**

Run:

```bash
npm run test -- src/test/tool-timeline.test.tsx src/test/run-events.test.tsx
```

Expected: PASS.

- [ ] **Step 2: Run full chat-adjacent tests**

Run:

```bash
npm run test -- src/test/chat-layout.test.tsx src/test/tool-timeline.test.tsx src/test/run-events.test.tsx
```

Expected: PASS.

- [ ] **Step 3: Verify no assistant-ui dependency/import**

Run:

```bash
Select-String -Path 'package.json','src\**\*.ts','src\**\*.tsx' -Pattern '@assistant-ui/react','assistant-ui'
```

Expected: no matches except documentation/spec/plan files if the command is extended to `docs`.

- [ ] **Step 4: Build**

Run:

```bash
npm run build
```

Expected: PASS.

- [ ] **Step 5: Manual visual check**

Start the app if no dev server is running:

```bash
npm run dev
```

Open the chat page and verify:

- running tool group is open and compact;
- completed tool group can collapse and expand;
- Dlubal, web search, MCP, unknown fallback, and approval states are visually consistent;
- raw JSON appears only after `查看原始数据`;
- mobile width does not overflow.
