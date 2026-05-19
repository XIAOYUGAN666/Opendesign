import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import ConversationView from "../features/chat/components/ConversationView";
import { RuntimeClient, RunStatusPayload } from "../features/chat/services/runtimeClient";
import { useConversationStore } from "../features/chat/store/conversationStore";

function createMockClient(): RuntimeClient {
  const history: string[] = [];

  return {
    async createSession() {
      return {
        thread_id: "th-us2-mock",
        status: "active",
        created_at: new Date().toISOString(),
      };
    },
    async listSessions() {
      return {
        sessions: [],
      };
    },
    async deleteSession() {
      throw new Error('deleteSession should not be called in this test');
    },
    async createRun(threadId: string, message: string) {
      void threadId;
      history.push(message);
      return {
        run_id: `run-${history.length}`,
        status: "queued",
        trace_id: `trace-${history.length}`,
      };
    },
    async getRunStatus(): Promise<RunStatusPayload> {
      throw new Error("getRunStatus should not be called directly in this test");
    },
    async listMessages() {
      return {
        thread_id: 'th-us2-mock',
        items: [],
      };
    },
    async editMessage() {
      throw new Error('editMessage should not be called in this test');
    },
    async editAndRerun() {
      throw new Error('editAndRerun should not be called in this test');
    },
    async retryRun() {
      throw new Error('retryRun should not be called in this test');
    },
    async cancelRun() {
      throw new Error('cancelRun should not be called in this test');
    },
    async submitTurn(threadId: string, message: string): Promise<RunStatusPayload> {
      void threadId;
      history.push(message);
      return {
        run_id: `run-${history.length}`,
        status: "completed",
        current_step_seq: 3,
        retry_count: 0,
        trace_id: `trace-${history.length}`,
        final_answer: `history:${history.join(" > ")}`,
        citations: [],
      };
    },
  };
}

describe("US2 multi-turn context rendering", () => {
  beforeEach(() => {
    useConversationStore.getState().reset();
  });

  it("renders three-turn conversation with continuous context", async () => {
    const client = createMockClient();
    render(<ConversationView threadId="th-us2" client={client} />);

    const input = screen.getByTestId("conversation-input");
    const send = screen.getByTestId("conversation-send");

    fireEvent.change(input, { target: { value: "第一轮问题" } });
    fireEvent.click(send);

    await waitFor(() => {
      expect(screen.getByText(/history:第一轮问题/)).toBeInTheDocument();
    });

    fireEvent.change(input, { target: { value: "第二轮追问" } });
    fireEvent.click(send);

    await waitFor(() => {
      expect(screen.getByText(/history:第一轮问题 > 第二轮追问/)).toBeInTheDocument();
    });

    fireEvent.change(input, { target: { value: "第三轮追问" } });
    fireEvent.click(send);

    await waitFor(() => {
      expect(screen.getByText(/history:第一轮问题 > 第二轮追问 > 第三轮追问/)).toBeInTheDocument();
    });

    const messageItems = screen.getAllByTestId("conversation-message-item");
    expect(messageItems.length).toBe(6);

    const thread = useConversationStore.getState().threads["th-us2"];
    expect(thread.messages.length).toBe(6);
  });
});
