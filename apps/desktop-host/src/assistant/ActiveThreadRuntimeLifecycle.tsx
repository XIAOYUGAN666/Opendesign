import { useAui, useAuiState } from "@assistant-ui/react";
import { useEffect, useRef } from "react";

export function ActiveThreadRuntimeLifecycle() {
  const aui = useAui();
  const mainThreadId = useAuiState((state) => state.threads.mainThreadId);
  const previousThreadId = useRef<string | undefined>(undefined);

  useEffect(() => {
    const previousId = previousThreadId.current;
    previousThreadId.current = mainThreadId;

    if (previousId === undefined || previousId === mainThreadId) return;

    const threads = aui.threads();
    if (threads.getState().mainThreadId === previousId) return;

    const previousThread = threads.item({ id: previousId });
    const { status } = previousThread.getState();
    if (status !== "regular" && status !== "archived") return;

    previousThread.detach();
  }, [aui, mainThreadId]);

  return null;
}
