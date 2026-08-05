import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/ui/collapsible.tsx");const _jsxDEV = __vite__cjsImport1_react_jsxDevRuntime["jsxDEV"];import { Collapsible as CollapsiblePrimitive } from "/node_modules/.vite/deps/@base-ui_react_collapsible.js?v=847a4def";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/ui/collapsible.tsx";
import __vite__cjsImport1_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
function Collapsible({ ...props }) {
	return /* @__PURE__ */ _jsxDEV(CollapsiblePrimitive.Root, {
		"data-slot": "collapsible",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 4,
		columnNumber: 10
	}, this);
}
_c = Collapsible;
function CollapsibleTrigger({ ...props }) {
	return /* @__PURE__ */ _jsxDEV(CollapsiblePrimitive.Trigger, {
		"data-slot": "collapsible-trigger",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 9,
		columnNumber: 5
	}, this);
}
_c2 = CollapsibleTrigger;
function CollapsibleContent({ ...props }) {
	return /* @__PURE__ */ _jsxDEV(CollapsiblePrimitive.Panel, {
		"data-slot": "collapsible-content",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 15,
		columnNumber: 5
	}, this);
}
_c3 = CollapsibleContent;
export { Collapsible, CollapsibleTrigger, CollapsibleContent };
var _c, _c2, _c3;
$RefreshReg$(_c, "Collapsible");
$RefreshReg$(_c2, "CollapsibleTrigger");
$RefreshReg$(_c3, "CollapsibleContent");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/ui/collapsible.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/ui/collapsible.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/ui/collapsible.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/ui/collapsible.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxlQUFlLDRCQUE0Qjs7O0FBRXBELFNBQVMsWUFBWSxFQUFFLEdBQUcsU0FBMEM7Q0FDbEUsT0FBTyx3QkFBQyxxQkFBcUIsTUFBdEI7RUFBMkIsYUFBVTtFQUFjLEdBQUk7Q0FBUTs7Ozs7QUFDeEU7O0FBRUEsU0FBUyxtQkFBbUIsRUFBRSxHQUFHLFNBQTZDO0NBQzVFLE9BQ0Usd0JBQUMscUJBQXFCLFNBQXRCO0VBQThCLGFBQVU7RUFBc0IsR0FBSTtDQUFROzs7OztBQUU5RTs7QUFFQSxTQUFTLG1CQUFtQixFQUFFLEdBQUcsU0FBMkM7Q0FDMUUsT0FDRSx3QkFBQyxxQkFBcUIsT0FBdEI7RUFBNEIsYUFBVTtFQUFzQixHQUFJO0NBQVE7Ozs7O0FBRTVFOztBQUVBLFNBQVMsYUFBYSxvQkFBb0IiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiY29sbGFwc2libGUudHN4Il0sInZlcnNpb24iOjMsInNvdXJjZXNDb250ZW50IjpbImltcG9ydCB7IENvbGxhcHNpYmxlIGFzIENvbGxhcHNpYmxlUHJpbWl0aXZlIH0gZnJvbSBcIkBiYXNlLXVpL3JlYWN0L2NvbGxhcHNpYmxlXCJcblxuZnVuY3Rpb24gQ29sbGFwc2libGUoeyAuLi5wcm9wcyB9OiBDb2xsYXBzaWJsZVByaW1pdGl2ZS5Sb290LlByb3BzKSB7XG4gIHJldHVybiA8Q29sbGFwc2libGVQcmltaXRpdmUuUm9vdCBkYXRhLXNsb3Q9XCJjb2xsYXBzaWJsZVwiIHsuLi5wcm9wc30gLz5cbn1cblxuZnVuY3Rpb24gQ29sbGFwc2libGVUcmlnZ2VyKHsgLi4ucHJvcHMgfTogQ29sbGFwc2libGVQcmltaXRpdmUuVHJpZ2dlci5Qcm9wcykge1xuICByZXR1cm4gKFxuICAgIDxDb2xsYXBzaWJsZVByaW1pdGl2ZS5UcmlnZ2VyIGRhdGEtc2xvdD1cImNvbGxhcHNpYmxlLXRyaWdnZXJcIiB7Li4ucHJvcHN9IC8+XG4gIClcbn1cblxuZnVuY3Rpb24gQ29sbGFwc2libGVDb250ZW50KHsgLi4ucHJvcHMgfTogQ29sbGFwc2libGVQcmltaXRpdmUuUGFuZWwuUHJvcHMpIHtcbiAgcmV0dXJuIChcbiAgICA8Q29sbGFwc2libGVQcmltaXRpdmUuUGFuZWwgZGF0YS1zbG90PVwiY29sbGFwc2libGUtY29udGVudFwiIHsuLi5wcm9wc30gLz5cbiAgKVxufVxuXG5leHBvcnQgeyBDb2xsYXBzaWJsZSwgQ29sbGFwc2libGVUcmlnZ2VyLCBDb2xsYXBzaWJsZUNvbnRlbnQgfVxuIl19