import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/RuntimeProvider.tsx");const _jsxDEV = __vite__cjsImport6_react_jsxDevRuntime["jsxDEV"];import { AssistantRuntimeProvider, Tools, useAui } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { useStreamRuntime } from "/node_modules/.vite/deps/@assistant-ui_react-langchain.js?v=b3a8897f";
import { Client } from "/node_modules/.vite/deps/@langchain_langgraph-sdk.js?v=689f221f";
import { ApprovalRuntimeProvider } from "/src/assistant/approval/ApprovalRuntimeProvider.tsx";
import { createAgentServerThreadListAdapter } from "/src/assistant/agentServerThreadListAdapter.ts";
import { subagentToolkit } from "/src/assistant/subagents/TaskSubagentToolUI.tsx";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/RuntimeProvider.tsx";
import __vite__cjsImport6_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
const DEFAULT_AGENT_API_URL = "http://127.0.0.1:2024";
const DEFAULT_ASSISTANT_ID = "agent";
const AGENT_SERVER_CATALOG_TIMEOUT_MS = 15e3;
const agentServerClient = new Client({
	apiUrl: DEFAULT_AGENT_API_URL,
	timeoutMs: AGENT_SERVER_CATALOG_TIMEOUT_MS
});
const agentServerThreadListAdapter = createAgentServerThreadListAdapter(agentServerClient.threads, { graphId: DEFAULT_ASSISTANT_ID });
export function RuntimeProvider({ children }) {
	_s();
	const runtime = useStreamRuntime({
		apiUrl: DEFAULT_AGENT_API_URL,
		assistantId: DEFAULT_ASSISTANT_ID,
		unstable_threadListAdapter: agentServerThreadListAdapter
	});
	const aui = useAui({ tools: Tools({ toolkit: subagentToolkit }) });
	return /* @__PURE__ */ _jsxDEV(AssistantRuntimeProvider, {
		aui,
		runtime,
		children: /* @__PURE__ */ _jsxDEV(ApprovalRuntimeProvider, { children }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 36,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 35,
		columnNumber: 5
	}, this);
}
_s(RuntimeProvider, "rJ3B4qrgBSbC1m2ytrcFFU/BvSM=", false, function() {
	return [useStreamRuntime, useAui];
});
_c = RuntimeProvider;
var _c;
$RefreshReg$(_c, "RuntimeProvider");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/RuntimeProvider.tsx?t=1785498533969";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/RuntimeProvider.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/RuntimeProvider.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/RuntimeProvider.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FDRSwwQkFDQSxPQUNBLGNBQ0s7QUFDUCxTQUFTLHdCQUF3QjtBQUNqQyxTQUFTLGNBQWM7QUFFdkIsU0FBUywrQkFBK0I7QUFDeEMsU0FBUywwQ0FBMEM7QUFDbkQsU0FBUyx1QkFBdUI7Ozs7QUFFaEMsTUFBTSx3QkFBd0I7QUFDOUIsTUFBTSx1QkFBdUI7QUFDN0IsTUFBTSxrQ0FBa0M7QUFFeEMsTUFBTSxvQkFBb0IsSUFBSSxPQUFPO0NBQ25DLFFBQVE7Q0FDUixXQUFXO0FBQ2IsQ0FBQztBQUNELE1BQU0sK0JBQStCLG1DQUNuQyxrQkFBa0IsU0FDbEIsRUFBRSxTQUFTLHFCQUFxQixDQUNsQztBQUVBLE9BQU8sU0FBUyxnQkFBZ0IsRUFBRSxZQUErQjs7Q0FDL0QsTUFBTSxVQUFVLGlCQUFpQjtFQUMvQixRQUFRO0VBQ1IsYUFBYTtFQUNiLDRCQUE0QjtDQUM5QixDQUFDO0NBQ0QsTUFBTSxNQUFNLE9BQU8sRUFBRSxPQUFPLE1BQU0sRUFBRSxTQUFTLGdCQUFnQixDQUFDLEVBQUUsQ0FBQztDQUVqRSxPQUNFLHdCQUFDLDBCQUFEO0VBQStCO0VBQWM7WUFDM0Msd0JBQUMseUJBQUQsRUFBMEIsU0FBa0M7Ozs7O0NBQ3BDOzs7OztBQUU5QiIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJSdW50aW1lUHJvdmlkZXIudHN4Il0sInZlcnNpb24iOjMsInNvdXJjZXNDb250ZW50IjpbImltcG9ydCB7XG4gIEFzc2lzdGFudFJ1bnRpbWVQcm92aWRlcixcbiAgVG9vbHMsXG4gIHVzZUF1aSxcbn0gZnJvbSBcIkBhc3Npc3RhbnQtdWkvcmVhY3RcIjtcbmltcG9ydCB7IHVzZVN0cmVhbVJ1bnRpbWUgfSBmcm9tIFwiQGFzc2lzdGFudC11aS9yZWFjdC1sYW5nY2hhaW5cIjtcbmltcG9ydCB7IENsaWVudCB9IGZyb20gXCJAbGFuZ2NoYWluL2xhbmdncmFwaC1zZGtcIjtcbmltcG9ydCB7IHR5cGUgUHJvcHNXaXRoQ2hpbGRyZW4gfSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB7IEFwcHJvdmFsUnVudGltZVByb3ZpZGVyIH0gZnJvbSBcIi4vYXBwcm92YWwvQXBwcm92YWxSdW50aW1lUHJvdmlkZXJcIjtcbmltcG9ydCB7IGNyZWF0ZUFnZW50U2VydmVyVGhyZWFkTGlzdEFkYXB0ZXIgfSBmcm9tIFwiLi9hZ2VudFNlcnZlclRocmVhZExpc3RBZGFwdGVyXCI7XG5pbXBvcnQgeyBzdWJhZ2VudFRvb2xraXQgfSBmcm9tIFwiLi9zdWJhZ2VudHMvVGFza1N1YmFnZW50VG9vbFVJXCI7XG5cbmNvbnN0IERFRkFVTFRfQUdFTlRfQVBJX1VSTCA9IFwiaHR0cDovLzEyNy4wLjAuMToyMDI0XCI7XG5jb25zdCBERUZBVUxUX0FTU0lTVEFOVF9JRCA9IFwiYWdlbnRcIjtcbmNvbnN0IEFHRU5UX1NFUlZFUl9DQVRBTE9HX1RJTUVPVVRfTVMgPSAxNV8wMDA7XG5cbmNvbnN0IGFnZW50U2VydmVyQ2xpZW50ID0gbmV3IENsaWVudCh7XG4gIGFwaVVybDogREVGQVVMVF9BR0VOVF9BUElfVVJMLFxuICB0aW1lb3V0TXM6IEFHRU5UX1NFUlZFUl9DQVRBTE9HX1RJTUVPVVRfTVMsXG59KTtcbmNvbnN0IGFnZW50U2VydmVyVGhyZWFkTGlzdEFkYXB0ZXIgPSBjcmVhdGVBZ2VudFNlcnZlclRocmVhZExpc3RBZGFwdGVyKFxuICBhZ2VudFNlcnZlckNsaWVudC50aHJlYWRzLFxuICB7IGdyYXBoSWQ6IERFRkFVTFRfQVNTSVNUQU5UX0lEIH0sXG4pO1xuXG5leHBvcnQgZnVuY3Rpb24gUnVudGltZVByb3ZpZGVyKHsgY2hpbGRyZW4gfTogUHJvcHNXaXRoQ2hpbGRyZW4pIHtcbiAgY29uc3QgcnVudGltZSA9IHVzZVN0cmVhbVJ1bnRpbWUoe1xuICAgIGFwaVVybDogREVGQVVMVF9BR0VOVF9BUElfVVJMLFxuICAgIGFzc2lzdGFudElkOiBERUZBVUxUX0FTU0lTVEFOVF9JRCxcbiAgICB1bnN0YWJsZV90aHJlYWRMaXN0QWRhcHRlcjogYWdlbnRTZXJ2ZXJUaHJlYWRMaXN0QWRhcHRlcixcbiAgfSk7XG4gIGNvbnN0IGF1aSA9IHVzZUF1aSh7IHRvb2xzOiBUb29scyh7IHRvb2xraXQ6IHN1YmFnZW50VG9vbGtpdCB9KSB9KTtcblxuICByZXR1cm4gKFxuICAgIDxBc3Npc3RhbnRSdW50aW1lUHJvdmlkZXIgYXVpPXthdWl9IHJ1bnRpbWU9e3J1bnRpbWV9PlxuICAgICAgPEFwcHJvdmFsUnVudGltZVByb3ZpZGVyPntjaGlsZHJlbn08L0FwcHJvdmFsUnVudGltZVByb3ZpZGVyPlxuICAgIDwvQXNzaXN0YW50UnVudGltZVByb3ZpZGVyPlxuICApO1xufVxuIl19