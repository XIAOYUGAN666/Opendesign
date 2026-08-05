import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/assistant-ui/reasoning.tsx");const createContext = __vite__cjsImport0_react["createContext"]; const memo = __vite__cjsImport0_react["memo"]; const useCallback = __vite__cjsImport0_react["useCallback"]; const useContext = __vite__cjsImport0_react["useContext"]; const useEffect = __vite__cjsImport0_react["useEffect"]; const useLayoutEffect = __vite__cjsImport0_react["useLayoutEffect"]; const useRef = __vite__cjsImport0_react["useRef"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport7_react_jsxDevRuntime["jsxDEV"];"use client";
import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { cva } from "/node_modules/.vite/deps/class-variance-authority.js?v=ce841870";
import { BrainIcon, ChevronDownIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { useScrollLock, useAuiState } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { StreamdownText } from "/src/components/assistant-ui/streamdown-text.tsx";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "/src/components/ui/collapsible.tsx";
import { cn } from "/src/lib/utils.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/reasoning.tsx";
import __vite__cjsImport7_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$(), _s3 = $RefreshSig$(), _s4 = $RefreshSig$();
const ANIMATION_DURATION = 200;
const ReasoningPreviewContext = createContext(false);
_c = ReasoningPreviewContext;
const reasoningVariants = cva("aui-reasoning-root mb-4 w-full", {
	variants: { variant: {
		outline: "rounded-lg border px-3 py-2",
		ghost: "",
		muted: "bg-muted/50 rounded-lg px-3 py-2"
	} },
	defaultVariants: { variant: "outline" }
});
function ReasoningRoot({ className, variant, open: controlledOpen, onOpenChange: controlledOnOpenChange, defaultOpen = false, streaming, children, ...props }) {
	_s();
	const collapsibleRef = useRef(null);
	const initialOpenRef = useRef(defaultOpen);
	const [userOpen, setUserOpen] = useState(null);
	const lockScroll = useScrollLock(collapsibleRef, ANIMATION_DURATION);
	const isControlled = controlledOpen !== undefined;
	const isOpen = isControlled ? controlledOpen : userOpen ?? streaming ?? initialOpenRef.current;
	const isAutoMode = isControlled || userOpen === null;
	const isPreview = streaming === true && isOpen && isAutoMode;
	const prevStreamingRef = useRef(streaming);
	useLayoutEffect(() => {
		if (prevStreamingRef.current === streaming) return;
		prevStreamingRef.current = streaming;
		if (!isControlled && userOpen === null) lockScroll();
	}, [
		streaming,
		isControlled,
		userOpen,
		lockScroll
	]);
	const handleOpenChange = useCallback((open) => {
		lockScroll();
		if (!isControlled) {
			setUserOpen(open);
		}
		controlledOnOpenChange?.(open);
	}, [
		lockScroll,
		isControlled,
		controlledOnOpenChange
	]);
	return /* @__PURE__ */ _jsxDEV(Collapsible, {
		ref: collapsibleRef,
		"data-slot": "reasoning-root",
		"data-variant": variant,
		open: isOpen,
		onOpenChange: handleOpenChange,
		className: cn("group/reasoning-root", reasoningVariants({
			variant,
			className
		})),
		style: { "--animation-duration": `${ANIMATION_DURATION}ms` },
		...props,
		children: /* @__PURE__ */ _jsxDEV(ReasoningPreviewContext.Provider, {
			value: isPreview,
			children
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 121,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 104,
		columnNumber: 5
	}, this);
}
_s(ReasoningRoot, "XwOHLStJyUcJluW94NlCxH+NAg8=", false, function() {
	return [useScrollLock];
});
_c2 = ReasoningRoot;
function ReasoningFade({ side = "bottom", className, ...props }) {
	if (side === "top") {
		return /* @__PURE__ */ _jsxDEV("div", {
			"data-slot": "reasoning-fade",
			className: cn("aui-reasoning-fade pointer-events-none absolute inset-x-0 top-0 z-10 h-8", "bg-[linear-gradient(to_bottom,var(--color-background),transparent)]", "group-data-[variant=muted]/reasoning-root:bg-[linear-gradient(to_bottom,hsl(var(--muted)/0.5),transparent)]", "fade-in-0 animate-in", "duration-(--animation-duration)", className),
			...props
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 135,
			columnNumber: 7
		}, this);
	}
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "reasoning-fade",
		className: cn("aui-reasoning-fade pointer-events-none absolute inset-x-0 bottom-0 z-10 h-8", "bg-[linear-gradient(to_top,var(--color-background),transparent)]", "group-data-[variant=muted]/reasoning-root:bg-[linear-gradient(to_top,hsl(var(--muted)/0.5),transparent)]", "fade-in-0 animate-in", "group-data-[state=open]/collapsible-content:animate-out", "group-data-[state=open]/collapsible-content:fade-out-0", "group-data-[state=open]/collapsible-content:delay-[calc(var(--animation-duration)*0.75)]", "group-data-[state=open]/collapsible-content:fill-mode-forwards", "duration-(--animation-duration)", "group-data-[state=open]/collapsible-content:duration-(--animation-duration)", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 151,
		columnNumber: 5
	}, this);
}
_c3 = ReasoningFade;
function ReasoningTrigger({ active, duration, className, ...props }) {
	const durationText = duration ? ` (${duration}s)` : "";
	return /* @__PURE__ */ _jsxDEV(CollapsibleTrigger, {
		"data-slot": "reasoning-trigger",
		className: cn("aui-reasoning-trigger group/trigger text-muted-foreground hover:text-foreground flex max-w-[75%] items-center gap-2 py-1 text-sm transition-colors", className),
		...props,
		children: [
			/* @__PURE__ */ _jsxDEV(BrainIcon, {
				"data-slot": "reasoning-trigger-icon",
				className: "aui-reasoning-trigger-icon size-4 shrink-0"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 191,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("span", {
				"data-slot": "reasoning-trigger-label",
				className: "aui-reasoning-trigger-label-wrapper relative inline-block leading-none",
				children: [/* @__PURE__ */ _jsxDEV("span", { children: ["Reasoning", durationText] }, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 199,
					columnNumber: 9
				}, this), active ? /* @__PURE__ */ _jsxDEV("span", {
					"aria-hidden": true,
					"data-slot": "reasoning-trigger-shimmer",
					className: "aui-reasoning-trigger-shimmer shimmer pointer-events-none absolute inset-0 motion-reduce:animate-none",
					children: ["Reasoning", durationText]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 201,
					columnNumber: 11
				}, this) : null]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 195,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(ChevronDownIcon, {
				"data-slot": "reasoning-trigger-chevron",
				className: cn("aui-reasoning-trigger-chevron mt-0.5 size-4 shrink-0", "transition-transform duration-(--animation-duration) ease-out", "group-data-[state=closed]/trigger:-rotate-90", "group-data-[state=open]/trigger:rotate-0")
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 210,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 183,
		columnNumber: 5
	}, this);
}
_c4 = ReasoningTrigger;
function ReasoningContent({ className, children, ...props }) {
	_s2();
	const isPreview = useContext(ReasoningPreviewContext);
	return /* @__PURE__ */ _jsxDEV(CollapsibleContent, {
		"data-slot": "reasoning-content",
		className: cn("aui-reasoning-content text-muted-foreground relative overflow-hidden text-sm outline-none", "group/collapsible-content ease-out", "data-[state=closed]:animate-collapsible-up", "data-[state=open]:animate-collapsible-down", "data-[state=closed]:fill-mode-forwards", "data-[state=closed]:pointer-events-none", "data-[state=open]:duration-(--animation-duration)", "data-[state=closed]:duration-(--animation-duration)", className),
		...props,
		children: [
			isPreview ? /* @__PURE__ */ _jsxDEV(ReasoningFade, { side: "top" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 246,
				columnNumber: 20
			}, this) : null,
			children,
			/* @__PURE__ */ _jsxDEV(ReasoningFade, {}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 248,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 231,
		columnNumber: 5
	}, this);
}
_s2(ReasoningContent, "t0+hYVve9qFLw7SIALR4sW7PsKU=");
_c5 = ReasoningContent;
function ReasoningText({ className, children, ...props }) {
	_s3();
	const isPreview = useContext(ReasoningPreviewContext);
	const scrollRef = useRef(null);
	const contentRef = useRef(null);
	useEffect(() => {
		if (!isPreview) return;
		const scrollEl = scrollRef.current;
		const contentEl = contentRef.current;
		if (!scrollEl || !contentEl) return;
		const pin = () => {
			scrollEl.scrollTop = scrollEl.scrollHeight;
		};
		pin();
		const observer = new ResizeObserver(pin);
		observer.observe(contentEl);
		return () => observer.disconnect();
	}, [isPreview]);
	return /* @__PURE__ */ _jsxDEV("div", {
		ref: scrollRef,
		"data-slot": "reasoning-text",
		className: cn("aui-reasoning-text relative z-0 max-h-64 overflow-y-auto ps-6 pt-2 pb-2 leading-relaxed", "transform-gpu transition-[transform,opacity]", "group-data-[state=open]/collapsible-content:animate-in", "group-data-[state=closed]/collapsible-content:animate-out", "group-data-[state=open]/collapsible-content:fade-in-0", "group-data-[state=closed]/collapsible-content:fade-out-0", "group-data-[state=open]/collapsible-content:slide-in-from-top-4", "group-data-[state=closed]/collapsible-content:slide-out-to-top-4", "group-data-[state=open]/collapsible-content:duration-(--animation-duration)", "group-data-[state=closed]/collapsible-content:duration-(--animation-duration)", className),
		...props,
		children: /* @__PURE__ */ _jsxDEV("div", {
			ref: contentRef,
			className: "aui-reasoning-text-content space-y-4",
			children
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 295,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 277,
		columnNumber: 5
	}, this);
}
_s3(ReasoningText, "bAxhQ9AEHflxIuVfXgzYYoExOnU=");
_c6 = ReasoningText;
const ReasoningImpl = () => /* @__PURE__ */ _jsxDEV(StreamdownText, {}, void 0, false, {
	fileName: _jsxFileName,
	lineNumber: 302,
	columnNumber: 60
}, this);
_c7 = ReasoningImpl;
const ReasoningGroupImpl = ({ children, startIndex, endIndex }) => {
	_s4();
	const isReasoningStreaming = useAuiState((s) => {
		if (s.message.status?.type !== "running") return false;
		const lastIndex = s.message.parts.length - 1;
		if (lastIndex < 0) return false;
		const lastType = s.message.parts[lastIndex]?.type;
		if (lastType !== "reasoning") return false;
		return lastIndex >= startIndex && lastIndex <= endIndex;
	});
	return /* @__PURE__ */ _jsxDEV(ReasoningRoot, {
		streaming: isReasoningStreaming,
		children: [/* @__PURE__ */ _jsxDEV(ReasoningTrigger, { active: isReasoningStreaming }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 320,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV(ReasoningContent, {
			"aria-busy": isReasoningStreaming,
			children: /* @__PURE__ */ _jsxDEV(ReasoningText, { children }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 322,
				columnNumber: 9
			}, this)
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 321,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 319,
		columnNumber: 5
	}, this);
};
_s4(ReasoningGroupImpl, "oQIImq/hUhUgjNWg5P7J8Z6Uelk=", false, function() {
	return [useAuiState];
});
_c8 = ReasoningGroupImpl;
const Reasoning = memo(ReasoningImpl);
Reasoning.displayName = "Reasoning";
Reasoning.Root = ReasoningRoot;
Reasoning.Trigger = ReasoningTrigger;
Reasoning.Content = ReasoningContent;
Reasoning.Text = ReasoningText;
Reasoning.Fade = ReasoningFade;
/**
* @deprecated This wrapper targets the legacy `components.ReasoningGroup`
* prop on `<MessagePrimitive.Parts>`. Use `<MessagePrimitive.GroupedParts>`
* with a `groupBy` returning `"group-reasoning"` and compose `ReasoningRoot`
* / `ReasoningTrigger` / `ReasoningContent` / `ReasoningText` directly.
* See `thread.tsx` for an example.
*/
const ReasoningGroup = memo(ReasoningGroupImpl);
_c9 = ReasoningGroup;
ReasoningGroup.displayName = "ReasoningGroup";
export { Reasoning, ReasoningGroup, ReasoningRoot, ReasoningTrigger, ReasoningContent, ReasoningText, ReasoningFade, reasoningVariants };
var _c, _c2, _c3, _c4, _c5, _c6, _c7, _c8, _c9;
$RefreshReg$(_c, "ReasoningPreviewContext");
$RefreshReg$(_c2, "ReasoningRoot");
$RefreshReg$(_c3, "ReasoningFade");
$RefreshReg$(_c4, "ReasoningTrigger");
$RefreshReg$(_c5, "ReasoningContent");
$RefreshReg$(_c6, "ReasoningText");
$RefreshReg$(_c7, "ReasoningImpl");
$RefreshReg$(_c8, "ReasoningGroupImpl");
$RefreshReg$(_c9, "ReasoningGroup");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/assistant-ui/reasoning.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/reasoning.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/reasoning.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/reasoning.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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InNvdXJjZXMiOlsicmVhc29uaW5nLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJcInVzZSBjbGllbnRcIjtcblxuaW1wb3J0IHtcbiAgY3JlYXRlQ29udGV4dCxcbiAgbWVtbyxcbiAgdXNlQ2FsbGJhY2ssXG4gIHVzZUNvbnRleHQsXG4gIHVzZUVmZmVjdCxcbiAgdXNlTGF5b3V0RWZmZWN0LFxuICB1c2VSZWYsXG4gIHVzZVN0YXRlLFxufSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB7IGN2YSwgdHlwZSBWYXJpYW50UHJvcHMgfSBmcm9tIFwiY2xhc3MtdmFyaWFuY2UtYXV0aG9yaXR5XCI7XG5pbXBvcnQgeyBCcmFpbkljb24sIENoZXZyb25Eb3duSWNvbiB9IGZyb20gXCJsdWNpZGUtcmVhY3RcIjtcbmltcG9ydCB7XG4gIHVzZVNjcm9sbExvY2ssXG4gIHVzZUF1aVN0YXRlLFxuICB0eXBlIFJlYXNvbmluZ01lc3NhZ2VQYXJ0Q29tcG9uZW50LFxuICB0eXBlIFJlYXNvbmluZ0dyb3VwQ29tcG9uZW50LFxufSBmcm9tIFwiQGFzc2lzdGFudC11aS9yZWFjdFwiO1xuaW1wb3J0IHsgU3RyZWFtZG93blRleHQgfSBmcm9tIFwiQC9jb21wb25lbnRzL2Fzc2lzdGFudC11aS9zdHJlYW1kb3duLXRleHRcIjtcbmltcG9ydCB7XG4gIENvbGxhcHNpYmxlLFxuICBDb2xsYXBzaWJsZUNvbnRlbnQsXG4gIENvbGxhcHNpYmxlVHJpZ2dlcixcbn0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9jb2xsYXBzaWJsZVwiO1xuaW1wb3J0IHsgY24gfSBmcm9tIFwiQC9saWIvdXRpbHNcIjtcblxuY29uc3QgQU5JTUFUSU9OX0RVUkFUSU9OID0gMjAwO1xuXG5jb25zdCBSZWFzb25pbmdQcmV2aWV3Q29udGV4dCA9IGNyZWF0ZUNvbnRleHQoZmFsc2UpO1xuXG5jb25zdCByZWFzb25pbmdWYXJpYW50cyA9IGN2YShcImF1aS1yZWFzb25pbmctcm9vdCBtYi00IHctZnVsbFwiLCB7XG4gIHZhcmlhbnRzOiB7XG4gICAgdmFyaWFudDoge1xuICAgICAgb3V0bGluZTogXCJyb3VuZGVkLWxnIGJvcmRlciBweC0zIHB5LTJcIixcbiAgICAgIGdob3N0OiBcIlwiLFxuICAgICAgbXV0ZWQ6IFwiYmctbXV0ZWQvNTAgcm91bmRlZC1sZyBweC0zIHB5LTJcIixcbiAgICB9LFxuICB9LFxuICBkZWZhdWx0VmFyaWFudHM6IHtcbiAgICB2YXJpYW50OiBcIm91dGxpbmVcIixcbiAgfSxcbn0pO1xuXG5leHBvcnQgdHlwZSBSZWFzb25pbmdSb290UHJvcHMgPSBPbWl0PFxuICBSZWFjdC5Db21wb25lbnRQcm9wczx0eXBlb2YgQ29sbGFwc2libGU+LFxuICBcIm9wZW5cIiB8IFwib25PcGVuQ2hhbmdlXCJcbj4gJlxuICBWYXJpYW50UHJvcHM8dHlwZW9mIHJlYXNvbmluZ1ZhcmlhbnRzPiAmIHtcbiAgICBvcGVuPzogYm9vbGVhbjtcbiAgICBvbk9wZW5DaGFuZ2U/OiAob3BlbjogYm9vbGVhbikgPT4gdm9pZDtcbiAgICBkZWZhdWx0T3Blbj86IGJvb2xlYW47XG4gICAgLyoqXG4gICAgICogV2hldGhlciB0aGUgcmVhc29uaW5nIGlzIGN1cnJlbnRseSBzdHJlYW1pbmcuIFdoZW4gcHJvdmlkZWQsIGl0XG4gICAgICogc3VwZXJzZWRlcyBgZGVmYXVsdE9wZW5gOiB0aGUgZGlzY2xvc3VyZSBhdXRvLW9wZW5zIHdoaWxlIHN0cmVhbWluZ1xuICAgICAqIHdpdGggYSBib3R0b20tcGlubmVkIGxpdmUgcHJldmlldywgYXV0by1jb2xsYXBzZXMgd2hlbiBzdHJlYW1pbmdcbiAgICAgKiBlbmRzLCBhbmQgdGhlIGZpcnN0IG1hbnVhbCB0b2dnbGUgdGFrZXMgb3ZlciBwZXJtYW5lbnRseS5cbiAgICAgKi9cbiAgICBzdHJlYW1pbmc/OiBib29sZWFuO1xuICB9O1xuXG5mdW5jdGlvbiBSZWFzb25pbmdSb290KHtcbiAgY2xhc3NOYW1lLFxuICB2YXJpYW50LFxuICBvcGVuOiBjb250cm9sbGVkT3BlbixcbiAgb25PcGVuQ2hhbmdlOiBjb250cm9sbGVkT25PcGVuQ2hhbmdlLFxuICBkZWZhdWx0T3BlbiA9IGZhbHNlLFxuICBzdHJlYW1pbmcsXG4gIGNoaWxkcmVuLFxuICAuLi5wcm9wc1xufTogUmVhc29uaW5nUm9vdFByb3BzKSB7XG4gIGNvbnN0IGNvbGxhcHNpYmxlUmVmID0gdXNlUmVmPEhUTUxEaXZFbGVtZW50PihudWxsKTtcbiAgY29uc3QgaW5pdGlhbE9wZW5SZWYgPSB1c2VSZWYoZGVmYXVsdE9wZW4pO1xuICBjb25zdCBbdXNlck9wZW4sIHNldFVzZXJPcGVuXSA9IHVzZVN0YXRlPGJvb2xlYW4gfCBudWxsPihudWxsKTtcbiAgY29uc3QgbG9ja1Njcm9sbCA9IHVzZVNjcm9sbExvY2soY29sbGFwc2libGVSZWYsIEFOSU1BVElPTl9EVVJBVElPTik7XG5cbiAgY29uc3QgaXNDb250cm9sbGVkID0gY29udHJvbGxlZE9wZW4gIT09IHVuZGVmaW5lZDtcbiAgY29uc3QgaXNPcGVuID0gaXNDb250cm9sbGVkXG4gICAgPyBjb250cm9sbGVkT3BlblxuICAgIDogKHVzZXJPcGVuID8/IHN0cmVhbWluZyA/PyBpbml0aWFsT3BlblJlZi5jdXJyZW50KTtcbiAgY29uc3QgaXNBdXRvTW9kZSA9IGlzQ29udHJvbGxlZCB8fCB1c2VyT3BlbiA9PT0gbnVsbDtcbiAgY29uc3QgaXNQcmV2aWV3ID0gc3RyZWFtaW5nID09PSB0cnVlICYmIGlzT3BlbiAmJiBpc0F1dG9Nb2RlO1xuXG4gIGNvbnN0IHByZXZTdHJlYW1pbmdSZWYgPSB1c2VSZWYoc3RyZWFtaW5nKTtcbiAgdXNlTGF5b3V0RWZmZWN0KCgpID0+IHtcbiAgICBpZiAocHJldlN0cmVhbWluZ1JlZi5jdXJyZW50ID09PSBzdHJlYW1pbmcpIHJldHVybjtcbiAgICBwcmV2U3RyZWFtaW5nUmVmLmN1cnJlbnQgPSBzdHJlYW1pbmc7XG4gICAgaWYgKCFpc0NvbnRyb2xsZWQgJiYgdXNlck9wZW4gPT09IG51bGwpIGxvY2tTY3JvbGwoKTtcbiAgfSwgW3N0cmVhbWluZywgaXNDb250cm9sbGVkLCB1c2VyT3BlbiwgbG9ja1Njcm9sbF0pO1xuXG4gIGNvbnN0IGhhbmRsZU9wZW5DaGFuZ2UgPSB1c2VDYWxsYmFjayhcbiAgICAob3BlbjogYm9vbGVhbikgPT4ge1xuICAgICAgbG9ja1Njcm9sbCgpO1xuICAgICAgaWYgKCFpc0NvbnRyb2xsZWQpIHtcbiAgICAgICAgc2V0VXNlck9wZW4ob3Blbik7XG4gICAgICB9XG4gICAgICBjb250cm9sbGVkT25PcGVuQ2hhbmdlPy4ob3Blbik7XG4gICAgfSxcbiAgICBbbG9ja1Njcm9sbCwgaXNDb250cm9sbGVkLCBjb250cm9sbGVkT25PcGVuQ2hhbmdlXSxcbiAgKTtcblxuICByZXR1cm4gKFxuICAgIDxDb2xsYXBzaWJsZVxuICAgICAgcmVmPXtjb2xsYXBzaWJsZVJlZn1cbiAgICAgIGRhdGEtc2xvdD1cInJlYXNvbmluZy1yb290XCJcbiAgICAgIGRhdGEtdmFyaWFudD17dmFyaWFudH1cbiAgICAgIG9wZW49e2lzT3Blbn1cbiAgICAgIG9uT3BlbkNoYW5nZT17aGFuZGxlT3BlbkNoYW5nZX1cbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwiZ3JvdXAvcmVhc29uaW5nLXJvb3RcIixcbiAgICAgICAgcmVhc29uaW5nVmFyaWFudHMoeyB2YXJpYW50LCBjbGFzc05hbWUgfSksXG4gICAgICApfVxuICAgICAgc3R5bGU9e1xuICAgICAgICB7XG4gICAgICAgICAgXCItLWFuaW1hdGlvbi1kdXJhdGlvblwiOiBgJHtBTklNQVRJT05fRFVSQVRJT059bXNgLFxuICAgICAgICB9IGFzIFJlYWN0LkNTU1Byb3BlcnRpZXNcbiAgICAgIH1cbiAgICAgIHsuLi5wcm9wc31cbiAgICA+XG4gICAgICA8UmVhc29uaW5nUHJldmlld0NvbnRleHQuUHJvdmlkZXIgdmFsdWU9e2lzUHJldmlld30+XG4gICAgICAgIHtjaGlsZHJlbn1cbiAgICAgIDwvUmVhc29uaW5nUHJldmlld0NvbnRleHQuUHJvdmlkZXI+XG4gICAgPC9Db2xsYXBzaWJsZT5cbiAgKTtcbn1cblxuZnVuY3Rpb24gUmVhc29uaW5nRmFkZSh7XG4gIHNpZGUgPSBcImJvdHRvbVwiLFxuICBjbGFzc05hbWUsXG4gIC4uLnByb3BzXG59OiBSZWFjdC5Db21wb25lbnRQcm9wczxcImRpdlwiPiAmIHsgc2lkZT86IFwidG9wXCIgfCBcImJvdHRvbVwiIH0pIHtcbiAgaWYgKHNpZGUgPT09IFwidG9wXCIpIHtcbiAgICByZXR1cm4gKFxuICAgICAgPGRpdlxuICAgICAgICBkYXRhLXNsb3Q9XCJyZWFzb25pbmctZmFkZVwiXG4gICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgXCJhdWktcmVhc29uaW5nLWZhZGUgcG9pbnRlci1ldmVudHMtbm9uZSBhYnNvbHV0ZSBpbnNldC14LTAgdG9wLTAgei0xMCBoLThcIixcbiAgICAgICAgICBcImJnLVtsaW5lYXItZ3JhZGllbnQodG9fYm90dG9tLHZhcigtLWNvbG9yLWJhY2tncm91bmQpLHRyYW5zcGFyZW50KV1cIixcbiAgICAgICAgICBcImdyb3VwLWRhdGEtW3ZhcmlhbnQ9bXV0ZWRdL3JlYXNvbmluZy1yb290OmJnLVtsaW5lYXItZ3JhZGllbnQodG9fYm90dG9tLGhzbCh2YXIoLS1tdXRlZCkvMC41KSx0cmFuc3BhcmVudCldXCIsXG4gICAgICAgICAgXCJmYWRlLWluLTAgYW5pbWF0ZS1pblwiLFxuICAgICAgICAgIFwiZHVyYXRpb24tKC0tYW5pbWF0aW9uLWR1cmF0aW9uKVwiLFxuICAgICAgICAgIGNsYXNzTmFtZSxcbiAgICAgICAgKX1cbiAgICAgICAgey4uLnByb3BzfVxuICAgICAgLz5cbiAgICApO1xuICB9XG5cbiAgcmV0dXJuIChcbiAgICA8ZGl2XG4gICAgICBkYXRhLXNsb3Q9XCJyZWFzb25pbmctZmFkZVwiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcImF1aS1yZWFzb25pbmctZmFkZSBwb2ludGVyLWV2ZW50cy1ub25lIGFic29sdXRlIGluc2V0LXgtMCBib3R0b20tMCB6LTEwIGgtOFwiLFxuICAgICAgICBcImJnLVtsaW5lYXItZ3JhZGllbnQodG9fdG9wLHZhcigtLWNvbG9yLWJhY2tncm91bmQpLHRyYW5zcGFyZW50KV1cIixcbiAgICAgICAgXCJncm91cC1kYXRhLVt2YXJpYW50PW11dGVkXS9yZWFzb25pbmctcm9vdDpiZy1bbGluZWFyLWdyYWRpZW50KHRvX3RvcCxoc2wodmFyKC0tbXV0ZWQpLzAuNSksdHJhbnNwYXJlbnQpXVwiLFxuICAgICAgICBcImZhZGUtaW4tMCBhbmltYXRlLWluXCIsXG4gICAgICAgIFwiZ3JvdXAtZGF0YS1bc3RhdGU9b3Blbl0vY29sbGFwc2libGUtY29udGVudDphbmltYXRlLW91dFwiLFxuICAgICAgICBcImdyb3VwLWRhdGEtW3N0YXRlPW9wZW5dL2NvbGxhcHNpYmxlLWNvbnRlbnQ6ZmFkZS1vdXQtMFwiLFxuICAgICAgICBcImdyb3VwLWRhdGEtW3N0YXRlPW9wZW5dL2NvbGxhcHNpYmxlLWNvbnRlbnQ6ZGVsYXktW2NhbGModmFyKC0tYW5pbWF0aW9uLWR1cmF0aW9uKSowLjc1KV1cIixcbiAgICAgICAgXCJncm91cC1kYXRhLVtzdGF0ZT1vcGVuXS9jb2xsYXBzaWJsZS1jb250ZW50OmZpbGwtbW9kZS1mb3J3YXJkc1wiLFxuICAgICAgICBcImR1cmF0aW9uLSgtLWFuaW1hdGlvbi1kdXJhdGlvbilcIixcbiAgICAgICAgXCJncm91cC1kYXRhLVtzdGF0ZT1vcGVuXS9jb2xsYXBzaWJsZS1jb250ZW50OmR1cmF0aW9uLSgtLWFuaW1hdGlvbi1kdXJhdGlvbilcIixcbiAgICAgICAgY2xhc3NOYW1lLFxuICAgICAgKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApO1xufVxuXG5mdW5jdGlvbiBSZWFzb25pbmdUcmlnZ2VyKHtcbiAgYWN0aXZlLFxuICBkdXJhdGlvbixcbiAgY2xhc3NOYW1lLFxuICAuLi5wcm9wc1xufTogUmVhY3QuQ29tcG9uZW50UHJvcHM8dHlwZW9mIENvbGxhcHNpYmxlVHJpZ2dlcj4gJiB7XG4gIGFjdGl2ZT86IGJvb2xlYW47XG4gIGR1cmF0aW9uPzogbnVtYmVyO1xufSkge1xuICBjb25zdCBkdXJhdGlvblRleHQgPSBkdXJhdGlvbiA/IGAgKCR7ZHVyYXRpb259cylgIDogXCJcIjtcblxuICByZXR1cm4gKFxuICAgIDxDb2xsYXBzaWJsZVRyaWdnZXJcbiAgICAgIGRhdGEtc2xvdD1cInJlYXNvbmluZy10cmlnZ2VyXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwiYXVpLXJlYXNvbmluZy10cmlnZ2VyIGdyb3VwL3RyaWdnZXIgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kIGhvdmVyOnRleHQtZm9yZWdyb3VuZCBmbGV4IG1heC13LVs3NSVdIGl0ZW1zLWNlbnRlciBnYXAtMiBweS0xIHRleHQtc20gdHJhbnNpdGlvbi1jb2xvcnNcIixcbiAgICAgICAgY2xhc3NOYW1lLFxuICAgICAgKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICA+XG4gICAgICA8QnJhaW5JY29uXG4gICAgICAgIGRhdGEtc2xvdD1cInJlYXNvbmluZy10cmlnZ2VyLWljb25cIlxuICAgICAgICBjbGFzc05hbWU9XCJhdWktcmVhc29uaW5nLXRyaWdnZXItaWNvbiBzaXplLTQgc2hyaW5rLTBcIlxuICAgICAgLz5cbiAgICAgIDxzcGFuXG4gICAgICAgIGRhdGEtc2xvdD1cInJlYXNvbmluZy10cmlnZ2VyLWxhYmVsXCJcbiAgICAgICAgY2xhc3NOYW1lPVwiYXVpLXJlYXNvbmluZy10cmlnZ2VyLWxhYmVsLXdyYXBwZXIgcmVsYXRpdmUgaW5saW5lLWJsb2NrIGxlYWRpbmctbm9uZVwiXG4gICAgICA+XG4gICAgICAgIDxzcGFuPlJlYXNvbmluZ3tkdXJhdGlvblRleHR9PC9zcGFuPlxuICAgICAgICB7YWN0aXZlID8gKFxuICAgICAgICAgIDxzcGFuXG4gICAgICAgICAgICBhcmlhLWhpZGRlblxuICAgICAgICAgICAgZGF0YS1zbG90PVwicmVhc29uaW5nLXRyaWdnZXItc2hpbW1lclwiXG4gICAgICAgICAgICBjbGFzc05hbWU9XCJhdWktcmVhc29uaW5nLXRyaWdnZXItc2hpbW1lciBzaGltbWVyIHBvaW50ZXItZXZlbnRzLW5vbmUgYWJzb2x1dGUgaW5zZXQtMCBtb3Rpb24tcmVkdWNlOmFuaW1hdGUtbm9uZVwiXG4gICAgICAgICAgPlxuICAgICAgICAgICAgUmVhc29uaW5ne2R1cmF0aW9uVGV4dH1cbiAgICAgICAgICA8L3NwYW4+XG4gICAgICAgICkgOiBudWxsfVxuICAgICAgPC9zcGFuPlxuICAgICAgPENoZXZyb25Eb3duSWNvblxuICAgICAgICBkYXRhLXNsb3Q9XCJyZWFzb25pbmctdHJpZ2dlci1jaGV2cm9uXCJcbiAgICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgICBcImF1aS1yZWFzb25pbmctdHJpZ2dlci1jaGV2cm9uIG10LTAuNSBzaXplLTQgc2hyaW5rLTBcIixcbiAgICAgICAgICBcInRyYW5zaXRpb24tdHJhbnNmb3JtIGR1cmF0aW9uLSgtLWFuaW1hdGlvbi1kdXJhdGlvbikgZWFzZS1vdXRcIixcbiAgICAgICAgICBcImdyb3VwLWRhdGEtW3N0YXRlPWNsb3NlZF0vdHJpZ2dlcjotcm90YXRlLTkwXCIsXG4gICAgICAgICAgXCJncm91cC1kYXRhLVtzdGF0ZT1vcGVuXS90cmlnZ2VyOnJvdGF0ZS0wXCIsXG4gICAgICAgICl9XG4gICAgICAvPlxuICAgIDwvQ29sbGFwc2libGVUcmlnZ2VyPlxuICApO1xufVxuXG5mdW5jdGlvbiBSZWFzb25pbmdDb250ZW50KHtcbiAgY2xhc3NOYW1lLFxuICBjaGlsZHJlbixcbiAgLi4ucHJvcHNcbn06IFJlYWN0LkNvbXBvbmVudFByb3BzPHR5cGVvZiBDb2xsYXBzaWJsZUNvbnRlbnQ+KSB7XG4gIGNvbnN0IGlzUHJldmlldyA9IHVzZUNvbnRleHQoUmVhc29uaW5nUHJldmlld0NvbnRleHQpO1xuXG4gIHJldHVybiAoXG4gICAgPENvbGxhcHNpYmxlQ29udGVudFxuICAgICAgZGF0YS1zbG90PVwicmVhc29uaW5nLWNvbnRlbnRcIlxuICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgXCJhdWktcmVhc29uaW5nLWNvbnRlbnQgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kIHJlbGF0aXZlIG92ZXJmbG93LWhpZGRlbiB0ZXh0LXNtIG91dGxpbmUtbm9uZVwiLFxuICAgICAgICBcImdyb3VwL2NvbGxhcHNpYmxlLWNvbnRlbnQgZWFzZS1vdXRcIixcbiAgICAgICAgXCJkYXRhLVtzdGF0ZT1jbG9zZWRdOmFuaW1hdGUtY29sbGFwc2libGUtdXBcIixcbiAgICAgICAgXCJkYXRhLVtzdGF0ZT1vcGVuXTphbmltYXRlLWNvbGxhcHNpYmxlLWRvd25cIixcbiAgICAgICAgXCJkYXRhLVtzdGF0ZT1jbG9zZWRdOmZpbGwtbW9kZS1mb3J3YXJkc1wiLFxuICAgICAgICBcImRhdGEtW3N0YXRlPWNsb3NlZF06cG9pbnRlci1ldmVudHMtbm9uZVwiLFxuICAgICAgICBcImRhdGEtW3N0YXRlPW9wZW5dOmR1cmF0aW9uLSgtLWFuaW1hdGlvbi1kdXJhdGlvbilcIixcbiAgICAgICAgXCJkYXRhLVtzdGF0ZT1jbG9zZWRdOmR1cmF0aW9uLSgtLWFuaW1hdGlvbi1kdXJhdGlvbilcIixcbiAgICAgICAgY2xhc3NOYW1lLFxuICAgICAgKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICA+XG4gICAgICB7aXNQcmV2aWV3ID8gPFJlYXNvbmluZ0ZhZGUgc2lkZT1cInRvcFwiIC8+IDogbnVsbH1cbiAgICAgIHtjaGlsZHJlbn1cbiAgICAgIDxSZWFzb25pbmdGYWRlIC8+XG4gICAgPC9Db2xsYXBzaWJsZUNvbnRlbnQ+XG4gICk7XG59XG5cbmZ1bmN0aW9uIFJlYXNvbmluZ1RleHQoe1xuICBjbGFzc05hbWUsXG4gIGNoaWxkcmVuLFxuICAuLi5wcm9wc1xufTogUmVhY3QuQ29tcG9uZW50UHJvcHM8XCJkaXZcIj4pIHtcbiAgY29uc3QgaXNQcmV2aWV3ID0gdXNlQ29udGV4dChSZWFzb25pbmdQcmV2aWV3Q29udGV4dCk7XG4gIGNvbnN0IHNjcm9sbFJlZiA9IHVzZVJlZjxIVE1MRGl2RWxlbWVudD4obnVsbCk7XG4gIGNvbnN0IGNvbnRlbnRSZWYgPSB1c2VSZWY8SFRNTERpdkVsZW1lbnQ+KG51bGwpO1xuXG4gIHVzZUVmZmVjdCgoKSA9PiB7XG4gICAgaWYgKCFpc1ByZXZpZXcpIHJldHVybjtcbiAgICBjb25zdCBzY3JvbGxFbCA9IHNjcm9sbFJlZi5jdXJyZW50O1xuICAgIGNvbnN0IGNvbnRlbnRFbCA9IGNvbnRlbnRSZWYuY3VycmVudDtcbiAgICBpZiAoIXNjcm9sbEVsIHx8ICFjb250ZW50RWwpIHJldHVybjtcbiAgICBjb25zdCBwaW4gPSAoKSA9PiB7XG4gICAgICBzY3JvbGxFbC5zY3JvbGxUb3AgPSBzY3JvbGxFbC5zY3JvbGxIZWlnaHQ7XG4gICAgfTtcbiAgICBwaW4oKTtcbiAgICBjb25zdCBvYnNlcnZlciA9IG5ldyBSZXNpemVPYnNlcnZlcihwaW4pO1xuICAgIG9ic2VydmVyLm9ic2VydmUoY29udGVudEVsKTtcbiAgICByZXR1cm4gKCkgPT4gb2JzZXJ2ZXIuZGlzY29ubmVjdCgpO1xuICB9LCBbaXNQcmV2aWV3XSk7XG5cbiAgcmV0dXJuIChcbiAgICA8ZGl2XG4gICAgICByZWY9e3Njcm9sbFJlZn1cbiAgICAgIGRhdGEtc2xvdD1cInJlYXNvbmluZy10ZXh0XCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwiYXVpLXJlYXNvbmluZy10ZXh0IHJlbGF0aXZlIHotMCBtYXgtaC02NCBvdmVyZmxvdy15LWF1dG8gcHMtNiBwdC0yIHBiLTIgbGVhZGluZy1yZWxheGVkXCIsXG4gICAgICAgIFwidHJhbnNmb3JtLWdwdSB0cmFuc2l0aW9uLVt0cmFuc2Zvcm0sb3BhY2l0eV1cIixcbiAgICAgICAgXCJncm91cC1kYXRhLVtzdGF0ZT1vcGVuXS9jb2xsYXBzaWJsZS1jb250ZW50OmFuaW1hdGUtaW5cIixcbiAgICAgICAgXCJncm91cC1kYXRhLVtzdGF0ZT1jbG9zZWRdL2NvbGxhcHNpYmxlLWNvbnRlbnQ6YW5pbWF0ZS1vdXRcIixcbiAgICAgICAgXCJncm91cC1kYXRhLVtzdGF0ZT1vcGVuXS9jb2xsYXBzaWJsZS1jb250ZW50OmZhZGUtaW4tMFwiLFxuICAgICAgICBcImdyb3VwLWRhdGEtW3N0YXRlPWNsb3NlZF0vY29sbGFwc2libGUtY29udGVudDpmYWRlLW91dC0wXCIsXG4gICAgICAgIFwiZ3JvdXAtZGF0YS1bc3RhdGU9b3Blbl0vY29sbGFwc2libGUtY29udGVudDpzbGlkZS1pbi1mcm9tLXRvcC00XCIsXG4gICAgICAgIFwiZ3JvdXAtZGF0YS1bc3RhdGU9Y2xvc2VkXS9jb2xsYXBzaWJsZS1jb250ZW50OnNsaWRlLW91dC10by10b3AtNFwiLFxuICAgICAgICBcImdyb3VwLWRhdGEtW3N0YXRlPW9wZW5dL2NvbGxhcHNpYmxlLWNvbnRlbnQ6ZHVyYXRpb24tKC0tYW5pbWF0aW9uLWR1cmF0aW9uKVwiLFxuICAgICAgICBcImdyb3VwLWRhdGEtW3N0YXRlPWNsb3NlZF0vY29sbGFwc2libGUtY29udGVudDpkdXJhdGlvbi0oLS1hbmltYXRpb24tZHVyYXRpb24pXCIsXG4gICAgICAgIGNsYXNzTmFtZSxcbiAgICAgICl9XG4gICAgICB7Li4ucHJvcHN9XG4gICAgPlxuICAgICAgPGRpdiByZWY9e2NvbnRlbnRSZWZ9IGNsYXNzTmFtZT1cImF1aS1yZWFzb25pbmctdGV4dC1jb250ZW50IHNwYWNlLXktNFwiPlxuICAgICAgICB7Y2hpbGRyZW59XG4gICAgICA8L2Rpdj5cbiAgICA8L2Rpdj5cbiAgKTtcbn1cblxuY29uc3QgUmVhc29uaW5nSW1wbDogUmVhc29uaW5nTWVzc2FnZVBhcnRDb21wb25lbnQgPSAoKSA9PiA8U3RyZWFtZG93blRleHQgLz47XG5cbmNvbnN0IFJlYXNvbmluZ0dyb3VwSW1wbDogUmVhc29uaW5nR3JvdXBDb21wb25lbnQgPSAoe1xuICBjaGlsZHJlbixcbiAgc3RhcnRJbmRleCxcbiAgZW5kSW5kZXgsXG59KSA9PiB7XG4gIGNvbnN0IGlzUmVhc29uaW5nU3RyZWFtaW5nID0gdXNlQXVpU3RhdGUoKHMpID0+IHtcbiAgICBpZiAocy5tZXNzYWdlLnN0YXR1cz8udHlwZSAhPT0gXCJydW5uaW5nXCIpIHJldHVybiBmYWxzZTtcbiAgICBjb25zdCBsYXN0SW5kZXggPSBzLm1lc3NhZ2UucGFydHMubGVuZ3RoIC0gMTtcbiAgICBpZiAobGFzdEluZGV4IDwgMCkgcmV0dXJuIGZhbHNlO1xuICAgIGNvbnN0IGxhc3RUeXBlID0gcy5tZXNzYWdlLnBhcnRzW2xhc3RJbmRleF0/LnR5cGU7XG4gICAgaWYgKGxhc3RUeXBlICE9PSBcInJlYXNvbmluZ1wiKSByZXR1cm4gZmFsc2U7XG4gICAgcmV0dXJuIGxhc3RJbmRleCA+PSBzdGFydEluZGV4ICYmIGxhc3RJbmRleCA8PSBlbmRJbmRleDtcbiAgfSk7XG5cbiAgcmV0dXJuIChcbiAgICA8UmVhc29uaW5nUm9vdCBzdHJlYW1pbmc9e2lzUmVhc29uaW5nU3RyZWFtaW5nfT5cbiAgICAgIDxSZWFzb25pbmdUcmlnZ2VyIGFjdGl2ZT17aXNSZWFzb25pbmdTdHJlYW1pbmd9IC8+XG4gICAgICA8UmVhc29uaW5nQ29udGVudCBhcmlhLWJ1c3k9e2lzUmVhc29uaW5nU3RyZWFtaW5nfT5cbiAgICAgICAgPFJlYXNvbmluZ1RleHQ+e2NoaWxkcmVufTwvUmVhc29uaW5nVGV4dD5cbiAgICAgIDwvUmVhc29uaW5nQ29udGVudD5cbiAgICA8L1JlYXNvbmluZ1Jvb3Q+XG4gICk7XG59O1xuXG5jb25zdCBSZWFzb25pbmcgPSBtZW1vKFxuICBSZWFzb25pbmdJbXBsLFxuKSBhcyB1bmtub3duIGFzIFJlYXNvbmluZ01lc3NhZ2VQYXJ0Q29tcG9uZW50ICYge1xuICBSb290OiB0eXBlb2YgUmVhc29uaW5nUm9vdDtcbiAgVHJpZ2dlcjogdHlwZW9mIFJlYXNvbmluZ1RyaWdnZXI7XG4gIENvbnRlbnQ6IHR5cGVvZiBSZWFzb25pbmdDb250ZW50O1xuICBUZXh0OiB0eXBlb2YgUmVhc29uaW5nVGV4dDtcbiAgRmFkZTogdHlwZW9mIFJlYXNvbmluZ0ZhZGU7XG59O1xuXG5SZWFzb25pbmcuZGlzcGxheU5hbWUgPSBcIlJlYXNvbmluZ1wiO1xuUmVhc29uaW5nLlJvb3QgPSBSZWFzb25pbmdSb290O1xuUmVhc29uaW5nLlRyaWdnZXIgPSBSZWFzb25pbmdUcmlnZ2VyO1xuUmVhc29uaW5nLkNvbnRlbnQgPSBSZWFzb25pbmdDb250ZW50O1xuUmVhc29uaW5nLlRleHQgPSBSZWFzb25pbmdUZXh0O1xuUmVhc29uaW5nLkZhZGUgPSBSZWFzb25pbmdGYWRlO1xuXG4vKipcbiAqIEBkZXByZWNhdGVkIFRoaXMgd3JhcHBlciB0YXJnZXRzIHRoZSBsZWdhY3kgYGNvbXBvbmVudHMuUmVhc29uaW5nR3JvdXBgXG4gKiBwcm9wIG9uIGA8TWVzc2FnZVByaW1pdGl2ZS5QYXJ0cz5gLiBVc2UgYDxNZXNzYWdlUHJpbWl0aXZlLkdyb3VwZWRQYXJ0cz5gXG4gKiB3aXRoIGEgYGdyb3VwQnlgIHJldHVybmluZyBgXCJncm91cC1yZWFzb25pbmdcImAgYW5kIGNvbXBvc2UgYFJlYXNvbmluZ1Jvb3RgXG4gKiAvIGBSZWFzb25pbmdUcmlnZ2VyYCAvIGBSZWFzb25pbmdDb250ZW50YCAvIGBSZWFzb25pbmdUZXh0YCBkaXJlY3RseS5cbiAqIFNlZSBgdGhyZWFkLnRzeGAgZm9yIGFuIGV4YW1wbGUuXG4gKi9cbmNvbnN0IFJlYXNvbmluZ0dyb3VwID0gbWVtbyhSZWFzb25pbmdHcm91cEltcGwpO1xuUmVhc29uaW5nR3JvdXAuZGlzcGxheU5hbWUgPSBcIlJlYXNvbmluZ0dyb3VwXCI7XG5cbmV4cG9ydCB7XG4gIFJlYXNvbmluZyxcbiAgUmVhc29uaW5nR3JvdXAsXG4gIFJlYXNvbmluZ1Jvb3QsXG4gIFJlYXNvbmluZ1RyaWdnZXIsXG4gIFJlYXNvbmluZ0NvbnRlbnQsXG4gIFJlYXNvbmluZ1RleHQsXG4gIFJlYXNvbmluZ0ZhZGUsXG4gIHJlYXNvbmluZ1ZhcmlhbnRzLFxufTtcbiJdfQ==