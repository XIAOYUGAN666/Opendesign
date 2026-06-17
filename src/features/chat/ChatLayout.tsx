import { useCallback, useMemo, useState } from "react";

import { OpenDesignRuntimeProvider } from "./runtime/OpenDesignRuntimeProvider";
import { OpenDesignChat } from "./ui/OpenDesignChat";
import "./chat.css";

const THREAD_STORAGE_KEY = "opendesign.chat.thread_id";

function readStoredThreadId(): string {
  if (typeof window === "undefined") return "thread-local";
  return window.localStorage.getItem(THREAD_STORAGE_KEY) || "thread-local";
}

export function ChatLayout() {
  const [threadId, setThreadId] = useState(readStoredThreadId);
  const handleThreadId = useCallback((nextThreadId: string) => {
    setThreadId(nextThreadId);
    window.localStorage.setItem(THREAD_STORAGE_KEY, nextThreadId);
  }, []);
  const providerKey = useMemo(() => threadId || "new-thread", [threadId]);

  return (
    <OpenDesignRuntimeProvider key={providerKey} threadId={threadId} onThreadId={handleThreadId}>
      <OpenDesignChat threadId={threadId} />
    </OpenDesignRuntimeProvider>
  );
}
