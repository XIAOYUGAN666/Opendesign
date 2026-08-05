import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/runStatus/RunStatusPanel.tsx");const useEffect = __vite__cjsImport0_react["useEffect"]; const useRef = __vite__cjsImport0_react["useRef"];const _jsxDEV = __vite__cjsImport2_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { cn } from "/src/lib/utils.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/runStatus/RunStatusPanel.tsx";
import __vite__cjsImport2_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
export const RUN_STATUS_PANEL_ID = "run-status-panel";
export function RunStatusPanel({ open, returnFocusRef, children }) {
	_s();
	const shellRef = useRef(null);
	const previousOpenRef = useRef(open);
	useEffect(() => {
		if (previousOpenRef.current && !open && shellRef.current?.contains(document.activeElement)) {
			returnFocusRef.current?.focus();
		}
		previousOpenRef.current = open;
	}, [open, returnFocusRef]);
	return /* @__PURE__ */ _jsxDEV("div", {
		ref: shellRef,
		id: RUN_STATUS_PANEL_ID,
		"data-slot": "run-status-panel-shell",
		"data-state": open ? "open" : "closed",
		"aria-hidden": !open,
		inert: !open,
		className: cn("h-full min-h-0 shrink-0 overflow-hidden transition-[width] duration-[220ms] ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none", open ? "w-[var(--run-status-panel-width)]" : "pointer-events-none w-0"),
		children: /* @__PURE__ */ _jsxDEV("aside", {
			"aria-label": "任务状态",
			className: "h-full min-h-0 w-[var(--run-status-panel-width)] overflow-y-auto bg-chrome p-3 text-chrome-foreground",
			children: /* @__PURE__ */ _jsxDEV("div", {
				className: "space-y-2",
				children
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 50,
				columnNumber: 9
			}, this)
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 46,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 32,
		columnNumber: 5
	}, this);
}
_s(RunStatusPanel, "5lEJ2PwKorEI8ArZWK5Kjy3kB48=");
_c = RunStatusPanel;
var _c;
$RefreshReg$(_c, "RunStatusPanel");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/runStatus/RunStatusPanel.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/runStatus/RunStatusPanel.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/runStatus/RunStatusPanel.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/runStatus/RunStatusPanel.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxXQUFXLGNBQThDO0FBQ2xFLFNBQVMsVUFBVTs7OztBQUVuQixPQUFPLE1BQU0sc0JBQXNCO0FBUW5DLE9BQU8sU0FBUyxlQUFlLEVBQzdCLE1BQ0EsZ0JBQ0EsWUFDc0I7O0NBQ3RCLE1BQU0sV0FBVyxPQUF1QixJQUFJO0NBQzVDLE1BQU0sa0JBQWtCLE9BQU8sSUFBSTtDQUVuQyxnQkFBZ0I7RUFDZCxJQUNFLGdCQUFnQixXQUNoQixDQUFDLFFBQ0QsU0FBUyxTQUFTLFNBQVMsU0FBUyxhQUFhLEdBQ2pEO0dBQ0EsZUFBZSxTQUFTLE1BQU07RUFDaEM7RUFDQSxnQkFBZ0IsVUFBVTtDQUM1QixHQUFHLENBQUMsTUFBTSxjQUFjLENBQUM7Q0FFekIsT0FDRSx3QkFBQyxPQUFEO0VBQ0UsS0FBSztFQUNMLElBQUk7RUFDSixhQUFVO0VBQ1YsY0FBWSxPQUFPLFNBQVM7RUFDNUIsZUFBYSxDQUFDO0VBQ2QsT0FBTyxDQUFDO0VBQ1IsV0FBVyxHQUNULGdKQUNBLE9BQ0ksc0NBQ0EseUJBQ047WUFFQSx3QkFBQyxTQUFEO0dBQ0UsY0FBVztHQUNYLFdBQVU7YUFFVix3QkFBQyxPQUFEO0lBQUssV0FBVTtJQUFhO0dBQWM7Ozs7O0VBQ3JDOzs7OztDQUNKOzs7OztBQUVUIiwibmFtZXMiOltdLCJzb3VyY2VzIjpbIlJ1blN0YXR1c1BhbmVsLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyB1c2VFZmZlY3QsIHVzZVJlZiwgdHlwZSBSZWFjdE5vZGUsIHR5cGUgUmVmT2JqZWN0IH0gZnJvbSBcInJlYWN0XCI7XG5pbXBvcnQgeyBjbiB9IGZyb20gXCJAL2xpYi91dGlsc1wiO1xuXG5leHBvcnQgY29uc3QgUlVOX1NUQVRVU19QQU5FTF9JRCA9IFwicnVuLXN0YXR1cy1wYW5lbFwiO1xuXG50eXBlIFJ1blN0YXR1c1BhbmVsUHJvcHMgPSB7XG4gIG9wZW46IGJvb2xlYW47XG4gIHJldHVybkZvY3VzUmVmOiBSZWZPYmplY3Q8SFRNTEJ1dHRvbkVsZW1lbnQgfCBudWxsPjtcbiAgY2hpbGRyZW46IFJlYWN0Tm9kZTtcbn07XG5cbmV4cG9ydCBmdW5jdGlvbiBSdW5TdGF0dXNQYW5lbCh7XG4gIG9wZW4sXG4gIHJldHVybkZvY3VzUmVmLFxuICBjaGlsZHJlbixcbn06IFJ1blN0YXR1c1BhbmVsUHJvcHMpIHtcbiAgY29uc3Qgc2hlbGxSZWYgPSB1c2VSZWY8SFRNTERpdkVsZW1lbnQ+KG51bGwpO1xuICBjb25zdCBwcmV2aW91c09wZW5SZWYgPSB1c2VSZWYob3Blbik7XG5cbiAgdXNlRWZmZWN0KCgpID0+IHtcbiAgICBpZiAoXG4gICAgICBwcmV2aW91c09wZW5SZWYuY3VycmVudCAmJlxuICAgICAgIW9wZW4gJiZcbiAgICAgIHNoZWxsUmVmLmN1cnJlbnQ/LmNvbnRhaW5zKGRvY3VtZW50LmFjdGl2ZUVsZW1lbnQpXG4gICAgKSB7XG4gICAgICByZXR1cm5Gb2N1c1JlZi5jdXJyZW50Py5mb2N1cygpO1xuICAgIH1cbiAgICBwcmV2aW91c09wZW5SZWYuY3VycmVudCA9IG9wZW47XG4gIH0sIFtvcGVuLCByZXR1cm5Gb2N1c1JlZl0pO1xuXG4gIHJldHVybiAoXG4gICAgPGRpdlxuICAgICAgcmVmPXtzaGVsbFJlZn1cbiAgICAgIGlkPXtSVU5fU1RBVFVTX1BBTkVMX0lEfVxuICAgICAgZGF0YS1zbG90PVwicnVuLXN0YXR1cy1wYW5lbC1zaGVsbFwiXG4gICAgICBkYXRhLXN0YXRlPXtvcGVuID8gXCJvcGVuXCIgOiBcImNsb3NlZFwifVxuICAgICAgYXJpYS1oaWRkZW49eyFvcGVufVxuICAgICAgaW5lcnQ9eyFvcGVufVxuICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgXCJoLWZ1bGwgbWluLWgtMCBzaHJpbmstMCBvdmVyZmxvdy1oaWRkZW4gdHJhbnNpdGlvbi1bd2lkdGhdIGR1cmF0aW9uLVsyMjBtc10gZWFzZS1bY3ViaWMtYmV6aWVyKDAuMjIsMSwwLjM2LDEpXSBtb3Rpb24tcmVkdWNlOnRyYW5zaXRpb24tbm9uZVwiLFxuICAgICAgICBvcGVuXG4gICAgICAgICAgPyBcInctW3ZhcigtLXJ1bi1zdGF0dXMtcGFuZWwtd2lkdGgpXVwiXG4gICAgICAgICAgOiBcInBvaW50ZXItZXZlbnRzLW5vbmUgdy0wXCIsXG4gICAgICApfVxuICAgID5cbiAgICAgIDxhc2lkZVxuICAgICAgICBhcmlhLWxhYmVsPVwi5Lu75Yqh54q25oCBXCJcbiAgICAgICAgY2xhc3NOYW1lPVwiaC1mdWxsIG1pbi1oLTAgdy1bdmFyKC0tcnVuLXN0YXR1cy1wYW5lbC13aWR0aCldIG92ZXJmbG93LXktYXV0byBiZy1jaHJvbWUgcC0zIHRleHQtY2hyb21lLWZvcmVncm91bmRcIlxuICAgICAgPlxuICAgICAgICA8ZGl2IGNsYXNzTmFtZT1cInNwYWNlLXktMlwiPntjaGlsZHJlbn08L2Rpdj5cbiAgICAgIDwvYXNpZGU+XG4gICAgPC9kaXY+XG4gICk7XG59XG4iXX0=