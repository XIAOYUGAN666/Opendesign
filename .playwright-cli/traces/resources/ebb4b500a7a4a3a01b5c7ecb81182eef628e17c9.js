import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/interrupts/LangGraphRunConfigProvider.tsx");const createContext = __vite__cjsImport0_react["createContext"]; const useContext = __vite__cjsImport0_react["useContext"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport3_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { useAuiEvent, useAuiState } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { agentRuntimeContextFromRunConfig, userTimeZoneFromOperatingSystem } from "/src/assistant/modelCatalog.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/interrupts/LangGraphRunConfigProvider.tsx";
import __vite__cjsImport3_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$();
const LangGraphRunConfigsContext = createContext(undefined);
_c = LangGraphRunConfigsContext;
function createRunConfigSnapshot(runConfig) {
	const { user_time_zone: _previousTimeZone, ...context } = agentRuntimeContextFromRunConfig(runConfig);
	const userTimeZone = userTimeZoneFromOperatingSystem();
	const custom = Object.freeze({
		...context,
		...userTimeZone ? { user_time_zone: userTimeZone } : {}
	});
	return Object.freeze({ custom });
}
export function LangGraphRunConfigProvider({ children }) {
	_s();
	const threadId = useAuiState((state) => state.threads.mainThreadId);
	const runConfig = useAuiState((state) => state.composer.runConfig);
	const [runConfigs, setRunConfigs] = useState(() => new Map());
	useAuiEvent("thread.runStart", () => {
		if (!threadId) return;
		setRunConfigs((current) => {
			const next = new Map(current);
			next.set(threadId, createRunConfigSnapshot(runConfig));
			return next;
		});
	});
	return /* @__PURE__ */ _jsxDEV(LangGraphRunConfigsContext.Provider, {
		value: runConfigs,
		children
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 47,
		columnNumber: 5
	}, this);
}
_s(LangGraphRunConfigProvider, "LudnF036vqVrZ/2Qk62h9ijAH3w=", false, function() {
	return [
		useAuiState,
		useAuiState,
		useAuiEvent
	];
});
_c2 = LangGraphRunConfigProvider;
export function useLangGraphResumeRunConfig(fallback) {
	_s2();
	const threadId = useAuiState((state) => state.threads.mainThreadId);
	const runConfigs = useContext(LangGraphRunConfigsContext);
	return (threadId && runConfigs?.get(threadId)) ?? fallback;
}
_s2(useLangGraphResumeRunConfig, "SO2IwqEDNxVbWu95R9mFIPrMOp0=", false, function() {
	return [useAuiState];
});
var _c, _c2;
$RefreshReg$(_c, "LangGraphRunConfigsContext");
$RefreshReg$(_c2, "LangGraphRunConfigProvider");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/interrupts/LangGraphRunConfigProvider.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/interrupts/LangGraphRunConfigProvider.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/interrupts/LangGraphRunConfigProvider.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/interrupts/LangGraphRunConfigProvider.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FDRSxlQUNBLFlBQ0EsZ0JBRUs7QUFDUCxTQUFTLGFBQWEsbUJBQW1CO0FBQ3pDLFNBQ0Usa0NBQ0EsdUNBQ0s7Ozs7QUFFUCxNQUFNLDZCQUE2QixjQUVqQyxTQUFTOztBQUVYLFNBQVMsd0JBQXdCLFdBQWtEO0NBQ2pGLE1BQU0sRUFBRSxnQkFBZ0IsbUJBQW1CLEdBQUcsWUFDNUMsaUNBQWlDLFNBQVM7Q0FDNUMsTUFBTSxlQUFlLGdDQUFnQztDQUNyRCxNQUFNLFNBQVMsT0FBTyxPQUFPO0VBQzNCLEdBQUc7RUFDSCxHQUFJLGVBQWUsRUFBRSxnQkFBZ0IsYUFBYSxJQUFJLENBQUM7Q0FDekQsQ0FBQztDQUVELE9BQU8sT0FBTyxPQUFPLEVBQUUsT0FBTyxDQUFDO0FBQ2pDO0FBRUEsT0FBTyxTQUFTLDJCQUEyQixFQUFFLFlBQStCOztDQUMxRSxNQUFNLFdBQVcsYUFBYSxVQUFVLE1BQU0sUUFBUSxZQUFZO0NBQ2xFLE1BQU0sWUFBWSxhQUFhLFVBQVUsTUFBTSxTQUFTLFNBQVM7Q0FDakUsTUFBTSxDQUFDLFlBQVksaUJBQWlCLGVBQzVCLElBQUksSUFBSSxDQUNoQjtDQUVBLFlBQVkseUJBQXlCO0VBQ25DLElBQUksQ0FBQyxVQUFVO0VBRWYsZUFBZSxZQUFZO0dBQ3pCLE1BQU0sT0FBTyxJQUFJLElBQUksT0FBTztHQUM1QixLQUFLLElBQUksVUFBVSx3QkFBd0IsU0FBUyxDQUFDO0dBQ3JELE9BQU87RUFDVCxDQUFDO0NBQ0gsQ0FBQztDQUVELE9BQ0Usd0JBQUMsMkJBQTJCLFVBQTVCO0VBQXFDLE9BQU87RUFDekM7Q0FDa0M7Ozs7O0FBRXpDOzs7Ozs7Ozs7QUFFQSxPQUFPLFNBQVMsNEJBQTRCLFVBQTRCOztDQUN0RSxNQUFNLFdBQVcsYUFBYSxVQUFVLE1BQU0sUUFBUSxZQUFZO0NBQ2xFLE1BQU0sYUFBYSxXQUFXLDBCQUEwQjtDQUV4RCxRQUFRLFlBQVksWUFBWSxJQUFJLFFBQVEsTUFBTTtBQUNwRCIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJMYW5nR3JhcGhSdW5Db25maWdQcm92aWRlci50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHtcbiAgY3JlYXRlQ29udGV4dCxcbiAgdXNlQ29udGV4dCxcbiAgdXNlU3RhdGUsXG4gIHR5cGUgUHJvcHNXaXRoQ2hpbGRyZW4sXG59IGZyb20gXCJyZWFjdFwiO1xuaW1wb3J0IHsgdXNlQXVpRXZlbnQsIHVzZUF1aVN0YXRlIH0gZnJvbSBcIkBhc3Npc3RhbnQtdWkvcmVhY3RcIjtcbmltcG9ydCB7XG4gIGFnZW50UnVudGltZUNvbnRleHRGcm9tUnVuQ29uZmlnLFxuICB1c2VyVGltZVpvbmVGcm9tT3BlcmF0aW5nU3lzdGVtLFxufSBmcm9tIFwiQC9hc3Npc3RhbnQvbW9kZWxDYXRhbG9nXCI7XG5cbmNvbnN0IExhbmdHcmFwaFJ1bkNvbmZpZ3NDb250ZXh0ID0gY3JlYXRlQ29udGV4dDxcbiAgUmVhZG9ubHlNYXA8c3RyaW5nLCB1bmtub3duPiB8IHVuZGVmaW5lZFxuPih1bmRlZmluZWQpO1xuXG5mdW5jdGlvbiBjcmVhdGVSdW5Db25maWdTbmFwc2hvdChydW5Db25maWc6IHVua25vd24pOiBSZWFkb25seTx7IGN1c3RvbTogb2JqZWN0IH0+IHtcbiAgY29uc3QgeyB1c2VyX3RpbWVfem9uZTogX3ByZXZpb3VzVGltZVpvbmUsIC4uLmNvbnRleHQgfSA9XG4gICAgYWdlbnRSdW50aW1lQ29udGV4dEZyb21SdW5Db25maWcocnVuQ29uZmlnKTtcbiAgY29uc3QgdXNlclRpbWVab25lID0gdXNlclRpbWVab25lRnJvbU9wZXJhdGluZ1N5c3RlbSgpO1xuICBjb25zdCBjdXN0b20gPSBPYmplY3QuZnJlZXplKHtcbiAgICAuLi5jb250ZXh0LFxuICAgIC4uLih1c2VyVGltZVpvbmUgPyB7IHVzZXJfdGltZV96b25lOiB1c2VyVGltZVpvbmUgfSA6IHt9KSxcbiAgfSk7XG5cbiAgcmV0dXJuIE9iamVjdC5mcmVlemUoeyBjdXN0b20gfSk7XG59XG5cbmV4cG9ydCBmdW5jdGlvbiBMYW5nR3JhcGhSdW5Db25maWdQcm92aWRlcih7IGNoaWxkcmVuIH06IFByb3BzV2l0aENoaWxkcmVuKSB7XG4gIGNvbnN0IHRocmVhZElkID0gdXNlQXVpU3RhdGUoKHN0YXRlKSA9PiBzdGF0ZS50aHJlYWRzLm1haW5UaHJlYWRJZCk7XG4gIGNvbnN0IHJ1bkNvbmZpZyA9IHVzZUF1aVN0YXRlKChzdGF0ZSkgPT4gc3RhdGUuY29tcG9zZXIucnVuQ29uZmlnKTtcbiAgY29uc3QgW3J1bkNvbmZpZ3MsIHNldFJ1bkNvbmZpZ3NdID0gdXNlU3RhdGU8UmVhZG9ubHlNYXA8c3RyaW5nLCB1bmtub3duPj4oXG4gICAgKCkgPT4gbmV3IE1hcCgpLFxuICApO1xuXG4gIHVzZUF1aUV2ZW50KFwidGhyZWFkLnJ1blN0YXJ0XCIsICgpID0+IHtcbiAgICBpZiAoIXRocmVhZElkKSByZXR1cm47XG5cbiAgICBzZXRSdW5Db25maWdzKChjdXJyZW50KSA9PiB7XG4gICAgICBjb25zdCBuZXh0ID0gbmV3IE1hcChjdXJyZW50KTtcbiAgICAgIG5leHQuc2V0KHRocmVhZElkLCBjcmVhdGVSdW5Db25maWdTbmFwc2hvdChydW5Db25maWcpKTtcbiAgICAgIHJldHVybiBuZXh0O1xuICAgIH0pO1xuICB9KTtcblxuICByZXR1cm4gKFxuICAgIDxMYW5nR3JhcGhSdW5Db25maWdzQ29udGV4dC5Qcm92aWRlciB2YWx1ZT17cnVuQ29uZmlnc30+XG4gICAgICB7Y2hpbGRyZW59XG4gICAgPC9MYW5nR3JhcGhSdW5Db25maWdzQ29udGV4dC5Qcm92aWRlcj5cbiAgKTtcbn1cblxuZXhwb3J0IGZ1bmN0aW9uIHVzZUxhbmdHcmFwaFJlc3VtZVJ1bkNvbmZpZyhmYWxsYmFjazogdW5rbm93bik6IHVua25vd24ge1xuICBjb25zdCB0aHJlYWRJZCA9IHVzZUF1aVN0YXRlKChzdGF0ZSkgPT4gc3RhdGUudGhyZWFkcy5tYWluVGhyZWFkSWQpO1xuICBjb25zdCBydW5Db25maWdzID0gdXNlQ29udGV4dChMYW5nR3JhcGhSdW5Db25maWdzQ29udGV4dCk7XG5cbiAgcmV0dXJuICh0aHJlYWRJZCAmJiBydW5Db25maWdzPy5nZXQodGhyZWFkSWQpKSA/PyBmYWxsYmFjaztcbn1cbiJdfQ==