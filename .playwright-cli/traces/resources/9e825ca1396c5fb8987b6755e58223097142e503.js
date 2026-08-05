import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/assistant-ui/tooltip-icon-button.tsx");const forwardRef = __vite__cjsImport0_react["forwardRef"];const _jsxDEV = __vite__cjsImport5_react_jsxDevRuntime["jsxDEV"];"use client";
import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { Slot } from "/node_modules/.vite/deps/radix-ui.js?v=b579aa63";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "/src/components/ui/tooltip.tsx";
import { Button } from "/src/components/ui/button.tsx";
import { cn } from "/src/lib/utils.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/tooltip-icon-button.tsx";
import __vite__cjsImport5_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
export const TooltipIconButton = forwardRef(_c = ({ children, tooltip, side = "bottom", className, ...rest }, ref) => {
	return /* @__PURE__ */ _jsxDEV(TooltipProvider, { children: /* @__PURE__ */ _jsxDEV(Tooltip, { children: [/* @__PURE__ */ _jsxDEV(TooltipTrigger, {
		render: /* @__PURE__ */ _jsxDEV(Button, {
			variant: "ghost",
			size: "icon",
			...rest,
			className: cn("aui-button-icon size-6 p-1", className),
			ref
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 27,
			columnNumber: 33
		}, this),
		children: [/* @__PURE__ */ _jsxDEV(Slot.Slottable, { children }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 30,
			columnNumber: 44
		}, this), /* @__PURE__ */ _jsxDEV("span", {
			className: "aui-sr-only sr-only",
			children: tooltip
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 30,
			columnNumber: 87
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 27,
		columnNumber: 9
	}, this), /* @__PURE__ */ _jsxDEV(TooltipContent, {
		side,
		children: tooltip
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 31,
		columnNumber: 9
	}, this)] }, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 26,
		columnNumber: 7
	}, this) }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 25,
		columnNumber: 5
	}, this);
});
_c2 = TooltipIconButton;
TooltipIconButton.displayName = "TooltipIconButton";
var _c, _c2;
$RefreshReg$(_c, "TooltipIconButton$forwardRef");
$RefreshReg$(_c2, "TooltipIconButton");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/assistant-ui/tooltip-icon-button.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/tooltip-icon-button.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/tooltip-icon-button.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/tooltip-icon-button.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUE7QUFFQSxTQUFxQyxrQkFBa0I7QUFDdkQsU0FBUyxZQUFZO0FBRXJCLFNBQ0UsU0FDQSxnQkFDQSxpQkFDQSxzQkFDSztBQUNQLFNBQVMsY0FBYztBQUN2QixTQUFTLFVBQVU7OztBQU9uQixPQUFPLE1BQU0sb0JBQW9CLGlCQUc5QixFQUFFLFVBQVUsU0FBUyxPQUFPLFVBQVUsV0FBVyxHQUFHLFFBQVEsUUFBUTtDQUNyRSxPQUNFLHdCQUFDLGlCQUFELFlBQ0Usd0JBQUMsU0FBRCxhQUNFLHdCQUFDLGdCQUFEO0VBQWdCLFFBQVEsd0JBQUMsUUFBRDtHQUFRLFNBQVE7R0FBUSxNQUFLO0dBQU8sR0FBSTtHQUFNLFdBQVcsR0FDN0QsOEJBQ0EsU0FDRjtHQUFRO0VBQU07Ozs7O1lBSGhDLENBR21DLHdCQUFDLEtBQUssV0FBTixFQUFpQixTQUF5Qjs7OztZQUFDLHdCQUFDLFFBQUQ7R0FBTSxXQUFVO2FBQXVCO0VBQWM7Ozs7VUFBaUI7Ozs7O1dBQ3BKLHdCQUFDLGdCQUFEO0VBQXNCO1lBQU87Q0FBd0I7Ozs7U0FDOUM7Ozs7VUFDTTs7Ozs7QUFFckIsQ0FBQzs7QUFFRCxrQkFBa0IsY0FBYyIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJ0b29sdGlwLWljb24tYnV0dG9uLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJcInVzZSBjbGllbnRcIjtcblxuaW1wb3J0IHsgdHlwZSBDb21wb25lbnRQcm9wc1dpdGhSZWYsIGZvcndhcmRSZWYgfSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB7IFNsb3QgfSBmcm9tIFwicmFkaXgtdWlcIjtcblxuaW1wb3J0IHtcbiAgVG9vbHRpcCxcbiAgVG9vbHRpcENvbnRlbnQsXG4gIFRvb2x0aXBQcm92aWRlcixcbiAgVG9vbHRpcFRyaWdnZXIsXG59IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvdG9vbHRpcFwiO1xuaW1wb3J0IHsgQnV0dG9uIH0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9idXR0b25cIjtcbmltcG9ydCB7IGNuIH0gZnJvbSBcIkAvbGliL3V0aWxzXCI7XG5cbmV4cG9ydCB0eXBlIFRvb2x0aXBJY29uQnV0dG9uUHJvcHMgPSBDb21wb25lbnRQcm9wc1dpdGhSZWY8dHlwZW9mIEJ1dHRvbj4gJiB7XG4gIHRvb2x0aXA6IHN0cmluZztcbiAgc2lkZT86IFwidG9wXCIgfCBcImJvdHRvbVwiIHwgXCJsZWZ0XCIgfCBcInJpZ2h0XCI7XG59O1xuXG5leHBvcnQgY29uc3QgVG9vbHRpcEljb25CdXR0b24gPSBmb3J3YXJkUmVmPFxuICBIVE1MQnV0dG9uRWxlbWVudCxcbiAgVG9vbHRpcEljb25CdXR0b25Qcm9wc1xuPigoeyBjaGlsZHJlbiwgdG9vbHRpcCwgc2lkZSA9IFwiYm90dG9tXCIsIGNsYXNzTmFtZSwgLi4ucmVzdCB9LCByZWYpID0+IHtcbiAgcmV0dXJuIChcbiAgICA8VG9vbHRpcFByb3ZpZGVyPlxuICAgICAgPFRvb2x0aXA+XG4gICAgICAgIDxUb29sdGlwVHJpZ2dlciByZW5kZXI9ezxCdXR0b24gdmFyaWFudD1cImdob3N0XCIgc2l6ZT1cImljb25cIiB7Li4ucmVzdH0gY2xhc3NOYW1lPXtjbihcbiAgICAgICAgICAgICAgICAgICAgICAgICAgICBcImF1aS1idXR0b24taWNvbiBzaXplLTYgcC0xXCIsXG4gICAgICAgICAgICAgICAgICAgICAgICAgICAgY2xhc3NOYW1lLFxuICAgICAgICAgICAgICAgICAgICAgICAgICApfSByZWY9e3JlZn0gLz59PjxTbG90LlNsb3R0YWJsZT57Y2hpbGRyZW59PC9TbG90LlNsb3R0YWJsZT48c3BhbiBjbGFzc05hbWU9XCJhdWktc3Itb25seSBzci1vbmx5XCI+e3Rvb2x0aXB9PC9zcGFuPjwvVG9vbHRpcFRyaWdnZXI+XG4gICAgICAgIDxUb29sdGlwQ29udGVudCBzaWRlPXtzaWRlfT57dG9vbHRpcH08L1Rvb2x0aXBDb250ZW50PlxuICAgICAgPC9Ub29sdGlwPlxuICAgIDwvVG9vbHRpcFByb3ZpZGVyPlxuICApO1xufSk7XG5cblRvb2x0aXBJY29uQnV0dG9uLmRpc3BsYXlOYW1lID0gXCJUb29sdGlwSWNvbkJ1dHRvblwiO1xuIl19