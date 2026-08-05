import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/subagents/TaskSubagentToolUI.tsx");const _jsxDEV = __vite__cjsImport5_react_jsxDevRuntime["jsxDEV"];import { defineToolkit } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { useLangChainStream, useLangChainSubagents } from "/node_modules/.vite/deps/@assistant-ui_react-langchain.js?v=b3a8897f";
import { ToolFallback } from "/src/components/assistant-ui/tool-fallback.tsx";
import { InlineSubagentCard } from "/src/assistant/subagents/InlineSubagentCard.tsx";
import { SubagentTranscript } from "/src/assistant/subagents/SubagentTranscript.tsx";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/subagents/TaskSubagentToolUI.tsx";
import __vite__cjsImport5_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
export const TaskSubagentToolUI = (props) => {
	_s();
	const subagents = useLangChainSubagents();
	const stream = useLangChainStream();
	const subagent = [...subagents.values()].find((candidate) => candidate.id === props.toolCallId);
	if (!subagent || !stream) return /* @__PURE__ */ _jsxDEV(ToolFallback, { ...props }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 11,
		columnNumber: 36
	}, this);
	return /* @__PURE__ */ _jsxDEV(InlineSubagentCard, {
		subagent,
		taskStatus: props.status,
		taskInputFallback: props.args.description,
		children: /* @__PURE__ */ _jsxDEV(SubagentTranscript, {
			stream,
			subagent
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 12,
			columnNumber: 119
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 12,
		columnNumber: 10
	}, this);
};
_s(TaskSubagentToolUI, "xM8LNTFzyoqS1XiLGJpaCUA3N2Y=", false, function() {
	return [useLangChainSubagents, useLangChainStream];
});
_c = TaskSubagentToolUI;
export const subagentToolkit = defineToolkit({ task: {
	type: "backend",
	render: TaskSubagentToolUI
} });
var _c;
$RefreshReg$(_c, "TaskSubagentToolUI");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/subagents/TaskSubagentToolUI.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/subagents/TaskSubagentToolUI.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/subagents/TaskSubagentToolUI.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/subagents/TaskSubagentToolUI.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxxQkFBd0Q7QUFDakUsU0FBUyxvQkFBb0IsNkJBQTZCO0FBQzFELFNBQVMsb0JBQW9CO0FBQzdCLFNBQVMsMEJBQTBCO0FBQ25DLFNBQVMsMEJBQTBCOzs7O0FBR25DLE9BQU8sTUFBTSxzQkFBdUUsVUFBVTs7Q0FDNUYsTUFBTSxZQUFZLHNCQUFzQjtDQUFHLE1BQU0sU0FBUyxtQkFBbUI7Q0FDN0UsTUFBTSxXQUFXLENBQUMsR0FBRyxVQUFVLE9BQU8sQ0FBQyxFQUFFLE1BQU0sY0FBYyxVQUFVLE9BQU8sTUFBTSxVQUFVO0NBQzlGLElBQUksQ0FBQyxZQUFZLENBQUMsUUFBUSxPQUFPLHdCQUFDLGNBQUQsRUFBYyxHQUFJLE1BQVE7Ozs7O0NBQzNELE9BQU8sd0JBQUMsb0JBQUQ7RUFBOEI7RUFBVSxZQUFZLE1BQU07RUFBUSxtQkFBbUIsTUFBTSxLQUFLO1lBQWEsd0JBQUMsb0JBQUQ7R0FBNEI7R0FBa0I7RUFBVTs7Ozs7Q0FBcUI7Ozs7O0FBQ25NOzs7OztBQUNBLE9BQU8sTUFBTSxrQkFBa0IsY0FBYyxFQUFFLE1BQU07Q0FBRSxNQUFNO0NBQVcsUUFBUTtBQUFtQixFQUFFLENBQUMiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiVGFza1N1YmFnZW50VG9vbFVJLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyBkZWZpbmVUb29sa2l0LCB0eXBlIFRvb2xDYWxsTWVzc2FnZVBhcnRDb21wb25lbnQgfSBmcm9tIFwiQGFzc2lzdGFudC11aS9yZWFjdFwiO1xuaW1wb3J0IHsgdXNlTGFuZ0NoYWluU3RyZWFtLCB1c2VMYW5nQ2hhaW5TdWJhZ2VudHMgfSBmcm9tIFwiQGFzc2lzdGFudC11aS9yZWFjdC1sYW5nY2hhaW5cIjtcbmltcG9ydCB7IFRvb2xGYWxsYmFjayB9IGZyb20gXCJAL2NvbXBvbmVudHMvYXNzaXN0YW50LXVpL3Rvb2wtZmFsbGJhY2tcIjtcbmltcG9ydCB7IElubGluZVN1YmFnZW50Q2FyZCB9IGZyb20gXCIuL0lubGluZVN1YmFnZW50Q2FyZFwiO1xuaW1wb3J0IHsgU3ViYWdlbnRUcmFuc2NyaXB0IH0gZnJvbSBcIi4vU3ViYWdlbnRUcmFuc2NyaXB0XCI7XG5cbnR5cGUgVGFza0FyZ3MgPSB7IGRlc2NyaXB0aW9uPzogc3RyaW5nOyBzdWJhZ2VudF90eXBlPzogc3RyaW5nIH07XG5leHBvcnQgY29uc3QgVGFza1N1YmFnZW50VG9vbFVJOiBUb29sQ2FsbE1lc3NhZ2VQYXJ0Q29tcG9uZW50PFRhc2tBcmdzLCB1bmtub3duPiA9IChwcm9wcykgPT4ge1xuICBjb25zdCBzdWJhZ2VudHMgPSB1c2VMYW5nQ2hhaW5TdWJhZ2VudHMoKTsgY29uc3Qgc3RyZWFtID0gdXNlTGFuZ0NoYWluU3RyZWFtKCk7XG4gIGNvbnN0IHN1YmFnZW50ID0gWy4uLnN1YmFnZW50cy52YWx1ZXMoKV0uZmluZCgoY2FuZGlkYXRlKSA9PiBjYW5kaWRhdGUuaWQgPT09IHByb3BzLnRvb2xDYWxsSWQpO1xuICBpZiAoIXN1YmFnZW50IHx8ICFzdHJlYW0pIHJldHVybiA8VG9vbEZhbGxiYWNrIHsuLi5wcm9wc30gLz47XG4gIHJldHVybiA8SW5saW5lU3ViYWdlbnRDYXJkIHN1YmFnZW50PXtzdWJhZ2VudH0gdGFza1N0YXR1cz17cHJvcHMuc3RhdHVzfSB0YXNrSW5wdXRGYWxsYmFjaz17cHJvcHMuYXJncy5kZXNjcmlwdGlvbn0+PFN1YmFnZW50VHJhbnNjcmlwdCBzdHJlYW09e3N0cmVhbX0gc3ViYWdlbnQ9e3N1YmFnZW50fS8+PC9JbmxpbmVTdWJhZ2VudENhcmQ+O1xufTtcbmV4cG9ydCBjb25zdCBzdWJhZ2VudFRvb2xraXQgPSBkZWZpbmVUb29sa2l0KHsgdGFzazogeyB0eXBlOiBcImJhY2tlbmRcIiwgcmVuZGVyOiBUYXNrU3ViYWdlbnRUb29sVUkgfSB9KTtcbiJdfQ==