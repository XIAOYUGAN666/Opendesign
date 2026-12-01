export type ThreadLoadError = "history" | "approval" | "navigation" | "timeout";
export type ThreadLoadPhase = "loading" | "ready" | "failed";
export type ThreadLoadSnapshot = {
  readonly attempt: number;
  readonly targetId: string;
  readonly title: string;
  readonly phase: ThreadLoadPhase;
  readonly requiresRecovery: boolean;
  readonly showLoading?: boolean;
  readonly historyReady?: boolean;
  readonly error?: ThreadLoadError;
};

export class ThreadLoadCoordinator {
  private snapshot: ThreadLoadSnapshot = {
    attempt: 0,
    targetId: "",
    title: "新对话",
    phase: "ready",
    requiresRecovery: false,
    showLoading: false,
    historyReady: true,
  };
  private readonly listeners = new Set<() => void>();
  private timer: ReturnType<typeof setTimeout> | undefined;
  private indicatorTimer: ReturnType<typeof setTimeout> | undefined;
  private historyReady = true;
  private approvalReady = true;
  constructor(private onTimeout?: (targetId: string) => void) {}
  setTimeoutHandler(handler: (targetId: string) => void) {
    this.onTimeout = handler;
  }
  getSnapshot = () => this.snapshot;
  subscribe = (listener: () => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };
  private publish(snapshot: ThreadLoadSnapshot) {
    this.snapshot = snapshot;
    for (const listener of this.listeners) listener();
  }
  private clearTimer() {
    if (this.timer !== undefined) clearTimeout(this.timer);
    this.timer = undefined;
    if (this.indicatorTimer !== undefined) clearTimeout(this.indicatorTimer);
    this.indicatorTimer = undefined;
  }
  private armTimer() {
    if (this.timer !== undefined) return;
    const attempt = this.snapshot.attempt;
    this.indicatorTimer = setTimeout(() => {
      this.indicatorTimer = undefined;
      if (
        this.snapshot.attempt === attempt &&
        this.snapshot.phase === "loading"
      )
        this.publish({ ...this.snapshot, showLoading: true });
    }, 150);
    this.timer = setTimeout(() => {
      this.timer = undefined;
      if (
        this.snapshot.attempt !== attempt ||
        this.snapshot.phase !== "loading"
      )
        return;
      this.publish({ ...this.snapshot, phase: "failed", error: "timeout" });
      this.onTimeout?.(this.snapshot.targetId);
    }, 10_000);
  }
  begin(targetId: string, title: string, requiresRecovery: boolean) {
    this.clearTimer();
    this.historyReady = !requiresRecovery;
    this.approvalReady = !requiresRecovery;
    this.publish({
      attempt: this.snapshot.attempt + 1,
      targetId,
      title,
      requiresRecovery,
      historyReady: !requiresRecovery,
      showLoading: false,
      phase: requiresRecovery ? "loading" : "ready",
    });
    if (requiresRecovery) this.armTimer();
    return this.snapshot.attempt;
  }
  bindTarget(targetId: string, title: string) {
    if (this.snapshot.targetId !== targetId || this.snapshot.title !== title)
      this.publish({ ...this.snapshot, targetId, title });
  }
  report(
    attempt: number,
    source: "history" | "approval",
    phase: ThreadLoadPhase,
    error?: ThreadLoadError,
  ) {
    if (
      attempt !== this.snapshot.attempt ||
      this.snapshot.phase === "failed" ||
      !this.snapshot.requiresRecovery
    )
      return;
    if (phase === "failed") {
      this.clearTimer();
      this.publish({ ...this.snapshot, phase, error: error ?? source });
      return;
    }
    if (source === "history") this.historyReady = phase === "ready";
    else this.approvalReady = phase === "ready";
    const next = this.historyReady && this.approvalReady ? "ready" : "loading";
    if (
      next !== this.snapshot.phase ||
      this.snapshot.historyReady !== this.historyReady
    )
      this.publish({
        ...this.snapshot,
        phase: next,
        historyReady: this.historyReady,
        showLoading: next === "ready" ? false : this.snapshot.showLoading,
      });
    if (next === "ready") this.clearTimer();
    else this.armTimer();
  }
  dispose() {
    this.clearTimer();
    this.listeners.clear();
  }
}
