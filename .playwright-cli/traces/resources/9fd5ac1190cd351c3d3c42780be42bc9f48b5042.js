import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/runStatus/RunStatusSection.tsx");const _jsxDEV = __vite__cjsImport2_react_jsxDevRuntime["jsxDEV"];import { ChevronRightIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "/src/components/ui/collapsible.tsx";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/runStatus/RunStatusSection.tsx";
import __vite__cjsImport2_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
export function RunStatusSection({ title, open, onOpenChange, children }) {
	return /* @__PURE__ */ _jsxDEV(Collapsible, {
		open,
		onOpenChange,
		children: /* @__PURE__ */ _jsxDEV("section", {
			className: "overflow-hidden rounded-xl border border-border bg-background text-foreground",
			children: [/* @__PURE__ */ _jsxDEV(CollapsibleTrigger, {
				className: "group flex min-h-11 w-full items-center gap-2 px-3 py-2 text-left text-sm font-medium outline-none transition-colors hover:bg-muted/60 focus-visible:ring-2 focus-visible:ring-ring/50 motion-reduce:transition-none",
				children: [/* @__PURE__ */ _jsxDEV("span", {
					className: "min-w-0 flex-1",
					children: title
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 26,
					columnNumber: 11
				}, this), /* @__PURE__ */ _jsxDEV(ChevronRightIcon, {
					"aria-hidden": "true",
					className: "size-4 shrink-0 transition-transform duration-[220ms] group-data-[panel-open]:rotate-90 motion-reduce:transition-none"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 27,
					columnNumber: 11
				}, this)]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 25,
				columnNumber: 9
			}, this), /* @__PURE__ */ _jsxDEV(CollapsibleContent, {
				className: "h-[var(--collapsible-panel-height)] overflow-hidden transition-[height] duration-[220ms] ease-[cubic-bezier(0.22,1,0.36,1)] data-[starting-style]:h-0 data-[ending-style]:h-0 motion-reduce:transition-none",
				children: /* @__PURE__ */ _jsxDEV("div", {
					className: "border-t border-border/70 px-3 py-3",
					children
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 33,
					columnNumber: 11
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 32,
				columnNumber: 9
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 24,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 23,
		columnNumber: 5
	}, this);
}
_c = RunStatusSection;
var _c;
$RefreshReg$(_c, "RunStatusSection");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/runStatus/RunStatusSection.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/runStatus/RunStatusSection.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/runStatus/RunStatusSection.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/runStatus/RunStatusSection.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQ0EsU0FBUyx3QkFBd0I7QUFDakMsU0FDRSxhQUNBLG9CQUNBLDBCQUNLOzs7QUFTUCxPQUFPLFNBQVMsaUJBQWlCLEVBQy9CLE9BQ0EsTUFDQSxjQUNBLFlBQ3dCO0NBQ3hCLE9BQ0Usd0JBQUMsYUFBRDtFQUFtQjtFQUFvQjtZQUNyQyx3QkFBQyxXQUFEO0dBQVMsV0FBVTthQUFuQixDQUNFLHdCQUFDLG9CQUFEO0lBQW9CLFdBQVU7Y0FBOUIsQ0FDRSx3QkFBQyxRQUFEO0tBQU0sV0FBVTtlQUFrQjtJQUFZOzs7O2NBQzlDLHdCQUFDLGtCQUFEO0tBQ0UsZUFBWTtLQUNaLFdBQVU7SUFDWDs7OztZQUNpQjs7Ozs7YUFDcEIsd0JBQUMsb0JBQUQ7SUFBb0IsV0FBVTtjQUM1Qix3QkFBQyxPQUFEO0tBQUssV0FBVTtLQUF1QztJQUFjOzs7OztHQUNsRDs7OztXQUNiOzs7Ozs7Q0FDRTs7Ozs7QUFFakIiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiUnVuU3RhdHVzU2VjdGlvbi50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHR5cGUgeyBSZWFjdE5vZGUgfSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB7IENoZXZyb25SaWdodEljb24gfSBmcm9tIFwibHVjaWRlLXJlYWN0XCI7XG5pbXBvcnQge1xuICBDb2xsYXBzaWJsZSxcbiAgQ29sbGFwc2libGVDb250ZW50LFxuICBDb2xsYXBzaWJsZVRyaWdnZXIsXG59IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvY29sbGFwc2libGVcIjtcblxudHlwZSBSdW5TdGF0dXNTZWN0aW9uUHJvcHMgPSB7XG4gIHRpdGxlOiBSZWFjdE5vZGU7XG4gIG9wZW46IGJvb2xlYW47XG4gIG9uT3BlbkNoYW5nZTogKG9wZW46IGJvb2xlYW4pID0+IHZvaWQ7XG4gIGNoaWxkcmVuOiBSZWFjdE5vZGU7XG59O1xuXG5leHBvcnQgZnVuY3Rpb24gUnVuU3RhdHVzU2VjdGlvbih7XG4gIHRpdGxlLFxuICBvcGVuLFxuICBvbk9wZW5DaGFuZ2UsXG4gIGNoaWxkcmVuLFxufTogUnVuU3RhdHVzU2VjdGlvblByb3BzKSB7XG4gIHJldHVybiAoXG4gICAgPENvbGxhcHNpYmxlIG9wZW49e29wZW59IG9uT3BlbkNoYW5nZT17b25PcGVuQ2hhbmdlfT5cbiAgICAgIDxzZWN0aW9uIGNsYXNzTmFtZT1cIm92ZXJmbG93LWhpZGRlbiByb3VuZGVkLXhsIGJvcmRlciBib3JkZXItYm9yZGVyIGJnLWJhY2tncm91bmQgdGV4dC1mb3JlZ3JvdW5kXCI+XG4gICAgICAgIDxDb2xsYXBzaWJsZVRyaWdnZXIgY2xhc3NOYW1lPVwiZ3JvdXAgZmxleCBtaW4taC0xMSB3LWZ1bGwgaXRlbXMtY2VudGVyIGdhcC0yIHB4LTMgcHktMiB0ZXh0LWxlZnQgdGV4dC1zbSBmb250LW1lZGl1bSBvdXRsaW5lLW5vbmUgdHJhbnNpdGlvbi1jb2xvcnMgaG92ZXI6YmctbXV0ZWQvNjAgZm9jdXMtdmlzaWJsZTpyaW5nLTIgZm9jdXMtdmlzaWJsZTpyaW5nLXJpbmcvNTAgbW90aW9uLXJlZHVjZTp0cmFuc2l0aW9uLW5vbmVcIj5cbiAgICAgICAgICA8c3BhbiBjbGFzc05hbWU9XCJtaW4tdy0wIGZsZXgtMVwiPnt0aXRsZX08L3NwYW4+XG4gICAgICAgICAgPENoZXZyb25SaWdodEljb25cbiAgICAgICAgICAgIGFyaWEtaGlkZGVuPVwidHJ1ZVwiXG4gICAgICAgICAgICBjbGFzc05hbWU9XCJzaXplLTQgc2hyaW5rLTAgdHJhbnNpdGlvbi10cmFuc2Zvcm0gZHVyYXRpb24tWzIyMG1zXSBncm91cC1kYXRhLVtwYW5lbC1vcGVuXTpyb3RhdGUtOTAgbW90aW9uLXJlZHVjZTp0cmFuc2l0aW9uLW5vbmVcIlxuICAgICAgICAgIC8+XG4gICAgICAgIDwvQ29sbGFwc2libGVUcmlnZ2VyPlxuICAgICAgICA8Q29sbGFwc2libGVDb250ZW50IGNsYXNzTmFtZT1cImgtW3ZhcigtLWNvbGxhcHNpYmxlLXBhbmVsLWhlaWdodCldIG92ZXJmbG93LWhpZGRlbiB0cmFuc2l0aW9uLVtoZWlnaHRdIGR1cmF0aW9uLVsyMjBtc10gZWFzZS1bY3ViaWMtYmV6aWVyKDAuMjIsMSwwLjM2LDEpXSBkYXRhLVtzdGFydGluZy1zdHlsZV06aC0wIGRhdGEtW2VuZGluZy1zdHlsZV06aC0wIG1vdGlvbi1yZWR1Y2U6dHJhbnNpdGlvbi1ub25lXCI+XG4gICAgICAgICAgPGRpdiBjbGFzc05hbWU9XCJib3JkZXItdCBib3JkZXItYm9yZGVyLzcwIHB4LTMgcHktM1wiPntjaGlsZHJlbn08L2Rpdj5cbiAgICAgICAgPC9Db2xsYXBzaWJsZUNvbnRlbnQ+XG4gICAgICA8L3NlY3Rpb24+XG4gICAgPC9Db2xsYXBzaWJsZT5cbiAgKTtcbn1cbiJdfQ==