import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PluginsPage } from "@/components/plugins/plugins/plugins-page";
import { PluginRuntimeProvider } from "@/components/plugins/plugins/plugin-runtime-provider";
import { PluginItem } from "@/components/plugins/plugins/plugin-item";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";

const mockPush = jest.fn();
let mockSearchParams = new URLSearchParams();

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush, replace: jest.fn() }),
  useSearchParams: () => mockSearchParams,
}));

jest.mock("@/components/MyAssistant", () => ({
  useAgentServerRuntime: () => ({
    state: { phase: "failed", error: { category: "serverExited" } },
  }),
}));

jest.mock("@tauri-apps/api/core", () => ({
  isTauri: () => false,
  invoke: jest.fn(),
}));

jest.mock("@tauri-apps/api/event", () => ({
  listen: jest.fn(async () => () => undefined),
}));

describe("PluginsPage", () => {
  const renderPage = () =>
    render(
      <PluginRuntimeProvider>
        <PluginsPage />
      </PluginRuntimeProvider>,
    );

  beforeEach(() => {
    mockPush.mockReset();
    mockSearchParams = new URLSearchParams();
  });

  it("shows a two-column catalog without opening a detail by default", async () => {
    renderPage();
    expect(
      await screen.findByRole("button", { name: /Dlubal RFEM/u }),
    ).toBeVisible();
    expect(screen.getByRole("button", { name: /Rhino/u })).toBeVisible();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("list", { name: "插件目录" })).toHaveClass(
      "md:grid-cols-2",
    );
  });

  it("opens detail only from the item or its visual marker", async () => {
    const user = userEvent.setup();
    renderPage();
    const item = await screen.findByRole("button", { name: /Dlubal RFEM/u });
    expect(item).toHaveTextContent("＋");
    await user.click(item);
    expect(mockPush).toHaveBeenCalledWith("/plugins?package=dlubal-rfem", {
      scroll: false,
    });
    expect(screen.queryByText("正在安装")).not.toBeInTheDocument();
  });

  it("opens a direct URL and safely ignores an unknown package", async () => {
    mockSearchParams = new URLSearchParams("package=rhino");
    const view = renderPage();
    expect(await screen.findByRole("dialog")).toHaveTextContent("Rhino");
    view.unmount();
    mockSearchParams = new URLSearchParams("package=unknown");
    renderPage();
    expect(
      await screen.findByRole("button", { name: /Dlubal RFEM/u }),
    ).toBeVisible();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("preserves unrelated query parameters on close", async () => {
    const user = userEvent.setup();
    mockSearchParams = new URLSearchParams("filter=installed&package=rhino");
    renderPage();
    await user.click(await screen.findByRole("button", { name: "关闭详情" }));
    await waitFor(() =>
      expect(mockPush).toHaveBeenCalledWith("/plugins?filter=installed", {
        scroll: false,
      }),
    );
  });

  it.each([
    ["notInstalled", "＋"],
    ["installed", "✔"],
    ["activationPending", "✔"],
    ["repairRequired", "✔"],
  ] as const)(
    "shows the %s state as %s without a nested action",
    (installationState, marker) => {
      const rhino = browserPluginCatalog[1];
      if (rhino.detail.kind !== "rhino") throw new Error("fixture mismatch");
      render(
        <PluginItem
          plugin={{ ...rhino, detail: { ...rhino.detail, installationState } }}
          onSelect={jest.fn()}
        />,
      );
      const item = screen.getByRole("button", { name: /Rhino/u });
      expect(item).toHaveTextContent(marker);
      expect(item.querySelector("button")).toBeNull();
    },
  );
});
