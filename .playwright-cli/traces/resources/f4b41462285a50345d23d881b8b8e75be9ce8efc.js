import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/ui/input-group.tsx");const React = ((m, n) => n || !m?.__esModule ? {	...typeof m === "object" && !Array.isArray(m) || typeof m === "function" ? m : {},	default: m} : m)(__vite__cjsImport0_react, 1);const _jsxDEV = __vite__cjsImport6_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { cva } from "/node_modules/.vite/deps/class-variance-authority.js?v=ce841870";
import { cn } from "/src/lib/utils.ts";
import { Button } from "/src/components/ui/button.tsx";
import { Input } from "/src/components/ui/input.tsx";
import { Textarea } from "/src/components/ui/textarea.tsx";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/ui/input-group.tsx";
import __vite__cjsImport6_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
function InputGroup({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "input-group",
		role: "group",
		className: cn("group/input-group relative flex h-8 w-full min-w-0 items-center rounded-lg border border-input transition-colors outline-none in-data-[slot=combobox-content]:focus-within:border-inherit in-data-[slot=combobox-content]:focus-within:ring-0 has-disabled:bg-input/50 has-disabled:opacity-50 has-[[data-slot=input-group-control]:focus-visible]:border-ring has-[[data-slot=input-group-control]:focus-visible]:ring-3 has-[[data-slot=input-group-control]:focus-visible]:ring-ring/50 has-[[data-slot][aria-invalid=true]]:border-destructive has-[[data-slot][aria-invalid=true]]:ring-3 has-[[data-slot][aria-invalid=true]]:ring-destructive/20 has-[>[data-align=block-end]]:h-auto has-[>[data-align=block-end]]:flex-col has-[>[data-align=block-start]]:h-auto has-[>[data-align=block-start]]:flex-col has-[>textarea]:h-auto dark:bg-input/30 dark:has-disabled:bg-input/80 dark:has-[[data-slot][aria-invalid=true]]:ring-destructive/40 has-[>[data-align=block-end]]:[&>input]:pt-3 has-[>[data-align=block-start]]:[&>input]:pb-3 has-[>[data-align=inline-end]]:[&>input]:pr-1.5 has-[>[data-align=inline-start]]:[&>input]:pl-1.5", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 11,
		columnNumber: 5
	}, this);
}
_c = InputGroup;
const inputGroupAddonVariants = cva("flex h-auto cursor-text items-center justify-center gap-2 py-1.5 text-sm font-medium text-muted-foreground select-none group-data-[disabled=true]/input-group:opacity-50 [&>kbd]:rounded-[calc(var(--radius)-5px)] [&>svg:not([class*='size-'])]:size-4", {
	variants: { align: {
		"inline-start": "order-first pl-2 has-[>button]:ml-[-0.3rem] has-[>kbd]:ml-[-0.15rem]",
		"inline-end": "order-last pr-2 has-[>button]:mr-[-0.3rem] has-[>kbd]:mr-[-0.15rem]",
		"block-start": "order-first w-full justify-start px-2.5 pt-2 group-has-[>input]/input-group:pt-2 [.border-b]:pb-2",
		"block-end": "order-last w-full justify-start px-2.5 pb-2 group-has-[>input]/input-group:pb-2 [.border-t]:pt-2"
	} },
	defaultVariants: { align: "inline-start" }
});
function InputGroupAddon({ className, align = "inline-start", ...props }) {
	return /* @__PURE__ */ _jsxDEV("div", {
		role: "group",
		"data-slot": "input-group-addon",
		"data-align": align,
		className: cn(inputGroupAddonVariants({ align }), className),
		onClick: (e) => {
			if (e.target.closest("button")) {
				return;
			}
			e.currentTarget.parentElement?.querySelector("input")?.focus();
		},
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 50,
		columnNumber: 5
	}, this);
}
_c2 = InputGroupAddon;
const inputGroupButtonVariants = cva("flex items-center gap-2 text-sm shadow-none", {
	variants: { size: {
		xs: "h-6 gap-1 rounded-[calc(var(--radius)-3px)] px-1.5 [&>svg:not([class*='size-'])]:size-3.5",
		sm: "",
		"icon-xs": "size-6 rounded-[calc(var(--radius)-3px)] p-0 has-[>svg]:p-0",
		"icon-sm": "size-8 p-0 has-[>svg]:p-0"
	} },
	defaultVariants: { size: "xs" }
});
function InputGroupButton({ className, type = "button", variant = "ghost", size = "xs", ...props }) {
	return /* @__PURE__ */ _jsxDEV(Button, {
		type,
		"data-size": size,
		variant,
		className: cn(inputGroupButtonVariants({ size }), className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 95,
		columnNumber: 5
	}, this);
}
_c3 = InputGroupButton;
function InputGroupText({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV("span", {
		className: cn("flex items-center gap-2 text-sm text-muted-foreground [&_svg]:pointer-events-none [&_svg:not([class*='size-'])]:size-4", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 107,
		columnNumber: 5
	}, this);
}
_c4 = InputGroupText;
function InputGroupInput({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(Input, {
		"data-slot": "input-group-control",
		className: cn("flex-1 rounded-none border-0 bg-transparent shadow-none ring-0 focus-visible:ring-0 disabled:bg-transparent aria-invalid:ring-0 dark:bg-transparent dark:disabled:bg-transparent", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 122,
		columnNumber: 5
	}, this);
}
_c5 = InputGroupInput;
function InputGroupTextarea({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(Textarea, {
		"data-slot": "input-group-control",
		className: cn("flex-1 resize-none rounded-none border-0 bg-transparent py-2 shadow-none ring-0 focus-visible:ring-0 disabled:bg-transparent aria-invalid:ring-0 dark:bg-transparent dark:disabled:bg-transparent", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 138,
		columnNumber: 5
	}, this);
}
_c6 = InputGroupTextarea;
export { InputGroup, InputGroupAddon, InputGroupButton, InputGroupText, InputGroupInput, InputGroupTextarea };
var _c, _c2, _c3, _c4, _c5, _c6;
$RefreshReg$(_c, "InputGroup");
$RefreshReg$(_c2, "InputGroupAddon");
$RefreshReg$(_c3, "InputGroupButton");
$RefreshReg$(_c4, "InputGroupText");
$RefreshReg$(_c5, "InputGroupInput");
$RefreshReg$(_c6, "InputGroupTextarea");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/ui/input-group.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/ui/input-group.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/ui/input-group.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/ui/input-group.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsWUFBWSxXQUFXO0FBQ3ZCLFNBQVMsV0FBOEI7QUFFdkMsU0FBUyxVQUFVO0FBQ25CLFNBQVMsY0FBYztBQUN2QixTQUFTLGFBQWE7QUFDdEIsU0FBUyxnQkFBZ0I7OztBQUV6QixTQUFTLFdBQVcsRUFBRSxXQUFXLEdBQUcsU0FBc0M7Q0FDeEUsT0FDRSx3QkFBQyxPQUFEO0VBQ0UsYUFBVTtFQUNWLE1BQUs7RUFDTCxXQUFXLEdBQ1QseWxDQUNBLFNBQ0Y7RUFDQSxHQUFJO0NBQ0w7Ozs7O0FBRUw7O0FBRUEsTUFBTSwwQkFBMEIsSUFDOUIsMlBBQ0E7Q0FDRSxVQUFVLEVBQ1IsT0FBTztFQUNMLGdCQUNFO0VBQ0YsY0FDRTtFQUNGLGVBQ0U7RUFDRixhQUNFO0NBQ0osRUFDRjtDQUNBLGlCQUFpQixFQUNmLE9BQU8sZUFDVDtBQUNGLENBQ0Y7QUFFQSxTQUFTLGdCQUFnQixFQUN2QixXQUNBLFFBQVEsZ0JBQ1IsR0FBRyxTQUMwRTtDQUM3RSxPQUNFLHdCQUFDLE9BQUQ7RUFDRSxNQUFLO0VBQ0wsYUFBVTtFQUNWLGNBQVk7RUFDWixXQUFXLEdBQUcsd0JBQXdCLEVBQUUsTUFBTSxDQUFDLEdBQUcsU0FBUztFQUMzRCxVQUFVLE1BQU07R0FDZCxJQUFLLEVBQUUsT0FBdUIsUUFBUSxRQUFRLEdBQUc7SUFDL0M7R0FDRjtHQUNBLEVBQUUsY0FBYyxlQUFlLGNBQWMsT0FBTyxHQUFHLE1BQU07RUFDL0Q7RUFDQSxHQUFJO0NBQ0w7Ozs7O0FBRUw7O0FBRUEsTUFBTSwyQkFBMkIsSUFDL0IsK0NBQ0E7Q0FDRSxVQUFVLEVBQ1IsTUFBTTtFQUNKLElBQUk7RUFDSixJQUFJO0VBQ0osV0FDRTtFQUNGLFdBQVc7Q0FDYixFQUNGO0NBQ0EsaUJBQWlCLEVBQ2YsTUFBTSxLQUNSO0FBQ0YsQ0FDRjtBQUVBLFNBQVMsaUJBQWlCLEVBQ3hCLFdBQ0EsT0FBTyxVQUNQLFVBQVUsU0FDVixPQUFPLE1BQ1AsR0FBRyxTQUlBO0NBQ0gsT0FDRSx3QkFBQyxRQUFEO0VBQ1E7RUFDTixhQUFXO0VBQ0Y7RUFDVCxXQUFXLEdBQUcseUJBQXlCLEVBQUUsS0FBSyxDQUFDLEdBQUcsU0FBUztFQUMzRCxHQUFJO0NBQ0w7Ozs7O0FBRUw7O0FBRUEsU0FBUyxlQUFlLEVBQUUsV0FBVyxHQUFHLFNBQXVDO0NBQzdFLE9BQ0Usd0JBQUMsUUFBRDtFQUNFLFdBQVcsR0FDVCwwSEFDQSxTQUNGO0VBQ0EsR0FBSTtDQUNMOzs7OztBQUVMOztBQUVBLFNBQVMsZ0JBQWdCLEVBQ3ZCLFdBQ0EsR0FBRyxTQUM2QjtDQUNoQyxPQUNFLHdCQUFDLE9BQUQ7RUFDRSxhQUFVO0VBQ1YsV0FBVyxHQUNULG9MQUNBLFNBQ0Y7RUFDQSxHQUFJO0NBQ0w7Ozs7O0FBRUw7O0FBRUEsU0FBUyxtQkFBbUIsRUFDMUIsV0FDQSxHQUFHLFNBQ2dDO0NBQ25DLE9BQ0Usd0JBQUMsVUFBRDtFQUNFLGFBQVU7RUFDVixXQUFXLEdBQ1QscU1BQ0EsU0FDRjtFQUNBLEdBQUk7Q0FDTDs7Ozs7QUFFTDs7QUFFQSxTQUNFLFlBQ0EsaUJBQ0Esa0JBQ0EsZ0JBQ0EsaUJBQ0EiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiaW5wdXQtZ3JvdXAudHN4Il0sInZlcnNpb24iOjMsInNvdXJjZXNDb250ZW50IjpbImltcG9ydCAqIGFzIFJlYWN0IGZyb20gXCJyZWFjdFwiXG5pbXBvcnQgeyBjdmEsIHR5cGUgVmFyaWFudFByb3BzIH0gZnJvbSBcImNsYXNzLXZhcmlhbmNlLWF1dGhvcml0eVwiXG5cbmltcG9ydCB7IGNuIH0gZnJvbSBcIkAvbGliL3V0aWxzXCJcbmltcG9ydCB7IEJ1dHRvbiB9IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvYnV0dG9uXCJcbmltcG9ydCB7IElucHV0IH0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9pbnB1dFwiXG5pbXBvcnQgeyBUZXh0YXJlYSB9IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvdGV4dGFyZWFcIlxuXG5mdW5jdGlvbiBJbnB1dEdyb3VwKHsgY2xhc3NOYW1lLCAuLi5wcm9wcyB9OiBSZWFjdC5Db21wb25lbnRQcm9wczxcImRpdlwiPikge1xuICByZXR1cm4gKFxuICAgIDxkaXZcbiAgICAgIGRhdGEtc2xvdD1cImlucHV0LWdyb3VwXCJcbiAgICAgIHJvbGU9XCJncm91cFwiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcImdyb3VwL2lucHV0LWdyb3VwIHJlbGF0aXZlIGZsZXggaC04IHctZnVsbCBtaW4tdy0wIGl0ZW1zLWNlbnRlciByb3VuZGVkLWxnIGJvcmRlciBib3JkZXItaW5wdXQgdHJhbnNpdGlvbi1jb2xvcnMgb3V0bGluZS1ub25lIGluLWRhdGEtW3Nsb3Q9Y29tYm9ib3gtY29udGVudF06Zm9jdXMtd2l0aGluOmJvcmRlci1pbmhlcml0IGluLWRhdGEtW3Nsb3Q9Y29tYm9ib3gtY29udGVudF06Zm9jdXMtd2l0aGluOnJpbmctMCBoYXMtZGlzYWJsZWQ6YmctaW5wdXQvNTAgaGFzLWRpc2FibGVkOm9wYWNpdHktNTAgaGFzLVtbZGF0YS1zbG90PWlucHV0LWdyb3VwLWNvbnRyb2xdOmZvY3VzLXZpc2libGVdOmJvcmRlci1yaW5nIGhhcy1bW2RhdGEtc2xvdD1pbnB1dC1ncm91cC1jb250cm9sXTpmb2N1cy12aXNpYmxlXTpyaW5nLTMgaGFzLVtbZGF0YS1zbG90PWlucHV0LWdyb3VwLWNvbnRyb2xdOmZvY3VzLXZpc2libGVdOnJpbmctcmluZy81MCBoYXMtW1tkYXRhLXNsb3RdW2FyaWEtaW52YWxpZD10cnVlXV06Ym9yZGVyLWRlc3RydWN0aXZlIGhhcy1bW2RhdGEtc2xvdF1bYXJpYS1pbnZhbGlkPXRydWVdXTpyaW5nLTMgaGFzLVtbZGF0YS1zbG90XVthcmlhLWludmFsaWQ9dHJ1ZV1dOnJpbmctZGVzdHJ1Y3RpdmUvMjAgaGFzLVs+W2RhdGEtYWxpZ249YmxvY2stZW5kXV06aC1hdXRvIGhhcy1bPltkYXRhLWFsaWduPWJsb2NrLWVuZF1dOmZsZXgtY29sIGhhcy1bPltkYXRhLWFsaWduPWJsb2NrLXN0YXJ0XV06aC1hdXRvIGhhcy1bPltkYXRhLWFsaWduPWJsb2NrLXN0YXJ0XV06ZmxleC1jb2wgaGFzLVs+dGV4dGFyZWFdOmgtYXV0byBkYXJrOmJnLWlucHV0LzMwIGRhcms6aGFzLWRpc2FibGVkOmJnLWlucHV0LzgwIGRhcms6aGFzLVtbZGF0YS1zbG90XVthcmlhLWludmFsaWQ9dHJ1ZV1dOnJpbmctZGVzdHJ1Y3RpdmUvNDAgaGFzLVs+W2RhdGEtYWxpZ249YmxvY2stZW5kXV06WyY+aW5wdXRdOnB0LTMgaGFzLVs+W2RhdGEtYWxpZ249YmxvY2stc3RhcnRdXTpbJj5pbnB1dF06cGItMyBoYXMtWz5bZGF0YS1hbGlnbj1pbmxpbmUtZW5kXV06WyY+aW5wdXRdOnByLTEuNSBoYXMtWz5bZGF0YS1hbGlnbj1pbmxpbmUtc3RhcnRdXTpbJj5pbnB1dF06cGwtMS41XCIsXG4gICAgICAgIGNsYXNzTmFtZVxuICAgICAgKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmNvbnN0IGlucHV0R3JvdXBBZGRvblZhcmlhbnRzID0gY3ZhKFxuICBcImZsZXggaC1hdXRvIGN1cnNvci10ZXh0IGl0ZW1zLWNlbnRlciBqdXN0aWZ5LWNlbnRlciBnYXAtMiBweS0xLjUgdGV4dC1zbSBmb250LW1lZGl1bSB0ZXh0LW11dGVkLWZvcmVncm91bmQgc2VsZWN0LW5vbmUgZ3JvdXAtZGF0YS1bZGlzYWJsZWQ9dHJ1ZV0vaW5wdXQtZ3JvdXA6b3BhY2l0eS01MCBbJj5rYmRdOnJvdW5kZWQtW2NhbGModmFyKC0tcmFkaXVzKS01cHgpXSBbJj5zdmc6bm90KFtjbGFzcyo9J3NpemUtJ10pXTpzaXplLTRcIixcbiAge1xuICAgIHZhcmlhbnRzOiB7XG4gICAgICBhbGlnbjoge1xuICAgICAgICBcImlubGluZS1zdGFydFwiOlxuICAgICAgICAgIFwib3JkZXItZmlyc3QgcGwtMiBoYXMtWz5idXR0b25dOm1sLVstMC4zcmVtXSBoYXMtWz5rYmRdOm1sLVstMC4xNXJlbV1cIixcbiAgICAgICAgXCJpbmxpbmUtZW5kXCI6XG4gICAgICAgICAgXCJvcmRlci1sYXN0IHByLTIgaGFzLVs+YnV0dG9uXTptci1bLTAuM3JlbV0gaGFzLVs+a2JkXTptci1bLTAuMTVyZW1dXCIsXG4gICAgICAgIFwiYmxvY2stc3RhcnRcIjpcbiAgICAgICAgICBcIm9yZGVyLWZpcnN0IHctZnVsbCBqdXN0aWZ5LXN0YXJ0IHB4LTIuNSBwdC0yIGdyb3VwLWhhcy1bPmlucHV0XS9pbnB1dC1ncm91cDpwdC0yIFsuYm9yZGVyLWJdOnBiLTJcIixcbiAgICAgICAgXCJibG9jay1lbmRcIjpcbiAgICAgICAgICBcIm9yZGVyLWxhc3Qgdy1mdWxsIGp1c3RpZnktc3RhcnQgcHgtMi41IHBiLTIgZ3JvdXAtaGFzLVs+aW5wdXRdL2lucHV0LWdyb3VwOnBiLTIgWy5ib3JkZXItdF06cHQtMlwiLFxuICAgICAgfSxcbiAgICB9LFxuICAgIGRlZmF1bHRWYXJpYW50czoge1xuICAgICAgYWxpZ246IFwiaW5saW5lLXN0YXJ0XCIsXG4gICAgfSxcbiAgfVxuKVxuXG5mdW5jdGlvbiBJbnB1dEdyb3VwQWRkb24oe1xuICBjbGFzc05hbWUsXG4gIGFsaWduID0gXCJpbmxpbmUtc3RhcnRcIixcbiAgLi4ucHJvcHNcbn06IFJlYWN0LkNvbXBvbmVudFByb3BzPFwiZGl2XCI+ICYgVmFyaWFudFByb3BzPHR5cGVvZiBpbnB1dEdyb3VwQWRkb25WYXJpYW50cz4pIHtcbiAgcmV0dXJuIChcbiAgICA8ZGl2XG4gICAgICByb2xlPVwiZ3JvdXBcIlxuICAgICAgZGF0YS1zbG90PVwiaW5wdXQtZ3JvdXAtYWRkb25cIlxuICAgICAgZGF0YS1hbGlnbj17YWxpZ259XG4gICAgICBjbGFzc05hbWU9e2NuKGlucHV0R3JvdXBBZGRvblZhcmlhbnRzKHsgYWxpZ24gfSksIGNsYXNzTmFtZSl9XG4gICAgICBvbkNsaWNrPXsoZSkgPT4ge1xuICAgICAgICBpZiAoKGUudGFyZ2V0IGFzIEhUTUxFbGVtZW50KS5jbG9zZXN0KFwiYnV0dG9uXCIpKSB7XG4gICAgICAgICAgcmV0dXJuXG4gICAgICAgIH1cbiAgICAgICAgZS5jdXJyZW50VGFyZ2V0LnBhcmVudEVsZW1lbnQ/LnF1ZXJ5U2VsZWN0b3IoXCJpbnB1dFwiKT8uZm9jdXMoKVxuICAgICAgfX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmNvbnN0IGlucHV0R3JvdXBCdXR0b25WYXJpYW50cyA9IGN2YShcbiAgXCJmbGV4IGl0ZW1zLWNlbnRlciBnYXAtMiB0ZXh0LXNtIHNoYWRvdy1ub25lXCIsXG4gIHtcbiAgICB2YXJpYW50czoge1xuICAgICAgc2l6ZToge1xuICAgICAgICB4czogXCJoLTYgZ2FwLTEgcm91bmRlZC1bY2FsYyh2YXIoLS1yYWRpdXMpLTNweCldIHB4LTEuNSBbJj5zdmc6bm90KFtjbGFzcyo9J3NpemUtJ10pXTpzaXplLTMuNVwiLFxuICAgICAgICBzbTogXCJcIixcbiAgICAgICAgXCJpY29uLXhzXCI6XG4gICAgICAgICAgXCJzaXplLTYgcm91bmRlZC1bY2FsYyh2YXIoLS1yYWRpdXMpLTNweCldIHAtMCBoYXMtWz5zdmddOnAtMFwiLFxuICAgICAgICBcImljb24tc21cIjogXCJzaXplLTggcC0wIGhhcy1bPnN2Z106cC0wXCIsXG4gICAgICB9LFxuICAgIH0sXG4gICAgZGVmYXVsdFZhcmlhbnRzOiB7XG4gICAgICBzaXplOiBcInhzXCIsXG4gICAgfSxcbiAgfVxuKVxuXG5mdW5jdGlvbiBJbnB1dEdyb3VwQnV0dG9uKHtcbiAgY2xhc3NOYW1lLFxuICB0eXBlID0gXCJidXR0b25cIixcbiAgdmFyaWFudCA9IFwiZ2hvc3RcIixcbiAgc2l6ZSA9IFwieHNcIixcbiAgLi4ucHJvcHNcbn06IE9taXQ8UmVhY3QuQ29tcG9uZW50UHJvcHM8dHlwZW9mIEJ1dHRvbj4sIFwic2l6ZVwiIHwgXCJ0eXBlXCI+ICZcbiAgVmFyaWFudFByb3BzPHR5cGVvZiBpbnB1dEdyb3VwQnV0dG9uVmFyaWFudHM+ICYge1xuICAgIHR5cGU/OiBcImJ1dHRvblwiIHwgXCJzdWJtaXRcIiB8IFwicmVzZXRcIlxuICB9KSB7XG4gIHJldHVybiAoXG4gICAgPEJ1dHRvblxuICAgICAgdHlwZT17dHlwZX1cbiAgICAgIGRhdGEtc2l6ZT17c2l6ZX1cbiAgICAgIHZhcmlhbnQ9e3ZhcmlhbnR9XG4gICAgICBjbGFzc05hbWU9e2NuKGlucHV0R3JvdXBCdXR0b25WYXJpYW50cyh7IHNpemUgfSksIGNsYXNzTmFtZSl9XG4gICAgICB7Li4ucHJvcHN9XG4gICAgLz5cbiAgKVxufVxuXG5mdW5jdGlvbiBJbnB1dEdyb3VwVGV4dCh7IGNsYXNzTmFtZSwgLi4ucHJvcHMgfTogUmVhY3QuQ29tcG9uZW50UHJvcHM8XCJzcGFuXCI+KSB7XG4gIHJldHVybiAoXG4gICAgPHNwYW5cbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwiZmxleCBpdGVtcy1jZW50ZXIgZ2FwLTIgdGV4dC1zbSB0ZXh0LW11dGVkLWZvcmVncm91bmQgWyZfc3ZnXTpwb2ludGVyLWV2ZW50cy1ub25lIFsmX3N2Zzpub3QoW2NsYXNzKj0nc2l6ZS0nXSldOnNpemUtNFwiLFxuICAgICAgICBjbGFzc05hbWVcbiAgICAgICl9XG4gICAgICB7Li4ucHJvcHN9XG4gICAgLz5cbiAgKVxufVxuXG5mdW5jdGlvbiBJbnB1dEdyb3VwSW5wdXQoe1xuICBjbGFzc05hbWUsXG4gIC4uLnByb3BzXG59OiBSZWFjdC5Db21wb25lbnRQcm9wczxcImlucHV0XCI+KSB7XG4gIHJldHVybiAoXG4gICAgPElucHV0XG4gICAgICBkYXRhLXNsb3Q9XCJpbnB1dC1ncm91cC1jb250cm9sXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwiZmxleC0xIHJvdW5kZWQtbm9uZSBib3JkZXItMCBiZy10cmFuc3BhcmVudCBzaGFkb3ctbm9uZSByaW5nLTAgZm9jdXMtdmlzaWJsZTpyaW5nLTAgZGlzYWJsZWQ6YmctdHJhbnNwYXJlbnQgYXJpYS1pbnZhbGlkOnJpbmctMCBkYXJrOmJnLXRyYW5zcGFyZW50IGRhcms6ZGlzYWJsZWQ6YmctdHJhbnNwYXJlbnRcIixcbiAgICAgICAgY2xhc3NOYW1lXG4gICAgICApfVxuICAgICAgey4uLnByb3BzfVxuICAgIC8+XG4gIClcbn1cblxuZnVuY3Rpb24gSW5wdXRHcm91cFRleHRhcmVhKHtcbiAgY2xhc3NOYW1lLFxuICAuLi5wcm9wc1xufTogUmVhY3QuQ29tcG9uZW50UHJvcHM8XCJ0ZXh0YXJlYVwiPikge1xuICByZXR1cm4gKFxuICAgIDxUZXh0YXJlYVxuICAgICAgZGF0YS1zbG90PVwiaW5wdXQtZ3JvdXAtY29udHJvbFwiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcImZsZXgtMSByZXNpemUtbm9uZSByb3VuZGVkLW5vbmUgYm9yZGVyLTAgYmctdHJhbnNwYXJlbnQgcHktMiBzaGFkb3ctbm9uZSByaW5nLTAgZm9jdXMtdmlzaWJsZTpyaW5nLTAgZGlzYWJsZWQ6YmctdHJhbnNwYXJlbnQgYXJpYS1pbnZhbGlkOnJpbmctMCBkYXJrOmJnLXRyYW5zcGFyZW50IGRhcms6ZGlzYWJsZWQ6YmctdHJhbnNwYXJlbnRcIixcbiAgICAgICAgY2xhc3NOYW1lXG4gICAgICApfVxuICAgICAgey4uLnByb3BzfVxuICAgIC8+XG4gIClcbn1cblxuZXhwb3J0IHtcbiAgSW5wdXRHcm91cCxcbiAgSW5wdXRHcm91cEFkZG9uLFxuICBJbnB1dEdyb3VwQnV0dG9uLFxuICBJbnB1dEdyb3VwVGV4dCxcbiAgSW5wdXRHcm91cElucHV0LFxuICBJbnB1dEdyb3VwVGV4dGFyZWEsXG59XG4iXX0=