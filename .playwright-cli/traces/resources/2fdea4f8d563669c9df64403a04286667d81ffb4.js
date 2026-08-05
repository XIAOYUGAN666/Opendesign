import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/tools/ComposerToolBar.tsx");const useCallback = __vite__cjsImport0_react["useCallback"]; const useEffect = __vite__cjsImport0_react["useEffect"]; const useMemo = __vite__cjsImport0_react["useMemo"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport8_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { useAui, useAuiState } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { SearchIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { INITIAL_MODEL_ID, THREAD_WEB_SEARCH_KEY, agentRuntimeContextFromRunConfig, modelFromThreadCustom, modelRunConfig, webSearchEnabledFromRunConfig, webSearchEnabledFromThreadCustom } from "/src/assistant/modelCatalog.ts";
import { buttonInteractionClasses } from "/src/components/ui/button.tsx";
import { cn } from "/src/lib/utils.ts";
import { ApprovalModeSelector } from "/src/assistant/approval/ApprovalModeSelector.tsx";
import { useApprovalRuntime } from "/src/assistant/approval/ApprovalRuntimeProvider.tsx";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/tools/ComposerToolBar.tsx";
import __vite__cjsImport8_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$();
function toAssistantRunConfig(config) {
	return config;
}
function persistThreadWebSearch(api, threadId, enabled) {
	if (!threadId) return;
	const item = api.threads().item({ id: threadId });
	const state = item.getState();
	if (state.status === "new" || state.status === "deleted") return;
	const current = state.custom ?? {};
	if (current[THREAD_WEB_SEARCH_KEY] === enabled) return;
	void item.updateCustom({
		...current,
		[THREAD_WEB_SEARCH_KEY]: enabled
	});
}
export function ComposerToolBarView({ api, className, currentRunConfig, threadCustom, threadId, threadStatus, controlsLocked = false }) {
	_s();
	const restoredEnabled = useMemo(() => webSearchEnabledFromRunConfig(currentRunConfig) || webSearchEnabledFromThreadCustom(threadCustom), [currentRunConfig, threadCustom]);
	const [enabled, setEnabled] = useState(restoredEnabled);
	useEffect(() => {
		setEnabled(restoredEnabled);
	}, [
		restoredEnabled,
		threadId,
		threadStatus
	]);
	const applySearch = useCallback((nextEnabled) => {
		const context = agentRuntimeContextFromRunConfig(currentRunConfig);
		const model = context.model ?? modelFromThreadCustom(threadCustom) ?? INITIAL_MODEL_ID;
		api.thread().composer().setRunConfig(toAssistantRunConfig(modelRunConfig(model, context.reasoning_effort, nextEnabled, context.approval_mode)));
		setEnabled(nextEnabled);
		persistThreadWebSearch(api, threadId, nextEnabled);
	}, [
		api,
		currentRunConfig,
		threadCustom,
		threadId
	]);
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "composer-tool-bar",
		className: cn("flex min-h-7 min-w-0 items-center gap-1.5", className),
		children: [/* @__PURE__ */ _jsxDEV(ApprovalModeSelector, {}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 123,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("button", {
			"aria-label": enabled ? "关闭搜索" : "搜索",
			"aria-pressed": enabled,
			title: enabled ? "关闭搜索" : "搜索",
			type: "button",
			disabled: controlsLocked,
			onClick: () => applySearch(!enabled),
			className: cn(buttonInteractionClasses, "inline-flex size-7 shrink-0 items-center justify-center rounded-md text-muted-foreground hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring", enabled && "bg-accent text-accent-foreground"),
			children: /* @__PURE__ */ _jsxDEV(SearchIcon, {
				className: "size-4",
				"aria-hidden": "true"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 137,
				columnNumber: 9
			}, this)
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 124,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 119,
		columnNumber: 5
	}, this);
}
_s(ComposerToolBarView, "LRjvEM+BAZDP2X8SUjacjTJ1tp4=");
_c = ComposerToolBarView;
export function ComposerToolBar({ className }) {
	_s2();
	const api = useAui();
	const currentRunConfig = useAuiState((state) => state.composer.runConfig);
	const threadCustom = useAuiState((state) => state.threadListItem.custom);
	const threadId = useAuiState((state) => state.threads.mainThreadId);
	const threadStatus = useAuiState((state) => state.threadListItem.status);
	const { controlsLocked } = useApprovalRuntime();
	return /* @__PURE__ */ _jsxDEV(ComposerToolBarView, {
		api,
		className,
		currentRunConfig,
		threadCustom,
		threadId,
		threadStatus,
		controlsLocked
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 152,
		columnNumber: 5
	}, this);
}
_s2(ComposerToolBar, "jHV6LdAuEh9lEF+z4JntvgAejsQ=", false, function() {
	return [
		useAui,
		useAuiState,
		useAuiState,
		useAuiState,
		useAuiState,
		useApprovalRuntime
	];
});
_c2 = ComposerToolBar;
var _c, _c2;
$RefreshReg$(_c, "ComposerToolBarView");
$RefreshReg$(_c2, "ComposerToolBar");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/tools/ComposerToolBar.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/tools/ComposerToolBar.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/tools/ComposerToolBar.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/tools/ComposerToolBar.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxhQUFhLFdBQVcsU0FBUyxnQkFBZ0I7QUFDMUQsU0FBUyxRQUFRLG1CQUFtQjtBQUVwQyxTQUFTLGtCQUFrQjtBQUMzQixTQUNFLGtCQUNBLHVCQUNBLGtDQUNBLHVCQUNBLGdCQUNBLCtCQUNBLHdDQUNLO0FBQ1AsU0FBUyxnQ0FBZ0M7QUFDekMsU0FBUyxVQUFVO0FBQ25CLFNBQVMsNEJBQTRCO0FBQ3JDLFNBQVMsMEJBQTBCOzs7O0FBOEJuQyxTQUFTLHFCQUFxQixRQUErRDtDQUMzRixPQUFPO0FBQ1Q7QUFFQSxTQUFTLHVCQUNQLEtBQ0EsVUFDQSxTQUNBO0NBQ0EsSUFBSSxDQUFDLFVBQVU7Q0FFZixNQUFNLE9BQU8sSUFBSSxRQUFRLEVBQUUsS0FBSyxFQUFFLElBQUksU0FBUyxDQUFDO0NBQ2hELE1BQU0sUUFBUSxLQUFLLFNBQVM7Q0FDNUIsSUFBSSxNQUFNLFdBQVcsU0FBUyxNQUFNLFdBQVcsV0FBVztDQUUxRCxNQUFNLFVBQVUsTUFBTSxVQUFVLENBQUM7Q0FDakMsSUFBSSxRQUFRLDJCQUEyQixTQUFTO0NBQ2hELEtBQUssS0FBSyxhQUFhO0VBQUUsR0FBRztHQUFVLHdCQUF3QjtDQUFRLENBQUM7QUFDekU7QUFFQSxPQUFPLFNBQVMsb0JBQW9CLEVBQ2xDLEtBQ0EsV0FDQSxrQkFDQSxjQUNBLFVBQ0EsY0FDQSxpQkFBaUIsU0FRaEI7O0NBQ0QsTUFBTSxrQkFBa0IsY0FFcEIsOEJBQThCLGdCQUFnQixLQUM5QyxpQ0FBaUMsWUFBWSxHQUMvQyxDQUFDLGtCQUFrQixZQUFZLENBQ2pDO0NBQ0EsTUFBTSxDQUFDLFNBQVMsY0FBYyxTQUFTLGVBQWU7Q0FFdEQsZ0JBQWdCO0VBQ2QsV0FBVyxlQUFlO0NBQzVCLEdBQUc7RUFBQztFQUFpQjtFQUFVO0NBQVksQ0FBQztDQUU1QyxNQUFNLGNBQWMsYUFDakIsZ0JBQXlCO0VBQ3hCLE1BQU0sVUFBVSxpQ0FBaUMsZ0JBQWdCO0VBQ2pFLE1BQU0sUUFBUSxRQUFRLFNBQVMsc0JBQXNCLFlBQVksS0FBSztFQUN0RSxJQUNHLE9BQU8sRUFDUCxTQUFTLEVBQ1QsYUFDQyxxQkFDRSxlQUNFLE9BQ0EsUUFBUSxrQkFDUixhQUNBLFFBQVEsYUFDVixDQUNGLENBQ0Y7RUFDRixXQUFXLFdBQVc7RUFDdEIsdUJBQXVCLEtBQUssVUFBVSxXQUFXO0NBQ25ELEdBQ0E7RUFBQztFQUFLO0VBQWtCO0VBQWM7Q0FBUSxDQUNoRDtDQUVBLE9BQ0Usd0JBQUMsT0FBRDtFQUNFLGFBQVU7RUFDVixXQUFXLEdBQUcsNkNBQTZDLFNBQVM7WUFGdEUsQ0FJRSx3QkFBQyxzQkFBRCxDQUF1Qjs7OztZQUN2Qix3QkFBQyxVQUFEO0dBQ0UsY0FBWSxVQUFVLFNBQVM7R0FDL0IsZ0JBQWM7R0FDZCxPQUFPLFVBQVUsU0FBUztHQUMxQixNQUFLO0dBQ0wsVUFBVTtHQUNWLGVBQWUsWUFBWSxDQUFDLE9BQU87R0FDbkMsV0FBVyxHQUNULDBCQUNBLGlOQUNBLFdBQVcsa0NBQ2I7YUFFQSx3QkFBQyxZQUFEO0lBQVksV0FBVTtJQUFTLGVBQVk7R0FBUTs7Ozs7RUFDN0M7Ozs7VUFDTDs7Ozs7O0FBRVQ7OztBQUVBLE9BQU8sU0FBUyxnQkFBZ0IsRUFBRSxhQUFtQzs7Q0FDbkUsTUFBTSxNQUFNLE9BQU87Q0FDbkIsTUFBTSxtQkFBbUIsYUFBYSxVQUFVLE1BQU0sU0FBUyxTQUFTO0NBQ3hFLE1BQU0sZUFBZSxhQUFhLFVBQVUsTUFBTSxlQUFlLE1BQU07Q0FDdkUsTUFBTSxXQUFXLGFBQWEsVUFBVSxNQUFNLFFBQVEsWUFBWTtDQUNsRSxNQUFNLGVBQWUsYUFBYSxVQUFVLE1BQU0sZUFBZSxNQUFNO0NBQ3ZFLE1BQU0sRUFBRSxtQkFBbUIsbUJBQW1CO0NBRTlDLE9BQ0Usd0JBQUMscUJBQUQ7RUFDTztFQUNNO0VBQ087RUFDSjtFQUNKO0VBQ0k7RUFDRTtDQUNqQjs7Ozs7QUFFTCIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJDb21wb3NlclRvb2xCYXIudHN4Il0sInZlcnNpb24iOjMsInNvdXJjZXNDb250ZW50IjpbImltcG9ydCB7IHVzZUNhbGxiYWNrLCB1c2VFZmZlY3QsIHVzZU1lbW8sIHVzZVN0YXRlIH0gZnJvbSBcInJlYWN0XCI7XG5pbXBvcnQgeyB1c2VBdWksIHVzZUF1aVN0YXRlIH0gZnJvbSBcIkBhc3Npc3RhbnQtdWkvcmVhY3RcIjtcbmltcG9ydCB0eXBlIHsgQXNzaXN0YW50Q2xpZW50IH0gZnJvbSBcIkBhc3Npc3RhbnQtdWkvcmVhY3RcIjtcbmltcG9ydCB7IFNlYXJjaEljb24gfSBmcm9tIFwibHVjaWRlLXJlYWN0XCI7XG5pbXBvcnQge1xuICBJTklUSUFMX01PREVMX0lELFxuICBUSFJFQURfV0VCX1NFQVJDSF9LRVksXG4gIGFnZW50UnVudGltZUNvbnRleHRGcm9tUnVuQ29uZmlnLFxuICBtb2RlbEZyb21UaHJlYWRDdXN0b20sXG4gIG1vZGVsUnVuQ29uZmlnLFxuICB3ZWJTZWFyY2hFbmFibGVkRnJvbVJ1bkNvbmZpZyxcbiAgd2ViU2VhcmNoRW5hYmxlZEZyb21UaHJlYWRDdXN0b20sXG59IGZyb20gXCJAL2Fzc2lzdGFudC9tb2RlbENhdGFsb2dcIjtcbmltcG9ydCB7IGJ1dHRvbkludGVyYWN0aW9uQ2xhc3NlcyB9IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvYnV0dG9uXCI7XG5pbXBvcnQgeyBjbiB9IGZyb20gXCJAL2xpYi91dGlsc1wiO1xuaW1wb3J0IHsgQXBwcm92YWxNb2RlU2VsZWN0b3IgfSBmcm9tIFwiQC9hc3Npc3RhbnQvYXBwcm92YWwvQXBwcm92YWxNb2RlU2VsZWN0b3JcIjtcbmltcG9ydCB7IHVzZUFwcHJvdmFsUnVudGltZSB9IGZyb20gXCJAL2Fzc2lzdGFudC9hcHByb3ZhbC9BcHByb3ZhbFJ1bnRpbWVQcm92aWRlclwiO1xuXG50eXBlIFRocmVhZFN0YXR1cyA9IFwibmV3XCIgfCBcInJlZ3VsYXJcIiB8IFwiYXJjaGl2ZWRcIiB8IFwiZGVsZXRlZFwiIHwgc3RyaW5nO1xudHlwZSBBc3Npc3RhbnRSdW5Db25maWcgPSBQYXJhbWV0ZXJzPFxuICBSZXR1cm5UeXBlPFJldHVyblR5cGU8QXNzaXN0YW50Q2xpZW50W1widGhyZWFkXCJdPltcImNvbXBvc2VyXCJdPltcInNldFJ1bkNvbmZpZ1wiXVxuPlswXTtcblxudHlwZSBUaHJlYWRUb29sQmFySXRlbVN0YXRlID0ge1xuICBjdXN0b20/OiBSZWNvcmQ8c3RyaW5nLCB1bmtub3duPjtcbiAgc3RhdHVzPzogVGhyZWFkU3RhdHVzO1xufTtcblxuZXhwb3J0IHR5cGUgQ29tcG9zZXJUb29sQmFyQXBpID0ge1xuICB0aHJlYWQoKToge1xuICAgIGNvbXBvc2VyKCk6IHtcbiAgICAgIHNldFJ1bkNvbmZpZyhjb25maWc6IEFzc2lzdGFudFJ1bkNvbmZpZyk6IHZvaWQ7XG4gICAgfTtcbiAgfTtcbiAgdGhyZWFkcygpOiB7XG4gICAgaXRlbShvcHRpb25zOiB7IGlkOiBzdHJpbmcgfSk6IHtcbiAgICAgIGdldFN0YXRlKCk6IFRocmVhZFRvb2xCYXJJdGVtU3RhdGU7XG4gICAgICB1cGRhdGVDdXN0b20oY3VzdG9tOiBSZWNvcmQ8c3RyaW5nLCB1bmtub3duPiB8IHVuZGVmaW5lZCk6IFByb21pc2U8dm9pZD4gfCB2b2lkO1xuICAgIH07XG4gIH07XG59O1xuXG50eXBlIENvbXBvc2VyVG9vbEJhclByb3BzID0ge1xuICBjbGFzc05hbWU/OiBzdHJpbmc7XG59O1xuXG5mdW5jdGlvbiB0b0Fzc2lzdGFudFJ1bkNvbmZpZyhjb25maWc6IFJldHVyblR5cGU8dHlwZW9mIG1vZGVsUnVuQ29uZmlnPik6IEFzc2lzdGFudFJ1bkNvbmZpZyB7XG4gIHJldHVybiBjb25maWcgYXMgdW5rbm93biBhcyBBc3Npc3RhbnRSdW5Db25maWc7XG59XG5cbmZ1bmN0aW9uIHBlcnNpc3RUaHJlYWRXZWJTZWFyY2goXG4gIGFwaTogQ29tcG9zZXJUb29sQmFyQXBpLFxuICB0aHJlYWRJZDogc3RyaW5nIHwgdW5kZWZpbmVkLFxuICBlbmFibGVkOiBib29sZWFuLFxuKSB7XG4gIGlmICghdGhyZWFkSWQpIHJldHVybjtcblxuICBjb25zdCBpdGVtID0gYXBpLnRocmVhZHMoKS5pdGVtKHsgaWQ6IHRocmVhZElkIH0pO1xuICBjb25zdCBzdGF0ZSA9IGl0ZW0uZ2V0U3RhdGUoKTtcbiAgaWYgKHN0YXRlLnN0YXR1cyA9PT0gXCJuZXdcIiB8fCBzdGF0ZS5zdGF0dXMgPT09IFwiZGVsZXRlZFwiKSByZXR1cm47XG5cbiAgY29uc3QgY3VycmVudCA9IHN0YXRlLmN1c3RvbSA/PyB7fTtcbiAgaWYgKGN1cnJlbnRbVEhSRUFEX1dFQl9TRUFSQ0hfS0VZXSA9PT0gZW5hYmxlZCkgcmV0dXJuO1xuICB2b2lkIGl0ZW0udXBkYXRlQ3VzdG9tKHsgLi4uY3VycmVudCwgW1RIUkVBRF9XRUJfU0VBUkNIX0tFWV06IGVuYWJsZWQgfSk7XG59XG5cbmV4cG9ydCBmdW5jdGlvbiBDb21wb3NlclRvb2xCYXJWaWV3KHtcbiAgYXBpLFxuICBjbGFzc05hbWUsXG4gIGN1cnJlbnRSdW5Db25maWcsXG4gIHRocmVhZEN1c3RvbSxcbiAgdGhyZWFkSWQsXG4gIHRocmVhZFN0YXR1cyxcbiAgY29udHJvbHNMb2NrZWQgPSBmYWxzZSxcbn06IENvbXBvc2VyVG9vbEJhclByb3BzICYge1xuICBhcGk6IENvbXBvc2VyVG9vbEJhckFwaTtcbiAgY3VycmVudFJ1bkNvbmZpZzogdW5rbm93bjtcbiAgdGhyZWFkQ3VzdG9tOiBSZWNvcmQ8c3RyaW5nLCB1bmtub3duPiB8IHVuZGVmaW5lZDtcbiAgdGhyZWFkSWQ6IHN0cmluZyB8IHVuZGVmaW5lZDtcbiAgdGhyZWFkU3RhdHVzOiBUaHJlYWRTdGF0dXM7XG4gIGNvbnRyb2xzTG9ja2VkPzogYm9vbGVhbjtcbn0pIHtcbiAgY29uc3QgcmVzdG9yZWRFbmFibGVkID0gdXNlTWVtbyhcbiAgICAoKSA9PlxuICAgICAgd2ViU2VhcmNoRW5hYmxlZEZyb21SdW5Db25maWcoY3VycmVudFJ1bkNvbmZpZykgfHxcbiAgICAgIHdlYlNlYXJjaEVuYWJsZWRGcm9tVGhyZWFkQ3VzdG9tKHRocmVhZEN1c3RvbSksXG4gICAgW2N1cnJlbnRSdW5Db25maWcsIHRocmVhZEN1c3RvbV0sXG4gICk7XG4gIGNvbnN0IFtlbmFibGVkLCBzZXRFbmFibGVkXSA9IHVzZVN0YXRlKHJlc3RvcmVkRW5hYmxlZCk7XG5cbiAgdXNlRWZmZWN0KCgpID0+IHtcbiAgICBzZXRFbmFibGVkKHJlc3RvcmVkRW5hYmxlZCk7XG4gIH0sIFtyZXN0b3JlZEVuYWJsZWQsIHRocmVhZElkLCB0aHJlYWRTdGF0dXNdKTtcblxuICBjb25zdCBhcHBseVNlYXJjaCA9IHVzZUNhbGxiYWNrKFxuICAgIChuZXh0RW5hYmxlZDogYm9vbGVhbikgPT4ge1xuICAgICAgY29uc3QgY29udGV4dCA9IGFnZW50UnVudGltZUNvbnRleHRGcm9tUnVuQ29uZmlnKGN1cnJlbnRSdW5Db25maWcpO1xuICAgICAgY29uc3QgbW9kZWwgPSBjb250ZXh0Lm1vZGVsID8/IG1vZGVsRnJvbVRocmVhZEN1c3RvbSh0aHJlYWRDdXN0b20pID8/IElOSVRJQUxfTU9ERUxfSUQ7XG4gICAgICBhcGlcbiAgICAgICAgLnRocmVhZCgpXG4gICAgICAgIC5jb21wb3NlcigpXG4gICAgICAgIC5zZXRSdW5Db25maWcoXG4gICAgICAgICAgdG9Bc3Npc3RhbnRSdW5Db25maWcoXG4gICAgICAgICAgICBtb2RlbFJ1bkNvbmZpZyhcbiAgICAgICAgICAgICAgbW9kZWwsXG4gICAgICAgICAgICAgIGNvbnRleHQucmVhc29uaW5nX2VmZm9ydCxcbiAgICAgICAgICAgICAgbmV4dEVuYWJsZWQsXG4gICAgICAgICAgICAgIGNvbnRleHQuYXBwcm92YWxfbW9kZSxcbiAgICAgICAgICAgICksXG4gICAgICAgICAgKSxcbiAgICAgICAgKTtcbiAgICAgIHNldEVuYWJsZWQobmV4dEVuYWJsZWQpO1xuICAgICAgcGVyc2lzdFRocmVhZFdlYlNlYXJjaChhcGksIHRocmVhZElkLCBuZXh0RW5hYmxlZCk7XG4gICAgfSxcbiAgICBbYXBpLCBjdXJyZW50UnVuQ29uZmlnLCB0aHJlYWRDdXN0b20sIHRocmVhZElkXSxcbiAgKTtcblxuICByZXR1cm4gKFxuICAgIDxkaXZcbiAgICAgIGRhdGEtc2xvdD1cImNvbXBvc2VyLXRvb2wtYmFyXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXCJmbGV4IG1pbi1oLTcgbWluLXctMCBpdGVtcy1jZW50ZXIgZ2FwLTEuNVwiLCBjbGFzc05hbWUpfVxuICAgID5cbiAgICAgIDxBcHByb3ZhbE1vZGVTZWxlY3RvciAvPlxuICAgICAgPGJ1dHRvblxuICAgICAgICBhcmlhLWxhYmVsPXtlbmFibGVkID8gXCLlhbPpl63mkJzntKJcIiA6IFwi5pCc57SiXCJ9XG4gICAgICAgIGFyaWEtcHJlc3NlZD17ZW5hYmxlZH1cbiAgICAgICAgdGl0bGU9e2VuYWJsZWQgPyBcIuWFs+mXreaQnOe0olwiIDogXCLmkJzntKJcIn1cbiAgICAgICAgdHlwZT1cImJ1dHRvblwiXG4gICAgICAgIGRpc2FibGVkPXtjb250cm9sc0xvY2tlZH1cbiAgICAgICAgb25DbGljaz17KCkgPT4gYXBwbHlTZWFyY2goIWVuYWJsZWQpfVxuICAgICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICAgIGJ1dHRvbkludGVyYWN0aW9uQ2xhc3NlcyxcbiAgICAgICAgICBcImlubGluZS1mbGV4IHNpemUtNyBzaHJpbmstMCBpdGVtcy1jZW50ZXIganVzdGlmeS1jZW50ZXIgcm91bmRlZC1tZCB0ZXh0LW11dGVkLWZvcmVncm91bmQgaG92ZXI6YmctYWNjZW50IGhvdmVyOnRleHQtYWNjZW50LWZvcmVncm91bmQgZm9jdXMtdmlzaWJsZTpvdXRsaW5lLW5vbmUgZm9jdXMtdmlzaWJsZTpyaW5nLTIgZm9jdXMtdmlzaWJsZTpyaW5nLXJpbmdcIixcbiAgICAgICAgICBlbmFibGVkICYmIFwiYmctYWNjZW50IHRleHQtYWNjZW50LWZvcmVncm91bmRcIixcbiAgICAgICAgKX1cbiAgICAgID5cbiAgICAgICAgPFNlYXJjaEljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgYXJpYS1oaWRkZW49XCJ0cnVlXCIgLz5cbiAgICAgIDwvYnV0dG9uPlxuICAgIDwvZGl2PlxuICApO1xufVxuXG5leHBvcnQgZnVuY3Rpb24gQ29tcG9zZXJUb29sQmFyKHsgY2xhc3NOYW1lIH06IENvbXBvc2VyVG9vbEJhclByb3BzKSB7XG4gIGNvbnN0IGFwaSA9IHVzZUF1aSgpO1xuICBjb25zdCBjdXJyZW50UnVuQ29uZmlnID0gdXNlQXVpU3RhdGUoKHN0YXRlKSA9PiBzdGF0ZS5jb21wb3Nlci5ydW5Db25maWcpO1xuICBjb25zdCB0aHJlYWRDdXN0b20gPSB1c2VBdWlTdGF0ZSgoc3RhdGUpID0+IHN0YXRlLnRocmVhZExpc3RJdGVtLmN1c3RvbSk7XG4gIGNvbnN0IHRocmVhZElkID0gdXNlQXVpU3RhdGUoKHN0YXRlKSA9PiBzdGF0ZS50aHJlYWRzLm1haW5UaHJlYWRJZCk7XG4gIGNvbnN0IHRocmVhZFN0YXR1cyA9IHVzZUF1aVN0YXRlKChzdGF0ZSkgPT4gc3RhdGUudGhyZWFkTGlzdEl0ZW0uc3RhdHVzKTtcbiAgY29uc3QgeyBjb250cm9sc0xvY2tlZCB9ID0gdXNlQXBwcm92YWxSdW50aW1lKCk7XG5cbiAgcmV0dXJuIChcbiAgICA8Q29tcG9zZXJUb29sQmFyVmlld1xuICAgICAgYXBpPXthcGl9XG4gICAgICBjbGFzc05hbWU9e2NsYXNzTmFtZX1cbiAgICAgIGN1cnJlbnRSdW5Db25maWc9e2N1cnJlbnRSdW5Db25maWd9XG4gICAgICB0aHJlYWRDdXN0b209e3RocmVhZEN1c3RvbX1cbiAgICAgIHRocmVhZElkPXt0aHJlYWRJZH1cbiAgICAgIHRocmVhZFN0YXR1cz17dGhyZWFkU3RhdHVzfVxuICAgICAgY29udHJvbHNMb2NrZWQ9e2NvbnRyb2xzTG9ja2VkfVxuICAgIC8+XG4gICk7XG59XG4iXX0=