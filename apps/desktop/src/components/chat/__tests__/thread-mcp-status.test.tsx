import { act, render, screen } from "@testing-library/react";
import { createPluginSessionClient } from "@/lib/plugins/agent-client";
import { ThreadMcpStatus } from "../thread-mcp-status";

jest.mock("@/lib/plugins/agent-client", () => ({
  createPluginSessionClient: jest.fn(),
}));

test("reads existing MCP state and ignores a response for the previous thread", async () => {
  const connection = {
    agentServerUrl: "http://127.0.0.1:2024",
    assistantId: "agent" as const,
    uiAccessToken: "fixture",
  };
  let completeFirst!: (value: []) => void;
  const mcpStatus = jest
    .fn()
    .mockImplementationOnce(
      () =>
        new Promise<[]>((resolve) => {
          completeFirst = resolve;
        }),
    )
    .mockResolvedValueOnce([
      {
        id: "docs",
        pluginId: "sample@official",
        ready: false,
        reason: "mcpAuthorizationRequired",
      },
    ]);
  const subscribeMcp = jest.fn();
  jest
    .mocked(createPluginSessionClient)
    .mockReturnValue({ mcpStatus, subscribeMcp });
  const view = render(
    <ThreadMcpStatus connection={connection} threadId="old" />,
  );
  const firstSignal = mcpStatus.mock.calls[0][1] as AbortSignal;

  view.rerender(<ThreadMcpStatus connection={connection} threadId="current" />);
  expect(await screen.findByText("需要在插件详情授权")).toBeVisible();
  expect(firstSignal.aborted).toBe(true);
  await act(async () => completeFirst([]));
  expect(screen.getByText("docs")).toBeVisible();
  expect(subscribeMcp).not.toHaveBeenCalled();
});
