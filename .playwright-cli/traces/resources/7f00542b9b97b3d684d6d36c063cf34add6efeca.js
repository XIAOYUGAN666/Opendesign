import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/plugins/PluginCatalogSidebar.tsx");const _jsxDEV = __vite__cjsImport5_react_jsxDevRuntime["jsxDEV"];import { Button } from "/src/components/ui/button.tsx";
import { cn } from "/src/lib/utils.ts";
import { mcpStatusLabel } from "/src/mcp/McpStatusBadge.tsx";
import { useMcpServerManager } from "/src/mcp/McpServerManagerProvider.tsx";
import { BoxesIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/plugins/PluginCatalogSidebar.tsx";
import __vite__cjsImport5_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
export function PluginCatalogSidebar({ selectedPluginId, onSelectPlugin }) {
	_s();
	const manager = useMcpServerManager();
	return /* @__PURE__ */ _jsxDEV("nav", {
		"aria-label": "连接器目录",
		className: "plugin-catalog-sidebar flex w-[var(--plugin-sidebar-width)] shrink-0 flex-col border-r bg-chrome text-chrome-foreground",
		children: [/* @__PURE__ */ _jsxDEV("div", {
			className: "border-b px-4 py-3",
			children: [/* @__PURE__ */ _jsxDEV("h2", {
				className: "text-sm font-medium",
				children: "连接器"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 24,
				columnNumber: 9
			}, this), /* @__PURE__ */ _jsxDEV("p", {
				className: "mt-1 text-xs text-muted-foreground",
				children: "本地可安装连接器"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 25,
				columnNumber: 9
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 23,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("div", {
			className: "min-h-0 flex-1 overflow-y-auto p-2",
			children: manager.catalog.map((plugin) => {
				const selected = plugin.id === selectedPluginId;
				const status = manager.mutatingServerId === plugin.id ? "安装中" : plugin.installState === "not_installed" ? "未安装" : mcpStatusLabel(manager.statusForPlugin(plugin));
				return /* @__PURE__ */ _jsxDEV(Button, {
					type: "button",
					variant: "ghost",
					"aria-current": selected ? "page" : undefined,
					className: cn("h-auto w-full items-start justify-start rounded-lg px-3 py-2 text-left", selected && "bg-muted"),
					onClick: () => onSelectPlugin(plugin.id),
					children: [/* @__PURE__ */ _jsxDEV(BoxesIcon, { className: "mt-0.5 size-4 shrink-0" }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 49,
						columnNumber: 15
					}, this), /* @__PURE__ */ _jsxDEV("span", {
						className: "min-w-0 flex-1",
						children: [
							/* @__PURE__ */ _jsxDEV("span", {
								className: "block truncate text-sm font-medium",
								children: plugin.name
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 51,
								columnNumber: 17
							}, this),
							/* @__PURE__ */ _jsxDEV("span", {
								className: "mt-1 line-clamp-2 block text-xs font-normal text-muted-foreground",
								children: plugin.description
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 54,
								columnNumber: 17
							}, this),
							/* @__PURE__ */ _jsxDEV("span", {
								className: "mt-2 inline-flex rounded-full bg-muted px-1.5 py-0.5 text-[11px] font-normal text-muted-foreground",
								children: status
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 57,
								columnNumber: 17
							}, this)
						]
					}, void 0, true, {
						fileName: _jsxFileName,
						lineNumber: 50,
						columnNumber: 15
					}, this)]
				}, plugin.id, true, {
					fileName: _jsxFileName,
					lineNumber: 38,
					columnNumber: 13
				}, this);
			})
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 27,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 19,
		columnNumber: 5
	}, this);
}
_s(PluginCatalogSidebar, "Olnbq5jAsDX/6HHybThNChJKnGE=", false, function() {
	return [useMcpServerManager];
});
_c = PluginCatalogSidebar;
var _c;
$RefreshReg$(_c, "PluginCatalogSidebar");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/plugins/PluginCatalogSidebar.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/plugins/PluginCatalogSidebar.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/plugins/PluginCatalogSidebar.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/plugins/PluginCatalogSidebar.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxjQUFjO0FBQ3ZCLFNBQVMsVUFBVTtBQUNuQixTQUFTLHNCQUFzQjtBQUMvQixTQUFTLDJCQUEyQjtBQUNwQyxTQUFTLGlCQUFpQjs7OztBQU8xQixPQUFPLFNBQVMscUJBQXFCLEVBQ25DLGtCQUNBLGtCQUM0Qjs7Q0FDNUIsTUFBTSxVQUFVLG9CQUFvQjtDQUVwQyxPQUNFLHdCQUFDLE9BQUQ7RUFDRSxjQUFXO0VBQ1gsV0FBVTtZQUZaLENBSUUsd0JBQUMsT0FBRDtHQUFLLFdBQVU7YUFBZixDQUNFLHdCQUFDLE1BQUQ7SUFBSSxXQUFVO2NBQXNCO0dBQU87Ozs7YUFDM0Msd0JBQUMsS0FBRDtJQUFHLFdBQVU7Y0FBcUM7R0FBVzs7OztXQUMxRDs7Ozs7WUFDTCx3QkFBQyxPQUFEO0dBQUssV0FBVTthQUNaLFFBQVEsUUFBUSxLQUFLLFdBQVc7SUFDL0IsTUFBTSxXQUFXLE9BQU8sT0FBTztJQUMvQixNQUFNLFNBQ0osUUFBUSxxQkFBcUIsT0FBTyxLQUNoQyxRQUNBLE9BQU8saUJBQWlCLGtCQUN0QixRQUNBLGVBQWUsUUFBUSxnQkFBZ0IsTUFBTSxDQUFDO0lBRXRELE9BQ0Usd0JBQUMsUUFBRDtLQUVFLE1BQUs7S0FDTCxTQUFRO0tBQ1IsZ0JBQWMsV0FBVyxTQUFTO0tBQ2xDLFdBQVcsR0FDVCwwRUFDQSxZQUFZLFVBQ2Q7S0FDQSxlQUFlLGVBQWUsT0FBTyxFQUFFO2VBVHpDLENBV0Usd0JBQUMsV0FBRCxFQUFXLFdBQVUseUJBQTBCOzs7O2VBQy9DLHdCQUFDLFFBQUQ7TUFBTSxXQUFVO2dCQUFoQjtPQUNFLHdCQUFDLFFBQUQ7UUFBTSxXQUFVO2tCQUNiLE9BQU87T0FDSjs7Ozs7T0FDTix3QkFBQyxRQUFEO1FBQU0sV0FBVTtrQkFDYixPQUFPO09BQ0o7Ozs7O09BQ04sd0JBQUMsUUFBRDtRQUFNLFdBQVU7a0JBQ2I7T0FDRzs7Ozs7TUFDRjs7Ozs7YUFDQTtPQXRCRCxPQUFPOzs7O1dBc0JOO0dBRVosQ0FBQztFQUNFOzs7O1VBQ0Y7Ozs7OztBQUVUIiwibmFtZXMiOltdLCJzb3VyY2VzIjpbIlBsdWdpbkNhdGFsb2dTaWRlYmFyLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyBCdXR0b24gfSBmcm9tIFwiQC9jb21wb25lbnRzL3VpL2J1dHRvblwiO1xuaW1wb3J0IHsgY24gfSBmcm9tIFwiQC9saWIvdXRpbHNcIjtcbmltcG9ydCB7IG1jcFN0YXR1c0xhYmVsIH0gZnJvbSBcIkAvbWNwL01jcFN0YXR1c0JhZGdlXCI7XG5pbXBvcnQgeyB1c2VNY3BTZXJ2ZXJNYW5hZ2VyIH0gZnJvbSBcIkAvbWNwL01jcFNlcnZlck1hbmFnZXJQcm92aWRlclwiO1xuaW1wb3J0IHsgQm94ZXNJY29uIH0gZnJvbSBcImx1Y2lkZS1yZWFjdFwiO1xuXG50eXBlIFBsdWdpbkNhdGFsb2dTaWRlYmFyUHJvcHMgPSB7XG4gIHNlbGVjdGVkUGx1Z2luSWQ/OiBzdHJpbmc7XG4gIG9uU2VsZWN0UGx1Z2luOiAocGx1Z2luSWQ6IHN0cmluZykgPT4gdm9pZDtcbn07XG5cbmV4cG9ydCBmdW5jdGlvbiBQbHVnaW5DYXRhbG9nU2lkZWJhcih7XG4gIHNlbGVjdGVkUGx1Z2luSWQsXG4gIG9uU2VsZWN0UGx1Z2luLFxufTogUGx1Z2luQ2F0YWxvZ1NpZGViYXJQcm9wcykge1xuICBjb25zdCBtYW5hZ2VyID0gdXNlTWNwU2VydmVyTWFuYWdlcigpO1xuXG4gIHJldHVybiAoXG4gICAgPG5hdlxuICAgICAgYXJpYS1sYWJlbD1cIui/nuaOpeWZqOebruW9lVwiXG4gICAgICBjbGFzc05hbWU9XCJwbHVnaW4tY2F0YWxvZy1zaWRlYmFyIGZsZXggdy1bdmFyKC0tcGx1Z2luLXNpZGViYXItd2lkdGgpXSBzaHJpbmstMCBmbGV4LWNvbCBib3JkZXItciBiZy1jaHJvbWUgdGV4dC1jaHJvbWUtZm9yZWdyb3VuZFwiXG4gICAgPlxuICAgICAgPGRpdiBjbGFzc05hbWU9XCJib3JkZXItYiBweC00IHB5LTNcIj5cbiAgICAgICAgPGgyIGNsYXNzTmFtZT1cInRleHQtc20gZm9udC1tZWRpdW1cIj7ov57mjqXlmag8L2gyPlxuICAgICAgICA8cCBjbGFzc05hbWU9XCJtdC0xIHRleHQteHMgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCI+5pys5Zyw5Y+v5a6J6KOF6L+e5o6l5ZmoPC9wPlxuICAgICAgPC9kaXY+XG4gICAgICA8ZGl2IGNsYXNzTmFtZT1cIm1pbi1oLTAgZmxleC0xIG92ZXJmbG93LXktYXV0byBwLTJcIj5cbiAgICAgICAge21hbmFnZXIuY2F0YWxvZy5tYXAoKHBsdWdpbikgPT4ge1xuICAgICAgICAgIGNvbnN0IHNlbGVjdGVkID0gcGx1Z2luLmlkID09PSBzZWxlY3RlZFBsdWdpbklkO1xuICAgICAgICAgIGNvbnN0IHN0YXR1cyA9XG4gICAgICAgICAgICBtYW5hZ2VyLm11dGF0aW5nU2VydmVySWQgPT09IHBsdWdpbi5pZFxuICAgICAgICAgICAgICA/IFwi5a6J6KOF5LitXCJcbiAgICAgICAgICAgICAgOiBwbHVnaW4uaW5zdGFsbFN0YXRlID09PSBcIm5vdF9pbnN0YWxsZWRcIlxuICAgICAgICAgICAgICAgID8gXCLmnKrlronoo4VcIlxuICAgICAgICAgICAgICAgIDogbWNwU3RhdHVzTGFiZWwobWFuYWdlci5zdGF0dXNGb3JQbHVnaW4ocGx1Z2luKSk7XG5cbiAgICAgICAgICByZXR1cm4gKFxuICAgICAgICAgICAgPEJ1dHRvblxuICAgICAgICAgICAgICBrZXk9e3BsdWdpbi5pZH1cbiAgICAgICAgICAgICAgdHlwZT1cImJ1dHRvblwiXG4gICAgICAgICAgICAgIHZhcmlhbnQ9XCJnaG9zdFwiXG4gICAgICAgICAgICAgIGFyaWEtY3VycmVudD17c2VsZWN0ZWQgPyBcInBhZ2VcIiA6IHVuZGVmaW5lZH1cbiAgICAgICAgICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgICAgICAgICBcImgtYXV0byB3LWZ1bGwgaXRlbXMtc3RhcnQganVzdGlmeS1zdGFydCByb3VuZGVkLWxnIHB4LTMgcHktMiB0ZXh0LWxlZnRcIixcbiAgICAgICAgICAgICAgICBzZWxlY3RlZCAmJiBcImJnLW11dGVkXCIsXG4gICAgICAgICAgICAgICl9XG4gICAgICAgICAgICAgIG9uQ2xpY2s9eygpID0+IG9uU2VsZWN0UGx1Z2luKHBsdWdpbi5pZCl9XG4gICAgICAgICAgICA+XG4gICAgICAgICAgICAgIDxCb3hlc0ljb24gY2xhc3NOYW1lPVwibXQtMC41IHNpemUtNCBzaHJpbmstMFwiIC8+XG4gICAgICAgICAgICAgIDxzcGFuIGNsYXNzTmFtZT1cIm1pbi13LTAgZmxleC0xXCI+XG4gICAgICAgICAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwiYmxvY2sgdHJ1bmNhdGUgdGV4dC1zbSBmb250LW1lZGl1bVwiPlxuICAgICAgICAgICAgICAgICAge3BsdWdpbi5uYW1lfVxuICAgICAgICAgICAgICAgIDwvc3Bhbj5cbiAgICAgICAgICAgICAgICA8c3BhbiBjbGFzc05hbWU9XCJtdC0xIGxpbmUtY2xhbXAtMiBibG9jayB0ZXh0LXhzIGZvbnQtbm9ybWFsIHRleHQtbXV0ZWQtZm9yZWdyb3VuZFwiPlxuICAgICAgICAgICAgICAgICAge3BsdWdpbi5kZXNjcmlwdGlvbn1cbiAgICAgICAgICAgICAgICA8L3NwYW4+XG4gICAgICAgICAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwibXQtMiBpbmxpbmUtZmxleCByb3VuZGVkLWZ1bGwgYmctbXV0ZWQgcHgtMS41IHB5LTAuNSB0ZXh0LVsxMXB4XSBmb250LW5vcm1hbCB0ZXh0LW11dGVkLWZvcmVncm91bmRcIj5cbiAgICAgICAgICAgICAgICAgIHtzdGF0dXN9XG4gICAgICAgICAgICAgICAgPC9zcGFuPlxuICAgICAgICAgICAgICA8L3NwYW4+XG4gICAgICAgICAgICA8L0J1dHRvbj5cbiAgICAgICAgICApO1xuICAgICAgICB9KX1cbiAgICAgIDwvZGl2PlxuICAgIDwvbmF2PlxuICApO1xufVxuIl19