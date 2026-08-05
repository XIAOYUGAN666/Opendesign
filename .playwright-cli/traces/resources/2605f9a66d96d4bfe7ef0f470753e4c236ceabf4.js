import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/ui/avatar.tsx");const React = ((m, n) => n || !m?.__esModule ? {	...typeof m === "object" && !Array.isArray(m) || typeof m === "function" ? m : {},	default: m} : m)(__vite__cjsImport0_react, 1);const _jsxDEV = __vite__cjsImport3_react_jsxDevRuntime["jsxDEV"];"use client";
import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { Avatar as AvatarPrimitive } from "/node_modules/.vite/deps/@base-ui_react_avatar.js?v=98b67bdc";
import { cn } from "/src/lib/utils.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/ui/avatar.tsx";
import __vite__cjsImport3_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
function Avatar({ className, size = "default", ...props }) {
	return /* @__PURE__ */ _jsxDEV(AvatarPrimitive.Root, {
		"data-slot": "avatar",
		"data-size": size,
		className: cn("group/avatar relative flex size-8 shrink-0 rounded-full select-none after:absolute after:inset-0 after:rounded-full after:border after:border-border after:mix-blend-darken data-[size=lg]:size-10 data-[size=sm]:size-6 dark:after:mix-blend-lighten", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 16,
		columnNumber: 5
	}, this);
}
_c = Avatar;
function AvatarImage({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(AvatarPrimitive.Image, {
		"data-slot": "avatar-image",
		className: cn("aspect-square size-full rounded-full object-cover", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 30,
		columnNumber: 5
	}, this);
}
_c2 = AvatarImage;
function AvatarFallback({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(AvatarPrimitive.Fallback, {
		"data-slot": "avatar-fallback",
		className: cn("flex size-full items-center justify-center rounded-full bg-muted text-sm text-muted-foreground group-data-[size=sm]/avatar:text-xs", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 46,
		columnNumber: 5
	}, this);
}
_c3 = AvatarFallback;
function AvatarBadge({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV("span", {
		"data-slot": "avatar-badge",
		className: cn("absolute right-0 bottom-0 z-10 inline-flex items-center justify-center rounded-full bg-primary text-primary-foreground bg-blend-color ring-2 ring-background select-none", "group-data-[size=sm]/avatar:size-2 group-data-[size=sm]/avatar:[&>svg]:hidden", "group-data-[size=default]/avatar:size-2.5 group-data-[size=default]/avatar:[&>svg]:size-2", "group-data-[size=lg]/avatar:size-3 group-data-[size=lg]/avatar:[&>svg]:size-2", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 59,
		columnNumber: 5
	}, this);
}
_c4 = AvatarBadge;
function AvatarGroup({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "avatar-group",
		className: cn("group/avatar-group flex -space-x-2 *:data-[slot=avatar]:ring-2 *:data-[slot=avatar]:ring-background", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 75,
		columnNumber: 5
	}, this);
}
_c5 = AvatarGroup;
function AvatarGroupCount({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "avatar-group-count",
		className: cn("relative flex size-8 shrink-0 items-center justify-center rounded-full bg-muted text-sm text-muted-foreground ring-2 ring-background group-has-data-[size=lg]/avatar-group:size-10 group-has-data-[size=sm]/avatar-group:size-6 [&>svg]:size-4 group-has-data-[size=lg]/avatar-group:[&>svg]:size-5 group-has-data-[size=sm]/avatar-group:[&>svg]:size-3", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 91,
		columnNumber: 5
	}, this);
}
_c6 = AvatarGroupCount;
export { Avatar, AvatarImage, AvatarFallback, AvatarGroup, AvatarGroupCount, AvatarBadge };
var _c, _c2, _c3, _c4, _c5, _c6;
$RefreshReg$(_c, "Avatar");
$RefreshReg$(_c2, "AvatarImage");
$RefreshReg$(_c3, "AvatarFallback");
$RefreshReg$(_c4, "AvatarBadge");
$RefreshReg$(_c5, "AvatarGroup");
$RefreshReg$(_c6, "AvatarGroupCount");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/ui/avatar.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/ui/avatar.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/ui/avatar.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/ui/avatar.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUE7QUFFQSxZQUFZLFdBQVc7QUFDdkIsU0FBUyxVQUFVLHVCQUF1QjtBQUUxQyxTQUFTLFVBQVU7OztBQUVuQixTQUFTLE9BQU8sRUFDZCxXQUNBLE9BQU8sV0FDUCxHQUFHLFNBR0Y7Q0FDRCxPQUNFLHdCQUFDLGdCQUFnQixNQUFqQjtFQUNFLGFBQVU7RUFDVixhQUFXO0VBQ1gsV0FBVyxHQUNULHlQQUNBLFNBQ0Y7RUFDQSxHQUFJO0NBQ0w7Ozs7O0FBRUw7O0FBRUEsU0FBUyxZQUFZLEVBQUUsV0FBVyxHQUFHLFNBQXNDO0NBQ3pFLE9BQ0Usd0JBQUMsZ0JBQWdCLE9BQWpCO0VBQ0UsYUFBVTtFQUNWLFdBQVcsR0FDVCxxREFDQSxTQUNGO0VBQ0EsR0FBSTtDQUNMOzs7OztBQUVMOztBQUVBLFNBQVMsZUFBZSxFQUN0QixXQUNBLEdBQUcsU0FDOEI7Q0FDakMsT0FDRSx3QkFBQyxnQkFBZ0IsVUFBakI7RUFDRSxhQUFVO0VBQ1YsV0FBVyxHQUNULHNJQUNBLFNBQ0Y7RUFDQSxHQUFJO0NBQ0w7Ozs7O0FBRUw7O0FBRUEsU0FBUyxZQUFZLEVBQUUsV0FBVyxHQUFHLFNBQXVDO0NBQzFFLE9BQ0Usd0JBQUMsUUFBRDtFQUNFLGFBQVU7RUFDVixXQUFXLEdBQ1QsNEtBQ0EsaUZBQ0EsNkZBQ0EsaUZBQ0EsU0FDRjtFQUNBLEdBQUk7Q0FDTDs7Ozs7QUFFTDs7QUFFQSxTQUFTLFlBQVksRUFBRSxXQUFXLEdBQUcsU0FBc0M7Q0FDekUsT0FDRSx3QkFBQyxPQUFEO0VBQ0UsYUFBVTtFQUNWLFdBQVcsR0FDVCx1R0FDQSxTQUNGO0VBQ0EsR0FBSTtDQUNMOzs7OztBQUVMOztBQUVBLFNBQVMsaUJBQWlCLEVBQ3hCLFdBQ0EsR0FBRyxTQUMyQjtDQUM5QixPQUNFLHdCQUFDLE9BQUQ7RUFDRSxhQUFVO0VBQ1YsV0FBVyxHQUNULDRWQUNBLFNBQ0Y7RUFDQSxHQUFJO0NBQ0w7Ozs7O0FBRUw7O0FBRUEsU0FDRSxRQUNBLGFBQ0EsZ0JBQ0EsYUFDQSxrQkFDQSIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJhdmF0YXIudHN4Il0sInZlcnNpb24iOjMsInNvdXJjZXNDb250ZW50IjpbIlwidXNlIGNsaWVudFwiXG5cbmltcG9ydCAqIGFzIFJlYWN0IGZyb20gXCJyZWFjdFwiXG5pbXBvcnQgeyBBdmF0YXIgYXMgQXZhdGFyUHJpbWl0aXZlIH0gZnJvbSBcIkBiYXNlLXVpL3JlYWN0L2F2YXRhclwiXG5cbmltcG9ydCB7IGNuIH0gZnJvbSBcIkAvbGliL3V0aWxzXCJcblxuZnVuY3Rpb24gQXZhdGFyKHtcbiAgY2xhc3NOYW1lLFxuICBzaXplID0gXCJkZWZhdWx0XCIsXG4gIC4uLnByb3BzXG59OiBBdmF0YXJQcmltaXRpdmUuUm9vdC5Qcm9wcyAmIHtcbiAgc2l6ZT86IFwiZGVmYXVsdFwiIHwgXCJzbVwiIHwgXCJsZ1wiXG59KSB7XG4gIHJldHVybiAoXG4gICAgPEF2YXRhclByaW1pdGl2ZS5Sb290XG4gICAgICBkYXRhLXNsb3Q9XCJhdmF0YXJcIlxuICAgICAgZGF0YS1zaXplPXtzaXplfVxuICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgXCJncm91cC9hdmF0YXIgcmVsYXRpdmUgZmxleCBzaXplLTggc2hyaW5rLTAgcm91bmRlZC1mdWxsIHNlbGVjdC1ub25lIGFmdGVyOmFic29sdXRlIGFmdGVyOmluc2V0LTAgYWZ0ZXI6cm91bmRlZC1mdWxsIGFmdGVyOmJvcmRlciBhZnRlcjpib3JkZXItYm9yZGVyIGFmdGVyOm1peC1ibGVuZC1kYXJrZW4gZGF0YS1bc2l6ZT1sZ106c2l6ZS0xMCBkYXRhLVtzaXplPXNtXTpzaXplLTYgZGFyazphZnRlcjptaXgtYmxlbmQtbGlnaHRlblwiLFxuICAgICAgICBjbGFzc05hbWVcbiAgICAgICl9XG4gICAgICB7Li4ucHJvcHN9XG4gICAgLz5cbiAgKVxufVxuXG5mdW5jdGlvbiBBdmF0YXJJbWFnZSh7IGNsYXNzTmFtZSwgLi4ucHJvcHMgfTogQXZhdGFyUHJpbWl0aXZlLkltYWdlLlByb3BzKSB7XG4gIHJldHVybiAoXG4gICAgPEF2YXRhclByaW1pdGl2ZS5JbWFnZVxuICAgICAgZGF0YS1zbG90PVwiYXZhdGFyLWltYWdlXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwiYXNwZWN0LXNxdWFyZSBzaXplLWZ1bGwgcm91bmRlZC1mdWxsIG9iamVjdC1jb3ZlclwiLFxuICAgICAgICBjbGFzc05hbWVcbiAgICAgICl9XG4gICAgICB7Li4ucHJvcHN9XG4gICAgLz5cbiAgKVxufVxuXG5mdW5jdGlvbiBBdmF0YXJGYWxsYmFjayh7XG4gIGNsYXNzTmFtZSxcbiAgLi4ucHJvcHNcbn06IEF2YXRhclByaW1pdGl2ZS5GYWxsYmFjay5Qcm9wcykge1xuICByZXR1cm4gKFxuICAgIDxBdmF0YXJQcmltaXRpdmUuRmFsbGJhY2tcbiAgICAgIGRhdGEtc2xvdD1cImF2YXRhci1mYWxsYmFja1wiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcImZsZXggc2l6ZS1mdWxsIGl0ZW1zLWNlbnRlciBqdXN0aWZ5LWNlbnRlciByb3VuZGVkLWZ1bGwgYmctbXV0ZWQgdGV4dC1zbSB0ZXh0LW11dGVkLWZvcmVncm91bmQgZ3JvdXAtZGF0YS1bc2l6ZT1zbV0vYXZhdGFyOnRleHQteHNcIixcbiAgICAgICAgY2xhc3NOYW1lXG4gICAgICApfVxuICAgICAgey4uLnByb3BzfVxuICAgIC8+XG4gIClcbn1cblxuZnVuY3Rpb24gQXZhdGFyQmFkZ2UoeyBjbGFzc05hbWUsIC4uLnByb3BzIH06IFJlYWN0LkNvbXBvbmVudFByb3BzPFwic3BhblwiPikge1xuICByZXR1cm4gKFxuICAgIDxzcGFuXG4gICAgICBkYXRhLXNsb3Q9XCJhdmF0YXItYmFkZ2VcIlxuICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgXCJhYnNvbHV0ZSByaWdodC0wIGJvdHRvbS0wIHotMTAgaW5saW5lLWZsZXggaXRlbXMtY2VudGVyIGp1c3RpZnktY2VudGVyIHJvdW5kZWQtZnVsbCBiZy1wcmltYXJ5IHRleHQtcHJpbWFyeS1mb3JlZ3JvdW5kIGJnLWJsZW5kLWNvbG9yIHJpbmctMiByaW5nLWJhY2tncm91bmQgc2VsZWN0LW5vbmVcIixcbiAgICAgICAgXCJncm91cC1kYXRhLVtzaXplPXNtXS9hdmF0YXI6c2l6ZS0yIGdyb3VwLWRhdGEtW3NpemU9c21dL2F2YXRhcjpbJj5zdmddOmhpZGRlblwiLFxuICAgICAgICBcImdyb3VwLWRhdGEtW3NpemU9ZGVmYXVsdF0vYXZhdGFyOnNpemUtMi41IGdyb3VwLWRhdGEtW3NpemU9ZGVmYXVsdF0vYXZhdGFyOlsmPnN2Z106c2l6ZS0yXCIsXG4gICAgICAgIFwiZ3JvdXAtZGF0YS1bc2l6ZT1sZ10vYXZhdGFyOnNpemUtMyBncm91cC1kYXRhLVtzaXplPWxnXS9hdmF0YXI6WyY+c3ZnXTpzaXplLTJcIixcbiAgICAgICAgY2xhc3NOYW1lXG4gICAgICApfVxuICAgICAgey4uLnByb3BzfVxuICAgIC8+XG4gIClcbn1cblxuZnVuY3Rpb24gQXZhdGFyR3JvdXAoeyBjbGFzc05hbWUsIC4uLnByb3BzIH06IFJlYWN0LkNvbXBvbmVudFByb3BzPFwiZGl2XCI+KSB7XG4gIHJldHVybiAoXG4gICAgPGRpdlxuICAgICAgZGF0YS1zbG90PVwiYXZhdGFyLWdyb3VwXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwiZ3JvdXAvYXZhdGFyLWdyb3VwIGZsZXggLXNwYWNlLXgtMiAqOmRhdGEtW3Nsb3Q9YXZhdGFyXTpyaW5nLTIgKjpkYXRhLVtzbG90PWF2YXRhcl06cmluZy1iYWNrZ3JvdW5kXCIsXG4gICAgICAgIGNsYXNzTmFtZVxuICAgICAgKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmZ1bmN0aW9uIEF2YXRhckdyb3VwQ291bnQoe1xuICBjbGFzc05hbWUsXG4gIC4uLnByb3BzXG59OiBSZWFjdC5Db21wb25lbnRQcm9wczxcImRpdlwiPikge1xuICByZXR1cm4gKFxuICAgIDxkaXZcbiAgICAgIGRhdGEtc2xvdD1cImF2YXRhci1ncm91cC1jb3VudFwiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcInJlbGF0aXZlIGZsZXggc2l6ZS04IHNocmluay0wIGl0ZW1zLWNlbnRlciBqdXN0aWZ5LWNlbnRlciByb3VuZGVkLWZ1bGwgYmctbXV0ZWQgdGV4dC1zbSB0ZXh0LW11dGVkLWZvcmVncm91bmQgcmluZy0yIHJpbmctYmFja2dyb3VuZCBncm91cC1oYXMtZGF0YS1bc2l6ZT1sZ10vYXZhdGFyLWdyb3VwOnNpemUtMTAgZ3JvdXAtaGFzLWRhdGEtW3NpemU9c21dL2F2YXRhci1ncm91cDpzaXplLTYgWyY+c3ZnXTpzaXplLTQgZ3JvdXAtaGFzLWRhdGEtW3NpemU9bGddL2F2YXRhci1ncm91cDpbJj5zdmddOnNpemUtNSBncm91cC1oYXMtZGF0YS1bc2l6ZT1zbV0vYXZhdGFyLWdyb3VwOlsmPnN2Z106c2l6ZS0zXCIsXG4gICAgICAgIGNsYXNzTmFtZVxuICAgICAgKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmV4cG9ydCB7XG4gIEF2YXRhcixcbiAgQXZhdGFySW1hZ2UsXG4gIEF2YXRhckZhbGxiYWNrLFxuICBBdmF0YXJHcm91cCxcbiAgQXZhdGFyR3JvdXBDb3VudCxcbiAgQXZhdGFyQmFkZ2UsXG59XG4iXX0=