import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/ThreadRuntimeStatus.tsx");const _jsxDEV = __vite__cjsImport3_react_jsxDevRuntime["jsxDEV"];import { useAuiState } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { useLangChainError, useLangChainStream } from "/node_modules/.vite/deps/@assistant-ui_react-langchain.js?v=b3a8897f";
import { AlertCircleIcon, LoaderCircleIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadRuntimeStatus.tsx";
import __vite__cjsImport3_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
function errorMessage(error) {
	if (error instanceof Error && error.message) return error.message;
	if (typeof error === "string" && error) return error;
	return "加载或继续任务时发生错误。请检查本地 Agent 服务后重试。";
}
export function ThreadRuntimeStatus() {
	_s();
	const isThreadLoading = useAuiState((state) => state.thread.isLoading);
	const stream = useLangChainStream();
	const error = useLangChainError();
	const isHydrating = isThreadLoading || stream?.isThreadLoading === true;
	if (error) {
		return /* @__PURE__ */ _jsxDEV("div", {
			role: "alert",
			"data-slot": "aui-thread-runtime-error",
			className: "border-destructive/40 bg-destructive/10 text-destructive mx-auto mb-4 flex w-full max-w-(--thread-max-width) items-start gap-2 rounded-lg border px-3 py-2 text-sm",
			children: [/* @__PURE__ */ _jsxDEV(AlertCircleIcon, {
				"aria-hidden": "true",
				className: "mt-0.5 size-4 shrink-0"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 27,
				columnNumber: 9
			}, this), /* @__PURE__ */ _jsxDEV("div", {
				className: "min-w-0",
				children: [/* @__PURE__ */ _jsxDEV("p", {
					className: "font-medium",
					children: "无法加载任务"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 29,
					columnNumber: 11
				}, this), /* @__PURE__ */ _jsxDEV("p", {
					className: "break-words opacity-90",
					children: errorMessage(error)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 30,
					columnNumber: 11
				}, this)]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 28,
				columnNumber: 9
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 22,
			columnNumber: 7
		}, this);
	}
	if (!isHydrating) return null;
	return /* @__PURE__ */ _jsxDEV("div", {
		role: "status",
		"aria-label": "正在加载任务",
		"data-slot": "aui-thread-runtime-loading",
		className: "text-muted-foreground mx-auto mb-4 flex w-full max-w-(--thread-max-width) items-center gap-2 px-2 text-sm",
		children: [/* @__PURE__ */ _jsxDEV(LoaderCircleIcon, {
			"aria-hidden": "true",
			className: "size-4 animate-spin motion-reduce:animate-none"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 45,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("span", { children: "正在加载任务…" }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 49,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 39,
		columnNumber: 5
	}, this);
}
_s(ThreadRuntimeStatus, "MrQ82vgtFQ5mjiz/Guh70eCde0M=", false, function() {
	return [
		useAuiState,
		useLangChainStream,
		useLangChainError
	];
});
_c = ThreadRuntimeStatus;
var _c;
$RefreshReg$(_c, "ThreadRuntimeStatus");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/ThreadRuntimeStatus.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadRuntimeStatus.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadRuntimeStatus.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadRuntimeStatus.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxtQkFBbUI7QUFDNUIsU0FDRSxtQkFDQSwwQkFDSztBQUNQLFNBQVMsaUJBQWlCLHdCQUF3Qjs7OztBQUVsRCxTQUFTLGFBQWEsT0FBd0I7Q0FDNUMsSUFBSSxpQkFBaUIsU0FBUyxNQUFNLFNBQVMsT0FBTyxNQUFNO0NBQzFELElBQUksT0FBTyxVQUFVLFlBQVksT0FBTyxPQUFPO0NBQy9DLE9BQU87QUFDVDtBQUVBLE9BQU8sU0FBUyxzQkFBc0I7O0NBQ3BDLE1BQU0sa0JBQWtCLGFBQWEsVUFBVSxNQUFNLE9BQU8sU0FBUztDQUNyRSxNQUFNLFNBQVMsbUJBQW1CO0NBQ2xDLE1BQU0sUUFBUSxrQkFBa0I7Q0FDaEMsTUFBTSxjQUFjLG1CQUFtQixRQUFRLG9CQUFvQjtDQUVuRSxJQUFJLE9BQU87RUFDVCxPQUNFLHdCQUFDLE9BQUQ7R0FDRSxNQUFLO0dBQ0wsYUFBVTtHQUNWLFdBQVU7YUFIWixDQUtFLHdCQUFDLGlCQUFEO0lBQWlCLGVBQVk7SUFBTyxXQUFVO0dBQTBCOzs7O2FBQ3hFLHdCQUFDLE9BQUQ7SUFBSyxXQUFVO2NBQWYsQ0FDRSx3QkFBQyxLQUFEO0tBQUcsV0FBVTtlQUFjO0lBQVM7Ozs7Y0FDcEMsd0JBQUMsS0FBRDtLQUFHLFdBQVU7ZUFBMEIsYUFBYSxLQUFLO0lBQUs7Ozs7WUFDM0Q7Ozs7O1dBQ0Y7Ozs7OztDQUVUO0NBRUEsSUFBSSxDQUFDLGFBQWEsT0FBTztDQUV6QixPQUNFLHdCQUFDLE9BQUQ7RUFDRSxNQUFLO0VBQ0wsY0FBVztFQUNYLGFBQVU7RUFDVixXQUFVO1lBSlosQ0FNRSx3QkFBQyxrQkFBRDtHQUNFLGVBQVk7R0FDWixXQUFVO0VBQ1g7Ozs7WUFDRCx3QkFBQyxRQUFELFlBQU0sVUFBYTs7OztVQUNoQjs7Ozs7O0FBRVQiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiVGhyZWFkUnVudGltZVN0YXR1cy50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHsgdXNlQXVpU3RhdGUgfSBmcm9tIFwiQGFzc2lzdGFudC11aS9yZWFjdFwiO1xuaW1wb3J0IHtcbiAgdXNlTGFuZ0NoYWluRXJyb3IsXG4gIHVzZUxhbmdDaGFpblN0cmVhbSxcbn0gZnJvbSBcIkBhc3Npc3RhbnQtdWkvcmVhY3QtbGFuZ2NoYWluXCI7XG5pbXBvcnQgeyBBbGVydENpcmNsZUljb24sIExvYWRlckNpcmNsZUljb24gfSBmcm9tIFwibHVjaWRlLXJlYWN0XCI7XG5cbmZ1bmN0aW9uIGVycm9yTWVzc2FnZShlcnJvcjogdW5rbm93bik6IHN0cmluZyB7XG4gIGlmIChlcnJvciBpbnN0YW5jZW9mIEVycm9yICYmIGVycm9yLm1lc3NhZ2UpIHJldHVybiBlcnJvci5tZXNzYWdlO1xuICBpZiAodHlwZW9mIGVycm9yID09PSBcInN0cmluZ1wiICYmIGVycm9yKSByZXR1cm4gZXJyb3I7XG4gIHJldHVybiBcIuWKoOi9veaIlue7p+e7reS7u+WKoeaXtuWPkeeUn+mUmeivr+OAguivt+ajgOafpeacrOWcsCBBZ2VudCDmnI3liqHlkI7ph43or5XjgIJcIjtcbn1cblxuZXhwb3J0IGZ1bmN0aW9uIFRocmVhZFJ1bnRpbWVTdGF0dXMoKSB7XG4gIGNvbnN0IGlzVGhyZWFkTG9hZGluZyA9IHVzZUF1aVN0YXRlKChzdGF0ZSkgPT4gc3RhdGUudGhyZWFkLmlzTG9hZGluZyk7XG4gIGNvbnN0IHN0cmVhbSA9IHVzZUxhbmdDaGFpblN0cmVhbSgpO1xuICBjb25zdCBlcnJvciA9IHVzZUxhbmdDaGFpbkVycm9yKCk7XG4gIGNvbnN0IGlzSHlkcmF0aW5nID0gaXNUaHJlYWRMb2FkaW5nIHx8IHN0cmVhbT8uaXNUaHJlYWRMb2FkaW5nID09PSB0cnVlO1xuXG4gIGlmIChlcnJvcikge1xuICAgIHJldHVybiAoXG4gICAgICA8ZGl2XG4gICAgICAgIHJvbGU9XCJhbGVydFwiXG4gICAgICAgIGRhdGEtc2xvdD1cImF1aS10aHJlYWQtcnVudGltZS1lcnJvclwiXG4gICAgICAgIGNsYXNzTmFtZT1cImJvcmRlci1kZXN0cnVjdGl2ZS80MCBiZy1kZXN0cnVjdGl2ZS8xMCB0ZXh0LWRlc3RydWN0aXZlIG14LWF1dG8gbWItNCBmbGV4IHctZnVsbCBtYXgtdy0oLS10aHJlYWQtbWF4LXdpZHRoKSBpdGVtcy1zdGFydCBnYXAtMiByb3VuZGVkLWxnIGJvcmRlciBweC0zIHB5LTIgdGV4dC1zbVwiXG4gICAgICA+XG4gICAgICAgIDxBbGVydENpcmNsZUljb24gYXJpYS1oaWRkZW49XCJ0cnVlXCIgY2xhc3NOYW1lPVwibXQtMC41IHNpemUtNCBzaHJpbmstMFwiIC8+XG4gICAgICAgIDxkaXYgY2xhc3NOYW1lPVwibWluLXctMFwiPlxuICAgICAgICAgIDxwIGNsYXNzTmFtZT1cImZvbnQtbWVkaXVtXCI+5peg5rOV5Yqg6L295Lu75YqhPC9wPlxuICAgICAgICAgIDxwIGNsYXNzTmFtZT1cImJyZWFrLXdvcmRzIG9wYWNpdHktOTBcIj57ZXJyb3JNZXNzYWdlKGVycm9yKX08L3A+XG4gICAgICAgIDwvZGl2PlxuICAgICAgPC9kaXY+XG4gICAgKTtcbiAgfVxuXG4gIGlmICghaXNIeWRyYXRpbmcpIHJldHVybiBudWxsO1xuXG4gIHJldHVybiAoXG4gICAgPGRpdlxuICAgICAgcm9sZT1cInN0YXR1c1wiXG4gICAgICBhcmlhLWxhYmVsPVwi5q2j5Zyo5Yqg6L295Lu75YqhXCJcbiAgICAgIGRhdGEtc2xvdD1cImF1aS10aHJlYWQtcnVudGltZS1sb2FkaW5nXCJcbiAgICAgIGNsYXNzTmFtZT1cInRleHQtbXV0ZWQtZm9yZWdyb3VuZCBteC1hdXRvIG1iLTQgZmxleCB3LWZ1bGwgbWF4LXctKC0tdGhyZWFkLW1heC13aWR0aCkgaXRlbXMtY2VudGVyIGdhcC0yIHB4LTIgdGV4dC1zbVwiXG4gICAgPlxuICAgICAgPExvYWRlckNpcmNsZUljb25cbiAgICAgICAgYXJpYS1oaWRkZW49XCJ0cnVlXCJcbiAgICAgICAgY2xhc3NOYW1lPVwic2l6ZS00IGFuaW1hdGUtc3BpbiBtb3Rpb24tcmVkdWNlOmFuaW1hdGUtbm9uZVwiXG4gICAgICAvPlxuICAgICAgPHNwYW4+5q2j5Zyo5Yqg6L295Lu75Yqh4oCmPC9zcGFuPlxuICAgIDwvZGl2PlxuICApO1xufVxuIl19