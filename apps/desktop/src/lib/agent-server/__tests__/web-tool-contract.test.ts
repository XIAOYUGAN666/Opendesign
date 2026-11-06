import { parseWebReadArtifact } from "@/lib/agent-server/web-tool-contract";

const artifact = {
  kind: "web-read",
  version: 1,
  result: {
    operation: "search",
    query: "LangGraph 文档",
    results: [],
    fetched_at: "2026-11-07T03:00:00Z",
  },
};

it("test_only_new_artifact_is_accepted", () => {
  expect(parseWebReadArtifact(artifact)).toBe(artifact);
  for (const value of [
    { results: [] },
    JSON.stringify(artifact),
    { content: artifact },
    { ...artifact, kind: "old" },
    { ...artifact, version: 2 },
    { result: artifact.result },
    { ...artifact, result: { ...artifact.result, operation: undefined } },
    { ...artifact, result: { ...artifact.result, extra: true } },
  ])
    expect(parseWebReadArtifact(value)).toBeUndefined();
});

it("validates generated field bounds without coercion or mutation", () => {
  for (const result of [
    { ...artifact.result, query: "a".repeat(129) },
    {
      ...artifact.result,
      results: Array(11).fill({
        title: "a",
        url: "https://example.org/",
        snippet: "b",
      }),
    },
    {
      ...artifact.result,
      results: [
        { title: "a", url: "https://example.org/", snippet: "b".repeat(1501) },
      ],
    },
  ])
    expect(parseWebReadArtifact({ ...artifact, result })).toBeUndefined();
  const before = JSON.stringify(artifact);
  parseWebReadArtifact(artifact);
  expect(JSON.stringify(artifact)).toBe(before);
});

it("validates generated fetch evidence and limits", () => {
  const result = {
    operation: "fetch",
    url: "https://docs.langchain.com/",
    title: "文档",
    content: "正文",
    fetched_at: "2026-11-07T03:00:00Z",
    content_sha256: "a".repeat(64),
    total_chars: 2,
    start_char: 0,
    end_char: 2,
    next_start_char: null,
  };
  expect(parseWebReadArtifact({ ...artifact, result })).toBeDefined();
  for (const invalid of [
    { ...result, content: "x".repeat(20001) },
    { ...result, content_sha256: "invalid" },
    { ...result, start_char: -1 },
    { ...result, end_char: "2" },
    { ...result, next_start_char: 1.5 },
  ])
    expect(
      parseWebReadArtifact({ ...artifact, result: invalid }),
    ).toBeUndefined();
});
