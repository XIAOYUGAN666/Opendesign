import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/ui/popover.tsx");const React = ((m, n) => n || !m?.__esModule ? {	...typeof m === "object" && !Array.isArray(m) || typeof m === "function" ? m : {},	default: m} : m)(__vite__cjsImport0_react, 1);const _jsxDEV = __vite__cjsImport3_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { Popover as PopoverPrimitive } from "/node_modules/.vite/deps/@base-ui_react_popover.js?v=67fcb583";
import { cn } from "/src/lib/utils.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/ui/popover.tsx";
import __vite__cjsImport3_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
function Popover({ ...props }) {
	return /* @__PURE__ */ _jsxDEV(PopoverPrimitive.Root, {
		"data-slot": "popover",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 7,
		columnNumber: 10
	}, this);
}
_c = Popover;
function PopoverTrigger({ ...props }) {
	return /* @__PURE__ */ _jsxDEV(PopoverPrimitive.Trigger, {
		"data-slot": "popover-trigger",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 11,
		columnNumber: 10
	}, this);
}
_c2 = PopoverTrigger;
function PopoverContent({ className, align = "center", alignOffset = 0, side = "bottom", sideOffset = 4, ...props }) {
	return /* @__PURE__ */ _jsxDEV(PopoverPrimitive.Portal, { children: /* @__PURE__ */ _jsxDEV(PopoverPrimitive.Positioner, {
		align,
		alignOffset,
		side,
		sideOffset,
		className: "isolate z-50",
		children: /* @__PURE__ */ _jsxDEV(PopoverPrimitive.Popup, {
			"data-slot": "popover-content",
			className: cn("z-50 flex w-72 origin-(--transform-origin) flex-col gap-2.5 rounded-lg bg-popover p-2.5 text-sm text-popover-foreground shadow-md ring-1 ring-foreground/10 outline-hidden duration-100 data-[side=bottom]:slide-in-from-top-2 data-[side=inline-end]:slide-in-from-left-2 data-[side=inline-start]:slide-in-from-right-2 data-[side=left]:slide-in-from-right-2 data-[side=right]:slide-in-from-left-2 data-[side=top]:slide-in-from-bottom-2 data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95", className),
			...props
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 35,
			columnNumber: 9
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 28,
		columnNumber: 7
	}, this) }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 27,
		columnNumber: 5
	}, this);
}
_c3 = PopoverContent;
function PopoverHeader({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "popover-header",
		className: cn("flex flex-col gap-0.5 text-sm", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 50,
		columnNumber: 5
	}, this);
}
_c4 = PopoverHeader;
function PopoverTitle({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(PopoverPrimitive.Title, {
		"data-slot": "popover-title",
		className: cn("font-medium", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 60,
		columnNumber: 5
	}, this);
}
_c5 = PopoverTitle;
function PopoverDescription({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(PopoverPrimitive.Description, {
		"data-slot": "popover-description",
		className: cn("text-muted-foreground", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 73,
		columnNumber: 5
	}, this);
}
_c6 = PopoverDescription;
export { Popover, PopoverContent, PopoverDescription, PopoverHeader, PopoverTitle, PopoverTrigger };
var _c, _c2, _c3, _c4, _c5, _c6;
$RefreshReg$(_c, "Popover");
$RefreshReg$(_c2, "PopoverTrigger");
$RefreshReg$(_c3, "PopoverContent");
$RefreshReg$(_c4, "PopoverHeader");
$RefreshReg$(_c5, "PopoverTitle");
$RefreshReg$(_c6, "PopoverDescription");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/ui/popover.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/ui/popover.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/ui/popover.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/ui/popover.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsWUFBWSxXQUFXO0FBQ3ZCLFNBQVMsV0FBVyx3QkFBd0I7QUFFNUMsU0FBUyxVQUFVOzs7QUFFbkIsU0FBUyxRQUFRLEVBQUUsR0FBRyxTQUFzQztDQUMxRCxPQUFPLHdCQUFDLGlCQUFpQixNQUFsQjtFQUF1QixhQUFVO0VBQVUsR0FBSTtDQUFROzs7OztBQUNoRTs7QUFFQSxTQUFTLGVBQWUsRUFBRSxHQUFHLFNBQXlDO0NBQ3BFLE9BQU8sd0JBQUMsaUJBQWlCLFNBQWxCO0VBQTBCLGFBQVU7RUFBa0IsR0FBSTtDQUFROzs7OztBQUMzRTs7QUFFQSxTQUFTLGVBQWUsRUFDdEIsV0FDQSxRQUFRLFVBQ1IsY0FBYyxHQUNkLE9BQU8sVUFDUCxhQUFhLEdBQ2IsR0FBRyxTQUtBO0NBQ0gsT0FDRSx3QkFBQyxpQkFBaUIsUUFBbEIsWUFDRSx3QkFBQyxpQkFBaUIsWUFBbEI7RUFDUztFQUNNO0VBQ1A7RUFDTTtFQUNaLFdBQVU7WUFFVix3QkFBQyxpQkFBaUIsT0FBbEI7R0FDRSxhQUFVO0dBQ1YsV0FBVyxHQUNULHVqQkFDQSxTQUNGO0dBQ0EsR0FBSTtFQUNMOzs7OztDQUMwQjs7OztVQUNOOzs7OztBQUU3Qjs7QUFFQSxTQUFTLGNBQWMsRUFBRSxXQUFXLEdBQUcsU0FBc0M7Q0FDM0UsT0FDRSx3QkFBQyxPQUFEO0VBQ0UsYUFBVTtFQUNWLFdBQVcsR0FBRyxpQ0FBaUMsU0FBUztFQUN4RCxHQUFJO0NBQ0w7Ozs7O0FBRUw7O0FBRUEsU0FBUyxhQUFhLEVBQUUsV0FBVyxHQUFHLFNBQXVDO0NBQzNFLE9BQ0Usd0JBQUMsaUJBQWlCLE9BQWxCO0VBQ0UsYUFBVTtFQUNWLFdBQVcsR0FBRyxlQUFlLFNBQVM7RUFDdEMsR0FBSTtDQUNMOzs7OztBQUVMOztBQUVBLFNBQVMsbUJBQW1CLEVBQzFCLFdBQ0EsR0FBRyxTQUNrQztDQUNyQyxPQUNFLHdCQUFDLGlCQUFpQixhQUFsQjtFQUNFLGFBQVU7RUFDVixXQUFXLEdBQUcseUJBQXlCLFNBQVM7RUFDaEQsR0FBSTtDQUNMOzs7OztBQUVMOztBQUVBLFNBQ0UsU0FDQSxnQkFDQSxvQkFDQSxlQUNBLGNBQ0EiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsicG9wb3Zlci50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0ICogYXMgUmVhY3QgZnJvbSBcInJlYWN0XCJcbmltcG9ydCB7IFBvcG92ZXIgYXMgUG9wb3ZlclByaW1pdGl2ZSB9IGZyb20gXCJAYmFzZS11aS9yZWFjdC9wb3BvdmVyXCJcblxuaW1wb3J0IHsgY24gfSBmcm9tIFwiQC9saWIvdXRpbHNcIlxuXG5mdW5jdGlvbiBQb3BvdmVyKHsgLi4ucHJvcHMgfTogUG9wb3ZlclByaW1pdGl2ZS5Sb290LlByb3BzKSB7XG4gIHJldHVybiA8UG9wb3ZlclByaW1pdGl2ZS5Sb290IGRhdGEtc2xvdD1cInBvcG92ZXJcIiB7Li4ucHJvcHN9IC8+XG59XG5cbmZ1bmN0aW9uIFBvcG92ZXJUcmlnZ2VyKHsgLi4ucHJvcHMgfTogUG9wb3ZlclByaW1pdGl2ZS5UcmlnZ2VyLlByb3BzKSB7XG4gIHJldHVybiA8UG9wb3ZlclByaW1pdGl2ZS5UcmlnZ2VyIGRhdGEtc2xvdD1cInBvcG92ZXItdHJpZ2dlclwiIHsuLi5wcm9wc30gLz5cbn1cblxuZnVuY3Rpb24gUG9wb3ZlckNvbnRlbnQoe1xuICBjbGFzc05hbWUsXG4gIGFsaWduID0gXCJjZW50ZXJcIixcbiAgYWxpZ25PZmZzZXQgPSAwLFxuICBzaWRlID0gXCJib3R0b21cIixcbiAgc2lkZU9mZnNldCA9IDQsXG4gIC4uLnByb3BzXG59OiBQb3BvdmVyUHJpbWl0aXZlLlBvcHVwLlByb3BzICZcbiAgUGljazxcbiAgICBQb3BvdmVyUHJpbWl0aXZlLlBvc2l0aW9uZXIuUHJvcHMsXG4gICAgXCJhbGlnblwiIHwgXCJhbGlnbk9mZnNldFwiIHwgXCJzaWRlXCIgfCBcInNpZGVPZmZzZXRcIlxuICA+KSB7XG4gIHJldHVybiAoXG4gICAgPFBvcG92ZXJQcmltaXRpdmUuUG9ydGFsPlxuICAgICAgPFBvcG92ZXJQcmltaXRpdmUuUG9zaXRpb25lclxuICAgICAgICBhbGlnbj17YWxpZ259XG4gICAgICAgIGFsaWduT2Zmc2V0PXthbGlnbk9mZnNldH1cbiAgICAgICAgc2lkZT17c2lkZX1cbiAgICAgICAgc2lkZU9mZnNldD17c2lkZU9mZnNldH1cbiAgICAgICAgY2xhc3NOYW1lPVwiaXNvbGF0ZSB6LTUwXCJcbiAgICAgID5cbiAgICAgICAgPFBvcG92ZXJQcmltaXRpdmUuUG9wdXBcbiAgICAgICAgICBkYXRhLXNsb3Q9XCJwb3BvdmVyLWNvbnRlbnRcIlxuICAgICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgICBcInotNTAgZmxleCB3LTcyIG9yaWdpbi0oLS10cmFuc2Zvcm0tb3JpZ2luKSBmbGV4LWNvbCBnYXAtMi41IHJvdW5kZWQtbGcgYmctcG9wb3ZlciBwLTIuNSB0ZXh0LXNtIHRleHQtcG9wb3Zlci1mb3JlZ3JvdW5kIHNoYWRvdy1tZCByaW5nLTEgcmluZy1mb3JlZ3JvdW5kLzEwIG91dGxpbmUtaGlkZGVuIGR1cmF0aW9uLTEwMCBkYXRhLVtzaWRlPWJvdHRvbV06c2xpZGUtaW4tZnJvbS10b3AtMiBkYXRhLVtzaWRlPWlubGluZS1lbmRdOnNsaWRlLWluLWZyb20tbGVmdC0yIGRhdGEtW3NpZGU9aW5saW5lLXN0YXJ0XTpzbGlkZS1pbi1mcm9tLXJpZ2h0LTIgZGF0YS1bc2lkZT1sZWZ0XTpzbGlkZS1pbi1mcm9tLXJpZ2h0LTIgZGF0YS1bc2lkZT1yaWdodF06c2xpZGUtaW4tZnJvbS1sZWZ0LTIgZGF0YS1bc2lkZT10b3BdOnNsaWRlLWluLWZyb20tYm90dG9tLTIgZGF0YS1vcGVuOmFuaW1hdGUtaW4gZGF0YS1vcGVuOmZhZGUtaW4tMCBkYXRhLW9wZW46em9vbS1pbi05NSBkYXRhLWNsb3NlZDphbmltYXRlLW91dCBkYXRhLWNsb3NlZDpmYWRlLW91dC0wIGRhdGEtY2xvc2VkOnpvb20tb3V0LTk1XCIsXG4gICAgICAgICAgICBjbGFzc05hbWVcbiAgICAgICAgICApfVxuICAgICAgICAgIHsuLi5wcm9wc31cbiAgICAgICAgLz5cbiAgICAgIDwvUG9wb3ZlclByaW1pdGl2ZS5Qb3NpdGlvbmVyPlxuICAgIDwvUG9wb3ZlclByaW1pdGl2ZS5Qb3J0YWw+XG4gIClcbn1cblxuZnVuY3Rpb24gUG9wb3ZlckhlYWRlcih7IGNsYXNzTmFtZSwgLi4ucHJvcHMgfTogUmVhY3QuQ29tcG9uZW50UHJvcHM8XCJkaXZcIj4pIHtcbiAgcmV0dXJuIChcbiAgICA8ZGl2XG4gICAgICBkYXRhLXNsb3Q9XCJwb3BvdmVyLWhlYWRlclwiXG4gICAgICBjbGFzc05hbWU9e2NuKFwiZmxleCBmbGV4LWNvbCBnYXAtMC41IHRleHQtc21cIiwgY2xhc3NOYW1lKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmZ1bmN0aW9uIFBvcG92ZXJUaXRsZSh7IGNsYXNzTmFtZSwgLi4ucHJvcHMgfTogUG9wb3ZlclByaW1pdGl2ZS5UaXRsZS5Qcm9wcykge1xuICByZXR1cm4gKFxuICAgIDxQb3BvdmVyUHJpbWl0aXZlLlRpdGxlXG4gICAgICBkYXRhLXNsb3Q9XCJwb3BvdmVyLXRpdGxlXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXCJmb250LW1lZGl1bVwiLCBjbGFzc05hbWUpfVxuICAgICAgey4uLnByb3BzfVxuICAgIC8+XG4gIClcbn1cblxuZnVuY3Rpb24gUG9wb3ZlckRlc2NyaXB0aW9uKHtcbiAgY2xhc3NOYW1lLFxuICAuLi5wcm9wc1xufTogUG9wb3ZlclByaW1pdGl2ZS5EZXNjcmlwdGlvbi5Qcm9wcykge1xuICByZXR1cm4gKFxuICAgIDxQb3BvdmVyUHJpbWl0aXZlLkRlc2NyaXB0aW9uXG4gICAgICBkYXRhLXNsb3Q9XCJwb3BvdmVyLWRlc2NyaXB0aW9uXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXCJ0ZXh0LW11dGVkLWZvcmVncm91bmRcIiwgY2xhc3NOYW1lKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmV4cG9ydCB7XG4gIFBvcG92ZXIsXG4gIFBvcG92ZXJDb250ZW50LFxuICBQb3BvdmVyRGVzY3JpcHRpb24sXG4gIFBvcG92ZXJIZWFkZXIsXG4gIFBvcG92ZXJUaXRsZSxcbiAgUG9wb3ZlclRyaWdnZXIsXG59XG4iXX0=