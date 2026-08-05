import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/AgentServerAutostart.tsx");const useEffect = __vite__cjsImport0_react["useEffect"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { startAgentServer } from "/src/lib/commands.ts";
var _s = $RefreshSig$();
let agentServerAutostartRequested = false;
export function AgentServerAutostart() {
	_s();
	useEffect(() => {
		if (agentServerAutostartRequested) return;
		agentServerAutostartRequested = true;
		void startAgentServer().catch(() => undefined);
	}, []);
	return null;
}
_s(AgentServerAutostart, "OD7bBpZva5O2jO+Puf00hKivP7c=");
_c = AgentServerAutostart;
var _c;
$RefreshReg$(_c, "AgentServerAutostart");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/AgentServerAutostart.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/AgentServerAutostart.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/AgentServerAutostart.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/AgentServerAutostart.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxpQkFBaUI7QUFDMUIsU0FBUyx3QkFBd0I7O0FBRWpDLElBQUksZ0NBQWdDO0FBRXBDLE9BQU8sU0FBUyx1QkFBdUI7O0NBQ3JDLGdCQUFnQjtFQUNkLElBQUksK0JBQStCO0VBQ25DLGdDQUFnQztFQUNoQyxLQUFLLGlCQUFpQixFQUFFLFlBQVksU0FBUztDQUMvQyxHQUFHLENBQUMsQ0FBQztDQUVMLE9BQU87QUFDVCIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJBZ2VudFNlcnZlckF1dG9zdGFydC50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHsgdXNlRWZmZWN0IH0gZnJvbSBcInJlYWN0XCI7XG5pbXBvcnQgeyBzdGFydEFnZW50U2VydmVyIH0gZnJvbSBcIkAvbGliL2NvbW1hbmRzXCI7XG5cbmxldCBhZ2VudFNlcnZlckF1dG9zdGFydFJlcXVlc3RlZCA9IGZhbHNlO1xuXG5leHBvcnQgZnVuY3Rpb24gQWdlbnRTZXJ2ZXJBdXRvc3RhcnQoKSB7XG4gIHVzZUVmZmVjdCgoKSA9PiB7XG4gICAgaWYgKGFnZW50U2VydmVyQXV0b3N0YXJ0UmVxdWVzdGVkKSByZXR1cm47XG4gICAgYWdlbnRTZXJ2ZXJBdXRvc3RhcnRSZXF1ZXN0ZWQgPSB0cnVlO1xuICAgIHZvaWQgc3RhcnRBZ2VudFNlcnZlcigpLmNhdGNoKCgpID0+IHVuZGVmaW5lZCk7XG4gIH0sIFtdKTtcblxuICByZXR1cm4gbnVsbDtcbn1cbiJdfQ==