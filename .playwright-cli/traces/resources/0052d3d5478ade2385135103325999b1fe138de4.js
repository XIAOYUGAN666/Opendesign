import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/ui/tooltip.tsx");const _jsxDEV = __vite__cjsImport2_react_jsxDevRuntime["jsxDEV"];import { Tooltip as TooltipPrimitive } from "/node_modules/.vite/deps/@base-ui_react_tooltip.js?v=69039cb8";
import { cn } from "/src/lib/utils.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/ui/tooltip.tsx";
import __vite__cjsImport2_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
function TooltipProvider({ delay = 0, ...props }) {
	return /* @__PURE__ */ _jsxDEV(TooltipPrimitive.Provider, {
		"data-slot": "tooltip-provider",
		delay,
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 10,
		columnNumber: 5
	}, this);
}
_c = TooltipProvider;
function Tooltip({ ...props }) {
	return /* @__PURE__ */ _jsxDEV(TooltipPrimitive.Root, {
		"data-slot": "tooltip",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 19,
		columnNumber: 10
	}, this);
}
_c2 = Tooltip;
function TooltipTrigger({ ...props }) {
	return /* @__PURE__ */ _jsxDEV(TooltipPrimitive.Trigger, {
		"data-slot": "tooltip-trigger",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 23,
		columnNumber: 10
	}, this);
}
_c3 = TooltipTrigger;
function TooltipContent({ className, side = "top", sideOffset = 4, align = "center", alignOffset = 0, children, ...props }) {
	return /* @__PURE__ */ _jsxDEV(TooltipPrimitive.Portal, { children: /* @__PURE__ */ _jsxDEV(TooltipPrimitive.Positioner, {
		align,
		alignOffset,
		side,
		sideOffset,
		className: "isolate z-50",
		children: /* @__PURE__ */ _jsxDEV(TooltipPrimitive.Popup, {
			"data-slot": "tooltip-content",
			className: cn("z-50 inline-flex w-fit max-w-xs origin-(--transform-origin) items-center gap-1.5 rounded-md bg-foreground px-3 py-1.5 text-xs text-background has-data-[slot=kbd]:pr-1.5 data-[side=bottom]:slide-in-from-top-2 data-[side=inline-end]:slide-in-from-left-2 data-[side=inline-start]:slide-in-from-right-2 data-[side=left]:slide-in-from-right-2 data-[side=right]:slide-in-from-left-2 data-[side=top]:slide-in-from-bottom-2 **:data-[slot=kbd]:relative **:data-[slot=kbd]:isolate **:data-[slot=kbd]:z-50 **:data-[slot=kbd]:rounded-sm data-[state=delayed-open]:animate-in data-[state=delayed-open]:fade-in-0 data-[state=delayed-open]:zoom-in-95 data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95", className),
			...props,
			children: [children, /* @__PURE__ */ _jsxDEV(TooltipPrimitive.Arrow, { className: "z-50 size-2.5 translate-y-[calc(-50%-2px)] rotate-45 rounded-[2px] bg-foreground fill-foreground data-[side=bottom]:top-1 data-[side=inline-end]:top-1/2! data-[side=inline-end]:-left-1 data-[side=inline-end]:-translate-y-1/2 data-[side=inline-start]:top-1/2! data-[side=inline-start]:-right-1 data-[side=inline-start]:-translate-y-1/2 data-[side=left]:top-1/2! data-[side=left]:-right-1 data-[side=left]:-translate-y-1/2 data-[side=right]:top-1/2! data-[side=right]:-left-1 data-[side=right]:-translate-y-1/2 data-[side=top]:-bottom-2.5" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 57,
				columnNumber: 11
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 48,
			columnNumber: 9
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 41,
		columnNumber: 7
	}, this) }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 40,
		columnNumber: 5
	}, this);
}
_c4 = TooltipContent;
export { Tooltip, TooltipTrigger, TooltipContent, TooltipProvider };
var _c, _c2, _c3, _c4;
$RefreshReg$(_c, "TooltipProvider");
$RefreshReg$(_c2, "Tooltip");
$RefreshReg$(_c3, "TooltipTrigger");
$RefreshReg$(_c4, "TooltipContent");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/ui/tooltip.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/ui/tooltip.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/ui/tooltip.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/ui/tooltip.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxXQUFXLHdCQUF3QjtBQUU1QyxTQUFTLFVBQVU7OztBQUVuQixTQUFTLGdCQUFnQixFQUN2QixRQUFRLEdBQ1IsR0FBRyxTQUMrQjtDQUNsQyxPQUNFLHdCQUFDLGlCQUFpQixVQUFsQjtFQUNFLGFBQVU7RUFDSDtFQUNQLEdBQUk7Q0FDTDs7Ozs7QUFFTDs7QUFFQSxTQUFTLFFBQVEsRUFBRSxHQUFHLFNBQXNDO0NBQzFELE9BQU8sd0JBQUMsaUJBQWlCLE1BQWxCO0VBQXVCLGFBQVU7RUFBVSxHQUFJO0NBQVE7Ozs7O0FBQ2hFOztBQUVBLFNBQVMsZUFBZSxFQUFFLEdBQUcsU0FBeUM7Q0FDcEUsT0FBTyx3QkFBQyxpQkFBaUIsU0FBbEI7RUFBMEIsYUFBVTtFQUFrQixHQUFJO0NBQVE7Ozs7O0FBQzNFOztBQUVBLFNBQVMsZUFBZSxFQUN0QixXQUNBLE9BQU8sT0FDUCxhQUFhLEdBQ2IsUUFBUSxVQUNSLGNBQWMsR0FDZCxVQUNBLEdBQUcsU0FLQTtDQUNILE9BQ0Usd0JBQUMsaUJBQWlCLFFBQWxCLFlBQ0Usd0JBQUMsaUJBQWlCLFlBQWxCO0VBQ1M7RUFDTTtFQUNQO0VBQ007RUFDWixXQUFVO1lBRVYsd0JBQUMsaUJBQWlCLE9BQWxCO0dBQ0UsYUFBVTtHQUNWLFdBQVcsR0FDVCxtd0JBQ0EsU0FDRjtHQUNBLEdBQUk7YUFOTixDQVFHLFVBQ0Qsd0JBQUMsaUJBQWlCLE9BQWxCLEVBQXdCLFdBQVUsMmhCQUE0aEI7Ozs7V0FDeGlCOzs7Ozs7Q0FDRzs7OztVQUNOOzs7OztBQUU3Qjs7QUFFQSxTQUFTLFNBQVMsZ0JBQWdCLGdCQUFnQiIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJ0b29sdGlwLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyBUb29sdGlwIGFzIFRvb2x0aXBQcmltaXRpdmUgfSBmcm9tIFwiQGJhc2UtdWkvcmVhY3QvdG9vbHRpcFwiXG5cbmltcG9ydCB7IGNuIH0gZnJvbSBcIkAvbGliL3V0aWxzXCJcblxuZnVuY3Rpb24gVG9vbHRpcFByb3ZpZGVyKHtcbiAgZGVsYXkgPSAwLFxuICAuLi5wcm9wc1xufTogVG9vbHRpcFByaW1pdGl2ZS5Qcm92aWRlci5Qcm9wcykge1xuICByZXR1cm4gKFxuICAgIDxUb29sdGlwUHJpbWl0aXZlLlByb3ZpZGVyXG4gICAgICBkYXRhLXNsb3Q9XCJ0b29sdGlwLXByb3ZpZGVyXCJcbiAgICAgIGRlbGF5PXtkZWxheX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmZ1bmN0aW9uIFRvb2x0aXAoeyAuLi5wcm9wcyB9OiBUb29sdGlwUHJpbWl0aXZlLlJvb3QuUHJvcHMpIHtcbiAgcmV0dXJuIDxUb29sdGlwUHJpbWl0aXZlLlJvb3QgZGF0YS1zbG90PVwidG9vbHRpcFwiIHsuLi5wcm9wc30gLz5cbn1cblxuZnVuY3Rpb24gVG9vbHRpcFRyaWdnZXIoeyAuLi5wcm9wcyB9OiBUb29sdGlwUHJpbWl0aXZlLlRyaWdnZXIuUHJvcHMpIHtcbiAgcmV0dXJuIDxUb29sdGlwUHJpbWl0aXZlLlRyaWdnZXIgZGF0YS1zbG90PVwidG9vbHRpcC10cmlnZ2VyXCIgey4uLnByb3BzfSAvPlxufVxuXG5mdW5jdGlvbiBUb29sdGlwQ29udGVudCh7XG4gIGNsYXNzTmFtZSxcbiAgc2lkZSA9IFwidG9wXCIsXG4gIHNpZGVPZmZzZXQgPSA0LFxuICBhbGlnbiA9IFwiY2VudGVyXCIsXG4gIGFsaWduT2Zmc2V0ID0gMCxcbiAgY2hpbGRyZW4sXG4gIC4uLnByb3BzXG59OiBUb29sdGlwUHJpbWl0aXZlLlBvcHVwLlByb3BzICZcbiAgUGljazxcbiAgICBUb29sdGlwUHJpbWl0aXZlLlBvc2l0aW9uZXIuUHJvcHMsXG4gICAgXCJhbGlnblwiIHwgXCJhbGlnbk9mZnNldFwiIHwgXCJzaWRlXCIgfCBcInNpZGVPZmZzZXRcIlxuICA+KSB7XG4gIHJldHVybiAoXG4gICAgPFRvb2x0aXBQcmltaXRpdmUuUG9ydGFsPlxuICAgICAgPFRvb2x0aXBQcmltaXRpdmUuUG9zaXRpb25lclxuICAgICAgICBhbGlnbj17YWxpZ259XG4gICAgICAgIGFsaWduT2Zmc2V0PXthbGlnbk9mZnNldH1cbiAgICAgICAgc2lkZT17c2lkZX1cbiAgICAgICAgc2lkZU9mZnNldD17c2lkZU9mZnNldH1cbiAgICAgICAgY2xhc3NOYW1lPVwiaXNvbGF0ZSB6LTUwXCJcbiAgICAgID5cbiAgICAgICAgPFRvb2x0aXBQcmltaXRpdmUuUG9wdXBcbiAgICAgICAgICBkYXRhLXNsb3Q9XCJ0b29sdGlwLWNvbnRlbnRcIlxuICAgICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgICBcInotNTAgaW5saW5lLWZsZXggdy1maXQgbWF4LXcteHMgb3JpZ2luLSgtLXRyYW5zZm9ybS1vcmlnaW4pIGl0ZW1zLWNlbnRlciBnYXAtMS41IHJvdW5kZWQtbWQgYmctZm9yZWdyb3VuZCBweC0zIHB5LTEuNSB0ZXh0LXhzIHRleHQtYmFja2dyb3VuZCBoYXMtZGF0YS1bc2xvdD1rYmRdOnByLTEuNSBkYXRhLVtzaWRlPWJvdHRvbV06c2xpZGUtaW4tZnJvbS10b3AtMiBkYXRhLVtzaWRlPWlubGluZS1lbmRdOnNsaWRlLWluLWZyb20tbGVmdC0yIGRhdGEtW3NpZGU9aW5saW5lLXN0YXJ0XTpzbGlkZS1pbi1mcm9tLXJpZ2h0LTIgZGF0YS1bc2lkZT1sZWZ0XTpzbGlkZS1pbi1mcm9tLXJpZ2h0LTIgZGF0YS1bc2lkZT1yaWdodF06c2xpZGUtaW4tZnJvbS1sZWZ0LTIgZGF0YS1bc2lkZT10b3BdOnNsaWRlLWluLWZyb20tYm90dG9tLTIgKio6ZGF0YS1bc2xvdD1rYmRdOnJlbGF0aXZlICoqOmRhdGEtW3Nsb3Q9a2JkXTppc29sYXRlICoqOmRhdGEtW3Nsb3Q9a2JkXTp6LTUwICoqOmRhdGEtW3Nsb3Q9a2JkXTpyb3VuZGVkLXNtIGRhdGEtW3N0YXRlPWRlbGF5ZWQtb3Blbl06YW5pbWF0ZS1pbiBkYXRhLVtzdGF0ZT1kZWxheWVkLW9wZW5dOmZhZGUtaW4tMCBkYXRhLVtzdGF0ZT1kZWxheWVkLW9wZW5dOnpvb20taW4tOTUgZGF0YS1vcGVuOmFuaW1hdGUtaW4gZGF0YS1vcGVuOmZhZGUtaW4tMCBkYXRhLW9wZW46em9vbS1pbi05NSBkYXRhLWNsb3NlZDphbmltYXRlLW91dCBkYXRhLWNsb3NlZDpmYWRlLW91dC0wIGRhdGEtY2xvc2VkOnpvb20tb3V0LTk1XCIsXG4gICAgICAgICAgICBjbGFzc05hbWVcbiAgICAgICAgICApfVxuICAgICAgICAgIHsuLi5wcm9wc31cbiAgICAgICAgPlxuICAgICAgICAgIHtjaGlsZHJlbn1cbiAgICAgICAgICA8VG9vbHRpcFByaW1pdGl2ZS5BcnJvdyBjbGFzc05hbWU9XCJ6LTUwIHNpemUtMi41IHRyYW5zbGF0ZS15LVtjYWxjKC01MCUtMnB4KV0gcm90YXRlLTQ1IHJvdW5kZWQtWzJweF0gYmctZm9yZWdyb3VuZCBmaWxsLWZvcmVncm91bmQgZGF0YS1bc2lkZT1ib3R0b21dOnRvcC0xIGRhdGEtW3NpZGU9aW5saW5lLWVuZF06dG9wLTEvMiEgZGF0YS1bc2lkZT1pbmxpbmUtZW5kXTotbGVmdC0xIGRhdGEtW3NpZGU9aW5saW5lLWVuZF06LXRyYW5zbGF0ZS15LTEvMiBkYXRhLVtzaWRlPWlubGluZS1zdGFydF06dG9wLTEvMiEgZGF0YS1bc2lkZT1pbmxpbmUtc3RhcnRdOi1yaWdodC0xIGRhdGEtW3NpZGU9aW5saW5lLXN0YXJ0XTotdHJhbnNsYXRlLXktMS8yIGRhdGEtW3NpZGU9bGVmdF06dG9wLTEvMiEgZGF0YS1bc2lkZT1sZWZ0XTotcmlnaHQtMSBkYXRhLVtzaWRlPWxlZnRdOi10cmFuc2xhdGUteS0xLzIgZGF0YS1bc2lkZT1yaWdodF06dG9wLTEvMiEgZGF0YS1bc2lkZT1yaWdodF06LWxlZnQtMSBkYXRhLVtzaWRlPXJpZ2h0XTotdHJhbnNsYXRlLXktMS8yIGRhdGEtW3NpZGU9dG9wXTotYm90dG9tLTIuNVwiIC8+XG4gICAgICAgIDwvVG9vbHRpcFByaW1pdGl2ZS5Qb3B1cD5cbiAgICAgIDwvVG9vbHRpcFByaW1pdGl2ZS5Qb3NpdGlvbmVyPlxuICAgIDwvVG9vbHRpcFByaW1pdGl2ZS5Qb3J0YWw+XG4gIClcbn1cblxuZXhwb3J0IHsgVG9vbHRpcCwgVG9vbHRpcFRyaWdnZXIsIFRvb2x0aXBDb250ZW50LCBUb29sdGlwUHJvdmlkZXIgfVxuIl19