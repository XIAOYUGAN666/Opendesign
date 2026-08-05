import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/settings/SettingsView.tsx");const _jsxDEV = __vite__cjsImport6_react_jsxDevRuntime["jsxDEV"];import { CheckIcon, MonitorIcon, MoonIcon, SunIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { CODE_FONT_OPTIONS, UI_FONT_OPTIONS } from "/src/fonts/fontPreferences.ts";
import { cn } from "/src/lib/utils.ts";
import { FontSelectRow } from "/src/settings/FontSelectRow.tsx";
import { useTheme } from "/src/theme/ThemeProvider.tsx";
import { useFonts } from "/src/fonts/FontProvider.tsx";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/settings/SettingsView.tsx";
import __vite__cjsImport6_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
const themeOptions = [
	{
		mode: "system",
		label: "跟随系统",
		description: "随 Windows 外观自动切换",
		icon: MonitorIcon
	},
	{
		mode: "light",
		label: "浅色",
		description: "始终使用浅色界面",
		icon: SunIcon
	},
	{
		mode: "dark",
		label: "深色",
		description: "始终使用深色界面",
		icon: MoonIcon
	}
];
export function SettingsView() {
	_s();
	const { mode, setMode } = useTheme();
	const { uiFont, codeFont, setUiFont, setCodeFont } = useFonts();
	return /* @__PURE__ */ _jsxDEV("section", {
		"aria-labelledby": "appearance-heading",
		className: "mx-auto w-full max-w-[680px] p-6 sm:p-8",
		children: [
			/* @__PURE__ */ _jsxDEV("header", {
				className: "pr-10",
				children: [/* @__PURE__ */ _jsxDEV("h2", {
					id: "appearance-heading",
					className: "text-lg font-semibold tracking-tight",
					children: "外观"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 48,
					columnNumber: 9
				}, this), /* @__PURE__ */ _jsxDEV("p", {
					className: "mt-1 text-sm text-muted-foreground",
					children: "选择 OpenDesign 在这台设备上的显示方式。"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 54,
					columnNumber: 9
				}, this)]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 47,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("div", {
				className: "mt-8 rounded-xl border bg-card p-5 text-card-foreground",
				children: [/* @__PURE__ */ _jsxDEV("div", { children: [/* @__PURE__ */ _jsxDEV("h3", {
					className: "text-sm font-medium",
					children: "主题"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 61,
					columnNumber: 11
				}, this), /* @__PURE__ */ _jsxDEV("p", {
					className: "mt-1 text-xs text-muted-foreground",
					children: "更改会立即应用，并在下次启动时保留。"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 62,
					columnNumber: 11
				}, this)] }, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 60,
					columnNumber: 9
				}, this), /* @__PURE__ */ _jsxDEV("fieldset", {
					role: "radiogroup",
					"aria-label": "主题",
					className: "mt-4 grid grid-cols-1 gap-2 sm:grid-cols-3",
					children: [/* @__PURE__ */ _jsxDEV("legend", {
						className: "sr-only",
						children: "主题"
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 72,
						columnNumber: 11
					}, this), themeOptions.map((option) => {
						const selected = mode === option.mode;
						const Icon = option.icon;
						return /* @__PURE__ */ _jsxDEV("label", {
							className: cn("relative flex min-h-24 cursor-pointer flex-col rounded-lg border p-3 transition-colors", "focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/40", selected ? "border-foreground/20 bg-accent text-accent-foreground" : "border-border bg-background hover:bg-accent/60"),
							children: [
								/* @__PURE__ */ _jsxDEV("input", {
									className: "sr-only",
									type: "radio",
									name: "theme",
									value: option.mode,
									checked: selected,
									onChange: () => setMode(option.mode)
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 87,
									columnNumber: 17
								}, this),
								/* @__PURE__ */ _jsxDEV(Icon, {
									className: "size-4",
									"aria-hidden": "true"
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 95,
									columnNumber: 17
								}, this),
								/* @__PURE__ */ _jsxDEV("span", {
									className: "mt-3 text-sm font-medium",
									children: option.label
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 96,
									columnNumber: 17
								}, this),
								/* @__PURE__ */ _jsxDEV("span", {
									className: "mt-1 text-xs leading-4 text-muted-foreground",
									children: option.description
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 97,
									columnNumber: 17
								}, this),
								selected ? /* @__PURE__ */ _jsxDEV(CheckIcon, {
									className: "absolute right-3 top-3 size-4",
									"aria-hidden": "true"
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 101,
									columnNumber: 19
								}, this) : null
							]
						}, option.mode, true, {
							fileName: _jsxFileName,
							lineNumber: 77,
							columnNumber: 15
						}, this);
					})]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 67,
					columnNumber: 9
				}, this)]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 59,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("div", {
				className: "mt-4 rounded-xl border bg-card p-5 text-card-foreground",
				children: [/* @__PURE__ */ _jsxDEV("div", { children: [/* @__PURE__ */ _jsxDEV("h3", {
					className: "text-sm font-medium",
					children: "字体"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 114,
					columnNumber: 11
				}, this), /* @__PURE__ */ _jsxDEV("p", {
					className: "mt-1 text-xs text-muted-foreground",
					children: "界面文字和代码文字可分别设置，更改会立即应用并保留。"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 115,
					columnNumber: 11
				}, this)] }, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 113,
					columnNumber: 9
				}, this), /* @__PURE__ */ _jsxDEV("div", {
					className: "mt-3 divide-y divide-border",
					children: [/* @__PURE__ */ _jsxDEV(FontSelectRow, {
						label: "UI 字体",
						value: uiFont,
						options: UI_FONT_OPTIONS,
						onValueChange: setUiFont
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 120,
						columnNumber: 11
					}, this), /* @__PURE__ */ _jsxDEV(FontSelectRow, {
						label: "代码字体",
						value: codeFont,
						options: CODE_FONT_OPTIONS,
						onValueChange: setCodeFont
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 126,
						columnNumber: 11
					}, this)]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 119,
					columnNumber: 9
				}, this)]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 112,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 43,
		columnNumber: 5
	}, this);
}
_s(SettingsView, "1e7UtiFleSTILj8g3UB5lsbcsQQ=", false, function() {
	return [useTheme, useFonts];
});
_c = SettingsView;
var _c;
$RefreshReg$(_c, "SettingsView");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/settings/SettingsView.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/settings/SettingsView.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/settings/SettingsView.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/settings/SettingsView.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxXQUFXLGFBQWEsVUFBVSxlQUFlO0FBQzFELFNBQ0UsbUJBQ0EsdUJBQ0s7QUFDUCxTQUFTLFVBQVU7QUFDbkIsU0FBUyxxQkFBcUI7QUFDOUIsU0FBUyxnQkFBZ0I7QUFFekIsU0FBUyxnQkFBZ0I7Ozs7QUFFekIsTUFBTSxlQUtEO0NBQ0g7RUFDRSxNQUFNO0VBQ04sT0FBTztFQUNQLGFBQWE7RUFDYixNQUFNO0NBQ1I7Q0FDQTtFQUNFLE1BQU07RUFDTixPQUFPO0VBQ1AsYUFBYTtFQUNiLE1BQU07Q0FDUjtDQUNBO0VBQ0UsTUFBTTtFQUNOLE9BQU87RUFDUCxhQUFhO0VBQ2IsTUFBTTtDQUNSO0FBQ0Y7QUFFQSxPQUFPLFNBQVMsZUFBZTs7Q0FDN0IsTUFBTSxFQUFFLE1BQU0sWUFBWSxTQUFTO0NBQ25DLE1BQU0sRUFBRSxRQUFRLFVBQVUsV0FBVyxnQkFBZ0IsU0FBUztDQUU5RCxPQUNFLHdCQUFDLFdBQUQ7RUFDRSxtQkFBZ0I7RUFDaEIsV0FBVTtZQUZaO0dBSUUsd0JBQUMsVUFBRDtJQUFRLFdBQVU7Y0FBbEIsQ0FDRSx3QkFBQyxNQUFEO0tBQ0UsSUFBRztLQUNILFdBQVU7ZUFDWDtJQUVHOzs7O2NBQ0osd0JBQUMsS0FBRDtLQUFHLFdBQVU7ZUFBcUM7SUFFL0M7Ozs7WUFDRzs7Ozs7O0dBRVIsd0JBQUMsT0FBRDtJQUFLLFdBQVU7Y0FBZixDQUNFLHdCQUFDLE9BQUQsYUFDRSx3QkFBQyxNQUFEO0tBQUksV0FBVTtlQUFzQjtJQUFNOzs7O2NBQzFDLHdCQUFDLEtBQUQ7S0FBRyxXQUFVO2VBQXFDO0lBRS9DOzs7O1lBQ0E7Ozs7Y0FFTCx3QkFBQyxZQUFEO0tBQ0UsTUFBSztLQUNMLGNBQVc7S0FDWCxXQUFVO2VBSFosQ0FLRSx3QkFBQyxVQUFEO01BQVEsV0FBVTtnQkFBVTtLQUFVOzs7O2VBQ3JDLGFBQWEsS0FBSyxXQUFXO01BQzVCLE1BQU0sV0FBVyxTQUFTLE9BQU87TUFDakMsTUFBTSxPQUFPLE9BQU87TUFDcEIsT0FDRSx3QkFBQyxTQUFEO09BRUUsV0FBVyxHQUNULDBGQUNBLDBFQUNBLFdBQ0ksMERBQ0EsZ0RBQ047aUJBUkY7UUFVRSx3QkFBQyxTQUFEO1NBQ0UsV0FBVTtTQUNWLE1BQUs7U0FDTCxNQUFLO1NBQ0wsT0FBTyxPQUFPO1NBQ2QsU0FBUztTQUNULGdCQUFnQixRQUFRLE9BQU8sSUFBSTtRQUNwQzs7Ozs7UUFDRCx3QkFBQyxNQUFEO1NBQU0sV0FBVTtTQUFTLGVBQVk7UUFBUTs7Ozs7UUFDN0Msd0JBQUMsUUFBRDtTQUFNLFdBQVU7bUJBQTRCLE9BQU87UUFBWTs7Ozs7UUFDL0Qsd0JBQUMsUUFBRDtTQUFNLFdBQVU7bUJBQ2IsT0FBTztRQUNKOzs7OztRQUNMLFdBQ0Msd0JBQUMsV0FBRDtTQUNFLFdBQVU7U0FDVixlQUFZO1FBQ2I7Ozs7bUJBQ0M7T0FDQztTQTVCQSxPQUFPOzs7O2FBNEJQO0tBRVgsQ0FBQyxDQUNPOzs7OztZQUNQOzs7Ozs7R0FFTCx3QkFBQyxPQUFEO0lBQUssV0FBVTtjQUFmLENBQ0Usd0JBQUMsT0FBRCxhQUNFLHdCQUFDLE1BQUQ7S0FBSSxXQUFVO2VBQXNCO0lBQU07Ozs7Y0FDMUMsd0JBQUMsS0FBRDtLQUFHLFdBQVU7ZUFBcUM7SUFFL0M7Ozs7WUFDQTs7OztjQUNMLHdCQUFDLE9BQUQ7S0FBSyxXQUFVO2VBQWYsQ0FDRSx3QkFBQyxlQUFEO01BQ0UsT0FBTTtNQUNOLE9BQU87TUFDUCxTQUFTO01BQ1QsZUFBZTtLQUNoQjs7OztlQUNELHdCQUFDLGVBQUQ7TUFDRSxPQUFNO01BQ04sT0FBTztNQUNQLFNBQVM7TUFDVCxlQUFlO0tBQ2hCOzs7O2FBQ0U7Ozs7O1lBQ0Y7Ozs7OztFQUNFOzs7Ozs7QUFFYiIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJTZXR0aW5nc1ZpZXcudHN4Il0sInZlcnNpb24iOjMsInNvdXJjZXNDb250ZW50IjpbImltcG9ydCB7IENoZWNrSWNvbiwgTW9uaXRvckljb24sIE1vb25JY29uLCBTdW5JY29uIH0gZnJvbSBcImx1Y2lkZS1yZWFjdFwiO1xuaW1wb3J0IHtcbiAgQ09ERV9GT05UX09QVElPTlMsXG4gIFVJX0ZPTlRfT1BUSU9OUyxcbn0gZnJvbSBcIkAvZm9udHMvZm9udFByZWZlcmVuY2VzXCI7XG5pbXBvcnQgeyBjbiB9IGZyb20gXCJAL2xpYi91dGlsc1wiO1xuaW1wb3J0IHsgRm9udFNlbGVjdFJvdyB9IGZyb20gXCJAL3NldHRpbmdzL0ZvbnRTZWxlY3RSb3dcIjtcbmltcG9ydCB7IHVzZVRoZW1lIH0gZnJvbSBcIkAvdGhlbWUvVGhlbWVQcm92aWRlclwiO1xuaW1wb3J0IHR5cGUgeyBUaGVtZU1vZGUgfSBmcm9tIFwiQC90aGVtZS90aGVtZVwiO1xuaW1wb3J0IHsgdXNlRm9udHMgfSBmcm9tIFwiQC9mb250cy9Gb250UHJvdmlkZXJcIjtcblxuY29uc3QgdGhlbWVPcHRpb25zOiBBcnJheTx7XG4gIG1vZGU6IFRoZW1lTW9kZTtcbiAgbGFiZWw6IHN0cmluZztcbiAgZGVzY3JpcHRpb246IHN0cmluZztcbiAgaWNvbjogdHlwZW9mIE1vbml0b3JJY29uO1xufT4gPSBbXG4gIHtcbiAgICBtb2RlOiBcInN5c3RlbVwiLFxuICAgIGxhYmVsOiBcIui3n+maj+ezu+e7n1wiLFxuICAgIGRlc2NyaXB0aW9uOiBcIumajyBXaW5kb3dzIOWkluinguiHquWKqOWIh+aNolwiLFxuICAgIGljb246IE1vbml0b3JJY29uLFxuICB9LFxuICB7XG4gICAgbW9kZTogXCJsaWdodFwiLFxuICAgIGxhYmVsOiBcIua1heiJslwiLFxuICAgIGRlc2NyaXB0aW9uOiBcIuWni+e7iOS9v+eUqOa1heiJsueVjOmdolwiLFxuICAgIGljb246IFN1bkljb24sXG4gIH0sXG4gIHtcbiAgICBtb2RlOiBcImRhcmtcIixcbiAgICBsYWJlbDogXCLmt7HoibJcIixcbiAgICBkZXNjcmlwdGlvbjogXCLlp4vnu4jkvb/nlKjmt7HoibLnlYzpnaJcIixcbiAgICBpY29uOiBNb29uSWNvbixcbiAgfSxcbl07XG5cbmV4cG9ydCBmdW5jdGlvbiBTZXR0aW5nc1ZpZXcoKSB7XG4gIGNvbnN0IHsgbW9kZSwgc2V0TW9kZSB9ID0gdXNlVGhlbWUoKTtcbiAgY29uc3QgeyB1aUZvbnQsIGNvZGVGb250LCBzZXRVaUZvbnQsIHNldENvZGVGb250IH0gPSB1c2VGb250cygpO1xuXG4gIHJldHVybiAoXG4gICAgPHNlY3Rpb25cbiAgICAgIGFyaWEtbGFiZWxsZWRieT1cImFwcGVhcmFuY2UtaGVhZGluZ1wiXG4gICAgICBjbGFzc05hbWU9XCJteC1hdXRvIHctZnVsbCBtYXgtdy1bNjgwcHhdIHAtNiBzbTpwLThcIlxuICAgID5cbiAgICAgIDxoZWFkZXIgY2xhc3NOYW1lPVwicHItMTBcIj5cbiAgICAgICAgPGgyXG4gICAgICAgICAgaWQ9XCJhcHBlYXJhbmNlLWhlYWRpbmdcIlxuICAgICAgICAgIGNsYXNzTmFtZT1cInRleHQtbGcgZm9udC1zZW1pYm9sZCB0cmFja2luZy10aWdodFwiXG4gICAgICAgID5cbiAgICAgICAgICDlpJbop4JcbiAgICAgICAgPC9oMj5cbiAgICAgICAgPHAgY2xhc3NOYW1lPVwibXQtMSB0ZXh0LXNtIHRleHQtbXV0ZWQtZm9yZWdyb3VuZFwiPlxuICAgICAgICAgIOmAieaLqSBPcGVuRGVzaWduIOWcqOi/meWPsOiuvuWkh+S4iueahOaYvuekuuaWueW8j+OAglxuICAgICAgICA8L3A+XG4gICAgICA8L2hlYWRlcj5cblxuICAgICAgPGRpdiBjbGFzc05hbWU9XCJtdC04IHJvdW5kZWQteGwgYm9yZGVyIGJnLWNhcmQgcC01IHRleHQtY2FyZC1mb3JlZ3JvdW5kXCI+XG4gICAgICAgIDxkaXY+XG4gICAgICAgICAgPGgzIGNsYXNzTmFtZT1cInRleHQtc20gZm9udC1tZWRpdW1cIj7kuLvpopg8L2gzPlxuICAgICAgICAgIDxwIGNsYXNzTmFtZT1cIm10LTEgdGV4dC14cyB0ZXh0LW11dGVkLWZvcmVncm91bmRcIj5cbiAgICAgICAgICAgIOabtOaUueS8mueri+WNs+W6lOeUqO+8jOW5tuWcqOS4i+asoeWQr+WKqOaXtuS/neeVmeOAglxuICAgICAgICAgIDwvcD5cbiAgICAgICAgPC9kaXY+XG5cbiAgICAgICAgPGZpZWxkc2V0XG4gICAgICAgICAgcm9sZT1cInJhZGlvZ3JvdXBcIlxuICAgICAgICAgIGFyaWEtbGFiZWw9XCLkuLvpophcIlxuICAgICAgICAgIGNsYXNzTmFtZT1cIm10LTQgZ3JpZCBncmlkLWNvbHMtMSBnYXAtMiBzbTpncmlkLWNvbHMtM1wiXG4gICAgICAgID5cbiAgICAgICAgICA8bGVnZW5kIGNsYXNzTmFtZT1cInNyLW9ubHlcIj7kuLvpopg8L2xlZ2VuZD5cbiAgICAgICAgICB7dGhlbWVPcHRpb25zLm1hcCgob3B0aW9uKSA9PiB7XG4gICAgICAgICAgICBjb25zdCBzZWxlY3RlZCA9IG1vZGUgPT09IG9wdGlvbi5tb2RlO1xuICAgICAgICAgICAgY29uc3QgSWNvbiA9IG9wdGlvbi5pY29uO1xuICAgICAgICAgICAgcmV0dXJuIChcbiAgICAgICAgICAgICAgPGxhYmVsXG4gICAgICAgICAgICAgICAga2V5PXtvcHRpb24ubW9kZX1cbiAgICAgICAgICAgICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICAgICAgICAgICAgXCJyZWxhdGl2ZSBmbGV4IG1pbi1oLTI0IGN1cnNvci1wb2ludGVyIGZsZXgtY29sIHJvdW5kZWQtbGcgYm9yZGVyIHAtMyB0cmFuc2l0aW9uLWNvbG9yc1wiLFxuICAgICAgICAgICAgICAgICAgXCJmb2N1cy13aXRoaW46Ym9yZGVyLXJpbmcgZm9jdXMtd2l0aGluOnJpbmctMyBmb2N1cy13aXRoaW46cmluZy1yaW5nLzQwXCIsXG4gICAgICAgICAgICAgICAgICBzZWxlY3RlZFxuICAgICAgICAgICAgICAgICAgICA/IFwiYm9yZGVyLWZvcmVncm91bmQvMjAgYmctYWNjZW50IHRleHQtYWNjZW50LWZvcmVncm91bmRcIlxuICAgICAgICAgICAgICAgICAgICA6IFwiYm9yZGVyLWJvcmRlciBiZy1iYWNrZ3JvdW5kIGhvdmVyOmJnLWFjY2VudC82MFwiLFxuICAgICAgICAgICAgICAgICl9XG4gICAgICAgICAgICAgID5cbiAgICAgICAgICAgICAgICA8aW5wdXRcbiAgICAgICAgICAgICAgICAgIGNsYXNzTmFtZT1cInNyLW9ubHlcIlxuICAgICAgICAgICAgICAgICAgdHlwZT1cInJhZGlvXCJcbiAgICAgICAgICAgICAgICAgIG5hbWU9XCJ0aGVtZVwiXG4gICAgICAgICAgICAgICAgICB2YWx1ZT17b3B0aW9uLm1vZGV9XG4gICAgICAgICAgICAgICAgICBjaGVja2VkPXtzZWxlY3RlZH1cbiAgICAgICAgICAgICAgICAgIG9uQ2hhbmdlPXsoKSA9PiBzZXRNb2RlKG9wdGlvbi5tb2RlKX1cbiAgICAgICAgICAgICAgICAvPlxuICAgICAgICAgICAgICAgIDxJY29uIGNsYXNzTmFtZT1cInNpemUtNFwiIGFyaWEtaGlkZGVuPVwidHJ1ZVwiIC8+XG4gICAgICAgICAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwibXQtMyB0ZXh0LXNtIGZvbnQtbWVkaXVtXCI+e29wdGlvbi5sYWJlbH08L3NwYW4+XG4gICAgICAgICAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwibXQtMSB0ZXh0LXhzIGxlYWRpbmctNCB0ZXh0LW11dGVkLWZvcmVncm91bmRcIj5cbiAgICAgICAgICAgICAgICAgIHtvcHRpb24uZGVzY3JpcHRpb259XG4gICAgICAgICAgICAgICAgPC9zcGFuPlxuICAgICAgICAgICAgICAgIHtzZWxlY3RlZCA/IChcbiAgICAgICAgICAgICAgICAgIDxDaGVja0ljb25cbiAgICAgICAgICAgICAgICAgICAgY2xhc3NOYW1lPVwiYWJzb2x1dGUgcmlnaHQtMyB0b3AtMyBzaXplLTRcIlxuICAgICAgICAgICAgICAgICAgICBhcmlhLWhpZGRlbj1cInRydWVcIlxuICAgICAgICAgICAgICAgICAgLz5cbiAgICAgICAgICAgICAgICApIDogbnVsbH1cbiAgICAgICAgICAgICAgPC9sYWJlbD5cbiAgICAgICAgICAgICk7XG4gICAgICAgICAgfSl9XG4gICAgICAgIDwvZmllbGRzZXQ+XG4gICAgICA8L2Rpdj5cblxuICAgICAgPGRpdiBjbGFzc05hbWU9XCJtdC00IHJvdW5kZWQteGwgYm9yZGVyIGJnLWNhcmQgcC01IHRleHQtY2FyZC1mb3JlZ3JvdW5kXCI+XG4gICAgICAgIDxkaXY+XG4gICAgICAgICAgPGgzIGNsYXNzTmFtZT1cInRleHQtc20gZm9udC1tZWRpdW1cIj7lrZfkvZM8L2gzPlxuICAgICAgICAgIDxwIGNsYXNzTmFtZT1cIm10LTEgdGV4dC14cyB0ZXh0LW11dGVkLWZvcmVncm91bmRcIj5cbiAgICAgICAgICAgIOeVjOmdouaWh+Wtl+WSjOS7o+eggeaWh+Wtl+WPr+WIhuWIq+iuvue9ru+8jOabtOaUueS8mueri+WNs+W6lOeUqOW5tuS/neeVmeOAglxuICAgICAgICAgIDwvcD5cbiAgICAgICAgPC9kaXY+XG4gICAgICAgIDxkaXYgY2xhc3NOYW1lPVwibXQtMyBkaXZpZGUteSBkaXZpZGUtYm9yZGVyXCI+XG4gICAgICAgICAgPEZvbnRTZWxlY3RSb3dcbiAgICAgICAgICAgIGxhYmVsPVwiVUkg5a2X5L2TXCJcbiAgICAgICAgICAgIHZhbHVlPXt1aUZvbnR9XG4gICAgICAgICAgICBvcHRpb25zPXtVSV9GT05UX09QVElPTlN9XG4gICAgICAgICAgICBvblZhbHVlQ2hhbmdlPXtzZXRVaUZvbnR9XG4gICAgICAgICAgLz5cbiAgICAgICAgICA8Rm9udFNlbGVjdFJvd1xuICAgICAgICAgICAgbGFiZWw9XCLku6PnoIHlrZfkvZNcIlxuICAgICAgICAgICAgdmFsdWU9e2NvZGVGb250fVxuICAgICAgICAgICAgb3B0aW9ucz17Q09ERV9GT05UX09QVElPTlN9XG4gICAgICAgICAgICBvblZhbHVlQ2hhbmdlPXtzZXRDb2RlRm9udH1cbiAgICAgICAgICAvPlxuICAgICAgICA8L2Rpdj5cbiAgICAgIDwvZGl2PlxuICAgIDwvc2VjdGlvbj5cbiAgKTtcbn1cbiJdfQ==