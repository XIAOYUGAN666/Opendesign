import { expect, test } from "@playwright/test";
import { Client } from "@langchain/langgraph-sdk";

const optionIds = ["deny", "once", "thread"] as const;
type OptionId = (typeof optionIds)[number];

type InputRequestedEvent = {
  method: "input.requested";
  params: {
    namespace: string[];
    data: {
      interrupt_id: string;
      payload: {
        actions: { tool_call_id: string; allowed_options: unknown }[];
      };
    };
  };
};

function requiredEnvironment(name: string): string {
  const value = process.env[name];
  if (!value)
    throw new Error(`${name} must be set by the compatibility runner`);
  return value;
}

function isInputRequestedEvent(event: unknown): event is InputRequestedEvent {
  if (typeof event !== "object" || event === null) return false;
  const candidate = event as {
    method?: unknown;
    params?: { namespace?: unknown; data?: unknown };
  };
  if (candidate.method !== "input.requested") return false;
  if (!Array.isArray(candidate.params?.namespace)) return false;
  const data = candidate.params?.data;
  return (
    typeof data === "object" &&
    data !== null &&
    typeof (data as { interrupt_id?: unknown }).interrupt_id === "string"
  );
}

function receivedOptionIds(values: unknown): string[] {
  if (typeof values !== "object" || values === null) return [];
  const received = (values as { received_responses?: unknown })
    .received_responses;
  if (!Array.isArray(received)) return [];
  return received
    .map((entry) => {
      if (typeof entry !== "object" || entry === null) return undefined;
      const response = (entry as { response?: unknown }).response;
      return typeof response === "object" && response !== null
        ? (response as { decisions?: { option_id?: unknown }[] }).decisions?.[0]
            ?.option_id
        : undefined;
    })
    .filter((optionId): optionId is string => typeof optionId === "string")
    .sort();
}

function pendingInterruptCount(state: unknown): number {
  if (typeof state !== "object" || state === null) return 0;
  const tasks = (state as { tasks?: unknown }).tasks;
  if (!Array.isArray(tasks)) return 0;
  return tasks.reduce((count, task) => {
    if (typeof task !== "object" || task === null) return count;
    const interrupts = (task as { interrupts?: unknown }).interrupts;
    return count + (Array.isArray(interrupts) ? interrupts.length : 0);
  }, 0);
}

const client = new Client({
  apiUrl: requiredEnvironment("NEXT_PUBLIC_PHASE0_AGENT_SERVER_URL"),
  defaultHeaders: {
    authorization:
      "Bearer " + requiredEnvironment("NEXT_PUBLIC_PHASE0_UI_TOKEN"),
  },
});

async function withInterruptRun<T>(
  mode: "single" | "parallel",
  expectedInterrupts: number,
  action: (context: {
    thread: ReturnType<typeof client.threads.stream>;
    interrupts: InputRequestedEvent[];
  }) => Promise<T>,
): Promise<T> {
  const thread = client.threads.stream({
    assistantId: "approval_compatibility",
  });
  const interrupts = new Map<string, InputRequestedEvent>();
  const unsubscribe = thread.onEvent((event) => {
    if (isInputRequestedEvent(event)) {
      interrupts.set(event.params.data.interrupt_id, event);
    }
  });

  try {
    await thread.run.start({
      input: {
        messages: [{ role: "user", content: `phase0 raw ${mode}` }],
        mode,
      },
      config: {
        configurable: {
          thread_id: thread.threadId,
        },
      },
    });
    await expect
      .poll(() => interrupts.size, { timeout: 5_000 })
      .toBe(expectedInterrupts);

    const requested = [...interrupts.values()];
    for (const interrupt of requested) {
      expect(interrupt.params.namespace).toEqual([]);
      expect(interrupt.params.data.interrupt_id).not.toBe("");
      expect(interrupt.params.data.payload.actions[0].allowed_options).toEqual(
        optionIds,
      );
    }
    await expect
      .poll(
        async () => {
          const state = await client.threads.getState(thread.threadId);
          return pendingInterruptCount(state);
        },
        { timeout: 5_000 },
      )
      .toBe(expectedInterrupts);

    return await action({ thread, interrupts: requested });
  } finally {
    unsubscribe();
    await thread.close();
    await client.threads.delete(thread.threadId).catch(() => undefined);
  }
}

test("raw v2 protocol receives and resumes every single interrupt option", async () => {
  for (const optionId of optionIds) {
    await withInterruptRun("single", 1, async ({ thread, interrupts }) => {
      const [interrupt] = interrupts;
      await thread.input.respond({
        namespace: interrupt.params.namespace,
        interrupt_id: interrupt.params.data.interrupt_id,
        response: {
          interrupt_id: interrupt.params.data.interrupt_id,
          decisions: [
            {
              tool_call_id:
                interrupt.params.data.payload.actions[0].tool_call_id,
              option_id: optionId,
            },
          ],
        },
      });

      await expect
        .poll(
          async () => {
            const state = await client.threads.getState(thread.threadId);
            return receivedOptionIds(state.values);
          },
          { timeout: 5_000 },
        )
        .toEqual([optionId]);
    });
  }
});

test("raw v2 protocol receives and resumes parallel interrupts in one command", async () => {
  await withInterruptRun("parallel", 2, async ({ thread, interrupts }) => {
    const responses: OptionId[] = ["once", "thread"];
    await thread.input.respond({
      responses: interrupts.map((interrupt, index) => ({
        namespace: interrupt.params.namespace,
        interrupt_id: interrupt.params.data.interrupt_id,
        response: {
          interrupt_id: interrupt.params.data.interrupt_id,
          decisions: [
            {
              tool_call_id:
                interrupt.params.data.payload.actions[0].tool_call_id,
              option_id: responses[index],
            },
          ],
        },
      })),
    });

    await expect
      .poll(
        async () => {
          const state = await client.threads.getState(thread.threadId);
          return receivedOptionIds(state.values);
        },
        { timeout: 5_000 },
      )
      .toEqual(responses.slice().sort());
  });
});
