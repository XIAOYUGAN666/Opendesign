import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/approval/ReadonlyToolArguments.tsx");const useMemo = __vite__cjsImport0_react["useMemo"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport2_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { Button } from "/src/components/ui/button.tsx";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ReadonlyToolArguments.tsx";
import __vite__cjsImport2_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
const SECRET_KEY = /(api[_-]?key|authorization|cookie|password|secret|token)/i;
const ALWAYS_COLLAPSED_KEY = /^(script|code|source|content)$/i;
const RFEM_SCRIPT_TOOL = /(?:^|_)run_rfem_script$/i;
function isRecord(value) {
	return typeof value === "object" && value !== null && !Array.isArray(value);
}
function redact(value, key) {
	if (key && SECRET_KEY.test(key)) return "[REDACTED]";
	if (Array.isArray(value)) return value.map((item) => redact(item));
	if (!isRecord(value)) return value;
	return Object.fromEntries(Object.entries(value).map(([entryKey, entryValue]) => [entryKey, redact(entryValue, entryKey)]));
}
function serialize(value) {
	try {
		return JSON.stringify(value, null, 2);
	} catch {
		return "[无法显示参数]";
	}
}
function containsCollapseKey(value) {
	if (Array.isArray(value)) return value.some(containsCollapseKey);
	if (!isRecord(value)) return false;
	return Object.entries(value).some(([key, child]) => ALWAYS_COLLAPSED_KEY.test(key) || containsCollapseKey(child));
}
function containsLongValue(value) {
	if (typeof value === "string") {
		return value.length > 240 || value.split("\n").length > 8;
	}
	if (Array.isArray(value)) return value.some(containsLongValue);
	if (!isRecord(value)) return false;
	return Object.values(value).some((child) => {
		if (isRecord(child) || Array.isArray(child)) return serialize(child).length > 800 || containsLongValue(child);
		return containsLongValue(child);
	});
}
export function redactToolArguments(args) {
	return redact(args);
}
export function shouldCollapseToolArguments(args, toolName) {
	return Object.keys(args).length > 4 || serialize(args).length > 1200 || containsCollapseKey(args) || containsLongValue(args) || RFEM_SCRIPT_TOOL.test(toolName);
}
export function ReadonlyToolArguments({ args, toolName }) {
	_s();
	const redactedArgs = useMemo(() => redactToolArguments(args), [args]);
	const argsText = useMemo(() => serialize(redactedArgs), [redactedArgs]);
	const collapsible = shouldCollapseToolArguments(args, toolName);
	const [expanded, setExpanded] = useState(!collapsible);
	return /* @__PURE__ */ _jsxDEV("dl", {
		className: "flex flex-col gap-1.5",
		children: [/* @__PURE__ */ _jsxDEV("dt", {
			className: "text-muted-foreground text-xs font-medium",
			children: "参数"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 83,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("dd", {
			className: "m-0",
			children: [expanded ? /* @__PURE__ */ _jsxDEV("pre", {
				className: "bg-muted/50 text-muted-foreground max-h-64 overflow-auto rounded-md p-2.5 text-xs whitespace-pre-wrap",
				children: argsText
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 86,
				columnNumber: 11
			}, this) : /* @__PURE__ */ _jsxDEV("p", {
				className: "text-muted-foreground text-xs",
				children: "参数已折叠，仅作只读展示。"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 90,
				columnNumber: 11
			}, this), collapsible ? /* @__PURE__ */ _jsxDEV(Button, {
				type: "button",
				variant: "ghost",
				size: "sm",
				className: "mt-1 h-7 px-2 text-xs",
				"aria-expanded": expanded,
				onClick: () => setExpanded((current) => !current),
				children: expanded ? "收起参数" : "显示完整参数"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 93,
				columnNumber: 11
			}, this) : null]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 84,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 82,
		columnNumber: 5
	}, this);
}
_s(ReadonlyToolArguments, "XD/FZkGG9JFEhEKFz4SPbvgfUS8=");
_c = ReadonlyToolArguments;
var _c;
$RefreshReg$(_c, "ReadonlyToolArguments");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/approval/ReadonlyToolArguments.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ReadonlyToolArguments.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ReadonlyToolArguments.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ReadonlyToolArguments.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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QVE7SUFDUixNQUFLO0lBQ0wsV0FBVTtJQUNWLGlCQUFlO0lBQ2YsZUFBZSxhQUFhLFlBQVksQ0FBQyxPQUFPO2NBRS9DLFdBQVcsU0FBUztHQUNmOzs7O2NBQ04sSUFDRjs7Ozs7VUFDRjs7Ozs7O0FBRVIiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiUmVhZG9ubHlUb29sQXJndW1lbnRzLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyB1c2VNZW1vLCB1c2VTdGF0ZSB9IGZyb20gXCJyZWFjdFwiO1xuaW1wb3J0IHsgQnV0dG9uIH0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9idXR0b25cIjtcblxuY29uc3QgU0VDUkVUX0tFWSA9IC8oYXBpW18tXT9rZXl8YXV0aG9yaXphdGlvbnxjb29raWV8cGFzc3dvcmR8c2VjcmV0fHRva2VuKS9pO1xuY29uc3QgQUxXQVlTX0NPTExBUFNFRF9LRVkgPSAvXihzY3JpcHR8Y29kZXxzb3VyY2V8Y29udGVudCkkL2k7XG5jb25zdCBSRkVNX1NDUklQVF9UT09MID0gLyg/Ol58XylydW5fcmZlbV9zY3JpcHQkL2k7XG5cbmZ1bmN0aW9uIGlzUmVjb3JkKHZhbHVlOiB1bmtub3duKTogdmFsdWUgaXMgUmVjb3JkPHN0cmluZywgdW5rbm93bj4ge1xuICByZXR1cm4gdHlwZW9mIHZhbHVlID09PSBcIm9iamVjdFwiICYmIHZhbHVlICE9PSBudWxsICYmICFBcnJheS5pc0FycmF5KHZhbHVlKTtcbn1cblxuZnVuY3Rpb24gcmVkYWN0KHZhbHVlOiB1bmtub3duLCBrZXk/OiBzdHJpbmcpOiB1bmtub3duIHtcbiAgaWYgKGtleSAmJiBTRUNSRVRfS0VZLnRlc3Qoa2V5KSkgcmV0dXJuIFwiW1JFREFDVEVEXVwiO1xuICBpZiAoQXJyYXkuaXNBcnJheSh2YWx1ZSkpIHJldHVybiB2YWx1ZS5tYXAoKGl0ZW0pID0+IHJlZGFjdChpdGVtKSk7XG4gIGlmICghaXNSZWNvcmQodmFsdWUpKSByZXR1cm4gdmFsdWU7XG4gIHJldHVybiBPYmplY3QuZnJvbUVudHJpZXMoXG4gICAgT2JqZWN0LmVudHJpZXModmFsdWUpLm1hcCgoW2VudHJ5S2V5LCBlbnRyeVZhbHVlXSkgPT4gW1xuICAgICAgZW50cnlLZXksXG4gICAgICByZWRhY3QoZW50cnlWYWx1ZSwgZW50cnlLZXkpLFxuICAgIF0pLFxuICApO1xufVxuXG5mdW5jdGlvbiBzZXJpYWxpemUodmFsdWU6IHVua25vd24pOiBzdHJpbmcge1xuICB0cnkge1xuICAgIHJldHVybiBKU09OLnN0cmluZ2lmeSh2YWx1ZSwgbnVsbCwgMik7XG4gIH0gY2F0Y2gge1xuICAgIHJldHVybiBcIlvml6Dms5XmmL7npLrlj4LmlbBdXCI7XG4gIH1cbn1cblxuZnVuY3Rpb24gY29udGFpbnNDb2xsYXBzZUtleSh2YWx1ZTogdW5rbm93bik6IGJvb2xlYW4ge1xuICBpZiAoQXJyYXkuaXNBcnJheSh2YWx1ZSkpIHJldHVybiB2YWx1ZS5zb21lKGNvbnRhaW5zQ29sbGFwc2VLZXkpO1xuICBpZiAoIWlzUmVjb3JkKHZhbHVlKSkgcmV0dXJuIGZhbHNlO1xuICByZXR1cm4gT2JqZWN0LmVudHJpZXModmFsdWUpLnNvbWUoXG4gICAgKFtrZXksIGNoaWxkXSkgPT4gQUxXQVlTX0NPTExBUFNFRF9LRVkudGVzdChrZXkpIHx8IGNvbnRhaW5zQ29sbGFwc2VLZXkoY2hpbGQpLFxuICApO1xufVxuXG5mdW5jdGlvbiBjb250YWluc0xvbmdWYWx1ZSh2YWx1ZTogdW5rbm93bik6IGJvb2xlYW4ge1xuICBpZiAodHlwZW9mIHZhbHVlID09PSBcInN0cmluZ1wiKSB7XG4gICAgcmV0dXJuIHZhbHVlLmxlbmd0aCA+IDI0MCB8fCB2YWx1ZS5zcGxpdChcIlxcblwiKS5sZW5ndGggPiA4O1xuICB9XG4gIGlmIChBcnJheS5pc0FycmF5KHZhbHVlKSkgcmV0dXJuIHZhbHVlLnNvbWUoY29udGFpbnNMb25nVmFsdWUpO1xuICBpZiAoIWlzUmVjb3JkKHZhbHVlKSkgcmV0dXJuIGZhbHNlO1xuICByZXR1cm4gT2JqZWN0LnZhbHVlcyh2YWx1ZSkuc29tZSgoY2hpbGQpID0+IHtcbiAgICBpZiAoaXNSZWNvcmQoY2hpbGQpIHx8IEFycmF5LmlzQXJyYXkoY2hpbGQpKSByZXR1cm4gc2VyaWFsaXplKGNoaWxkKS5sZW5ndGggPiA4MDAgfHwgY29udGFpbnNMb25nVmFsdWUoY2hpbGQpO1xuICAgIHJldHVybiBjb250YWluc0xvbmdWYWx1ZShjaGlsZCk7XG4gIH0pO1xufVxuXG5leHBvcnQgZnVuY3Rpb24gcmVkYWN0VG9vbEFyZ3VtZW50cyhhcmdzOiBSZWNvcmQ8c3RyaW5nLCB1bmtub3duPik6IFJlY29yZDxzdHJpbmcsIHVua25vd24+IHtcbiAgcmV0dXJuIHJlZGFjdChhcmdzKSBhcyBSZWNvcmQ8c3RyaW5nLCB1bmtub3duPjtcbn1cblxuZXhwb3J0IGZ1bmN0aW9uIHNob3VsZENvbGxhcHNlVG9vbEFyZ3VtZW50cyhcbiAgYXJnczogUmVjb3JkPHN0cmluZywgdW5rbm93bj4sXG4gIHRvb2xOYW1lOiBzdHJpbmcsXG4pOiBib29sZWFuIHtcbiAgcmV0dXJuIChcbiAgICBPYmplY3Qua2V5cyhhcmdzKS5sZW5ndGggPiA0IHx8XG4gICAgc2VyaWFsaXplKGFyZ3MpLmxlbmd0aCA+IDEyMDAgfHxcbiAgICBjb250YWluc0NvbGxhcHNlS2V5KGFyZ3MpIHx8XG4gICAgY29udGFpbnNMb25nVmFsdWUoYXJncykgfHxcbiAgICBSRkVNX1NDUklQVF9UT09MLnRlc3QodG9vbE5hbWUpXG4gICk7XG59XG5cbmV4cG9ydCBmdW5jdGlvbiBSZWFkb25seVRvb2xBcmd1bWVudHMoe1xuICBhcmdzLFxuICB0b29sTmFtZSxcbn06IHtcbiAgYXJnczogUmVjb3JkPHN0cmluZywgdW5rbm93bj47XG4gIHRvb2xOYW1lOiBzdHJpbmc7XG59KSB7XG4gIGNvbnN0IHJlZGFjdGVkQXJncyA9IHVzZU1lbW8oKCkgPT4gcmVkYWN0VG9vbEFyZ3VtZW50cyhhcmdzKSwgW2FyZ3NdKTtcbiAgY29uc3QgYXJnc1RleHQgPSB1c2VNZW1vKCgpID0+IHNlcmlhbGl6ZShyZWRhY3RlZEFyZ3MpLCBbcmVkYWN0ZWRBcmdzXSk7XG4gIGNvbnN0IGNvbGxhcHNpYmxlID0gc2hvdWxkQ29sbGFwc2VUb29sQXJndW1lbnRzKGFyZ3MsIHRvb2xOYW1lKTtcbiAgY29uc3QgW2V4cGFuZGVkLCBzZXRFeHBhbmRlZF0gPSB1c2VTdGF0ZSghY29sbGFwc2libGUpO1xuXG4gIHJldHVybiAoXG4gICAgPGRsIGNsYXNzTmFtZT1cImZsZXggZmxleC1jb2wgZ2FwLTEuNVwiPlxuICAgICAgPGR0IGNsYXNzTmFtZT1cInRleHQtbXV0ZWQtZm9yZWdyb3VuZCB0ZXh0LXhzIGZvbnQtbWVkaXVtXCI+5Y+C5pWwPC9kdD5cbiAgICAgIDxkZCBjbGFzc05hbWU9XCJtLTBcIj5cbiAgICAgICAge2V4cGFuZGVkID8gKFxuICAgICAgICAgIDxwcmUgY2xhc3NOYW1lPVwiYmctbXV0ZWQvNTAgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kIG1heC1oLTY0IG92ZXJmbG93LWF1dG8gcm91bmRlZC1tZCBwLTIuNSB0ZXh0LXhzIHdoaXRlc3BhY2UtcHJlLXdyYXBcIj5cbiAgICAgICAgICAgIHthcmdzVGV4dH1cbiAgICAgICAgICA8L3ByZT5cbiAgICAgICAgKSA6IChcbiAgICAgICAgICA8cCBjbGFzc05hbWU9XCJ0ZXh0LW11dGVkLWZvcmVncm91bmQgdGV4dC14c1wiPuWPguaVsOW3suaKmOWPoO+8jOS7heS9nOWPquivu+WxleekuuOAgjwvcD5cbiAgICAgICAgKX1cbiAgICAgICAge2NvbGxhcHNpYmxlID8gKFxuICAgICAgICAgIDxCdXR0b25cbiAgICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgICAgdmFyaWFudD1cImdob3N0XCJcbiAgICAgICAgICAgIHNpemU9XCJzbVwiXG4gICAgICAgICAgICBjbGFzc05hbWU9XCJtdC0xIGgtNyBweC0yIHRleHQteHNcIlxuICAgICAgICAgICAgYXJpYS1leHBhbmRlZD17ZXhwYW5kZWR9XG4gICAgICAgICAgICBvbkNsaWNrPXsoKSA9PiBzZXRFeHBhbmRlZCgoY3VycmVudCkgPT4gIWN1cnJlbnQpfVxuICAgICAgICAgID5cbiAgICAgICAgICAgIHtleHBhbmRlZCA/IFwi5pS26LW35Y+C5pWwXCIgOiBcIuaYvuekuuWujOaVtOWPguaVsFwifVxuICAgICAgICAgIDwvQnV0dG9uPlxuICAgICAgICApIDogbnVsbH1cbiAgICAgIDwvZGQ+XG4gICAgPC9kbD5cbiAgKTtcbn1cbiJdfQ==