import { execFileSync } from "node:child_process";
import { parseRunActivityRecord } from "@/lib/agent-server/run-activity-contract";

const identity = {
  schemaVersion: 1,
  threadId: "00000000-0000-0000-0000-000000000001",
  logicalRunId: "00000000-0000-0000-0000-000000000002",
  transportRunId: "00000000-0000-0000-0000-000000000003",
};
const run = {
  ...identity,
  recordKind: "run",
  startedAt: "2026-10-11T00:00:00Z",
};

describe("authoritative root activity wire", () => {
  it("keeps an unconfirmed run unconfirmed even after transport ends", () => {
    expect(parseRunActivityRecord(run)).toEqual(run);
    expect(parseRunActivityRecord(run)).not.toHaveProperty("terminal");
  });
  it("accepts real source identities without carrying content", () => {
    expect(
      parseRunActivityRecord({ ...run, userMessageId: "submitted-user" }),
    ).toHaveProperty("userMessageId", "submitted-user");
    expect(
      parseRunActivityRecord({
        ...identity,
        recordKind: "source",
        sourceMessageId: "real-AI",
        classification: "commentary",
      }),
    ).toBeDefined();
    expect(
      parseRunActivityRecord({
        ...identity,
        recordKind: "source",
        sourceMessageId: "real-AI",
        classification: "attention",
      }),
    ).toBeDefined();
  });
  it.each([
    { ...run, schemaVersion: 2 },
    { ...run, threadId: "wrong" },
    { ...run, transportRunId: "" },
    { ...run, content: "copied transcript" },
    { ...run, userMessageId: "" },
    { ...run, userMessageId: 123 },
    { ...run, userMessageId: "x".repeat(513) },
    { ...run, startedAt: "2026-10-11" },
    { ...run, terminal: "complete" },
    { ...run, terminalAt: "2026-10-11T01:00:00Z" },
    { ...run, terminal: "complete", terminalAt: "2026-10-10T01:00:00Z" },
    {
      ...identity,
      recordKind: "source",
      sourceMessageId: "AI",
      classification: "guess",
    },
  ])("rejects unsupported or inconsistent facts %p", (value) =>
    expect(parseRunActivityRecord(value)).toBeUndefined(),
  );
});

it("public converter attaches canonical data only to its real AI identity", () => {
  const payload = {
    ...identity,
    recordKind: "source",
    sourceMessageId: "actual-AI",
    classification: "answer",
  };
  // Native Node executes the actual published ESM entry without a runtime mock.
  const output = execFileSync(
    process.execPath,
    [
      "--input-type=module",
      "-e",
      `
    import {readFileSync} from "node:fs";
    import {convertLangChainBaseMessage} from "@assistant-ui/react-langchain";
    const payload = JSON.parse(readFileSync(0, "utf8"));
    const event = {type: "ui", id: "source-ui", name: "run_activity", props: payload, metadata: {message_id: "actual-AI"}};
    const metadata = {uiMessagesByParent: new Map([["actual-AI", [event]]])};
    const convert = id => convertLangChainBaseMessage({_getType: () => "ai", id, content: "final"}, metadata);
    console.log(JSON.stringify([convert("actual-AI"), convert("actual-AI"), convert("other-AI")]));
  `,
    ],
    { input: JSON.stringify(payload), encoding: "utf8" },
  );
  const [live, hydrated, other] = JSON.parse(output);
  expect(live.content).toContainEqual({
    type: "data",
    name: "run_activity",
    data: payload,
  });
  expect(hydrated).toEqual(live);
  expect(other.content).not.toContainEqual({
    type: "data",
    name: "run_activity",
    data: payload,
  });
});

it("accepts actual child call identity but rejects invalid scope IDs", () => {
  expect(
    parseRunActivityRecord({ ...run, taskToolCallId: "actual-task" }),
  ).toHaveProperty("taskToolCallId", "actual-task");
  for (const taskToolCallId of ["", 123, "x".repeat(513)])
    expect(parseRunActivityRecord({ ...run, taskToolCallId })).toBeUndefined();
});

it("keeps source classification when optional tool descriptors are invalid", () => {
  const source = {
    ...identity,
    recordKind: "source",
    sourceMessageId: "ai",
    classification: "commentary",
  };
  expect(
    parseRunActivityRecord({
      ...source,
      toolDisplays: [{ endpoint: "private" }],
    }),
  ).toEqual({ ...source, toolDisplays: [] });
  expect(parseRunActivityRecord({ ...source, toolDisplays: [] })).toEqual({
    ...source,
    toolDisplays: [],
  });
  const descriptor = {
    toolCallId: "call",
    adapterToolName: "alias",
    packageId: "docs",
    sourceIdentity: "official",
    nativeToolName: "search",
    title: "🧰".repeat(300),
  };
  expect(
    parseRunActivityRecord({ ...source, toolDisplays: [descriptor] }),
  ).toEqual({ ...source, toolDisplays: [descriptor] });
});
