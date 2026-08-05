import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/assistant-ui/tool-group.tsx");const memo = __vite__cjsImport0_react["memo"]; const useCallback = __vite__cjsImport0_react["useCallback"]; const useRef = __vite__cjsImport0_react["useRef"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport6_react_jsxDevRuntime["jsxDEV"];"use client";
import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { ChevronDownIcon, LoaderIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { cva } from "/node_modules/.vite/deps/class-variance-authority.js?v=ce841870";
import { useScrollLock } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "/src/components/ui/collapsible.tsx";
import { cn } from "/src/lib/utils.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/tool-group.tsx";
import __vite__cjsImport6_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
const ANIMATION_DURATION = 200;
const toolGroupVariants = cva("aui-tool-group-root group/tool-group w-full", {
	variants: { variant: {
		outline: "rounded-lg border py-3",
		ghost: "",
		muted: "border-muted-foreground/30 bg-muted/30 rounded-lg border py-3"
	} },
	defaultVariants: { variant: "outline" }
});
function ToolGroupRoot({ className, variant, open: controlledOpen, onOpenChange: controlledOnOpenChange, defaultOpen = false, children, ...props }) {
	_s();
	const collapsibleRef = useRef(null);
	const [uncontrolledOpen, setUncontrolledOpen] = useState(defaultOpen);
	const lockScroll = useScrollLock(collapsibleRef, ANIMATION_DURATION);
	const isControlled = controlledOpen !== undefined;
	const isOpen = isControlled ? controlledOpen : uncontrolledOpen;
	const handleOpenChange = useCallback((open) => {
		lockScroll();
		if (!isControlled) {
			setUncontrolledOpen(open);
		}
		controlledOnOpenChange?.(open);
	}, [
		lockScroll,
		isControlled,
		controlledOnOpenChange
	]);
	return /* @__PURE__ */ _jsxDEV(Collapsible, {
		ref: collapsibleRef,
		"data-slot": "tool-group-root",
		"data-variant": variant ?? "outline",
		open: isOpen,
		onOpenChange: handleOpenChange,
		className: cn(toolGroupVariants({ variant }), "group/tool-group-root", className),
		style: { "--animation-duration": `${ANIMATION_DURATION}ms` },
		...props,
		children
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 72,
		columnNumber: 5
	}, this);
}
_s(ToolGroupRoot, "nuBsvYAa7VEVRzjDMHpT+gjZARA=", false, function() {
	return [useScrollLock];
});
_c = ToolGroupRoot;
function ToolGroupTrigger({ count, active = false, className, ...props }) {
	const label = `${count} tool ${count === 1 ? "call" : "calls"}`;
	return /* @__PURE__ */ _jsxDEV(CollapsibleTrigger, {
		"data-slot": "tool-group-trigger",
		className: cn("aui-tool-group-trigger group/trigger flex items-center gap-2 text-sm transition-colors", "group-data-[variant=ghost]/tool-group-root:text-muted-foreground group-data-[variant=ghost]/tool-group-root:hover:text-foreground group-data-[variant=ghost]/tool-group-root:py-1", "group-data-[variant=outline]/tool-group-root:w-full group-data-[variant=outline]/tool-group-root:px-4", "group-data-[variant=muted]/tool-group-root:w-full group-data-[variant=muted]/tool-group-root:px-4", className),
		...props,
		children: [
			active && /* @__PURE__ */ _jsxDEV(LoaderIcon, {
				"data-slot": "tool-group-trigger-loader",
				className: "aui-tool-group-trigger-loader size-4 shrink-0 animate-spin"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 119,
				columnNumber: 9
			}, this),
			/* @__PURE__ */ _jsxDEV("span", {
				"data-slot": "tool-group-trigger-label",
				className: cn("aui-tool-group-trigger-label-wrapper relative inline-block text-start leading-none font-medium", "group-data-[variant=ghost]/tool-group-root:font-normal", "group-data-[variant=outline]/tool-group-root:grow", "group-data-[variant=muted]/tool-group-root:grow"),
				children: [/* @__PURE__ */ _jsxDEV("span", { children: label }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 133,
					columnNumber: 9
				}, this), active && /* @__PURE__ */ _jsxDEV("span", {
					"aria-hidden": true,
					"data-slot": "tool-group-trigger-shimmer",
					className: "aui-tool-group-trigger-shimmer shimmer pointer-events-none absolute inset-0 motion-reduce:animate-none",
					children: label
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 135,
					columnNumber: 11
				}, this)]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 124,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(ChevronDownIcon, {
				"data-slot": "tool-group-trigger-chevron",
				className: cn("aui-tool-group-trigger-chevron size-4 shrink-0", "transition-transform duration-(--animation-duration) ease-out", "group-data-[state=closed]/trigger:-rotate-90", "group-data-[state=open]/trigger:rotate-0")
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 144,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 107,
		columnNumber: 5
	}, this);
}
_c2 = ToolGroupTrigger;
function ToolGroupContent({ className, children, ...props }) {
	return /* @__PURE__ */ _jsxDEV(CollapsibleContent, {
		"data-slot": "tool-group-content",
		className: cn("aui-tool-group-content relative overflow-hidden text-sm outline-none", "group/collapsible-content ease-out", "data-[state=closed]:animate-collapsible-up", "data-[state=open]:animate-collapsible-down", "data-[state=closed]:fill-mode-forwards", "data-[state=closed]:pointer-events-none", "data-[state=open]:duration-(--animation-duration)", "data-[state=closed]:duration-(--animation-duration)", className),
		...props,
		children: /* @__PURE__ */ _jsxDEV("div", {
			className: cn("mt-2 flex flex-col gap-2", "group-data-[variant=ghost]/tool-group-root:mt-1 group-data-[variant=ghost]/tool-group-root:gap-1", "group-data-[variant=outline]/tool-group-root:mt-3 group-data-[variant=outline]/tool-group-root:border-t group-data-[variant=outline]/tool-group-root:px-4 group-data-[variant=outline]/tool-group-root:pt-3", "group-data-[variant=muted]/tool-group-root:mt-3 group-data-[variant=muted]/tool-group-root:border-t group-data-[variant=muted]/tool-group-root:px-4 group-data-[variant=muted]/tool-group-root:pt-3"),
			children
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 178,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 163,
		columnNumber: 5
	}, this);
}
_c3 = ToolGroupContent;
const ToolGroupImpl = ({ children, startIndex, endIndex }) => {
	const toolCount = endIndex - startIndex + 1;
	return /* @__PURE__ */ _jsxDEV(ToolGroupRoot, { children: [/* @__PURE__ */ _jsxDEV(ToolGroupTrigger, { count: toolCount }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 207,
		columnNumber: 7
	}, this), /* @__PURE__ */ _jsxDEV(ToolGroupContent, { children }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 208,
		columnNumber: 7
	}, this)] }, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 206,
		columnNumber: 5
	}, this);
};
_c4 = ToolGroupImpl;
/**
* @deprecated This wrapper targets the legacy `components.ToolGroup` prop
* on `<MessagePrimitive.Parts>`. Use `<MessagePrimitive.GroupedParts>` with
* a `groupBy` returning `"group-tool"` and compose `ToolGroupRoot` /
* `ToolGroupTrigger` / `ToolGroupContent` directly. See `thread.tsx`.
*/
const ToolGroup = memo(ToolGroupImpl);
ToolGroup.displayName = "ToolGroup";
ToolGroup.Root = ToolGroupRoot;
ToolGroup.Trigger = ToolGroupTrigger;
ToolGroup.Content = ToolGroupContent;
export { ToolGroup, ToolGroupRoot, ToolGroupTrigger, ToolGroupContent, toolGroupVariants };
var _c, _c2, _c3, _c4;
$RefreshReg$(_c, "ToolGroupRoot");
$RefreshReg$(_c2, "ToolGroupTrigger");
$RefreshReg$(_c3, "ToolGroupContent");
$RefreshReg$(_c4, "ToolGroupImpl");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/assistant-ui/tool-group.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/tool-group.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/tool-group.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/tool-group.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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QUFRQSxNQUFNLFlBQVksS0FBSyxhQUFhO0FBRXBDLFVBQVUsY0FBYztBQUN4QixVQUFVLE9BQU87QUFDakIsVUFBVSxVQUFVO0FBQ3BCLFVBQVUsVUFBVTtBQUVwQixTQUNFLFdBQ0EsZUFDQSxrQkFDQSxrQkFDQSIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJ0b29sLWdyb3VwLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJcInVzZSBjbGllbnRcIjtcblxuaW1wb3J0IHtcbiAgbWVtbyxcbiAgdXNlQ2FsbGJhY2ssXG4gIHVzZVJlZixcbiAgdXNlU3RhdGUsXG4gIHR5cGUgRkMsXG4gIHR5cGUgUHJvcHNXaXRoQ2hpbGRyZW4sXG59IGZyb20gXCJyZWFjdFwiO1xuaW1wb3J0IHsgQ2hldnJvbkRvd25JY29uLCBMb2FkZXJJY29uIH0gZnJvbSBcImx1Y2lkZS1yZWFjdFwiO1xuaW1wb3J0IHsgY3ZhLCB0eXBlIFZhcmlhbnRQcm9wcyB9IGZyb20gXCJjbGFzcy12YXJpYW5jZS1hdXRob3JpdHlcIjtcbmltcG9ydCB7IHVzZVNjcm9sbExvY2sgfSBmcm9tIFwiQGFzc2lzdGFudC11aS9yZWFjdFwiO1xuaW1wb3J0IHtcbiAgQ29sbGFwc2libGUsXG4gIENvbGxhcHNpYmxlQ29udGVudCxcbiAgQ29sbGFwc2libGVUcmlnZ2VyLFxufSBmcm9tIFwiQC9jb21wb25lbnRzL3VpL2NvbGxhcHNpYmxlXCI7XG5pbXBvcnQgeyBjbiB9IGZyb20gXCJAL2xpYi91dGlsc1wiO1xuXG5jb25zdCBBTklNQVRJT05fRFVSQVRJT04gPSAyMDA7XG5cbmNvbnN0IHRvb2xHcm91cFZhcmlhbnRzID0gY3ZhKFwiYXVpLXRvb2wtZ3JvdXAtcm9vdCBncm91cC90b29sLWdyb3VwIHctZnVsbFwiLCB7XG4gIHZhcmlhbnRzOiB7XG4gICAgdmFyaWFudDoge1xuICAgICAgb3V0bGluZTogXCJyb3VuZGVkLWxnIGJvcmRlciBweS0zXCIsXG4gICAgICBnaG9zdDogXCJcIixcbiAgICAgIG11dGVkOiBcImJvcmRlci1tdXRlZC1mb3JlZ3JvdW5kLzMwIGJnLW11dGVkLzMwIHJvdW5kZWQtbGcgYm9yZGVyIHB5LTNcIixcbiAgICB9LFxuICB9LFxuICBkZWZhdWx0VmFyaWFudHM6IHsgdmFyaWFudDogXCJvdXRsaW5lXCIgfSxcbn0pO1xuXG5leHBvcnQgdHlwZSBUb29sR3JvdXBSb290UHJvcHMgPSBPbWl0PFxuICBSZWFjdC5Db21wb25lbnRQcm9wczx0eXBlb2YgQ29sbGFwc2libGU+LFxuICBcIm9wZW5cIiB8IFwib25PcGVuQ2hhbmdlXCJcbj4gJlxuICBWYXJpYW50UHJvcHM8dHlwZW9mIHRvb2xHcm91cFZhcmlhbnRzPiAmIHtcbiAgICBvcGVuPzogYm9vbGVhbjtcbiAgICBvbk9wZW5DaGFuZ2U/OiAob3BlbjogYm9vbGVhbikgPT4gdm9pZDtcbiAgICBkZWZhdWx0T3Blbj86IGJvb2xlYW47XG4gIH07XG5cbmZ1bmN0aW9uIFRvb2xHcm91cFJvb3Qoe1xuICBjbGFzc05hbWUsXG4gIHZhcmlhbnQsXG4gIG9wZW46IGNvbnRyb2xsZWRPcGVuLFxuICBvbk9wZW5DaGFuZ2U6IGNvbnRyb2xsZWRPbk9wZW5DaGFuZ2UsXG4gIGRlZmF1bHRPcGVuID0gZmFsc2UsXG4gIGNoaWxkcmVuLFxuICAuLi5wcm9wc1xufTogVG9vbEdyb3VwUm9vdFByb3BzKSB7XG4gIGNvbnN0IGNvbGxhcHNpYmxlUmVmID0gdXNlUmVmPEhUTUxEaXZFbGVtZW50PihudWxsKTtcbiAgY29uc3QgW3VuY29udHJvbGxlZE9wZW4sIHNldFVuY29udHJvbGxlZE9wZW5dID0gdXNlU3RhdGUoZGVmYXVsdE9wZW4pO1xuICBjb25zdCBsb2NrU2Nyb2xsID0gdXNlU2Nyb2xsTG9jayhjb2xsYXBzaWJsZVJlZiwgQU5JTUFUSU9OX0RVUkFUSU9OKTtcblxuICBjb25zdCBpc0NvbnRyb2xsZWQgPSBjb250cm9sbGVkT3BlbiAhPT0gdW5kZWZpbmVkO1xuICBjb25zdCBpc09wZW4gPSBpc0NvbnRyb2xsZWQgPyBjb250cm9sbGVkT3BlbiA6IHVuY29udHJvbGxlZE9wZW47XG5cbiAgY29uc3QgaGFuZGxlT3BlbkNoYW5nZSA9IHVzZUNhbGxiYWNrKFxuICAgIChvcGVuOiBib29sZWFuKSA9PiB7XG4gICAgICBsb2NrU2Nyb2xsKCk7XG4gICAgICBpZiAoIWlzQ29udHJvbGxlZCkge1xuICAgICAgICBzZXRVbmNvbnRyb2xsZWRPcGVuKG9wZW4pO1xuICAgICAgfVxuICAgICAgY29udHJvbGxlZE9uT3BlbkNoYW5nZT8uKG9wZW4pO1xuICAgIH0sXG4gICAgW2xvY2tTY3JvbGwsIGlzQ29udHJvbGxlZCwgY29udHJvbGxlZE9uT3BlbkNoYW5nZV0sXG4gICk7XG5cbiAgcmV0dXJuIChcbiAgICA8Q29sbGFwc2libGVcbiAgICAgIHJlZj17Y29sbGFwc2libGVSZWZ9XG4gICAgICBkYXRhLXNsb3Q9XCJ0b29sLWdyb3VwLXJvb3RcIlxuICAgICAgZGF0YS12YXJpYW50PXt2YXJpYW50ID8/IFwib3V0bGluZVwifVxuICAgICAgb3Blbj17aXNPcGVufVxuICAgICAgb25PcGVuQ2hhbmdlPXtoYW5kbGVPcGVuQ2hhbmdlfVxuICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgdG9vbEdyb3VwVmFyaWFudHMoeyB2YXJpYW50IH0pLFxuICAgICAgICBcImdyb3VwL3Rvb2wtZ3JvdXAtcm9vdFwiLFxuICAgICAgICBjbGFzc05hbWUsXG4gICAgICApfVxuICAgICAgc3R5bGU9e1xuICAgICAgICB7XG4gICAgICAgICAgXCItLWFuaW1hdGlvbi1kdXJhdGlvblwiOiBgJHtBTklNQVRJT05fRFVSQVRJT059bXNgLFxuICAgICAgICB9IGFzIFJlYWN0LkNTU1Byb3BlcnRpZXNcbiAgICAgIH1cbiAgICAgIHsuLi5wcm9wc31cbiAgICA+XG4gICAgICB7Y2hpbGRyZW59XG4gICAgPC9Db2xsYXBzaWJsZT5cbiAgKTtcbn1cblxuZnVuY3Rpb24gVG9vbEdyb3VwVHJpZ2dlcih7XG4gIGNvdW50LFxuICBhY3RpdmUgPSBmYWxzZSxcbiAgY2xhc3NOYW1lLFxuICAuLi5wcm9wc1xufTogUmVhY3QuQ29tcG9uZW50UHJvcHM8dHlwZW9mIENvbGxhcHNpYmxlVHJpZ2dlcj4gJiB7XG4gIGNvdW50OiBudW1iZXI7XG4gIGFjdGl2ZT86IGJvb2xlYW47XG59KSB7XG4gIGNvbnN0IGxhYmVsID0gYCR7Y291bnR9IHRvb2wgJHtjb3VudCA9PT0gMSA/IFwiY2FsbFwiIDogXCJjYWxsc1wifWA7XG5cbiAgcmV0dXJuIChcbiAgICA8Q29sbGFwc2libGVUcmlnZ2VyXG4gICAgICBkYXRhLXNsb3Q9XCJ0b29sLWdyb3VwLXRyaWdnZXJcIlxuICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgXCJhdWktdG9vbC1ncm91cC10cmlnZ2VyIGdyb3VwL3RyaWdnZXIgZmxleCBpdGVtcy1jZW50ZXIgZ2FwLTIgdGV4dC1zbSB0cmFuc2l0aW9uLWNvbG9yc1wiLFxuICAgICAgICBcImdyb3VwLWRhdGEtW3ZhcmlhbnQ9Z2hvc3RdL3Rvb2wtZ3JvdXAtcm9vdDp0ZXh0LW11dGVkLWZvcmVncm91bmQgZ3JvdXAtZGF0YS1bdmFyaWFudD1naG9zdF0vdG9vbC1ncm91cC1yb290OmhvdmVyOnRleHQtZm9yZWdyb3VuZCBncm91cC1kYXRhLVt2YXJpYW50PWdob3N0XS90b29sLWdyb3VwLXJvb3Q6cHktMVwiLFxuICAgICAgICBcImdyb3VwLWRhdGEtW3ZhcmlhbnQ9b3V0bGluZV0vdG9vbC1ncm91cC1yb290OnctZnVsbCBncm91cC1kYXRhLVt2YXJpYW50PW91dGxpbmVdL3Rvb2wtZ3JvdXAtcm9vdDpweC00XCIsXG4gICAgICAgIFwiZ3JvdXAtZGF0YS1bdmFyaWFudD1tdXRlZF0vdG9vbC1ncm91cC1yb290OnctZnVsbCBncm91cC1kYXRhLVt2YXJpYW50PW11dGVkXS90b29sLWdyb3VwLXJvb3Q6cHgtNFwiLFxuICAgICAgICBjbGFzc05hbWUsXG4gICAgICApfVxuICAgICAgey4uLnByb3BzfVxuICAgID5cbiAgICAgIHthY3RpdmUgJiYgKFxuICAgICAgICA8TG9hZGVySWNvblxuICAgICAgICAgIGRhdGEtc2xvdD1cInRvb2wtZ3JvdXAtdHJpZ2dlci1sb2FkZXJcIlxuICAgICAgICAgIGNsYXNzTmFtZT1cImF1aS10b29sLWdyb3VwLXRyaWdnZXItbG9hZGVyIHNpemUtNCBzaHJpbmstMCBhbmltYXRlLXNwaW5cIlxuICAgICAgICAvPlxuICAgICAgKX1cbiAgICAgIDxzcGFuXG4gICAgICAgIGRhdGEtc2xvdD1cInRvb2wtZ3JvdXAtdHJpZ2dlci1sYWJlbFwiXG4gICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgXCJhdWktdG9vbC1ncm91cC10cmlnZ2VyLWxhYmVsLXdyYXBwZXIgcmVsYXRpdmUgaW5saW5lLWJsb2NrIHRleHQtc3RhcnQgbGVhZGluZy1ub25lIGZvbnQtbWVkaXVtXCIsXG4gICAgICAgICAgXCJncm91cC1kYXRhLVt2YXJpYW50PWdob3N0XS90b29sLWdyb3VwLXJvb3Q6Zm9udC1ub3JtYWxcIixcbiAgICAgICAgICBcImdyb3VwLWRhdGEtW3ZhcmlhbnQ9b3V0bGluZV0vdG9vbC1ncm91cC1yb290Omdyb3dcIixcbiAgICAgICAgICBcImdyb3VwLWRhdGEtW3ZhcmlhbnQ9bXV0ZWRdL3Rvb2wtZ3JvdXAtcm9vdDpncm93XCIsXG4gICAgICAgICl9XG4gICAgICA+XG4gICAgICAgIDxzcGFuPntsYWJlbH08L3NwYW4+XG4gICAgICAgIHthY3RpdmUgJiYgKFxuICAgICAgICAgIDxzcGFuXG4gICAgICAgICAgICBhcmlhLWhpZGRlblxuICAgICAgICAgICAgZGF0YS1zbG90PVwidG9vbC1ncm91cC10cmlnZ2VyLXNoaW1tZXJcIlxuICAgICAgICAgICAgY2xhc3NOYW1lPVwiYXVpLXRvb2wtZ3JvdXAtdHJpZ2dlci1zaGltbWVyIHNoaW1tZXIgcG9pbnRlci1ldmVudHMtbm9uZSBhYnNvbHV0ZSBpbnNldC0wIG1vdGlvbi1yZWR1Y2U6YW5pbWF0ZS1ub25lXCJcbiAgICAgICAgICA+XG4gICAgICAgICAgICB7bGFiZWx9XG4gICAgICAgICAgPC9zcGFuPlxuICAgICAgICApfVxuICAgICAgPC9zcGFuPlxuICAgICAgPENoZXZyb25Eb3duSWNvblxuICAgICAgICBkYXRhLXNsb3Q9XCJ0b29sLWdyb3VwLXRyaWdnZXItY2hldnJvblwiXG4gICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgXCJhdWktdG9vbC1ncm91cC10cmlnZ2VyLWNoZXZyb24gc2l6ZS00IHNocmluay0wXCIsXG4gICAgICAgICAgXCJ0cmFuc2l0aW9uLXRyYW5zZm9ybSBkdXJhdGlvbi0oLS1hbmltYXRpb24tZHVyYXRpb24pIGVhc2Utb3V0XCIsXG4gICAgICAgICAgXCJncm91cC1kYXRhLVtzdGF0ZT1jbG9zZWRdL3RyaWdnZXI6LXJvdGF0ZS05MFwiLFxuICAgICAgICAgIFwiZ3JvdXAtZGF0YS1bc3RhdGU9b3Blbl0vdHJpZ2dlcjpyb3RhdGUtMFwiLFxuICAgICAgICApfVxuICAgICAgLz5cbiAgICA8L0NvbGxhcHNpYmxlVHJpZ2dlcj5cbiAgKTtcbn1cblxuZnVuY3Rpb24gVG9vbEdyb3VwQ29udGVudCh7XG4gIGNsYXNzTmFtZSxcbiAgY2hpbGRyZW4sXG4gIC4uLnByb3BzXG59OiBSZWFjdC5Db21wb25lbnRQcm9wczx0eXBlb2YgQ29sbGFwc2libGVDb250ZW50Pikge1xuICByZXR1cm4gKFxuICAgIDxDb2xsYXBzaWJsZUNvbnRlbnRcbiAgICAgIGRhdGEtc2xvdD1cInRvb2wtZ3JvdXAtY29udGVudFwiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcImF1aS10b29sLWdyb3VwLWNvbnRlbnQgcmVsYXRpdmUgb3ZlcmZsb3ctaGlkZGVuIHRleHQtc20gb3V0bGluZS1ub25lXCIsXG4gICAgICAgIFwiZ3JvdXAvY29sbGFwc2libGUtY29udGVudCBlYXNlLW91dFwiLFxuICAgICAgICBcImRhdGEtW3N0YXRlPWNsb3NlZF06YW5pbWF0ZS1jb2xsYXBzaWJsZS11cFwiLFxuICAgICAgICBcImRhdGEtW3N0YXRlPW9wZW5dOmFuaW1hdGUtY29sbGFwc2libGUtZG93blwiLFxuICAgICAgICBcImRhdGEtW3N0YXRlPWNsb3NlZF06ZmlsbC1tb2RlLWZvcndhcmRzXCIsXG4gICAgICAgIFwiZGF0YS1bc3RhdGU9Y2xvc2VkXTpwb2ludGVyLWV2ZW50cy1ub25lXCIsXG4gICAgICAgIFwiZGF0YS1bc3RhdGU9b3Blbl06ZHVyYXRpb24tKC0tYW5pbWF0aW9uLWR1cmF0aW9uKVwiLFxuICAgICAgICBcImRhdGEtW3N0YXRlPWNsb3NlZF06ZHVyYXRpb24tKC0tYW5pbWF0aW9uLWR1cmF0aW9uKVwiLFxuICAgICAgICBjbGFzc05hbWUsXG4gICAgICApfVxuICAgICAgey4uLnByb3BzfVxuICAgID5cbiAgICAgIDxkaXZcbiAgICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgICBcIm10LTIgZmxleCBmbGV4LWNvbCBnYXAtMlwiLFxuICAgICAgICAgIFwiZ3JvdXAtZGF0YS1bdmFyaWFudD1naG9zdF0vdG9vbC1ncm91cC1yb290Om10LTEgZ3JvdXAtZGF0YS1bdmFyaWFudD1naG9zdF0vdG9vbC1ncm91cC1yb290OmdhcC0xXCIsXG4gICAgICAgICAgXCJncm91cC1kYXRhLVt2YXJpYW50PW91dGxpbmVdL3Rvb2wtZ3JvdXAtcm9vdDptdC0zIGdyb3VwLWRhdGEtW3ZhcmlhbnQ9b3V0bGluZV0vdG9vbC1ncm91cC1yb290OmJvcmRlci10IGdyb3VwLWRhdGEtW3ZhcmlhbnQ9b3V0bGluZV0vdG9vbC1ncm91cC1yb290OnB4LTQgZ3JvdXAtZGF0YS1bdmFyaWFudD1vdXRsaW5lXS90b29sLWdyb3VwLXJvb3Q6cHQtM1wiLFxuICAgICAgICAgIFwiZ3JvdXAtZGF0YS1bdmFyaWFudD1tdXRlZF0vdG9vbC1ncm91cC1yb290Om10LTMgZ3JvdXAtZGF0YS1bdmFyaWFudD1tdXRlZF0vdG9vbC1ncm91cC1yb290OmJvcmRlci10IGdyb3VwLWRhdGEtW3ZhcmlhbnQ9bXV0ZWRdL3Rvb2wtZ3JvdXAtcm9vdDpweC00IGdyb3VwLWRhdGEtW3ZhcmlhbnQ9bXV0ZWRdL3Rvb2wtZ3JvdXAtcm9vdDpwdC0zXCIsXG4gICAgICAgICl9XG4gICAgICA+XG4gICAgICAgIHtjaGlsZHJlbn1cbiAgICAgIDwvZGl2PlxuICAgIDwvQ29sbGFwc2libGVDb250ZW50PlxuICApO1xufVxuXG50eXBlIFRvb2xHcm91cENvbXBvbmVudCA9IEZDPFxuICBQcm9wc1dpdGhDaGlsZHJlbjx7IHN0YXJ0SW5kZXg6IG51bWJlcjsgZW5kSW5kZXg6IG51bWJlciB9PlxuPiAmIHtcbiAgUm9vdDogdHlwZW9mIFRvb2xHcm91cFJvb3Q7XG4gIFRyaWdnZXI6IHR5cGVvZiBUb29sR3JvdXBUcmlnZ2VyO1xuICBDb250ZW50OiB0eXBlb2YgVG9vbEdyb3VwQ29udGVudDtcbn07XG5cbmNvbnN0IFRvb2xHcm91cEltcGw6IEZDPFxuICBQcm9wc1dpdGhDaGlsZHJlbjx7IHN0YXJ0SW5kZXg6IG51bWJlcjsgZW5kSW5kZXg6IG51bWJlciB9PlxuPiA9ICh7IGNoaWxkcmVuLCBzdGFydEluZGV4LCBlbmRJbmRleCB9KSA9PiB7XG4gIGNvbnN0IHRvb2xDb3VudCA9IGVuZEluZGV4IC0gc3RhcnRJbmRleCArIDE7XG5cbiAgcmV0dXJuIChcbiAgICA8VG9vbEdyb3VwUm9vdD5cbiAgICAgIDxUb29sR3JvdXBUcmlnZ2VyIGNvdW50PXt0b29sQ291bnR9IC8+XG4gICAgICA8VG9vbEdyb3VwQ29udGVudD57Y2hpbGRyZW59PC9Ub29sR3JvdXBDb250ZW50PlxuICAgIDwvVG9vbEdyb3VwUm9vdD5cbiAgKTtcbn07XG5cbi8qKlxuICogQGRlcHJlY2F0ZWQgVGhpcyB3cmFwcGVyIHRhcmdldHMgdGhlIGxlZ2FjeSBgY29tcG9uZW50cy5Ub29sR3JvdXBgIHByb3BcbiAqIG9uIGA8TWVzc2FnZVByaW1pdGl2ZS5QYXJ0cz5gLiBVc2UgYDxNZXNzYWdlUHJpbWl0aXZlLkdyb3VwZWRQYXJ0cz5gIHdpdGhcbiAqIGEgYGdyb3VwQnlgIHJldHVybmluZyBgXCJncm91cC10b29sXCJgIGFuZCBjb21wb3NlIGBUb29sR3JvdXBSb290YCAvXG4gKiBgVG9vbEdyb3VwVHJpZ2dlcmAgLyBgVG9vbEdyb3VwQ29udGVudGAgZGlyZWN0bHkuIFNlZSBgdGhyZWFkLnRzeGAuXG4gKi9cbmNvbnN0IFRvb2xHcm91cCA9IG1lbW8oVG9vbEdyb3VwSW1wbCkgYXMgdW5rbm93biBhcyBUb29sR3JvdXBDb21wb25lbnQ7XG5cblRvb2xHcm91cC5kaXNwbGF5TmFtZSA9IFwiVG9vbEdyb3VwXCI7XG5Ub29sR3JvdXAuUm9vdCA9IFRvb2xHcm91cFJvb3Q7XG5Ub29sR3JvdXAuVHJpZ2dlciA9IFRvb2xHcm91cFRyaWdnZXI7XG5Ub29sR3JvdXAuQ29udGVudCA9IFRvb2xHcm91cENvbnRlbnQ7XG5cbmV4cG9ydCB7XG4gIFRvb2xHcm91cCxcbiAgVG9vbEdyb3VwUm9vdCxcbiAgVG9vbEdyb3VwVHJpZ2dlcixcbiAgVG9vbEdyb3VwQ29udGVudCxcbiAgdG9vbEdyb3VwVmFyaWFudHMsXG59O1xuIl19