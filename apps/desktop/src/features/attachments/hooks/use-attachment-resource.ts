"use client";
import { useEffect, useMemo, useState } from "react";
import { useApiServerRuntime } from "@/lib/backend/lifecycle/api-server-provider";
import {
  AttachmentsClient,
  type AttachmentView,
} from "@/features/attachments/public/attachments-client";

export function useAttachmentResource(id: string) {
  const api = useApiServerRuntime();
  const connection =
    api.state.phase === "ready" ? api.state.connection : undefined;
  const client = useMemo(
    () => (connection ? new AttachmentsClient(connection) : undefined),
    [connection],
  );
  const [result, setResult] = useState<{
    id: string;
    client: typeof client;
    view?: AttachmentView;
    url?: string;
    failed?: boolean;
    download?: () => Promise<string | undefined>;
  }>();
  useEffect(() => {
    if (!client) return;
    const controller = new AbortController();
    let url: string | undefined;
    void (async () => {
      try {
        const view = await client.metadata(id, controller.signal);
        if (controller.signal.aborted) return;
        let inflight: Promise<string | undefined> | undefined;
        const download = (): Promise<string | undefined> => {
          if (controller.signal.aborted) return Promise.resolve(undefined);
          if (url) return Promise.resolve(url);
          if (inflight) return inflight;
          inflight = (async () => {
            try {
              const blob = await client.download(id, controller.signal);
              if (controller.signal.aborted) return;
              url = URL.createObjectURL(blob);
              setResult({ id, client, view, url, download });
              return url;
            } catch {
              if (!controller.signal.aborted)
                setResult({ id, client, view, failed: true, download });
            } finally {
              inflight = undefined;
            }
          })();
          return inflight;
        };
        setResult({ id, client, view, download });
        if (
          ["image/png", "image/jpeg", "image/webp", "image/gif"].includes(
            view.mimeType,
          )
        )
          await download();
      } catch {
        if (!controller.signal.aborted) setResult({ id, client, failed: true });
      }
    })();
    return () => {
      controller.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [client, id]);
  return result?.id === id && result.client === client ? result : undefined;
}
