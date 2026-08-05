import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/subagents/InlineSubagentCard.tsx");const useEffect = __vite__cjsImport0_react["useEffect"]; const useRef = __vite__cjsImport0_react["useRef"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport3_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "/src/components/ui/collapsible.tsx";
import { automaticOpenForTransition, defaultOpenForStatus, resolveSubagentCardStatus } from "/src/assistant/subagents/subagentCardState.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/subagents/InlineSubagentCard.tsx";
import __vite__cjsImport3_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
export function InlineSubagentCard({ children, subagent, taskStatus, taskInputFallback }) {
	_s();
	const status = resolveSubagentCardStatus(taskStatus, subagent.status);
	const [open, setOpen] = useState(() => defaultOpenForStatus(status));
	const previousStatus = useRef(status);
	useEffect(() => {
		const nextOpen = automaticOpenForTransition(previousStatus.current, status);
		previousStatus.current = status;
		if (nextOpen !== undefined) setOpen(nextOpen);
	}, [status]);
	const duration = subagent.completedAt ? subagent.completedAt.getTime() - subagent.startedAt.getTime() : undefined;
	const error = subagent.error ?? (taskStatus.type === "incomplete" && taskStatus.reason === "error" ? String(taskStatus.error ?? "Subagent failed.") : undefined);
	return /* @__PURE__ */ _jsxDEV(Collapsible, {
		open,
		onOpenChange: setOpen,
		className: "my-2 rounded-lg border bg-muted/20",
		children: [/* @__PURE__ */ _jsxDEV(CollapsibleTrigger, {
			"aria-expanded": open,
			className: "flex w-full items-center justify-between gap-3 p-3 text-left",
			children: [/* @__PURE__ */ _jsxDEV("span", {
				className: "font-medium",
				children: subagent.name
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 22,
				columnNumber: 7
			}, this), /* @__PURE__ */ _jsxDEV("span", {
				className: "text-muted-foreground text-xs",
				children: [status, duration !== undefined ? ` · ${duration}ms` : ""]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 22,
				columnNumber: 59
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 21,
			columnNumber: 5
		}, this), open ? /* @__PURE__ */ _jsxDEV(CollapsibleContent, {
			className: "border-t p-3",
			children: [
				/* @__PURE__ */ _jsxDEV("p", {
					className: "text-muted-foreground mb-3 text-xs whitespace-pre-wrap",
					children: subagent.taskInput ?? taskInputFallback ?? "No task description."
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 25,
					columnNumber: 7
				}, this),
				/* @__PURE__ */ _jsxDEV("dl", {
					className: "text-muted-foreground mb-3 grid gap-1 text-xs",
					children: [/* @__PURE__ */ _jsxDEV("div", { children: [/* @__PURE__ */ _jsxDEV("dt", {
						className: "inline",
						children: "Started: "
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 26,
						columnNumber: 74
					}, this), /* @__PURE__ */ _jsxDEV("dd", {
						className: "inline",
						children: /* @__PURE__ */ _jsxDEV("time", {
							dateTime: subagent.startedAt.toISOString(),
							children: subagent.startedAt.toLocaleString()
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 26,
							columnNumber: 134
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 26,
						columnNumber: 111
					}, this)] }, void 0, true, {
						fileName: _jsxFileName,
						lineNumber: 26,
						columnNumber: 69
					}, this), subagent.completedAt ? /* @__PURE__ */ _jsxDEV("div", { children: [/* @__PURE__ */ _jsxDEV("dt", {
						className: "inline",
						children: "Completed: "
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 26,
						columnNumber: 268
					}, this), /* @__PURE__ */ _jsxDEV("dd", {
						className: "inline",
						children: /* @__PURE__ */ _jsxDEV("time", {
							dateTime: subagent.completedAt.toISOString(),
							children: subagent.completedAt.toLocaleString()
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 26,
							columnNumber: 330
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 26,
						columnNumber: 307
					}, this)] }, void 0, true, {
						fileName: _jsxFileName,
						lineNumber: 26,
						columnNumber: 263
					}, this) : null]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 26,
					columnNumber: 7
				}, this),
				error ? /* @__PURE__ */ _jsxDEV("p", {
					role: "alert",
					children: error
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 27,
					columnNumber: 16
				}, this) : null,
				status === "cancelled" ? /* @__PURE__ */ _jsxDEV("p", {
					role: "status",
					children: "cancelled"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 27,
					columnNumber: 77
				}, this) : null,
				children
			]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 24,
			columnNumber: 13
		}, this) : null]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 20,
		columnNumber: 10
	}, this);
}
_s(InlineSubagentCard, "N+wsiGt+6xNimXGEFbdYOYpTGx8=");
_c = InlineSubagentCard;
var _c;
$RefreshReg$(_c, "InlineSubagentCard");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/subagents/InlineSubagentCard.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/subagents/InlineSubagentCard.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/subagents/InlineSubagentCard.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/subagents/InlineSubagentCard.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxXQUFXLFFBQVEsZ0JBQXdDO0FBR3BFLFNBQVMsYUFBYSxvQkFBb0IsMEJBQTBCO0FBQ3BFLFNBQVMsNEJBQTRCLHNCQUFzQixpQ0FBaUM7Ozs7QUFJNUYsT0FBTyxTQUFTLG1CQUFtQixFQUFFLFVBQVUsVUFBVSxZQUFZLHFCQUE0Qjs7Q0FDL0YsTUFBTSxTQUFTLDBCQUEwQixZQUFZLFNBQVMsTUFBTTtDQUNwRSxNQUFNLENBQUMsTUFBTSxXQUFXLGVBQWUscUJBQXFCLE1BQU0sQ0FBQztDQUNuRSxNQUFNLGlCQUFpQixPQUFPLE1BQU07Q0FDcEMsZ0JBQWdCO0VBQ2QsTUFBTSxXQUFXLDJCQUEyQixlQUFlLFNBQVMsTUFBTTtFQUMxRSxlQUFlLFVBQVU7RUFDekIsSUFBSSxhQUFhLFdBQVcsUUFBUSxRQUFRO0NBQzlDLEdBQUcsQ0FBQyxNQUFNLENBQUM7Q0FDWCxNQUFNLFdBQVcsU0FBUyxjQUFjLFNBQVMsWUFBWSxRQUFRLElBQUksU0FBUyxVQUFVLFFBQVEsSUFBSTtDQUN4RyxNQUFNLFFBQVEsU0FBUyxVQUFVLFdBQVcsU0FBUyxnQkFBZ0IsV0FBVyxXQUFXLFVBQVUsT0FBTyxXQUFXLFNBQVMsa0JBQWtCLElBQUk7Q0FDdEosT0FBTyx3QkFBQyxhQUFEO0VBQW1CO0VBQU0sY0FBYztFQUFTLFdBQVU7WUFBMUQsQ0FDTCx3QkFBQyxvQkFBRDtHQUFvQixpQkFBZTtHQUFNLFdBQVU7YUFBbkQsQ0FDRSx3QkFBQyxRQUFEO0lBQU0sV0FBVTtjQUFlLFNBQVM7R0FBVzs7OzthQUFDLHdCQUFDLFFBQUQ7SUFBTSxXQUFVO2NBQWhCLENBQWlELFFBQVEsYUFBYSxZQUFZLE1BQU0sU0FBUyxNQUFNLEVBQVM7Ozs7O1dBQ2xKOzs7OztZQUNuQixPQUFPLHdCQUFDLG9CQUFEO0dBQW9CLFdBQVU7YUFBOUI7SUFDTix3QkFBQyxLQUFEO0tBQUcsV0FBVTtlQUEwRCxTQUFTLGFBQWEscUJBQXFCO0lBQTBCOzs7OztJQUM1SSx3QkFBQyxNQUFEO0tBQUksV0FBVTtlQUFkLENBQThELHdCQUFDLE9BQUQsYUFBSyx3QkFBQyxNQUFEO01BQUksV0FBVTtnQkFBUztLQUFhOzs7O2VBQUMsd0JBQUMsTUFBRDtNQUFJLFdBQVU7Z0JBQVMsd0JBQUMsUUFBRDtPQUFNLFVBQVUsU0FBUyxVQUFVLFlBQVk7aUJBQUksU0FBUyxVQUFVLGVBQWU7TUFBUTs7Ozs7S0FBSzs7OzthQUFNOzs7O2VBQUUsU0FBUyxjQUFjLHdCQUFDLE9BQUQsYUFBSyx3QkFBQyxNQUFEO01BQUksV0FBVTtnQkFBUztLQUFlOzs7O2VBQUMsd0JBQUMsTUFBRDtNQUFJLFdBQVU7Z0JBQVMsd0JBQUMsUUFBRDtPQUFNLFVBQVUsU0FBUyxZQUFZLFlBQVk7aUJBQUksU0FBUyxZQUFZLGVBQWU7TUFBUTs7Ozs7S0FBSzs7OzthQUFNOzs7O2dCQUFJLElBQVM7Ozs7OztJQUMzYixRQUFRLHdCQUFDLEtBQUQ7S0FBRyxNQUFLO2VBQVM7SUFBUzs7OztlQUFJO0lBQU0sV0FBVyxjQUFjLHdCQUFDLEtBQUQ7S0FBRyxNQUFLO2VBQVM7SUFBWTs7OztlQUFJO0lBQU07R0FDM0Y7Ozs7O2FBQUksSUFDYjs7Ozs7O0FBQ2YiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiSW5saW5lU3ViYWdlbnRDYXJkLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyB1c2VFZmZlY3QsIHVzZVJlZiwgdXNlU3RhdGUsIHR5cGUgUHJvcHNXaXRoQ2hpbGRyZW4gfSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB0eXBlIHsgVG9vbENhbGxNZXNzYWdlUGFydFN0YXR1cyB9IGZyb20gXCJAYXNzaXN0YW50LXVpL3JlYWN0XCI7XG5pbXBvcnQgdHlwZSB7IFN1YmFnZW50RGlzY292ZXJ5U25hcHNob3QgfSBmcm9tIFwiQGFzc2lzdGFudC11aS9yZWFjdC1sYW5nY2hhaW5cIjtcbmltcG9ydCB7IENvbGxhcHNpYmxlLCBDb2xsYXBzaWJsZUNvbnRlbnQsIENvbGxhcHNpYmxlVHJpZ2dlciB9IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvY29sbGFwc2libGVcIjtcbmltcG9ydCB7IGF1dG9tYXRpY09wZW5Gb3JUcmFuc2l0aW9uLCBkZWZhdWx0T3BlbkZvclN0YXR1cywgcmVzb2x2ZVN1YmFnZW50Q2FyZFN0YXR1cyB9IGZyb20gXCIuL3N1YmFnZW50Q2FyZFN0YXRlXCI7XG5cbnR5cGUgUHJvcHMgPSBQcm9wc1dpdGhDaGlsZHJlbjx7IHN1YmFnZW50OiBTdWJhZ2VudERpc2NvdmVyeVNuYXBzaG90OyB0YXNrU3RhdHVzOiBUb29sQ2FsbE1lc3NhZ2VQYXJ0U3RhdHVzOyB0YXNrSW5wdXRGYWxsYmFjaz86IHN0cmluZyB9PjtcblxuZXhwb3J0IGZ1bmN0aW9uIElubGluZVN1YmFnZW50Q2FyZCh7IGNoaWxkcmVuLCBzdWJhZ2VudCwgdGFza1N0YXR1cywgdGFza0lucHV0RmFsbGJhY2sgfTogUHJvcHMpIHtcbiAgY29uc3Qgc3RhdHVzID0gcmVzb2x2ZVN1YmFnZW50Q2FyZFN0YXR1cyh0YXNrU3RhdHVzLCBzdWJhZ2VudC5zdGF0dXMpO1xuICBjb25zdCBbb3Blbiwgc2V0T3Blbl0gPSB1c2VTdGF0ZSgoKSA9PiBkZWZhdWx0T3BlbkZvclN0YXR1cyhzdGF0dXMpKTtcbiAgY29uc3QgcHJldmlvdXNTdGF0dXMgPSB1c2VSZWYoc3RhdHVzKTtcbiAgdXNlRWZmZWN0KCgpID0+IHtcbiAgICBjb25zdCBuZXh0T3BlbiA9IGF1dG9tYXRpY09wZW5Gb3JUcmFuc2l0aW9uKHByZXZpb3VzU3RhdHVzLmN1cnJlbnQsIHN0YXR1cyk7XG4gICAgcHJldmlvdXNTdGF0dXMuY3VycmVudCA9IHN0YXR1cztcbiAgICBpZiAobmV4dE9wZW4gIT09IHVuZGVmaW5lZCkgc2V0T3BlbihuZXh0T3Blbik7XG4gIH0sIFtzdGF0dXNdKTtcbiAgY29uc3QgZHVyYXRpb24gPSBzdWJhZ2VudC5jb21wbGV0ZWRBdCA/IHN1YmFnZW50LmNvbXBsZXRlZEF0LmdldFRpbWUoKSAtIHN1YmFnZW50LnN0YXJ0ZWRBdC5nZXRUaW1lKCkgOiB1bmRlZmluZWQ7XG4gIGNvbnN0IGVycm9yID0gc3ViYWdlbnQuZXJyb3IgPz8gKHRhc2tTdGF0dXMudHlwZSA9PT0gXCJpbmNvbXBsZXRlXCIgJiYgdGFza1N0YXR1cy5yZWFzb24gPT09IFwiZXJyb3JcIiA/IFN0cmluZyh0YXNrU3RhdHVzLmVycm9yID8/IFwiU3ViYWdlbnQgZmFpbGVkLlwiKSA6IHVuZGVmaW5lZCk7XG4gIHJldHVybiA8Q29sbGFwc2libGUgb3Blbj17b3Blbn0gb25PcGVuQ2hhbmdlPXtzZXRPcGVufSBjbGFzc05hbWU9XCJteS0yIHJvdW5kZWQtbGcgYm9yZGVyIGJnLW11dGVkLzIwXCI+XG4gICAgPENvbGxhcHNpYmxlVHJpZ2dlciBhcmlhLWV4cGFuZGVkPXtvcGVufSBjbGFzc05hbWU9XCJmbGV4IHctZnVsbCBpdGVtcy1jZW50ZXIganVzdGlmeS1iZXR3ZWVuIGdhcC0zIHAtMyB0ZXh0LWxlZnRcIj5cbiAgICAgIDxzcGFuIGNsYXNzTmFtZT1cImZvbnQtbWVkaXVtXCI+e3N1YmFnZW50Lm5hbWV9PC9zcGFuPjxzcGFuIGNsYXNzTmFtZT1cInRleHQtbXV0ZWQtZm9yZWdyb3VuZCB0ZXh0LXhzXCI+e3N0YXR1c317ZHVyYXRpb24gIT09IHVuZGVmaW5lZCA/IGAgwrcgJHtkdXJhdGlvbn1tc2AgOiBcIlwifTwvc3Bhbj5cbiAgICA8L0NvbGxhcHNpYmxlVHJpZ2dlcj5cbiAgICB7b3BlbiA/IDxDb2xsYXBzaWJsZUNvbnRlbnQgY2xhc3NOYW1lPVwiYm9yZGVyLXQgcC0zXCI+XG4gICAgICA8cCBjbGFzc05hbWU9XCJ0ZXh0LW11dGVkLWZvcmVncm91bmQgbWItMyB0ZXh0LXhzIHdoaXRlc3BhY2UtcHJlLXdyYXBcIj57c3ViYWdlbnQudGFza0lucHV0ID8/IHRhc2tJbnB1dEZhbGxiYWNrID8/IFwiTm8gdGFzayBkZXNjcmlwdGlvbi5cIn08L3A+XG4gICAgICA8ZGwgY2xhc3NOYW1lPVwidGV4dC1tdXRlZC1mb3JlZ3JvdW5kIG1iLTMgZ3JpZCBnYXAtMSB0ZXh0LXhzXCI+PGRpdj48ZHQgY2xhc3NOYW1lPVwiaW5saW5lXCI+U3RhcnRlZDogPC9kdD48ZGQgY2xhc3NOYW1lPVwiaW5saW5lXCI+PHRpbWUgZGF0ZVRpbWU9e3N1YmFnZW50LnN0YXJ0ZWRBdC50b0lTT1N0cmluZygpfT57c3ViYWdlbnQuc3RhcnRlZEF0LnRvTG9jYWxlU3RyaW5nKCl9PC90aW1lPjwvZGQ+PC9kaXY+e3N1YmFnZW50LmNvbXBsZXRlZEF0ID8gPGRpdj48ZHQgY2xhc3NOYW1lPVwiaW5saW5lXCI+Q29tcGxldGVkOiA8L2R0PjxkZCBjbGFzc05hbWU9XCJpbmxpbmVcIj48dGltZSBkYXRlVGltZT17c3ViYWdlbnQuY29tcGxldGVkQXQudG9JU09TdHJpbmcoKX0+e3N1YmFnZW50LmNvbXBsZXRlZEF0LnRvTG9jYWxlU3RyaW5nKCl9PC90aW1lPjwvZGQ+PC9kaXY+IDogbnVsbH08L2RsPlxuICAgICAge2Vycm9yID8gPHAgcm9sZT1cImFsZXJ0XCI+e2Vycm9yfTwvcD4gOiBudWxsfXtzdGF0dXMgPT09IFwiY2FuY2VsbGVkXCIgPyA8cCByb2xlPVwic3RhdHVzXCI+Y2FuY2VsbGVkPC9wPiA6IG51bGx9e2NoaWxkcmVufVxuICAgIDwvQ29sbGFwc2libGVDb250ZW50PiA6IG51bGx9XG4gIDwvQ29sbGFwc2libGU+O1xufVxuIl19