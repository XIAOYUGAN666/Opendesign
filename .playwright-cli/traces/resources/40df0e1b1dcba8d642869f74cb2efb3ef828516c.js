import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/settings/FontSelectRow.tsx");const useId = __vite__cjsImport1_react["useId"];const _jsxDEV = __vite__cjsImport2_react_jsxDevRuntime["jsxDEV"];import { ChevronDownIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import __vite__cjsImport1_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/settings/FontSelectRow.tsx";
import __vite__cjsImport2_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
export function FontSelectRow({ label, value, options, onValueChange }) {
	_s();
	const id = useId();
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "flex min-h-14 items-center justify-between gap-4 py-2",
		children: [/* @__PURE__ */ _jsxDEV("label", {
			htmlFor: id,
			className: "text-sm font-medium",
			children: label
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 26,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("div", {
			className: "relative w-52 shrink-0",
			children: [/* @__PURE__ */ _jsxDEV("select", {
				id,
				value,
				onChange: (event) => onValueChange(event.target.value),
				className: "h-9 w-full appearance-none rounded-md border border-input bg-background px-3 pr-9 text-sm shadow-xs outline-none transition-[color,box-shadow] focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/40",
				children: options.map((option) => /* @__PURE__ */ _jsxDEV("option", {
					value: option.value,
					children: option.label
				}, option.value, false, {
					fileName: _jsxFileName,
					lineNumber: 37,
					columnNumber: 13
				}, this))
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 30,
				columnNumber: 9
			}, this), /* @__PURE__ */ _jsxDEV(ChevronDownIcon, {
				"aria-hidden": "true",
				className: "pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-muted-foreground"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 42,
				columnNumber: 9
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 29,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 25,
		columnNumber: 5
	}, this);
}
_s(FontSelectRow, "WhsuKpSQZEWeFcB7gWlfDRQktoQ=");
_c = FontSelectRow;
var _c;
$RefreshReg$(_c, "FontSelectRow");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/settings/FontSelectRow.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/settings/FontSelectRow.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/settings/FontSelectRow.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/settings/FontSelectRow.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyx1QkFBdUI7QUFDaEMsU0FBUyxhQUFhOzs7O0FBY3RCLE9BQU8sU0FBUyxjQUFnQyxFQUM5QyxPQUNBLE9BQ0EsU0FDQSxpQkFDd0I7O0NBQ3hCLE1BQU0sS0FBSyxNQUFNO0NBRWpCLE9BQ0Usd0JBQUMsT0FBRDtFQUFLLFdBQVU7WUFBZixDQUNFLHdCQUFDLFNBQUQ7R0FBTyxTQUFTO0dBQUksV0FBVTthQUMzQjtFQUNJOzs7O1lBQ1Asd0JBQUMsT0FBRDtHQUFLLFdBQVU7YUFBZixDQUNFLHdCQUFDLFVBQUQ7SUFDTTtJQUNHO0lBQ1AsV0FBVyxVQUFVLGNBQWMsTUFBTSxPQUFPLEtBQVU7SUFDMUQsV0FBVTtjQUVULFFBQVEsS0FBSyxXQUNaLHdCQUFDLFVBQUQ7S0FBMkIsT0FBTyxPQUFPO2VBQ3RDLE9BQU87SUFDRixHQUZLLE9BQU87Ozs7V0FFWixDQUNUO0dBQ0s7Ozs7YUFDUix3QkFBQyxpQkFBRDtJQUNFLGVBQVk7SUFDWixXQUFVO0dBQ1g7Ozs7V0FDRTs7Ozs7VUFDRjs7Ozs7O0FBRVQiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiRm9udFNlbGVjdFJvdy50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHsgQ2hldnJvbkRvd25JY29uIH0gZnJvbSBcImx1Y2lkZS1yZWFjdFwiO1xuaW1wb3J0IHsgdXNlSWQgfSBmcm9tIFwicmVhY3RcIjtcblxudHlwZSBGb250T3B0aW9uPFQgZXh0ZW5kcyBzdHJpbmc+ID0ge1xuICB2YWx1ZTogVDtcbiAgbGFiZWw6IHN0cmluZztcbn07XG5cbnR5cGUgRm9udFNlbGVjdFJvd1Byb3BzPFQgZXh0ZW5kcyBzdHJpbmc+ID0ge1xuICBsYWJlbDogc3RyaW5nO1xuICB2YWx1ZTogVDtcbiAgb3B0aW9uczogUmVhZG9ubHlBcnJheTxGb250T3B0aW9uPFQ+PjtcbiAgb25WYWx1ZUNoYW5nZTogKHZhbHVlOiBUKSA9PiB2b2lkO1xufTtcblxuZXhwb3J0IGZ1bmN0aW9uIEZvbnRTZWxlY3RSb3c8VCBleHRlbmRzIHN0cmluZz4oe1xuICBsYWJlbCxcbiAgdmFsdWUsXG4gIG9wdGlvbnMsXG4gIG9uVmFsdWVDaGFuZ2UsXG59OiBGb250U2VsZWN0Um93UHJvcHM8VD4pIHtcbiAgY29uc3QgaWQgPSB1c2VJZCgpO1xuXG4gIHJldHVybiAoXG4gICAgPGRpdiBjbGFzc05hbWU9XCJmbGV4IG1pbi1oLTE0IGl0ZW1zLWNlbnRlciBqdXN0aWZ5LWJldHdlZW4gZ2FwLTQgcHktMlwiPlxuICAgICAgPGxhYmVsIGh0bWxGb3I9e2lkfSBjbGFzc05hbWU9XCJ0ZXh0LXNtIGZvbnQtbWVkaXVtXCI+XG4gICAgICAgIHtsYWJlbH1cbiAgICAgIDwvbGFiZWw+XG4gICAgICA8ZGl2IGNsYXNzTmFtZT1cInJlbGF0aXZlIHctNTIgc2hyaW5rLTBcIj5cbiAgICAgICAgPHNlbGVjdFxuICAgICAgICAgIGlkPXtpZH1cbiAgICAgICAgICB2YWx1ZT17dmFsdWV9XG4gICAgICAgICAgb25DaGFuZ2U9eyhldmVudCkgPT4gb25WYWx1ZUNoYW5nZShldmVudC50YXJnZXQudmFsdWUgYXMgVCl9XG4gICAgICAgICAgY2xhc3NOYW1lPVwiaC05IHctZnVsbCBhcHBlYXJhbmNlLW5vbmUgcm91bmRlZC1tZCBib3JkZXIgYm9yZGVyLWlucHV0IGJnLWJhY2tncm91bmQgcHgtMyBwci05IHRleHQtc20gc2hhZG93LXhzIG91dGxpbmUtbm9uZSB0cmFuc2l0aW9uLVtjb2xvcixib3gtc2hhZG93XSBmb2N1cy12aXNpYmxlOmJvcmRlci1yaW5nIGZvY3VzLXZpc2libGU6cmluZy0zIGZvY3VzLXZpc2libGU6cmluZy1yaW5nLzQwXCJcbiAgICAgICAgPlxuICAgICAgICAgIHtvcHRpb25zLm1hcCgob3B0aW9uKSA9PiAoXG4gICAgICAgICAgICA8b3B0aW9uIGtleT17b3B0aW9uLnZhbHVlfSB2YWx1ZT17b3B0aW9uLnZhbHVlfT5cbiAgICAgICAgICAgICAge29wdGlvbi5sYWJlbH1cbiAgICAgICAgICAgIDwvb3B0aW9uPlxuICAgICAgICAgICkpfVxuICAgICAgICA8L3NlbGVjdD5cbiAgICAgICAgPENoZXZyb25Eb3duSWNvblxuICAgICAgICAgIGFyaWEtaGlkZGVuPVwidHJ1ZVwiXG4gICAgICAgICAgY2xhc3NOYW1lPVwicG9pbnRlci1ldmVudHMtbm9uZSBhYnNvbHV0ZSB0b3AtMS8yIHJpZ2h0LTMgc2l6ZS00IC10cmFuc2xhdGUteS0xLzIgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCJcbiAgICAgICAgLz5cbiAgICAgIDwvZGl2PlxuICAgIDwvZGl2PlxuICApO1xufVxuIl19