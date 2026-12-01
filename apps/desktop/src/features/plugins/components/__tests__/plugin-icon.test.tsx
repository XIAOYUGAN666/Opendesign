import { render, waitFor } from "@testing-library/react";
import { PluginIcon } from "@/features/plugins/components/plugins/plugin-icon";
import type { PluginViewV3 } from "@/features/plugins/view-types";

let mockTheme = "light";
const mockReadAsset = jest.fn();
const mockRefresh = jest.fn();
const mockRuntime = {
  client: { readAsset: mockReadAsset },
  refresh: mockRefresh,
};
jest.mock("next-themes", () => ({
  useTheme: () => ({ resolvedTheme: mockTheme }),
}));
jest.mock(
  "@/features/plugins/components/plugins/plugin-runtime-provider",
  () => ({
    useOptionalPluginRuntime: () => mockRuntime,
  }),
);

const plugin = (digest: string) =>
  ({
    packageId: "sample",
    presentation: {
      interface: {
        presentationDigest: digest,
        assets: {
          logo: { assetId: "light", sha256: digest },
          logoDark: { assetId: "dark", sha256: digest },
        },
      },
    },
  }) as unknown as PluginViewV3;

beforeEach(() => {
  mockTheme = "light";
  mockReadAsset.mockReset();
  mockRefresh.mockReset();
});

it("uses theme variants and ignores an old response after an update", async () => {
  let finishOld!: (result: { dataUri: string }) => void;
  mockReadAsset.mockImplementation((request) =>
    request.presentationDigest === "v1"
      ? new Promise((resolve) => {
          finishOld = resolve;
        })
      : Promise.resolve({
          dataUri: `data:image/png;base64,${request.assetId}`,
        }),
  );
  const view = render(<PluginIcon plugin={plugin("v1")} />);
  await waitFor(() => expect(mockReadAsset).toHaveBeenCalled());
  view.rerender(<PluginIcon plugin={plugin("v2")} />);
  await waitFor(() =>
    expect(view.container.querySelector("img")).toHaveAttribute(
      "src",
      "data:image/png;base64,light",
    ),
  );
  finishOld({ dataUri: "data:image/png;base64,old" });
  await Promise.resolve();
  expect(view.container.querySelector("img")).not.toHaveAttribute(
    "src",
    "data:image/png;base64,old",
  );
  mockTheme = "dark";
  view.rerender(<PluginIcon plugin={plugin("v2")} />);
  await waitFor(() =>
    expect(view.container.querySelector("img")).toHaveAttribute(
      "src",
      "data:image/png;base64,dark",
    ),
  );
});

it("keeps the fallback for old packages and invalid images", () => {
  const view = render(
    <PluginIcon plugin={{ presentation: {} } as PluginViewV3} />,
  );
  expect(view.container.querySelector("img")).toBeNull();
  expect(mockReadAsset).not.toHaveBeenCalled();
});
