import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/ThreadModelSelectorMenu.tsx");const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport7_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { ToggleGroup } from "/node_modules/.vite/deps/@base-ui_react_toggle-group.js?v=b5bfd448";
import { Toggle } from "/node_modules/.vite/deps/@base-ui_react_toggle.js?v=33755b91";
import { ModelSelector } from "/src/components/assistant-ui/model-selector.tsx";
import { DeepSeekLogo, OpenAILogo } from "/src/components/assistant-ui/logos.tsx";
import { cn } from "/src/lib/utils.ts";
import { MODEL_OPTIONS } from "/src/assistant/modelCatalog.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadModelSelectorMenu.tsx";
import __vite__cjsImport7_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
const PROVIDERS = {
	openai: {
		name: "OpenAI",
		icon: /* @__PURE__ */ _jsxDEV(OpenAILogo, { "data-provider-logo": "openai" }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 24,
			columnNumber: 11
		}, this)
	},
	deepseek: {
		name: "DeepSeek",
		icon: /* @__PURE__ */ _jsxDEV(DeepSeekLogo, { "data-provider-logo": "deepseek" }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 28,
			columnNumber: 11
		}, this)
	}
};
const PROVIDER_ORDER = ["openai", "deepseek"];
function providerOf(modelId) {
	return modelId.startsWith("openai:") ? "openai" : "deepseek";
}
const MODEL_SELECTOR_MODELS = MODEL_OPTIONS.map(_c = (model) => {
	const provider = providerOf(model.id);
	return {
		...model,
		icon: PROVIDERS[provider].icon,
		keywords: [PROVIDERS[provider].name]
	};
});
_c2 = MODEL_SELECTOR_MODELS;
const MODEL_GROUPS = PROVIDER_ORDER.map(_c3 = (provider) => ({
	provider,
	name: PROVIDERS[provider].name,
	models: MODEL_SELECTOR_MODELS.filter((model) => providerOf(model.id) === provider)
}));
_c4 = MODEL_GROUPS;
export function ThreadModelSelectorMenu({ value, effort, disabled = false, onValueChange, onEffortChange }) {
	_s();
	const [providerFilter, setProviderFilter] = useState(new Set());
	const visibleGroups = MODEL_GROUPS.filter(({ provider }) => providerFilter.size === 0 || providerFilter.has(provider));
	const handleFilterKeyDown = (event) => {
		if (event.key === "Enter" || event.key === "Home" || event.key === "End") {
			event.stopPropagation();
		}
		if (event.key === "ArrowUp" || event.key === "ArrowDown") {
			event.currentTarget.closest("[cmdk-root]")?.querySelector("[cmdk-input]")?.focus();
		}
	};
	return /* @__PURE__ */ _jsxDEV(ModelSelector.Root, {
		models: MODEL_SELECTOR_MODELS,
		value,
		onValueChange,
		effort,
		onEffortChange,
		children: [/* @__PURE__ */ _jsxDEV(ModelSelector.Trigger, {
			disabled,
			size: "sm",
			className: "min-w-0 max-w-[min(14rem,100%)]"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 104,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV(ModelSelector.Content, {
			align: "end",
			children: [
				/* @__PURE__ */ _jsxDEV(ModelSelector.Search, { placeholder: "Search models..." }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 110,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV(ToggleGroup, {
					multiple: true,
					value: [...providerFilter],
					onValueChange: (next) => setProviderFilter(new Set(next)),
					"aria-label": "Filter by provider",
					className: "flex flex-wrap gap-1 border-b px-3 py-2",
					onKeyDown: handleFilterKeyDown,
					children: PROVIDER_ORDER.map((provider) => /* @__PURE__ */ _jsxDEV(Toggle, {
						value: provider,
						className: cn("rounded-full border px-2 py-0.5 text-xs transition-colors", "text-muted-foreground hover:text-foreground", "data-pressed:bg-accent data-pressed:text-accent-foreground data-pressed:border-transparent"),
						children: PROVIDERS[provider].name
					}, provider, false, {
						fileName: _jsxFileName,
						lineNumber: 122,
						columnNumber: 13
					}, this))
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 111,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV(ModelSelector.List, { children: [/* @__PURE__ */ _jsxDEV(ModelSelector.Empty, {}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 136,
					columnNumber: 11
				}, this), visibleGroups.map(({ provider, name, models }) => /* @__PURE__ */ _jsxDEV(ModelSelector.Group, {
					heading: name,
					children: models.map((model) => /* @__PURE__ */ _jsxDEV(ModelSelector.Item, { model }, model.id, false, {
						fileName: _jsxFileName,
						lineNumber: 140,
						columnNumber: 17
					}, this))
				}, provider, false, {
					fileName: _jsxFileName,
					lineNumber: 138,
					columnNumber: 13
				}, this))] }, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 135,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV(ModelSelector.Effort, { label: "Thinking" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 145,
					columnNumber: 9
				}, this)
			]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 109,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 97,
		columnNumber: 5
	}, this);
}
_s(ThreadModelSelectorMenu, "IBXtSY/N08On/usVWg52wthIGZc=");
_c5 = ThreadModelSelectorMenu;
var _c, _c2, _c3, _c4, _c5;
$RefreshReg$(_c, "MODEL_SELECTOR_MODELS$MODEL_OPTIONS.map");
$RefreshReg$(_c2, "MODEL_SELECTOR_MODELS");
$RefreshReg$(_c3, "MODEL_GROUPS$PROVIDER_ORDER.map");
$RefreshReg$(_c4, "MODEL_GROUPS");
$RefreshReg$(_c5, "ThreadModelSelectorMenu");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/ThreadModelSelectorMenu.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadModelSelectorMenu.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadModelSelectorMenu.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadModelSelectorMenu.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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IjpbXSwic291cmNlcyI6WyJUaHJlYWRNb2RlbFNlbGVjdG9yTWVudS50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHsgdXNlU3RhdGUsIHR5cGUgS2V5Ym9hcmRFdmVudCwgdHlwZSBSZWFjdE5vZGUgfSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB7IFRvZ2dsZUdyb3VwIH0gZnJvbSBcIkBiYXNlLXVpL3JlYWN0L3RvZ2dsZS1ncm91cFwiO1xuaW1wb3J0IHsgVG9nZ2xlIH0gZnJvbSBcIkBiYXNlLXVpL3JlYWN0L3RvZ2dsZVwiO1xuaW1wb3J0IHtcbiAgTW9kZWxTZWxlY3RvcixcbiAgdHlwZSBNb2RlbE9wdGlvbixcbn0gZnJvbSBcIkAvY29tcG9uZW50cy9hc3Npc3RhbnQtdWkvbW9kZWwtc2VsZWN0b3JcIjtcbmltcG9ydCB7XG4gIERlZXBTZWVrTG9nbyxcbiAgT3BlbkFJTG9nbyxcbn0gZnJvbSBcIkAvY29tcG9uZW50cy9hc3Npc3RhbnQtdWkvbG9nb3NcIjtcbmltcG9ydCB7IGNuIH0gZnJvbSBcIkAvbGliL3V0aWxzXCI7XG5pbXBvcnQge1xuICBNT0RFTF9PUFRJT05TLFxuICB0eXBlIE1vZGVsSWQsXG4gIHR5cGUgUmVhc29uaW5nRWZmb3J0LFxufSBmcm9tIFwiLi9tb2RlbENhdGFsb2dcIjtcblxudHlwZSBNb2RlbFByb3ZpZGVyID0gXCJvcGVuYWlcIiB8IFwiZGVlcHNlZWtcIjtcblxuY29uc3QgUFJPVklERVJTOiBSZWNvcmQ8TW9kZWxQcm92aWRlciwgeyBuYW1lOiBzdHJpbmc7IGljb246IFJlYWN0Tm9kZSB9PiA9IHtcbiAgb3BlbmFpOiB7XG4gICAgbmFtZTogXCJPcGVuQUlcIixcbiAgICBpY29uOiA8T3BlbkFJTG9nbyBkYXRhLXByb3ZpZGVyLWxvZ289XCJvcGVuYWlcIiAvPixcbiAgfSxcbiAgZGVlcHNlZWs6IHtcbiAgICBuYW1lOiBcIkRlZXBTZWVrXCIsXG4gICAgaWNvbjogPERlZXBTZWVrTG9nbyBkYXRhLXByb3ZpZGVyLWxvZ289XCJkZWVwc2Vla1wiIC8+LFxuICB9LFxufTtcblxuY29uc3QgUFJPVklERVJfT1JERVI6IHJlYWRvbmx5IE1vZGVsUHJvdmlkZXJbXSA9IFtcIm9wZW5haVwiLCBcImRlZXBzZWVrXCJdO1xuXG5mdW5jdGlvbiBwcm92aWRlck9mKG1vZGVsSWQ6IE1vZGVsSWQpOiBNb2RlbFByb3ZpZGVyIHtcbiAgcmV0dXJuIG1vZGVsSWQuc3RhcnRzV2l0aChcIm9wZW5haTpcIikgPyBcIm9wZW5haVwiIDogXCJkZWVwc2Vla1wiO1xufVxuXG5jb25zdCBNT0RFTF9TRUxFQ1RPUl9NT0RFTFM6IHJlYWRvbmx5IE1vZGVsT3B0aW9uW10gPSBNT0RFTF9PUFRJT05TLm1hcChcbiAgKG1vZGVsKSA9PiB7XG4gICAgY29uc3QgcHJvdmlkZXIgPSBwcm92aWRlck9mKG1vZGVsLmlkKTtcbiAgICByZXR1cm4ge1xuICAgICAgLi4ubW9kZWwsXG4gICAgICBpY29uOiBQUk9WSURFUlNbcHJvdmlkZXJdLmljb24sXG4gICAgICBrZXl3b3JkczogW1BST1ZJREVSU1twcm92aWRlcl0ubmFtZV0sXG4gICAgfTtcbiAgfSxcbik7XG5cbmNvbnN0IE1PREVMX0dST1VQUyA9IFBST1ZJREVSX09SREVSLm1hcCgocHJvdmlkZXIpID0+ICh7XG4gIHByb3ZpZGVyLFxuICBuYW1lOiBQUk9WSURFUlNbcHJvdmlkZXJdLm5hbWUsXG4gIG1vZGVsczogTU9ERUxfU0VMRUNUT1JfTU9ERUxTLmZpbHRlcihcbiAgICAobW9kZWwpID0+IHByb3ZpZGVyT2YobW9kZWwuaWQgYXMgTW9kZWxJZCkgPT09IHByb3ZpZGVyLFxuICApLFxufSkpO1xuXG5leHBvcnQgdHlwZSBUaHJlYWRNb2RlbFNlbGVjdG9yTWVudVByb3BzID0ge1xuICB2YWx1ZTogTW9kZWxJZDtcbiAgZWZmb3J0OiBSZWFzb25pbmdFZmZvcnQ7XG4gIGRpc2FibGVkPzogYm9vbGVhbjtcbiAgb25WYWx1ZUNoYW5nZSh2YWx1ZTogc3RyaW5nKTogdm9pZDtcbiAgb25FZmZvcnRDaGFuZ2UoZWZmb3J0OiBzdHJpbmcpOiB2b2lkO1xufTtcblxuZXhwb3J0IGZ1bmN0aW9uIFRocmVhZE1vZGVsU2VsZWN0b3JNZW51KHtcbiAgdmFsdWUsXG4gIGVmZm9ydCxcbiAgZGlzYWJsZWQgPSBmYWxzZSxcbiAgb25WYWx1ZUNoYW5nZSxcbiAgb25FZmZvcnRDaGFuZ2UsXG59OiBUaHJlYWRNb2RlbFNlbGVjdG9yTWVudVByb3BzKSB7XG4gIGNvbnN0IFtwcm92aWRlckZpbHRlciwgc2V0UHJvdmlkZXJGaWx0ZXJdID0gdXNlU3RhdGU8UmVhZG9ubHlTZXQ8TW9kZWxQcm92aWRlcj4+KFxuICAgIG5ldyBTZXQoKSxcbiAgKTtcbiAgY29uc3QgdmlzaWJsZUdyb3VwcyA9IE1PREVMX0dST1VQUy5maWx0ZXIoXG4gICAgKHsgcHJvdmlkZXIgfSkgPT5cbiAgICAgIHByb3ZpZGVyRmlsdGVyLnNpemUgPT09IDAgfHwgcHJvdmlkZXJGaWx0ZXIuaGFzKHByb3ZpZGVyKSxcbiAgKTtcblxuICBjb25zdCBoYW5kbGVGaWx0ZXJLZXlEb3duID0gKGV2ZW50OiBLZXlib2FyZEV2ZW50PEhUTUxEaXZFbGVtZW50PikgPT4ge1xuICAgIGlmIChcbiAgICAgIGV2ZW50LmtleSA9PT0gXCJFbnRlclwiIHx8XG4gICAgICBldmVudC5rZXkgPT09IFwiSG9tZVwiIHx8XG4gICAgICBldmVudC5rZXkgPT09IFwiRW5kXCJcbiAgICApIHtcbiAgICAgIGV2ZW50LnN0b3BQcm9wYWdhdGlvbigpO1xuICAgIH1cbiAgICBpZiAoZXZlbnQua2V5ID09PSBcIkFycm93VXBcIiB8fCBldmVudC5rZXkgPT09IFwiQXJyb3dEb3duXCIpIHtcbiAgICAgIGV2ZW50LmN1cnJlbnRUYXJnZXRcbiAgICAgICAgLmNsb3Nlc3QoXCJbY21kay1yb290XVwiKVxuICAgICAgICA/LnF1ZXJ5U2VsZWN0b3I8SFRNTElucHV0RWxlbWVudD4oXCJbY21kay1pbnB1dF1cIilcbiAgICAgICAgPy5mb2N1cygpO1xuICAgIH1cbiAgfTtcblxuICByZXR1cm4gKFxuICAgIDxNb2RlbFNlbGVjdG9yLlJvb3RcbiAgICAgIG1vZGVscz17TU9ERUxfU0VMRUNUT1JfTU9ERUxTfVxuICAgICAgdmFsdWU9e3ZhbHVlfVxuICAgICAgb25WYWx1ZUNoYW5nZT17b25WYWx1ZUNoYW5nZX1cbiAgICAgIGVmZm9ydD17ZWZmb3J0fVxuICAgICAgb25FZmZvcnRDaGFuZ2U9e29uRWZmb3J0Q2hhbmdlfVxuICAgID5cbiAgICAgIDxNb2RlbFNlbGVjdG9yLlRyaWdnZXJcbiAgICAgICAgZGlzYWJsZWQ9e2Rpc2FibGVkfVxuICAgICAgICBzaXplPVwic21cIlxuICAgICAgICBjbGFzc05hbWU9XCJtaW4tdy0wIG1heC13LVttaW4oMTRyZW0sMTAwJSldXCJcbiAgICAgIC8+XG4gICAgICA8TW9kZWxTZWxlY3Rvci5Db250ZW50IGFsaWduPVwiZW5kXCI+XG4gICAgICAgIDxNb2RlbFNlbGVjdG9yLlNlYXJjaCBwbGFjZWhvbGRlcj1cIlNlYXJjaCBtb2RlbHMuLi5cIiAvPlxuICAgICAgICA8VG9nZ2xlR3JvdXBcbiAgICAgICAgICBtdWx0aXBsZVxuICAgICAgICAgIHZhbHVlPXtbLi4ucHJvdmlkZXJGaWx0ZXJdfVxuICAgICAgICAgIG9uVmFsdWVDaGFuZ2U9eyhuZXh0KSA9PlxuICAgICAgICAgICAgc2V0UHJvdmlkZXJGaWx0ZXIobmV3IFNldChuZXh0IGFzIE1vZGVsUHJvdmlkZXJbXSkpXG4gICAgICAgICAgfVxuICAgICAgICAgIGFyaWEtbGFiZWw9XCJGaWx0ZXIgYnkgcHJvdmlkZXJcIlxuICAgICAgICAgIGNsYXNzTmFtZT1cImZsZXggZmxleC13cmFwIGdhcC0xIGJvcmRlci1iIHB4LTMgcHktMlwiXG4gICAgICAgICAgb25LZXlEb3duPXtoYW5kbGVGaWx0ZXJLZXlEb3dufVxuICAgICAgICA+XG4gICAgICAgICAge1BST1ZJREVSX09SREVSLm1hcCgocHJvdmlkZXIpID0+IChcbiAgICAgICAgICAgIDxUb2dnbGVcbiAgICAgICAgICAgICAga2V5PXtwcm92aWRlcn1cbiAgICAgICAgICAgICAgdmFsdWU9e3Byb3ZpZGVyfVxuICAgICAgICAgICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICAgICAgICAgIFwicm91bmRlZC1mdWxsIGJvcmRlciBweC0yIHB5LTAuNSB0ZXh0LXhzIHRyYW5zaXRpb24tY29sb3JzXCIsXG4gICAgICAgICAgICAgICAgXCJ0ZXh0LW11dGVkLWZvcmVncm91bmQgaG92ZXI6dGV4dC1mb3JlZ3JvdW5kXCIsXG4gICAgICAgICAgICAgICAgXCJkYXRhLXByZXNzZWQ6YmctYWNjZW50IGRhdGEtcHJlc3NlZDp0ZXh0LWFjY2VudC1mb3JlZ3JvdW5kIGRhdGEtcHJlc3NlZDpib3JkZXItdHJhbnNwYXJlbnRcIixcbiAgICAgICAgICAgICAgKX1cbiAgICAgICAgICAgID5cbiAgICAgICAgICAgICAge1BST1ZJREVSU1twcm92aWRlcl0ubmFtZX1cbiAgICAgICAgICAgIDwvVG9nZ2xlPlxuICAgICAgICAgICkpfVxuICAgICAgICA8L1RvZ2dsZUdyb3VwPlxuICAgICAgICA8TW9kZWxTZWxlY3Rvci5MaXN0PlxuICAgICAgICAgIDxNb2RlbFNlbGVjdG9yLkVtcHR5IC8+XG4gICAgICAgICAge3Zpc2libGVHcm91cHMubWFwKCh7IHByb3ZpZGVyLCBuYW1lLCBtb2RlbHMgfSkgPT4gKFxuICAgICAgICAgICAgPE1vZGVsU2VsZWN0b3IuR3JvdXAga2V5PXtwcm92aWRlcn0gaGVhZGluZz17bmFtZX0+XG4gICAgICAgICAgICAgIHttb2RlbHMubWFwKChtb2RlbCkgPT4gKFxuICAgICAgICAgICAgICAgIDxNb2RlbFNlbGVjdG9yLkl0ZW0ga2V5PXttb2RlbC5pZH0gbW9kZWw9e21vZGVsfSAvPlxuICAgICAgICAgICAgICApKX1cbiAgICAgICAgICAgIDwvTW9kZWxTZWxlY3Rvci5Hcm91cD5cbiAgICAgICAgICApKX1cbiAgICAgICAgPC9Nb2RlbFNlbGVjdG9yLkxpc3Q+XG4gICAgICAgIDxNb2RlbFNlbGVjdG9yLkVmZm9ydCBsYWJlbD1cIlRoaW5raW5nXCIgLz5cbiAgICAgIDwvTW9kZWxTZWxlY3Rvci5Db250ZW50PlxuICAgIDwvTW9kZWxTZWxlY3Rvci5Sb290PlxuICApO1xufVxuIl19