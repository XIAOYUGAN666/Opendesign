import { Button } from "@/components/ui/button";
import {
  useLangChainInterruptState,
  useLangChainSubmit,
} from "@assistant-ui/react-langchain";
import type { Command } from "@langchain/langgraph-sdk";

function resumeCommand(decision: "approve" | "reject"): Command {
  return { resume: { decisions: [{ type: decision }] } };
}

export function LangChainInterruptPanel() {
  const interrupt = useLangChainInterruptState();
  const submit = useLangChainSubmit();

  if (!interrupt) return null;

  return (
    <section className="border-border bg-background rounded-md border p-3 text-sm">
      <div className="mb-2 font-medium">需要确认</div>
      <pre className="bg-muted max-h-48 overflow-auto rounded p-2 text-xs">
        {JSON.stringify(interrupt.value, null, 2)}
      </pre>
      <div className="mt-3 flex justify-end gap-2">
        <Button
          type="button"
          variant="outline"
          onClick={() =>
            void submit(null, {
              command: resumeCommand("reject"),
            })
          }
        >
          拒绝
        </Button>
        <Button
          type="button"
          onClick={() =>
            void submit(null, {
              command: resumeCommand("approve"),
            })
          }
        >
          继续
        </Button>
      </div>
    </section>
  );
}
