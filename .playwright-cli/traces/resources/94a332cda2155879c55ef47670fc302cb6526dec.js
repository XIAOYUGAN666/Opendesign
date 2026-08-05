import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/approval/ApprovalModeSelector.tsx");const useState = __vite__cjsImport1_react["useState"];const _jsxDEV = __vite__cjsImport6_react_jsxDevRuntime["jsxDEV"];import { ChevronDownIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import __vite__cjsImport1_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "/src/components/ui/dropdown-menu.tsx";
import { buttonInteractionClasses } from "/src/components/ui/button.tsx";
import { cn } from "/src/lib/utils.ts";
import { useApprovalRuntime } from "/src/assistant/approval/ApprovalRuntimeProvider.tsx";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ApprovalModeSelector.tsx";
import __vite__cjsImport6_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
export const MODE_OPTIONS = [
	{
		value: "manual",
		label: "Manual",
		description: "Ask before tools that are not already allowed."
	},
	{
		value: "auto",
		label: "Auto",
		description: "Review tool calls automatically and ask when needed."
	},
	{
		value: "skip",
		label: "Skip",
		description: "Skip ordinary approval checks for this task."
	}
];
function labelFor(mode, autoDegraded) {
	const label = MODE_OPTIONS.find((option) => option.value === mode)?.label ?? "Auto";
	return mode === "auto" && autoDegraded ? "Auto · Approval required" : label;
}
export function ApprovalModeSelectorView({ mode, autoDegraded, disabled = false, onModeChange }) {
	const label = labelFor(mode, autoDegraded);
	return /* @__PURE__ */ _jsxDEV(DropdownMenu, { children: [/* @__PURE__ */ _jsxDEV(DropdownMenuTrigger, {
		"aria-label": `审批模式：${label}`,
		disabled,
		type: "button",
		className: cn(buttonInteractionClasses, "inline-flex h-7 shrink-0 items-center gap-1 rounded-md px-2 text-xs text-muted-foreground hover:bg-accent hover:text-accent-foreground disabled:pointer-events-none disabled:opacity-50"),
		children: [label, /* @__PURE__ */ _jsxDEV(ChevronDownIcon, {
			"aria-hidden": "true",
			className: "size-3.5"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 66,
			columnNumber: 9
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 56,
		columnNumber: 7
	}, this), /* @__PURE__ */ _jsxDEV(DropdownMenuContent, {
		align: "start",
		className: "w-72 p-1",
		children: MODE_OPTIONS.map((option) => /* @__PURE__ */ _jsxDEV(DropdownMenuItem, {
			onClick: () => onModeChange(option.value),
			className: "flex-col items-start gap-0.5 px-2 py-1.5",
			children: [/* @__PURE__ */ _jsxDEV("span", {
				className: "font-medium",
				children: option.label
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 75,
				columnNumber: 13
			}, this), /* @__PURE__ */ _jsxDEV("span", {
				className: "text-muted-foreground text-xs",
				children: option.description
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 76,
				columnNumber: 13
			}, this)]
		}, option.value, true, {
			fileName: _jsxFileName,
			lineNumber: 70,
			columnNumber: 11
		}, this))
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 68,
		columnNumber: 7
	}, this)] }, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 55,
		columnNumber: 5
	}, this);
}
_c = ApprovalModeSelectorView;
export function ApprovalModeSelector() {
	_s();
	const approval = useApprovalRuntime();
	const [selectionError, setSelectionError] = useState();
	const handleModeChange = (nextMode) => {
		if (nextMode === approval.mode) return;
		setSelectionError(undefined);
		void approval.setMode(nextMode).then((saved) => {
			if (!saved) setSelectionError("审批模式未能保存。请重试。");
		});
	};
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "relative",
		children: [/* @__PURE__ */ _jsxDEV(ApprovalModeSelectorView, {
			autoDegraded: approval.autoDegraded,
			disabled: approval.controlsLocked || approval.isMutating,
			mode: approval.mode,
			onModeChange: handleModeChange
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 100,
			columnNumber: 7
		}, this), selectionError && /* @__PURE__ */ _jsxDEV("span", {
			className: "sr-only",
			role: "status",
			children: selectionError
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 107,
			columnNumber: 9
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 99,
		columnNumber: 5
	}, this);
}
_s(ApprovalModeSelector, "48KOHdRhWQuytRSdBt1g/Qj5Bx8=", false, function() {
	return [useApprovalRuntime];
});
_c2 = ApprovalModeSelector;
var _c, _c2;
$RefreshReg$(_c, "ApprovalModeSelectorView");
$RefreshReg$(_c2, "ApprovalModeSelector");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/approval/ApprovalModeSelector.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ApprovalModeSelector.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ApprovalModeSelector.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ApprovalModeSelector.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyx1QkFBdUI7QUFDaEMsU0FBUyxnQkFBZ0I7QUFDekIsU0FDRSxjQUNBLHFCQUNBLGtCQUNBLDJCQUNLO0FBQ1AsU0FBUyxnQ0FBZ0M7QUFDekMsU0FBUyxVQUFVO0FBQ25CLFNBQVMsMEJBQTBCOzs7O0FBR25DLE9BQU8sTUFBTSxlQUFlO0NBQzFCO0VBQ0UsT0FBTztFQUNQLE9BQU87RUFDUCxhQUFhO0NBQ2Y7Q0FDQTtFQUNFLE9BQU87RUFDUCxPQUFPO0VBQ1AsYUFBYTtDQUNmO0NBQ0E7RUFDRSxPQUFPO0VBQ1AsT0FBTztFQUNQLGFBQWE7Q0FDZjtBQUNGO0FBTUEsU0FBUyxTQUFTLE1BQW9CLGNBQStCO0NBQ25FLE1BQU0sUUFBUSxhQUFhLE1BQU0sV0FBVyxPQUFPLFVBQVUsSUFBSSxHQUFHLFNBQVM7Q0FDN0UsT0FBTyxTQUFTLFVBQVUsZUFBZSw2QkFBNkI7QUFDeEU7QUFFQSxPQUFPLFNBQVMseUJBQXlCLEVBQ3ZDLE1BQ0EsY0FDQSxXQUFXLE9BQ1gsZ0JBTUM7Q0FDRCxNQUFNLFFBQVEsU0FBUyxNQUFNLFlBQVk7Q0FFekMsT0FDRSx3QkFBQyxjQUFELGFBQ0Usd0JBQUMscUJBQUQ7RUFDRSxjQUFZLFFBQVE7RUFDVjtFQUNWLE1BQUs7RUFDTCxXQUFXLEdBQ1QsMEJBQ0EseUxBQ0Y7WUFQRixDQVNHLE9BQ0Qsd0JBQUMsaUJBQUQ7R0FBaUIsZUFBWTtHQUFPLFdBQVU7RUFBWTs7OztVQUN2Qzs7Ozs7V0FDckIsd0JBQUMscUJBQUQ7RUFBcUIsT0FBTTtFQUFRLFdBQVU7WUFDMUMsYUFBYSxLQUFLLFdBQ2pCLHdCQUFDLGtCQUFEO0dBRUUsZUFBZSxhQUFhLE9BQU8sS0FBSztHQUN4QyxXQUFVO2FBSFosQ0FLRSx3QkFBQyxRQUFEO0lBQU0sV0FBVTtjQUFlLE9BQU87R0FBWTs7OzthQUNsRCx3QkFBQyxRQUFEO0lBQU0sV0FBVTtjQUNiLE9BQU87R0FDSjs7OztXQUNVO0tBUlgsT0FBTzs7OztTQVFJLENBQ25CO0NBQ2tCOzs7O1NBQ1Q7Ozs7O0FBRWxCOztBQUVBLE9BQU8sU0FBUyx1QkFBdUI7O0NBQ3JDLE1BQU0sV0FBVyxtQkFBbUI7Q0FDcEMsTUFBTSxDQUFDLGdCQUFnQixxQkFBcUIsU0FBNkI7Q0FFekUsTUFBTSxvQkFBb0IsYUFBMkI7RUFDbkQsSUFBSSxhQUFhLFNBQVMsTUFBTTtFQUNoQyxrQkFBa0IsU0FBUztFQUMzQixLQUFLLFNBQVMsUUFBUSxRQUFRLEVBQUUsTUFBTSxVQUFVO0dBQzlDLElBQUksQ0FBQyxPQUFPLGtCQUFrQixlQUFlO0VBQy9DLENBQUM7Q0FDSDtDQUVBLE9BQ0Usd0JBQUMsT0FBRDtFQUFLLFdBQVU7WUFBZixDQUNFLHdCQUFDLDBCQUFEO0dBQ0UsY0FBYyxTQUFTO0dBQ3ZCLFVBQVUsU0FBUyxrQkFBa0IsU0FBUztHQUM5QyxNQUFNLFNBQVM7R0FDZixjQUFjO0VBQ2Y7Ozs7WUFDQSxrQkFDQyx3QkFBQyxRQUFEO0dBQU0sV0FBVTtHQUFVLE1BQUs7YUFDNUI7RUFDRzs7OztVQUVMOzs7Ozs7QUFFVCIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJBcHByb3ZhbE1vZGVTZWxlY3Rvci50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHsgQ2hldnJvbkRvd25JY29uIH0gZnJvbSBcImx1Y2lkZS1yZWFjdFwiO1xuaW1wb3J0IHsgdXNlU3RhdGUgfSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB7XG4gIERyb3Bkb3duTWVudSxcbiAgRHJvcGRvd25NZW51Q29udGVudCxcbiAgRHJvcGRvd25NZW51SXRlbSxcbiAgRHJvcGRvd25NZW51VHJpZ2dlcixcbn0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9kcm9wZG93bi1tZW51XCI7XG5pbXBvcnQgeyBidXR0b25JbnRlcmFjdGlvbkNsYXNzZXMgfSBmcm9tIFwiQC9jb21wb25lbnRzL3VpL2J1dHRvblwiO1xuaW1wb3J0IHsgY24gfSBmcm9tIFwiQC9saWIvdXRpbHNcIjtcbmltcG9ydCB7IHVzZUFwcHJvdmFsUnVudGltZSB9IGZyb20gXCIuL0FwcHJvdmFsUnVudGltZVByb3ZpZGVyXCI7XG5pbXBvcnQgdHlwZSB7IEFwcHJvdmFsTW9kZSB9IGZyb20gXCIuL3R5cGVzXCI7XG5cbmV4cG9ydCBjb25zdCBNT0RFX09QVElPTlMgPSBbXG4gIHtcbiAgICB2YWx1ZTogXCJtYW51YWxcIixcbiAgICBsYWJlbDogXCJNYW51YWxcIixcbiAgICBkZXNjcmlwdGlvbjogXCJBc2sgYmVmb3JlIHRvb2xzIHRoYXQgYXJlIG5vdCBhbHJlYWR5IGFsbG93ZWQuXCIsXG4gIH0sXG4gIHtcbiAgICB2YWx1ZTogXCJhdXRvXCIsXG4gICAgbGFiZWw6IFwiQXV0b1wiLFxuICAgIGRlc2NyaXB0aW9uOiBcIlJldmlldyB0b29sIGNhbGxzIGF1dG9tYXRpY2FsbHkgYW5kIGFzayB3aGVuIG5lZWRlZC5cIixcbiAgfSxcbiAge1xuICAgIHZhbHVlOiBcInNraXBcIixcbiAgICBsYWJlbDogXCJTa2lwXCIsXG4gICAgZGVzY3JpcHRpb246IFwiU2tpcCBvcmRpbmFyeSBhcHByb3ZhbCBjaGVja3MgZm9yIHRoaXMgdGFzay5cIixcbiAgfSxcbl0gYXMgY29uc3Qgc2F0aXNmaWVzIHJlYWRvbmx5IHtcbiAgdmFsdWU6IEFwcHJvdmFsTW9kZTtcbiAgbGFiZWw6IHN0cmluZztcbiAgZGVzY3JpcHRpb246IHN0cmluZztcbn1bXTtcblxuZnVuY3Rpb24gbGFiZWxGb3IobW9kZTogQXBwcm92YWxNb2RlLCBhdXRvRGVncmFkZWQ6IGJvb2xlYW4pOiBzdHJpbmcge1xuICBjb25zdCBsYWJlbCA9IE1PREVfT1BUSU9OUy5maW5kKChvcHRpb24pID0+IG9wdGlvbi52YWx1ZSA9PT0gbW9kZSk/LmxhYmVsID8/IFwiQXV0b1wiO1xuICByZXR1cm4gbW9kZSA9PT0gXCJhdXRvXCIgJiYgYXV0b0RlZ3JhZGVkID8gXCJBdXRvIMK3IEFwcHJvdmFsIHJlcXVpcmVkXCIgOiBsYWJlbDtcbn1cblxuZXhwb3J0IGZ1bmN0aW9uIEFwcHJvdmFsTW9kZVNlbGVjdG9yVmlldyh7XG4gIG1vZGUsXG4gIGF1dG9EZWdyYWRlZCxcbiAgZGlzYWJsZWQgPSBmYWxzZSxcbiAgb25Nb2RlQ2hhbmdlLFxufToge1xuICBtb2RlOiBBcHByb3ZhbE1vZGU7XG4gIGF1dG9EZWdyYWRlZDogYm9vbGVhbjtcbiAgZGlzYWJsZWQ/OiBib29sZWFuO1xuICBvbk1vZGVDaGFuZ2UobW9kZTogQXBwcm92YWxNb2RlKTogdm9pZDtcbn0pIHtcbiAgY29uc3QgbGFiZWwgPSBsYWJlbEZvcihtb2RlLCBhdXRvRGVncmFkZWQpO1xuXG4gIHJldHVybiAoXG4gICAgPERyb3Bkb3duTWVudT5cbiAgICAgIDxEcm9wZG93bk1lbnVUcmlnZ2VyXG4gICAgICAgIGFyaWEtbGFiZWw9e2DlrqHmibnmqKHlvI/vvJoke2xhYmVsfWB9XG4gICAgICAgIGRpc2FibGVkPXtkaXNhYmxlZH1cbiAgICAgICAgdHlwZT1cImJ1dHRvblwiXG4gICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgYnV0dG9uSW50ZXJhY3Rpb25DbGFzc2VzLFxuICAgICAgICAgIFwiaW5saW5lLWZsZXggaC03IHNocmluay0wIGl0ZW1zLWNlbnRlciBnYXAtMSByb3VuZGVkLW1kIHB4LTIgdGV4dC14cyB0ZXh0LW11dGVkLWZvcmVncm91bmQgaG92ZXI6YmctYWNjZW50IGhvdmVyOnRleHQtYWNjZW50LWZvcmVncm91bmQgZGlzYWJsZWQ6cG9pbnRlci1ldmVudHMtbm9uZSBkaXNhYmxlZDpvcGFjaXR5LTUwXCIsXG4gICAgICAgICl9XG4gICAgICA+XG4gICAgICAgIHtsYWJlbH1cbiAgICAgICAgPENoZXZyb25Eb3duSWNvbiBhcmlhLWhpZGRlbj1cInRydWVcIiBjbGFzc05hbWU9XCJzaXplLTMuNVwiIC8+XG4gICAgICA8L0Ryb3Bkb3duTWVudVRyaWdnZXI+XG4gICAgICA8RHJvcGRvd25NZW51Q29udGVudCBhbGlnbj1cInN0YXJ0XCIgY2xhc3NOYW1lPVwidy03MiBwLTFcIj5cbiAgICAgICAge01PREVfT1BUSU9OUy5tYXAoKG9wdGlvbikgPT4gKFxuICAgICAgICAgIDxEcm9wZG93bk1lbnVJdGVtXG4gICAgICAgICAgICBrZXk9e29wdGlvbi52YWx1ZX1cbiAgICAgICAgICAgIG9uQ2xpY2s9eygpID0+IG9uTW9kZUNoYW5nZShvcHRpb24udmFsdWUpfVxuICAgICAgICAgICAgY2xhc3NOYW1lPVwiZmxleC1jb2wgaXRlbXMtc3RhcnQgZ2FwLTAuNSBweC0yIHB5LTEuNVwiXG4gICAgICAgICAgPlxuICAgICAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwiZm9udC1tZWRpdW1cIj57b3B0aW9uLmxhYmVsfTwvc3Bhbj5cbiAgICAgICAgICAgIDxzcGFuIGNsYXNzTmFtZT1cInRleHQtbXV0ZWQtZm9yZWdyb3VuZCB0ZXh0LXhzXCI+XG4gICAgICAgICAgICAgIHtvcHRpb24uZGVzY3JpcHRpb259XG4gICAgICAgICAgICA8L3NwYW4+XG4gICAgICAgICAgPC9Ecm9wZG93bk1lbnVJdGVtPlxuICAgICAgICApKX1cbiAgICAgIDwvRHJvcGRvd25NZW51Q29udGVudD5cbiAgICA8L0Ryb3Bkb3duTWVudT5cbiAgKTtcbn1cblxuZXhwb3J0IGZ1bmN0aW9uIEFwcHJvdmFsTW9kZVNlbGVjdG9yKCkge1xuICBjb25zdCBhcHByb3ZhbCA9IHVzZUFwcHJvdmFsUnVudGltZSgpO1xuICBjb25zdCBbc2VsZWN0aW9uRXJyb3IsIHNldFNlbGVjdGlvbkVycm9yXSA9IHVzZVN0YXRlPHN0cmluZyB8IHVuZGVmaW5lZD4oKTtcblxuICBjb25zdCBoYW5kbGVNb2RlQ2hhbmdlID0gKG5leHRNb2RlOiBBcHByb3ZhbE1vZGUpID0+IHtcbiAgICBpZiAobmV4dE1vZGUgPT09IGFwcHJvdmFsLm1vZGUpIHJldHVybjtcbiAgICBzZXRTZWxlY3Rpb25FcnJvcih1bmRlZmluZWQpO1xuICAgIHZvaWQgYXBwcm92YWwuc2V0TW9kZShuZXh0TW9kZSkudGhlbigoc2F2ZWQpID0+IHtcbiAgICAgIGlmICghc2F2ZWQpIHNldFNlbGVjdGlvbkVycm9yKFwi5a6h5om55qih5byP5pyq6IO95L+d5a2Y44CC6K+36YeN6K+V44CCXCIpO1xuICAgIH0pO1xuICB9O1xuXG4gIHJldHVybiAoXG4gICAgPGRpdiBjbGFzc05hbWU9XCJyZWxhdGl2ZVwiPlxuICAgICAgPEFwcHJvdmFsTW9kZVNlbGVjdG9yVmlld1xuICAgICAgICBhdXRvRGVncmFkZWQ9e2FwcHJvdmFsLmF1dG9EZWdyYWRlZH1cbiAgICAgICAgZGlzYWJsZWQ9e2FwcHJvdmFsLmNvbnRyb2xzTG9ja2VkIHx8IGFwcHJvdmFsLmlzTXV0YXRpbmd9XG4gICAgICAgIG1vZGU9e2FwcHJvdmFsLm1vZGV9XG4gICAgICAgIG9uTW9kZUNoYW5nZT17aGFuZGxlTW9kZUNoYW5nZX1cbiAgICAgIC8+XG4gICAgICB7c2VsZWN0aW9uRXJyb3IgJiYgKFxuICAgICAgICA8c3BhbiBjbGFzc05hbWU9XCJzci1vbmx5XCIgcm9sZT1cInN0YXR1c1wiPlxuICAgICAgICAgIHtzZWxlY3Rpb25FcnJvcn1cbiAgICAgICAgPC9zcGFuPlxuICAgICAgKX1cbiAgICA8L2Rpdj5cbiAgKTtcbn1cbiJdfQ==