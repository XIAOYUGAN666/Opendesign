import { defineToolkit, type ToolCallMessagePartComponent } from "@assistant-ui/react";
import { useLangChainStream, useLangChainSubagents } from "@assistant-ui/react-langchain";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";
import { InlineSubagentCard } from "./InlineSubagentCard";
import { SubagentTranscript } from "./SubagentTranscript";

type TaskArgs = { description?: string; subagent_type?: string };
export const TaskSubagentToolUI: ToolCallMessagePartComponent<TaskArgs, unknown> = (props) => {
  const subagents = useLangChainSubagents(); const stream = useLangChainStream();
  const subagent = [...subagents.values()].find((candidate) => candidate.id === props.toolCallId);
  if (!subagent || !stream) return <ToolFallback {...props} />;
  return <InlineSubagentCard subagent={subagent} taskStatus={props.status} taskInputFallback={props.args.description}><SubagentTranscript stream={stream} subagent={subagent}/></InlineSubagentCard>;
};
export const subagentToolkit = defineToolkit({ task: { type: "backend", render: TaskSubagentToolUI } });
