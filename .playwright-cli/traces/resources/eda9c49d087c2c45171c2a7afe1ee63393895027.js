import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/assistant-ui/tool-fallback.tsx");const memo = __vite__cjsImport0_react["memo"]; const useCallback = __vite__cjsImport0_react["useCallback"]; const useRef = __vite__cjsImport0_react["useRef"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport8_react_jsxDevRuntime["jsxDEV"];"use client";
import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { AlertCircleIcon, CheckIcon, ChevronDownIcon, LoaderIcon, XCircleIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { useScrollLock, useToolCallElapsed } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { useLangChainState } from "/node_modules/.vite/deps/@assistant-ui_react-langchain.js?v=b3a8897f";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "/src/components/ui/collapsible.tsx";
import { cn } from "/src/lib/utils.ts";
import { ReadonlyToolArguments } from "/src/assistant/approval/ReadonlyToolArguments.tsx";
import { projectApprovalToolStatus } from "/src/assistant/approval/approvalToolStatus.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/tool-fallback.tsx";
import __vite__cjsImport8_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$(), _s3 = $RefreshSig$();
const ANIMATION_DURATION = 200;
function ToolFallbackRoot({ className, open: controlledOpen, onOpenChange: controlledOnOpenChange, defaultOpen = false, children, ...props }) {
	_s();
	const collapsibleRef = useRef(null);
	const [uncontrolledOpen, setUncontrolledOpen] = useState(defaultOpen);
	const lockScroll = useScrollLock(collapsibleRef, ANIMATION_DURATION);
	const isControlled = controlledOpen !== undefined;
	const isOpen = isControlled ? controlledOpen : uncontrolledOpen;
	const handleOpenChange = useCallback((open) => {
		lockScroll();
		if (!isControlled) setUncontrolledOpen(open);
		controlledOnOpenChange?.(open);
	}, [
		controlledOnOpenChange,
		isControlled,
		lockScroll
	]);
	return /* @__PURE__ */ _jsxDEV(Collapsible, {
		ref: collapsibleRef,
		"data-slot": "tool-fallback-root",
		open: isOpen,
		onOpenChange: handleOpenChange,
		className: cn("aui-tool-fallback-root group/tool-fallback-root w-full", className),
		style: { "--animation-duration": `${ANIMATION_DURATION}ms` },
		...props,
		children
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 66,
		columnNumber: 5
	}, this);
}
_s(ToolFallbackRoot, "nuBsvYAa7VEVRzjDMHpT+gjZARA=", false, function() {
	return [useScrollLock];
});
_c = ToolFallbackRoot;
const statusIconMap = {
	running: LoaderIcon,
	complete: CheckIcon,
	incomplete: XCircleIcon,
	"requires-action": AlertCircleIcon
};
const formatToolDuration = (ms) => {
	if (ms < 1e3) return "<1s";
	const seconds = ms / 1e3;
	if (seconds < 10) return `${(Math.floor(seconds * 10) / 10).toFixed(1)}s`;
	if (seconds < 60) return `${Math.floor(seconds)}s`;
	return `${Math.floor(seconds / 60)}m ${Math.floor(seconds % 60)}s`;
};
function ToolFallbackDuration({ className, ...props }) {
	_s2();
	const elapsedMs = useToolCallElapsed();
	if (elapsedMs === undefined) return null;
	return /* @__PURE__ */ _jsxDEV("span", {
		"data-slot": "tool-fallback-duration",
		className: cn("aui-tool-fallback-duration text-muted-foreground text-xs tabular-nums", className),
		...props,
		children: formatToolDuration(elapsedMs)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 101,
		columnNumber: 5
	}, this);
}
_s2(ToolFallbackDuration, "xugEK1xYcHOnwN3Sl6W+h4SsI9Y=", false, function() {
	return [useToolCallElapsed];
});
_c2 = ToolFallbackDuration;
function ToolFallbackTrigger({ toolName, approvalSummary, status, className, ...props }) {
	const statusType = status?.type ?? "complete";
	const isRunning = statusType === "running";
	const isCancelled = status?.type === "incomplete" && status.reason === "cancelled";
	const Icon = statusIconMap[statusType];
	const label = isCancelled ? "Cancelled tool" : "Used tool";
	return /* @__PURE__ */ _jsxDEV(CollapsibleTrigger, {
		"data-slot": "tool-fallback-trigger",
		className: cn("aui-tool-fallback-trigger group/trigger text-muted-foreground hover:text-foreground flex w-fit items-center gap-2 py-1 text-sm transition-colors", className),
		...props,
		children: [
			/* @__PURE__ */ _jsxDEV(Icon, {
				"data-slot": "tool-fallback-trigger-icon",
				className: cn("aui-tool-fallback-trigger-icon size-4 shrink-0", isCancelled && "text-muted-foreground", isRunning && "animate-spin")
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 134,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("span", {
				"data-slot": "tool-fallback-trigger-label",
				className: cn("aui-tool-fallback-trigger-label-wrapper relative inline-block text-start leading-none", isCancelled && "text-muted-foreground line-through"),
				children: [/* @__PURE__ */ _jsxDEV("span", { children: [
					label,
					": ",
					/* @__PURE__ */ _jsxDEV("b", { children: toolName }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 142,
						columnNumber: 24
					}, this)
				] }, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 142,
					columnNumber: 9
				}, this), isRunning ? /* @__PURE__ */ _jsxDEV("span", {
					"aria-hidden": true,
					"data-slot": "tool-fallback-trigger-shimmer",
					className: "aui-tool-fallback-trigger-shimmer shimmer pointer-events-none absolute inset-0 motion-reduce:animate-none",
					children: [
						label,
						": ",
						/* @__PURE__ */ _jsxDEV("b", { children: toolName }, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 145,
							columnNumber: 22
						}, this)
					]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 144,
					columnNumber: 11
				}, this) : null]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 138,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(ToolFallbackDuration, {}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 149,
				columnNumber: 7
			}, this),
			approvalSummary ? /* @__PURE__ */ _jsxDEV("span", {
				"data-slot": "tool-fallback-approval-summary",
				className: "text-muted-foreground text-xs",
				children: approvalSummary
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 151,
				columnNumber: 9
			}, this) : null,
			/* @__PURE__ */ _jsxDEV(ChevronDownIcon, {
				"data-slot": "tool-fallback-trigger-chevron",
				className: cn("aui-tool-fallback-trigger-chevron size-4 shrink-0", "transition-transform duration-(--animation-duration) ease-out", "group-data-[state=closed]/trigger:-rotate-90", "group-data-[state=open]/trigger:rotate-0")
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 158,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 129,
		columnNumber: 5
	}, this);
}
_c3 = ToolFallbackTrigger;
function ToolFallbackContent({ className, children, ...props }) {
	return /* @__PURE__ */ _jsxDEV(CollapsibleContent, {
		"data-slot": "tool-fallback-content",
		className: cn("aui-tool-fallback-content relative overflow-hidden text-sm outline-none", "group/collapsible-content ease-out", "data-[state=closed]:animate-collapsible-up", "data-[state=open]:animate-collapsible-down", "data-[state=closed]:fill-mode-forwards", "data-[state=closed]:pointer-events-none", "data-[state=open]:duration-(--animation-duration)", "data-[state=closed]:duration-(--animation-duration)", className),
		...props,
		children: /* @__PURE__ */ _jsxDEV("div", {
			className: "flex flex-col gap-2 ps-6 pt-1 pb-2",
			children
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 173,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 168,
		columnNumber: 5
	}, this);
}
_c4 = ToolFallbackContent;
function ToolFallbackArgs({ argsText, className, ...props }) {
	if (!argsText) return null;
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "tool-fallback-args",
		className: cn("aui-tool-fallback-args", className),
		...props,
		children: /* @__PURE__ */ _jsxDEV("pre", {
			className: "aui-tool-fallback-args-value bg-muted/50 text-muted-foreground rounded-md p-2.5 text-xs whitespace-pre-wrap",
			children: argsText
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 182,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 181,
		columnNumber: 5
	}, this);
}
_c5 = ToolFallbackArgs;
function ToolFallbackResult({ result, className, ...props }) {
	if (result === undefined) return null;
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "tool-fallback-result",
		className: cn("aui-tool-fallback-result", className),
		...props,
		children: [/* @__PURE__ */ _jsxDEV("p", {
			className: "aui-tool-fallback-result-header text-muted-foreground text-xs font-medium",
			children: "Result:"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 191,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("pre", {
			className: "aui-tool-fallback-result-content bg-muted/50 text-muted-foreground mt-1 rounded-md p-2.5 text-xs whitespace-pre-wrap",
			children: typeof result === "string" ? result : JSON.stringify(result, null, 2)
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 192,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 190,
		columnNumber: 5
	}, this);
}
_c6 = ToolFallbackResult;
function ToolFallbackError({ status, className, ...props }) {
	if (status?.type !== "incomplete") return null;
	const errorText = status.error ? typeof status.error === "string" ? status.error : JSON.stringify(status.error) : null;
	if (!errorText) return null;
	const cancelled = status.reason === "cancelled";
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "tool-fallback-error",
		className: cn("aui-tool-fallback-error", className),
		...props,
		children: [/* @__PURE__ */ _jsxDEV("p", {
			className: "aui-tool-fallback-error-header text-muted-foreground font-semibold",
			children: cancelled ? "Cancelled reason:" : "Error:"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 210,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("p", {
			className: "aui-tool-fallback-error-reason text-muted-foreground",
			children: errorText
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 211,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 209,
		columnNumber: 5
	}, this);
}
_c7 = ToolFallbackError;
function isRecord(value) {
	return typeof value === "object" && value !== null && !Array.isArray(value);
}
const ToolFallbackImpl = ({ toolCallId, toolName, args, argsText, result, isError = false, status }) => {
	_s3();
	const evaluations = useLangChainState("approval_evaluations", []);
	const resolutions = useLangChainState("human_approval_resolutions", []);
	const cancelled = status?.type === "incomplete" && status.reason === "cancelled";
	const requiresAction = status?.type === "requires-action";
	const approvalStatus = projectApprovalToolStatus({
		toolCallId,
		toolName,
		rawStatus: status ?? { type: "complete" },
		isError,
		evaluations,
		resolutions
	});
	const [open, setOpen] = useState(requiresAction);
	const [previousRequiresAction, setPreviousRequiresAction] = useState(requiresAction);
	if (requiresAction !== previousRequiresAction) {
		setPreviousRequiresAction(requiresAction);
		if (requiresAction) setOpen(true);
	}
	return /* @__PURE__ */ _jsxDEV(ToolFallbackRoot, {
		open,
		onOpenChange: setOpen,
		children: [/* @__PURE__ */ _jsxDEV(ToolFallbackTrigger, {
			toolName: approvalStatus.toolName,
			status,
			approvalSummary: approvalStatus.approvalSummary
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 256,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV(ToolFallbackContent, { children: [
			approvalStatus.approvalSummary ? /* @__PURE__ */ _jsxDEV("p", {
				"data-slot": "tool-fallback-approval-status",
				className: "text-muted-foreground text-xs",
				children: approvalStatus.approvalSummary
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 263,
				columnNumber: 11
			}, this) : null,
			approvalStatus.execution !== "succeeded" ? /* @__PURE__ */ _jsxDEV("p", {
				"data-slot": "tool-fallback-execution-status",
				className: "text-muted-foreground text-xs",
				children: approvalStatus.executionLabel
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 271,
				columnNumber: 11
			}, this) : null,
			/* @__PURE__ */ _jsxDEV(ToolFallbackError, { status }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 275,
				columnNumber: 9
			}, this),
			isRecord(args) ? /* @__PURE__ */ _jsxDEV("div", {
				className: cn(cancelled && "opacity-60"),
				children: /* @__PURE__ */ _jsxDEV(ReadonlyToolArguments, {
					args,
					toolName: approvalStatus.toolName
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 278,
					columnNumber: 13
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 277,
				columnNumber: 11
			}, this) : /* @__PURE__ */ _jsxDEV(ToolFallbackArgs, {
				argsText,
				className: cn(cancelled && "opacity-60")
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 281,
				columnNumber: 11
			}, this),
			!cancelled ? /* @__PURE__ */ _jsxDEV(ToolFallbackResult, { result }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 283,
				columnNumber: 23
			}, this) : null
		] }, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 261,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 255,
		columnNumber: 5
	}, this);
};
_s3(ToolFallbackImpl, "46NVqft7MxD4iXPEvncnN2SaewM=", false, function() {
	return [useLangChainState, useLangChainState];
});
_c8 = ToolFallbackImpl;
const ToolFallback = memo(ToolFallbackImpl);
ToolFallback.displayName = "ToolFallback";
ToolFallback.Root = ToolFallbackRoot;
ToolFallback.Trigger = ToolFallbackTrigger;
ToolFallback.Content = ToolFallbackContent;
ToolFallback.Args = ToolFallbackArgs;
ToolFallback.Result = ToolFallbackResult;
ToolFallback.Error = ToolFallbackError;
export { ToolFallback, ToolFallbackRoot, ToolFallbackTrigger, ToolFallbackContent, ToolFallbackArgs, ToolFallbackResult, ToolFallbackError };
var _c, _c2, _c3, _c4, _c5, _c6, _c7, _c8;
$RefreshReg$(_c, "ToolFallbackRoot");
$RefreshReg$(_c2, "ToolFallbackDuration");
$RefreshReg$(_c3, "ToolFallbackTrigger");
$RefreshReg$(_c4, "ToolFallbackContent");
$RefreshReg$(_c5, "ToolFallbackArgs");
$RefreshReg$(_c6, "ToolFallbackResult");
$RefreshReg$(_c7, "ToolFallbackError");
$RefreshReg$(_c8, "ToolFallbackImpl");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/assistant-ui/tool-fallback.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/tool-fallback.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/tool-fallback.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/tool-fallback.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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dXJjZXNDb250ZW50IjpbIlwidXNlIGNsaWVudFwiO1xuXG5pbXBvcnQgeyBtZW1vLCB1c2VDYWxsYmFjaywgdXNlUmVmLCB1c2VTdGF0ZSB9IGZyb20gXCJyZWFjdFwiO1xuaW1wb3J0IHtcbiAgQWxlcnRDaXJjbGVJY29uLFxuICBDaGVja0ljb24sXG4gIENoZXZyb25Eb3duSWNvbixcbiAgTG9hZGVySWNvbixcbiAgWENpcmNsZUljb24sXG59IGZyb20gXCJsdWNpZGUtcmVhY3RcIjtcbmltcG9ydCB7XG4gIHVzZVNjcm9sbExvY2ssXG4gIHVzZVRvb2xDYWxsRWxhcHNlZCxcbiAgdHlwZSBUb29sQ2FsbE1lc3NhZ2VQYXJ0Q29tcG9uZW50LFxuICB0eXBlIFRvb2xDYWxsTWVzc2FnZVBhcnRTdGF0dXMsXG59IGZyb20gXCJAYXNzaXN0YW50LXVpL3JlYWN0XCI7XG5pbXBvcnQgeyB1c2VMYW5nQ2hhaW5TdGF0ZSB9IGZyb20gXCJAYXNzaXN0YW50LXVpL3JlYWN0LWxhbmdjaGFpblwiO1xuaW1wb3J0IHtcbiAgQ29sbGFwc2libGUsXG4gIENvbGxhcHNpYmxlQ29udGVudCxcbiAgQ29sbGFwc2libGVUcmlnZ2VyLFxufSBmcm9tIFwiQC9jb21wb25lbnRzL3VpL2NvbGxhcHNpYmxlXCI7XG5pbXBvcnQgeyBjbiB9IGZyb20gXCJAL2xpYi91dGlsc1wiO1xuaW1wb3J0IHsgUmVhZG9ubHlUb29sQXJndW1lbnRzIH0gZnJvbSBcIkAvYXNzaXN0YW50L2FwcHJvdmFsL1JlYWRvbmx5VG9vbEFyZ3VtZW50c1wiO1xuaW1wb3J0IHsgcHJvamVjdEFwcHJvdmFsVG9vbFN0YXR1cyB9IGZyb20gXCJAL2Fzc2lzdGFudC9hcHByb3ZhbC9hcHByb3ZhbFRvb2xTdGF0dXNcIjtcbmltcG9ydCB0eXBlIHtcbiAgQXBwcm92YWxFdmFsdWF0aW9uLFxuICBIdW1hbkFwcHJvdmFsUmVzb2x1dGlvbixcbn0gZnJvbSBcIkAvYXNzaXN0YW50L2FwcHJvdmFsL3R5cGVzXCI7XG5cbmNvbnN0IEFOSU1BVElPTl9EVVJBVElPTiA9IDIwMDtcblxuZXhwb3J0IHR5cGUgVG9vbEZhbGxiYWNrUm9vdFByb3BzID0gT21pdDxcbiAgUmVhY3QuQ29tcG9uZW50UHJvcHM8dHlwZW9mIENvbGxhcHNpYmxlPixcbiAgXCJvcGVuXCIgfCBcIm9uT3BlbkNoYW5nZVwiXG4+ICYge1xuICBvcGVuPzogYm9vbGVhbjtcbiAgb25PcGVuQ2hhbmdlPzogKG9wZW46IGJvb2xlYW4pID0+IHZvaWQ7XG4gIGRlZmF1bHRPcGVuPzogYm9vbGVhbjtcbn07XG5cbmZ1bmN0aW9uIFRvb2xGYWxsYmFja1Jvb3Qoe1xuICBjbGFzc05hbWUsXG4gIG9wZW46IGNvbnRyb2xsZWRPcGVuLFxuICBvbk9wZW5DaGFuZ2U6IGNvbnRyb2xsZWRPbk9wZW5DaGFuZ2UsXG4gIGRlZmF1bHRPcGVuID0gZmFsc2UsXG4gIGNoaWxkcmVuLFxuICAuLi5wcm9wc1xufTogVG9vbEZhbGxiYWNrUm9vdFByb3BzKSB7XG4gIGNvbnN0IGNvbGxhcHNpYmxlUmVmID0gdXNlUmVmPEhUTUxEaXZFbGVtZW50PihudWxsKTtcbiAgY29uc3QgW3VuY29udHJvbGxlZE9wZW4sIHNldFVuY29udHJvbGxlZE9wZW5dID0gdXNlU3RhdGUoZGVmYXVsdE9wZW4pO1xuICBjb25zdCBsb2NrU2Nyb2xsID0gdXNlU2Nyb2xsTG9jayhjb2xsYXBzaWJsZVJlZiwgQU5JTUFUSU9OX0RVUkFUSU9OKTtcbiAgY29uc3QgaXNDb250cm9sbGVkID0gY29udHJvbGxlZE9wZW4gIT09IHVuZGVmaW5lZDtcbiAgY29uc3QgaXNPcGVuID0gaXNDb250cm9sbGVkID8gY29udHJvbGxlZE9wZW4gOiB1bmNvbnRyb2xsZWRPcGVuO1xuXG4gIGNvbnN0IGhhbmRsZU9wZW5DaGFuZ2UgPSB1c2VDYWxsYmFjayhcbiAgICAob3BlbjogYm9vbGVhbikgPT4ge1xuICAgICAgbG9ja1Njcm9sbCgpO1xuICAgICAgaWYgKCFpc0NvbnRyb2xsZWQpIHNldFVuY29udHJvbGxlZE9wZW4ob3Blbik7XG4gICAgICBjb250cm9sbGVkT25PcGVuQ2hhbmdlPy4ob3Blbik7XG4gICAgfSxcbiAgICBbY29udHJvbGxlZE9uT3BlbkNoYW5nZSwgaXNDb250cm9sbGVkLCBsb2NrU2Nyb2xsXSxcbiAgKTtcblxuICByZXR1cm4gKFxuICAgIDxDb2xsYXBzaWJsZVxuICAgICAgcmVmPXtjb2xsYXBzaWJsZVJlZn1cbiAgICAgIGRhdGEtc2xvdD1cInRvb2wtZmFsbGJhY2stcm9vdFwiXG4gICAgICBvcGVuPXtpc09wZW59XG4gICAgICBvbk9wZW5DaGFuZ2U9e2hhbmRsZU9wZW5DaGFuZ2V9XG4gICAgICBjbGFzc05hbWU9e2NuKFwiYXVpLXRvb2wtZmFsbGJhY2stcm9vdCBncm91cC90b29sLWZhbGxiYWNrLXJvb3Qgdy1mdWxsXCIsIGNsYXNzTmFtZSl9XG4gICAgICBzdHlsZT17eyBcIi0tYW5pbWF0aW9uLWR1cmF0aW9uXCI6IGAke0FOSU1BVElPTl9EVVJBVElPTn1tc2AgfSBhcyBSZWFjdC5DU1NQcm9wZXJ0aWVzfVxuICAgICAgey4uLnByb3BzfVxuICAgID5cbiAgICAgIHtjaGlsZHJlbn1cbiAgICA8L0NvbGxhcHNpYmxlPlxuICApO1xufVxuXG50eXBlIFRvb2xTdGF0dXMgPSBUb29sQ2FsbE1lc3NhZ2VQYXJ0U3RhdHVzW1widHlwZVwiXTtcblxuY29uc3Qgc3RhdHVzSWNvbk1hcDogUmVjb3JkPFRvb2xTdGF0dXMsIFJlYWN0LkVsZW1lbnRUeXBlPiA9IHtcbiAgcnVubmluZzogTG9hZGVySWNvbixcbiAgY29tcGxldGU6IENoZWNrSWNvbixcbiAgaW5jb21wbGV0ZTogWENpcmNsZUljb24sXG4gIFwicmVxdWlyZXMtYWN0aW9uXCI6IEFsZXJ0Q2lyY2xlSWNvbixcbn07XG5cbmNvbnN0IGZvcm1hdFRvb2xEdXJhdGlvbiA9IChtczogbnVtYmVyKSA9PiB7XG4gIGlmIChtcyA8IDEwMDApIHJldHVybiBcIjwxc1wiO1xuICBjb25zdCBzZWNvbmRzID0gbXMgLyAxMDAwO1xuICBpZiAoc2Vjb25kcyA8IDEwKSByZXR1cm4gYCR7KE1hdGguZmxvb3Ioc2Vjb25kcyAqIDEwKSAvIDEwKS50b0ZpeGVkKDEpfXNgO1xuICBpZiAoc2Vjb25kcyA8IDYwKSByZXR1cm4gYCR7TWF0aC5mbG9vcihzZWNvbmRzKX1zYDtcbiAgcmV0dXJuIGAke01hdGguZmxvb3Ioc2Vjb25kcyAvIDYwKX1tICR7TWF0aC5mbG9vcihzZWNvbmRzICUgNjApfXNgO1xufTtcblxuZnVuY3Rpb24gVG9vbEZhbGxiYWNrRHVyYXRpb24oeyBjbGFzc05hbWUsIC4uLnByb3BzIH06IFJlYWN0LkNvbXBvbmVudFByb3BzPFwic3BhblwiPikge1xuICBjb25zdCBlbGFwc2VkTXMgPSB1c2VUb29sQ2FsbEVsYXBzZWQoKTtcbiAgaWYgKGVsYXBzZWRNcyA9PT0gdW5kZWZpbmVkKSByZXR1cm4gbnVsbDtcbiAgcmV0dXJuIChcbiAgICA8c3BhblxuICAgICAgZGF0YS1zbG90PVwidG9vbC1mYWxsYmFjay1kdXJhdGlvblwiXG4gICAgICBjbGFzc05hbWU9e2NuKFwiYXVpLXRvb2wtZmFsbGJhY2stZHVyYXRpb24gdGV4dC1tdXRlZC1mb3JlZ3JvdW5kIHRleHQteHMgdGFidWxhci1udW1zXCIsIGNsYXNzTmFtZSl9XG4gICAgICB7Li4ucHJvcHN9XG4gICAgPlxuICAgICAge2Zvcm1hdFRvb2xEdXJhdGlvbihlbGFwc2VkTXMpfVxuICAgIDwvc3Bhbj5cbiAgKTtcbn1cblxuZnVuY3Rpb24gVG9vbEZhbGxiYWNrVHJpZ2dlcih7XG4gIHRvb2xOYW1lLFxuICBhcHByb3ZhbFN1bW1hcnksXG4gIHN0YXR1cyxcbiAgY2xhc3NOYW1lLFxuICAuLi5wcm9wc1xufTogUmVhY3QuQ29tcG9uZW50UHJvcHM8dHlwZW9mIENvbGxhcHNpYmxlVHJpZ2dlcj4gJiB7XG4gIHRvb2xOYW1lOiBzdHJpbmc7XG4gIGFwcHJvdmFsU3VtbWFyeT86IHN0cmluZztcbiAgc3RhdHVzPzogVG9vbENhbGxNZXNzYWdlUGFydFN0YXR1cztcbn0pIHtcbiAgY29uc3Qgc3RhdHVzVHlwZSA9IHN0YXR1cz8udHlwZSA/PyBcImNvbXBsZXRlXCI7XG4gIGNvbnN0IGlzUnVubmluZyA9IHN0YXR1c1R5cGUgPT09IFwicnVubmluZ1wiO1xuICBjb25zdCBpc0NhbmNlbGxlZCA9IHN0YXR1cz8udHlwZSA9PT0gXCJpbmNvbXBsZXRlXCIgJiYgc3RhdHVzLnJlYXNvbiA9PT0gXCJjYW5jZWxsZWRcIjtcbiAgY29uc3QgSWNvbiA9IHN0YXR1c0ljb25NYXBbc3RhdHVzVHlwZV07XG4gIGNvbnN0IGxhYmVsID0gaXNDYW5jZWxsZWQgPyBcIkNhbmNlbGxlZCB0b29sXCIgOiBcIlVzZWQgdG9vbFwiO1xuXG4gIHJldHVybiAoXG4gICAgPENvbGxhcHNpYmxlVHJpZ2dlclxuICAgICAgZGF0YS1zbG90PVwidG9vbC1mYWxsYmFjay10cmlnZ2VyXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXCJhdWktdG9vbC1mYWxsYmFjay10cmlnZ2VyIGdyb3VwL3RyaWdnZXIgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kIGhvdmVyOnRleHQtZm9yZWdyb3VuZCBmbGV4IHctZml0IGl0ZW1zLWNlbnRlciBnYXAtMiBweS0xIHRleHQtc20gdHJhbnNpdGlvbi1jb2xvcnNcIiwgY2xhc3NOYW1lKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICA+XG4gICAgICA8SWNvblxuICAgICAgICBkYXRhLXNsb3Q9XCJ0b29sLWZhbGxiYWNrLXRyaWdnZXItaWNvblwiXG4gICAgICAgIGNsYXNzTmFtZT17Y24oXCJhdWktdG9vbC1mYWxsYmFjay10cmlnZ2VyLWljb24gc2l6ZS00IHNocmluay0wXCIsIGlzQ2FuY2VsbGVkICYmIFwidGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCIsIGlzUnVubmluZyAmJiBcImFuaW1hdGUtc3BpblwiKX1cbiAgICAgIC8+XG4gICAgICA8c3BhblxuICAgICAgICBkYXRhLXNsb3Q9XCJ0b29sLWZhbGxiYWNrLXRyaWdnZXItbGFiZWxcIlxuICAgICAgICBjbGFzc05hbWU9e2NuKFwiYXVpLXRvb2wtZmFsbGJhY2stdHJpZ2dlci1sYWJlbC13cmFwcGVyIHJlbGF0aXZlIGlubGluZS1ibG9jayB0ZXh0LXN0YXJ0IGxlYWRpbmctbm9uZVwiLCBpc0NhbmNlbGxlZCAmJiBcInRleHQtbXV0ZWQtZm9yZWdyb3VuZCBsaW5lLXRocm91Z2hcIil9XG4gICAgICA+XG4gICAgICAgIDxzcGFuPntsYWJlbH06IDxiPnt0b29sTmFtZX08L2I+PC9zcGFuPlxuICAgICAgICB7aXNSdW5uaW5nID8gKFxuICAgICAgICAgIDxzcGFuIGFyaWEtaGlkZGVuIGRhdGEtc2xvdD1cInRvb2wtZmFsbGJhY2stdHJpZ2dlci1zaGltbWVyXCIgY2xhc3NOYW1lPVwiYXVpLXRvb2wtZmFsbGJhY2stdHJpZ2dlci1zaGltbWVyIHNoaW1tZXIgcG9pbnRlci1ldmVudHMtbm9uZSBhYnNvbHV0ZSBpbnNldC0wIG1vdGlvbi1yZWR1Y2U6YW5pbWF0ZS1ub25lXCI+XG4gICAgICAgICAgICB7bGFiZWx9OiA8Yj57dG9vbE5hbWV9PC9iPlxuICAgICAgICAgIDwvc3Bhbj5cbiAgICAgICAgKSA6IG51bGx9XG4gICAgICA8L3NwYW4+XG4gICAgICA8VG9vbEZhbGxiYWNrRHVyYXRpb24gLz5cbiAgICAgIHthcHByb3ZhbFN1bW1hcnkgPyAoXG4gICAgICAgIDxzcGFuXG4gICAgICAgICAgZGF0YS1zbG90PVwidG9vbC1mYWxsYmFjay1hcHByb3ZhbC1zdW1tYXJ5XCJcbiAgICAgICAgICBjbGFzc05hbWU9XCJ0ZXh0LW11dGVkLWZvcmVncm91bmQgdGV4dC14c1wiXG4gICAgICAgID5cbiAgICAgICAgICB7YXBwcm92YWxTdW1tYXJ5fVxuICAgICAgICA8L3NwYW4+XG4gICAgICApIDogbnVsbH1cbiAgICAgIDxDaGV2cm9uRG93bkljb25cbiAgICAgICAgZGF0YS1zbG90PVwidG9vbC1mYWxsYmFjay10cmlnZ2VyLWNoZXZyb25cIlxuICAgICAgICBjbGFzc05hbWU9e2NuKFwiYXVpLXRvb2wtZmFsbGJhY2stdHJpZ2dlci1jaGV2cm9uIHNpemUtNCBzaHJpbmstMFwiLCBcInRyYW5zaXRpb24tdHJhbnNmb3JtIGR1cmF0aW9uLSgtLWFuaW1hdGlvbi1kdXJhdGlvbikgZWFzZS1vdXRcIiwgXCJncm91cC1kYXRhLVtzdGF0ZT1jbG9zZWRdL3RyaWdnZXI6LXJvdGF0ZS05MFwiLCBcImdyb3VwLWRhdGEtW3N0YXRlPW9wZW5dL3RyaWdnZXI6cm90YXRlLTBcIil9XG4gICAgICAvPlxuICAgIDwvQ29sbGFwc2libGVUcmlnZ2VyPlxuICApO1xufVxuXG5mdW5jdGlvbiBUb29sRmFsbGJhY2tDb250ZW50KHsgY2xhc3NOYW1lLCBjaGlsZHJlbiwgLi4ucHJvcHMgfTogUmVhY3QuQ29tcG9uZW50UHJvcHM8dHlwZW9mIENvbGxhcHNpYmxlQ29udGVudD4pIHtcbiAgcmV0dXJuIChcbiAgICA8Q29sbGFwc2libGVDb250ZW50XG4gICAgICBkYXRhLXNsb3Q9XCJ0b29sLWZhbGxiYWNrLWNvbnRlbnRcIlxuICAgICAgY2xhc3NOYW1lPXtjbihcImF1aS10b29sLWZhbGxiYWNrLWNvbnRlbnQgcmVsYXRpdmUgb3ZlcmZsb3ctaGlkZGVuIHRleHQtc20gb3V0bGluZS1ub25lXCIsIFwiZ3JvdXAvY29sbGFwc2libGUtY29udGVudCBlYXNlLW91dFwiLCBcImRhdGEtW3N0YXRlPWNsb3NlZF06YW5pbWF0ZS1jb2xsYXBzaWJsZS11cFwiLCBcImRhdGEtW3N0YXRlPW9wZW5dOmFuaW1hdGUtY29sbGFwc2libGUtZG93blwiLCBcImRhdGEtW3N0YXRlPWNsb3NlZF06ZmlsbC1tb2RlLWZvcndhcmRzXCIsIFwiZGF0YS1bc3RhdGU9Y2xvc2VkXTpwb2ludGVyLWV2ZW50cy1ub25lXCIsIFwiZGF0YS1bc3RhdGU9b3Blbl06ZHVyYXRpb24tKC0tYW5pbWF0aW9uLWR1cmF0aW9uKVwiLCBcImRhdGEtW3N0YXRlPWNsb3NlZF06ZHVyYXRpb24tKC0tYW5pbWF0aW9uLWR1cmF0aW9uKVwiLCBjbGFzc05hbWUpfVxuICAgICAgey4uLnByb3BzfVxuICAgID5cbiAgICAgIDxkaXYgY2xhc3NOYW1lPVwiZmxleCBmbGV4LWNvbCBnYXAtMiBwcy02IHB0LTEgcGItMlwiPntjaGlsZHJlbn08L2Rpdj5cbiAgICA8L0NvbGxhcHNpYmxlQ29udGVudD5cbiAgKTtcbn1cblxuZnVuY3Rpb24gVG9vbEZhbGxiYWNrQXJncyh7IGFyZ3NUZXh0LCBjbGFzc05hbWUsIC4uLnByb3BzIH06IFJlYWN0LkNvbXBvbmVudFByb3BzPFwiZGl2XCI+ICYgeyBhcmdzVGV4dD86IHN0cmluZyB9KSB7XG4gIGlmICghYXJnc1RleHQpIHJldHVybiBudWxsO1xuICByZXR1cm4gKFxuICAgIDxkaXYgZGF0YS1zbG90PVwidG9vbC1mYWxsYmFjay1hcmdzXCIgY2xhc3NOYW1lPXtjbihcImF1aS10b29sLWZhbGxiYWNrLWFyZ3NcIiwgY2xhc3NOYW1lKX0gey4uLnByb3BzfT5cbiAgICAgIDxwcmUgY2xhc3NOYW1lPVwiYXVpLXRvb2wtZmFsbGJhY2stYXJncy12YWx1ZSBiZy1tdXRlZC81MCB0ZXh0LW11dGVkLWZvcmVncm91bmQgcm91bmRlZC1tZCBwLTIuNSB0ZXh0LXhzIHdoaXRlc3BhY2UtcHJlLXdyYXBcIj57YXJnc1RleHR9PC9wcmU+XG4gICAgPC9kaXY+XG4gICk7XG59XG5cbmZ1bmN0aW9uIFRvb2xGYWxsYmFja1Jlc3VsdCh7IHJlc3VsdCwgY2xhc3NOYW1lLCAuLi5wcm9wcyB9OiBSZWFjdC5Db21wb25lbnRQcm9wczxcImRpdlwiPiAmIHsgcmVzdWx0PzogdW5rbm93biB9KSB7XG4gIGlmIChyZXN1bHQgPT09IHVuZGVmaW5lZCkgcmV0dXJuIG51bGw7XG4gIHJldHVybiAoXG4gICAgPGRpdiBkYXRhLXNsb3Q9XCJ0b29sLWZhbGxiYWNrLXJlc3VsdFwiIGNsYXNzTmFtZT17Y24oXCJhdWktdG9vbC1mYWxsYmFjay1yZXN1bHRcIiwgY2xhc3NOYW1lKX0gey4uLnByb3BzfT5cbiAgICAgIDxwIGNsYXNzTmFtZT1cImF1aS10b29sLWZhbGxiYWNrLXJlc3VsdC1oZWFkZXIgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kIHRleHQteHMgZm9udC1tZWRpdW1cIj5SZXN1bHQ6PC9wPlxuICAgICAgPHByZSBjbGFzc05hbWU9XCJhdWktdG9vbC1mYWxsYmFjay1yZXN1bHQtY29udGVudCBiZy1tdXRlZC81MCB0ZXh0LW11dGVkLWZvcmVncm91bmQgbXQtMSByb3VuZGVkLW1kIHAtMi41IHRleHQteHMgd2hpdGVzcGFjZS1wcmUtd3JhcFwiPlxuICAgICAgICB7dHlwZW9mIHJlc3VsdCA9PT0gXCJzdHJpbmdcIiA/IHJlc3VsdCA6IEpTT04uc3RyaW5naWZ5KHJlc3VsdCwgbnVsbCwgMil9XG4gICAgICA8L3ByZT5cbiAgICA8L2Rpdj5cbiAgKTtcbn1cblxuZnVuY3Rpb24gVG9vbEZhbGxiYWNrRXJyb3IoeyBzdGF0dXMsIGNsYXNzTmFtZSwgLi4ucHJvcHMgfTogUmVhY3QuQ29tcG9uZW50UHJvcHM8XCJkaXZcIj4gJiB7IHN0YXR1cz86IFRvb2xDYWxsTWVzc2FnZVBhcnRTdGF0dXMgfSkge1xuICBpZiAoc3RhdHVzPy50eXBlICE9PSBcImluY29tcGxldGVcIikgcmV0dXJuIG51bGw7XG4gIGNvbnN0IGVycm9yVGV4dCA9IHN0YXR1cy5lcnJvclxuICAgID8gdHlwZW9mIHN0YXR1cy5lcnJvciA9PT0gXCJzdHJpbmdcIlxuICAgICAgPyBzdGF0dXMuZXJyb3JcbiAgICAgIDogSlNPTi5zdHJpbmdpZnkoc3RhdHVzLmVycm9yKVxuICAgIDogbnVsbDtcbiAgaWYgKCFlcnJvclRleHQpIHJldHVybiBudWxsO1xuICBjb25zdCBjYW5jZWxsZWQgPSBzdGF0dXMucmVhc29uID09PSBcImNhbmNlbGxlZFwiO1xuICByZXR1cm4gKFxuICAgIDxkaXYgZGF0YS1zbG90PVwidG9vbC1mYWxsYmFjay1lcnJvclwiIGNsYXNzTmFtZT17Y24oXCJhdWktdG9vbC1mYWxsYmFjay1lcnJvclwiLCBjbGFzc05hbWUpfSB7Li4ucHJvcHN9PlxuICAgICAgPHAgY2xhc3NOYW1lPVwiYXVpLXRvb2wtZmFsbGJhY2stZXJyb3ItaGVhZGVyIHRleHQtbXV0ZWQtZm9yZWdyb3VuZCBmb250LXNlbWlib2xkXCI+e2NhbmNlbGxlZCA/IFwiQ2FuY2VsbGVkIHJlYXNvbjpcIiA6IFwiRXJyb3I6XCJ9PC9wPlxuICAgICAgPHAgY2xhc3NOYW1lPVwiYXVpLXRvb2wtZmFsbGJhY2stZXJyb3ItcmVhc29uIHRleHQtbXV0ZWQtZm9yZWdyb3VuZFwiPntlcnJvclRleHR9PC9wPlxuICAgIDwvZGl2PlxuICApO1xufVxuXG5mdW5jdGlvbiBpc1JlY29yZCh2YWx1ZTogdW5rbm93bik6IHZhbHVlIGlzIFJlY29yZDxzdHJpbmcsIHVua25vd24+IHtcbiAgcmV0dXJuIHR5cGVvZiB2YWx1ZSA9PT0gXCJvYmplY3RcIiAmJiB2YWx1ZSAhPT0gbnVsbCAmJiAhQXJyYXkuaXNBcnJheSh2YWx1ZSk7XG59XG5cbmNvbnN0IFRvb2xGYWxsYmFja0ltcGw6IFRvb2xDYWxsTWVzc2FnZVBhcnRDb21wb25lbnQgPSAoe1xuICB0b29sQ2FsbElkLFxuICB0b29sTmFtZSxcbiAgYXJncyxcbiAgYXJnc1RleHQsXG4gIHJlc3VsdCxcbiAgaXNFcnJvciA9IGZhbHNlLFxuICBzdGF0dXMsXG59KSA9PiB7XG4gIGNvbnN0IGV2YWx1YXRpb25zID0gdXNlTGFuZ0NoYWluU3RhdGU8cmVhZG9ubHkgQXBwcm92YWxFdmFsdWF0aW9uW10+KFxuICAgIFwiYXBwcm92YWxfZXZhbHVhdGlvbnNcIixcbiAgICBbXSxcbiAgKTtcbiAgY29uc3QgcmVzb2x1dGlvbnMgPSB1c2VMYW5nQ2hhaW5TdGF0ZTxyZWFkb25seSBIdW1hbkFwcHJvdmFsUmVzb2x1dGlvbltdPihcbiAgICBcImh1bWFuX2FwcHJvdmFsX3Jlc29sdXRpb25zXCIsXG4gICAgW10sXG4gICk7XG4gIGNvbnN0IGNhbmNlbGxlZCA9IHN0YXR1cz8udHlwZSA9PT0gXCJpbmNvbXBsZXRlXCIgJiYgc3RhdHVzLnJlYXNvbiA9PT0gXCJjYW5jZWxsZWRcIjtcbiAgY29uc3QgcmVxdWlyZXNBY3Rpb24gPSBzdGF0dXM/LnR5cGUgPT09IFwicmVxdWlyZXMtYWN0aW9uXCI7XG4gIGNvbnN0IGFwcHJvdmFsU3RhdHVzID0gcHJvamVjdEFwcHJvdmFsVG9vbFN0YXR1cyh7XG4gICAgdG9vbENhbGxJZCxcbiAgICB0b29sTmFtZSxcbiAgICByYXdTdGF0dXM6IHN0YXR1cyA/PyB7IHR5cGU6IFwiY29tcGxldGVcIiB9LFxuICAgIGlzRXJyb3IsXG4gICAgZXZhbHVhdGlvbnMsXG4gICAgcmVzb2x1dGlvbnMsXG4gIH0pO1xuICBjb25zdCBbb3Blbiwgc2V0T3Blbl0gPSB1c2VTdGF0ZShyZXF1aXJlc0FjdGlvbik7XG4gIGNvbnN0IFtwcmV2aW91c1JlcXVpcmVzQWN0aW9uLCBzZXRQcmV2aW91c1JlcXVpcmVzQWN0aW9uXSA9IHVzZVN0YXRlKHJlcXVpcmVzQWN0aW9uKTtcbiAgaWYgKHJlcXVpcmVzQWN0aW9uICE9PSBwcmV2aW91c1JlcXVpcmVzQWN0aW9uKSB7XG4gICAgc2V0UHJldmlvdXNSZXF1aXJlc0FjdGlvbihyZXF1aXJlc0FjdGlvbik7XG4gICAgaWYgKHJlcXVpcmVzQWN0aW9uKSBzZXRPcGVuKHRydWUpO1xuICB9XG5cbiAgcmV0dXJuIChcbiAgICA8VG9vbEZhbGxiYWNrUm9vdCBvcGVuPXtvcGVufSBvbk9wZW5DaGFuZ2U9e3NldE9wZW59PlxuICAgICAgPFRvb2xGYWxsYmFja1RyaWdnZXJcbiAgICAgICAgdG9vbE5hbWU9e2FwcHJvdmFsU3RhdHVzLnRvb2xOYW1lfVxuICAgICAgICBzdGF0dXM9e3N0YXR1c31cbiAgICAgICAgYXBwcm92YWxTdW1tYXJ5PXthcHByb3ZhbFN0YXR1cy5hcHByb3ZhbFN1bW1hcnl9XG4gICAgICAvPlxuICAgICAgPFRvb2xGYWxsYmFja0NvbnRlbnQ+XG4gICAgICAgIHthcHByb3ZhbFN0YXR1cy5hcHByb3ZhbFN1bW1hcnkgPyAoXG4gICAgICAgICAgPHBcbiAgICAgICAgICAgIGRhdGEtc2xvdD1cInRvb2wtZmFsbGJhY2stYXBwcm92YWwtc3RhdHVzXCJcbiAgICAgICAgICAgIGNsYXNzTmFtZT1cInRleHQtbXV0ZWQtZm9yZWdyb3VuZCB0ZXh0LXhzXCJcbiAgICAgICAgICA+XG4gICAgICAgICAgICB7YXBwcm92YWxTdGF0dXMuYXBwcm92YWxTdW1tYXJ5fVxuICAgICAgICAgIDwvcD5cbiAgICAgICAgKSA6IG51bGx9XG4gICAgICAgIHthcHByb3ZhbFN0YXR1cy5leGVjdXRpb24gIT09IFwic3VjY2VlZGVkXCIgPyAoXG4gICAgICAgICAgPHAgZGF0YS1zbG90PVwidG9vbC1mYWxsYmFjay1leGVjdXRpb24tc3RhdHVzXCIgY2xhc3NOYW1lPVwidGV4dC1tdXRlZC1mb3JlZ3JvdW5kIHRleHQteHNcIj5cbiAgICAgICAgICAgIHthcHByb3ZhbFN0YXR1cy5leGVjdXRpb25MYWJlbH1cbiAgICAgICAgICA8L3A+XG4gICAgICAgICkgOiBudWxsfVxuICAgICAgICA8VG9vbEZhbGxiYWNrRXJyb3Igc3RhdHVzPXtzdGF0dXN9IC8+XG4gICAgICAgIHtpc1JlY29yZChhcmdzKSA/IChcbiAgICAgICAgICA8ZGl2IGNsYXNzTmFtZT17Y24oY2FuY2VsbGVkICYmIFwib3BhY2l0eS02MFwiKX0+XG4gICAgICAgICAgICA8UmVhZG9ubHlUb29sQXJndW1lbnRzIGFyZ3M9e2FyZ3N9IHRvb2xOYW1lPXthcHByb3ZhbFN0YXR1cy50b29sTmFtZX0gLz5cbiAgICAgICAgICA8L2Rpdj5cbiAgICAgICAgKSA6IChcbiAgICAgICAgICA8VG9vbEZhbGxiYWNrQXJncyBhcmdzVGV4dD17YXJnc1RleHR9IGNsYXNzTmFtZT17Y24oY2FuY2VsbGVkICYmIFwib3BhY2l0eS02MFwiKX0gLz5cbiAgICAgICAgKX1cbiAgICAgICAgeyFjYW5jZWxsZWQgPyA8VG9vbEZhbGxiYWNrUmVzdWx0IHJlc3VsdD17cmVzdWx0fSAvPiA6IG51bGx9XG4gICAgICA8L1Rvb2xGYWxsYmFja0NvbnRlbnQ+XG4gICAgPC9Ub29sRmFsbGJhY2tSb290PlxuICApO1xufTtcblxuY29uc3QgVG9vbEZhbGxiYWNrID0gbWVtbyhUb29sRmFsbGJhY2tJbXBsKSBhcyB1bmtub3duIGFzIFRvb2xDYWxsTWVzc2FnZVBhcnRDb21wb25lbnQgJiB7XG4gIFJvb3Q6IHR5cGVvZiBUb29sRmFsbGJhY2tSb290O1xuICBUcmlnZ2VyOiB0eXBlb2YgVG9vbEZhbGxiYWNrVHJpZ2dlcjtcbiAgQ29udGVudDogdHlwZW9mIFRvb2xGYWxsYmFja0NvbnRlbnQ7XG4gIEFyZ3M6IHR5cGVvZiBUb29sRmFsbGJhY2tBcmdzO1xuICBSZXN1bHQ6IHR5cGVvZiBUb29sRmFsbGJhY2tSZXN1bHQ7XG4gIEVycm9yOiB0eXBlb2YgVG9vbEZhbGxiYWNrRXJyb3I7XG59O1xuXG5Ub29sRmFsbGJhY2suZGlzcGxheU5hbWUgPSBcIlRvb2xGYWxsYmFja1wiO1xuVG9vbEZhbGxiYWNrLlJvb3QgPSBUb29sRmFsbGJhY2tSb290O1xuVG9vbEZhbGxiYWNrLlRyaWdnZXIgPSBUb29sRmFsbGJhY2tUcmlnZ2VyO1xuVG9vbEZhbGxiYWNrLkNvbnRlbnQgPSBUb29sRmFsbGJhY2tDb250ZW50O1xuVG9vbEZhbGxiYWNrLkFyZ3MgPSBUb29sRmFsbGJhY2tBcmdzO1xuVG9vbEZhbGxiYWNrLlJlc3VsdCA9IFRvb2xGYWxsYmFja1Jlc3VsdDtcblRvb2xGYWxsYmFjay5FcnJvciA9IFRvb2xGYWxsYmFja0Vycm9yO1xuXG5leHBvcnQge1xuICBUb29sRmFsbGJhY2ssXG4gIFRvb2xGYWxsYmFja1Jvb3QsXG4gIFRvb2xGYWxsYmFja1RyaWdnZXIsXG4gIFRvb2xGYWxsYmFja0NvbnRlbnQsXG4gIFRvb2xGYWxsYmFja0FyZ3MsXG4gIFRvb2xGYWxsYmFja1Jlc3VsdCxcbiAgVG9vbEZhbGxiYWNrRXJyb3IsXG59O1xuIl19