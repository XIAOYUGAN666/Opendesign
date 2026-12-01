import { render, screen } from "@testing-library/react";

import {
  ApiServerProvider,
  useApiServerRuntime,
} from "@/lib/backend/lifecycle/api-server-provider";

const retry = jest.fn(async () => undefined);
const lifecycle = {
  state: {
    phase: "ready" as const,
    connection: {
      apiServerUrl: "http://127.0.0.1:8124",
      publicAccessToken: "d".repeat(64),
    },
  },
  retry,
};
const mockUseApiServerLifecycle = jest.fn(() => lifecycle);

jest.mock("@/lib/backend/lifecycle/use-api-server-lifecycle", () => ({
  useApiServerLifecycle: () => mockUseApiServerLifecycle(),
}));

function RuntimeConsumer({ label }: { readonly label: string }) {
  const runtime = useApiServerRuntime();
  return <span>{`${label}:${runtime.state.phase}`}</span>;
}

describe("ApiServerProvider", () => {
  beforeEach(() => {
    mockUseApiServerLifecycle.mockClear();
    retry.mockClear();
  });

  test("shares one lifecycle result with workspace and knowledge consumers", () => {
    render(
      <ApiServerProvider>
        <RuntimeConsumer label="workspace" />
        <RuntimeConsumer label="knowledge" />
      </ApiServerProvider>,
    );

    expect(screen.getByText("workspace:ready")).toBeInTheDocument();
    expect(screen.getByText("knowledge:ready")).toBeInTheDocument();
    expect(mockUseApiServerLifecycle).toHaveBeenCalledTimes(1);
  });

  test("fails closed outside the shared provider", () => {
    expect(() => render(<RuntimeConsumer label="orphan" />)).toThrow(
      "useApiServerRuntime must be used within ApiServerProvider",
    );
  });
});
