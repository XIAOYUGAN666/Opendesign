import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/App.tsx");const _jsxDEV = __vite__cjsImport8_react_jsxDevRuntime["jsxDEV"];import { AssistantShell } from "/src/assistant/AssistantShell.tsx?t=1785498657891";
import { AgentServerAutostart } from "/src/assistant/AgentServerAutostart.tsx";
import { RuntimeProvider } from "/src/assistant/RuntimeProvider.tsx?t=1785498533969";
import { ComposerToolBar } from "/src/tools/ComposerToolBar.tsx";
import { McpServerManagerProvider } from "/src/mcp/McpServerManagerProvider.tsx";
import { AppNavigationProvider } from "/src/navigation/AppNavigation.tsx";
import { FontProvider } from "/src/fonts/FontProvider.tsx";
import { ThemeProvider } from "/src/theme/ThemeProvider.tsx";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/App.tsx";
import __vite__cjsImport8_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
export function App() {
	return /* @__PURE__ */ _jsxDEV(ThemeProvider, { children: /* @__PURE__ */ _jsxDEV(FontProvider, { children: /* @__PURE__ */ _jsxDEV(AppNavigationProvider, { children: /* @__PURE__ */ _jsxDEV(RuntimeProvider, { children: [/* @__PURE__ */ _jsxDEV(AgentServerAutostart, {}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 18,
		columnNumber: 13
	}, this), /* @__PURE__ */ _jsxDEV(McpServerManagerProvider, { children: /* @__PURE__ */ _jsxDEV(DesktopApp, {}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 20,
		columnNumber: 15
	}, this) }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 19,
		columnNumber: 13
	}, this)] }, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 17,
		columnNumber: 11
	}, this) }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 16,
		columnNumber: 9
	}, this) }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 15,
		columnNumber: 7
	}, this) }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 14,
		columnNumber: 5
	}, this);
}
_c = App;
function DesktopApp() {
	return /* @__PURE__ */ _jsxDEV(AssistantShell, { composerToolbar: /* @__PURE__ */ _jsxDEV(ComposerToolBar, {}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 30,
		columnNumber: 43
	}, this) }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 30,
		columnNumber: 10
	}, this);
}
_c2 = DesktopApp;
var _c, _c2;
$RefreshReg$(_c, "App");
$RefreshReg$(_c2, "DesktopApp");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/App.tsx?t=1785498657891";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/App.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/App.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/App.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxzQkFBc0I7QUFDL0IsU0FBUyw0QkFBNEI7QUFDckMsU0FBUyx1QkFBdUI7QUFDaEMsU0FBUyx1QkFBdUI7QUFDaEMsU0FBUyxnQ0FBZ0M7QUFDekMsU0FDRSw2QkFDSztBQUNQLFNBQVMsb0JBQW9CO0FBQzdCLFNBQVMscUJBQXFCOzs7QUFFOUIsT0FBTyxTQUFTLE1BQU07Q0FDcEIsT0FDRSx3QkFBQyxlQUFELFlBQ0Usd0JBQUMsY0FBRCxZQUNFLHdCQUFDLHVCQUFELFlBQ0Usd0JBQUMsaUJBQUQsYUFDRSx3QkFBQyxzQkFBRCxDQUF1Qjs7OztXQUN2Qix3QkFBQywwQkFBRCxZQUNFLHdCQUFDLFlBQUQsQ0FBYTs7OztVQUNXOzs7O1NBQ1g7Ozs7VUFDSTs7OztVQUNYOzs7O1VBQ0Q7Ozs7O0FBRW5COztBQUVBLFNBQVMsYUFBYTtDQUNwQixPQUFPLHdCQUFDLGdCQUFELEVBQWdCLGlCQUFpQix3QkFBQyxpQkFBRCxDQUFrQjs7OztVQUFJOzs7OztBQUNoRSIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJBcHAudHN4Il0sInZlcnNpb24iOjMsInNvdXJjZXNDb250ZW50IjpbImltcG9ydCB7IEFzc2lzdGFudFNoZWxsIH0gZnJvbSBcIi4vYXNzaXN0YW50L0Fzc2lzdGFudFNoZWxsXCI7XG5pbXBvcnQgeyBBZ2VudFNlcnZlckF1dG9zdGFydCB9IGZyb20gXCIuL2Fzc2lzdGFudC9BZ2VudFNlcnZlckF1dG9zdGFydFwiO1xuaW1wb3J0IHsgUnVudGltZVByb3ZpZGVyIH0gZnJvbSBcIi4vYXNzaXN0YW50L1J1bnRpbWVQcm92aWRlclwiO1xuaW1wb3J0IHsgQ29tcG9zZXJUb29sQmFyIH0gZnJvbSBcIi4vdG9vbHMvQ29tcG9zZXJUb29sQmFyXCI7XG5pbXBvcnQgeyBNY3BTZXJ2ZXJNYW5hZ2VyUHJvdmlkZXIgfSBmcm9tIFwiLi9tY3AvTWNwU2VydmVyTWFuYWdlclByb3ZpZGVyXCI7XG5pbXBvcnQge1xuICBBcHBOYXZpZ2F0aW9uUHJvdmlkZXIsXG59IGZyb20gXCIuL25hdmlnYXRpb24vQXBwTmF2aWdhdGlvblwiO1xuaW1wb3J0IHsgRm9udFByb3ZpZGVyIH0gZnJvbSBcIi4vZm9udHMvRm9udFByb3ZpZGVyXCI7XG5pbXBvcnQgeyBUaGVtZVByb3ZpZGVyIH0gZnJvbSBcIi4vdGhlbWUvVGhlbWVQcm92aWRlclwiO1xuXG5leHBvcnQgZnVuY3Rpb24gQXBwKCkge1xuICByZXR1cm4gKFxuICAgIDxUaGVtZVByb3ZpZGVyPlxuICAgICAgPEZvbnRQcm92aWRlcj5cbiAgICAgICAgPEFwcE5hdmlnYXRpb25Qcm92aWRlcj5cbiAgICAgICAgICA8UnVudGltZVByb3ZpZGVyPlxuICAgICAgICAgICAgPEFnZW50U2VydmVyQXV0b3N0YXJ0IC8+XG4gICAgICAgICAgICA8TWNwU2VydmVyTWFuYWdlclByb3ZpZGVyPlxuICAgICAgICAgICAgICA8RGVza3RvcEFwcCAvPlxuICAgICAgICAgICAgPC9NY3BTZXJ2ZXJNYW5hZ2VyUHJvdmlkZXI+XG4gICAgICAgICAgPC9SdW50aW1lUHJvdmlkZXI+XG4gICAgICAgIDwvQXBwTmF2aWdhdGlvblByb3ZpZGVyPlxuICAgICAgPC9Gb250UHJvdmlkZXI+XG4gICAgPC9UaGVtZVByb3ZpZGVyPlxuICApO1xufVxuXG5mdW5jdGlvbiBEZXNrdG9wQXBwKCkge1xuICByZXR1cm4gPEFzc2lzdGFudFNoZWxsIGNvbXBvc2VyVG9vbGJhcj17PENvbXBvc2VyVG9vbEJhciAvPn0gLz47XG59XG4iXX0=