import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { LocalPackagesPageContent } from "@/components/plugins/skills/local-packages-page";
import type { LocalPackagesClient } from "@/lib/plugins/local-packages";
import * as runtimeProvider from "@/components/plugins/plugins/plugin-runtime-provider";

jest.mock("@/components/plugins/plugins/plugin-runtime-provider", () => ({
  ...jest.requireActual("@/components/plugins/plugins/plugin-runtime-provider"),
  useOptionalPluginRuntime: jest.fn(() => null),
}));

const id = "local-9af13617-15fa-4ab8-8e3c-a261372c70cd";
const token = "9af13617-15fa-4ab8-8e3c-a261372c70cd";
const digest = `sha256:${"a".repeat(64)}`;
const skills = [
  {
    skillId: "first",
    name: "First",
    description: "First skill",
    enabled: true,
  },
  {
    skillId: "second",
    name: "Second",
    description: "Second skill",
    enabled: true,
  },
];
const candidate = { token, digest, skills };
async function openUpload() {
  await userEvent.click(screen.getByRole("button", { name: "添加" }));
  await userEvent.click(
    await screen.findByRole("menuitem", { name: "上传技能" }),
  );
}
const pack = {
  packageId: id,
  revision: 1,
  digest,
  enabled: true,
  uninstallPending: false,
  revoked: false,
  source: "local",
  version: null,
  skills,
};

test("trusted import refreshes the owning runtime instead of only standalone state", async () => {
  const client = {
    pick: jest.fn().mockResolvedValue(candidate),
    confirm: jest.fn().mockResolvedValue({ package: pack, synced: true }),
  } as unknown as LocalPackagesClient;
  const refreshSkills = jest.fn().mockResolvedValue(undefined);
  const runtimeHook = jest.mocked(runtimeProvider.useOptionalPluginRuntime);
  runtimeHook.mockReturnValue({
    localClient: client,
    skillPackages: [],
    availableSkills: [],
    skillsPhase: "ready",
    refreshSkills,
    takeSkillUpload: () => false,
    operations: {},
    quickActions: {},
  } as unknown as NonNullable<
    ReturnType<typeof runtimeProvider.useOptionalPluginRuntime>
  >);
  try {
    render(<LocalPackagesPageContent client={client} />);
    await waitFor(() => expect(refreshSkills).toHaveBeenCalledTimes(1));
    await openUpload();
    await userEvent.click(
      await screen.findByRole("button", { name: "确认信任并导入" }),
    );
    await waitFor(() => expect(client.confirm).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(refreshSkills).toHaveBeenCalledTimes(2));
  } finally {
    runtimeHook.mockReturnValue(null);
  }
});

test("completed uninstall refreshes the owning runtime catalog", async () => {
  const client = {
    uninstall: jest.fn().mockResolvedValue({ removed: true }),
  } as unknown as LocalPackagesClient;
  const refreshSkills = jest.fn().mockResolvedValue(undefined);
  const runtimeHook = jest.mocked(runtimeProvider.useOptionalPluginRuntime);
  runtimeHook.mockReturnValue({
    localClient: client,
    skillPackages: [pack],
    availableSkills: [],
    skillsPhase: "ready",
    refreshSkills,
    takeSkillUpload: () => false,
    operations: {},
    quickActions: {},
  } as unknown as NonNullable<
    ReturnType<typeof runtimeProvider.useOptionalPluginRuntime>
  >);
  try {
    render(<LocalPackagesPageContent client={client} />);
    await waitFor(() => expect(refreshSkills).toHaveBeenCalledTimes(1));
    await userEvent.click(screen.getByRole("button", { name: /First/ }));
    await userEvent.click(screen.getByRole("button", { name: "技能包操作" }));
    await userEvent.click(
      await screen.findByRole("menuitem", { name: "卸载" }),
    );
    await waitFor(() => expect(client.uninstall).toHaveBeenCalledWith(id, 1));
    await waitFor(() => expect(refreshSkills).toHaveBeenCalledTimes(2));
  } finally {
    runtimeHook.mockReturnValue(null);
  }
});

