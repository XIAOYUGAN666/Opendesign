import { buildFileChangeView } from "@/components/assistant-ui/elements/tool-ui/file-change-view";
it("counts complete verified snapshots and preserves unavailable evidence", () => {
  const base = { operation: "edit", virtualPath: "/workspace/a", identity: {} };
  const view = buildFileChangeView({
    ...base,
    evidence: "available",
    beforeText: "a\nb\n",
    afterText: "a\nc\n",
  } as never);
  expect(view).toMatchObject({ kind: "diff", additions: 1, deletions: 1 });
  expect(
    buildFileChangeView({
      ...base,
      evidence: "unavailable",
      reason: "capture_failed",
    } as never),
  ).not.toHaveProperty("additions");
});

it("preserves CRLF-only, trailing newline, UTF-8 and repeated replacement differences", () => {
  const base = { operation: "edit", virtualPath: "/workspace/a", identity: {} };
  const view = (beforeText: string, afterText: string) =>
    buildFileChangeView({
      ...base,
      evidence: "available",
      beforeText,
      afterText,
    } as never);
  expect(view("same\r\n", "same\n")).toMatchObject({
    kind: "diff",
    newlineNote: expect.any(String),
  });
  expect(view("末行", "末行\n")).toMatchObject({
    kind: "diff",
    additions: 1,
    deletions: 1,
  });
  expect(view("a\na\n", "b\nb\n")).toMatchObject({
    kind: "diff",
    additions: 2,
    deletions: 2,
  });
  expect(view("", "")).toEqual({ kind: "unchanged" });
  expect(view("a\n", "a\n")).toEqual({ kind: "unchanged" });
});
