import { createRoot } from "react-dom/client";
import { useEffect, useLayoutEffect, useRef } from "react";
import { getCurrentWindow } from "@tauri-apps/api/window";
import {
  useAui,
  useAuiState,
  type AssistantRuntime,
} from "@assistant-ui/react";
import {
  MyAssistant,
  MyAssistantProvider,
} from "../../src/features/chat/MyAssistant";
import { useAgentServerRuntime } from "../../src/lib/backend/lifecycle/agent-runtime";
import {
  useWorkspaceExecutionRuntime,
  useWorkspaceRuntime,
} from "../../src/features/workspaces/runtime";
import { ApiServerProvider } from "../../src/lib/backend/lifecycle/api-server-provider";
import { PluginRuntimeProvider } from "../../src/features/plugins/components/plugins/plugin-runtime-provider";
import { useThreadLoading } from "../../src/features/chat/components/thread-loading-context";
import { disposeAgentServerFetch } from "../../src/lib/backend/transport/http-transport";
import type { AgentServerConnection } from "../../src/lib/backend/lifecycle/agent-server-contract";

const messageSelector =
  '[data-slot="aui_user-message-root"], [data-slot="aui_assistant-message-root"]';
const ids = Array.from(
  { length: 31 },
  (_, index) => `10000000-0000-4000-8000-${String(index).padStart(12, "0")}`,
);
const sleep = (ms: number) =>
  new Promise<void>((resolve) => setTimeout(resolve, ms));
async function until(
  predicate: () => boolean,
  message: string,
  deadline = 5000,
) {
  const start = performance.now();
  while (!predicate()) {
    if (performance.now() - start > deadline) throw new Error(message);
    await sleep(1);
  }
}
const text = (runtime: AssistantRuntime, id?: string) => {
  const thread = id ? runtime.threads.getById(id) : runtime.thread;
  return thread
    .getState()
    .messages.flatMap((message) =>
      message.content.map((part) => (part.type === "text" ? part.text : "")),
    )
    .join(" ");
};
const finish = async (result: object) => {
  await globalThis.fetch("/fixture/report", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(result),
  });
  await getCurrentWindow().close();
};

