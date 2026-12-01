import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CatalogCard } from "@/features/plugins/components/catalog-card";
import { browserPluginCatalog } from "@/features/plugins/browser-fixture";
const props = {
  entry: {
    kind: "plugin" as const,
    plugin: {
      ...browserPluginCatalog[0],
      installationState: "notInstalled" as const,
    },
  },
  operation: null,
  busy: false,
  onOpen: jest.fn(),
  onInstall: jest.fn(),
  onCancel: jest.fn(),
  onUninstall: jest.fn(),
};
beforeEach(() => jest.clearAllMocks());
it("install_action_does_not_open_the_card", async () => {
  render(<CatalogCard {...props} />);
  await userEvent.click(screen.getByRole("button", { name: "安装" }));
  expect(props.onInstall).toHaveBeenCalledTimes(1);
  expect(props.onOpen).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Dlubal RFEM" }));
  expect(props.onOpen).toHaveBeenCalledTimes(1);
});
it("installed_menu_has_manage_separator_then_uninstall", async () => {
  render(
    <CatalogCard
      {...props}
      entry={{
        kind: "plugin",
        plugin: { ...browserPluginCatalog[0], installationState: "installed" },
      }}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "更多操作" }));
  expect(
    await screen.findByRole("menuitem", { name: "管理" }),
  ).toBeInTheDocument();
  expect(screen.getByRole("separator")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("menuitem", { name: "卸载" }));
  expect(props.onUninstall).toHaveBeenCalledTimes(1);
  expect(props.onOpen).not.toHaveBeenCalled();
});
it("cancellation_is_gated_by_authoritative_operation_state", () => {
  const operation = {
    schemaVersion: 3,
    operationId: crypto.randomUUID(),
    packageId: "dlubal-rfem",
    kind: "install" as const,
    state: "running" as const,
    stage: "publishing" as const,
    revision: 1,
    canCancel: false,
    cancelRequested: false,
    startedAtMs: 1,
    updatedAtMs: 1,
  };
  render(<CatalogCard {...props} operation={operation} />);
  expect(screen.getByRole("button", { name: "正在安装" })).toBeDisabled();
  expect(
    screen.queryByRole("button", { name: "取消安装" }),
  ).not.toBeInTheDocument();
});
it("cancel_request_stays_pending_until_host_confirms_cleanup", async () => {
  const operation = {
    schemaVersion: 3,
    operationId: crypto.randomUUID(),
    packageId: "dlubal-rfem",
    kind: "install" as const,
    state: "running" as const,
    stage: "downloading" as const,
    revision: 1,
    bytesCompleted: 40,
    bytesTotal: 100,
    canCancel: true,
    cancelRequested: false,
    startedAtMs: 1,
    updatedAtMs: 1,
  };
  const { rerender } = render(<CatalogCard {...props} operation={operation} />);
  expect(screen.getByRole("progressbar")).toHaveAttribute(
    "aria-valuenow",
    "30",
  );
  await userEvent.click(screen.getByRole("button", { name: "取消安装" }));
  expect(props.onCancel).toHaveBeenCalledTimes(1);
  rerender(
    <CatalogCard
      {...props}
      operation={{
        ...operation,
        revision: 2,
        canCancel: false,
        cancelRequested: true,
      }}
    />,
  );
  expect(screen.getByRole("button", { name: "正在取消" })).toBeDisabled();
  expect(
    screen.queryByRole("button", { name: "安装" }),
  ).not.toBeInTheDocument();
});
