import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/assistant-ui/thread-list.tsx");const _jsxDEV = __vite__cjsImport7_react_jsxDevRuntime["jsxDEV"]; const _Fragment = __vite__cjsImport7_react_jsxDevRuntime["Fragment"];import { Button, buttonInteractionClasses } from "/src/components/ui/button.tsx";
import { Skeleton } from "/src/components/ui/skeleton.tsx";
import { isThreadUnread } from "/src/assistant/threadCatalogMetadata.ts";
import { cn } from "/src/lib/utils.ts";
import { AuiIf, ThreadListItemMorePrimitive, ThreadListItemPrimitive, ThreadListPrimitive, useAuiState } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { ArchiveIcon, MailIcon, MailOpenIcon, MoreHorizontalIcon, PencilIcon, TrashIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { useThreadActions } from "/src/components/assistant-ui/thread-action-dialogs.tsx?t=1785498657891";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/thread-list.tsx";
import __vite__cjsImport7_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$();
export const ThreadList = ({ onSelectThread }) => {
	_s();
	const actions = useThreadActions();
	return /* @__PURE__ */ _jsxDEV(ThreadListPrimitive.Root, {
		className: "aui-root aui-thread-list-root flex flex-col gap-0.5",
		children: [
			/* @__PURE__ */ _jsxDEV(AuiIf, {
				condition: (state) => state.threads.isLoading,
				children: /* @__PURE__ */ _jsxDEV(ThreadListSkeleton, {}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 31,
					columnNumber: 9
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 30,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(AuiIf, {
				condition: (state) => !state.threads.isLoading,
				children: /* @__PURE__ */ _jsxDEV(ThreadListItems, {
					actions,
					onSelectThread
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 34,
					columnNumber: 9
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 33,
				columnNumber: 7
			}, this),
			actions.dialogs
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 29,
		columnNumber: 5
	}, this);
};
_s(ThreadList, "UInMw9RvnUQ9laUZj47CN4C4N/o=", false, function() {
	return [useThreadActions];
});
_c = ThreadList;
const ThreadListItems = ({ actions, onSelectThread }) => {
	return /* @__PURE__ */ _jsxDEV(_Fragment, { children: [/* @__PURE__ */ _jsxDEV(ThreadListPrimitive.Items, { children: () => /* @__PURE__ */ _jsxDEV(ThreadListItem, {
		actions,
		onSelectThread
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 49,
		columnNumber: 11
	}, this) }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 47,
		columnNumber: 7
	}, this), /* @__PURE__ */ _jsxDEV(AuiIf, {
		condition: (state) => state.threads.hasMore,
		children: /* @__PURE__ */ _jsxDEV(ThreadListPrimitive.LoadMore, {
			"aria-label": "加载更多",
			className: "mt-1 h-8 justify-start px-2.5 text-xs font-normal text-muted-foreground/70 hover:text-muted-foreground",
			children: [/* @__PURE__ */ _jsxDEV(AuiIf, {
				condition: (state) => state.threads.isLoadingMore,
				children: "加载中…"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 57,
				columnNumber: 11
			}, this), /* @__PURE__ */ _jsxDEV(AuiIf, {
				condition: (state) => !state.threads.isLoadingMore,
				children: "加载更多"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 60,
				columnNumber: 11
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 53,
			columnNumber: 9
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 52,
		columnNumber: 7
	}, this)] }, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 46,
		columnNumber: 5
	}, this);
};
_c2 = ThreadListItems;
const ThreadListSkeleton = () => {
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "flex flex-col gap-0.5",
		children: Array.from({ length: 5 }, (_, index) => /* @__PURE__ */ _jsxDEV("div", {
			role: "status",
			"aria-label": "Loading threads",
			className: "aui-thread-list-skeleton-wrapper flex h-8 items-center px-2.5",
			children: /* @__PURE__ */ _jsxDEV(Skeleton, { className: "aui-thread-list-skeleton h-3.5 w-full" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 79,
				columnNumber: 11
			}, this)
		}, index, false, {
			fileName: _jsxFileName,
			lineNumber: 73,
			columnNumber: 9
		}, this))
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 71,
		columnNumber: 5
	}, this);
};
_c3 = ThreadListSkeleton;
const ThreadListItem = ({ actions, onSelectThread }) => {
	_s2();
	const threadId = useAuiState((state) => state.threadListItem.id);
	const title = useAuiState((state) => state.threadListItem.title) ?? "New Chat";
	const custom = useAuiState((state) => state.threadListItem.custom);
	const unread = isThreadUnread(custom);
	const selectThread = () => {
		void actions.markRead(threadId).catch(() => undefined);
		onSelectThread?.();
	};
	return /* @__PURE__ */ _jsxDEV(ThreadListItemPrimitive.Root, {
		className: cn(buttonInteractionClasses, "aui-thread-list-item group hover:bg-muted focus-visible:bg-muted data-active:bg-muted relative flex h-8 items-center rounded-md focus-visible:outline-none"),
		children: [
			/* @__PURE__ */ _jsxDEV(ThreadListItemPrimitive.Trigger, {
				className: "aui-thread-list-item-trigger flex h-full min-w-0 flex-1 items-center px-2.5 pe-9 text-start text-sm",
				onClick: selectThread,
				children: /* @__PURE__ */ _jsxDEV("span", {
					className: cn("aui-thread-list-item-title min-w-0 flex-1 truncate", unread && "font-semibold"),
					children: /* @__PURE__ */ _jsxDEV(ThreadListItemPrimitive.Title, { fallback: "New Chat" }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 117,
						columnNumber: 11
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 111,
					columnNumber: 9
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 107,
				columnNumber: 7
			}, this),
			unread ? /* @__PURE__ */ _jsxDEV("span", {
				"aria-label": "未读",
				className: "absolute end-3 top-1/2 size-1.5 -translate-y-1/2 rounded-full bg-unread group-hover:hidden group-data-active:hidden group-has-data-[state=open]:hidden"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 121,
				columnNumber: 9
			}, this) : null,
			/* @__PURE__ */ _jsxDEV(ThreadListItemMore, {
				actions,
				threadId,
				title,
				unread
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 126,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 101,
		columnNumber: 5
	}, this);
};
_s2(ThreadListItem, "T1EimQGHAb7TGlT23hP7UGSmaSs=", false, function() {
	return [
		useAuiState,
		useAuiState,
		useAuiState
	];
});
_c4 = ThreadListItem;
const ThreadListItemMore = ({ actions, threadId, title, unread }) => {
	const menuItemClass = "aui-thread-list-item-more-item hover:bg-accent hover:text-accent-foreground focus:bg-accent focus:text-accent-foreground flex cursor-pointer items-center gap-2 rounded-lg px-2.5 py-1.5 text-sm outline-none select-none";
	return /* @__PURE__ */ _jsxDEV(ThreadListItemMorePrimitive.Root, { children: [/* @__PURE__ */ _jsxDEV(ThreadListItemMorePrimitive.Trigger, {
		render: /* @__PURE__ */ _jsxDEV(Button, {
			variant: "ghost",
			size: "icon",
			className: "aui-thread-list-item-more data-[state=open]:bg-accent absolute end-1.5 top-1/2 z-10 size-6 -translate-y-1/2 p-0 opacity-0 group-hover:opacity-100 group-data-active:opacity-100 data-[state=open]:opacity-100"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 149,
			columnNumber: 11
		}, this),
		children: [/* @__PURE__ */ _jsxDEV(MoreHorizontalIcon, { className: "size-3.5" }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 156,
			columnNumber: 9
		}, this), /* @__PURE__ */ _jsxDEV("span", {
			className: "sr-only",
			children: "更多操作"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 157,
			columnNumber: 9
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 147,
		columnNumber: 7
	}, this), /* @__PURE__ */ _jsxDEV(ThreadListItemMorePrimitive.Content, {
		side: "right",
		align: "start",
		sideOffset: 6,
		className: "aui-thread-list-item-more-content bg-popover/95 text-popover-foreground data-[state=open]:fade-in-0 data-[state=open]:zoom-in-95 data-[state=open]:animate-in data-[state=closed]:fade-out-0 data-[state=closed]:zoom-out-95 data-[state=closed]:animate-out data-[side=bottom]:slide-in-from-top-2 data-[side=left]:slide-in-from-right-2 data-[side=right]:slide-in-from-left-2 data-[side=top]:slide-in-from-bottom-2 z-50 min-w-36 overflow-hidden rounded-xl border p-1.5 shadow-lg backdrop-blur-sm",
		children: [
			/* @__PURE__ */ _jsxDEV(ThreadListItemMorePrimitive.Item, {
				onSelect: () => void (unread ? actions.markRead(threadId) : actions.markUnread(threadId)).catch(() => undefined),
				className: menuItemClass,
				children: [unread ? /* @__PURE__ */ _jsxDEV(MailOpenIcon, { className: "size-4" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 173,
					columnNumber: 21
				}, this) : /* @__PURE__ */ _jsxDEV(MailIcon, { className: "size-4" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 173,
					columnNumber: 59
				}, this), unread ? "标为已读" : "标为未读"]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 165,
				columnNumber: 9
			}, this),
			/* @__PURE__ */ _jsxDEV(ThreadListItemMorePrimitive.Item, {
				onSelect: () => actions.openRename({
					id: threadId,
					title
				}),
				className: menuItemClass,
				children: [/* @__PURE__ */ _jsxDEV(PencilIcon, { className: "size-4" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 180,
					columnNumber: 11
				}, this), "重命名"]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 176,
				columnNumber: 9
			}, this),
			/* @__PURE__ */ _jsxDEV(ThreadListItemMorePrimitive.Item, {
				onSelect: () => void actions.archive(threadId).catch(() => undefined),
				className: menuItemClass,
				children: [/* @__PURE__ */ _jsxDEV(ArchiveIcon, { className: "size-4" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 187,
					columnNumber: 11
				}, this), "归档"]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 183,
				columnNumber: 9
			}, this),
			/* @__PURE__ */ _jsxDEV(ThreadListItemMorePrimitive.Item, {
				onSelect: () => actions.requestDelete({
					id: threadId,
					title
				}),
				className: cn(menuItemClass, "text-destructive hover:bg-destructive/10 hover:text-destructive focus:bg-destructive/10 focus:text-destructive"),
				children: [/* @__PURE__ */ _jsxDEV(TrashIcon, { className: "size-4" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 194,
					columnNumber: 11
				}, this), "删除"]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 190,
				columnNumber: 9
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 159,
		columnNumber: 7
	}, this)] }, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 146,
		columnNumber: 5
	}, this);
};
_c5 = ThreadListItemMore;
var _c, _c2, _c3, _c4, _c5;
$RefreshReg$(_c, "ThreadList");
$RefreshReg$(_c2, "ThreadListItems");
$RefreshReg$(_c3, "ThreadListSkeleton");
$RefreshReg$(_c4, "ThreadListItem");
$RefreshReg$(_c5, "ThreadListItemMore");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/assistant-ui/thread-list.tsx?t=1785498657891";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/thread-list.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/thread-list.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/thread-list.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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ZC1saXN0LnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyBCdXR0b24sIGJ1dHRvbkludGVyYWN0aW9uQ2xhc3NlcyB9IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvYnV0dG9uXCI7XG5pbXBvcnQgeyBTa2VsZXRvbiB9IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvc2tlbGV0b25cIjtcbmltcG9ydCB7IGlzVGhyZWFkVW5yZWFkIH0gZnJvbSBcIkAvYXNzaXN0YW50L3RocmVhZENhdGFsb2dNZXRhZGF0YVwiO1xuaW1wb3J0IHsgY24gfSBmcm9tIFwiQC9saWIvdXRpbHNcIjtcbmltcG9ydCB7XG4gIEF1aUlmLFxuICBUaHJlYWRMaXN0SXRlbU1vcmVQcmltaXRpdmUsXG4gIFRocmVhZExpc3RJdGVtUHJpbWl0aXZlLFxuICBUaHJlYWRMaXN0UHJpbWl0aXZlLFxuICB1c2VBdWlTdGF0ZSxcbn0gZnJvbSBcIkBhc3Npc3RhbnQtdWkvcmVhY3RcIjtcbmltcG9ydCB7XG4gIEFyY2hpdmVJY29uLFxuICBNYWlsSWNvbixcbiAgTWFpbE9wZW5JY29uLFxuICBNb3JlSG9yaXpvbnRhbEljb24sXG4gIFBlbmNpbEljb24sXG4gIFRyYXNoSWNvbixcbn0gZnJvbSBcImx1Y2lkZS1yZWFjdFwiO1xuaW1wb3J0IHsgdHlwZSBGQyB9IGZyb20gXCJyZWFjdFwiO1xuaW1wb3J0IHsgdXNlVGhyZWFkQWN0aW9ucyB9IGZyb20gXCIuL3RocmVhZC1hY3Rpb24tZGlhbG9nc1wiO1xuXG5leHBvcnQgY29uc3QgVGhyZWFkTGlzdDogRkM8e1xuICBvblNlbGVjdFRocmVhZD86ICgpID0+IHZvaWQ7XG59PiA9ICh7IG9uU2VsZWN0VGhyZWFkIH0pID0+IHtcbiAgY29uc3QgYWN0aW9ucyA9IHVzZVRocmVhZEFjdGlvbnMoKTtcblxuICByZXR1cm4gKFxuICAgIDxUaHJlYWRMaXN0UHJpbWl0aXZlLlJvb3QgY2xhc3NOYW1lPVwiYXVpLXJvb3QgYXVpLXRocmVhZC1saXN0LXJvb3QgZmxleCBmbGV4LWNvbCBnYXAtMC41XCI+XG4gICAgICA8QXVpSWYgY29uZGl0aW9uPXsoc3RhdGUpID0+IHN0YXRlLnRocmVhZHMuaXNMb2FkaW5nfT5cbiAgICAgICAgPFRocmVhZExpc3RTa2VsZXRvbiAvPlxuICAgICAgPC9BdWlJZj5cbiAgICAgIDxBdWlJZiBjb25kaXRpb249eyhzdGF0ZSkgPT4gIXN0YXRlLnRocmVhZHMuaXNMb2FkaW5nfT5cbiAgICAgICAgPFRocmVhZExpc3RJdGVtcyBhY3Rpb25zPXthY3Rpb25zfSBvblNlbGVjdFRocmVhZD17b25TZWxlY3RUaHJlYWR9IC8+XG4gICAgICA8L0F1aUlmPlxuICAgICAge2FjdGlvbnMuZGlhbG9nc31cbiAgICA8L1RocmVhZExpc3RQcmltaXRpdmUuUm9vdD5cbiAgKTtcbn07XG5cbmNvbnN0IFRocmVhZExpc3RJdGVtczogRkM8e1xuICBhY3Rpb25zOiBSZXR1cm5UeXBlPHR5cGVvZiB1c2VUaHJlYWRBY3Rpb25zPjtcbiAgb25TZWxlY3RUaHJlYWQ/OiAoKSA9PiB2b2lkO1xufT4gPSAoeyBhY3Rpb25zLCBvblNlbGVjdFRocmVhZCB9KSA9PiB7XG4gIHJldHVybiAoXG4gICAgPD5cbiAgICAgIDxUaHJlYWRMaXN0UHJpbWl0aXZlLkl0ZW1zPlxuICAgICAgICB7KCkgPT4gKFxuICAgICAgICAgIDxUaHJlYWRMaXN0SXRlbSBhY3Rpb25zPXthY3Rpb25zfSBvblNlbGVjdFRocmVhZD17b25TZWxlY3RUaHJlYWR9IC8+XG4gICAgICAgICl9XG4gICAgICA8L1RocmVhZExpc3RQcmltaXRpdmUuSXRlbXM+XG4gICAgICA8QXVpSWYgY29uZGl0aW9uPXsoc3RhdGUpID0+IHN0YXRlLnRocmVhZHMuaGFzTW9yZX0+XG4gICAgICAgIDxUaHJlYWRMaXN0UHJpbWl0aXZlLkxvYWRNb3JlXG4gICAgICAgICAgYXJpYS1sYWJlbD1cIuWKoOi9veabtOWkmlwiXG4gICAgICAgICAgY2xhc3NOYW1lPVwibXQtMSBoLTgganVzdGlmeS1zdGFydCBweC0yLjUgdGV4dC14cyBmb250LW5vcm1hbCB0ZXh0LW11dGVkLWZvcmVncm91bmQvNzAgaG92ZXI6dGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCJcbiAgICAgICAgPlxuICAgICAgICAgIDxBdWlJZiBjb25kaXRpb249eyhzdGF0ZSkgPT4gc3RhdGUudGhyZWFkcy5pc0xvYWRpbmdNb3JlfT5cbiAgICAgICAgICAgIOWKoOi9veS4reKAplxuICAgICAgICAgIDwvQXVpSWY+XG4gICAgICAgICAgPEF1aUlmIGNvbmRpdGlvbj17KHN0YXRlKSA9PiAhc3RhdGUudGhyZWFkcy5pc0xvYWRpbmdNb3JlfT5cbiAgICAgICAgICAgIOWKoOi9veabtOWkmlxuICAgICAgICAgIDwvQXVpSWY+XG4gICAgICAgIDwvVGhyZWFkTGlzdFByaW1pdGl2ZS5Mb2FkTW9yZT5cbiAgICAgIDwvQXVpSWY+XG4gICAgPC8+XG4gICk7XG59O1xuXG5jb25zdCBUaHJlYWRMaXN0U2tlbGV0b246IEZDID0gKCkgPT4ge1xuICByZXR1cm4gKFxuICAgIDxkaXYgY2xhc3NOYW1lPVwiZmxleCBmbGV4LWNvbCBnYXAtMC41XCI+XG4gICAgICB7QXJyYXkuZnJvbSh7IGxlbmd0aDogNSB9LCAoXywgaW5kZXgpID0+IChcbiAgICAgICAgPGRpdlxuICAgICAgICAgIGtleT17aW5kZXh9XG4gICAgICAgICAgcm9sZT1cInN0YXR1c1wiXG4gICAgICAgICAgYXJpYS1sYWJlbD1cIkxvYWRpbmcgdGhyZWFkc1wiXG4gICAgICAgICAgY2xhc3NOYW1lPVwiYXVpLXRocmVhZC1saXN0LXNrZWxldG9uLXdyYXBwZXIgZmxleCBoLTggaXRlbXMtY2VudGVyIHB4LTIuNVwiXG4gICAgICAgID5cbiAgICAgICAgICA8U2tlbGV0b24gY2xhc3NOYW1lPVwiYXVpLXRocmVhZC1saXN0LXNrZWxldG9uIGgtMy41IHctZnVsbFwiIC8+XG4gICAgICAgIDwvZGl2PlxuICAgICAgKSl9XG4gICAgPC9kaXY+XG4gICk7XG59O1xuXG5jb25zdCBUaHJlYWRMaXN0SXRlbTogRkM8e1xuICBhY3Rpb25zOiBSZXR1cm5UeXBlPHR5cGVvZiB1c2VUaHJlYWRBY3Rpb25zPjtcbiAgb25TZWxlY3RUaHJlYWQ/OiAoKSA9PiB2b2lkO1xufT4gPSAoeyBhY3Rpb25zLCBvblNlbGVjdFRocmVhZCB9KSA9PiB7XG4gIGNvbnN0IHRocmVhZElkID0gdXNlQXVpU3RhdGUoKHN0YXRlKSA9PiBzdGF0ZS50aHJlYWRMaXN0SXRlbS5pZCk7XG4gIGNvbnN0IHRpdGxlID0gdXNlQXVpU3RhdGUoKHN0YXRlKSA9PiBzdGF0ZS50aHJlYWRMaXN0SXRlbS50aXRsZSkgPz8gXCJOZXcgQ2hhdFwiO1xuICBjb25zdCBjdXN0b20gPSB1c2VBdWlTdGF0ZSgoc3RhdGUpID0+IHN0YXRlLnRocmVhZExpc3RJdGVtLmN1c3RvbSk7XG4gIGNvbnN0IHVucmVhZCA9IGlzVGhyZWFkVW5yZWFkKGN1c3RvbSk7XG5cbiAgY29uc3Qgc2VsZWN0VGhyZWFkID0gKCkgPT4ge1xuICAgIHZvaWQgYWN0aW9ucy5tYXJrUmVhZCh0aHJlYWRJZCkuY2F0Y2goKCkgPT4gdW5kZWZpbmVkKTtcbiAgICBvblNlbGVjdFRocmVhZD8uKCk7XG4gIH07XG5cbiAgcmV0dXJuIChcbiAgICA8VGhyZWFkTGlzdEl0ZW1QcmltaXRpdmUuUm9vdFxuICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgYnV0dG9uSW50ZXJhY3Rpb25DbGFzc2VzLFxuICAgICAgICBcImF1aS10aHJlYWQtbGlzdC1pdGVtIGdyb3VwIGhvdmVyOmJnLW11dGVkIGZvY3VzLXZpc2libGU6YmctbXV0ZWQgZGF0YS1hY3RpdmU6YmctbXV0ZWQgcmVsYXRpdmUgZmxleCBoLTggaXRlbXMtY2VudGVyIHJvdW5kZWQtbWQgZm9jdXMtdmlzaWJsZTpvdXRsaW5lLW5vbmVcIixcbiAgICAgICl9XG4gICAgPlxuICAgICAgPFRocmVhZExpc3RJdGVtUHJpbWl0aXZlLlRyaWdnZXJcbiAgICAgICAgY2xhc3NOYW1lPVwiYXVpLXRocmVhZC1saXN0LWl0ZW0tdHJpZ2dlciBmbGV4IGgtZnVsbCBtaW4tdy0wIGZsZXgtMSBpdGVtcy1jZW50ZXIgcHgtMi41IHBlLTkgdGV4dC1zdGFydCB0ZXh0LXNtXCJcbiAgICAgICAgb25DbGljaz17c2VsZWN0VGhyZWFkfVxuICAgICAgPlxuICAgICAgICA8c3BhblxuICAgICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgICBcImF1aS10aHJlYWQtbGlzdC1pdGVtLXRpdGxlIG1pbi13LTAgZmxleC0xIHRydW5jYXRlXCIsXG4gICAgICAgICAgICB1bnJlYWQgJiYgXCJmb250LXNlbWlib2xkXCIsXG4gICAgICAgICAgKX1cbiAgICAgICAgPlxuICAgICAgICAgIDxUaHJlYWRMaXN0SXRlbVByaW1pdGl2ZS5UaXRsZSBmYWxsYmFjaz1cIk5ldyBDaGF0XCIgLz5cbiAgICAgICAgPC9zcGFuPlxuICAgICAgPC9UaHJlYWRMaXN0SXRlbVByaW1pdGl2ZS5UcmlnZ2VyPlxuICAgICAge3VucmVhZCA/IChcbiAgICAgICAgPHNwYW5cbiAgICAgICAgICBhcmlhLWxhYmVsPVwi5pyq6K+7XCJcbiAgICAgICAgICBjbGFzc05hbWU9XCJhYnNvbHV0ZSBlbmQtMyB0b3AtMS8yIHNpemUtMS41IC10cmFuc2xhdGUteS0xLzIgcm91bmRlZC1mdWxsIGJnLXVucmVhZCBncm91cC1ob3ZlcjpoaWRkZW4gZ3JvdXAtZGF0YS1hY3RpdmU6aGlkZGVuIGdyb3VwLWhhcy1kYXRhLVtzdGF0ZT1vcGVuXTpoaWRkZW5cIlxuICAgICAgICAvPlxuICAgICAgKSA6IG51bGx9XG4gICAgICA8VGhyZWFkTGlzdEl0ZW1Nb3JlXG4gICAgICAgIGFjdGlvbnM9e2FjdGlvbnN9XG4gICAgICAgIHRocmVhZElkPXt0aHJlYWRJZH1cbiAgICAgICAgdGl0bGU9e3RpdGxlfVxuICAgICAgICB1bnJlYWQ9e3VucmVhZH1cbiAgICAgIC8+XG4gICAgPC9UaHJlYWRMaXN0SXRlbVByaW1pdGl2ZS5Sb290PlxuICApO1xufTtcblxuY29uc3QgVGhyZWFkTGlzdEl0ZW1Nb3JlOiBGQzx7XG4gIGFjdGlvbnM6IFJldHVyblR5cGU8dHlwZW9mIHVzZVRocmVhZEFjdGlvbnM+O1xuICB0aHJlYWRJZDogc3RyaW5nO1xuICB0aXRsZTogc3RyaW5nO1xuICB1bnJlYWQ6IGJvb2xlYW47XG59PiA9ICh7IGFjdGlvbnMsIHRocmVhZElkLCB0aXRsZSwgdW5yZWFkIH0pID0+IHtcbiAgY29uc3QgbWVudUl0ZW1DbGFzcyA9XG4gICAgXCJhdWktdGhyZWFkLWxpc3QtaXRlbS1tb3JlLWl0ZW0gaG92ZXI6YmctYWNjZW50IGhvdmVyOnRleHQtYWNjZW50LWZvcmVncm91bmQgZm9jdXM6YmctYWNjZW50IGZvY3VzOnRleHQtYWNjZW50LWZvcmVncm91bmQgZmxleCBjdXJzb3ItcG9pbnRlciBpdGVtcy1jZW50ZXIgZ2FwLTIgcm91bmRlZC1sZyBweC0yLjUgcHktMS41IHRleHQtc20gb3V0bGluZS1ub25lIHNlbGVjdC1ub25lXCI7XG5cbiAgcmV0dXJuIChcbiAgICA8VGhyZWFkTGlzdEl0ZW1Nb3JlUHJpbWl0aXZlLlJvb3Q+XG4gICAgICA8VGhyZWFkTGlzdEl0ZW1Nb3JlUHJpbWl0aXZlLlRyaWdnZXJcbiAgICAgICAgcmVuZGVyPXtcbiAgICAgICAgICA8QnV0dG9uXG4gICAgICAgICAgICB2YXJpYW50PVwiZ2hvc3RcIlxuICAgICAgICAgICAgc2l6ZT1cImljb25cIlxuICAgICAgICAgICAgY2xhc3NOYW1lPVwiYXVpLXRocmVhZC1saXN0LWl0ZW0tbW9yZSBkYXRhLVtzdGF0ZT1vcGVuXTpiZy1hY2NlbnQgYWJzb2x1dGUgZW5kLTEuNSB0b3AtMS8yIHotMTAgc2l6ZS02IC10cmFuc2xhdGUteS0xLzIgcC0wIG9wYWNpdHktMCBncm91cC1ob3ZlcjpvcGFjaXR5LTEwMCBncm91cC1kYXRhLWFjdGl2ZTpvcGFjaXR5LTEwMCBkYXRhLVtzdGF0ZT1vcGVuXTpvcGFjaXR5LTEwMFwiXG4gICAgICAgICAgLz5cbiAgICAgICAgfVxuICAgICAgPlxuICAgICAgICA8TW9yZUhvcml6b250YWxJY29uIGNsYXNzTmFtZT1cInNpemUtMy41XCIgLz5cbiAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwic3Itb25seVwiPuabtOWkmuaTjeS9nDwvc3Bhbj5cbiAgICAgIDwvVGhyZWFkTGlzdEl0ZW1Nb3JlUHJpbWl0aXZlLlRyaWdnZXI+XG4gICAgICA8VGhyZWFkTGlzdEl0ZW1Nb3JlUHJpbWl0aXZlLkNvbnRlbnRcbiAgICAgICAgc2lkZT1cInJpZ2h0XCJcbiAgICAgICAgYWxpZ249XCJzdGFydFwiXG4gICAgICAgIHNpZGVPZmZzZXQ9ezZ9XG4gICAgICAgIGNsYXNzTmFtZT1cImF1aS10aHJlYWQtbGlzdC1pdGVtLW1vcmUtY29udGVudCBiZy1wb3BvdmVyLzk1IHRleHQtcG9wb3Zlci1mb3JlZ3JvdW5kIGRhdGEtW3N0YXRlPW9wZW5dOmZhZGUtaW4tMCBkYXRhLVtzdGF0ZT1vcGVuXTp6b29tLWluLTk1IGRhdGEtW3N0YXRlPW9wZW5dOmFuaW1hdGUtaW4gZGF0YS1bc3RhdGU9Y2xvc2VkXTpmYWRlLW91dC0wIGRhdGEtW3N0YXRlPWNsb3NlZF06em9vbS1vdXQtOTUgZGF0YS1bc3RhdGU9Y2xvc2VkXTphbmltYXRlLW91dCBkYXRhLVtzaWRlPWJvdHRvbV06c2xpZGUtaW4tZnJvbS10b3AtMiBkYXRhLVtzaWRlPWxlZnRdOnNsaWRlLWluLWZyb20tcmlnaHQtMiBkYXRhLVtzaWRlPXJpZ2h0XTpzbGlkZS1pbi1mcm9tLWxlZnQtMiBkYXRhLVtzaWRlPXRvcF06c2xpZGUtaW4tZnJvbS1ib3R0b20tMiB6LTUwIG1pbi13LTM2IG92ZXJmbG93LWhpZGRlbiByb3VuZGVkLXhsIGJvcmRlciBwLTEuNSBzaGFkb3ctbGcgYmFja2Ryb3AtYmx1ci1zbVwiXG4gICAgICA+XG4gICAgICAgIDxUaHJlYWRMaXN0SXRlbU1vcmVQcmltaXRpdmUuSXRlbVxuICAgICAgICAgIG9uU2VsZWN0PXsoKSA9PlxuICAgICAgICAgICAgdm9pZCAodW5yZWFkID8gYWN0aW9ucy5tYXJrUmVhZCh0aHJlYWRJZCkgOiBhY3Rpb25zLm1hcmtVbnJlYWQodGhyZWFkSWQpKS5jYXRjaChcbiAgICAgICAgICAgICAgKCkgPT4gdW5kZWZpbmVkLFxuICAgICAgICAgICAgKVxuICAgICAgICAgIH1cbiAgICAgICAgICBjbGFzc05hbWU9e21lbnVJdGVtQ2xhc3N9XG4gICAgICAgID5cbiAgICAgICAgICB7dW5yZWFkID8gPE1haWxPcGVuSWNvbiBjbGFzc05hbWU9XCJzaXplLTRcIiAvPiA6IDxNYWlsSWNvbiBjbGFzc05hbWU9XCJzaXplLTRcIiAvPn1cbiAgICAgICAgICB7dW5yZWFkID8gXCLmoIfkuLrlt7Lor7tcIiA6IFwi5qCH5Li65pyq6K+7XCJ9XG4gICAgICAgIDwvVGhyZWFkTGlzdEl0ZW1Nb3JlUHJpbWl0aXZlLkl0ZW0+XG4gICAgICAgIDxUaHJlYWRMaXN0SXRlbU1vcmVQcmltaXRpdmUuSXRlbVxuICAgICAgICAgIG9uU2VsZWN0PXsoKSA9PiBhY3Rpb25zLm9wZW5SZW5hbWUoeyBpZDogdGhyZWFkSWQsIHRpdGxlIH0pfVxuICAgICAgICAgIGNsYXNzTmFtZT17bWVudUl0ZW1DbGFzc31cbiAgICAgICAgPlxuICAgICAgICAgIDxQZW5jaWxJY29uIGNsYXNzTmFtZT1cInNpemUtNFwiIC8+XG4gICAgICAgICAg6YeN5ZG95ZCNXG4gICAgICAgIDwvVGhyZWFkTGlzdEl0ZW1Nb3JlUHJpbWl0aXZlLkl0ZW0+XG4gICAgICAgIDxUaHJlYWRMaXN0SXRlbU1vcmVQcmltaXRpdmUuSXRlbVxuICAgICAgICAgIG9uU2VsZWN0PXsoKSA9PiB2b2lkIGFjdGlvbnMuYXJjaGl2ZSh0aHJlYWRJZCkuY2F0Y2goKCkgPT4gdW5kZWZpbmVkKX1cbiAgICAgICAgICBjbGFzc05hbWU9e21lbnVJdGVtQ2xhc3N9XG4gICAgICAgID5cbiAgICAgICAgICA8QXJjaGl2ZUljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgLz5cbiAgICAgICAgICDlvZLmoaNcbiAgICAgICAgPC9UaHJlYWRMaXN0SXRlbU1vcmVQcmltaXRpdmUuSXRlbT5cbiAgICAgICAgPFRocmVhZExpc3RJdGVtTW9yZVByaW1pdGl2ZS5JdGVtXG4gICAgICAgICAgb25TZWxlY3Q9eygpID0+IGFjdGlvbnMucmVxdWVzdERlbGV0ZSh7IGlkOiB0aHJlYWRJZCwgdGl0bGUgfSl9XG4gICAgICAgICAgY2xhc3NOYW1lPXtjbihtZW51SXRlbUNsYXNzLCBcInRleHQtZGVzdHJ1Y3RpdmUgaG92ZXI6YmctZGVzdHJ1Y3RpdmUvMTAgaG92ZXI6dGV4dC1kZXN0cnVjdGl2ZSBmb2N1czpiZy1kZXN0cnVjdGl2ZS8xMCBmb2N1czp0ZXh0LWRlc3RydWN0aXZlXCIpfVxuICAgICAgICA+XG4gICAgICAgICAgPFRyYXNoSWNvbiBjbGFzc05hbWU9XCJzaXplLTRcIiAvPlxuICAgICAgICAgIOWIoOmZpFxuICAgICAgICA8L1RocmVhZExpc3RJdGVtTW9yZVByaW1pdGl2ZS5JdGVtPlxuICAgICAgPC9UaHJlYWRMaXN0SXRlbU1vcmVQcmltaXRpdmUuQ29udGVudD5cbiAgICA8L1RocmVhZExpc3RJdGVtTW9yZVByaW1pdGl2ZS5Sb290PlxuICApO1xufTtcbiJdfQ==