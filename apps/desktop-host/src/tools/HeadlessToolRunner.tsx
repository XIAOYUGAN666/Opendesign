import { useEffect } from "react";
import {
  isHeadlessToolPayload,
  runHeadlessToolPayload,
  type HeadlessToolPayload,
  type HeadlessToolResult,
} from "./headlessTools";

type HeadlessToolRunnerProps = {
  interrupt?: unknown;
  resume?: (result: HeadlessToolResult) => void | Promise<void>;
};

export function HeadlessToolRunner({
  interrupt,
  resume,
}: HeadlessToolRunnerProps) {
  useEffect(() => {
    if (!resume || !isHeadlessToolPayload(interrupt)) return;
    let cancelled = false;
    void runHeadlessToolPayload(interrupt as HeadlessToolPayload).then((result) => {
      if (!cancelled) void resume(result);
    });
    return () => {
      cancelled = true;
    };
  }, [interrupt, resume]);

  return null;
}
