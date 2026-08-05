import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/assistant-ui/streamdown-text.tsx");const _jsxDEV = __vite__cjsImport7_react_jsxDevRuntime["jsxDEV"];import { StreamdownTextPrimitive } from "/node_modules/.vite/deps/@assistant-ui_react-streamdown.js?v=1222dbd8";
import { cjk } from "/node_modules/.vite/deps/@streamdown_cjk.js?v=2b321e5c";
import { code } from "/node_modules/.vite/deps/@streamdown_code.js?v=0f2c2cd6";
import { math } from "/node_modules/.vite/deps/@streamdown_math.js?v=b2c02b30";
import { mermaid } from "/node_modules/.vite/deps/@streamdown_mermaid.js?v=5e15eb1a";
import "/node_modules/katex/dist/katex.min.css";
import "/node_modules/streamdown/styles.css";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/streamdown-text.tsx";
import __vite__cjsImport7_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
export function StreamdownText() {
	return /* @__PURE__ */ _jsxDEV(StreamdownTextPrimitive, {
		caret: "block",
		plugins: {
			code,
			math,
			mermaid,
			cjk
		},
		shikiTheme: ["github-light", "github-dark"],
		linkSafety: { enabled: true },
		security: {
			allowedProtocols: [
				"https",
				"http",
				"mailto"
			],
			allowDataImages: false
		}
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 11,
		columnNumber: 5
	}, this);
}
_c = StreamdownText;
var _c;
$RefreshReg$(_c, "StreamdownText");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/assistant-ui/streamdown-text.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/streamdown-text.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/streamdown-text.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/streamdown-text.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUywrQkFBK0I7QUFDeEMsU0FBUyxXQUFXO0FBQ3BCLFNBQVMsWUFBWTtBQUNyQixTQUFTLFlBQVk7QUFDckIsU0FBUyxlQUFlO0FBQ3hCLE9BQU87QUFDUCxPQUFPOzs7QUFFUCxPQUFPLFNBQVMsaUJBQWlCO0NBQy9CLE9BQ0Usd0JBQUMseUJBQUQ7RUFDRSxPQUFNO0VBQ04sU0FBUztHQUFFO0dBQU07R0FBTTtHQUFTO0VBQUk7RUFDcEMsWUFBWSxDQUFDLGdCQUFnQixhQUFhO0VBQzFDLFlBQVksRUFBRSxTQUFTLEtBQUs7RUFDNUIsVUFBVTtHQUNSLGtCQUFrQjtJQUFDO0lBQVM7SUFBUTtHQUFRO0dBQzVDLGlCQUFpQjtFQUNuQjtDQUNEOzs7OztBQUVMIiwibmFtZXMiOltdLCJzb3VyY2VzIjpbInN0cmVhbWRvd24tdGV4dC50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHsgU3RyZWFtZG93blRleHRQcmltaXRpdmUgfSBmcm9tIFwiQGFzc2lzdGFudC11aS9yZWFjdC1zdHJlYW1kb3duXCI7XG5pbXBvcnQgeyBjamsgfSBmcm9tIFwiQHN0cmVhbWRvd24vY2prXCI7XG5pbXBvcnQgeyBjb2RlIH0gZnJvbSBcIkBzdHJlYW1kb3duL2NvZGVcIjtcbmltcG9ydCB7IG1hdGggfSBmcm9tIFwiQHN0cmVhbWRvd24vbWF0aFwiO1xuaW1wb3J0IHsgbWVybWFpZCB9IGZyb20gXCJAc3RyZWFtZG93bi9tZXJtYWlkXCI7XG5pbXBvcnQgXCJrYXRleC9kaXN0L2thdGV4Lm1pbi5jc3NcIjtcbmltcG9ydCBcInN0cmVhbWRvd24vc3R5bGVzLmNzc1wiO1xuXG5leHBvcnQgZnVuY3Rpb24gU3RyZWFtZG93blRleHQoKSB7XG4gIHJldHVybiAoXG4gICAgPFN0cmVhbWRvd25UZXh0UHJpbWl0aXZlXG4gICAgICBjYXJldD1cImJsb2NrXCJcbiAgICAgIHBsdWdpbnM9e3sgY29kZSwgbWF0aCwgbWVybWFpZCwgY2prIH19XG4gICAgICBzaGlraVRoZW1lPXtbXCJnaXRodWItbGlnaHRcIiwgXCJnaXRodWItZGFya1wiXX1cbiAgICAgIGxpbmtTYWZldHk9e3sgZW5hYmxlZDogdHJ1ZSB9fVxuICAgICAgc2VjdXJpdHk9e3tcbiAgICAgICAgYWxsb3dlZFByb3RvY29sczogW1wiaHR0cHNcIiwgXCJodHRwXCIsIFwibWFpbHRvXCJdLFxuICAgICAgICBhbGxvd0RhdGFJbWFnZXM6IGZhbHNlLFxuICAgICAgfX1cbiAgICAvPlxuICApO1xufVxuIl19