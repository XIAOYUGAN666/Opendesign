import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/mcp/McpStatusBadge.tsx");const _jsxDEV = __vite__cjsImport1_react_jsxDevRuntime["jsxDEV"];import { cn } from "/src/lib/utils.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/mcp/McpStatusBadge.tsx";
import __vite__cjsImport1_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
export function mcpStatusLabel(status) {
	switch (status) {
		case "running": return "运行中";
		case "error": return "连接错误";
		case "stopped": return "未运行";
		default: return "未安装";
	}
}
export function riskLabel(risk) {
	switch (risk) {
		case "read": return "读取";
		case "write": return "写入";
		case "execute": return "执行";
		case "export": return "导出";
		case "external_effect": return "外部动作";
		case "destructive": return "破坏性";
		default: return risk;
	}
}
export function toolDisplayName(tool) {
	return tool.displayName || tool.name.split(".").at(-1) || tool.name;
}
export function McpStatusBadge({ status, className }) {
	return /* @__PURE__ */ _jsxDEV("span", {
		className: cn("inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium", status === "running" && "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300", status === "error" && "bg-destructive/10 text-destructive", (!status || status === "stopped" || status === "not_installed") && "bg-muted text-muted-foreground", className),
		children: [/* @__PURE__ */ _jsxDEV("span", { className: cn("size-1.5 rounded-full", status === "running" && "bg-emerald-500", status === "error" && "bg-destructive", (!status || status === "stopped" || status === "not_installed") && "bg-muted-foreground/60") }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 61,
			columnNumber: 7
		}, this), mcpStatusLabel(status)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 51,
		columnNumber: 5
	}, this);
}
_c = McpStatusBadge;
var _c;
$RefreshReg$(_c, "McpStatusBadge");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/mcp/McpStatusBadge.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/mcp/McpStatusBadge.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/mcp/McpStatusBadge.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/mcp/McpStatusBadge.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxVQUFVOzs7QUFHbkIsT0FBTyxTQUFTLGVBQWUsUUFBcUM7Q0FDbEUsUUFBUSxRQUFSO0VBQ0UsS0FBSyxXQUNILE9BQU87RUFDVCxLQUFLLFNBQ0gsT0FBTztFQUNULEtBQUssV0FDSCxPQUFPO0VBQ1QsU0FDRSxPQUFPO0NBQ1g7QUFDRjtBQUVBLE9BQU8sU0FBUyxVQUFVLE1BQWM7Q0FDdEMsUUFBUSxNQUFSO0VBQ0UsS0FBSyxRQUNILE9BQU87RUFDVCxLQUFLLFNBQ0gsT0FBTztFQUNULEtBQUssV0FDSCxPQUFPO0VBQ1QsS0FBSyxVQUNILE9BQU87RUFDVCxLQUFLLG1CQUNILE9BQU87RUFDVCxLQUFLLGVBQ0gsT0FBTztFQUNULFNBQ0UsT0FBTztDQUNYO0FBQ0Y7QUFFQSxPQUFPLFNBQVMsZ0JBQWdCLE1BRzdCO0NBQ0QsT0FBTyxLQUFLLGVBQWUsS0FBSyxLQUFLLE1BQU0sR0FBRyxFQUFFLEdBQUcsQ0FBQyxDQUFDLEtBQUssS0FBSztBQUNqRTtBQUVBLE9BQU8sU0FBUyxlQUFlLEVBQzdCLFFBQ0EsYUFJQztDQUNELE9BQ0Usd0JBQUMsUUFBRDtFQUNFLFdBQVcsR0FDVCxpRkFDQSxXQUFXLGFBQWEsNERBQ3hCLFdBQVcsV0FBVyx1Q0FDckIsQ0FBQyxVQUFVLFdBQVcsYUFBYSxXQUFXLG9CQUM3QyxrQ0FDRixTQUNGO1lBUkYsQ0FVRSx3QkFBQyxRQUFELEVBQ0UsV0FBVyxHQUNULHlCQUNBLFdBQVcsYUFBYSxrQkFDeEIsV0FBVyxXQUFXLG1CQUNyQixDQUFDLFVBQVUsV0FBVyxhQUFhLFdBQVcsb0JBQzdDLHdCQUNKLEVBQ0Q7Ozs7WUFDQSxlQUFlLE1BQU0sQ0FDbEI7Ozs7OztBQUVWIiwibmFtZXMiOltdLCJzb3VyY2VzIjpbIk1jcFN0YXR1c0JhZGdlLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyBjbiB9IGZyb20gXCJAL2xpYi91dGlsc1wiO1xuaW1wb3J0IHR5cGUgeyBNY3BTZXJ2ZXJTdGF0dXMgfSBmcm9tIFwiLi9NY3BTZXJ2ZXJNYW5hZ2VyUHJvdmlkZXJcIjtcblxuZXhwb3J0IGZ1bmN0aW9uIG1jcFN0YXR1c0xhYmVsKHN0YXR1czogTWNwU2VydmVyU3RhdHVzIHwgdW5kZWZpbmVkKSB7XG4gIHN3aXRjaCAoc3RhdHVzKSB7XG4gICAgY2FzZSBcInJ1bm5pbmdcIjpcbiAgICAgIHJldHVybiBcIui/kOihjOS4rVwiO1xuICAgIGNhc2UgXCJlcnJvclwiOlxuICAgICAgcmV0dXJuIFwi6L+e5o6l6ZSZ6K+vXCI7XG4gICAgY2FzZSBcInN0b3BwZWRcIjpcbiAgICAgIHJldHVybiBcIuacqui/kOihjFwiO1xuICAgIGRlZmF1bHQ6XG4gICAgICByZXR1cm4gXCLmnKrlronoo4VcIjtcbiAgfVxufVxuXG5leHBvcnQgZnVuY3Rpb24gcmlza0xhYmVsKHJpc2s6IHN0cmluZykge1xuICBzd2l0Y2ggKHJpc2spIHtcbiAgICBjYXNlIFwicmVhZFwiOlxuICAgICAgcmV0dXJuIFwi6K+75Y+WXCI7XG4gICAgY2FzZSBcIndyaXRlXCI6XG4gICAgICByZXR1cm4gXCLlhpnlhaVcIjtcbiAgICBjYXNlIFwiZXhlY3V0ZVwiOlxuICAgICAgcmV0dXJuIFwi5omn6KGMXCI7XG4gICAgY2FzZSBcImV4cG9ydFwiOlxuICAgICAgcmV0dXJuIFwi5a+85Ye6XCI7XG4gICAgY2FzZSBcImV4dGVybmFsX2VmZmVjdFwiOlxuICAgICAgcmV0dXJuIFwi5aSW6YOo5Yqo5L2cXCI7XG4gICAgY2FzZSBcImRlc3RydWN0aXZlXCI6XG4gICAgICByZXR1cm4gXCLnoLTlnY/mgKdcIjtcbiAgICBkZWZhdWx0OlxuICAgICAgcmV0dXJuIHJpc2s7XG4gIH1cbn1cblxuZXhwb3J0IGZ1bmN0aW9uIHRvb2xEaXNwbGF5TmFtZSh0b29sOiB7XG4gIGRpc3BsYXlOYW1lPzogc3RyaW5nO1xuICBuYW1lOiBzdHJpbmc7XG59KSB7XG4gIHJldHVybiB0b29sLmRpc3BsYXlOYW1lIHx8IHRvb2wubmFtZS5zcGxpdChcIi5cIikuYXQoLTEpIHx8IHRvb2wubmFtZTtcbn1cblxuZXhwb3J0IGZ1bmN0aW9uIE1jcFN0YXR1c0JhZGdlKHtcbiAgc3RhdHVzLFxuICBjbGFzc05hbWUsXG59OiB7XG4gIHN0YXR1czogTWNwU2VydmVyU3RhdHVzIHwgdW5kZWZpbmVkO1xuICBjbGFzc05hbWU/OiBzdHJpbmc7XG59KSB7XG4gIHJldHVybiAoXG4gICAgPHNwYW5cbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwiaW5saW5lLWZsZXggaXRlbXMtY2VudGVyIGdhcC0xLjUgcm91bmRlZC1mdWxsIHB4LTIgcHktMC41IHRleHQteHMgZm9udC1tZWRpdW1cIixcbiAgICAgICAgc3RhdHVzID09PSBcInJ1bm5pbmdcIiAmJiBcImJnLWVtZXJhbGQtNTAwLzEwIHRleHQtZW1lcmFsZC03MDAgZGFyazp0ZXh0LWVtZXJhbGQtMzAwXCIsXG4gICAgICAgIHN0YXR1cyA9PT0gXCJlcnJvclwiICYmIFwiYmctZGVzdHJ1Y3RpdmUvMTAgdGV4dC1kZXN0cnVjdGl2ZVwiLFxuICAgICAgICAoIXN0YXR1cyB8fCBzdGF0dXMgPT09IFwic3RvcHBlZFwiIHx8IHN0YXR1cyA9PT0gXCJub3RfaW5zdGFsbGVkXCIpICYmXG4gICAgICAgICAgXCJiZy1tdXRlZCB0ZXh0LW11dGVkLWZvcmVncm91bmRcIixcbiAgICAgICAgY2xhc3NOYW1lLFxuICAgICAgKX1cbiAgICA+XG4gICAgICA8c3BhblxuICAgICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICAgIFwic2l6ZS0xLjUgcm91bmRlZC1mdWxsXCIsXG4gICAgICAgICAgc3RhdHVzID09PSBcInJ1bm5pbmdcIiAmJiBcImJnLWVtZXJhbGQtNTAwXCIsXG4gICAgICAgICAgc3RhdHVzID09PSBcImVycm9yXCIgJiYgXCJiZy1kZXN0cnVjdGl2ZVwiLFxuICAgICAgICAgICghc3RhdHVzIHx8IHN0YXR1cyA9PT0gXCJzdG9wcGVkXCIgfHwgc3RhdHVzID09PSBcIm5vdF9pbnN0YWxsZWRcIikgJiZcbiAgICAgICAgICAgIFwiYmctbXV0ZWQtZm9yZWdyb3VuZC82MFwiLFxuICAgICAgICApfVxuICAgICAgLz5cbiAgICAgIHttY3BTdGF0dXNMYWJlbChzdGF0dXMpfVxuICAgIDwvc3Bhbj5cbiAgKTtcbn1cbiJdfQ==