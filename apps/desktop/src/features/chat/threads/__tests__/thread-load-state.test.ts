import { ThreadLoadCoordinator } from "@/features/chat/threads/thread-load-state";

describe("thread loading attempts", () => {
  beforeEach(() => jest.useFakeTimers());
  afterEach(() => jest.useRealTimers());

  it("never shows a loading page for a read that completes inside 150 milliseconds", () => {
    const load = new ThreadLoadCoordinator();
    const attempt = load.begin("a", "A", true);
    jest.advanceTimersByTime(149);
    expect(load.getSnapshot().showLoading).toBe(false);
    load.report(attempt, "history", "ready");
    load.report(attempt, "approval", "ready");
    jest.advanceTimersByTime(500);
    expect(load.getSnapshot()).toMatchObject({
      phase: "ready",
      showLoading: false,
    });
    load.dispose();
  });

  it("shows one loading page only after a slow read crosses the threshold, without extending the deadline", () => {
    const load = new ThreadLoadCoordinator();
    load.begin("a", "A", true);
    jest.advanceTimersByTime(150);
    expect(load.getSnapshot()).toMatchObject({
      phase: "loading",
      showLoading: true,
    });
    jest.advanceTimersByTime(9_850);
    expect(load.getSnapshot()).toMatchObject({
      phase: "failed",
      error: "timeout",
    });
    load.dispose();
  });

  it("reveals a persisted thread only after history and task/approval reads finish", () => {
    const load = new ThreadLoadCoordinator();
    const attempt = load.begin("a", "对话 A", true);
    load.report(attempt, "history", "ready");
    expect(load.getSnapshot().phase).toBe("loading");
    load.report(attempt, "approval", "ready");
    expect(load.getSnapshot()).toMatchObject({ phase: "ready", targetId: "a" });
    load.dispose();
  });

  it("allows a new local thread without inventing a remote loading request", () => {
    const load = new ThreadLoadCoordinator();
    load.begin("local", "新对话", false);
    expect(load.getSnapshot().phase).toBe("ready");
    load.dispose();
  });

  it("discards A and B completions after a rapid switch to C", () => {
    const load = new ThreadLoadCoordinator();
    const a = load.begin("a", "A", true);
    const b = load.begin("b", "B", true);
    const c = load.begin("c", "C", true);
    load.report(a, "history", "failed", "history");
    load.report(b, "approval", "ready");
    expect(load.getSnapshot()).toMatchObject({
      targetId: "c",
      phase: "loading",
    });
    load.report(c, "history", "ready");
    load.report(c, "approval", "ready");
    expect(load.getSnapshot().phase).toBe("ready");
    load.dispose();
  });

  it("fails after ten seconds even when a reader never settles", () => {
    const timeout = jest.fn();
    const load = new ThreadLoadCoordinator(timeout);
    const attempt = load.begin("a", "A", true);
    load.report(attempt, "history", "ready");
    jest.advanceTimersByTime(9_999);
    expect(load.getSnapshot().phase).toBe("loading");
    jest.advanceTimersByTime(1);
    expect(load.getSnapshot()).toMatchObject({
      phase: "failed",
      error: "timeout",
    });
    expect(timeout).toHaveBeenCalledWith("a");
    load.dispose();
  });

  it("keeps a failure until an explicit fresh attempt, ignoring late successes", () => {
    const load = new ThreadLoadCoordinator();
    const first = load.begin("a", "A", true);
    load.report(first, "history", "failed", "history");
    load.report(first, "history", "ready");
    load.report(first, "approval", "ready");
    expect(load.getSnapshot().phase).toBe("failed");
    const retry = load.begin("a", "A", true);
    load.report(retry, "history", "ready");
    load.report(retry, "approval", "ready");
    expect(load.getSnapshot().phase).toBe("ready");
    load.dispose();
  });

  it("does not extend a deadline when loading notifications repeat", () => {
    const load = new ThreadLoadCoordinator();
    const attempt = load.begin("a", "A", true);
    jest.advanceTimersByTime(6_000);
    load.report(attempt, "approval", "loading");
    jest.advanceTimersByTime(4_000);
    expect(load.getSnapshot().phase).toBe("failed");
    load.dispose();
  });
});