test("previews every candidate before one package trust confirmation", async () => {
  const client = {
    list: jest.fn().mockResolvedValue([]),
    listAvailable: jest.fn().mockResolvedValue([]),
    pick: jest.fn().mockResolvedValue(candidate),
    preview: jest.fn().mockResolvedValue("# Preview contents"),
    cancel: jest.fn().mockResolvedValue(undefined),
    confirm: jest.fn().mockResolvedValue({ package: pack, synced: false }),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  await openUpload();
  expect(
    await screen.findByRole("dialog", { name: "确认信任技能包" }),
  ).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /预览 First/ }));
  expect(await screen.findByText("Preview contents")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "确认信任并导入" }));
  await waitFor(() =>
    expect(client.confirm).toHaveBeenCalledWith(token, digest, null),
  );
  expect(await screen.findByText(/尚未同步/)).toBeInTheDocument();
});

test("an unknown confirmation result is read back without submitting the import again", async () => {
  const client = {
    list: jest.fn().mockResolvedValue([]),
    listAvailable: jest.fn().mockResolvedValue([]),
    pick: jest.fn().mockResolvedValue(candidate),
    cancel: jest.fn(),
    confirm: jest.fn().mockRejectedValue({ category: "resultUnknown" }),
    reconcileConfirmation: jest
      .fn()
      .mockResolvedValue({ package: pack, synced: true }),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  await openUpload();
  await userEvent.click(
    await screen.findByRole("button", { name: "确认信任并导入" }),
  );
  await waitFor(() =>
    expect(client.reconcileConfirmation).toHaveBeenCalledWith(token, digest),
  );
  expect(client.confirm).toHaveBeenCalledTimes(1);
  expect(await screen.findByText("技能包已同步。")).toBeInTheDocument();
});

test("one card opens the package and shows its individual skills", async () => {
  const client = {
    list: jest.fn().mockResolvedValue([pack]),
    listAvailable: jest.fn().mockResolvedValue([]),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  await userEvent.click(await screen.findByRole("button", { name: /First/ }));
  expect(screen.getByRole("button", { name: "返回技能" })).toBeInTheDocument();
  expect(
    within(screen.getByRole("region", { name: "概览" })).getAllByRole(
      "listitem",
    )[0],
  ).toHaveTextContent("First skill");
  expect(screen.getByText("Second skill")).toBeInTheDocument();
  expect(screen.getAllByRole("switch")).toHaveLength(3);
});

test("skill preview shows metadata and body without rendering frontmatter", async () => {
  const client = {
    list: jest.fn().mockResolvedValue([pack]),
    listAvailable: jest.fn().mockResolvedValue([]),
    readSkill: jest
      .fn()
      .mockResolvedValue(
        "---\nname: first\ndescription: First skill\n---\n# Instructions\n\nDo work.",
      ),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  await userEvent.click(await screen.findByRole("button", { name: /First/ }));
  await userEvent.click(
    screen.getByRole("button", { name: /First First skill/ }),
  );
  const dialog = await screen.findByRole("dialog", { name: "First" });
  expect(within(dialog).getByText("First skill")).toBeVisible();
  expect(within(dialog).getByText("Do work.")).toBeVisible();
  expect(dialog).not.toHaveTextContent("name: first");
  expect(
    within(dialog).getByRole("switch", { name: "启用 First" }),
  ).toBeVisible();
});

test("skill cards and details use the shared compact presentation without a sync action", async () => {
  const client = {
    list: jest.fn().mockResolvedValue([pack]),
    listAvailable: jest.fn().mockResolvedValue([]),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  const card = await screen.findByRole("button", { name: /First/ });
  expect(card).toBeEnabled();
  expect(
    within(card.closest('[data-slot="item"]') as HTMLElement).getByText(
      "First skill",
    ),
  ).toHaveClass("line-clamp-2");
  await userEvent.click(card);
  expect(screen.queryByText(/同步状态未确认/)).not.toBeInTheDocument();
  expect(
    screen.queryByRole("region", { name: "信息" }),
  ).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "技能包操作" }));
  expect(
    screen.queryByRole("menuitem", { name: "同步" }),
  ).not.toBeInTheDocument();
});

test("uninstall submits directly and keeps an unconfirmed result visible", async () => {
  if (!window.PointerEvent)
    Object.defineProperty(window, "PointerEvent", {
      configurable: true,
      value: MouseEvent,
    });
  const pending = {
    ...pack,
    revision: 2,
    enabled: false,
    uninstallPending: true,
  };
  const client = {
    list: jest.fn().mockResolvedValue([pack]),
    listAvailable: jest.fn().mockResolvedValue([]),
    uninstall: jest
      .fn()
      .mockResolvedValue({ removed: false, package: pending }),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  await userEvent.click(await screen.findByRole("button", { name: /First/ }));
  await userEvent.click(screen.getByRole("button", { name: "技能包操作" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "卸载" }));
  expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
  await waitFor(() => expect(client.uninstall).toHaveBeenCalledWith(id, 1));
  expect(await screen.findByText(/等待同步后完成卸载/)).toBeInTheDocument();
});

test("a revoked package remains visible but cannot be enabled", async () => {
  const client = {
    list: jest.fn().mockResolvedValue([
      {
        ...pack,
        source: "official",
        packageId: "official-pack",
        version: "1.0.0",
        revoked: true,
      },
    ]),
    listAvailable: jest.fn().mockResolvedValue([]),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  await userEvent.click(await screen.findByRole("button", { name: /First/ }));
  expect(screen.getByRole("alert")).toHaveTextContent("已撤销");
  expect(screen.getByRole("switch", { name: "启用技能包" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
  expect(screen.getByRole("button", { name: "技能包操作" })).toBeEnabled();
});

test("a late preview from a cancelled candidate cannot replace the next candidate preview", async () => {
  let resolveOld!: (value: string) => void;
  const client = {
    list: jest.fn().mockResolvedValue([]),
    listAvailable: jest.fn().mockResolvedValue([]),
    pick: jest.fn().mockResolvedValue(candidate),
    cancel: jest.fn().mockResolvedValue(undefined),
    preview: jest
      .fn()
      .mockImplementationOnce(
        () =>
          new Promise<string>((resolve) => {
            resolveOld = resolve;
          }),
      )
      .mockResolvedValueOnce("# Current preview"),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  await openUpload();
  await userEvent.click(
    await screen.findByRole("button", { name: /预览 First/ }),
  );
  await userEvent.click(screen.getByRole("button", { name: "取消" }));
  await openUpload();
  await userEvent.click(
    await screen.findByRole("button", { name: /预览 Second/ }),
  );
  expect(await screen.findByText("Current preview")).toBeInTheDocument();
  resolveOld("# Stale preview");
  await waitFor(() =>
    expect(screen.queryByText("Stale preview")).not.toBeInTheDocument(),
  );
});

test("official skill package opens as a package and can be installed", async () => {
  const official = {
    packageId: "official-pack",
    name: "Official",
    description: "Official bundle",
    version: "1.0.0",
    digest,
    installed: false,
    installable: true,
    skills,
  };
  const client = {
    list: jest.fn().mockResolvedValue([]),
    listAvailable: jest.fn().mockResolvedValue([official]),
    previewAvailable: jest.fn().mockResolvedValue("# Official preview"),
    installOfficial: jest.fn().mockResolvedValue({
      schemaVersion: 3,
      operationId: token,
      packageId: official.packageId,
      kind: "install",
      state: "queued",
      stage: "queued",
      revision: 1,
      bytesCompleted: null,
      bytesTotal: null,
      cancelRequested: false,
      canCancel: true,
      startedAtMs: 1,
      updatedAtMs: 1,
      error: null,
    }),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  await userEvent.click(
    await screen.findByRole("button", { name: /Official/ }),
  );
  expect(screen.getByText("Second skill")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "安装" }));
  await waitFor(() =>
    expect(client.installOfficial).toHaveBeenCalledWith("official-pack"),
  );
  expect(await screen.findByText("正在安装…")).toBeInTheDocument();
  expect(screen.queryByText(/更改已同步/)).not.toBeInTheDocument();
});

test("reimporting unchanged content keeps the existing trust and settings", async () => {
  if (!window.PointerEvent)
    Object.defineProperty(window, "PointerEvent", {
      configurable: true,
      value: MouseEvent,
    });
  const client = {
    list: jest.fn().mockResolvedValue([pack]),
    listAvailable: jest.fn().mockResolvedValue([]),
    pick: jest.fn().mockResolvedValue(candidate),
    cancel: jest.fn().mockResolvedValue(undefined),
    confirm: jest.fn(),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  await userEvent.click(await screen.findByRole("button", { name: /First/ }));
  await userEvent.click(screen.getByRole("button", { name: "技能包操作" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "更新" }));
  await waitFor(() => expect(client.cancel).toHaveBeenCalledWith(token));
  expect(
    screen.queryByRole("dialog", { name: "确认信任技能包" }),
  ).not.toBeInTheDocument();
  expect(client.confirm).not.toHaveBeenCalled();
});

test("changed reimport requires trust and cancellation keeps the installed package", async () => {
  if (!window.PointerEvent)
    Object.defineProperty(window, "PointerEvent", {
      configurable: true,
      value: MouseEvent,
    });
  const changed = { ...candidate, digest: `sha256:${"b".repeat(64)}` };
  const client = {
    list: jest.fn().mockResolvedValue([pack]),
    listAvailable: jest.fn().mockResolvedValue([]),
    pick: jest.fn().mockResolvedValue(changed),
    cancel: jest.fn().mockResolvedValue(undefined),
    confirm: jest.fn(),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  await userEvent.click(await screen.findByRole("button", { name: /First/ }));
  await userEvent.click(screen.getByRole("button", { name: "技能包操作" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "更新" }));
  expect(
    await screen.findByRole("dialog", { name: "确认信任技能包" }),
  ).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "取消" }));
  await waitFor(() => expect(client.cancel).toHaveBeenCalledWith(token));
  expect(client.confirm).not.toHaveBeenCalled();
  expect(screen.getAllByRole("switch")).toHaveLength(3);
});

test("filters packages by installation state and searches their names", async () => {
  const official = {
    packageId: "official-pack",
    name: "Official",
    description: "Other bundle",
    version: "1.0.0",
    digest,
    installed: false,
    installable: true,
    skills,
  };
  const client = {
    list: jest.fn().mockResolvedValue([pack]),
    listAvailable: jest.fn().mockResolvedValue([official]),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  expect(
    await screen.findByRole("button", { name: /Official/ }),
  ).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "已安装" }));
  expect(
    screen.queryByRole("button", { name: /Official/ }),
  ).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "发现" }));
  await userEvent.type(
    screen.getByRole("searchbox", { name: "搜索技能" }),
    "Official",
  );
  expect(
    screen.queryByRole("button", { name: /First/ }),
  ).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Official/ })).toBeInTheDocument();
});

it("skill_detail_has_only_enabled_status_and_update_uninstall_menu", async () => {
  const client = {
    list: jest.fn().mockResolvedValue([pack]),
    listAvailable: jest.fn().mockResolvedValue([]),
  } as unknown as LocalPackagesClient;
  render(<LocalPackagesPageContent client={client} />);
  await userEvent.click(await screen.findByRole("button", { name: "First" }));
  expect(screen.queryByText("启用技能包")).not.toBeInTheDocument();
  expect(screen.getByText("已启用")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "技能包操作" }));
  await screen.findByRole("menuitem", { name: "更新" });
  expect(
    screen.getAllByRole("menuitem").map((item) => item.textContent),
  ).toEqual(["更新", "卸载"]);
  expect(
    within(screen.getByRole("menu")).getByRole("separator"),
  ).toBeInTheDocument();
});
