import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/navigation/AppNavigation.tsx");const createContext = __vite__cjsImport0_react["createContext"]; const useCallback = __vite__cjsImport0_react["useCallback"]; const useContext = __vite__cjsImport0_react["useContext"]; const useMemo = __vite__cjsImport0_react["useMemo"]; const useReducer = __vite__cjsImport0_react["useReducer"];const _jsxDEV = __vite__cjsImport1_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/navigation/AppNavigation.tsx";
import __vite__cjsImport1_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$();
const initialState = {
	location: { surface: "chat" },
	past: [],
	future: [],
	sidebarOpen: true
};
const AppNavigationContext = createContext(null);
_c = AppNavigationContext;
export function AppNavigationProvider({ children }) {
	_s();
	const [state, dispatch] = useReducer(navigationReducer, initialState);
	const openChat = useCallback(() => {
		dispatch({
			type: "navigate",
			location: { surface: "chat" }
		});
	}, []);
	const openPlugin = useCallback((pluginId) => {
		dispatch({
			type: "navigate",
			location: pluginId ? {
				surface: "plugins",
				pluginId
			} : { surface: "plugins" }
		});
	}, []);
	const value = useMemo(() => ({
		location: state.location,
		sidebarOpen: state.sidebarOpen,
		canGoBack: state.past.length > 0,
		canGoForward: state.future.length > 0,
		openChat,
		openPlugin,
		goBack: () => dispatch({ type: "back" }),
		goForward: () => dispatch({ type: "forward" }),
		toggleSidebar: () => dispatch({ type: "toggleSidebar" })
	}), [
		openChat,
		openPlugin,
		state
	]);
	return /* @__PURE__ */ _jsxDEV(AppNavigationContext.Provider, {
		value,
		children
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 84,
		columnNumber: 5
	}, this);
}
_s(AppNavigationProvider, "/wlBB9VCgrFfLrgU4XeEx0T6TB4=");
_c2 = AppNavigationProvider;
export function useAppNavigation() {
	_s2();
	const context = useContext(AppNavigationContext);
	if (!context) {
		throw new Error("useAppNavigation must be used inside AppNavigationProvider");
	}
	return context;
}
_s2(useAppNavigation, "b9L3QQ+jgeyIrH0NfHrJ8nn7VMU=");
function navigationReducer(state, action) {
	switch (action.type) {
		case "navigate":
			if (sameLocation(state.location, action.location)) return state;
			return {
				...state,
				location: action.location,
				past: [...state.past, state.location],
				future: []
			};
		case "back": {
			const previous = state.past.at(-1);
			if (!previous) return state;
			return {
				...state,
				location: previous,
				past: state.past.slice(0, -1),
				future: [state.location, ...state.future]
			};
		}
		case "forward": {
			const next = state.future[0];
			if (!next) return state;
			return {
				...state,
				location: next,
				past: [...state.past, state.location],
				future: state.future.slice(1)
			};
		}
		case "toggleSidebar": return {
			...state,
			sidebarOpen: !state.sidebarOpen
		};
		default: return state;
	}
}
function sameLocation(left, right) {
	if (left.surface !== right.surface) return false;
	if (left.surface === "chat" && right.surface === "chat") return true;
	if (left.surface === "plugins" && right.surface === "plugins") {
		return left.pluginId === right.pluginId;
	}
	return false;
}
var _c, _c2;
$RefreshReg$(_c, "AppNavigationContext");
$RefreshReg$(_c2, "AppNavigationProvider");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/navigation/AppNavigation.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/navigation/AppNavigation.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/navigation/AppNavigation.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/navigation/AppNavigation.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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InNvdXJjZXMiOlsiQXBwTmF2aWdhdGlvbi50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHtcbiAgY3JlYXRlQ29udGV4dCxcbiAgdXNlQ2FsbGJhY2ssXG4gIHVzZUNvbnRleHQsXG4gIHVzZU1lbW8sXG4gIHVzZVJlZHVjZXIsXG4gIHR5cGUgUHJvcHNXaXRoQ2hpbGRyZW4sXG59IGZyb20gXCJyZWFjdFwiO1xuXG5leHBvcnQgdHlwZSBBcHBMb2NhdGlvbiA9XG4gIHwgeyBzdXJmYWNlOiBcImNoYXRcIiB9XG4gIHwgeyBzdXJmYWNlOiBcInBsdWdpbnNcIjsgcGx1Z2luSWQ/OiBzdHJpbmcgfTtcblxudHlwZSBOYXZpZ2F0aW9uU3RhdGUgPSB7XG4gIGxvY2F0aW9uOiBBcHBMb2NhdGlvbjtcbiAgcGFzdDogQXBwTG9jYXRpb25bXTtcbiAgZnV0dXJlOiBBcHBMb2NhdGlvbltdO1xuICBzaWRlYmFyT3BlbjogYm9vbGVhbjtcbn07XG5cbnR5cGUgTmF2aWdhdGlvbkFjdGlvbiA9XG4gIHwgeyB0eXBlOiBcIm5hdmlnYXRlXCI7IGxvY2F0aW9uOiBBcHBMb2NhdGlvbiB9XG4gIHwgeyB0eXBlOiBcImJhY2tcIiB9XG4gIHwgeyB0eXBlOiBcImZvcndhcmRcIiB9XG4gIHwgeyB0eXBlOiBcInRvZ2dsZVNpZGViYXJcIiB9O1xuXG50eXBlIEFwcE5hdmlnYXRpb25Db250ZXh0VmFsdWUgPSB7XG4gIGxvY2F0aW9uOiBBcHBMb2NhdGlvbjtcbiAgc2lkZWJhck9wZW46IGJvb2xlYW47XG4gIGNhbkdvQmFjazogYm9vbGVhbjtcbiAgY2FuR29Gb3J3YXJkOiBib29sZWFuO1xuICBvcGVuQ2hhdDogKCkgPT4gdm9pZDtcbiAgb3BlblBsdWdpbjogKHBsdWdpbklkPzogc3RyaW5nKSA9PiB2b2lkO1xuICBnb0JhY2s6ICgpID0+IHZvaWQ7XG4gIGdvRm9yd2FyZDogKCkgPT4gdm9pZDtcbiAgdG9nZ2xlU2lkZWJhcjogKCkgPT4gdm9pZDtcbn07XG5cbmNvbnN0IGluaXRpYWxTdGF0ZTogTmF2aWdhdGlvblN0YXRlID0ge1xuICBsb2NhdGlvbjogeyBzdXJmYWNlOiBcImNoYXRcIiB9LFxuICBwYXN0OiBbXSxcbiAgZnV0dXJlOiBbXSxcbiAgc2lkZWJhck9wZW46IHRydWUsXG59O1xuXG5jb25zdCBBcHBOYXZpZ2F0aW9uQ29udGV4dCA9XG4gIGNyZWF0ZUNvbnRleHQ8QXBwTmF2aWdhdGlvbkNvbnRleHRWYWx1ZSB8IG51bGw+KG51bGwpO1xuXG5leHBvcnQgZnVuY3Rpb24gQXBwTmF2aWdhdGlvblByb3ZpZGVyKHsgY2hpbGRyZW4gfTogUHJvcHNXaXRoQ2hpbGRyZW4pIHtcbiAgY29uc3QgW3N0YXRlLCBkaXNwYXRjaF0gPSB1c2VSZWR1Y2VyKG5hdmlnYXRpb25SZWR1Y2VyLCBpbml0aWFsU3RhdGUpO1xuXG4gIGNvbnN0IG9wZW5DaGF0ID0gdXNlQ2FsbGJhY2soKCkgPT4ge1xuICAgIGRpc3BhdGNoKHtcbiAgICAgIHR5cGU6IFwibmF2aWdhdGVcIixcbiAgICAgIGxvY2F0aW9uOiB7IHN1cmZhY2U6IFwiY2hhdFwiIH0sXG4gICAgfSk7XG4gIH0sIFtdKTtcblxuICBjb25zdCBvcGVuUGx1Z2luID0gdXNlQ2FsbGJhY2soKHBsdWdpbklkPzogc3RyaW5nKSA9PiB7XG4gICAgZGlzcGF0Y2goe1xuICAgICAgdHlwZTogXCJuYXZpZ2F0ZVwiLFxuICAgICAgbG9jYXRpb246IHBsdWdpbklkXG4gICAgICAgID8geyBzdXJmYWNlOiBcInBsdWdpbnNcIiwgcGx1Z2luSWQgfVxuICAgICAgICA6IHsgc3VyZmFjZTogXCJwbHVnaW5zXCIgfSxcbiAgICB9KTtcbiAgfSwgW10pO1xuXG4gIGNvbnN0IHZhbHVlID0gdXNlTWVtbzxBcHBOYXZpZ2F0aW9uQ29udGV4dFZhbHVlPihcbiAgICAoKSA9PiAoe1xuICAgICAgbG9jYXRpb246IHN0YXRlLmxvY2F0aW9uLFxuICAgICAgc2lkZWJhck9wZW46IHN0YXRlLnNpZGViYXJPcGVuLFxuICAgICAgY2FuR29CYWNrOiBzdGF0ZS5wYXN0Lmxlbmd0aCA+IDAsXG4gICAgICBjYW5Hb0ZvcndhcmQ6IHN0YXRlLmZ1dHVyZS5sZW5ndGggPiAwLFxuICAgICAgb3BlbkNoYXQsXG4gICAgICBvcGVuUGx1Z2luLFxuICAgICAgZ29CYWNrOiAoKSA9PiBkaXNwYXRjaCh7IHR5cGU6IFwiYmFja1wiIH0pLFxuICAgICAgZ29Gb3J3YXJkOiAoKSA9PiBkaXNwYXRjaCh7IHR5cGU6IFwiZm9yd2FyZFwiIH0pLFxuICAgICAgdG9nZ2xlU2lkZWJhcjogKCkgPT4gZGlzcGF0Y2goeyB0eXBlOiBcInRvZ2dsZVNpZGViYXJcIiB9KSxcbiAgICB9KSxcbiAgICBbb3BlbkNoYXQsIG9wZW5QbHVnaW4sIHN0YXRlXSxcbiAgKTtcblxuICByZXR1cm4gKFxuICAgIDxBcHBOYXZpZ2F0aW9uQ29udGV4dC5Qcm92aWRlciB2YWx1ZT17dmFsdWV9PlxuICAgICAge2NoaWxkcmVufVxuICAgIDwvQXBwTmF2aWdhdGlvbkNvbnRleHQuUHJvdmlkZXI+XG4gICk7XG59XG5cbmV4cG9ydCBmdW5jdGlvbiB1c2VBcHBOYXZpZ2F0aW9uKCkge1xuICBjb25zdCBjb250ZXh0ID0gdXNlQ29udGV4dChBcHBOYXZpZ2F0aW9uQ29udGV4dCk7XG4gIGlmICghY29udGV4dCkge1xuICAgIHRocm93IG5ldyBFcnJvcihcInVzZUFwcE5hdmlnYXRpb24gbXVzdCBiZSB1c2VkIGluc2lkZSBBcHBOYXZpZ2F0aW9uUHJvdmlkZXJcIik7XG4gIH1cbiAgcmV0dXJuIGNvbnRleHQ7XG59XG5cbmZ1bmN0aW9uIG5hdmlnYXRpb25SZWR1Y2VyKFxuICBzdGF0ZTogTmF2aWdhdGlvblN0YXRlLFxuICBhY3Rpb246IE5hdmlnYXRpb25BY3Rpb24sXG4pOiBOYXZpZ2F0aW9uU3RhdGUge1xuICBzd2l0Y2ggKGFjdGlvbi50eXBlKSB7XG4gICAgY2FzZSBcIm5hdmlnYXRlXCI6XG4gICAgICBpZiAoc2FtZUxvY2F0aW9uKHN0YXRlLmxvY2F0aW9uLCBhY3Rpb24ubG9jYXRpb24pKSByZXR1cm4gc3RhdGU7XG4gICAgICByZXR1cm4ge1xuICAgICAgICAuLi5zdGF0ZSxcbiAgICAgICAgbG9jYXRpb246IGFjdGlvbi5sb2NhdGlvbixcbiAgICAgICAgcGFzdDogWy4uLnN0YXRlLnBhc3QsIHN0YXRlLmxvY2F0aW9uXSxcbiAgICAgICAgZnV0dXJlOiBbXSxcbiAgICAgIH07XG4gICAgY2FzZSBcImJhY2tcIjoge1xuICAgICAgY29uc3QgcHJldmlvdXMgPSBzdGF0ZS5wYXN0LmF0KC0xKTtcbiAgICAgIGlmICghcHJldmlvdXMpIHJldHVybiBzdGF0ZTtcbiAgICAgIHJldHVybiB7XG4gICAgICAgIC4uLnN0YXRlLFxuICAgICAgICBsb2NhdGlvbjogcHJldmlvdXMsXG4gICAgICAgIHBhc3Q6IHN0YXRlLnBhc3Quc2xpY2UoMCwgLTEpLFxuICAgICAgICBmdXR1cmU6IFtzdGF0ZS5sb2NhdGlvbiwgLi4uc3RhdGUuZnV0dXJlXSxcbiAgICAgIH07XG4gICAgfVxuICAgIGNhc2UgXCJmb3J3YXJkXCI6IHtcbiAgICAgIGNvbnN0IG5leHQgPSBzdGF0ZS5mdXR1cmVbMF07XG4gICAgICBpZiAoIW5leHQpIHJldHVybiBzdGF0ZTtcbiAgICAgIHJldHVybiB7XG4gICAgICAgIC4uLnN0YXRlLFxuICAgICAgICBsb2NhdGlvbjogbmV4dCxcbiAgICAgICAgcGFzdDogWy4uLnN0YXRlLnBhc3QsIHN0YXRlLmxvY2F0aW9uXSxcbiAgICAgICAgZnV0dXJlOiBzdGF0ZS5mdXR1cmUuc2xpY2UoMSksXG4gICAgICB9O1xuICAgIH1cbiAgICBjYXNlIFwidG9nZ2xlU2lkZWJhclwiOlxuICAgICAgcmV0dXJuIHsgLi4uc3RhdGUsIHNpZGViYXJPcGVuOiAhc3RhdGUuc2lkZWJhck9wZW4gfTtcbiAgICBkZWZhdWx0OlxuICAgICAgcmV0dXJuIHN0YXRlO1xuICB9XG59XG5cbmZ1bmN0aW9uIHNhbWVMb2NhdGlvbihsZWZ0OiBBcHBMb2NhdGlvbiwgcmlnaHQ6IEFwcExvY2F0aW9uKSB7XG4gIGlmIChsZWZ0LnN1cmZhY2UgIT09IHJpZ2h0LnN1cmZhY2UpIHJldHVybiBmYWxzZTtcbiAgaWYgKGxlZnQuc3VyZmFjZSA9PT0gXCJjaGF0XCIgJiYgcmlnaHQuc3VyZmFjZSA9PT0gXCJjaGF0XCIpIHJldHVybiB0cnVlO1xuICBpZiAobGVmdC5zdXJmYWNlID09PSBcInBsdWdpbnNcIiAmJiByaWdodC5zdXJmYWNlID09PSBcInBsdWdpbnNcIikge1xuICAgIHJldHVybiBsZWZ0LnBsdWdpbklkID09PSByaWdodC5wbHVnaW5JZDtcbiAgfVxuICByZXR1cm4gZmFsc2U7XG59XG4iXX0=