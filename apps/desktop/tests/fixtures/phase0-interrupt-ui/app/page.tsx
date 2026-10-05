"use client";

import { AssistantRuntimeProvider, useAui } from "@assistant-ui/react";
import { Client } from "@langchain/langgraph-sdk";
import {
  useLangChainInterruptState,
  useLangChainInterrupts,
  useLangChainRespond,
  useLangChainRespondAll,
  useLangChainState,
  useLangChainSubmit,
  useStreamRuntime,
} from "@assistant-ui/react-langchain";
import { useState } from "react";

const optionIds = ["deny", "once", "thread"] as const;
type OptionId = (typeof optionIds)[number];

function CompatibilityProbe() {
  const aui = useAui();
  const interruptState = useLangChainInterruptState();
  const interrupts = useLangChainInterrupts();
  const interrupt = interrupts[0];
  const respond = useLangChainRespond();
  const respondAll = useLangChainRespondAll();
  const submit = useLangChainSubmit();
  const received = useLangChainState<unknown[]>("received_responses", []);
  const [pending, setPending] = useState(false);

  const run = async (action: () => Promise<unknown> | unknown) => {
    setPending(true);
    try {
      await action();
    } finally {
      setPending(false);
    }
  };

  const start = async (mode: "single" | "parallel") =>
    run(async () => {
      const { externalId } = await aui.threadListItem.initialize();
      if (!externalId) throw new Error("Thread initialization failed");
      await submit(
        {
          messages: [{ role: "user", content: "phase0 " + mode }],
          mode,
        },
        { threadId: externalId, durability: "sync" },
      );
    });

  const answerOne = async (optionId: OptionId) => {
    if (!interrupt?.id) return;
    await run(() =>
      respond({
        interrupt_id: interrupt.id,
        decisions: [{ tool_call_id: "single", option_id: optionId }],
      }),
    );
  };

  const answerAll = async () =>
    run(() =>
      respondAll(
        Object.fromEntries(
          interrupts.flatMap((item, index) =>
            item.id
              ? [
                  [
                    item.id,
                    {
                      interrupt_id: item.id,
                      decisions: [
                        {
                          tool_call_id: (
                            item.value as {
                              actions: { tool_call_id: string }[];
                            }
                          ).actions[0]!.tool_call_id,
                          option_id: index === 0 ? "once" : "thread",
                        },
                      ],
                    },
                  ],
                ]
              : [],
          ),
        ),
      ),
    );

  const hasSingleInterrupt =
    interrupts.length === 1 && interruptState !== undefined && interrupt?.id;

  return (
    <main>
      <button
        disabled={pending || interrupts.length > 0}
        onClick={() => void start("single")}
        type="button"
      >
        开始单项审批
      </button>
      <button
        disabled={pending || interrupts.length > 0}
        onClick={() => void start("parallel")}
        type="button"
      >
        开始并行审批
      </button>
      <output data-testid="pending-count">{interrupts.length}</output>
      <output data-testid="single-interrupt-id">{interrupt?.id ?? ""}</output>
      {hasSingleInterrupt ? (
        <div data-testid="single-option-controls">
          {optionIds.map((optionId) => (
            <button
              disabled={pending}
              key={optionId}
              onClick={() => void answerOne(optionId)}
              type="button"
            >
              {optionId}
            </button>
          ))}
        </div>
      ) : null}
      <button
        disabled={pending || interrupts.length < 2}
        onClick={() => void answerAll()}
        type="button"
      >
        一次提交全部审批
      </button>
      <output data-testid="received-count">{received.length}</output>
      <pre data-testid="received-responses">{JSON.stringify(received)}</pre>
    </main>
  );
}

const apiUrl = process.env.NEXT_PUBLIC_PHASE0_AGENT_SERVER_URL!;
const defaultHeaders = {
  authorization: "Bearer " + process.env.NEXT_PUBLIC_PHASE0_UI_TOKEN!,
};
const client = new Client({ apiUrl, defaultHeaders });

export default function Page() {
  const runtime = useStreamRuntime({
    apiUrl,
    defaultHeaders,
    assistantId: "approval_compatibility",
    create: async () => ({
      externalId: (
        await client.threads.create({
          graphId: "approval_compatibility",
        })
      ).thread_id,
    }),
  });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <CompatibilityProbe />
    </AssistantRuntimeProvider>
  );
}
