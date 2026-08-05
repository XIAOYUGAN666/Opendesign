import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/runStatus/DeepAgentProgressSection.tsx");const useEffect = __vite__cjsImport0_react["useEffect"]; const useRef = __vite__cjsImport0_react["useRef"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport7_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { useAuiState } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { useLangChainState } from "/node_modules/.vite/deps/@assistant-ui_react-langchain.js?v=b3a8897f";
import { CheckIcon, CircleDashedIcon, CircleIcon, LoaderCircleIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { RunStatusSection } from "/src/assistant/runStatus/RunStatusSection.tsx";
import { Skeleton } from "/src/components/ui/skeleton.tsx";
import { cn } from "/src/lib/utils.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/runStatus/DeepAgentProgressSection.tsx";
import __vite__cjsImport7_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$();
export function DeepAgentProgressSection() {
	_s();
	const threadId = useAuiState((state) => state.threads.mainThreadId);
	return /* @__PURE__ */ _jsxDEV(ThreadProgressSection, {}, threadId ?? "new-thread", false, {
		fileName: _jsxFileName,
		lineNumber: 22,
		columnNumber: 10
	}, this);
}
_s(DeepAgentProgressSection, "46iRg1yf4E9IM+QvI+n28OcibhU=", false, function() {
	return [useAuiState];
});
_c = DeepAgentProgressSection;
function ThreadProgressSection() {
	_s2();
	const todos = useLangChainState("todos", []);
	const isRunning = useAuiState((state) => state.thread.isRunning);
	const isLoading = useAuiState((state) => state.thread.isLoading);
	const [open, setOpen] = useState(todos.length > 0);
	const hasSeenTodosRef = useRef(todos.length > 0);
	const manuallyChangedRef = useRef(false);
	useEffect(() => {
		if (todos.length > 0 && !hasSeenTodosRef.current && !manuallyChangedRef.current) {
			setOpen(true);
		}
		if (todos.length > 0) hasSeenTodosRef.current = true;
	}, [todos.length]);
	const completed = todos.filter((todo) => todo.status === "completed").length;
	const firstActiveIndex = todos.findIndex((todo) => todo.status === "in_progress");
	return /* @__PURE__ */ _jsxDEV(RunStatusSection, {
		title: /* @__PURE__ */ _jsxDEV("span", {
			className: "flex min-w-0 items-center gap-2",
			children: [/* @__PURE__ */ _jsxDEV("span", {
				className: "truncate",
				children: "任务进度"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 53,
				columnNumber: 11
			}, this), todos.length > 0 ? /* @__PURE__ */ _jsxDEV("span", {
				"aria-label": `已完成 ${completed} 项，共 ${todos.length} 项`,
				className: "shrink-0 text-xs font-normal text-muted-foreground",
				children: [
					completed,
					"/",
					todos.length
				]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 55,
				columnNumber: 13
			}, this) : null]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 52,
			columnNumber: 9
		}, this),
		open,
		onOpenChange: (nextOpen) => {
			manuallyChangedRef.current = true;
			setOpen(nextOpen);
		},
		children: isLoading ? /* @__PURE__ */ _jsxDEV(ProgressSkeleton, {}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 71,
			columnNumber: 9
		}, this) : todos.length > 0 ? /* @__PURE__ */ _jsxDEV("ol", {
			"aria-label": "任务步骤",
			className: "space-y-2",
			children: todos.map((todo, index) => /* @__PURE__ */ _jsxDEV(TodoRow, {
				todo,
				animated: index === firstActiveIndex
			}, todo.id ?? `${index}:${todo.content}`, false, {
				fileName: _jsxFileName,
				lineNumber: 75,
				columnNumber: 13
			}, this))
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 73,
			columnNumber: 9
		}, this) : isRunning ? /* @__PURE__ */ _jsxDEV("div", {
			role: "status",
			"aria-label": "任务正在执行",
			className: "flex items-center gap-2 text-sm text-muted-foreground",
			children: [/* @__PURE__ */ _jsxDEV(LoaderCircleIcon, { className: "size-4 animate-spin motion-reduce:animate-none" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 88,
				columnNumber: 11
			}, this), /* @__PURE__ */ _jsxDEV("span", { children: "任务正在执行…" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 89,
				columnNumber: 11
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 83,
			columnNumber: 9
		}, this) : /* @__PURE__ */ _jsxDEV(ProgressEmptyState, {}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 92,
			columnNumber: 9
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 50,
		columnNumber: 5
	}, this);
}
_s2(ThreadProgressSection, "VqoGxFXZ6qqnUDO6BCHff+gjJAo=", false, function() {
	return [
		useLangChainState,
		useAuiState,
		useAuiState
	];
});
_c2 = ThreadProgressSection;
function ProgressSkeleton() {
	return /* @__PURE__ */ _jsxDEV("div", {
		role: "status",
		"aria-label": "正在加载任务进度",
		className: "space-y-2",
		children: [
			/* @__PURE__ */ _jsxDEV(Skeleton, { className: "h-4 w-4/5 motion-reduce:animate-none" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 101,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(Skeleton, { className: "h-4 w-3/5 motion-reduce:animate-none" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 102,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(Skeleton, { className: "h-4 w-2/3 motion-reduce:animate-none" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 103,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 100,
		columnNumber: 5
	}, this);
}
_c3 = ProgressSkeleton;
function ProgressEmptyState() {
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "space-y-3 text-sm text-muted-foreground",
		children: [/* @__PURE__ */ _jsxDEV("div", {
			"aria-hidden": "true",
			className: "flex items-center px-1",
			children: [
				/* @__PURE__ */ _jsxDEV("span", { className: "size-6 rounded-full border border-border bg-background" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 112,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV("span", { className: "h-px flex-1 bg-border" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 113,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV("span", { className: "size-6 rounded-full border border-border bg-background" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 114,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV("span", { className: "h-px flex-1 bg-border" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 115,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV("span", { className: "size-6 rounded-full border border-border bg-muted" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 116,
					columnNumber: 9
				}, this)
			]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 111,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("p", { children: "较长任务的执行计划将在这里显示。" }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 118,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 110,
		columnNumber: 5
	}, this);
}
_c4 = ProgressEmptyState;
function TodoRow({ todo, animated }) {
	const knownStatus = todo.status === "pending" || todo.status === "in_progress" || todo.status === "completed" ? todo.status : "unknown";
	const statusLabel = {
		pending: "待处理",
		in_progress: "进行中",
		completed: "已完成",
		unknown: "未知状态"
	}[knownStatus];
	return /* @__PURE__ */ _jsxDEV("li", {
		"data-status": knownStatus,
		"data-animated": animated ? "true" : "false",
		className: "flex min-w-0 items-start gap-2 text-sm",
		children: [
			/* @__PURE__ */ _jsxDEV("span", {
				"aria-hidden": "true",
				className: cn("mt-0.5 shrink-0 text-muted-foreground", knownStatus === "in_progress" && "text-primary"),
				children: /* @__PURE__ */ _jsxDEV(TodoStatusIcon, {
					status: knownStatus,
					animated
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 156,
					columnNumber: 9
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 149,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("span", {
				"data-slot": "todo-content",
				className: cn("min-w-0 flex-1 break-words", knownStatus === "in_progress" && "font-medium", knownStatus === "completed" && "text-muted-foreground line-through decoration-current/60", knownStatus === "unknown" && "text-muted-foreground"),
				children: todo.content
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 158,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("span", {
				className: "sr-only",
				children: statusLabel
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 170,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 144,
		columnNumber: 5
	}, this);
}
_c5 = TodoRow;
function TodoStatusIcon({ status, animated }) {
	if (status === "completed") return /* @__PURE__ */ _jsxDEV(CheckIcon, { className: "size-4" }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 182,
		columnNumber: 38
	}, this);
	if (status === "pending") return /* @__PURE__ */ _jsxDEV(CircleIcon, { className: "size-4" }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 183,
		columnNumber: 36
	}, this);
	if (status === "unknown") return /* @__PURE__ */ _jsxDEV(CircleDashedIcon, { className: "size-4" }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 184,
		columnNumber: 36
	}, this);
	return /* @__PURE__ */ _jsxDEV(LoaderCircleIcon, { className: cn("size-4", animated && "animate-spin motion-reduce:animate-none") }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 186,
		columnNumber: 5
	}, this);
}
_c6 = TodoStatusIcon;
var _c, _c2, _c3, _c4, _c5, _c6;
$RefreshReg$(_c, "DeepAgentProgressSection");
$RefreshReg$(_c2, "ThreadProgressSection");
$RefreshReg$(_c3, "ProgressSkeleton");
$RefreshReg$(_c4, "ProgressEmptyState");
$RefreshReg$(_c5, "TodoRow");
$RefreshReg$(_c6, "TodoStatusIcon");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/runStatus/DeepAgentProgressSection.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/runStatus/DeepAgentProgressSection.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/runStatus/DeepAgentProgressSection.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/runStatus/DeepAgentProgressSection.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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O0NBQ2pFLElBQUksV0FBVyxXQUFXLE9BQU8sd0JBQUMsa0JBQUQsRUFBa0IsV0FBVSxTQUFVOzs7OztDQUN2RSxPQUNFLHdCQUFDLGtCQUFELEVBQ0UsV0FBVyxHQUNULFVBQ0EsWUFBWSx5Q0FDZCxFQUNEOzs7OztBQUVMIiwibmFtZXMiOltdLCJzb3VyY2VzIjpbIkRlZXBBZ2VudFByb2dyZXNzU2VjdGlvbi50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHsgdXNlRWZmZWN0LCB1c2VSZWYsIHVzZVN0YXRlIH0gZnJvbSBcInJlYWN0XCI7XG5pbXBvcnQgeyB1c2VBdWlTdGF0ZSB9IGZyb20gXCJAYXNzaXN0YW50LXVpL3JlYWN0XCI7XG5pbXBvcnQgeyB1c2VMYW5nQ2hhaW5TdGF0ZSB9IGZyb20gXCJAYXNzaXN0YW50LXVpL3JlYWN0LWxhbmdjaGFpblwiO1xuaW1wb3J0IHtcbiAgQ2hlY2tJY29uLFxuICBDaXJjbGVEYXNoZWRJY29uLFxuICBDaXJjbGVJY29uLFxuICBMb2FkZXJDaXJjbGVJY29uLFxufSBmcm9tIFwibHVjaWRlLXJlYWN0XCI7XG5pbXBvcnQgeyBSdW5TdGF0dXNTZWN0aW9uIH0gZnJvbSBcIkAvYXNzaXN0YW50L3J1blN0YXR1cy9SdW5TdGF0dXNTZWN0aW9uXCI7XG5pbXBvcnQgeyBTa2VsZXRvbiB9IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvc2tlbGV0b25cIjtcbmltcG9ydCB7IGNuIH0gZnJvbSBcIkAvbGliL3V0aWxzXCI7XG5cbnR5cGUgRGVlcEFnZW50VG9kbyA9IHtcbiAgaWQ/OiBzdHJpbmc7XG4gIGNvbnRlbnQ6IHN0cmluZztcbiAgc3RhdHVzOiBzdHJpbmc7XG59O1xuXG5leHBvcnQgZnVuY3Rpb24gRGVlcEFnZW50UHJvZ3Jlc3NTZWN0aW9uKCkge1xuICBjb25zdCB0aHJlYWRJZCA9IHVzZUF1aVN0YXRlKChzdGF0ZSkgPT4gc3RhdGUudGhyZWFkcy5tYWluVGhyZWFkSWQpO1xuICByZXR1cm4gPFRocmVhZFByb2dyZXNzU2VjdGlvbiBrZXk9e3RocmVhZElkID8/IFwibmV3LXRocmVhZFwifSAvPjtcbn1cblxuZnVuY3Rpb24gVGhyZWFkUHJvZ3Jlc3NTZWN0aW9uKCkge1xuICBjb25zdCB0b2RvcyA9IHVzZUxhbmdDaGFpblN0YXRlPERlZXBBZ2VudFRvZG9bXT4oXCJ0b2Rvc1wiLCBbXSk7XG4gIGNvbnN0IGlzUnVubmluZyA9IHVzZUF1aVN0YXRlKChzdGF0ZSkgPT4gc3RhdGUudGhyZWFkLmlzUnVubmluZyk7XG4gIGNvbnN0IGlzTG9hZGluZyA9IHVzZUF1aVN0YXRlKChzdGF0ZSkgPT4gc3RhdGUudGhyZWFkLmlzTG9hZGluZyk7XG4gIGNvbnN0IFtvcGVuLCBzZXRPcGVuXSA9IHVzZVN0YXRlKHRvZG9zLmxlbmd0aCA+IDApO1xuICBjb25zdCBoYXNTZWVuVG9kb3NSZWYgPSB1c2VSZWYodG9kb3MubGVuZ3RoID4gMCk7XG4gIGNvbnN0IG1hbnVhbGx5Q2hhbmdlZFJlZiA9IHVzZVJlZihmYWxzZSk7XG5cbiAgdXNlRWZmZWN0KCgpID0+IHtcbiAgICBpZiAoXG4gICAgICB0b2Rvcy5sZW5ndGggPiAwICYmXG4gICAgICAhaGFzU2VlblRvZG9zUmVmLmN1cnJlbnQgJiZcbiAgICAgICFtYW51YWxseUNoYW5nZWRSZWYuY3VycmVudFxuICAgICkge1xuICAgICAgc2V0T3Blbih0cnVlKTtcbiAgICB9XG4gICAgaWYgKHRvZG9zLmxlbmd0aCA+IDApIGhhc1NlZW5Ub2Rvc1JlZi5jdXJyZW50ID0gdHJ1ZTtcbiAgfSwgW3RvZG9zLmxlbmd0aF0pO1xuXG4gIGNvbnN0IGNvbXBsZXRlZCA9IHRvZG9zLmZpbHRlcigodG9kbykgPT4gdG9kby5zdGF0dXMgPT09IFwiY29tcGxldGVkXCIpLmxlbmd0aDtcbiAgY29uc3QgZmlyc3RBY3RpdmVJbmRleCA9IHRvZG9zLmZpbmRJbmRleChcbiAgICAodG9kbykgPT4gdG9kby5zdGF0dXMgPT09IFwiaW5fcHJvZ3Jlc3NcIixcbiAgKTtcblxuICByZXR1cm4gKFxuICAgIDxSdW5TdGF0dXNTZWN0aW9uXG4gICAgICB0aXRsZT17XG4gICAgICAgIDxzcGFuIGNsYXNzTmFtZT1cImZsZXggbWluLXctMCBpdGVtcy1jZW50ZXIgZ2FwLTJcIj5cbiAgICAgICAgICA8c3BhbiBjbGFzc05hbWU9XCJ0cnVuY2F0ZVwiPuS7u+WKoei/m+W6pjwvc3Bhbj5cbiAgICAgICAgICB7dG9kb3MubGVuZ3RoID4gMCA/IChcbiAgICAgICAgICAgIDxzcGFuXG4gICAgICAgICAgICAgIGFyaWEtbGFiZWw9e2Dlt7LlrozmiJAgJHtjb21wbGV0ZWR9IOmhue+8jOWFsSAke3RvZG9zLmxlbmd0aH0g6aG5YH1cbiAgICAgICAgICAgICAgY2xhc3NOYW1lPVwic2hyaW5rLTAgdGV4dC14cyBmb250LW5vcm1hbCB0ZXh0LW11dGVkLWZvcmVncm91bmRcIlxuICAgICAgICAgICAgPlxuICAgICAgICAgICAgICB7Y29tcGxldGVkfS97dG9kb3MubGVuZ3RofVxuICAgICAgICAgICAgPC9zcGFuPlxuICAgICAgICAgICkgOiBudWxsfVxuICAgICAgICA8L3NwYW4+XG4gICAgICB9XG4gICAgICBvcGVuPXtvcGVufVxuICAgICAgb25PcGVuQ2hhbmdlPXsobmV4dE9wZW4pID0+IHtcbiAgICAgICAgbWFudWFsbHlDaGFuZ2VkUmVmLmN1cnJlbnQgPSB0cnVlO1xuICAgICAgICBzZXRPcGVuKG5leHRPcGVuKTtcbiAgICAgIH19XG4gICAgPlxuICAgICAge2lzTG9hZGluZyA/IChcbiAgICAgICAgPFByb2dyZXNzU2tlbGV0b24gLz5cbiAgICAgICkgOiB0b2Rvcy5sZW5ndGggPiAwID8gKFxuICAgICAgICA8b2wgYXJpYS1sYWJlbD1cIuS7u+WKoeatpemqpFwiIGNsYXNzTmFtZT1cInNwYWNlLXktMlwiPlxuICAgICAgICAgIHt0b2Rvcy5tYXAoKHRvZG8sIGluZGV4KSA9PiAoXG4gICAgICAgICAgICA8VG9kb1Jvd1xuICAgICAgICAgICAgICBrZXk9e3RvZG8uaWQgPz8gYCR7aW5kZXh9OiR7dG9kby5jb250ZW50fWB9XG4gICAgICAgICAgICAgIHRvZG89e3RvZG99XG4gICAgICAgICAgICAgIGFuaW1hdGVkPXtpbmRleCA9PT0gZmlyc3RBY3RpdmVJbmRleH1cbiAgICAgICAgICAgIC8+XG4gICAgICAgICAgKSl9XG4gICAgICAgIDwvb2w+XG4gICAgICApIDogaXNSdW5uaW5nID8gKFxuICAgICAgICA8ZGl2XG4gICAgICAgICAgcm9sZT1cInN0YXR1c1wiXG4gICAgICAgICAgYXJpYS1sYWJlbD1cIuS7u+WKoeato+WcqOaJp+ihjFwiXG4gICAgICAgICAgY2xhc3NOYW1lPVwiZmxleCBpdGVtcy1jZW50ZXIgZ2FwLTIgdGV4dC1zbSB0ZXh0LW11dGVkLWZvcmVncm91bmRcIlxuICAgICAgICA+XG4gICAgICAgICAgPExvYWRlckNpcmNsZUljb24gY2xhc3NOYW1lPVwic2l6ZS00IGFuaW1hdGUtc3BpbiBtb3Rpb24tcmVkdWNlOmFuaW1hdGUtbm9uZVwiIC8+XG4gICAgICAgICAgPHNwYW4+5Lu75Yqh5q2j5Zyo5omn6KGM4oCmPC9zcGFuPlxuICAgICAgICA8L2Rpdj5cbiAgICAgICkgOiAoXG4gICAgICAgIDxQcm9ncmVzc0VtcHR5U3RhdGUgLz5cbiAgICAgICl9XG4gICAgPC9SdW5TdGF0dXNTZWN0aW9uPlxuICApO1xufVxuXG5mdW5jdGlvbiBQcm9ncmVzc1NrZWxldG9uKCkge1xuICByZXR1cm4gKFxuICAgIDxkaXYgcm9sZT1cInN0YXR1c1wiIGFyaWEtbGFiZWw9XCLmraPlnKjliqDovb3ku7vliqHov5vluqZcIiBjbGFzc05hbWU9XCJzcGFjZS15LTJcIj5cbiAgICAgIDxTa2VsZXRvbiBjbGFzc05hbWU9XCJoLTQgdy00LzUgbW90aW9uLXJlZHVjZTphbmltYXRlLW5vbmVcIiAvPlxuICAgICAgPFNrZWxldG9uIGNsYXNzTmFtZT1cImgtNCB3LTMvNSBtb3Rpb24tcmVkdWNlOmFuaW1hdGUtbm9uZVwiIC8+XG4gICAgICA8U2tlbGV0b24gY2xhc3NOYW1lPVwiaC00IHctMi8zIG1vdGlvbi1yZWR1Y2U6YW5pbWF0ZS1ub25lXCIgLz5cbiAgICA8L2Rpdj5cbiAgKTtcbn1cblxuZnVuY3Rpb24gUHJvZ3Jlc3NFbXB0eVN0YXRlKCkge1xuICByZXR1cm4gKFxuICAgIDxkaXYgY2xhc3NOYW1lPVwic3BhY2UteS0zIHRleHQtc20gdGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCI+XG4gICAgICA8ZGl2IGFyaWEtaGlkZGVuPVwidHJ1ZVwiIGNsYXNzTmFtZT1cImZsZXggaXRlbXMtY2VudGVyIHB4LTFcIj5cbiAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwic2l6ZS02IHJvdW5kZWQtZnVsbCBib3JkZXIgYm9yZGVyLWJvcmRlciBiZy1iYWNrZ3JvdW5kXCIgLz5cbiAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwiaC1weCBmbGV4LTEgYmctYm9yZGVyXCIgLz5cbiAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwic2l6ZS02IHJvdW5kZWQtZnVsbCBib3JkZXIgYm9yZGVyLWJvcmRlciBiZy1iYWNrZ3JvdW5kXCIgLz5cbiAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwiaC1weCBmbGV4LTEgYmctYm9yZGVyXCIgLz5cbiAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwic2l6ZS02IHJvdW5kZWQtZnVsbCBib3JkZXIgYm9yZGVyLWJvcmRlciBiZy1tdXRlZFwiIC8+XG4gICAgICA8L2Rpdj5cbiAgICAgIDxwPui+g+mVv+S7u+WKoeeahOaJp+ihjOiuoeWIkuWwhuWcqOi/memHjOaYvuekuuOAgjwvcD5cbiAgICA8L2Rpdj5cbiAgKTtcbn1cblxuZnVuY3Rpb24gVG9kb1Jvdyh7XG4gIHRvZG8sXG4gIGFuaW1hdGVkLFxufToge1xuICB0b2RvOiBEZWVwQWdlbnRUb2RvO1xuICBhbmltYXRlZDogYm9vbGVhbjtcbn0pIHtcbiAgY29uc3Qga25vd25TdGF0dXMgPVxuICAgIHRvZG8uc3RhdHVzID09PSBcInBlbmRpbmdcIiB8fFxuICAgIHRvZG8uc3RhdHVzID09PSBcImluX3Byb2dyZXNzXCIgfHxcbiAgICB0b2RvLnN0YXR1cyA9PT0gXCJjb21wbGV0ZWRcIlxuICAgICAgPyB0b2RvLnN0YXR1c1xuICAgICAgOiBcInVua25vd25cIjtcbiAgY29uc3Qgc3RhdHVzTGFiZWwgPSB7XG4gICAgcGVuZGluZzogXCLlvoXlpITnkIZcIixcbiAgICBpbl9wcm9ncmVzczogXCLov5vooYzkuK1cIixcbiAgICBjb21wbGV0ZWQ6IFwi5bey5a6M5oiQXCIsXG4gICAgdW5rbm93bjogXCLmnKrnn6XnirbmgIFcIixcbiAgfVtrbm93blN0YXR1c107XG5cbiAgcmV0dXJuIChcbiAgICA8bGlcbiAgICAgIGRhdGEtc3RhdHVzPXtrbm93blN0YXR1c31cbiAgICAgIGRhdGEtYW5pbWF0ZWQ9e2FuaW1hdGVkID8gXCJ0cnVlXCIgOiBcImZhbHNlXCJ9XG4gICAgICBjbGFzc05hbWU9XCJmbGV4IG1pbi13LTAgaXRlbXMtc3RhcnQgZ2FwLTIgdGV4dC1zbVwiXG4gICAgPlxuICAgICAgPHNwYW5cbiAgICAgICAgYXJpYS1oaWRkZW49XCJ0cnVlXCJcbiAgICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgICBcIm10LTAuNSBzaHJpbmstMCB0ZXh0LW11dGVkLWZvcmVncm91bmRcIixcbiAgICAgICAgICBrbm93blN0YXR1cyA9PT0gXCJpbl9wcm9ncmVzc1wiICYmIFwidGV4dC1wcmltYXJ5XCIsXG4gICAgICAgICl9XG4gICAgICA+XG4gICAgICAgIDxUb2RvU3RhdHVzSWNvbiBzdGF0dXM9e2tub3duU3RhdHVzfSBhbmltYXRlZD17YW5pbWF0ZWR9IC8+XG4gICAgICA8L3NwYW4+XG4gICAgICA8c3BhblxuICAgICAgICBkYXRhLXNsb3Q9XCJ0b2RvLWNvbnRlbnRcIlxuICAgICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICAgIFwibWluLXctMCBmbGV4LTEgYnJlYWstd29yZHNcIixcbiAgICAgICAgICBrbm93blN0YXR1cyA9PT0gXCJpbl9wcm9ncmVzc1wiICYmIFwiZm9udC1tZWRpdW1cIixcbiAgICAgICAgICBrbm93blN0YXR1cyA9PT0gXCJjb21wbGV0ZWRcIiAmJlxuICAgICAgICAgICAgXCJ0ZXh0LW11dGVkLWZvcmVncm91bmQgbGluZS10aHJvdWdoIGRlY29yYXRpb24tY3VycmVudC82MFwiLFxuICAgICAgICAgIGtub3duU3RhdHVzID09PSBcInVua25vd25cIiAmJiBcInRleHQtbXV0ZWQtZm9yZWdyb3VuZFwiLFxuICAgICAgICApfVxuICAgICAgPlxuICAgICAgICB7dG9kby5jb250ZW50fVxuICAgICAgPC9zcGFuPlxuICAgICAgPHNwYW4gY2xhc3NOYW1lPVwic3Itb25seVwiPntzdGF0dXNMYWJlbH08L3NwYW4+XG4gICAgPC9saT5cbiAgKTtcbn1cblxuZnVuY3Rpb24gVG9kb1N0YXR1c0ljb24oe1xuICBzdGF0dXMsXG4gIGFuaW1hdGVkLFxufToge1xuICBzdGF0dXM6IFwicGVuZGluZ1wiIHwgXCJpbl9wcm9ncmVzc1wiIHwgXCJjb21wbGV0ZWRcIiB8IFwidW5rbm93blwiO1xuICBhbmltYXRlZDogYm9vbGVhbjtcbn0pIHtcbiAgaWYgKHN0YXR1cyA9PT0gXCJjb21wbGV0ZWRcIikgcmV0dXJuIDxDaGVja0ljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgLz47XG4gIGlmIChzdGF0dXMgPT09IFwicGVuZGluZ1wiKSByZXR1cm4gPENpcmNsZUljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgLz47XG4gIGlmIChzdGF0dXMgPT09IFwidW5rbm93blwiKSByZXR1cm4gPENpcmNsZURhc2hlZEljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgLz47XG4gIHJldHVybiAoXG4gICAgPExvYWRlckNpcmNsZUljb25cbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwic2l6ZS00XCIsXG4gICAgICAgIGFuaW1hdGVkICYmIFwiYW5pbWF0ZS1zcGluIG1vdGlvbi1yZWR1Y2U6YW5pbWF0ZS1ub25lXCIsXG4gICAgICApfVxuICAgIC8+XG4gICk7XG59XG4iXX0=