import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/settings/SettingsDialog.tsx");const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport6_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { ArchiveIcon, PaletteIcon, SettingsIcon, XIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { Button } from "/src/components/ui/button.tsx";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogTitle } from "/src/components/ui/dialog.tsx";
import { SettingsView } from "/src/settings/SettingsView.tsx";
import { ArchivedThreadsView } from "/src/settings/ArchivedThreadsView.tsx?t=1785498657891";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/settings/SettingsDialog.tsx";
import __vite__cjsImport6_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
export function SettingsDialog({ open, onOpenChange, returnFocusRef }) {
	_s();
	const [page, setPage] = useState("appearance");
	const handleOpenChange = (nextOpen) => {
		onOpenChange(nextOpen);
		if (!nextOpen) {
			queueMicrotask(() => returnFocusRef.current?.focus());
		}
	};
	return /* @__PURE__ */ _jsxDEV(Dialog, {
		open,
		onOpenChange: handleOpenChange,
		children: /* @__PURE__ */ _jsxDEV(DialogContent, {
			showCloseButton: false,
			overlayClassName: "bg-black/35 backdrop-blur-[2px] dark:bg-black/55",
			className: "h-[min(700px,calc(100vh-48px))] w-[min(960px,calc(100vw-48px))] max-w-none grid-cols-1 grid-rows-[auto_minmax(0,1fr)] gap-0 overflow-hidden rounded-2xl border bg-background p-0 shadow-2xl ring-0 sm:grid-cols-[220px_minmax(0,1fr)] sm:grid-rows-1 sm:max-w-none max-sm:h-[calc(100vh-24px)] max-sm:w-[calc(100vw-24px)]",
			children: [
				/* @__PURE__ */ _jsxDEV(DialogDescription, {
					className: "sr-only",
					children: "调整 OpenDesign 桌面应用设置。"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 42,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV("aside", {
					className: "border-b bg-chrome p-3 text-chrome-foreground sm:border-b-0 sm:border-r sm:p-4",
					children: [/* @__PURE__ */ _jsxDEV("div", {
						className: "flex items-center gap-2 px-2 py-2",
						children: [/* @__PURE__ */ _jsxDEV(SettingsIcon, {
							className: "size-4",
							"aria-hidden": "true"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 48,
							columnNumber: 13
						}, this), /* @__PURE__ */ _jsxDEV(DialogTitle, {
							className: "text-base font-semibold",
							children: "设置"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 49,
							columnNumber: 13
						}, this)]
					}, void 0, true, {
						fileName: _jsxFileName,
						lineNumber: 47,
						columnNumber: 11
					}, this), /* @__PURE__ */ _jsxDEV("nav", {
						"aria-label": "设置导航",
						className: "mt-2",
						children: [/* @__PURE__ */ _jsxDEV(Button, {
							type: "button",
							variant: "ghost",
							"aria-current": page === "appearance" ? "page" : undefined,
							onClick: () => setPage("appearance"),
							className: "h-9 w-full justify-start gap-2 px-3 font-normal aria-[current=page]:bg-chrome-muted",
							children: [/* @__PURE__ */ _jsxDEV(PaletteIcon, {
								className: "size-4",
								"aria-hidden": "true"
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 59,
								columnNumber: 15
							}, this), "外观"]
						}, void 0, true, {
							fileName: _jsxFileName,
							lineNumber: 52,
							columnNumber: 13
						}, this), /* @__PURE__ */ _jsxDEV(Button, {
							type: "button",
							variant: "ghost",
							"aria-current": page === "archived" ? "page" : undefined,
							onClick: () => setPage("archived"),
							className: "mt-1 h-9 w-full justify-start gap-2 px-3 font-normal aria-[current=page]:bg-chrome-muted",
							children: [/* @__PURE__ */ _jsxDEV(ArchiveIcon, {
								className: "size-4",
								"aria-hidden": "true"
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 69,
								columnNumber: 15
							}, this), "已归档任务"]
						}, void 0, true, {
							fileName: _jsxFileName,
							lineNumber: 62,
							columnNumber: 13
						}, this)]
					}, void 0, true, {
						fileName: _jsxFileName,
						lineNumber: 51,
						columnNumber: 11
					}, this)]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 46,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV("div", {
					className: "relative min-h-0 overflow-y-auto bg-background",
					children: [/* @__PURE__ */ _jsxDEV(DialogClose, {
						render: /* @__PURE__ */ _jsxDEV(Button, {
							type: "button",
							variant: "ghost",
							size: "icon",
							"aria-label": "关闭设置",
							className: "absolute right-3 top-3 z-10"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 78,
							columnNumber: 15
						}, this),
						children: /* @__PURE__ */ _jsxDEV(XIcon, {
							className: "size-4",
							"aria-hidden": "true"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 87,
							columnNumber: 13
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 76,
						columnNumber: 11
					}, this), page === "appearance" ? /* @__PURE__ */ _jsxDEV(SettingsView, {}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 89,
						columnNumber: 36
					}, this) : /* @__PURE__ */ _jsxDEV(ArchivedThreadsView, {}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 89,
						columnNumber: 55
					}, this)]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 75,
					columnNumber: 9
				}, this)
			]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 37,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 36,
		columnNumber: 5
	}, this);
}
_s(SettingsDialog, "xvevbWxRf1Nw3ahWXBAVg2AIS4s=");
_c = SettingsDialog;
var _c;
$RefreshReg$(_c, "SettingsDialog");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/settings/SettingsDialog.tsx?t=1785498657891";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/settings/SettingsDialog.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/settings/SettingsDialog.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/settings/SettingsDialog.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxnQkFBZ0M7QUFDekMsU0FBUyxhQUFhLGFBQWEsY0FBYyxhQUFhO0FBQzlELFNBQVMsY0FBYztBQUN2QixTQUNFLFFBQ0EsYUFDQSxlQUNBLG1CQUNBLG1CQUNLO0FBQ1AsU0FBUyxvQkFBb0I7QUFDN0IsU0FBUywyQkFBMkI7Ozs7QUFVcEMsT0FBTyxTQUFTLGVBQWUsRUFDN0IsTUFDQSxjQUNBLGtCQUNzQjs7Q0FDdEIsTUFBTSxDQUFDLE1BQU0sV0FBVyxTQUF1QixZQUFZO0NBQzNELE1BQU0sb0JBQW9CLGFBQXNCO0VBQzlDLGFBQWEsUUFBUTtFQUNyQixJQUFJLENBQUMsVUFBVTtHQUNiLHFCQUFxQixlQUFlLFNBQVMsTUFBTSxDQUFDO0VBQ3REO0NBQ0Y7Q0FFQSxPQUNFLHdCQUFDLFFBQUQ7RUFBYztFQUFNLGNBQWM7WUFDaEMsd0JBQUMsZUFBRDtHQUNFLGlCQUFpQjtHQUNqQixrQkFBaUI7R0FDakIsV0FBVTthQUhaO0lBS0Usd0JBQUMsbUJBQUQ7S0FBbUIsV0FBVTtlQUFVO0lBRXBCOzs7OztJQUVuQix3QkFBQyxTQUFEO0tBQU8sV0FBVTtlQUFqQixDQUNFLHdCQUFDLE9BQUQ7TUFBSyxXQUFVO2dCQUFmLENBQ0Usd0JBQUMsY0FBRDtPQUFjLFdBQVU7T0FBUyxlQUFZO01BQVE7Ozs7Z0JBQ3JELHdCQUFDLGFBQUQ7T0FBYSxXQUFVO2lCQUEwQjtNQUFlOzs7O2NBQzdEOzs7OztlQUNMLHdCQUFDLE9BQUQ7TUFBSyxjQUFXO01BQU8sV0FBVTtnQkFBakMsQ0FDRSx3QkFBQyxRQUFEO09BQ0UsTUFBSztPQUNMLFNBQVE7T0FDUixnQkFBYyxTQUFTLGVBQWUsU0FBUztPQUMvQyxlQUFlLFFBQVEsWUFBWTtPQUNuQyxXQUFVO2lCQUxaLENBT0Usd0JBQUMsYUFBRDtRQUFhLFdBQVU7UUFBUyxlQUFZO09BQVE7Ozs7aUJBQUMsSUFFL0M7Ozs7O2dCQUNSLHdCQUFDLFFBQUQ7T0FDRSxNQUFLO09BQ0wsU0FBUTtPQUNSLGdCQUFjLFNBQVMsYUFBYSxTQUFTO09BQzdDLGVBQWUsUUFBUSxVQUFVO09BQ2pDLFdBQVU7aUJBTFosQ0FPRSx3QkFBQyxhQUFEO1FBQWEsV0FBVTtRQUFTLGVBQVk7T0FBUTs7OztpQkFBQyxPQUUvQzs7Ozs7Y0FDTDs7Ozs7YUFDQTs7Ozs7O0lBRVAsd0JBQUMsT0FBRDtLQUFLLFdBQVU7ZUFBZixDQUNFLHdCQUFDLGFBQUQ7TUFDRSxRQUNFLHdCQUFDLFFBQUQ7T0FDRSxNQUFLO09BQ0wsU0FBUTtPQUNSLE1BQUs7T0FDTCxjQUFXO09BQ1gsV0FBVTtNQUNYOzs7OztnQkFHSCx3QkFBQyxPQUFEO09BQU8sV0FBVTtPQUFTLGVBQVk7TUFBUTs7Ozs7S0FDbkM7Ozs7ZUFDWixTQUFTLGVBQWUsd0JBQUMsY0FBRCxDQUFlOzs7O2dCQUFJLHdCQUFDLHFCQUFELENBQXNCOzs7O2FBQy9EOzs7Ozs7R0FDUTs7Ozs7O0NBQ1Q7Ozs7O0FBRVoiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiU2V0dGluZ3NEaWFsb2cudHN4Il0sInZlcnNpb24iOjMsInNvdXJjZXNDb250ZW50IjpbImltcG9ydCB7IHVzZVN0YXRlLCB0eXBlIFJlZk9iamVjdCB9IGZyb20gXCJyZWFjdFwiO1xuaW1wb3J0IHsgQXJjaGl2ZUljb24sIFBhbGV0dGVJY29uLCBTZXR0aW5nc0ljb24sIFhJY29uIH0gZnJvbSBcImx1Y2lkZS1yZWFjdFwiO1xuaW1wb3J0IHsgQnV0dG9uIH0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9idXR0b25cIjtcbmltcG9ydCB7XG4gIERpYWxvZyxcbiAgRGlhbG9nQ2xvc2UsXG4gIERpYWxvZ0NvbnRlbnQsXG4gIERpYWxvZ0Rlc2NyaXB0aW9uLFxuICBEaWFsb2dUaXRsZSxcbn0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9kaWFsb2dcIjtcbmltcG9ydCB7IFNldHRpbmdzVmlldyB9IGZyb20gXCIuL1NldHRpbmdzVmlld1wiO1xuaW1wb3J0IHsgQXJjaGl2ZWRUaHJlYWRzVmlldyB9IGZyb20gXCIuL0FyY2hpdmVkVGhyZWFkc1ZpZXdcIjtcblxudHlwZSBTZXR0aW5nc1BhZ2UgPSBcImFwcGVhcmFuY2VcIiB8IFwiYXJjaGl2ZWRcIjtcblxudHlwZSBTZXR0aW5nc0RpYWxvZ1Byb3BzID0ge1xuICBvcGVuOiBib29sZWFuO1xuICBvbk9wZW5DaGFuZ2U6IChvcGVuOiBib29sZWFuKSA9PiB2b2lkO1xuICByZXR1cm5Gb2N1c1JlZjogUmVmT2JqZWN0PEhUTUxCdXR0b25FbGVtZW50IHwgbnVsbD47XG59O1xuXG5leHBvcnQgZnVuY3Rpb24gU2V0dGluZ3NEaWFsb2coe1xuICBvcGVuLFxuICBvbk9wZW5DaGFuZ2UsXG4gIHJldHVybkZvY3VzUmVmLFxufTogU2V0dGluZ3NEaWFsb2dQcm9wcykge1xuICBjb25zdCBbcGFnZSwgc2V0UGFnZV0gPSB1c2VTdGF0ZTxTZXR0aW5nc1BhZ2U+KFwiYXBwZWFyYW5jZVwiKTtcbiAgY29uc3QgaGFuZGxlT3BlbkNoYW5nZSA9IChuZXh0T3BlbjogYm9vbGVhbikgPT4ge1xuICAgIG9uT3BlbkNoYW5nZShuZXh0T3Blbik7XG4gICAgaWYgKCFuZXh0T3Blbikge1xuICAgICAgcXVldWVNaWNyb3Rhc2soKCkgPT4gcmV0dXJuRm9jdXNSZWYuY3VycmVudD8uZm9jdXMoKSk7XG4gICAgfVxuICB9O1xuXG4gIHJldHVybiAoXG4gICAgPERpYWxvZyBvcGVuPXtvcGVufSBvbk9wZW5DaGFuZ2U9e2hhbmRsZU9wZW5DaGFuZ2V9PlxuICAgICAgPERpYWxvZ0NvbnRlbnRcbiAgICAgICAgc2hvd0Nsb3NlQnV0dG9uPXtmYWxzZX1cbiAgICAgICAgb3ZlcmxheUNsYXNzTmFtZT1cImJnLWJsYWNrLzM1IGJhY2tkcm9wLWJsdXItWzJweF0gZGFyazpiZy1ibGFjay81NVwiXG4gICAgICAgIGNsYXNzTmFtZT1cImgtW21pbig3MDBweCxjYWxjKDEwMHZoLTQ4cHgpKV0gdy1bbWluKDk2MHB4LGNhbGMoMTAwdnctNDhweCkpXSBtYXgtdy1ub25lIGdyaWQtY29scy0xIGdyaWQtcm93cy1bYXV0b19taW5tYXgoMCwxZnIpXSBnYXAtMCBvdmVyZmxvdy1oaWRkZW4gcm91bmRlZC0yeGwgYm9yZGVyIGJnLWJhY2tncm91bmQgcC0wIHNoYWRvdy0yeGwgcmluZy0wIHNtOmdyaWQtY29scy1bMjIwcHhfbWlubWF4KDAsMWZyKV0gc206Z3JpZC1yb3dzLTEgc206bWF4LXctbm9uZSBtYXgtc206aC1bY2FsYygxMDB2aC0yNHB4KV0gbWF4LXNtOnctW2NhbGMoMTAwdnctMjRweCldXCJcbiAgICAgID5cbiAgICAgICAgPERpYWxvZ0Rlc2NyaXB0aW9uIGNsYXNzTmFtZT1cInNyLW9ubHlcIj5cbiAgICAgICAgICDosIPmlbQgT3BlbkRlc2lnbiDmoYzpnaLlupTnlKjorr7nva7jgIJcbiAgICAgICAgPC9EaWFsb2dEZXNjcmlwdGlvbj5cblxuICAgICAgICA8YXNpZGUgY2xhc3NOYW1lPVwiYm9yZGVyLWIgYmctY2hyb21lIHAtMyB0ZXh0LWNocm9tZS1mb3JlZ3JvdW5kIHNtOmJvcmRlci1iLTAgc206Ym9yZGVyLXIgc206cC00XCI+XG4gICAgICAgICAgPGRpdiBjbGFzc05hbWU9XCJmbGV4IGl0ZW1zLWNlbnRlciBnYXAtMiBweC0yIHB5LTJcIj5cbiAgICAgICAgICAgIDxTZXR0aW5nc0ljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgYXJpYS1oaWRkZW49XCJ0cnVlXCIgLz5cbiAgICAgICAgICAgIDxEaWFsb2dUaXRsZSBjbGFzc05hbWU9XCJ0ZXh0LWJhc2UgZm9udC1zZW1pYm9sZFwiPuiuvue9rjwvRGlhbG9nVGl0bGU+XG4gICAgICAgICAgPC9kaXY+XG4gICAgICAgICAgPG5hdiBhcmlhLWxhYmVsPVwi6K6+572u5a+86IiqXCIgY2xhc3NOYW1lPVwibXQtMlwiPlxuICAgICAgICAgICAgPEJ1dHRvblxuICAgICAgICAgICAgICB0eXBlPVwiYnV0dG9uXCJcbiAgICAgICAgICAgICAgdmFyaWFudD1cImdob3N0XCJcbiAgICAgICAgICAgICAgYXJpYS1jdXJyZW50PXtwYWdlID09PSBcImFwcGVhcmFuY2VcIiA/IFwicGFnZVwiIDogdW5kZWZpbmVkfVxuICAgICAgICAgICAgICBvbkNsaWNrPXsoKSA9PiBzZXRQYWdlKFwiYXBwZWFyYW5jZVwiKX1cbiAgICAgICAgICAgICAgY2xhc3NOYW1lPVwiaC05IHctZnVsbCBqdXN0aWZ5LXN0YXJ0IGdhcC0yIHB4LTMgZm9udC1ub3JtYWwgYXJpYS1bY3VycmVudD1wYWdlXTpiZy1jaHJvbWUtbXV0ZWRcIlxuICAgICAgICAgICAgPlxuICAgICAgICAgICAgICA8UGFsZXR0ZUljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgYXJpYS1oaWRkZW49XCJ0cnVlXCIgLz5cbiAgICAgICAgICAgICAg5aSW6KeCXG4gICAgICAgICAgICA8L0J1dHRvbj5cbiAgICAgICAgICAgIDxCdXR0b25cbiAgICAgICAgICAgICAgdHlwZT1cImJ1dHRvblwiXG4gICAgICAgICAgICAgIHZhcmlhbnQ9XCJnaG9zdFwiXG4gICAgICAgICAgICAgIGFyaWEtY3VycmVudD17cGFnZSA9PT0gXCJhcmNoaXZlZFwiID8gXCJwYWdlXCIgOiB1bmRlZmluZWR9XG4gICAgICAgICAgICAgIG9uQ2xpY2s9eygpID0+IHNldFBhZ2UoXCJhcmNoaXZlZFwiKX1cbiAgICAgICAgICAgICAgY2xhc3NOYW1lPVwibXQtMSBoLTkgdy1mdWxsIGp1c3RpZnktc3RhcnQgZ2FwLTIgcHgtMyBmb250LW5vcm1hbCBhcmlhLVtjdXJyZW50PXBhZ2VdOmJnLWNocm9tZS1tdXRlZFwiXG4gICAgICAgICAgICA+XG4gICAgICAgICAgICAgIDxBcmNoaXZlSWNvbiBjbGFzc05hbWU9XCJzaXplLTRcIiBhcmlhLWhpZGRlbj1cInRydWVcIiAvPlxuICAgICAgICAgICAgICDlt7LlvZLmoaPku7vliqFcbiAgICAgICAgICAgIDwvQnV0dG9uPlxuICAgICAgICAgIDwvbmF2PlxuICAgICAgICA8L2FzaWRlPlxuXG4gICAgICAgIDxkaXYgY2xhc3NOYW1lPVwicmVsYXRpdmUgbWluLWgtMCBvdmVyZmxvdy15LWF1dG8gYmctYmFja2dyb3VuZFwiPlxuICAgICAgICAgIDxEaWFsb2dDbG9zZVxuICAgICAgICAgICAgcmVuZGVyPXtcbiAgICAgICAgICAgICAgPEJ1dHRvblxuICAgICAgICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgICAgICAgIHZhcmlhbnQ9XCJnaG9zdFwiXG4gICAgICAgICAgICAgICAgc2l6ZT1cImljb25cIlxuICAgICAgICAgICAgICAgIGFyaWEtbGFiZWw9XCLlhbPpl63orr7nva5cIlxuICAgICAgICAgICAgICAgIGNsYXNzTmFtZT1cImFic29sdXRlIHJpZ2h0LTMgdG9wLTMgei0xMFwiXG4gICAgICAgICAgICAgIC8+XG4gICAgICAgICAgICB9XG4gICAgICAgICAgPlxuICAgICAgICAgICAgPFhJY29uIGNsYXNzTmFtZT1cInNpemUtNFwiIGFyaWEtaGlkZGVuPVwidHJ1ZVwiIC8+XG4gICAgICAgICAgPC9EaWFsb2dDbG9zZT5cbiAgICAgICAgICB7cGFnZSA9PT0gXCJhcHBlYXJhbmNlXCIgPyA8U2V0dGluZ3NWaWV3IC8+IDogPEFyY2hpdmVkVGhyZWFkc1ZpZXcgLz59XG4gICAgICAgIDwvZGl2PlxuICAgICAgPC9EaWFsb2dDb250ZW50PlxuICAgIDwvRGlhbG9nPlxuICApO1xufVxuIl19