function Controls({
  runtime,
  connection,
}: {
  runtime: AssistantRuntime;
  connection: AgentServerConnection;
}) {
  const loading = useThreadLoading()!;
  const readiness = useWorkspaceExecutionRuntime().state;
  const catalog = useWorkspaceRuntime().catalog;
  const mainId = useAuiState((state) => state.threads.mainThreadId);
  const latest = useRef({ loading, mainId, readiness, catalog });
  useLayoutEffect(() => {
    latest.current = { loading, mainId, readiness, catalog };
  });
  const phases = useRef<
    { remoteId: string | undefined; phase: string; error: string | undefined }[]
  >([]);
  useLayoutEffect(() => {
    const remoteId = runtime.threads.getItemById(mainId).getState().remoteId;
    phases.current.push({
      remoteId,
      phase: loading.state.phase,
      error: loading.state.error,
    });
  }, [runtime, mainId, loading.state.phase, loading.state.error]);
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    let stage = "bootstrap";
    let progressDetails: {
      beforeCharacters: number;
      afterCharacters: number;
      running: boolean;
    }[] = [];
    const visibleLoading: Record<string, number> = {
      cold: 0,
      warm: 0,
      slow: 0,
      timeout: 0,
    };
    let sawLoading = false;
    const observer = new MutationObserver(() => {
      const visible = [...document.querySelectorAll('[role="status"]')].some(
        (element) =>
          element.textContent?.includes("正在加载对话") &&
          !element.closest("[hidden]"),
      );
      if (visible && !sawLoading && stage in visibleLoading)
        visibleLoading[stage]++;
      sawLoading = visible;
    });
    observer.observe(document.body, {
      subtree: true,
      childList: true,
      attributes: true,
      characterData: true,
    });
    const localId = (remoteId: string) =>
      runtime.threads
        .getState()
        .threadIds.find(
          (id) =>
            runtime.threads.getItemById(id).getState().remoteId === remoteId,
        );
    let expectedMessages = { foregroundMessages: 1, backgroundMessages: 1 };
    const domMessageCounts: number[] = [];
    const select = async (remoteId: string) => {
      const start = performance.now();
      const button = document.querySelector<HTMLButtonElement>(
        `button[data-thread="${remoteId}"]`,
      )!;
      button.click();
      await until(() => {
        const current = latest.current;
        const metadata = runtime.threads.getItemById(current.mainId).getState();
        const rendered = document.querySelector(`[data-current="${remoteId}"]`);
        const paragraphs = rendered?.querySelectorAll(messageSelector);
        const expected =
          ids.indexOf(remoteId) < 6
            ? expectedMessages.backgroundMessages
            : expectedMessages.foregroundMessages;
        return (
          metadata.remoteId === remoteId &&
          current.loading.state.phase === "ready" &&
          current.readiness.phase === "ready" &&
          current.readiness.readiness.ready &&
          Boolean(
            document.querySelector(
              `[data-current="${remoteId}"]:not([hidden])`,
            ),
          ) &&
          !document
            .querySelector(`[data-current="${remoteId}"]`)
            ?.closest("[hidden]") &&
          paragraphs?.length === expected &&
          Boolean(
            paragraphs[0]?.textContent?.includes(`History ${remoteId}`),
          ) &&
          Boolean(
            paragraphs[expected - 1]?.textContent?.includes(
              `History ${remoteId}`,
            ),
          )
        );
      }, `Thread ready deadline: ${stage}`);
      if (stage === "cold" || stage === "warm")
        domMessageCounts.push(
          document
            .querySelector(`[data-current="${remoteId}"]`)!
            .querySelectorAll(messageSelector).length,
        );
      return performance.now() - start;
    };
    void (async () => {
      expectedMessages = await globalThis
        .fetch("/fixture/metrics")
        .then((response) => response.json());
      await until(
        () => !runtime.threads.getState().isLoading,
        "List loading deadline",
      );
      await until(
        () =>
          latest.current.catalog.phase === "ready" &&
          latest.current.catalog.listedWorkspaces.length === 1,
        "Workspace catalog did not become ready",
      );
      const active: string[] = [];
      for (const remoteId of ids.slice(0, 6)) {
        await select(remoteId);
        runtime.thread.append({
          role: "user",
          content: [{ type: "text", text: "Native fixture stream" }],
        });
        await until(
          () =>
            runtime.thread.getState().isRunning &&
            text(runtime).includes("Live tick"),
          "Stream did not run",
        );
        active.push(localId(remoteId)!);
      }
      const before = active.map((id) => text(runtime, id));
      stage = "cold";
      const cold: number[] = [];
      for (const remoteId of ids.slice(6, 26))
        cold.push(await select(remoteId));
      const progressing = active.map(
        (id, index) =>
          runtime.threads.getById(id).getState().isRunning &&
          text(runtime, id) !== before[index],
      );
      progressDetails = active.map((id, index) => ({
        beforeCharacters: before[index]!.length,
        afterCharacters: text(runtime, id).length,
        running: runtime.threads.getById(id).getState().isRunning,
      }));
      if (progressing.some((value) => !value))
        throw new Error("Background runtime lost progress");
      // Ready can paint before the SDK's optional history list settles. Wait
      // for those already-started cold reads outside measured switch latency.
      let beforeWarm: {
        historyReads: number;
        stateReads: number;
        endReads: number;
        readinessReads: number;
        historyThreadIds: string[];
        pendingHistory: number;
      };
      const settling = performance.now();
      do {
        beforeWarm = await globalThis
          .fetch("/fixture/metrics")
          .then((response) => response.json());
        if (
          beforeWarm.pendingHistory === 0 &&
          ids
            .slice(6, 26)
            .every((id) => beforeWarm.historyThreadIds.includes(id))
        )
          break;
        if (performance.now() - settling > 1000)
          throw new Error("Cold history settlement deadline");
        await sleep(1);
      } while (true);
      const hot = ids.slice(6, 26);
      stage = "warm";
      const warm: number[] = [];
      for (let index = 0; index < 20; index++)
        warm.push(await select(hot[index % hot.length]!));
      const afterWarm = await globalThis
        .fetch("/fixture/metrics")
        .then((response) => response.json());
      stage = "cold-cancel";
      const cancelledId = ids[30]!;
      const retainedId = ids[6]!;
      const readMetrics = async () =>
        globalThis
          .fetch("/fixture/metrics")
          .then((response) => response.json());
      const counts = (snapshot: Awaited<ReturnType<typeof readMetrics>>) =>
        snapshot.threadReads[cancelledId] ?? {
          state: 0,
          history: 0,
          end: 0,
          readiness: 0,
          cancelledState: 0,
          commands: 0,
          endMutations: 0,
        };
      const initial = counts(await readMetrics());
      if (initial.state || initial.history)
        throw new Error("Cold-cancel thread already hydrated");
      const phaseStart = phases.current.length;
      document
        .querySelector<HTMLButtonElement>(
          `button[data-thread="${cancelledId}"]`,
        )!
        .click();
      const startedAt = performance.now();
      while (counts(await readMetrics()).state === 0) {
        if (performance.now() - startedAt > 1000)
          throw new Error("Cold-cancel state request did not start");
        await sleep(1);
      }
      await sleep(50);
      const switchedAwayAt = performance.now();
      await select(retainedId);
      const cancellationDeadline = performance.now();
      let cancelled = counts(await readMetrics());
      while (cancelled.cancelledState === 0) {
        if (performance.now() - cancellationDeadline > 1000)
          throw new Error(
            "Cold-cancel state request was not actually cancelled",
          );
        await sleep(1);
        cancelled = counts(await readMetrics());
      }
      const repairedMs = await select(cancelledId);
      const settlingRepair = performance.now();
      let repairedSnapshot = await readMetrics();
      while (
        repairedSnapshot.pendingHistory !== 0 ||
        !repairedSnapshot.historyThreadIds.includes(cancelledId)
      ) {
        if (performance.now() - settlingRepair > 1000)
          throw new Error("Cold-cancel repaired history did not settle");
        await sleep(1);
        repairedSnapshot = await readMetrics();
      }
      const repaired = counts(repairedSnapshot);
      if (repaired.state < 2 || repaired.end < 2 || repaired.readiness < 2)
        throw new Error("Cold-cancel repair missed fresh authoritative reads");
      const revisitPhaseStart = phases.current.length;
      await select(retainedId);
      const revisitMs = await select(cancelledId);
      const revisitedSnapshot = await readMetrics();
      const revisited = counts(revisitedSnapshot);
      if (
        revisitedSnapshot.stateReads !== repairedSnapshot.stateReads ||
        revisitedSnapshot.historyReads !== repairedSnapshot.historyReads
      )
        throw new Error(
          "Cold-cancel B to A revisit repeated a state/history GET",
        );
      if (
        revisited.state !== repaired.state ||
        revisited.history !== repaired.history
      )
        throw new Error("Cold-cancel repaired warm revisit repeated hydration");
      if (
        revisited.end <= repaired.end ||
        revisited.readiness <= repaired.readiness
      )
        throw new Error(
          "Cold-cancel warm revisit skipped END/readiness verification",
        );
      if (revisited.commands || revisited.endMutations)
        throw new Error("Cold-cancel navigation replayed a mutating operation");
      if (
        phases.current
          .slice(revisitPhaseStart)
          .some((entry) => entry.phase === "failed")
      )
        throw new Error("Cold-cancel warm revisit showed failure");
      const coldCancel = {
        passed: true,
        threadId: cancelledId,
        retainedThreadId: retainedId,
        switchedAwayAfterStateStartedMs: switchedAwayAt - startedAt,
        repairedMs,
        revisitMs,
        cancelled,
        repaired,
        revisited,
        phases: phases.current.slice(phaseStart),
        warmReads: {
          allThreadsState:
            revisitedSnapshot.stateReads - repairedSnapshot.stateReads,
          allThreadsHistory:
            revisitedSnapshot.historyReads - repairedSnapshot.historyReads,
          state: revisited.state - repaired.state,
          history: revisited.history - repaired.history,
          end: revisited.end - repaired.end,
          readiness: revisited.readiness - repaired.readiness,
        },
      };
      stage = "approval";
      const approvalBefore = await globalThis
        .fetch("/fixture/metrics")
        .then((response) => response.json());
      document
        .querySelector<HTMLButtonElement>(`button[data-thread="${ids[28]}"]`)!
        .click();
      await until(
        () =>
          latest.current.loading.state.phase === "ready" &&
          document.body.textContent?.includes("Native pending operation") ===
            true &&
          [...document.querySelectorAll("button")].some(
            (button) => button.textContent === "允许一次",
          ),
        "Production pending approval did not render",
      );
      const approvalAfter = await globalThis
        .fetch("/fixture/metrics")
        .then((response) => response.json());
      const approval = {
        rendered: true,
        checkpointReads: approvalAfter.stateReads - approvalBefore.stateReads,
        endReads: approvalAfter.endReads - approvalBefore.endReads,
      };
      if (approval.checkpointReads < 2 || approval.endReads < 1)
        throw new Error("Approval lacked authoritative reads");
      stage = "tool-source";
      document
        .querySelector<HTMLButtonElement>(`button[data-thread="${ids[29]}"]`)!
        .click();
      await until(
        () =>
          latest.current.loading.state.phase === "ready" &&
          document.body.textContent?.includes("Native source answer") ===
            true &&
          document.querySelector(
            'button[aria-label="查看来源 · Native source document"]',
          ) !== null,
        "Production source citation did not render",
      );
      const citation = document.querySelector<HTMLButtonElement>(
        'button[aria-label="查看来源 · Native source document"]',
      )!;
      citation.click();
      if (
        document.activeElement?.getAttribute("aria-label") !==
        "Native source document"
      )
        throw new Error("Source citation target mismatch");
      document
        .querySelector<HTMLButtonElement>('[data-slot="tool-group-trigger"]')
        ?.click();
      await until(
        () =>
          [...document.querySelectorAll("button")].some((button) =>
            button.textContent?.includes("fixture_native_lookup"),
          ),
        "Production tool name missing",
      );
      const tool = [...document.querySelectorAll("button")].find((button) =>
        button.textContent?.includes("fixture_native_lookup"),
      );
      if (!tool) throw new Error("Production tool presentation missing");
      tool.click();
      await until(
        () =>
          document.body.textContent?.includes("Native tool result") === true,
        "Tool result did not expand",
      );
      const presentation = {
        markdown: Boolean(document.querySelector("strong")),
        sourceCitation: true,
        sourceTarget: true,
        toolResult: true,
      };
      stage = "slow";
      const slow = await select(ids[26]!);
      stage = "timeout";
      const timeoutStarted = performance.now();
      document
        .querySelector<HTMLButtonElement>(`button[data-thread="${ids[27]}"]`)!
        .click();
      await until(
        () =>
          latest.current.loading.state.phase === "failed" &&
          latest.current.loading.state.error === "timeout",
        "Read timeout did not fail closed",
        11000,
      );
      const timeoutMs = performance.now() - timeoutStarted;
      const timeoutPageVisible =
        document.body.textContent?.includes("对话加载失败");
      if (!timeoutPageVisible) throw new Error("Timeout page missing");
      const runningAtEnd = active.filter(
        (id) => runtime.threads.getById(id).getState().isRunning,
      ).length;
      disposeAgentServerFetch(connection);
      observer.disconnect();
      const stats = (values: number[]) => ({
        p50Ms: [...values].sort((a, b) => a - b)[
          Math.floor(values.length * 0.5)
        ],
        p95Ms: [...values].sort((a, b) => a - b)[
          Math.ceil(values.length * 0.95) - 1
        ],
        maxMs: Math.max(...values),
        timingsMs: values,
      });
      await finish({
        passed: true,
        kind: "native-product-thread-ui",
        engine: navigator.userAgent,
        activeRuntimes: runningAtEnd,
        backgroundProgress: progressing,
        coldCancel,
        approval,
        presentation,
        cold: stats(cold),
        warm: stats(warm),
        renderedMessageCount: {
          min: Math.min(...domMessageCounts),
          max: Math.max(...domMessageCounts),
          switches: domMessageCounts.length,
        },
        slowMs: slow,
        timeoutMs,
        timeoutPageVisible,
        visibleLoading,
        warmHttpReads: {
          history: afterWarm.historyReads - beforeWarm.historyReads,
          state: afterWarm.stateReads - beforeWarm.stateReads,
          end: afterWarm.endReads - beforeWarm.endReads,
          readiness: afterWarm.readinessReads - beforeWarm.readinessReads,
        },
        currentTitle: latest.current.loading.state.title,
      });
    })().catch(async (error: unknown) => {
      disposeAgentServerFetch(connection);
      observer.disconnect();
      await finish({
        passed: false,
        kind: "native-product-thread-ui",
        stage,
        category: error instanceof Error ? error.name : "Unknown",
        detail: error instanceof Error ? error.message : "Unknown",
        phase: latest.current.loading.state.phase,
        loadError: latest.current.loading.state.error,
        readiness: latest.current.readiness,
        renderedMessageRoots: document.querySelectorAll(messageSelector).length,
        renderedTail: document.body.textContent?.slice(-1000),
        messageCount: runtime.thread.getState().messages.length,
        progressDetails,
        activeRuntimes: runtime.threads
          .getState()
          .threadIds.filter(
            (id) => runtime.threads.getItemById(id).getState().isRunning,
          ).length,
      });
    });
  }, [runtime, connection]);
  const remote = runtime.threads.getItemById(mainId).getState().remoteId;
  return (
    <>
      <aside>
        {ids.map((id) => (
          <button
            key={id}
            data-thread={id}
            onClick={() => {
              void loading.selectThread(localIdFor(runtime, id));
            }}
          >
            {id}
          </button>
        ))}
      </aside>
      <section data-current={remote} style={{ height: "calc(100% - 120px)" }}>
        <MyAssistant />
      </section>
    </>
  );
}
function localIdFor(runtime: AssistantRuntime, remoteId: string) {
  return (
    runtime.threads
      .getState()
      .threadIds.find(
        (id) =>
          runtime.threads.getItemById(id).getState().remoteId === remoteId,
      ) ?? remoteId
  );
}

function ReadyControls() {
  const aui = useAui();
  const lifecycle = useAgentServerRuntime();
  // Observation only: reuse the product's sole runtime to inspect retained
  // background threads. No fixture runtime/provider is constructed.
  const runtime = aui.threads.__internal_getAssistantRuntime?.();
  if (!runtime || lifecycle.state.phase !== "ready") return null;
  return <Controls runtime={runtime} connection={lifecycle.state.connection} />;
}
function ProductControls() {
  const lifecycle = useAgentServerRuntime();
  return lifecycle.state.phase === "ready" ? <ReadyControls /> : null;
}
function App() {
  return (
    <ApiServerProvider>
      <PluginRuntimeProvider>
        <MyAssistantProvider>
          <ProductControls />
        </MyAssistantProvider>
      </PluginRuntimeProvider>
    </ApiServerProvider>
  );
}
function mount() {
  const root = document.createElement("main");
  document.body.append(root);
  createRoot(root).render(<App />);
}
if (document.readyState === "loading")
  document.addEventListener("DOMContentLoaded", mount, { once: true });
else mount();
