import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/settings/ArchivedThreadsView.tsx");const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport5_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { AuiIf, ThreadListItemPrimitive, ThreadListPrimitive, useAuiState } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { ArchiveRestoreIcon, TrashIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { Button } from "/src/components/ui/button.tsx";
import { useThreadActions } from "/src/components/assistant-ui/thread-action-dialogs.tsx?t=1785498657891";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/settings/ArchivedThreadsView.tsx";
import __vite__cjsImport5_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$();
export function formatArchivedThreadDate(date) {
	if (!date) return "暂无消息";
	return new Intl.DateTimeFormat("zh-CN", {
		day: "numeric",
		hour: "2-digit",
		hour12: false,
		minute: "2-digit",
		month: "long",
		year: "numeric"
	}).format(date);
}
export function ArchivedThreadsView() {
	_s();
	const actions = useThreadActions();
	const archivedThreadIds = useAuiState((state) => state.threads.archivedThreadIds);
	const isLoading = useAuiState((state) => state.threads.isLoading);
	const hasMore = useAuiState((state) => state.threads.hasMore);
	return /* @__PURE__ */ _jsxDEV("section", {
		"aria-labelledby": "archived-tasks-heading",
		className: "mx-auto w-full max-w-[800px] p-6 sm:p-8",
		children: [
			/* @__PURE__ */ _jsxDEV("header", {
				className: "pr-10",
				children: [/* @__PURE__ */ _jsxDEV("h2", {
					id: "archived-tasks-heading",
					className: "text-lg font-semibold tracking-tight",
					children: "已归档任务"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 38,
					columnNumber: 9
				}, this), /* @__PURE__ */ _jsxDEV("p", {
					className: "mt-1 text-sm text-muted-foreground",
					children: "已归档的历史会话会保留在这里，随时可以恢复。"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 41,
					columnNumber: 9
				}, this)]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 37,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(ThreadListPrimitive.Root, {
				className: "mt-6 overflow-hidden rounded-2xl border bg-card",
				children: [
					isLoading ? /* @__PURE__ */ _jsxDEV(ArchivedThreadsSkeleton, {}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 47,
						columnNumber: 22
					}, this) : null,
					!isLoading && archivedThreadIds.length === 0 && !hasMore ? /* @__PURE__ */ _jsxDEV("p", {
						className: "px-5 py-8 text-center text-sm text-muted-foreground",
						children: "暂无已归档任务"
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 49,
						columnNumber: 11
					}, this) : null,
					!isLoading ? /* @__PURE__ */ _jsxDEV(ThreadListPrimitive.Items, {
						archived: true,
						children: () => /* @__PURE__ */ _jsxDEV(ArchivedThreadRow, { actions }, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 55,
							columnNumber: 20
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 54,
						columnNumber: 11
					}, this) : null,
					/* @__PURE__ */ _jsxDEV(AuiIf, {
						condition: (state) => state.threads.hasMore,
						children: /* @__PURE__ */ _jsxDEV("div", {
							className: "border-t p-2",
							children: /* @__PURE__ */ _jsxDEV(ThreadListPrimitive.LoadMore, {
								"aria-label": "加载更多",
								className: "h-8 w-full justify-start px-3 text-xs font-normal text-muted-foreground/70 hover:text-muted-foreground",
								children: [/* @__PURE__ */ _jsxDEV(AuiIf, {
									condition: (state) => state.threads.isLoadingMore,
									children: "加载中…"
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 64,
									columnNumber: 15
								}, this), /* @__PURE__ */ _jsxDEV(AuiIf, {
									condition: (state) => !state.threads.isLoadingMore,
									children: "加载更多"
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 67,
									columnNumber: 15
								}, this)]
							}, void 0, true, {
								fileName: _jsxFileName,
								lineNumber: 60,
								columnNumber: 13
							}, this)
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 59,
							columnNumber: 11
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 58,
						columnNumber: 9
					}, this)
				]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 46,
				columnNumber: 7
			}, this),
			actions.dialogs
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 33,
		columnNumber: 5
	}, this);
}
_s(ArchivedThreadsView, "zZKGuORW7+8vB/Paemgnm+RusgI=", false, function() {
	return [
		useThreadActions,
		useAuiState,
		useAuiState,
		useAuiState
	];
});
_c = ArchivedThreadsView;
const ArchivedThreadsSkeleton = () => /* @__PURE__ */ _jsxDEV("div", {
	className: "divide-y",
	children: Array.from({ length: 3 }, (_, index) => /* @__PURE__ */ _jsxDEV("div", { className: "h-[72px] animate-pulse bg-muted/30" }, index, false, {
		fileName: _jsxFileName,
		lineNumber: 82,
		columnNumber: 7
	}, this))
}, void 0, false, {
	fileName: _jsxFileName,
	lineNumber: 80,
	columnNumber: 3
}, this);
_c2 = ArchivedThreadsSkeleton;
const ArchivedThreadRow = ({ actions }) => {
	_s2();
	const threadId = useAuiState((state) => state.threadListItem.id);
	const title = useAuiState((state) => state.threadListItem.title) ?? "New Chat";
	const lastMessageAt = useAuiState((state) => state.threadListItem.lastMessageAt);
	const [isRestoring, setIsRestoring] = useState(false);
	const unarchive = async () => {
		if (isRestoring) return;
		setIsRestoring(true);
		try {
			await actions.unarchive(threadId);
		} finally {
			setIsRestoring(false);
		}
	};
	return /* @__PURE__ */ _jsxDEV(ThreadListItemPrimitive.Root, {
		className: "flex min-h-[72px] items-center gap-3 border-b px-4 last:border-b-0 sm:px-5",
		children: [
			/* @__PURE__ */ _jsxDEV("div", {
				className: "min-w-0 flex-1 py-3",
				children: [/* @__PURE__ */ _jsxDEV("p", {
					className: "truncate text-sm font-medium",
					children: title
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 110,
					columnNumber: 9
				}, this), /* @__PURE__ */ _jsxDEV("p", {
					className: "mt-1 text-xs text-muted-foreground",
					children: formatArchivedThreadDate(lastMessageAt)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 111,
					columnNumber: 9
				}, this)]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 109,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(Button, {
				type: "button",
				variant: "ghost",
				size: "icon",
				"aria-label": `删除${title}`,
				onClick: () => actions.requestDelete({
					id: threadId,
					title
				}),
				className: "size-8 text-muted-foreground hover:bg-destructive/10 hover:text-destructive",
				children: /* @__PURE__ */ _jsxDEV(TrashIcon, {
					className: "size-4",
					"aria-hidden": "true"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 123,
					columnNumber: 9
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 115,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(Button, {
				type: "button",
				variant: "secondary",
				size: "sm",
				disabled: isRestoring,
				onClick: () => void unarchive(),
				className: "shrink-0",
				children: [/* @__PURE__ */ _jsxDEV(ArchiveRestoreIcon, {
					className: "size-4",
					"aria-hidden": "true"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 133,
					columnNumber: 9
				}, this), "取消归档"]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 125,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 108,
		columnNumber: 5
	}, this);
};
_s2(ArchivedThreadRow, "iAgXYVLYb3OG92sDLVzWzd8W/TU=", false, function() {
	return [
		useAuiState,
		useAuiState,
		useAuiState
	];
});
_c3 = ArchivedThreadRow;
var _c, _c2, _c3;
$RefreshReg$(_c, "ArchivedThreadsView");
$RefreshReg$(_c2, "ArchivedThreadsSkeleton");
$RefreshReg$(_c3, "ArchivedThreadRow");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/settings/ArchivedThreadsView.tsx?t=1785498657891";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/settings/ArchivedThreadsView.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/settings/ArchivedThreadsView.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/settings/ArchivedThreadsView.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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QUFnQztJQUFTOzs7O2NBQ3RELHdCQUFDLEtBQUQ7S0FBRyxXQUFVO2VBQ1YseUJBQXlCLGFBQWE7SUFDdEM7Ozs7WUFDQTs7Ozs7O0dBQ0wsd0JBQUMsUUFBRDtJQUNFLE1BQUs7SUFDTCxTQUFRO0lBQ1IsTUFBSztJQUNMLGNBQVksS0FBSztJQUNqQixlQUFlLFFBQVEsY0FBYztLQUFFLElBQUk7S0FBVTtJQUFNLENBQUM7SUFDNUQsV0FBVTtjQUVWLHdCQUFDLFdBQUQ7S0FBVyxXQUFVO0tBQVMsZUFBWTtJQUFROzs7OztHQUM1Qzs7Ozs7R0FDUix3QkFBQyxRQUFEO0lBQ0UsTUFBSztJQUNMLFNBQVE7SUFDUixNQUFLO0lBQ0wsVUFBVTtJQUNWLGVBQWUsS0FBSyxVQUFVO0lBQzlCLFdBQVU7Y0FOWixDQVFFLHdCQUFDLG9CQUFEO0tBQW9CLFdBQVU7S0FBUyxlQUFZO0lBQVE7Ozs7Y0FBQyxNQUV0RDs7Ozs7O0VBQ29COzs7Ozs7QUFFbEMiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiQXJjaGl2ZWRUaHJlYWRzVmlldy50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHsgdXNlU3RhdGUsIHR5cGUgRkMgfSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB7XG4gIEF1aUlmLFxuICBUaHJlYWRMaXN0SXRlbVByaW1pdGl2ZSxcbiAgVGhyZWFkTGlzdFByaW1pdGl2ZSxcbiAgdXNlQXVpU3RhdGUsXG59IGZyb20gXCJAYXNzaXN0YW50LXVpL3JlYWN0XCI7XG5pbXBvcnQgeyBBcmNoaXZlUmVzdG9yZUljb24sIFRyYXNoSWNvbiB9IGZyb20gXCJsdWNpZGUtcmVhY3RcIjtcbmltcG9ydCB7IEJ1dHRvbiB9IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvYnV0dG9uXCI7XG5pbXBvcnQgeyB1c2VUaHJlYWRBY3Rpb25zIH0gZnJvbSBcIkAvY29tcG9uZW50cy9hc3Npc3RhbnQtdWkvdGhyZWFkLWFjdGlvbi1kaWFsb2dzXCI7XG5cbmV4cG9ydCBmdW5jdGlvbiBmb3JtYXRBcmNoaXZlZFRocmVhZERhdGUoZGF0ZTogRGF0ZSB8IHVuZGVmaW5lZCk6IHN0cmluZyB7XG4gIGlmICghZGF0ZSkgcmV0dXJuIFwi5pqC5peg5raI5oGvXCI7XG4gIHJldHVybiBuZXcgSW50bC5EYXRlVGltZUZvcm1hdChcInpoLUNOXCIsIHtcbiAgICBkYXk6IFwibnVtZXJpY1wiLFxuICAgIGhvdXI6IFwiMi1kaWdpdFwiLFxuICAgIGhvdXIxMjogZmFsc2UsXG4gICAgbWludXRlOiBcIjItZGlnaXRcIixcbiAgICBtb250aDogXCJsb25nXCIsXG4gICAgeWVhcjogXCJudW1lcmljXCIsXG4gIH0pLmZvcm1hdChkYXRlKTtcbn1cblxuZXhwb3J0IGZ1bmN0aW9uIEFyY2hpdmVkVGhyZWFkc1ZpZXcoKSB7XG4gIGNvbnN0IGFjdGlvbnMgPSB1c2VUaHJlYWRBY3Rpb25zKCk7XG4gIGNvbnN0IGFyY2hpdmVkVGhyZWFkSWRzID0gdXNlQXVpU3RhdGUoXG4gICAgKHN0YXRlKSA9PiBzdGF0ZS50aHJlYWRzLmFyY2hpdmVkVGhyZWFkSWRzLFxuICApO1xuICBjb25zdCBpc0xvYWRpbmcgPSB1c2VBdWlTdGF0ZSgoc3RhdGUpID0+IHN0YXRlLnRocmVhZHMuaXNMb2FkaW5nKTtcbiAgY29uc3QgaGFzTW9yZSA9IHVzZUF1aVN0YXRlKChzdGF0ZSkgPT4gc3RhdGUudGhyZWFkcy5oYXNNb3JlKTtcblxuICByZXR1cm4gKFxuICAgIDxzZWN0aW9uXG4gICAgICBhcmlhLWxhYmVsbGVkYnk9XCJhcmNoaXZlZC10YXNrcy1oZWFkaW5nXCJcbiAgICAgIGNsYXNzTmFtZT1cIm14LWF1dG8gdy1mdWxsIG1heC13LVs4MDBweF0gcC02IHNtOnAtOFwiXG4gICAgPlxuICAgICAgPGhlYWRlciBjbGFzc05hbWU9XCJwci0xMFwiPlxuICAgICAgICA8aDIgaWQ9XCJhcmNoaXZlZC10YXNrcy1oZWFkaW5nXCIgY2xhc3NOYW1lPVwidGV4dC1sZyBmb250LXNlbWlib2xkIHRyYWNraW5nLXRpZ2h0XCI+XG4gICAgICAgICAg5bey5b2S5qGj5Lu75YqhXG4gICAgICAgIDwvaDI+XG4gICAgICAgIDxwIGNsYXNzTmFtZT1cIm10LTEgdGV4dC1zbSB0ZXh0LW11dGVkLWZvcmVncm91bmRcIj5cbiAgICAgICAgICDlt7LlvZLmoaPnmoTljoblj7LkvJror53kvJrkv53nlZnlnKjov5nph4zvvIzpmo/ml7blj6/ku6XmgaLlpI3jgIJcbiAgICAgICAgPC9wPlxuICAgICAgPC9oZWFkZXI+XG5cbiAgICAgIDxUaHJlYWRMaXN0UHJpbWl0aXZlLlJvb3QgY2xhc3NOYW1lPVwibXQtNiBvdmVyZmxvdy1oaWRkZW4gcm91bmRlZC0yeGwgYm9yZGVyIGJnLWNhcmRcIj5cbiAgICAgICAge2lzTG9hZGluZyA/IDxBcmNoaXZlZFRocmVhZHNTa2VsZXRvbiAvPiA6IG51bGx9XG4gICAgICAgIHshaXNMb2FkaW5nICYmIGFyY2hpdmVkVGhyZWFkSWRzLmxlbmd0aCA9PT0gMCAmJiAhaGFzTW9yZSA/IChcbiAgICAgICAgICA8cCBjbGFzc05hbWU9XCJweC01IHB5LTggdGV4dC1jZW50ZXIgdGV4dC1zbSB0ZXh0LW11dGVkLWZvcmVncm91bmRcIj5cbiAgICAgICAgICAgIOaaguaXoOW3suW9kuaho+S7u+WKoVxuICAgICAgICAgIDwvcD5cbiAgICAgICAgKSA6IG51bGx9XG4gICAgICAgIHshaXNMb2FkaW5nID8gKFxuICAgICAgICAgIDxUaHJlYWRMaXN0UHJpbWl0aXZlLkl0ZW1zIGFyY2hpdmVkPlxuICAgICAgICAgICAgeygpID0+IDxBcmNoaXZlZFRocmVhZFJvdyBhY3Rpb25zPXthY3Rpb25zfSAvPn1cbiAgICAgICAgICA8L1RocmVhZExpc3RQcmltaXRpdmUuSXRlbXM+XG4gICAgICAgICkgOiBudWxsfVxuICAgICAgICA8QXVpSWYgY29uZGl0aW9uPXsoc3RhdGUpID0+IHN0YXRlLnRocmVhZHMuaGFzTW9yZX0+XG4gICAgICAgICAgPGRpdiBjbGFzc05hbWU9XCJib3JkZXItdCBwLTJcIj5cbiAgICAgICAgICAgIDxUaHJlYWRMaXN0UHJpbWl0aXZlLkxvYWRNb3JlXG4gICAgICAgICAgICAgIGFyaWEtbGFiZWw9XCLliqDovb3mm7TlpJpcIlxuICAgICAgICAgICAgICBjbGFzc05hbWU9XCJoLTggdy1mdWxsIGp1c3RpZnktc3RhcnQgcHgtMyB0ZXh0LXhzIGZvbnQtbm9ybWFsIHRleHQtbXV0ZWQtZm9yZWdyb3VuZC83MCBob3Zlcjp0ZXh0LW11dGVkLWZvcmVncm91bmRcIlxuICAgICAgICAgICAgPlxuICAgICAgICAgICAgICA8QXVpSWYgY29uZGl0aW9uPXsoc3RhdGUpID0+IHN0YXRlLnRocmVhZHMuaXNMb2FkaW5nTW9yZX0+XG4gICAgICAgICAgICAgICAg5Yqg6L295Lit4oCmXG4gICAgICAgICAgICAgIDwvQXVpSWY+XG4gICAgICAgICAgICAgIDxBdWlJZiBjb25kaXRpb249eyhzdGF0ZSkgPT4gIXN0YXRlLnRocmVhZHMuaXNMb2FkaW5nTW9yZX0+XG4gICAgICAgICAgICAgICAg5Yqg6L295pu05aSaXG4gICAgICAgICAgICAgIDwvQXVpSWY+XG4gICAgICAgICAgICA8L1RocmVhZExpc3RQcmltaXRpdmUuTG9hZE1vcmU+XG4gICAgICAgICAgPC9kaXY+XG4gICAgICAgIDwvQXVpSWY+XG4gICAgICA8L1RocmVhZExpc3RQcmltaXRpdmUuUm9vdD5cbiAgICAgIHthY3Rpb25zLmRpYWxvZ3N9XG4gICAgPC9zZWN0aW9uPlxuICApO1xufVxuXG5jb25zdCBBcmNoaXZlZFRocmVhZHNTa2VsZXRvbjogRkMgPSAoKSA9PiAoXG4gIDxkaXYgY2xhc3NOYW1lPVwiZGl2aWRlLXlcIj5cbiAgICB7QXJyYXkuZnJvbSh7IGxlbmd0aDogMyB9LCAoXywgaW5kZXgpID0+IChcbiAgICAgIDxkaXYga2V5PXtpbmRleH0gY2xhc3NOYW1lPVwiaC1bNzJweF0gYW5pbWF0ZS1wdWxzZSBiZy1tdXRlZC8zMFwiIC8+XG4gICAgKSl9XG4gIDwvZGl2PlxuKTtcblxuY29uc3QgQXJjaGl2ZWRUaHJlYWRSb3c6IEZDPHtcbiAgYWN0aW9uczogUmV0dXJuVHlwZTx0eXBlb2YgdXNlVGhyZWFkQWN0aW9ucz47XG59PiA9ICh7IGFjdGlvbnMgfSkgPT4ge1xuICBjb25zdCB0aHJlYWRJZCA9IHVzZUF1aVN0YXRlKChzdGF0ZSkgPT4gc3RhdGUudGhyZWFkTGlzdEl0ZW0uaWQpO1xuICBjb25zdCB0aXRsZSA9IHVzZUF1aVN0YXRlKChzdGF0ZSkgPT4gc3RhdGUudGhyZWFkTGlzdEl0ZW0udGl0bGUpID8/IFwiTmV3IENoYXRcIjtcbiAgY29uc3QgbGFzdE1lc3NhZ2VBdCA9IHVzZUF1aVN0YXRlKFxuICAgIChzdGF0ZSkgPT4gc3RhdGUudGhyZWFkTGlzdEl0ZW0ubGFzdE1lc3NhZ2VBdCxcbiAgKTtcbiAgY29uc3QgW2lzUmVzdG9yaW5nLCBzZXRJc1Jlc3RvcmluZ10gPSB1c2VTdGF0ZShmYWxzZSk7XG5cbiAgY29uc3QgdW5hcmNoaXZlID0gYXN5bmMgKCkgPT4ge1xuICAgIGlmIChpc1Jlc3RvcmluZykgcmV0dXJuO1xuICAgIHNldElzUmVzdG9yaW5nKHRydWUpO1xuICAgIHRyeSB7XG4gICAgICBhd2FpdCBhY3Rpb25zLnVuYXJjaGl2ZSh0aHJlYWRJZCk7XG4gICAgfSBmaW5hbGx5IHtcbiAgICAgIHNldElzUmVzdG9yaW5nKGZhbHNlKTtcbiAgICB9XG4gIH07XG5cbiAgcmV0dXJuIChcbiAgICA8VGhyZWFkTGlzdEl0ZW1QcmltaXRpdmUuUm9vdCBjbGFzc05hbWU9XCJmbGV4IG1pbi1oLVs3MnB4XSBpdGVtcy1jZW50ZXIgZ2FwLTMgYm9yZGVyLWIgcHgtNCBsYXN0OmJvcmRlci1iLTAgc206cHgtNVwiPlxuICAgICAgPGRpdiBjbGFzc05hbWU9XCJtaW4tdy0wIGZsZXgtMSBweS0zXCI+XG4gICAgICAgIDxwIGNsYXNzTmFtZT1cInRydW5jYXRlIHRleHQtc20gZm9udC1tZWRpdW1cIj57dGl0bGV9PC9wPlxuICAgICAgICA8cCBjbGFzc05hbWU9XCJtdC0xIHRleHQteHMgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCI+XG4gICAgICAgICAge2Zvcm1hdEFyY2hpdmVkVGhyZWFkRGF0ZShsYXN0TWVzc2FnZUF0KX1cbiAgICAgICAgPC9wPlxuICAgICAgPC9kaXY+XG4gICAgICA8QnV0dG9uXG4gICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICB2YXJpYW50PVwiZ2hvc3RcIlxuICAgICAgICBzaXplPVwiaWNvblwiXG4gICAgICAgIGFyaWEtbGFiZWw9e2DliKDpmaQke3RpdGxlfWB9XG4gICAgICAgIG9uQ2xpY2s9eygpID0+IGFjdGlvbnMucmVxdWVzdERlbGV0ZSh7IGlkOiB0aHJlYWRJZCwgdGl0bGUgfSl9XG4gICAgICAgIGNsYXNzTmFtZT1cInNpemUtOCB0ZXh0LW11dGVkLWZvcmVncm91bmQgaG92ZXI6YmctZGVzdHJ1Y3RpdmUvMTAgaG92ZXI6dGV4dC1kZXN0cnVjdGl2ZVwiXG4gICAgICA+XG4gICAgICAgIDxUcmFzaEljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgYXJpYS1oaWRkZW49XCJ0cnVlXCIgLz5cbiAgICAgIDwvQnV0dG9uPlxuICAgICAgPEJ1dHRvblxuICAgICAgICB0eXBlPVwiYnV0dG9uXCJcbiAgICAgICAgdmFyaWFudD1cInNlY29uZGFyeVwiXG4gICAgICAgIHNpemU9XCJzbVwiXG4gICAgICAgIGRpc2FibGVkPXtpc1Jlc3RvcmluZ31cbiAgICAgICAgb25DbGljaz17KCkgPT4gdm9pZCB1bmFyY2hpdmUoKX1cbiAgICAgICAgY2xhc3NOYW1lPVwic2hyaW5rLTBcIlxuICAgICAgPlxuICAgICAgICA8QXJjaGl2ZVJlc3RvcmVJY29uIGNsYXNzTmFtZT1cInNpemUtNFwiIGFyaWEtaGlkZGVuPVwidHJ1ZVwiIC8+XG4gICAgICAgIOWPlua2iOW9kuaho1xuICAgICAgPC9CdXR0b24+XG4gICAgPC9UaHJlYWRMaXN0SXRlbVByaW1pdGl2ZS5Sb290PlxuICApO1xufTtcbiJdfQ==