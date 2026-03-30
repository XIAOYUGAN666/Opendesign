import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import AuditPage from "../features/admin/pages/AuditPage";

const { queryMock } = vi.hoisted(() => ({
  queryMock: vi.fn(),
}));

vi.mock("../features/admin/services/auditClient", () => ({
  auditClient: {
    query: queryMock,
  },
}));

describe("US9 audit page", () => {
  it("loads and filters audit logs", async () => {
    queryMock.mockResolvedValue({
      items: [
        {
          audit_id: "audit_1",
          actor_id: "admin-us9",
          actor_role: "admin",
          action: "model_config.create",
          target_type: "model_config",
          target_id: "mc_1",
          result: "success",
          trace_id: null,
          run_id: null,
          thread_id: null,
          details: { provider: "openai" },
          created_at: "2026-03-30T00:00:00Z",
        },
      ],
      filters: {},
    });

    render(<AuditPage />);

    await waitFor(() => {
      expect(screen.getByTestId("audit-list")).toBeInTheDocument();
      expect(screen.getByText(/model_config.create/)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByTestId("audit-filter-thread"), { target: { value: "th_us9" } });
    fireEvent.click(screen.getByTestId("audit-search"));

    await waitFor(() => {
      expect(queryMock).toHaveBeenLastCalledWith(
        expect.objectContaining({
          thread_id: "th_us9",
          limit: 100,
        }),
      );
    });
  });
});
