import { useEffect, useRef, useState } from "react";
import { MessagePrimitive, ReadonlyThreadProvider, ThreadPrimitive, useExternalMessageConverter, type ToolCallMessagePartProps } from "@assistant-ui/react";
import { convertLangChainBaseMessage, type LangChainBaseMessage } from "@assistant-ui/react-langchain";
import { useMessages, useToolCalls, type AnyStream, type SubagentDiscoverySnapshot } from "@langchain/react";
import { Reasoning } from "@/components/assistant-ui/reasoning";
import { StreamdownText } from "@/components/assistant-ui/streamdown-text";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";
import { automaticOpenForTransition, defaultOpenForStatus, resolveToolTraceStatus } from "./subagentCardState";

type Props = { stream: AnyStream; subagent: SubagentDiscoverySnapshot };
function NestedToolCall(props: ToolCallMessagePartProps) {
  const status = resolveToolTraceStatus(props.status); const [open,setOpen]=useState(()=>defaultOpenForStatus(status)); const previous=useRef(status);
  useEffect(()=>{const next=automaticOpenForTransition(previous.current,status);previous.current=status;if(next!==undefined)setOpen(next);},[status]);
  return <ToolFallback.Root open={open} onOpenChange={setOpen}><ToolFallback.Trigger toolName={props.toolName} status={props.status}/>{open?<ToolFallback.Content><ToolFallback.Error status={props.status}/><ToolFallback.Args argsText={props.argsText}/><ToolFallback.Result result={props.result}/></ToolFallback.Content>:null}</ToolFallback.Root>;
}
function NestedUserMessage(){return <MessagePrimitive.Root className="rounded-md bg-muted/40 p-2"><MessagePrimitive.Parts>{({part})=>part.type==="text"?<StreamdownText/>:null}</MessagePrimitive.Parts></MessagePrimitive.Root>}
function NestedAssistantMessage(){return <MessagePrimitive.Root className="py-1"><MessagePrimitive.Parts>{({part})=>{if(part.type==="text")return <StreamdownText/>;if(part.type==="reasoning")return <Reasoning {...part}/>;if(part.type==="tool-call")return part.toolUI??<NestedToolCall {...part}/>;if(part.type==="data")return part.dataRendererUI;return null;}}</MessagePrimitive.Parts></MessagePrimitive.Root>}
export function SubagentTranscript({stream,subagent}:Props){const messages=useMessages(stream,subagent) as LangChainBaseMessage[];const toolCalls=useToolCalls(stream,subagent);const threadMessages=useExternalMessageConverter({callback:convertLangChainBaseMessage,messages,isRunning:subagent.status==="running"});return <section aria-label={`${subagent.name} transcript`} data-tool-call-count={toolCalls.length} className="flex flex-col gap-2"><ReadonlyThreadProvider messages={threadMessages}><ThreadPrimitive.Root><ThreadPrimitive.Viewport><ThreadPrimitive.Messages>{({message})=>message.role==="user"?<NestedUserMessage/>:message.role==="assistant"?<NestedAssistantMessage/>:null}</ThreadPrimitive.Messages></ThreadPrimitive.Viewport></ThreadPrimitive.Root></ReadonlyThreadProvider></section>}
