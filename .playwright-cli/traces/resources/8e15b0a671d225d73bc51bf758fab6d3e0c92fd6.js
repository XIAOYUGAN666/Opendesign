import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/ThreadView.tsx");const _jsxDEV = __vite__cjsImport4_react_jsxDevRuntime["jsxDEV"];import { Thread } from "/src/components/assistant-ui/thread.tsx";
import { ApprovalDock } from "/src/assistant/approval/ApprovalDock.tsx";
import { LangGraphRunConfigProvider } from "/src/assistant/interrupts/LangGraphRunConfigProvider.tsx";
import { ThreadModelSelector } from "/src/assistant/ThreadModelSelector.tsx";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadView.tsx";
import __vite__cjsImport4_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
export function ThreadView({ composerToolbar }) {
	return /* @__PURE__ */ _jsxDEV(LangGraphRunConfigProvider, { children: /* @__PURE__ */ _jsxDEV("div", {
		className: "flex h-full min-h-0 w-full min-w-0 flex-1 flex-col",
		children: /* @__PURE__ */ _jsxDEV("div", {
			className: "min-h-0 min-w-0 flex-1",
			children: /* @__PURE__ */ _jsxDEV(Thread, {
				approvalDock: /* @__PURE__ */ _jsxDEV(ApprovalDock, {}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 17,
					columnNumber: 27
				}, this),
				composerToolbar,
				composerModelSelector: /* @__PURE__ */ _jsxDEV(ThreadModelSelector, {}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 19,
					columnNumber: 36
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 16,
				columnNumber: 11
			}, this)
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 15,
			columnNumber: 9
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 14,
		columnNumber: 7
	}, this) }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 13,
		columnNumber: 5
	}, this);
}
_c = ThreadView;
var _c;
$RefreshReg$(_c, "ThreadView");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/ThreadView.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadView.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadView.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadView.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQ0EsU0FBUyxjQUFjO0FBQ3ZCLFNBQVMsb0JBQW9CO0FBQzdCLFNBQVMsa0NBQWtDO0FBQzNDLFNBQVMsMkJBQTJCOzs7QUFFcEMsT0FBTyxTQUFTLFdBQVcsRUFDekIsbUJBR0M7Q0FDRCxPQUNFLHdCQUFDLDRCQUFELFlBQ0Usd0JBQUMsT0FBRDtFQUFLLFdBQVU7WUFDYix3QkFBQyxPQUFEO0dBQUssV0FBVTthQUNiLHdCQUFDLFFBQUQ7SUFDRSxjQUFjLHdCQUFDLGNBQUQsQ0FBZTs7Ozs7SUFDWjtJQUNqQix1QkFBdUIsd0JBQUMscUJBQUQsQ0FBc0I7Ozs7O0dBQzlDOzs7OztFQUNFOzs7OztDQUNGOzs7O1VBQ3FCOzs7OztBQUVoQyIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJUaHJlYWRWaWV3LnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgdHlwZSB7IFJlYWN0Tm9kZSB9IGZyb20gXCJyZWFjdFwiO1xuaW1wb3J0IHsgVGhyZWFkIH0gZnJvbSBcIkAvY29tcG9uZW50cy9hc3Npc3RhbnQtdWkvdGhyZWFkXCI7XG5pbXBvcnQgeyBBcHByb3ZhbERvY2sgfSBmcm9tIFwiLi9hcHByb3ZhbC9BcHByb3ZhbERvY2tcIjtcbmltcG9ydCB7IExhbmdHcmFwaFJ1bkNvbmZpZ1Byb3ZpZGVyIH0gZnJvbSBcIi4vaW50ZXJydXB0cy9MYW5nR3JhcGhSdW5Db25maWdQcm92aWRlclwiO1xuaW1wb3J0IHsgVGhyZWFkTW9kZWxTZWxlY3RvciB9IGZyb20gXCIuL1RocmVhZE1vZGVsU2VsZWN0b3JcIjtcblxuZXhwb3J0IGZ1bmN0aW9uIFRocmVhZFZpZXcoe1xuICBjb21wb3NlclRvb2xiYXIsXG59OiB7XG4gIGNvbXBvc2VyVG9vbGJhcj86IFJlYWN0Tm9kZTtcbn0pIHtcbiAgcmV0dXJuIChcbiAgICA8TGFuZ0dyYXBoUnVuQ29uZmlnUHJvdmlkZXI+XG4gICAgICA8ZGl2IGNsYXNzTmFtZT1cImZsZXggaC1mdWxsIG1pbi1oLTAgdy1mdWxsIG1pbi13LTAgZmxleC0xIGZsZXgtY29sXCI+XG4gICAgICAgIDxkaXYgY2xhc3NOYW1lPVwibWluLWgtMCBtaW4tdy0wIGZsZXgtMVwiPlxuICAgICAgICAgIDxUaHJlYWRcbiAgICAgICAgICAgIGFwcHJvdmFsRG9jaz17PEFwcHJvdmFsRG9jayAvPn1cbiAgICAgICAgICAgIGNvbXBvc2VyVG9vbGJhcj17Y29tcG9zZXJUb29sYmFyfVxuICAgICAgICAgICAgY29tcG9zZXJNb2RlbFNlbGVjdG9yPXs8VGhyZWFkTW9kZWxTZWxlY3RvciAvPn1cbiAgICAgICAgICAvPlxuICAgICAgICA8L2Rpdj5cbiAgICAgIDwvZGl2PlxuICAgIDwvTGFuZ0dyYXBoUnVuQ29uZmlnUHJvdmlkZXI+XG4gICk7XG59XG4iXX0=