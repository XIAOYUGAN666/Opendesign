import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/theme/ThemeProvider.tsx");const createContext = __vite__cjsImport0_react["createContext"]; const useCallback = __vite__cjsImport0_react["useCallback"]; const useContext = __vite__cjsImport0_react["useContext"]; const useEffect = __vite__cjsImport0_react["useEffect"]; const useLayoutEffect = __vite__cjsImport0_react["useLayoutEffect"]; const useMemo = __vite__cjsImport0_react["useMemo"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport2_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { THEME_MEDIA_QUERY, applyResolvedTheme, readStoredTheme, resolveTheme, writeStoredTheme } from "/src/theme/theme.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/theme/ThemeProvider.tsx";
import __vite__cjsImport2_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$();
const ThemeContext = createContext(null);
_c = ThemeContext;
export function ThemeProvider({ children }) {
	_s();
	const [mediaQuery] = useState(() => {
		if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
			return null;
		}
		return window.matchMedia(THEME_MEDIA_QUERY);
	});
	const [mode, setModeState] = useState(() => readStoredTheme());
	const [systemPrefersDark, setSystemPrefersDark] = useState(() => mediaQuery?.matches ?? false);
	const resolvedTheme = resolveTheme(mode, systemPrefersDark);
	useEffect(() => {
		if (!mediaQuery) return;
		const onChange = (event) => {
			setSystemPrefersDark(event.matches);
		};
		mediaQuery.addEventListener("change", onChange);
		return () => mediaQuery.removeEventListener("change", onChange);
	}, [mediaQuery]);
	useLayoutEffect(() => {
		applyResolvedTheme(resolvedTheme);
	}, [resolvedTheme]);
	const setMode = useCallback((nextMode) => {
		setModeState(nextMode);
		writeStoredTheme(nextMode);
	}, []);
	const value = useMemo(() => ({
		mode,
		resolvedTheme,
		setMode
	}), [
		mode,
		resolvedTheme,
		setMode
	]);
	return /* @__PURE__ */ _jsxDEV(ThemeContext.Provider, {
		value,
		children
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 65,
		columnNumber: 10
	}, this);
}
_s(ThemeProvider, "DI145eV/zN3L9sg5zKpbWzrClVI=");
_c2 = ThemeProvider;
export function useTheme() {
	_s2();
	const context = useContext(ThemeContext);
	if (!context) {
		throw new Error("useTheme must be used inside ThemeProvider");
	}
	return context;
}
_s2(useTheme, "b9L3QQ+jgeyIrH0NfHrJ8nn7VMU=");
var _c, _c2;
$RefreshReg$(_c, "ThemeContext");
$RefreshReg$(_c2, "ThemeProvider");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/theme/ThemeProvider.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/theme/ThemeProvider.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/theme/ThemeProvider.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/theme/ThemeProvider.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FDRSxlQUNBLGFBQ0EsWUFDQSxXQUNBLGlCQUNBLFNBQ0EsZ0JBRUs7QUFDUCxTQUNFLG1CQUNBLG9CQUNBLGlCQUNBLGNBQ0Esd0JBR0s7Ozs7QUFRUCxNQUFNLGVBQWUsY0FBd0MsSUFBSTs7QUFFakUsT0FBTyxTQUFTLGNBQWMsRUFBRSxZQUErQjs7Q0FDN0QsTUFBTSxDQUFDLGNBQWMsZUFBZTtFQUNsQyxJQUFJLE9BQU8sV0FBVyxlQUFlLE9BQU8sT0FBTyxlQUFlLFlBQVk7R0FDNUUsT0FBTztFQUNUO0VBQ0EsT0FBTyxPQUFPLFdBQVcsaUJBQWlCO0NBQzVDLENBQUM7Q0FDRCxNQUFNLENBQUMsTUFBTSxnQkFBZ0IsZUFBMEIsZ0JBQWdCLENBQUM7Q0FDeEUsTUFBTSxDQUFDLG1CQUFtQix3QkFBd0IsZUFDMUMsWUFBWSxXQUFXLEtBQy9CO0NBQ0EsTUFBTSxnQkFBZ0IsYUFBYSxNQUFNLGlCQUFpQjtDQUUxRCxnQkFBZ0I7RUFDZCxJQUFJLENBQUMsWUFBWTtFQUNqQixNQUFNLFlBQVksVUFBK0I7R0FDL0MscUJBQXFCLE1BQU0sT0FBTztFQUNwQztFQUNBLFdBQVcsaUJBQWlCLFVBQVUsUUFBUTtFQUM5QyxhQUFhLFdBQVcsb0JBQW9CLFVBQVUsUUFBUTtDQUNoRSxHQUFHLENBQUMsVUFBVSxDQUFDO0NBRWYsc0JBQXNCO0VBQ3BCLG1CQUFtQixhQUFhO0NBQ2xDLEdBQUcsQ0FBQyxhQUFhLENBQUM7Q0FFbEIsTUFBTSxVQUFVLGFBQWEsYUFBd0I7RUFDbkQsYUFBYSxRQUFRO0VBQ3JCLGlCQUFpQixRQUFRO0NBQzNCLEdBQUcsQ0FBQyxDQUFDO0NBRUwsTUFBTSxRQUFRLGVBQ0w7RUFBRTtFQUFNO0VBQWU7Q0FBUSxJQUN0QztFQUFDO0VBQU07RUFBZTtDQUFPLENBQy9CO0NBRUEsT0FBTyx3QkFBQyxhQUFhLFVBQWQ7RUFBOEI7RUFBUTtDQUFnQzs7Ozs7QUFDL0U7OztBQUVBLE9BQU8sU0FBUyxXQUFXOztDQUN6QixNQUFNLFVBQVUsV0FBVyxZQUFZO0NBQ3ZDLElBQUksQ0FBQyxTQUFTO0VBQ1osTUFBTSxJQUFJLE1BQU0sNENBQTRDO0NBQzlEO0NBQ0EsT0FBTztBQUNUIiwibmFtZXMiOltdLCJzb3VyY2VzIjpbIlRoZW1lUHJvdmlkZXIudHN4Il0sInZlcnNpb24iOjMsInNvdXJjZXNDb250ZW50IjpbImltcG9ydCB7XG4gIGNyZWF0ZUNvbnRleHQsXG4gIHVzZUNhbGxiYWNrLFxuICB1c2VDb250ZXh0LFxuICB1c2VFZmZlY3QsXG4gIHVzZUxheW91dEVmZmVjdCxcbiAgdXNlTWVtbyxcbiAgdXNlU3RhdGUsXG4gIHR5cGUgUHJvcHNXaXRoQ2hpbGRyZW4sXG59IGZyb20gXCJyZWFjdFwiO1xuaW1wb3J0IHtcbiAgVEhFTUVfTUVESUFfUVVFUlksXG4gIGFwcGx5UmVzb2x2ZWRUaGVtZSxcbiAgcmVhZFN0b3JlZFRoZW1lLFxuICByZXNvbHZlVGhlbWUsXG4gIHdyaXRlU3RvcmVkVGhlbWUsXG4gIHR5cGUgUmVzb2x2ZWRUaGVtZSxcbiAgdHlwZSBUaGVtZU1vZGUsXG59IGZyb20gXCIuL3RoZW1lXCI7XG5cbnR5cGUgVGhlbWVDb250ZXh0VmFsdWUgPSB7XG4gIG1vZGU6IFRoZW1lTW9kZTtcbiAgcmVzb2x2ZWRUaGVtZTogUmVzb2x2ZWRUaGVtZTtcbiAgc2V0TW9kZTogKG1vZGU6IFRoZW1lTW9kZSkgPT4gdm9pZDtcbn07XG5cbmNvbnN0IFRoZW1lQ29udGV4dCA9IGNyZWF0ZUNvbnRleHQ8VGhlbWVDb250ZXh0VmFsdWUgfCBudWxsPihudWxsKTtcblxuZXhwb3J0IGZ1bmN0aW9uIFRoZW1lUHJvdmlkZXIoeyBjaGlsZHJlbiB9OiBQcm9wc1dpdGhDaGlsZHJlbikge1xuICBjb25zdCBbbWVkaWFRdWVyeV0gPSB1c2VTdGF0ZSgoKSA9PiB7XG4gICAgaWYgKHR5cGVvZiB3aW5kb3cgPT09IFwidW5kZWZpbmVkXCIgfHwgdHlwZW9mIHdpbmRvdy5tYXRjaE1lZGlhICE9PSBcImZ1bmN0aW9uXCIpIHtcbiAgICAgIHJldHVybiBudWxsO1xuICAgIH1cbiAgICByZXR1cm4gd2luZG93Lm1hdGNoTWVkaWEoVEhFTUVfTUVESUFfUVVFUlkpO1xuICB9KTtcbiAgY29uc3QgW21vZGUsIHNldE1vZGVTdGF0ZV0gPSB1c2VTdGF0ZTxUaGVtZU1vZGU+KCgpID0+IHJlYWRTdG9yZWRUaGVtZSgpKTtcbiAgY29uc3QgW3N5c3RlbVByZWZlcnNEYXJrLCBzZXRTeXN0ZW1QcmVmZXJzRGFya10gPSB1c2VTdGF0ZShcbiAgICAoKSA9PiBtZWRpYVF1ZXJ5Py5tYXRjaGVzID8/IGZhbHNlLFxuICApO1xuICBjb25zdCByZXNvbHZlZFRoZW1lID0gcmVzb2x2ZVRoZW1lKG1vZGUsIHN5c3RlbVByZWZlcnNEYXJrKTtcblxuICB1c2VFZmZlY3QoKCkgPT4ge1xuICAgIGlmICghbWVkaWFRdWVyeSkgcmV0dXJuO1xuICAgIGNvbnN0IG9uQ2hhbmdlID0gKGV2ZW50OiBNZWRpYVF1ZXJ5TGlzdEV2ZW50KSA9PiB7XG4gICAgICBzZXRTeXN0ZW1QcmVmZXJzRGFyayhldmVudC5tYXRjaGVzKTtcbiAgICB9O1xuICAgIG1lZGlhUXVlcnkuYWRkRXZlbnRMaXN0ZW5lcihcImNoYW5nZVwiLCBvbkNoYW5nZSk7XG4gICAgcmV0dXJuICgpID0+IG1lZGlhUXVlcnkucmVtb3ZlRXZlbnRMaXN0ZW5lcihcImNoYW5nZVwiLCBvbkNoYW5nZSk7XG4gIH0sIFttZWRpYVF1ZXJ5XSk7XG5cbiAgdXNlTGF5b3V0RWZmZWN0KCgpID0+IHtcbiAgICBhcHBseVJlc29sdmVkVGhlbWUocmVzb2x2ZWRUaGVtZSk7XG4gIH0sIFtyZXNvbHZlZFRoZW1lXSk7XG5cbiAgY29uc3Qgc2V0TW9kZSA9IHVzZUNhbGxiYWNrKChuZXh0TW9kZTogVGhlbWVNb2RlKSA9PiB7XG4gICAgc2V0TW9kZVN0YXRlKG5leHRNb2RlKTtcbiAgICB3cml0ZVN0b3JlZFRoZW1lKG5leHRNb2RlKTtcbiAgfSwgW10pO1xuXG4gIGNvbnN0IHZhbHVlID0gdXNlTWVtbyhcbiAgICAoKSA9PiAoeyBtb2RlLCByZXNvbHZlZFRoZW1lLCBzZXRNb2RlIH0pLFxuICAgIFttb2RlLCByZXNvbHZlZFRoZW1lLCBzZXRNb2RlXSxcbiAgKTtcblxuICByZXR1cm4gPFRoZW1lQ29udGV4dC5Qcm92aWRlciB2YWx1ZT17dmFsdWV9PntjaGlsZHJlbn08L1RoZW1lQ29udGV4dC5Qcm92aWRlcj47XG59XG5cbmV4cG9ydCBmdW5jdGlvbiB1c2VUaGVtZSgpIHtcbiAgY29uc3QgY29udGV4dCA9IHVzZUNvbnRleHQoVGhlbWVDb250ZXh0KTtcbiAgaWYgKCFjb250ZXh0KSB7XG4gICAgdGhyb3cgbmV3IEVycm9yKFwidXNlVGhlbWUgbXVzdCBiZSB1c2VkIGluc2lkZSBUaGVtZVByb3ZpZGVyXCIpO1xuICB9XG4gIHJldHVybiBjb250ZXh0O1xufVxuIl19