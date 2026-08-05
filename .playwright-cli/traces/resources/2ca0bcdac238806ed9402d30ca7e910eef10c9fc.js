import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/fonts/FontProvider.tsx");const createContext = __vite__cjsImport0_react["createContext"]; const useCallback = __vite__cjsImport0_react["useCallback"]; const useContext = __vite__cjsImport0_react["useContext"]; const useLayoutEffect = __vite__cjsImport0_react["useLayoutEffect"]; const useMemo = __vite__cjsImport0_react["useMemo"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport2_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { applyFontPreferences, readStoredFontPreferences, writeStoredCodeFont, writeStoredUiFont } from "/src/fonts/fontPreferences.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/fonts/FontProvider.tsx";
import __vite__cjsImport2_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$();
const FontContext = createContext(null);
_c = FontContext;
export function FontProvider({ children }) {
	_s();
	const [preferences, setPreferences] = useState(() => readStoredFontPreferences());
	useLayoutEffect(() => {
		applyFontPreferences(preferences);
	}, [preferences]);
	const setUiFont = useCallback((uiFont) => {
		setPreferences((current) => ({
			...current,
			uiFont
		}));
		writeStoredUiFont(uiFont);
	}, []);
	const setCodeFont = useCallback((codeFont) => {
		setPreferences((current) => ({
			...current,
			codeFont
		}));
		writeStoredCodeFont(codeFont);
	}, []);
	const value = useMemo(() => ({
		uiFont: preferences.uiFont,
		codeFont: preferences.codeFont,
		setUiFont,
		setCodeFont
	}), [
		preferences,
		setCodeFont,
		setUiFont
	]);
	return /* @__PURE__ */ _jsxDEV(FontContext.Provider, {
		value,
		children
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 57,
		columnNumber: 10
	}, this);
}
_s(FontProvider, "qfRtCJmrm5fkRuL5bJSHfqgK1Bc=");
_c2 = FontProvider;
export function useFonts() {
	_s2();
	const context = useContext(FontContext);
	if (!context) {
		throw new Error("useFonts must be used inside FontProvider");
	}
	return context;
}
_s2(useFonts, "b9L3QQ+jgeyIrH0NfHrJ8nn7VMU=");
var _c, _c2;
$RefreshReg$(_c, "FontContext");
$RefreshReg$(_c2, "FontProvider");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/fonts/FontProvider.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/fonts/FontProvider.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/fonts/FontProvider.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/fonts/FontProvider.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FDRSxlQUNBLGFBQ0EsWUFDQSxpQkFDQSxTQUNBLGdCQUVLO0FBQ1AsU0FDRSxzQkFDQSwyQkFDQSxxQkFDQSx5QkFHSzs7OztBQVNQLE1BQU0sY0FBYyxjQUF1QyxJQUFJOztBQUUvRCxPQUFPLFNBQVMsYUFBYSxFQUFFLFlBQStCOztDQUM1RCxNQUFNLENBQUMsYUFBYSxrQkFBa0IsZUFDcEMsMEJBQTBCLENBQzVCO0NBRUEsc0JBQXNCO0VBQ3BCLHFCQUFxQixXQUFXO0NBQ2xDLEdBQUcsQ0FBQyxXQUFXLENBQUM7Q0FFaEIsTUFBTSxZQUFZLGFBQWEsV0FBNkI7RUFDMUQsZ0JBQWdCLGFBQWE7R0FBRSxHQUFHO0dBQVM7RUFBTyxFQUFFO0VBQ3BELGtCQUFrQixNQUFNO0NBQzFCLEdBQUcsQ0FBQyxDQUFDO0NBRUwsTUFBTSxjQUFjLGFBQWEsYUFBaUM7RUFDaEUsZ0JBQWdCLGFBQWE7R0FBRSxHQUFHO0dBQVM7RUFBUyxFQUFFO0VBQ3RELG9CQUFvQixRQUFRO0NBQzlCLEdBQUcsQ0FBQyxDQUFDO0NBRUwsTUFBTSxRQUFRLGVBQ0w7RUFDTCxRQUFRLFlBQVk7RUFDcEIsVUFBVSxZQUFZO0VBQ3RCO0VBQ0E7Q0FDRixJQUNBO0VBQUM7RUFBYTtFQUFhO0NBQVMsQ0FDdEM7Q0FFQSxPQUFPLHdCQUFDLFlBQVksVUFBYjtFQUE2QjtFQUFRO0NBQStCOzs7OztBQUM3RTs7O0FBRUEsT0FBTyxTQUFTLFdBQVc7O0NBQ3pCLE1BQU0sVUFBVSxXQUFXLFdBQVc7Q0FDdEMsSUFBSSxDQUFDLFNBQVM7RUFDWixNQUFNLElBQUksTUFBTSwyQ0FBMkM7Q0FDN0Q7Q0FDQSxPQUFPO0FBQ1QiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiRm9udFByb3ZpZGVyLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQge1xuICBjcmVhdGVDb250ZXh0LFxuICB1c2VDYWxsYmFjayxcbiAgdXNlQ29udGV4dCxcbiAgdXNlTGF5b3V0RWZmZWN0LFxuICB1c2VNZW1vLFxuICB1c2VTdGF0ZSxcbiAgdHlwZSBQcm9wc1dpdGhDaGlsZHJlbixcbn0gZnJvbSBcInJlYWN0XCI7XG5pbXBvcnQge1xuICBhcHBseUZvbnRQcmVmZXJlbmNlcyxcbiAgcmVhZFN0b3JlZEZvbnRQcmVmZXJlbmNlcyxcbiAgd3JpdGVTdG9yZWRDb2RlRm9udCxcbiAgd3JpdGVTdG9yZWRVaUZvbnQsXG4gIHR5cGUgQ29kZUZvbnRQcmVmZXJlbmNlLFxuICB0eXBlIFVpRm9udFByZWZlcmVuY2UsXG59IGZyb20gXCIuL2ZvbnRQcmVmZXJlbmNlc1wiO1xuXG50eXBlIEZvbnRDb250ZXh0VmFsdWUgPSB7XG4gIHVpRm9udDogVWlGb250UHJlZmVyZW5jZTtcbiAgY29kZUZvbnQ6IENvZGVGb250UHJlZmVyZW5jZTtcbiAgc2V0VWlGb250OiAoZm9udDogVWlGb250UHJlZmVyZW5jZSkgPT4gdm9pZDtcbiAgc2V0Q29kZUZvbnQ6IChmb250OiBDb2RlRm9udFByZWZlcmVuY2UpID0+IHZvaWQ7XG59O1xuXG5jb25zdCBGb250Q29udGV4dCA9IGNyZWF0ZUNvbnRleHQ8Rm9udENvbnRleHRWYWx1ZSB8IG51bGw+KG51bGwpO1xuXG5leHBvcnQgZnVuY3Rpb24gRm9udFByb3ZpZGVyKHsgY2hpbGRyZW4gfTogUHJvcHNXaXRoQ2hpbGRyZW4pIHtcbiAgY29uc3QgW3ByZWZlcmVuY2VzLCBzZXRQcmVmZXJlbmNlc10gPSB1c2VTdGF0ZSgoKSA9PlxuICAgIHJlYWRTdG9yZWRGb250UHJlZmVyZW5jZXMoKSxcbiAgKTtcblxuICB1c2VMYXlvdXRFZmZlY3QoKCkgPT4ge1xuICAgIGFwcGx5Rm9udFByZWZlcmVuY2VzKHByZWZlcmVuY2VzKTtcbiAgfSwgW3ByZWZlcmVuY2VzXSk7XG5cbiAgY29uc3Qgc2V0VWlGb250ID0gdXNlQ2FsbGJhY2soKHVpRm9udDogVWlGb250UHJlZmVyZW5jZSkgPT4ge1xuICAgIHNldFByZWZlcmVuY2VzKChjdXJyZW50KSA9PiAoeyAuLi5jdXJyZW50LCB1aUZvbnQgfSkpO1xuICAgIHdyaXRlU3RvcmVkVWlGb250KHVpRm9udCk7XG4gIH0sIFtdKTtcblxuICBjb25zdCBzZXRDb2RlRm9udCA9IHVzZUNhbGxiYWNrKChjb2RlRm9udDogQ29kZUZvbnRQcmVmZXJlbmNlKSA9PiB7XG4gICAgc2V0UHJlZmVyZW5jZXMoKGN1cnJlbnQpID0+ICh7IC4uLmN1cnJlbnQsIGNvZGVGb250IH0pKTtcbiAgICB3cml0ZVN0b3JlZENvZGVGb250KGNvZGVGb250KTtcbiAgfSwgW10pO1xuXG4gIGNvbnN0IHZhbHVlID0gdXNlTWVtbyhcbiAgICAoKSA9PiAoe1xuICAgICAgdWlGb250OiBwcmVmZXJlbmNlcy51aUZvbnQsXG4gICAgICBjb2RlRm9udDogcHJlZmVyZW5jZXMuY29kZUZvbnQsXG4gICAgICBzZXRVaUZvbnQsXG4gICAgICBzZXRDb2RlRm9udCxcbiAgICB9KSxcbiAgICBbcHJlZmVyZW5jZXMsIHNldENvZGVGb250LCBzZXRVaUZvbnRdLFxuICApO1xuXG4gIHJldHVybiA8Rm9udENvbnRleHQuUHJvdmlkZXIgdmFsdWU9e3ZhbHVlfT57Y2hpbGRyZW59PC9Gb250Q29udGV4dC5Qcm92aWRlcj47XG59XG5cbmV4cG9ydCBmdW5jdGlvbiB1c2VGb250cygpIHtcbiAgY29uc3QgY29udGV4dCA9IHVzZUNvbnRleHQoRm9udENvbnRleHQpO1xuICBpZiAoIWNvbnRleHQpIHtcbiAgICB0aHJvdyBuZXcgRXJyb3IoXCJ1c2VGb250cyBtdXN0IGJlIHVzZWQgaW5zaWRlIEZvbnRQcm92aWRlclwiKTtcbiAgfVxuICByZXR1cm4gY29udGV4dDtcbn1cbiJdfQ==