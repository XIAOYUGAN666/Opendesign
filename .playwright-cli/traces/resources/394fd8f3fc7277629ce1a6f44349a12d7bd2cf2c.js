import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/shell/WindowTitleBar.tsx");import.meta.env = {"BASE_URL": "/", "DEV": true, "MODE": "development", "PROD": false, "SSR": false};const _jsxDEV = __vite__cjsImport5_react_jsxDevRuntime["jsxDEV"];import { Button, buttonInteractionClasses } from "/src/components/ui/button.tsx";
import { cn } from "/src/lib/utils.ts";
import { useAppNavigation } from "/src/navigation/AppNavigation.tsx";
import { getCurrentWindow } from "/node_modules/.vite/deps/@tauri-apps_api_window.js?v=edca1ef4";
import { ArrowLeftIcon, ArrowRightIcon, MinusIcon, PanelLeftIcon, PanelRightIcon, SquareIcon, XIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/shell/WindowTitleBar.tsx";
import __vite__cjsImport5_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
export function WindowTitleBar() {
	_s();
	const navigation = useAppNavigation();
	const sidebarLabel = navigation.sidebarOpen ? "折叠侧栏" : "展开侧栏";
	const SidebarIcon = navigation.sidebarOpen ? PanelLeftIcon : PanelRightIcon;
	return /* @__PURE__ */ _jsxDEV("header", {
		"aria-label": "窗口控制栏",
		"data-tauri-drag-region": true,
		className: "app-titlebar flex h-10 shrink-0 items-center justify-between bg-chrome text-chrome-foreground",
		children: [/* @__PURE__ */ _jsxDEV("div", {
			className: "flex h-full items-center px-2",
			children: [
				/* @__PURE__ */ _jsxDEV(TitleBarButton, {
					"aria-label": sidebarLabel,
					onClick: navigation.toggleSidebar,
					children: /* @__PURE__ */ _jsxDEV(SidebarIcon, { className: "size-4" }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 31,
						columnNumber: 11
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 30,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV(TitleBarButton, {
					"aria-label": "后退",
					onClick: navigation.goBack,
					disabled: !navigation.canGoBack,
					children: /* @__PURE__ */ _jsxDEV(ArrowLeftIcon, { className: "size-4" }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 38,
						columnNumber: 11
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 33,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV(TitleBarButton, {
					"aria-label": "前进",
					onClick: navigation.goForward,
					disabled: !navigation.canGoForward,
					children: /* @__PURE__ */ _jsxDEV(ArrowRightIcon, { className: "size-4" }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 45,
						columnNumber: 11
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 40,
					columnNumber: 9
				}, this)
			]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 29,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("div", {
			className: "flex h-full items-center",
			children: [
				/* @__PURE__ */ _jsxDEV(WindowButton, {
					"aria-label": "最小化",
					onClick: () => runWindowAction("minimize"),
					children: /* @__PURE__ */ _jsxDEV(MinusIcon, { className: "size-4" }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 51,
						columnNumber: 11
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 50,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV(WindowButton, {
					"aria-label": "最大化或还原",
					onClick: () => runWindowAction("toggleMaximize"),
					children: /* @__PURE__ */ _jsxDEV(SquareIcon, { className: "size-3.5" }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 57,
						columnNumber: 11
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 53,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV(WindowButton, {
					"aria-label": "关闭",
					className: "hover:bg-red-500 hover:text-white",
					onClick: () => runWindowAction("close"),
					children: /* @__PURE__ */ _jsxDEV(XIcon, { className: "size-4" }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 64,
						columnNumber: 11
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 59,
					columnNumber: 9
				}, this)
			]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 49,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 24,
		columnNumber: 5
	}, this);
}
_s(WindowTitleBar, "vsLT5w5vwB39SewNPzj9iiIBi9Q=", false, function() {
	return [useAppNavigation];
});
_c = WindowTitleBar;
function runWindowAction(action) {
	try {
		const appWindow = getCurrentWindow();
		const task = action === "minimize" ? appWindow.minimize() : action === "toggleMaximize" ? appWindow.toggleMaximize() : appWindow.close();
		void task.catch((error) => logWindowActionError(action, error));
	} catch (error) {
		logWindowActionError(action, error);
	}
}
function logWindowActionError(action, error) {
	if (import.meta.env.DEV) {
		console.warn(`Tauri window action "${action}" is unavailable.`, error);
	}
}
function TitleBarButton({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(Button, {
		type: "button",
		variant: "ghost",
		size: "icon",
		className: cn("size-8 rounded-md text-muted-foreground", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 100,
		columnNumber: 5
	}, this);
}
_c2 = TitleBarButton;
function WindowButton({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV("button", {
		type: "button",
		className: cn(buttonInteractionClasses, "flex h-10 w-12 items-center justify-center text-muted-foreground hover:bg-muted hover:text-foreground disabled:pointer-events-none disabled:opacity-40", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 115,
		columnNumber: 5
	}, this);
}
_c3 = WindowButton;
var _c, _c2, _c3;
$RefreshReg$(_c, "WindowTitleBar");
$RefreshReg$(_c2, "TitleBarButton");
$RefreshReg$(_c3, "WindowButton");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/shell/WindowTitleBar.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/shell/WindowTitleBar.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/shell/WindowTitleBar.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/shell/WindowTitleBar.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQ0EsU0FBUyxRQUFRLGdDQUFnQztBQUNqRCxTQUFTLFVBQVU7QUFDbkIsU0FBUyx3QkFBd0I7QUFDakMsU0FBUyx3QkFBd0I7QUFDakMsU0FDRSxlQUNBLGdCQUNBLFdBQ0EsZUFDQSxnQkFDQSxZQUNBLGFBQ0s7Ozs7QUFFUCxPQUFPLFNBQVMsaUJBQWlCOztDQUMvQixNQUFNLGFBQWEsaUJBQWlCO0NBQ3BDLE1BQU0sZUFBZSxXQUFXLGNBQWMsU0FBUztDQUN2RCxNQUFNLGNBQWMsV0FBVyxjQUMzQixnQkFDQTtDQUVKLE9BQ0Usd0JBQUMsVUFBRDtFQUNFLGNBQVc7RUFDWDtFQUNBLFdBQVU7WUFIWixDQUtFLHdCQUFDLE9BQUQ7R0FBSyxXQUFVO2FBQWY7SUFDRSx3QkFBQyxnQkFBRDtLQUFnQixjQUFZO0tBQWMsU0FBUyxXQUFXO2VBQzVELHdCQUFDLGFBQUQsRUFBYSxXQUFVLFNBQVU7Ozs7O0lBQ25COzs7OztJQUNoQix3QkFBQyxnQkFBRDtLQUNFLGNBQVc7S0FDWCxTQUFTLFdBQVc7S0FDcEIsVUFBVSxDQUFDLFdBQVc7ZUFFdEIsd0JBQUMsZUFBRCxFQUFlLFdBQVUsU0FBVTs7Ozs7SUFDckI7Ozs7O0lBQ2hCLHdCQUFDLGdCQUFEO0tBQ0UsY0FBVztLQUNYLFNBQVMsV0FBVztLQUNwQixVQUFVLENBQUMsV0FBVztlQUV0Qix3QkFBQyxnQkFBRCxFQUFnQixXQUFVLFNBQVU7Ozs7O0lBQ3RCOzs7OztHQUNiOzs7OztZQUVMLHdCQUFDLE9BQUQ7R0FBSyxXQUFVO2FBQWY7SUFDRSx3QkFBQyxjQUFEO0tBQWMsY0FBVztLQUFNLGVBQWUsZ0JBQWdCLFVBQVU7ZUFDdEUsd0JBQUMsV0FBRCxFQUFXLFdBQVUsU0FBVTs7Ozs7SUFDbkI7Ozs7O0lBQ2Qsd0JBQUMsY0FBRDtLQUNFLGNBQVc7S0FDWCxlQUFlLGdCQUFnQixnQkFBZ0I7ZUFFL0Msd0JBQUMsWUFBRCxFQUFZLFdBQVUsV0FBWTs7Ozs7SUFDdEI7Ozs7O0lBQ2Qsd0JBQUMsY0FBRDtLQUNFLGNBQVc7S0FDWCxXQUFVO0tBQ1YsZUFBZSxnQkFBZ0IsT0FBTztlQUV0Qyx3QkFBQyxPQUFELEVBQU8sV0FBVSxTQUFVOzs7OztJQUNmOzs7OztHQUNYOzs7OztVQUNDOzs7Ozs7QUFFWjs7Ozs7QUFJQSxTQUFTLGdCQUFnQixRQUFzQjtDQUM3QyxJQUFJO0VBQ0YsTUFBTSxZQUFZLGlCQUFpQjtFQUNuQyxNQUFNLE9BQ0osV0FBVyxhQUNQLFVBQVUsU0FBUyxJQUNuQixXQUFXLG1CQUNULFVBQVUsZUFBZSxJQUN6QixVQUFVLE1BQU07RUFFeEIsS0FBSyxLQUFLLE9BQU8sVUFBbUIscUJBQXFCLFFBQVEsS0FBSyxDQUFDO0NBQ3pFLFNBQVMsT0FBTztFQUNkLHFCQUFxQixRQUFRLEtBQUs7Q0FDcEM7QUFDRjtBQUVBLFNBQVMscUJBQXFCLFFBQXNCLE9BQWdCO0NBQ2xFLElBQUksT0FBTyxLQUFLLElBQUksS0FBSztFQUN2QixRQUFRLEtBQUssd0JBQXdCLE9BQU8sb0JBQW9CLEtBQUs7Q0FDdkU7QUFDRjtBQUVBLFNBQVMsZUFBZSxFQUN0QixXQUNBLEdBQUcsU0FDb0M7Q0FDdkMsT0FDRSx3QkFBQyxRQUFEO0VBQ0UsTUFBSztFQUNMLFNBQVE7RUFDUixNQUFLO0VBQ0wsV0FBVyxHQUFHLDJDQUEyQyxTQUFTO0VBQ2xFLEdBQUk7Q0FDTDs7Ozs7QUFFTDs7QUFFQSxTQUFTLGFBQWEsRUFDcEIsV0FDQSxHQUFHLFNBQytCO0NBQ2xDLE9BQ0Usd0JBQUMsVUFBRDtFQUNFLE1BQUs7RUFDTCxXQUFXLEdBQ1QsMEJBQ0EsMEpBQ0EsU0FDRjtFQUNBLEdBQUk7Q0FDTDs7Ozs7QUFFTCIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJXaW5kb3dUaXRsZUJhci50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHR5cGUgeyBDb21wb25lbnRQcm9wc1dpdGhSZWYgfSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB7IEJ1dHRvbiwgYnV0dG9uSW50ZXJhY3Rpb25DbGFzc2VzIH0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9idXR0b25cIjtcbmltcG9ydCB7IGNuIH0gZnJvbSBcIkAvbGliL3V0aWxzXCI7XG5pbXBvcnQgeyB1c2VBcHBOYXZpZ2F0aW9uIH0gZnJvbSBcIkAvbmF2aWdhdGlvbi9BcHBOYXZpZ2F0aW9uXCI7XG5pbXBvcnQgeyBnZXRDdXJyZW50V2luZG93IH0gZnJvbSBcIkB0YXVyaS1hcHBzL2FwaS93aW5kb3dcIjtcbmltcG9ydCB7XG4gIEFycm93TGVmdEljb24sXG4gIEFycm93UmlnaHRJY29uLFxuICBNaW51c0ljb24sXG4gIFBhbmVsTGVmdEljb24sXG4gIFBhbmVsUmlnaHRJY29uLFxuICBTcXVhcmVJY29uLFxuICBYSWNvbixcbn0gZnJvbSBcImx1Y2lkZS1yZWFjdFwiO1xuXG5leHBvcnQgZnVuY3Rpb24gV2luZG93VGl0bGVCYXIoKSB7XG4gIGNvbnN0IG5hdmlnYXRpb24gPSB1c2VBcHBOYXZpZ2F0aW9uKCk7XG4gIGNvbnN0IHNpZGViYXJMYWJlbCA9IG5hdmlnYXRpb24uc2lkZWJhck9wZW4gPyBcIuaKmOWPoOS+p+agj1wiIDogXCLlsZXlvIDkvqfmoI9cIjtcbiAgY29uc3QgU2lkZWJhckljb24gPSBuYXZpZ2F0aW9uLnNpZGViYXJPcGVuXG4gICAgPyBQYW5lbExlZnRJY29uXG4gICAgOiBQYW5lbFJpZ2h0SWNvbjtcblxuICByZXR1cm4gKFxuICAgIDxoZWFkZXJcbiAgICAgIGFyaWEtbGFiZWw9XCLnqpflj6PmjqfliLbmoI9cIlxuICAgICAgZGF0YS10YXVyaS1kcmFnLXJlZ2lvblxuICAgICAgY2xhc3NOYW1lPVwiYXBwLXRpdGxlYmFyIGZsZXggaC0xMCBzaHJpbmstMCBpdGVtcy1jZW50ZXIganVzdGlmeS1iZXR3ZWVuIGJnLWNocm9tZSB0ZXh0LWNocm9tZS1mb3JlZ3JvdW5kXCJcbiAgICA+XG4gICAgICA8ZGl2IGNsYXNzTmFtZT1cImZsZXggaC1mdWxsIGl0ZW1zLWNlbnRlciBweC0yXCI+XG4gICAgICAgIDxUaXRsZUJhckJ1dHRvbiBhcmlhLWxhYmVsPXtzaWRlYmFyTGFiZWx9IG9uQ2xpY2s9e25hdmlnYXRpb24udG9nZ2xlU2lkZWJhcn0+XG4gICAgICAgICAgPFNpZGViYXJJY29uIGNsYXNzTmFtZT1cInNpemUtNFwiIC8+XG4gICAgICAgIDwvVGl0bGVCYXJCdXR0b24+XG4gICAgICAgIDxUaXRsZUJhckJ1dHRvblxuICAgICAgICAgIGFyaWEtbGFiZWw9XCLlkI7pgIBcIlxuICAgICAgICAgIG9uQ2xpY2s9e25hdmlnYXRpb24uZ29CYWNrfVxuICAgICAgICAgIGRpc2FibGVkPXshbmF2aWdhdGlvbi5jYW5Hb0JhY2t9XG4gICAgICAgID5cbiAgICAgICAgICA8QXJyb3dMZWZ0SWNvbiBjbGFzc05hbWU9XCJzaXplLTRcIiAvPlxuICAgICAgICA8L1RpdGxlQmFyQnV0dG9uPlxuICAgICAgICA8VGl0bGVCYXJCdXR0b25cbiAgICAgICAgICBhcmlhLWxhYmVsPVwi5YmN6L+bXCJcbiAgICAgICAgICBvbkNsaWNrPXtuYXZpZ2F0aW9uLmdvRm9yd2FyZH1cbiAgICAgICAgICBkaXNhYmxlZD17IW5hdmlnYXRpb24uY2FuR29Gb3J3YXJkfVxuICAgICAgICA+XG4gICAgICAgICAgPEFycm93UmlnaHRJY29uIGNsYXNzTmFtZT1cInNpemUtNFwiIC8+XG4gICAgICAgIDwvVGl0bGVCYXJCdXR0b24+XG4gICAgICA8L2Rpdj5cblxuICAgICAgPGRpdiBjbGFzc05hbWU9XCJmbGV4IGgtZnVsbCBpdGVtcy1jZW50ZXJcIj5cbiAgICAgICAgPFdpbmRvd0J1dHRvbiBhcmlhLWxhYmVsPVwi5pyA5bCP5YyWXCIgb25DbGljaz17KCkgPT4gcnVuV2luZG93QWN0aW9uKFwibWluaW1pemVcIil9PlxuICAgICAgICAgIDxNaW51c0ljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgLz5cbiAgICAgICAgPC9XaW5kb3dCdXR0b24+XG4gICAgICAgIDxXaW5kb3dCdXR0b25cbiAgICAgICAgICBhcmlhLWxhYmVsPVwi5pyA5aSn5YyW5oiW6L+Y5Y6fXCJcbiAgICAgICAgICBvbkNsaWNrPXsoKSA9PiBydW5XaW5kb3dBY3Rpb24oXCJ0b2dnbGVNYXhpbWl6ZVwiKX1cbiAgICAgICAgPlxuICAgICAgICAgIDxTcXVhcmVJY29uIGNsYXNzTmFtZT1cInNpemUtMy41XCIgLz5cbiAgICAgICAgPC9XaW5kb3dCdXR0b24+XG4gICAgICAgIDxXaW5kb3dCdXR0b25cbiAgICAgICAgICBhcmlhLWxhYmVsPVwi5YWz6ZetXCJcbiAgICAgICAgICBjbGFzc05hbWU9XCJob3ZlcjpiZy1yZWQtNTAwIGhvdmVyOnRleHQtd2hpdGVcIlxuICAgICAgICAgIG9uQ2xpY2s9eygpID0+IHJ1bldpbmRvd0FjdGlvbihcImNsb3NlXCIpfVxuICAgICAgICA+XG4gICAgICAgICAgPFhJY29uIGNsYXNzTmFtZT1cInNpemUtNFwiIC8+XG4gICAgICAgIDwvV2luZG93QnV0dG9uPlxuICAgICAgPC9kaXY+XG4gICAgPC9oZWFkZXI+XG4gICk7XG59XG5cbnR5cGUgV2luZG93QWN0aW9uID0gXCJtaW5pbWl6ZVwiIHwgXCJ0b2dnbGVNYXhpbWl6ZVwiIHwgXCJjbG9zZVwiO1xuXG5mdW5jdGlvbiBydW5XaW5kb3dBY3Rpb24oYWN0aW9uOiBXaW5kb3dBY3Rpb24pIHtcbiAgdHJ5IHtcbiAgICBjb25zdCBhcHBXaW5kb3cgPSBnZXRDdXJyZW50V2luZG93KCk7XG4gICAgY29uc3QgdGFzayA9XG4gICAgICBhY3Rpb24gPT09IFwibWluaW1pemVcIlxuICAgICAgICA/IGFwcFdpbmRvdy5taW5pbWl6ZSgpXG4gICAgICAgIDogYWN0aW9uID09PSBcInRvZ2dsZU1heGltaXplXCJcbiAgICAgICAgICA/IGFwcFdpbmRvdy50b2dnbGVNYXhpbWl6ZSgpXG4gICAgICAgICAgOiBhcHBXaW5kb3cuY2xvc2UoKTtcblxuICAgIHZvaWQgdGFzay5jYXRjaCgoZXJyb3I6IHVua25vd24pID0+IGxvZ1dpbmRvd0FjdGlvbkVycm9yKGFjdGlvbiwgZXJyb3IpKTtcbiAgfSBjYXRjaCAoZXJyb3IpIHtcbiAgICBsb2dXaW5kb3dBY3Rpb25FcnJvcihhY3Rpb24sIGVycm9yKTtcbiAgfVxufVxuXG5mdW5jdGlvbiBsb2dXaW5kb3dBY3Rpb25FcnJvcihhY3Rpb246IFdpbmRvd0FjdGlvbiwgZXJyb3I6IHVua25vd24pIHtcbiAgaWYgKGltcG9ydC5tZXRhLmVudi5ERVYpIHtcbiAgICBjb25zb2xlLndhcm4oYFRhdXJpIHdpbmRvdyBhY3Rpb24gXCIke2FjdGlvbn1cIiBpcyB1bmF2YWlsYWJsZS5gLCBlcnJvcik7XG4gIH1cbn1cblxuZnVuY3Rpb24gVGl0bGVCYXJCdXR0b24oe1xuICBjbGFzc05hbWUsXG4gIC4uLnByb3BzXG59OiBDb21wb25lbnRQcm9wc1dpdGhSZWY8dHlwZW9mIEJ1dHRvbj4pIHtcbiAgcmV0dXJuIChcbiAgICA8QnV0dG9uXG4gICAgICB0eXBlPVwiYnV0dG9uXCJcbiAgICAgIHZhcmlhbnQ9XCJnaG9zdFwiXG4gICAgICBzaXplPVwiaWNvblwiXG4gICAgICBjbGFzc05hbWU9e2NuKFwic2l6ZS04IHJvdW5kZWQtbWQgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCIsIGNsYXNzTmFtZSl9XG4gICAgICB7Li4ucHJvcHN9XG4gICAgLz5cbiAgKTtcbn1cblxuZnVuY3Rpb24gV2luZG93QnV0dG9uKHtcbiAgY2xhc3NOYW1lLFxuICAuLi5wcm9wc1xufTogQ29tcG9uZW50UHJvcHNXaXRoUmVmPFwiYnV0dG9uXCI+KSB7XG4gIHJldHVybiAoXG4gICAgPGJ1dHRvblxuICAgICAgdHlwZT1cImJ1dHRvblwiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBidXR0b25JbnRlcmFjdGlvbkNsYXNzZXMsXG4gICAgICAgIFwiZmxleCBoLTEwIHctMTIgaXRlbXMtY2VudGVyIGp1c3RpZnktY2VudGVyIHRleHQtbXV0ZWQtZm9yZWdyb3VuZCBob3ZlcjpiZy1tdXRlZCBob3Zlcjp0ZXh0LWZvcmVncm91bmQgZGlzYWJsZWQ6cG9pbnRlci1ldmVudHMtbm9uZSBkaXNhYmxlZDpvcGFjaXR5LTQwXCIsXG4gICAgICAgIGNsYXNzTmFtZSxcbiAgICAgICl9XG4gICAgICB7Li4ucHJvcHN9XG4gICAgLz5cbiAgKTtcbn1cbiJdfQ==