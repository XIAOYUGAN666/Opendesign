import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/ui/dialog.tsx");const React = ((m, n) => n || !m?.__esModule ? {	...typeof m === "object" && !Array.isArray(m) || typeof m === "function" ? m : {},	default: m} : m)(__vite__cjsImport0_react, 1);const _jsxDEV = __vite__cjsImport5_react_jsxDevRuntime["jsxDEV"];"use client";
import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { Dialog as DialogPrimitive } from "/node_modules/.vite/deps/@base-ui_react_dialog.js?v=7427f10b";
import { cn } from "/src/lib/utils.ts";
import { Button } from "/src/components/ui/button.tsx";
import { XIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/ui/dialog.tsx";
import __vite__cjsImport5_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
function Dialog({ ...props }) {
	return /* @__PURE__ */ _jsxDEV(DialogPrimitive.Root, {
		"data-slot": "dialog",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 11,
		columnNumber: 10
	}, this);
}
_c = Dialog;
function DialogTrigger({ ...props }) {
	return /* @__PURE__ */ _jsxDEV(DialogPrimitive.Trigger, {
		"data-slot": "dialog-trigger",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 15,
		columnNumber: 10
	}, this);
}
_c2 = DialogTrigger;
function DialogPortal({ ...props }) {
	return /* @__PURE__ */ _jsxDEV(DialogPrimitive.Portal, {
		"data-slot": "dialog-portal",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 19,
		columnNumber: 10
	}, this);
}
_c3 = DialogPortal;
function DialogClose({ ...props }) {
	return /* @__PURE__ */ _jsxDEV(DialogPrimitive.Close, {
		"data-slot": "dialog-close",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 23,
		columnNumber: 10
	}, this);
}
_c4 = DialogClose;
function DialogOverlay({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(DialogPrimitive.Backdrop, {
		"data-slot": "dialog-overlay",
		className: cn("fixed inset-0 isolate z-50 bg-black/10 duration-100 supports-backdrop-filter:backdrop-blur-xs data-open:animate-in data-open:fade-in-0 data-closed:animate-out data-closed:fade-out-0", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 31,
		columnNumber: 5
	}, this);
}
_c5 = DialogOverlay;
function DialogContent({ className, overlayClassName, children, showCloseButton = true, ...props }) {
	return /* @__PURE__ */ _jsxDEV(DialogPortal, { children: [/* @__PURE__ */ _jsxDEV(DialogOverlay, { className: overlayClassName }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 54,
		columnNumber: 7
	}, this), /* @__PURE__ */ _jsxDEV(DialogPrimitive.Popup, {
		"data-slot": "dialog-content",
		className: cn("fixed top-1/2 left-1/2 z-50 grid w-full max-w-[calc(100%-2rem)] -translate-x-1/2 -translate-y-1/2 gap-4 rounded-xl bg-popover p-4 text-sm text-popover-foreground ring-1 ring-foreground/10 duration-100 outline-none sm:max-w-sm data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95", className),
		...props,
		children: [children, showCloseButton && /* @__PURE__ */ _jsxDEV(DialogPrimitive.Close, {
			"data-slot": "dialog-close",
			render: /* @__PURE__ */ _jsxDEV(Button, {
				variant: "ghost",
				className: "absolute top-2 right-2",
				size: "icon-sm"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 68,
				columnNumber: 15
			}, this),
			children: [/* @__PURE__ */ _jsxDEV(XIcon, {}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 75,
				columnNumber: 13
			}, this), /* @__PURE__ */ _jsxDEV("span", {
				className: "sr-only",
				children: "Close"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 77,
				columnNumber: 13
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 65,
			columnNumber: 11
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 55,
		columnNumber: 7
	}, this)] }, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 53,
		columnNumber: 5
	}, this);
}
_c6 = DialogContent;
function DialogHeader({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "dialog-header",
		className: cn("flex flex-col gap-2", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 87,
		columnNumber: 5
	}, this);
}
_c7 = DialogHeader;
function DialogFooter({ className, showCloseButton = false, children, ...props }) {
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "dialog-footer",
		className: cn("-mx-4 -mb-4 flex flex-col-reverse gap-2 rounded-b-xl border-t bg-muted/50 p-4 sm:flex-row sm:justify-end", className),
		...props,
		children: [children, showCloseButton && /* @__PURE__ */ _jsxDEV(DialogPrimitive.Close, {
			render: /* @__PURE__ */ _jsxDEV(Button, { variant: "outline" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 114,
				columnNumber: 40
			}, this),
			children: "Close"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 114,
			columnNumber: 9
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 104,
		columnNumber: 5
	}, this);
}
_c8 = DialogFooter;
function DialogTitle({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(DialogPrimitive.Title, {
		"data-slot": "dialog-title",
		className: cn("text-base leading-none font-medium", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 124,
		columnNumber: 5
	}, this);
}
_c9 = DialogTitle;
function DialogDescription({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(DialogPrimitive.Description, {
		"data-slot": "dialog-description",
		className: cn("text-sm text-muted-foreground *:[a]:underline *:[a]:underline-offset-3 *:[a]:hover:text-foreground", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 140,
		columnNumber: 5
	}, this);
}
_c10 = DialogDescription;
export { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogOverlay, DialogPortal, DialogTitle, DialogTrigger };
var _c, _c2, _c3, _c4, _c5, _c6, _c7, _c8, _c9, _c10;
$RefreshReg$(_c, "Dialog");
$RefreshReg$(_c2, "DialogTrigger");
$RefreshReg$(_c3, "DialogPortal");
$RefreshReg$(_c4, "DialogClose");
$RefreshReg$(_c5, "DialogOverlay");
$RefreshReg$(_c6, "DialogContent");
$RefreshReg$(_c7, "DialogHeader");
$RefreshReg$(_c8, "DialogFooter");
$RefreshReg$(_c9, "DialogTitle");
$RefreshReg$(_c10, "DialogDescription");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/ui/dialog.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/ui/dialog.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/ui/dialog.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/ui/dialog.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUE7QUFFQSxZQUFZLFdBQVc7QUFDdkIsU0FBUyxVQUFVLHVCQUF1QjtBQUUxQyxTQUFTLFVBQVU7QUFDbkIsU0FBUyxjQUFjO0FBQ3ZCLFNBQVMsYUFBYTs7O0FBRXRCLFNBQVMsT0FBTyxFQUFFLEdBQUcsU0FBcUM7Q0FDeEQsT0FBTyx3QkFBQyxnQkFBZ0IsTUFBakI7RUFBc0IsYUFBVTtFQUFTLEdBQUk7Q0FBUTs7Ozs7QUFDOUQ7O0FBRUEsU0FBUyxjQUFjLEVBQUUsR0FBRyxTQUF3QztDQUNsRSxPQUFPLHdCQUFDLGdCQUFnQixTQUFqQjtFQUF5QixhQUFVO0VBQWlCLEdBQUk7Q0FBUTs7Ozs7QUFDekU7O0FBRUEsU0FBUyxhQUFhLEVBQUUsR0FBRyxTQUF1QztDQUNoRSxPQUFPLHdCQUFDLGdCQUFnQixRQUFqQjtFQUF3QixhQUFVO0VBQWdCLEdBQUk7Q0FBUTs7Ozs7QUFDdkU7O0FBRUEsU0FBUyxZQUFZLEVBQUUsR0FBRyxTQUFzQztDQUM5RCxPQUFPLHdCQUFDLGdCQUFnQixPQUFqQjtFQUF1QixhQUFVO0VBQWUsR0FBSTtDQUFROzs7OztBQUNyRTs7QUFFQSxTQUFTLGNBQWMsRUFDckIsV0FDQSxHQUFHLFNBQzhCO0NBQ2pDLE9BQ0Usd0JBQUMsZ0JBQWdCLFVBQWpCO0VBQ0UsYUFBVTtFQUNWLFdBQVcsR0FDVCx5TEFDQSxTQUNGO0VBQ0EsR0FBSTtDQUNMOzs7OztBQUVMOztBQUVBLFNBQVMsY0FBYyxFQUNyQixXQUNBLGtCQUNBLFVBQ0Esa0JBQWtCLE1BQ2xCLEdBQUcsU0FJRjtDQUNELE9BQ0Usd0JBQUMsY0FBRCxhQUNFLHdCQUFDLGVBQUQsRUFBZSxXQUFXLGlCQUFtQjs7OztXQUM3Qyx3QkFBQyxnQkFBZ0IsT0FBakI7RUFDRSxhQUFVO0VBQ1YsV0FBVyxHQUNULDBXQUNBLFNBQ0Y7RUFDQSxHQUFJO1lBTk4sQ0FRRyxVQUNBLG1CQUNDLHdCQUFDLGdCQUFnQixPQUFqQjtHQUNFLGFBQVU7R0FDVixRQUNFLHdCQUFDLFFBQUQ7SUFDRSxTQUFRO0lBQ1IsV0FBVTtJQUNWLE1BQUs7R0FDTjs7Ozs7YUFQTCxDQVVFLHdCQUFDLE9BQUQsQ0FDQzs7OzthQUNELHdCQUFDLFFBQUQ7SUFBTSxXQUFVO2NBQVU7R0FBVzs7OztXQUNoQjs7Ozs7VUFFSjs7Ozs7U0FDWDs7Ozs7QUFFbEI7O0FBRUEsU0FBUyxhQUFhLEVBQUUsV0FBVyxHQUFHLFNBQXNDO0NBQzFFLE9BQ0Usd0JBQUMsT0FBRDtFQUNFLGFBQVU7RUFDVixXQUFXLEdBQUcsdUJBQXVCLFNBQVM7RUFDOUMsR0FBSTtDQUNMOzs7OztBQUVMOztBQUVBLFNBQVMsYUFBYSxFQUNwQixXQUNBLGtCQUFrQixPQUNsQixVQUNBLEdBQUcsU0FHRjtDQUNELE9BQ0Usd0JBQUMsT0FBRDtFQUNFLGFBQVU7RUFDVixXQUFXLEdBQ1QsNEdBQ0EsU0FDRjtFQUNBLEdBQUk7WUFOTixDQVFHLFVBQ0EsbUJBQ0Msd0JBQUMsZ0JBQWdCLE9BQWpCO0dBQXVCLFFBQVEsd0JBQUMsUUFBRCxFQUFRLFNBQVEsVUFBVzs7Ozs7YUFBRztFQUV0Qzs7OztVQUV0Qjs7Ozs7O0FBRVQ7O0FBRUEsU0FBUyxZQUFZLEVBQUUsV0FBVyxHQUFHLFNBQXNDO0NBQ3pFLE9BQ0Usd0JBQUMsZ0JBQWdCLE9BQWpCO0VBQ0UsYUFBVTtFQUNWLFdBQVcsR0FDVCxzQ0FDQSxTQUNGO0VBQ0EsR0FBSTtDQUNMOzs7OztBQUVMOztBQUVBLFNBQVMsa0JBQWtCLEVBQ3pCLFdBQ0EsR0FBRyxTQUNpQztDQUNwQyxPQUNFLHdCQUFDLGdCQUFnQixhQUFqQjtFQUNFLGFBQVU7RUFDVixXQUFXLEdBQ1Qsc0dBQ0EsU0FDRjtFQUNBLEdBQUk7Q0FDTDs7Ozs7QUFFTDs7QUFFQSxTQUNFLFFBQ0EsYUFDQSxlQUNBLG1CQUNBLGNBQ0EsY0FDQSxlQUNBLGNBQ0EsYUFDQSIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJkaWFsb2cudHN4Il0sInZlcnNpb24iOjMsInNvdXJjZXNDb250ZW50IjpbIlwidXNlIGNsaWVudFwiXG5cbmltcG9ydCAqIGFzIFJlYWN0IGZyb20gXCJyZWFjdFwiXG5pbXBvcnQgeyBEaWFsb2cgYXMgRGlhbG9nUHJpbWl0aXZlIH0gZnJvbSBcIkBiYXNlLXVpL3JlYWN0L2RpYWxvZ1wiXG5cbmltcG9ydCB7IGNuIH0gZnJvbSBcIkAvbGliL3V0aWxzXCJcbmltcG9ydCB7IEJ1dHRvbiB9IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvYnV0dG9uXCJcbmltcG9ydCB7IFhJY29uIH0gZnJvbSBcImx1Y2lkZS1yZWFjdFwiXG5cbmZ1bmN0aW9uIERpYWxvZyh7IC4uLnByb3BzIH06IERpYWxvZ1ByaW1pdGl2ZS5Sb290LlByb3BzKSB7XG4gIHJldHVybiA8RGlhbG9nUHJpbWl0aXZlLlJvb3QgZGF0YS1zbG90PVwiZGlhbG9nXCIgey4uLnByb3BzfSAvPlxufVxuXG5mdW5jdGlvbiBEaWFsb2dUcmlnZ2VyKHsgLi4ucHJvcHMgfTogRGlhbG9nUHJpbWl0aXZlLlRyaWdnZXIuUHJvcHMpIHtcbiAgcmV0dXJuIDxEaWFsb2dQcmltaXRpdmUuVHJpZ2dlciBkYXRhLXNsb3Q9XCJkaWFsb2ctdHJpZ2dlclwiIHsuLi5wcm9wc30gLz5cbn1cblxuZnVuY3Rpb24gRGlhbG9nUG9ydGFsKHsgLi4ucHJvcHMgfTogRGlhbG9nUHJpbWl0aXZlLlBvcnRhbC5Qcm9wcykge1xuICByZXR1cm4gPERpYWxvZ1ByaW1pdGl2ZS5Qb3J0YWwgZGF0YS1zbG90PVwiZGlhbG9nLXBvcnRhbFwiIHsuLi5wcm9wc30gLz5cbn1cblxuZnVuY3Rpb24gRGlhbG9nQ2xvc2UoeyAuLi5wcm9wcyB9OiBEaWFsb2dQcmltaXRpdmUuQ2xvc2UuUHJvcHMpIHtcbiAgcmV0dXJuIDxEaWFsb2dQcmltaXRpdmUuQ2xvc2UgZGF0YS1zbG90PVwiZGlhbG9nLWNsb3NlXCIgey4uLnByb3BzfSAvPlxufVxuXG5mdW5jdGlvbiBEaWFsb2dPdmVybGF5KHtcbiAgY2xhc3NOYW1lLFxuICAuLi5wcm9wc1xufTogRGlhbG9nUHJpbWl0aXZlLkJhY2tkcm9wLlByb3BzKSB7XG4gIHJldHVybiAoXG4gICAgPERpYWxvZ1ByaW1pdGl2ZS5CYWNrZHJvcFxuICAgICAgZGF0YS1zbG90PVwiZGlhbG9nLW92ZXJsYXlcIlxuICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgXCJmaXhlZCBpbnNldC0wIGlzb2xhdGUgei01MCBiZy1ibGFjay8xMCBkdXJhdGlvbi0xMDAgc3VwcG9ydHMtYmFja2Ryb3AtZmlsdGVyOmJhY2tkcm9wLWJsdXIteHMgZGF0YS1vcGVuOmFuaW1hdGUtaW4gZGF0YS1vcGVuOmZhZGUtaW4tMCBkYXRhLWNsb3NlZDphbmltYXRlLW91dCBkYXRhLWNsb3NlZDpmYWRlLW91dC0wXCIsXG4gICAgICAgIGNsYXNzTmFtZVxuICAgICAgKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmZ1bmN0aW9uIERpYWxvZ0NvbnRlbnQoe1xuICBjbGFzc05hbWUsXG4gIG92ZXJsYXlDbGFzc05hbWUsXG4gIGNoaWxkcmVuLFxuICBzaG93Q2xvc2VCdXR0b24gPSB0cnVlLFxuICAuLi5wcm9wc1xufTogRGlhbG9nUHJpbWl0aXZlLlBvcHVwLlByb3BzICYge1xuICBvdmVybGF5Q2xhc3NOYW1lPzogc3RyaW5nXG4gIHNob3dDbG9zZUJ1dHRvbj86IGJvb2xlYW5cbn0pIHtcbiAgcmV0dXJuIChcbiAgICA8RGlhbG9nUG9ydGFsPlxuICAgICAgPERpYWxvZ092ZXJsYXkgY2xhc3NOYW1lPXtvdmVybGF5Q2xhc3NOYW1lfSAvPlxuICAgICAgPERpYWxvZ1ByaW1pdGl2ZS5Qb3B1cFxuICAgICAgICBkYXRhLXNsb3Q9XCJkaWFsb2ctY29udGVudFwiXG4gICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgXCJmaXhlZCB0b3AtMS8yIGxlZnQtMS8yIHotNTAgZ3JpZCB3LWZ1bGwgbWF4LXctW2NhbGMoMTAwJS0ycmVtKV0gLXRyYW5zbGF0ZS14LTEvMiAtdHJhbnNsYXRlLXktMS8yIGdhcC00IHJvdW5kZWQteGwgYmctcG9wb3ZlciBwLTQgdGV4dC1zbSB0ZXh0LXBvcG92ZXItZm9yZWdyb3VuZCByaW5nLTEgcmluZy1mb3JlZ3JvdW5kLzEwIGR1cmF0aW9uLTEwMCBvdXRsaW5lLW5vbmUgc206bWF4LXctc20gZGF0YS1vcGVuOmFuaW1hdGUtaW4gZGF0YS1vcGVuOmZhZGUtaW4tMCBkYXRhLW9wZW46em9vbS1pbi05NSBkYXRhLWNsb3NlZDphbmltYXRlLW91dCBkYXRhLWNsb3NlZDpmYWRlLW91dC0wIGRhdGEtY2xvc2VkOnpvb20tb3V0LTk1XCIsXG4gICAgICAgICAgY2xhc3NOYW1lXG4gICAgICAgICl9XG4gICAgICAgIHsuLi5wcm9wc31cbiAgICAgID5cbiAgICAgICAge2NoaWxkcmVufVxuICAgICAgICB7c2hvd0Nsb3NlQnV0dG9uICYmIChcbiAgICAgICAgICA8RGlhbG9nUHJpbWl0aXZlLkNsb3NlXG4gICAgICAgICAgICBkYXRhLXNsb3Q9XCJkaWFsb2ctY2xvc2VcIlxuICAgICAgICAgICAgcmVuZGVyPXtcbiAgICAgICAgICAgICAgPEJ1dHRvblxuICAgICAgICAgICAgICAgIHZhcmlhbnQ9XCJnaG9zdFwiXG4gICAgICAgICAgICAgICAgY2xhc3NOYW1lPVwiYWJzb2x1dGUgdG9wLTIgcmlnaHQtMlwiXG4gICAgICAgICAgICAgICAgc2l6ZT1cImljb24tc21cIlxuICAgICAgICAgICAgICAvPlxuICAgICAgICAgICAgfVxuICAgICAgICAgID5cbiAgICAgICAgICAgIDxYSWNvblxuICAgICAgICAgICAgLz5cbiAgICAgICAgICAgIDxzcGFuIGNsYXNzTmFtZT1cInNyLW9ubHlcIj5DbG9zZTwvc3Bhbj5cbiAgICAgICAgICA8L0RpYWxvZ1ByaW1pdGl2ZS5DbG9zZT5cbiAgICAgICAgKX1cbiAgICAgIDwvRGlhbG9nUHJpbWl0aXZlLlBvcHVwPlxuICAgIDwvRGlhbG9nUG9ydGFsPlxuICApXG59XG5cbmZ1bmN0aW9uIERpYWxvZ0hlYWRlcih7IGNsYXNzTmFtZSwgLi4ucHJvcHMgfTogUmVhY3QuQ29tcG9uZW50UHJvcHM8XCJkaXZcIj4pIHtcbiAgcmV0dXJuIChcbiAgICA8ZGl2XG4gICAgICBkYXRhLXNsb3Q9XCJkaWFsb2ctaGVhZGVyXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXCJmbGV4IGZsZXgtY29sIGdhcC0yXCIsIGNsYXNzTmFtZSl9XG4gICAgICB7Li4ucHJvcHN9XG4gICAgLz5cbiAgKVxufVxuXG5mdW5jdGlvbiBEaWFsb2dGb290ZXIoe1xuICBjbGFzc05hbWUsXG4gIHNob3dDbG9zZUJ1dHRvbiA9IGZhbHNlLFxuICBjaGlsZHJlbixcbiAgLi4ucHJvcHNcbn06IFJlYWN0LkNvbXBvbmVudFByb3BzPFwiZGl2XCI+ICYge1xuICBzaG93Q2xvc2VCdXR0b24/OiBib29sZWFuXG59KSB7XG4gIHJldHVybiAoXG4gICAgPGRpdlxuICAgICAgZGF0YS1zbG90PVwiZGlhbG9nLWZvb3RlclwiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcIi1teC00IC1tYi00IGZsZXggZmxleC1jb2wtcmV2ZXJzZSBnYXAtMiByb3VuZGVkLWIteGwgYm9yZGVyLXQgYmctbXV0ZWQvNTAgcC00IHNtOmZsZXgtcm93IHNtOmp1c3RpZnktZW5kXCIsXG4gICAgICAgIGNsYXNzTmFtZVxuICAgICAgKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICA+XG4gICAgICB7Y2hpbGRyZW59XG4gICAgICB7c2hvd0Nsb3NlQnV0dG9uICYmIChcbiAgICAgICAgPERpYWxvZ1ByaW1pdGl2ZS5DbG9zZSByZW5kZXI9ezxCdXR0b24gdmFyaWFudD1cIm91dGxpbmVcIiAvPn0+XG4gICAgICAgICAgQ2xvc2VcbiAgICAgICAgPC9EaWFsb2dQcmltaXRpdmUuQ2xvc2U+XG4gICAgICApfVxuICAgIDwvZGl2PlxuICApXG59XG5cbmZ1bmN0aW9uIERpYWxvZ1RpdGxlKHsgY2xhc3NOYW1lLCAuLi5wcm9wcyB9OiBEaWFsb2dQcmltaXRpdmUuVGl0bGUuUHJvcHMpIHtcbiAgcmV0dXJuIChcbiAgICA8RGlhbG9nUHJpbWl0aXZlLlRpdGxlXG4gICAgICBkYXRhLXNsb3Q9XCJkaWFsb2ctdGl0bGVcIlxuICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgXCJ0ZXh0LWJhc2UgbGVhZGluZy1ub25lIGZvbnQtbWVkaXVtXCIsXG4gICAgICAgIGNsYXNzTmFtZVxuICAgICAgKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmZ1bmN0aW9uIERpYWxvZ0Rlc2NyaXB0aW9uKHtcbiAgY2xhc3NOYW1lLFxuICAuLi5wcm9wc1xufTogRGlhbG9nUHJpbWl0aXZlLkRlc2NyaXB0aW9uLlByb3BzKSB7XG4gIHJldHVybiAoXG4gICAgPERpYWxvZ1ByaW1pdGl2ZS5EZXNjcmlwdGlvblxuICAgICAgZGF0YS1zbG90PVwiZGlhbG9nLWRlc2NyaXB0aW9uXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwidGV4dC1zbSB0ZXh0LW11dGVkLWZvcmVncm91bmQgKjpbYV06dW5kZXJsaW5lICo6W2FdOnVuZGVybGluZS1vZmZzZXQtMyAqOlthXTpob3Zlcjp0ZXh0LWZvcmVncm91bmRcIixcbiAgICAgICAgY2xhc3NOYW1lXG4gICAgICApfVxuICAgICAgey4uLnByb3BzfVxuICAgIC8+XG4gIClcbn1cblxuZXhwb3J0IHtcbiAgRGlhbG9nLFxuICBEaWFsb2dDbG9zZSxcbiAgRGlhbG9nQ29udGVudCxcbiAgRGlhbG9nRGVzY3JpcHRpb24sXG4gIERpYWxvZ0Zvb3RlcixcbiAgRGlhbG9nSGVhZGVyLFxuICBEaWFsb2dPdmVybGF5LFxuICBEaWFsb2dQb3J0YWwsXG4gIERpYWxvZ1RpdGxlLFxuICBEaWFsb2dUcmlnZ2VyLFxufVxuIl19