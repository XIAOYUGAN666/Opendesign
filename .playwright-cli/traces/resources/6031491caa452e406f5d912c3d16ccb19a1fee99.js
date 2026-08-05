import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/shell/PrimarySidebar.tsx");const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport8_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { ThreadListPrimitive } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { ThreadList } from "/src/components/assistant-ui/thread-list.tsx?t=1785498657891";
import { Button, buttonVariants } from "/src/components/ui/button.tsx";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "/src/components/ui/collapsible.tsx";
import { cn } from "/src/lib/utils.ts";
import { useAppNavigation } from "/src/navigation/AppNavigation.tsx";
import { ChevronDownIcon, HistoryIcon, OrbitIcon, PlusIcon, SettingsIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/shell/PrimarySidebar.tsx";
import __vite__cjsImport8_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
const primaryNavButtonClass = "grid h-8 w-full grid-cols-[1.25rem_minmax(0,1fr)_auto] items-center gap-2 rounded-md px-2.5 text-left text-sm font-normal";
export function PrimarySidebar({ settingsOpen, onOpenSettings, settingsButtonRef }) {
	_s();
	const navigation = useAppNavigation();
	const [historyOpen, setHistoryOpen] = useState(true);
	return /* @__PURE__ */ _jsxDEV("nav", {
		"aria-label": "主导航",
		className: "primary-sidebar flex h-full min-h-0 w-[var(--primary-sidebar-width)] shrink-0 flex-col overflow-hidden border-r bg-chrome text-chrome-foreground",
		children: [/* @__PURE__ */ _jsxDEV("div", {
			className: "flex min-h-0 flex-1 flex-col gap-1 p-2",
			children: [
				/* @__PURE__ */ _jsxDEV(ThreadListPrimitive.New, {
					type: "button",
					className: cn(buttonVariants({ variant: "ghost" }), primaryNavButtonClass),
					onClick: () => navigation.openChat(),
					children: [/* @__PURE__ */ _jsxDEV("span", {
						className: "flex size-5 items-center justify-center rounded-full bg-muted/80 text-foreground shadow-sm ring-1 ring-foreground/5",
						children: /* @__PURE__ */ _jsxDEV(PlusIcon, {
							className: "size-3.5",
							"aria-hidden": "true"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 52,
							columnNumber: 13
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 51,
						columnNumber: 11
					}, this), /* @__PURE__ */ _jsxDEV("span", {
						className: "truncate",
						children: "新建任务"
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 54,
						columnNumber: 11
					}, this)]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 43,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV(Button, {
					type: "button",
					variant: "ghost",
					"aria-current": navigation.location.surface === "plugins" ? "page" : undefined,
					className: cn(primaryNavButtonClass, navigation.location.surface === "plugins" && "bg-muted"),
					onClick: () => navigation.openPlugin(),
					children: [/* @__PURE__ */ _jsxDEV("span", {
						className: "flex size-5 items-center justify-center",
						children: /* @__PURE__ */ _jsxDEV(OrbitIcon, {
							className: "size-4",
							"aria-hidden": "true"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 69,
							columnNumber: 13
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 68,
						columnNumber: 11
					}, this), /* @__PURE__ */ _jsxDEV("span", {
						className: "truncate",
						children: "连接器"
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 71,
						columnNumber: 11
					}, this)]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 56,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV(Collapsible, {
					open: historyOpen,
					onOpenChange: setHistoryOpen,
					className: "flex min-h-0 flex-1 flex-col",
					children: [/* @__PURE__ */ _jsxDEV(CollapsibleTrigger, {
						render: /* @__PURE__ */ _jsxDEV(Button, {
							type: "button",
							variant: "ghost",
							"aria-expanded": historyOpen,
							className: primaryNavButtonClass
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 81,
							columnNumber: 15
						}, this),
						children: [
							/* @__PURE__ */ _jsxDEV("span", {
								className: "flex size-5 items-center justify-center",
								children: /* @__PURE__ */ _jsxDEV(HistoryIcon, {
									className: "size-4",
									"aria-hidden": "true"
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 90,
									columnNumber: 15
								}, this)
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 89,
								columnNumber: 13
							}, this),
							/* @__PURE__ */ _jsxDEV("span", {
								className: "truncate",
								children: "历史记录"
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 92,
								columnNumber: 13
							}, this),
							/* @__PURE__ */ _jsxDEV(ChevronDownIcon, { className: cn("size-3.5 transition-transform", !historyOpen && "-rotate-90") }, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 93,
								columnNumber: 13
							}, this)
						]
					}, void 0, true, {
						fileName: _jsxFileName,
						lineNumber: 79,
						columnNumber: 11
					}, this), historyOpen ? /* @__PURE__ */ _jsxDEV(CollapsibleContent, {
						className: "min-h-0 flex-1 overflow-y-auto",
						children: /* @__PURE__ */ _jsxDEV(ThreadList, { onSelectThread: () => navigation.openChat() }, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 102,
							columnNumber: 15
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 101,
						columnNumber: 13
					}, this) : null]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 74,
					columnNumber: 9
				}, this)
			]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 42,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("div", {
			className: "shrink-0 border-t p-2",
			children: /* @__PURE__ */ _jsxDEV(Button, {
				ref: settingsButtonRef,
				type: "button",
				variant: "ghost",
				"aria-expanded": settingsOpen,
				className: "h-8 w-full justify-start gap-2 rounded-md px-2.5 text-sm font-normal",
				onClick: onOpenSettings,
				children: [/* @__PURE__ */ _jsxDEV(SettingsIcon, {
					className: "size-4",
					"aria-hidden": "true"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 117,
					columnNumber: 11
				}, this), "设置"]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 109,
				columnNumber: 9
			}, this)
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 108,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 38,
		columnNumber: 5
	}, this);
}
_s(PrimarySidebar, "Qn1Wp4SlOGQtLJwa8TR8puHYD/w=", false, function() {
	return [useAppNavigation];
});
_c = PrimarySidebar;
var _c;
$RefreshReg$(_c, "PrimarySidebar");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/shell/PrimarySidebar.tsx?t=1785498657891";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/shell/PrimarySidebar.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/shell/PrimarySidebar.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/shell/PrimarySidebar.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxnQkFBZ0M7QUFDekMsU0FBUywyQkFBMkI7QUFDcEMsU0FBUyxrQkFBa0I7QUFDM0IsU0FBUyxRQUFRLHNCQUFzQjtBQUN2QyxTQUNFLGFBQ0Esb0JBQ0EsMEJBQ0s7QUFDUCxTQUFTLFVBQVU7QUFDbkIsU0FBUyx3QkFBd0I7QUFDakMsU0FDRSxpQkFDQSxhQUNBLFdBQ0EsVUFDQSxvQkFDSzs7OztBQUVQLE1BQU0sd0JBQ0o7QUFRRixPQUFPLFNBQVMsZUFBZSxFQUM3QixjQUNBLGdCQUNBLHFCQUNzQjs7Q0FDdEIsTUFBTSxhQUFhLGlCQUFpQjtDQUNwQyxNQUFNLENBQUMsYUFBYSxrQkFBa0IsU0FBUyxJQUFJO0NBRW5ELE9BQ0Usd0JBQUMsT0FBRDtFQUNFLGNBQVc7RUFDWCxXQUFVO1lBRlosQ0FJRSx3QkFBQyxPQUFEO0dBQUssV0FBVTthQUFmO0lBQ0Usd0JBQUMsb0JBQW9CLEtBQXJCO0tBQ0UsTUFBSztLQUNMLFdBQVcsR0FDVCxlQUFlLEVBQUUsU0FBUyxRQUFRLENBQUMsR0FDbkMscUJBQ0Y7S0FDQSxlQUFlLFdBQVcsU0FBUztlQU5yQyxDQVFFLHdCQUFDLFFBQUQ7TUFBTSxXQUFVO2dCQUNkLHdCQUFDLFVBQUQ7T0FBVSxXQUFVO09BQVcsZUFBWTtNQUFROzs7OztLQUMvQzs7OztlQUNOLHdCQUFDLFFBQUQ7TUFBTSxXQUFVO2dCQUFXO0tBQVU7Ozs7YUFDZDs7Ozs7O0lBQ3pCLHdCQUFDLFFBQUQ7S0FDRSxNQUFLO0tBQ0wsU0FBUTtLQUNSLGdCQUNFLFdBQVcsU0FBUyxZQUFZLFlBQVksU0FBUztLQUV2RCxXQUFXLEdBQ1QsdUJBQ0EsV0FBVyxTQUFTLFlBQVksYUFBYSxVQUMvQztLQUNBLGVBQWUsV0FBVyxXQUFXO2VBVnZDLENBWUUsd0JBQUMsUUFBRDtNQUFNLFdBQVU7Z0JBQ2Qsd0JBQUMsV0FBRDtPQUFXLFdBQVU7T0FBUyxlQUFZO01BQVE7Ozs7O0tBQzlDOzs7O2VBQ04sd0JBQUMsUUFBRDtNQUFNLFdBQVU7Z0JBQVc7S0FBUzs7OzthQUM5Qjs7Ozs7O0lBRVIsd0JBQUMsYUFBRDtLQUNFLE1BQU07S0FDTixjQUFjO0tBQ2QsV0FBVTtlQUhaLENBS0Usd0JBQUMsb0JBQUQ7TUFDRSxRQUNFLHdCQUFDLFFBQUQ7T0FDRSxNQUFLO09BQ0wsU0FBUTtPQUNSLGlCQUFlO09BQ2YsV0FBVztNQUNaOzs7OztnQkFQTDtPQVVFLHdCQUFDLFFBQUQ7UUFBTSxXQUFVO2tCQUNkLHdCQUFDLGFBQUQ7U0FBYSxXQUFVO1NBQVMsZUFBWTtRQUFROzs7OztPQUNoRDs7Ozs7T0FDTix3QkFBQyxRQUFEO1FBQU0sV0FBVTtrQkFBVztPQUFVOzs7OztPQUNyQyx3QkFBQyxpQkFBRCxFQUNFLFdBQVcsR0FDVCxpQ0FDQSxDQUFDLGVBQWUsWUFDbEIsRUFDRDs7Ozs7TUFDaUI7Ozs7O2VBQ25CLGNBQ0Msd0JBQUMsb0JBQUQ7TUFBb0IsV0FBVTtnQkFDNUIsd0JBQUMsWUFBRCxFQUFZLHNCQUFzQixXQUFXLFNBQVMsRUFBSTs7Ozs7S0FDeEM7Ozs7Z0JBQ2xCLElBQ087Ozs7OztHQUNWOzs7OztZQUVMLHdCQUFDLE9BQUQ7R0FBSyxXQUFVO2FBQ2Isd0JBQUMsUUFBRDtJQUNFLEtBQUs7SUFDTCxNQUFLO0lBQ0wsU0FBUTtJQUNSLGlCQUFlO0lBQ2YsV0FBVTtJQUNWLFNBQVM7Y0FOWCxDQVFFLHdCQUFDLGNBQUQ7S0FBYyxXQUFVO0tBQVMsZUFBWTtJQUFROzs7O2NBQUMsSUFFaEQ7Ozs7OztFQUNMOzs7O1VBQ0Y7Ozs7OztBQUVUIiwibmFtZXMiOltdLCJzb3VyY2VzIjpbIlByaW1hcnlTaWRlYmFyLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyB1c2VTdGF0ZSwgdHlwZSBSZWZPYmplY3QgfSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB7IFRocmVhZExpc3RQcmltaXRpdmUgfSBmcm9tIFwiQGFzc2lzdGFudC11aS9yZWFjdFwiO1xuaW1wb3J0IHsgVGhyZWFkTGlzdCB9IGZyb20gXCJAL2NvbXBvbmVudHMvYXNzaXN0YW50LXVpL3RocmVhZC1saXN0XCI7XG5pbXBvcnQgeyBCdXR0b24sIGJ1dHRvblZhcmlhbnRzIH0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9idXR0b25cIjtcbmltcG9ydCB7XG4gIENvbGxhcHNpYmxlLFxuICBDb2xsYXBzaWJsZUNvbnRlbnQsXG4gIENvbGxhcHNpYmxlVHJpZ2dlcixcbn0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9jb2xsYXBzaWJsZVwiO1xuaW1wb3J0IHsgY24gfSBmcm9tIFwiQC9saWIvdXRpbHNcIjtcbmltcG9ydCB7IHVzZUFwcE5hdmlnYXRpb24gfSBmcm9tIFwiQC9uYXZpZ2F0aW9uL0FwcE5hdmlnYXRpb25cIjtcbmltcG9ydCB7XG4gIENoZXZyb25Eb3duSWNvbixcbiAgSGlzdG9yeUljb24sXG4gIE9yYml0SWNvbixcbiAgUGx1c0ljb24sXG4gIFNldHRpbmdzSWNvbixcbn0gZnJvbSBcImx1Y2lkZS1yZWFjdFwiO1xuXG5jb25zdCBwcmltYXJ5TmF2QnV0dG9uQ2xhc3MgPVxuICBcImdyaWQgaC04IHctZnVsbCBncmlkLWNvbHMtWzEuMjVyZW1fbWlubWF4KDAsMWZyKV9hdXRvXSBpdGVtcy1jZW50ZXIgZ2FwLTIgcm91bmRlZC1tZCBweC0yLjUgdGV4dC1sZWZ0IHRleHQtc20gZm9udC1ub3JtYWxcIjtcblxudHlwZSBQcmltYXJ5U2lkZWJhclByb3BzID0ge1xuICBzZXR0aW5nc09wZW46IGJvb2xlYW47XG4gIG9uT3BlblNldHRpbmdzOiAoKSA9PiB2b2lkO1xuICBzZXR0aW5nc0J1dHRvblJlZjogUmVmT2JqZWN0PEhUTUxCdXR0b25FbGVtZW50IHwgbnVsbD47XG59O1xuXG5leHBvcnQgZnVuY3Rpb24gUHJpbWFyeVNpZGViYXIoe1xuICBzZXR0aW5nc09wZW4sXG4gIG9uT3BlblNldHRpbmdzLFxuICBzZXR0aW5nc0J1dHRvblJlZixcbn06IFByaW1hcnlTaWRlYmFyUHJvcHMpIHtcbiAgY29uc3QgbmF2aWdhdGlvbiA9IHVzZUFwcE5hdmlnYXRpb24oKTtcbiAgY29uc3QgW2hpc3RvcnlPcGVuLCBzZXRIaXN0b3J5T3Blbl0gPSB1c2VTdGF0ZSh0cnVlKTtcblxuICByZXR1cm4gKFxuICAgIDxuYXZcbiAgICAgIGFyaWEtbGFiZWw9XCLkuLvlr7zoiKpcIlxuICAgICAgY2xhc3NOYW1lPVwicHJpbWFyeS1zaWRlYmFyIGZsZXggaC1mdWxsIG1pbi1oLTAgdy1bdmFyKC0tcHJpbWFyeS1zaWRlYmFyLXdpZHRoKV0gc2hyaW5rLTAgZmxleC1jb2wgb3ZlcmZsb3ctaGlkZGVuIGJvcmRlci1yIGJnLWNocm9tZSB0ZXh0LWNocm9tZS1mb3JlZ3JvdW5kXCJcbiAgICA+XG4gICAgICA8ZGl2IGNsYXNzTmFtZT1cImZsZXggbWluLWgtMCBmbGV4LTEgZmxleC1jb2wgZ2FwLTEgcC0yXCI+XG4gICAgICAgIDxUaHJlYWRMaXN0UHJpbWl0aXZlLk5ld1xuICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgICBidXR0b25WYXJpYW50cyh7IHZhcmlhbnQ6IFwiZ2hvc3RcIiB9KSxcbiAgICAgICAgICAgIHByaW1hcnlOYXZCdXR0b25DbGFzcyxcbiAgICAgICAgICApfVxuICAgICAgICAgIG9uQ2xpY2s9eygpID0+IG5hdmlnYXRpb24ub3BlbkNoYXQoKX1cbiAgICAgICAgPlxuICAgICAgICAgIDxzcGFuIGNsYXNzTmFtZT1cImZsZXggc2l6ZS01IGl0ZW1zLWNlbnRlciBqdXN0aWZ5LWNlbnRlciByb3VuZGVkLWZ1bGwgYmctbXV0ZWQvODAgdGV4dC1mb3JlZ3JvdW5kIHNoYWRvdy1zbSByaW5nLTEgcmluZy1mb3JlZ3JvdW5kLzVcIj5cbiAgICAgICAgICAgIDxQbHVzSWNvbiBjbGFzc05hbWU9XCJzaXplLTMuNVwiIGFyaWEtaGlkZGVuPVwidHJ1ZVwiIC8+XG4gICAgICAgICAgPC9zcGFuPlxuICAgICAgICAgIDxzcGFuIGNsYXNzTmFtZT1cInRydW5jYXRlXCI+5paw5bu65Lu75YqhPC9zcGFuPlxuICAgICAgICA8L1RocmVhZExpc3RQcmltaXRpdmUuTmV3PlxuICAgICAgICA8QnV0dG9uXG4gICAgICAgICAgdHlwZT1cImJ1dHRvblwiXG4gICAgICAgICAgdmFyaWFudD1cImdob3N0XCJcbiAgICAgICAgICBhcmlhLWN1cnJlbnQ9e1xuICAgICAgICAgICAgbmF2aWdhdGlvbi5sb2NhdGlvbi5zdXJmYWNlID09PSBcInBsdWdpbnNcIiA/IFwicGFnZVwiIDogdW5kZWZpbmVkXG4gICAgICAgICAgfVxuICAgICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgICBwcmltYXJ5TmF2QnV0dG9uQ2xhc3MsXG4gICAgICAgICAgICBuYXZpZ2F0aW9uLmxvY2F0aW9uLnN1cmZhY2UgPT09IFwicGx1Z2luc1wiICYmIFwiYmctbXV0ZWRcIixcbiAgICAgICAgICApfVxuICAgICAgICAgIG9uQ2xpY2s9eygpID0+IG5hdmlnYXRpb24ub3BlblBsdWdpbigpfVxuICAgICAgICA+XG4gICAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwiZmxleCBzaXplLTUgaXRlbXMtY2VudGVyIGp1c3RpZnktY2VudGVyXCI+XG4gICAgICAgICAgICA8T3JiaXRJY29uIGNsYXNzTmFtZT1cInNpemUtNFwiIGFyaWEtaGlkZGVuPVwidHJ1ZVwiIC8+XG4gICAgICAgICAgPC9zcGFuPlxuICAgICAgICAgIDxzcGFuIGNsYXNzTmFtZT1cInRydW5jYXRlXCI+6L+e5o6l5ZmoPC9zcGFuPlxuICAgICAgICA8L0J1dHRvbj5cblxuICAgICAgICA8Q29sbGFwc2libGVcbiAgICAgICAgICBvcGVuPXtoaXN0b3J5T3Blbn1cbiAgICAgICAgICBvbk9wZW5DaGFuZ2U9e3NldEhpc3RvcnlPcGVufVxuICAgICAgICAgIGNsYXNzTmFtZT1cImZsZXggbWluLWgtMCBmbGV4LTEgZmxleC1jb2xcIlxuICAgICAgICA+XG4gICAgICAgICAgPENvbGxhcHNpYmxlVHJpZ2dlclxuICAgICAgICAgICAgcmVuZGVyPXtcbiAgICAgICAgICAgICAgPEJ1dHRvblxuICAgICAgICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgICAgICAgIHZhcmlhbnQ9XCJnaG9zdFwiXG4gICAgICAgICAgICAgICAgYXJpYS1leHBhbmRlZD17aGlzdG9yeU9wZW59XG4gICAgICAgICAgICAgICAgY2xhc3NOYW1lPXtwcmltYXJ5TmF2QnV0dG9uQ2xhc3N9XG4gICAgICAgICAgICAgIC8+XG4gICAgICAgICAgICB9XG4gICAgICAgICAgPlxuICAgICAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwiZmxleCBzaXplLTUgaXRlbXMtY2VudGVyIGp1c3RpZnktY2VudGVyXCI+XG4gICAgICAgICAgICAgIDxIaXN0b3J5SWNvbiBjbGFzc05hbWU9XCJzaXplLTRcIiBhcmlhLWhpZGRlbj1cInRydWVcIiAvPlxuICAgICAgICAgICAgPC9zcGFuPlxuICAgICAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwidHJ1bmNhdGVcIj7ljoblj7LorrDlvZU8L3NwYW4+XG4gICAgICAgICAgICA8Q2hldnJvbkRvd25JY29uXG4gICAgICAgICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgICAgICAgXCJzaXplLTMuNSB0cmFuc2l0aW9uLXRyYW5zZm9ybVwiLFxuICAgICAgICAgICAgICAgICFoaXN0b3J5T3BlbiAmJiBcIi1yb3RhdGUtOTBcIixcbiAgICAgICAgICAgICAgKX1cbiAgICAgICAgICAgIC8+XG4gICAgICAgICAgPC9Db2xsYXBzaWJsZVRyaWdnZXI+XG4gICAgICAgICAge2hpc3RvcnlPcGVuID8gKFxuICAgICAgICAgICAgPENvbGxhcHNpYmxlQ29udGVudCBjbGFzc05hbWU9XCJtaW4taC0wIGZsZXgtMSBvdmVyZmxvdy15LWF1dG9cIj5cbiAgICAgICAgICAgICAgPFRocmVhZExpc3Qgb25TZWxlY3RUaHJlYWQ9eygpID0+IG5hdmlnYXRpb24ub3BlbkNoYXQoKX0gLz5cbiAgICAgICAgICAgIDwvQ29sbGFwc2libGVDb250ZW50PlxuICAgICAgICAgICkgOiBudWxsfVxuICAgICAgICA8L0NvbGxhcHNpYmxlPlxuICAgICAgPC9kaXY+XG5cbiAgICAgIDxkaXYgY2xhc3NOYW1lPVwic2hyaW5rLTAgYm9yZGVyLXQgcC0yXCI+XG4gICAgICAgIDxCdXR0b25cbiAgICAgICAgICByZWY9e3NldHRpbmdzQnV0dG9uUmVmfVxuICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgIHZhcmlhbnQ9XCJnaG9zdFwiXG4gICAgICAgICAgYXJpYS1leHBhbmRlZD17c2V0dGluZ3NPcGVufVxuICAgICAgICAgIGNsYXNzTmFtZT1cImgtOCB3LWZ1bGwganVzdGlmeS1zdGFydCBnYXAtMiByb3VuZGVkLW1kIHB4LTIuNSB0ZXh0LXNtIGZvbnQtbm9ybWFsXCJcbiAgICAgICAgICBvbkNsaWNrPXtvbk9wZW5TZXR0aW5nc31cbiAgICAgICAgPlxuICAgICAgICAgIDxTZXR0aW5nc0ljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgYXJpYS1oaWRkZW49XCJ0cnVlXCIgLz5cbiAgICAgICAgICDorr7nva5cbiAgICAgICAgPC9CdXR0b24+XG4gICAgICA8L2Rpdj5cbiAgICA8L25hdj5cbiAgKTtcbn1cbiJdfQ==