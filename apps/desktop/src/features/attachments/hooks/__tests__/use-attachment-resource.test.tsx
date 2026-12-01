import { act, renderHook, waitFor } from "@testing-library/react";
import { useAttachmentResource } from "@/features/attachments/hooks/use-attachment-resource";

let mockConnection = {
  apiServerUrl: "http://127.0.0.1:8001",
  publicAccessToken: "first",
};
const mockMetadata = jest.fn(async () => ({
  filename: "a.png",
  mimeType: "image/png",
}));
const mockDownload = jest.fn(async () => new Blob(["fixture"]));
jest.mock("@/lib/backend/lifecycle/api-server-provider", () => ({
  useApiServerRuntime: () => ({
    state: { phase: "ready", connection: mockConnection },
  }),
}));
jest.mock("@/features/attachments/public/attachments-client", () => ({
  AttachmentsClient: jest.fn().mockImplementation(() => ({
    metadata: mockMetadata,
    download: mockDownload,
  })),
}));

test("connection rotation reloads the same durable ID and revokes both Blob lifetimes", async () => {
  const create = jest
    .fn()
    .mockReturnValueOnce("blob:first")
    .mockReturnValueOnce("blob:second");
  const revoke = jest.fn();
  Object.defineProperty(URL, "createObjectURL", {
    configurable: true,
    value: create,
  });
  Object.defineProperty(URL, "revokeObjectURL", {
    configurable: true,
    value: revoke,
  });
  const { result, rerender, unmount } = renderHook(() =>
    useAttachmentResource("durable-id"),
  );
  await waitFor(() => expect(result.current?.url).toBe("blob:first"));
  mockConnection = {
    apiServerUrl: "http://127.0.0.1:9001",
    publicAccessToken: "rotated",
  };
  rerender();
  await waitFor(() => expect(result.current?.url).toBe("blob:second"));
  expect(revoke).toHaveBeenCalledWith("blob:first");
  expect(mockDownload.mock.calls).toHaveLength(2);
  unmount();
  expect(revoke).toHaveBeenCalledWith("blob:second");
});

test("documents fetch metadata only until download is requested", async () => {
  mockDownload.mockClear();
  mockMetadata.mockResolvedValueOnce({
    filename: "report.pdf",
    mimeType: "application/pdf",
  });
  const { result, unmount } = renderHook(() =>
    useAttachmentResource("document-id"),
  );
  await waitFor(() =>
    expect(result.current?.view?.filename).toBe("report.pdf"),
  );
  expect(mockDownload).not.toHaveBeenCalled();
  await act(async () => {
    await result.current?.download?.();
  });
  expect(mockDownload).toHaveBeenCalledTimes(1);
  unmount();
});
