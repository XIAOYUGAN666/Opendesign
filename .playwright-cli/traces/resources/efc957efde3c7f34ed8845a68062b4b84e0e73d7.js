import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/subagents/SubagentTranscript.tsx");const useEffect = __vite__cjsImport0_react["useEffect"]; const useRef = __vite__cjsImport0_react["useRef"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport3_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { useMessages, useToolCalls } from "/node_modules/.vite/deps/@langchain_react.js?v=ac59a1a8";
import { automaticOpenForTransition, defaultOpenForStatus } from "/src/assistant/subagents/subagentCardState.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/subagents/SubagentTranscript.tsx";
import __vite__cjsImport3_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$();
function messageType(message) {
	return typeof message._getType === "function" ? message._getType() : message.type;
}
function textFromContent(content) {
	if (typeof content === "string") return content;
	if (Array.isArray(content)) {
		return content.map((part) => {
			if (typeof part === "string") return part;
			if (!part || typeof part !== "object") return "";
			const value = part;
			if (typeof value.text === "string") return value.text;
			if (typeof value.reasoning === "string") return value.reasoning;
			return "";
		}).filter(Boolean).join("\n");
	}
	return "";
}
function formatValue(value) {
	if (typeof value === "string") return value;
	if (value === undefined) return "";
	try {
		return JSON.stringify(value, null, 2);
	} catch {
		return String(value);
	}
}
function ToolTrace({ call, result, running }) {
	_s();
	const status = result?.status === "error" ? "error" : result ? "complete" : running ? "running" : "complete";
	const [open, setOpen] = useState(() => defaultOpenForStatus(status));
	const previousStatus = useRef(status);
	useEffect(() => {
		const next = automaticOpenForTransition(previousStatus.current, status);
		previousStatus.current = status;
		if (next !== undefined) setOpen(next);
	}, [status]);
	const toolName = call.name ?? result?.name ?? "tool";
	const resultText = result ? textFromContent(result.content) || formatValue(result.content) : "";
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "rounded-md border bg-background/40",
		children: [/* @__PURE__ */ _jsxDEV("button", {
			type: "button",
			"aria-expanded": open,
			onClick: () => setOpen((value) => !value),
			className: "flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm",
			children: [/* @__PURE__ */ _jsxDEV("span", {
				className: "font-mono",
				children: toolName
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 110,
				columnNumber: 9
			}, this), /* @__PURE__ */ _jsxDEV("span", {
				className: "text-muted-foreground text-xs",
				children: status
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 111,
				columnNumber: 9
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 104,
			columnNumber: 7
		}, this), open ? /* @__PURE__ */ _jsxDEV("div", {
			className: "space-y-2 border-t px-3 py-2 text-xs",
			children: [/* @__PURE__ */ _jsxDEV("div", { children: [/* @__PURE__ */ _jsxDEV("p", {
				className: "text-muted-foreground mb-1",
				children: "Arguments"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 116,
				columnNumber: 13
			}, this), /* @__PURE__ */ _jsxDEV("pre", {
				className: "overflow-x-auto whitespace-pre-wrap break-words rounded bg-muted/50 p-2",
				children: formatValue(call.args)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 117,
				columnNumber: 13
			}, this)] }, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 115,
				columnNumber: 11
			}, this), result ? /* @__PURE__ */ _jsxDEV("div", { children: [/* @__PURE__ */ _jsxDEV("p", {
				className: "text-muted-foreground mb-1",
				children: "Result"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 123,
				columnNumber: 15
			}, this), /* @__PURE__ */ _jsxDEV("pre", {
				className: "overflow-x-auto whitespace-pre-wrap break-words rounded bg-muted/50 p-2",
				children: resultText
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 124,
				columnNumber: 15
			}, this)] }, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 122,
				columnNumber: 13
			}, this) : null]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 114,
			columnNumber: 9
		}, this) : null]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 103,
		columnNumber: 5
	}, this);
}
_s(ToolTrace, "N+wsiGt+6xNimXGEFbdYOYpTGx8=");
_c = ToolTrace;
function TranscriptMessage({ message, resultsByCallId, running }) {
	const type = messageType(message);
	const text = textFromContent(message.content);
	if (type === "human") {
		return text ? /* @__PURE__ */ _jsxDEV("p", {
			className: "rounded-md bg-muted/40 p-2 text-sm whitespace-pre-wrap",
			children: text
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 148,
			columnNumber: 19
		}, this) : null;
	}
	if (type !== "ai") return null;
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "space-y-2 py-1",
		children: [text ? /* @__PURE__ */ _jsxDEV("p", {
			className: "text-sm whitespace-pre-wrap",
			children: text
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 155,
			columnNumber: 15
		}, this) : null, message.tool_calls?.map((call, index) => /* @__PURE__ */ _jsxDEV(ToolTrace, {
			call,
			result: call.id ? resultsByCallId.get(call.id) : undefined,
			running
		}, call.id ?? `${message.id ?? "tool"}-${index}`, false, {
			fileName: _jsxFileName,
			lineNumber: 157,
			columnNumber: 9
		}, this))]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 154,
		columnNumber: 5
	}, this);
}
_c2 = TranscriptMessage;
/**
* `useMessages` is the upstream, namespace-aware Deep Agents selector. We
* intentionally render its LangChain messages directly instead of feeding a
* partially streamed subagent trace into assistant-ui's external-message
* converter: a ToolMessage may temporarily arrive before its matching AI
* tool-call delta, and the converter correctly rejects that incomplete pair.
*/
export function SubagentTranscript({ stream, subagent }) {
	_s2();
	const messages = useMessages(stream, subagent);
	const toolCalls = useToolCalls(stream, subagent);
	const resultsByCallId = new Map(messages.filter((message) => messageType(message) === "tool" && message.tool_call_id).map((message) => [message.tool_call_id, message]));
	return /* @__PURE__ */ _jsxDEV("section", {
		"aria-label": `${subagent.name} transcript`,
		"data-tool-call-count": toolCalls.length,
		className: "flex flex-col gap-2",
		children: messages.map((message, index) => /* @__PURE__ */ _jsxDEV(TranscriptMessage, {
			message,
			resultsByCallId,
			running: subagent.status === "running"
		}, message.id ?? `${messageType(message) ?? "message"}-${index}`, false, {
			fileName: _jsxFileName,
			lineNumber: 191,
			columnNumber: 9
		}, this))
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 185,
		columnNumber: 5
	}, this);
}
_s2(SubagentTranscript, "E0/ImCcQgG7sG6hwDnW8+/BimxY=", false, function() {
	return [useMessages, useToolCalls];
});
_c3 = SubagentTranscript;
var _c, _c2, _c3;
$RefreshReg$(_c, "ToolTrace");
$RefreshReg$(_c2, "TranscriptMessage");
$RefreshReg$(_c3, "SubagentTranscript");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/subagents/SubagentTranscript.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/subagents/SubagentTranscript.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/subagents/SubagentTranscript.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/subagents/SubagentTranscript.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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d0JBQUMsT0FBRDtFQUFLLFdBQVU7WUFBZixDQUNHLE9BQU8sd0JBQUMsS0FBRDtHQUFHLFdBQVU7YUFBK0I7RUFBUTs7OzthQUFJLE1BQy9ELFFBQVEsWUFBWSxLQUFLLE1BQU0sVUFDOUIsd0JBQUMsV0FBRDtHQUVRO0dBQ04sUUFBUSxLQUFLLEtBQUssZ0JBQWdCLElBQUksS0FBSyxFQUFFLElBQUk7R0FDeEM7RUFDVixHQUpNLEtBQUssTUFBTSxHQUFHLFFBQVEsTUFBTSxPQUFPLEdBQUc7Ozs7U0FJNUMsQ0FDRixDQUNFOzs7Ozs7QUFFVDs7Ozs7Ozs7O0FBU0EsT0FBTyxTQUFTLG1CQUFtQixFQUFFLFFBQVEsWUFBbUI7O0NBQzlELE1BQU0sV0FBVyxZQUFZLFFBQVEsUUFBUTtDQUM3QyxNQUFNLFlBQVksYUFBYSxRQUFRLFFBQVE7Q0FDL0MsTUFBTSxrQkFBa0IsSUFBSSxJQUMxQixTQUNHLFFBQVEsWUFBWSxZQUFZLE9BQU8sTUFBTSxVQUFVLFFBQVEsWUFBWSxFQUMzRSxLQUFLLFlBQVksQ0FBQyxRQUFRLGNBQXdCLE9BQU8sQ0FBQyxDQUMvRDtDQUVBLE9BQ0Usd0JBQUMsV0FBRDtFQUNFLGNBQVksR0FBRyxTQUFTLEtBQUs7RUFDN0Isd0JBQXNCLFVBQVU7RUFDaEMsV0FBVTtZQUVULFNBQVMsS0FBSyxTQUFTLFVBQ3RCLHdCQUFDLG1CQUFEO0dBRVc7R0FDUTtHQUNqQixTQUFTLFNBQVMsV0FBVztFQUM5QixHQUpNLFFBQVEsTUFBTSxHQUFHLFlBQVksT0FBTyxLQUFLLFVBQVUsR0FBRzs7OztTQUk1RCxDQUNGO0NBQ007Ozs7O0FBRWIiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiU3ViYWdlbnRUcmFuc2NyaXB0LnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyB1c2VFZmZlY3QsIHVzZVJlZiwgdXNlU3RhdGUgfSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB7XG4gIHVzZU1lc3NhZ2VzLFxuICB1c2VUb29sQ2FsbHMsXG4gIHR5cGUgQW55U3RyZWFtLFxuICB0eXBlIFN1YmFnZW50RGlzY292ZXJ5U25hcHNob3QsXG59IGZyb20gXCJAbGFuZ2NoYWluL3JlYWN0XCI7XG5pbXBvcnQge1xuICBhdXRvbWF0aWNPcGVuRm9yVHJhbnNpdGlvbixcbiAgZGVmYXVsdE9wZW5Gb3JTdGF0dXMsXG4gIHR5cGUgU3ViYWdlbnRDYXJkU3RhdHVzLFxufSBmcm9tIFwiLi9zdWJhZ2VudENhcmRTdGF0ZVwiO1xuXG50eXBlIFByb3BzID0ge1xuICBzdHJlYW06IEFueVN0cmVhbTtcbiAgc3ViYWdlbnQ6IFN1YmFnZW50RGlzY292ZXJ5U25hcHNob3Q7XG59O1xuXG50eXBlIFJhd1Rvb2xDYWxsID0ge1xuICBpZD86IHN0cmluZztcbiAgbmFtZT86IHN0cmluZztcbiAgYXJncz86IHVua25vd247XG59O1xuXG50eXBlIFJhd01lc3NhZ2UgPSB7XG4gIF9nZXRUeXBlPzogKCkgPT4gc3RyaW5nO1xuICB0eXBlPzogc3RyaW5nO1xuICBjb250ZW50PzogdW5rbm93bjtcbiAgaWQ/OiBzdHJpbmc7XG4gIG5hbWU/OiBzdHJpbmc7XG4gIHRvb2xfY2FsbF9pZD86IHN0cmluZztcbiAgdG9vbF9jYWxscz86IFJhd1Rvb2xDYWxsW107XG4gIHN0YXR1cz86IFwic3VjY2Vzc1wiIHwgXCJlcnJvclwiIHwgc3RyaW5nO1xufTtcblxuZnVuY3Rpb24gbWVzc2FnZVR5cGUobWVzc2FnZTogUmF3TWVzc2FnZSkge1xuICByZXR1cm4gdHlwZW9mIG1lc3NhZ2UuX2dldFR5cGUgPT09IFwiZnVuY3Rpb25cIlxuICAgID8gbWVzc2FnZS5fZ2V0VHlwZSgpXG4gICAgOiBtZXNzYWdlLnR5cGU7XG59XG5cbmZ1bmN0aW9uIHRleHRGcm9tQ29udGVudChjb250ZW50OiB1bmtub3duKTogc3RyaW5nIHtcbiAgaWYgKHR5cGVvZiBjb250ZW50ID09PSBcInN0cmluZ1wiKSByZXR1cm4gY29udGVudDtcbiAgaWYgKEFycmF5LmlzQXJyYXkoY29udGVudCkpIHtcbiAgICByZXR1cm4gY29udGVudFxuICAgICAgLm1hcCgocGFydCkgPT4ge1xuICAgICAgICBpZiAodHlwZW9mIHBhcnQgPT09IFwic3RyaW5nXCIpIHJldHVybiBwYXJ0O1xuICAgICAgICBpZiAoIXBhcnQgfHwgdHlwZW9mIHBhcnQgIT09IFwib2JqZWN0XCIpIHJldHVybiBcIlwiO1xuICAgICAgICBjb25zdCB2YWx1ZSA9IHBhcnQgYXMge1xuICAgICAgICAgIHR5cGU/OiBzdHJpbmc7XG4gICAgICAgICAgdGV4dD86IHVua25vd247XG4gICAgICAgICAgcmVhc29uaW5nPzogdW5rbm93bjtcbiAgICAgICAgfTtcbiAgICAgICAgaWYgKHR5cGVvZiB2YWx1ZS50ZXh0ID09PSBcInN0cmluZ1wiKSByZXR1cm4gdmFsdWUudGV4dDtcbiAgICAgICAgaWYgKHR5cGVvZiB2YWx1ZS5yZWFzb25pbmcgPT09IFwic3RyaW5nXCIpIHJldHVybiB2YWx1ZS5yZWFzb25pbmc7XG4gICAgICAgIHJldHVybiBcIlwiO1xuICAgICAgfSlcbiAgICAgIC5maWx0ZXIoQm9vbGVhbilcbiAgICAgIC5qb2luKFwiXFxuXCIpO1xuICB9XG4gIHJldHVybiBcIlwiO1xufVxuXG5mdW5jdGlvbiBmb3JtYXRWYWx1ZSh2YWx1ZTogdW5rbm93bikge1xuICBpZiAodHlwZW9mIHZhbHVlID09PSBcInN0cmluZ1wiKSByZXR1cm4gdmFsdWU7XG4gIGlmICh2YWx1ZSA9PT0gdW5kZWZpbmVkKSByZXR1cm4gXCJcIjtcbiAgdHJ5IHtcbiAgICByZXR1cm4gSlNPTi5zdHJpbmdpZnkodmFsdWUsIG51bGwsIDIpO1xuICB9IGNhdGNoIHtcbiAgICByZXR1cm4gU3RyaW5nKHZhbHVlKTtcbiAgfVxufVxuXG5mdW5jdGlvbiBUb29sVHJhY2Uoe1xuICBjYWxsLFxuICByZXN1bHQsXG4gIHJ1bm5pbmcsXG59OiB7XG4gIGNhbGw6IFJhd1Rvb2xDYWxsO1xuICByZXN1bHQ/OiBSYXdNZXNzYWdlO1xuICBydW5uaW5nOiBib29sZWFuO1xufSkge1xuICBjb25zdCBzdGF0dXM6IFN1YmFnZW50Q2FyZFN0YXR1cyA9IHJlc3VsdD8uc3RhdHVzID09PSBcImVycm9yXCJcbiAgICA/IFwiZXJyb3JcIlxuICAgIDogcmVzdWx0XG4gICAgICA/IFwiY29tcGxldGVcIlxuICAgICAgOiBydW5uaW5nXG4gICAgICAgID8gXCJydW5uaW5nXCJcbiAgICAgICAgOiBcImNvbXBsZXRlXCI7XG4gIGNvbnN0IFtvcGVuLCBzZXRPcGVuXSA9IHVzZVN0YXRlKCgpID0+IGRlZmF1bHRPcGVuRm9yU3RhdHVzKHN0YXR1cykpO1xuICBjb25zdCBwcmV2aW91c1N0YXR1cyA9IHVzZVJlZihzdGF0dXMpO1xuXG4gIHVzZUVmZmVjdCgoKSA9PiB7XG4gICAgY29uc3QgbmV4dCA9IGF1dG9tYXRpY09wZW5Gb3JUcmFuc2l0aW9uKHByZXZpb3VzU3RhdHVzLmN1cnJlbnQsIHN0YXR1cyk7XG4gICAgcHJldmlvdXNTdGF0dXMuY3VycmVudCA9IHN0YXR1cztcbiAgICBpZiAobmV4dCAhPT0gdW5kZWZpbmVkKSBzZXRPcGVuKG5leHQpO1xuICB9LCBbc3RhdHVzXSk7XG5cbiAgY29uc3QgdG9vbE5hbWUgPSBjYWxsLm5hbWUgPz8gcmVzdWx0Py5uYW1lID8/IFwidG9vbFwiO1xuICBjb25zdCByZXN1bHRUZXh0ID0gcmVzdWx0ID8gdGV4dEZyb21Db250ZW50KHJlc3VsdC5jb250ZW50KSB8fCBmb3JtYXRWYWx1ZShyZXN1bHQuY29udGVudCkgOiBcIlwiO1xuXG4gIHJldHVybiAoXG4gICAgPGRpdiBjbGFzc05hbWU9XCJyb3VuZGVkLW1kIGJvcmRlciBiZy1iYWNrZ3JvdW5kLzQwXCI+XG4gICAgICA8YnV0dG9uXG4gICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICBhcmlhLWV4cGFuZGVkPXtvcGVufVxuICAgICAgICBvbkNsaWNrPXsoKSA9PiBzZXRPcGVuKCh2YWx1ZSkgPT4gIXZhbHVlKX1cbiAgICAgICAgY2xhc3NOYW1lPVwiZmxleCB3LWZ1bGwgaXRlbXMtY2VudGVyIGp1c3RpZnktYmV0d2VlbiBnYXAtMyBweC0zIHB5LTIgdGV4dC1sZWZ0IHRleHQtc21cIlxuICAgICAgPlxuICAgICAgICA8c3BhbiBjbGFzc05hbWU9XCJmb250LW1vbm9cIj57dG9vbE5hbWV9PC9zcGFuPlxuICAgICAgICA8c3BhbiBjbGFzc05hbWU9XCJ0ZXh0LW11dGVkLWZvcmVncm91bmQgdGV4dC14c1wiPntzdGF0dXN9PC9zcGFuPlxuICAgICAgPC9idXR0b24+XG4gICAgICB7b3BlbiA/IChcbiAgICAgICAgPGRpdiBjbGFzc05hbWU9XCJzcGFjZS15LTIgYm9yZGVyLXQgcHgtMyBweS0yIHRleHQteHNcIj5cbiAgICAgICAgICA8ZGl2PlxuICAgICAgICAgICAgPHAgY2xhc3NOYW1lPVwidGV4dC1tdXRlZC1mb3JlZ3JvdW5kIG1iLTFcIj5Bcmd1bWVudHM8L3A+XG4gICAgICAgICAgICA8cHJlIGNsYXNzTmFtZT1cIm92ZXJmbG93LXgtYXV0byB3aGl0ZXNwYWNlLXByZS13cmFwIGJyZWFrLXdvcmRzIHJvdW5kZWQgYmctbXV0ZWQvNTAgcC0yXCI+XG4gICAgICAgICAgICAgIHtmb3JtYXRWYWx1ZShjYWxsLmFyZ3MpfVxuICAgICAgICAgICAgPC9wcmU+XG4gICAgICAgICAgPC9kaXY+XG4gICAgICAgICAge3Jlc3VsdCA/IChcbiAgICAgICAgICAgIDxkaXY+XG4gICAgICAgICAgICAgIDxwIGNsYXNzTmFtZT1cInRleHQtbXV0ZWQtZm9yZWdyb3VuZCBtYi0xXCI+UmVzdWx0PC9wPlxuICAgICAgICAgICAgICA8cHJlIGNsYXNzTmFtZT1cIm92ZXJmbG93LXgtYXV0byB3aGl0ZXNwYWNlLXByZS13cmFwIGJyZWFrLXdvcmRzIHJvdW5kZWQgYmctbXV0ZWQvNTAgcC0yXCI+XG4gICAgICAgICAgICAgICAge3Jlc3VsdFRleHR9XG4gICAgICAgICAgICAgIDwvcHJlPlxuICAgICAgICAgICAgPC9kaXY+XG4gICAgICAgICAgKSA6IG51bGx9XG4gICAgICAgIDwvZGl2PlxuICAgICAgKSA6IG51bGx9XG4gICAgPC9kaXY+XG4gICk7XG59XG5cbmZ1bmN0aW9uIFRyYW5zY3JpcHRNZXNzYWdlKHtcbiAgbWVzc2FnZSxcbiAgcmVzdWx0c0J5Q2FsbElkLFxuICBydW5uaW5nLFxufToge1xuICBtZXNzYWdlOiBSYXdNZXNzYWdlO1xuICByZXN1bHRzQnlDYWxsSWQ6IE1hcDxzdHJpbmcsIFJhd01lc3NhZ2U+O1xuICBydW5uaW5nOiBib29sZWFuO1xufSkge1xuICBjb25zdCB0eXBlID0gbWVzc2FnZVR5cGUobWVzc2FnZSk7XG4gIGNvbnN0IHRleHQgPSB0ZXh0RnJvbUNvbnRlbnQobWVzc2FnZS5jb250ZW50KTtcblxuICBpZiAodHlwZSA9PT0gXCJodW1hblwiKSB7XG4gICAgcmV0dXJuIHRleHQgPyA8cCBjbGFzc05hbWU9XCJyb3VuZGVkLW1kIGJnLW11dGVkLzQwIHAtMiB0ZXh0LXNtIHdoaXRlc3BhY2UtcHJlLXdyYXBcIj57dGV4dH08L3A+IDogbnVsbDtcbiAgfVxuXG4gIGlmICh0eXBlICE9PSBcImFpXCIpIHJldHVybiBudWxsO1xuXG4gIHJldHVybiAoXG4gICAgPGRpdiBjbGFzc05hbWU9XCJzcGFjZS15LTIgcHktMVwiPlxuICAgICAge3RleHQgPyA8cCBjbGFzc05hbWU9XCJ0ZXh0LXNtIHdoaXRlc3BhY2UtcHJlLXdyYXBcIj57dGV4dH08L3A+IDogbnVsbH1cbiAgICAgIHttZXNzYWdlLnRvb2xfY2FsbHM/Lm1hcCgoY2FsbCwgaW5kZXgpID0+IChcbiAgICAgICAgPFRvb2xUcmFjZVxuICAgICAgICAgIGtleT17Y2FsbC5pZCA/PyBgJHttZXNzYWdlLmlkID8/IFwidG9vbFwifS0ke2luZGV4fWB9XG4gICAgICAgICAgY2FsbD17Y2FsbH1cbiAgICAgICAgICByZXN1bHQ9e2NhbGwuaWQgPyByZXN1bHRzQnlDYWxsSWQuZ2V0KGNhbGwuaWQpIDogdW5kZWZpbmVkfVxuICAgICAgICAgIHJ1bm5pbmc9e3J1bm5pbmd9XG4gICAgICAgIC8+XG4gICAgICApKX1cbiAgICA8L2Rpdj5cbiAgKTtcbn1cblxuLyoqXG4gKiBgdXNlTWVzc2FnZXNgIGlzIHRoZSB1cHN0cmVhbSwgbmFtZXNwYWNlLWF3YXJlIERlZXAgQWdlbnRzIHNlbGVjdG9yLiBXZVxuICogaW50ZW50aW9uYWxseSByZW5kZXIgaXRzIExhbmdDaGFpbiBtZXNzYWdlcyBkaXJlY3RseSBpbnN0ZWFkIG9mIGZlZWRpbmcgYVxuICogcGFydGlhbGx5IHN0cmVhbWVkIHN1YmFnZW50IHRyYWNlIGludG8gYXNzaXN0YW50LXVpJ3MgZXh0ZXJuYWwtbWVzc2FnZVxuICogY29udmVydGVyOiBhIFRvb2xNZXNzYWdlIG1heSB0ZW1wb3JhcmlseSBhcnJpdmUgYmVmb3JlIGl0cyBtYXRjaGluZyBBSVxuICogdG9vbC1jYWxsIGRlbHRhLCBhbmQgdGhlIGNvbnZlcnRlciBjb3JyZWN0bHkgcmVqZWN0cyB0aGF0IGluY29tcGxldGUgcGFpci5cbiAqL1xuZXhwb3J0IGZ1bmN0aW9uIFN1YmFnZW50VHJhbnNjcmlwdCh7IHN0cmVhbSwgc3ViYWdlbnQgfTogUHJvcHMpIHtcbiAgY29uc3QgbWVzc2FnZXMgPSB1c2VNZXNzYWdlcyhzdHJlYW0sIHN1YmFnZW50KSBhcyBSYXdNZXNzYWdlW107XG4gIGNvbnN0IHRvb2xDYWxscyA9IHVzZVRvb2xDYWxscyhzdHJlYW0sIHN1YmFnZW50KTtcbiAgY29uc3QgcmVzdWx0c0J5Q2FsbElkID0gbmV3IE1hcChcbiAgICBtZXNzYWdlc1xuICAgICAgLmZpbHRlcigobWVzc2FnZSkgPT4gbWVzc2FnZVR5cGUobWVzc2FnZSkgPT09IFwidG9vbFwiICYmIG1lc3NhZ2UudG9vbF9jYWxsX2lkKVxuICAgICAgLm1hcCgobWVzc2FnZSkgPT4gW21lc3NhZ2UudG9vbF9jYWxsX2lkIGFzIHN0cmluZywgbWVzc2FnZV0pLFxuICApO1xuXG4gIHJldHVybiAoXG4gICAgPHNlY3Rpb25cbiAgICAgIGFyaWEtbGFiZWw9e2Ake3N1YmFnZW50Lm5hbWV9IHRyYW5zY3JpcHRgfVxuICAgICAgZGF0YS10b29sLWNhbGwtY291bnQ9e3Rvb2xDYWxscy5sZW5ndGh9XG4gICAgICBjbGFzc05hbWU9XCJmbGV4IGZsZXgtY29sIGdhcC0yXCJcbiAgICA+XG4gICAgICB7bWVzc2FnZXMubWFwKChtZXNzYWdlLCBpbmRleCkgPT4gKFxuICAgICAgICA8VHJhbnNjcmlwdE1lc3NhZ2VcbiAgICAgICAgICBrZXk9e21lc3NhZ2UuaWQgPz8gYCR7bWVzc2FnZVR5cGUobWVzc2FnZSkgPz8gXCJtZXNzYWdlXCJ9LSR7aW5kZXh9YH1cbiAgICAgICAgICBtZXNzYWdlPXttZXNzYWdlfVxuICAgICAgICAgIHJlc3VsdHNCeUNhbGxJZD17cmVzdWx0c0J5Q2FsbElkfVxuICAgICAgICAgIHJ1bm5pbmc9e3N1YmFnZW50LnN0YXR1cyA9PT0gXCJydW5uaW5nXCJ9XG4gICAgICAgIC8+XG4gICAgICApKX1cbiAgICA8L3NlY3Rpb24+XG4gICk7XG59XG4iXX0=