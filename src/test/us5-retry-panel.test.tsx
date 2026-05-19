import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ConversationView from "../features/chat/components/ConversationView";
import { RuntimeClient, RunStatusPayload } from "../features/chat/services/runtimeClient";
import { useConversationStore } from "../features/chat/store/conversationStore";

function createMockClient(retrySpy: ReturnType<typeof vi.fn>): RuntimeClient {
  return {
    async createSession() {
      return {
        thread_id: "th-us5-mock",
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
      throw new Error("deleteSession should not be called in this test");
    },
    async createRun() {
      throw new Error("createRun should not be called directly in this test");
    },
    async getRunStatus(): Promise<RunStatusPayload> {
      throw new Error("getRunStatus should not be called directly in this test");
    },
    async listMessages() {
      return {
        thread_id: "th-us5-mock",
        items: [],
      };
    },
    async editMessage() {
      throw new Error("editMessage should not be called in this test");
    },
    async editAndRerun() {
      throw new Error("editAndRerun should not be called in this test");
    },
    async retryRun(threadId, runId, mode) {
      retrySpy(threadId, runId, mode);
      return {
        run_id: runId,
        status: "completed",
        current_step_seq: 3,
        retry_count: 1,
        trace_id: "trace-us5-retry",
        final_answer: "retry success answer",
        citations: [],
      };
    },
    async cancelRun() {
      throw new Error("cancelRun should not be called in this test");
    },
    async submitTurn(): Promise<RunStatusPayload> {
      return {
        run_id: "run-us5-retry",
        status: "failed_retryable",
        current_step_seq: 2,
        retry_count: 0,
        trace_id: "trace-us5",
        final_answer: null,
        citations: [],
      };
    },
  };
}

describe("US5 retry panel", () => {
  beforeEach(() => {
    useConversationStore.getState().reset();
  });

  it("shows retry panel for failed_retryable and retries with same input", async () => {
    const retrySpy = vi.fn();
    const client = createMockClient(retrySpy);

    render(<ConversationView threadId="th-us5" client={client} />);

    fireEvent.change(screen.getByTestId("conversation-input"), { target: { value: "触发可重试失败" } });
    fireEvent.click(screen.getByTestId("conversation-send"));

    await waitFor(() => {
      expect(screen.getByTestId("retry-panel")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByTestId("retry-same-input"));

    await waitFor(() => {
      expect(retrySpy).toHaveBeenCalledWith("th-us5", "run-us5-retry", "same_input");
      expect(screen.getByText(/retry success answer/)).toBeInTheDocument();
    });
  });
});
