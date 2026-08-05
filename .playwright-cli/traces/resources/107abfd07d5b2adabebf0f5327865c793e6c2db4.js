import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/assistant-ui/thread-action-dialogs.tsx");const useEffect = __vite__cjsImport0_react["useEffect"]; const useRef = __vite__cjsImport0_react["useRef"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport8_react_jsxDevRuntime["jsxDEV"]; const _Fragment = __vite__cjsImport8_react_jsxDevRuntime["Fragment"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { useAssistantRuntime } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { CheckIcon, TrashIcon, XIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "/src/components/ui/alert-dialog.tsx";
import { Button } from "/src/components/ui/button.tsx";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "/src/components/ui/dialog.tsx";
import { Input } from "/src/components/ui/input.tsx";
import { THREAD_TITLE_MAX_LENGTH, isThreadUnread, withThreadUnread } from "/src/assistant/threadCatalogMetadata.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/thread-action-dialogs.tsx";
import __vite__cjsImport8_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$(), _s3 = $RefreshSig$();
function errorMessage(error) {
	return error instanceof Error && error.message ? error.message : "操作未完成，请重试。";
}
export function ThreadRenameDialog({ target, onOpenChange, onRename }) {
	_s();
	const inputRef = useRef(null);
	const [title, setTitle] = useState("");
	const [error, setError] = useState();
	const [isSubmitting, setIsSubmitting] = useState(false);
	useEffect(() => {
		setTitle(target?.title ?? "");
		setError(undefined);
		if (target) {
			queueMicrotask(() => inputRef.current?.focus());
		}
	}, [target]);
	const trimmedTitle = title.trim();
	const invalid = !target || !trimmedTitle || trimmedTitle === target.title || trimmedTitle.length > THREAD_TITLE_MAX_LENGTH;
	const handleOpenChange = (open) => {
		if (!open && !isSubmitting) {
			onOpenChange(false);
		}
	};
	const submit = async (event) => {
		event.preventDefault();
		if (invalid || !target) return;
		setIsSubmitting(true);
		setError(undefined);
		try {
			await onRename(target, trimmedTitle);
			onOpenChange(false);
		} catch (reason) {
			setError(errorMessage(reason));
		} finally {
			setIsSubmitting(false);
		}
	};
	return /* @__PURE__ */ _jsxDEV(Dialog, {
		open: target !== undefined,
		onOpenChange: handleOpenChange,
		children: /* @__PURE__ */ _jsxDEV(DialogContent, {
			showCloseButton: false,
			className: "w-[min(600px,calc(100vw-32px))] max-w-none gap-5 bg-chrome p-6 text-foreground sm:max-w-none",
			children: [
				/* @__PURE__ */ _jsxDEV(DialogHeader, { children: [/* @__PURE__ */ _jsxDEV(DialogTitle, {
					className: "text-xl font-semibold",
					children: "编辑会话标题"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 100,
					columnNumber: 11
				}, this), /* @__PURE__ */ _jsxDEV(DialogDescription, {
					className: "sr-only",
					children: "输入新的会话标题。"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 101,
					columnNumber: 11
				}, this)] }, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 99,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV(DialogClose, {
					disabled: isSubmitting,
					render: /* @__PURE__ */ _jsxDEV(Button, {
						type: "button",
						variant: "ghost",
						size: "icon",
						"aria-label": "关闭编辑",
						className: "absolute right-3 top-3"
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 108,
						columnNumber: 13
					}, this),
					children: /* @__PURE__ */ _jsxDEV(XIcon, {
						className: "size-4",
						"aria-hidden": "true"
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 117,
						columnNumber: 11
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 105,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV("form", {
					onSubmit: submit,
					children: [
						/* @__PURE__ */ _jsxDEV("label", {
							htmlFor: "thread-title",
							className: "sr-only",
							children: "会话标题"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 120,
							columnNumber: 11
						}, this),
						/* @__PURE__ */ _jsxDEV(Input, {
							ref: inputRef,
							id: "thread-title",
							value: title,
							disabled: isSubmitting,
							onChange: (event) => setTitle(event.target.value),
							"aria-invalid": Boolean(error) || trimmedTitle.length > THREAD_TITLE_MAX_LENGTH,
							className: "h-[62px] rounded-2xl bg-background px-5 text-base dark:bg-background"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 123,
							columnNumber: 11
						}, this),
						trimmedTitle.length > THREAD_TITLE_MAX_LENGTH ? /* @__PURE__ */ _jsxDEV("p", {
							className: "mt-2 text-sm text-destructive",
							role: "alert",
							children: [
								"标题不能超过 ",
								THREAD_TITLE_MAX_LENGTH,
								" 个字符。"
							]
						}, void 0, true, {
							fileName: _jsxFileName,
							lineNumber: 133,
							columnNumber: 13
						}, this) : null,
						error ? /* @__PURE__ */ _jsxDEV("p", {
							className: "mt-2 text-sm text-destructive",
							role: "alert",
							children: error
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 138,
							columnNumber: 13
						}, this) : null,
						/* @__PURE__ */ _jsxDEV(DialogFooter, {
							className: "mt-5 -mx-6 -mb-6 border-0 bg-transparent px-6 py-4",
							children: /* @__PURE__ */ _jsxDEV(Button, {
								type: "submit",
								disabled: invalid || isSubmitting,
								className: "min-w-16 bg-foreground text-background hover:bg-foreground/90",
								children: [/* @__PURE__ */ _jsxDEV(CheckIcon, {
									className: "size-4",
									"aria-hidden": "true"
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 148,
									columnNumber: 15
								}, this), "保存"]
							}, void 0, true, {
								fileName: _jsxFileName,
								lineNumber: 143,
								columnNumber: 13
							}, this)
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 142,
							columnNumber: 11
						}, this)
					]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 119,
					columnNumber: 9
				}, this)
			]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 95,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 94,
		columnNumber: 5
	}, this);
}
_s(ThreadRenameDialog, "4bhBAFo3+E9zoVUsPJdzq6iN/HM=");
_c = ThreadRenameDialog;
export function ThreadDeleteDialog({ target, onOpenChange, onDelete }) {
	_s2();
	const [error, setError] = useState();
	const [isSubmitting, setIsSubmitting] = useState(false);
	useEffect(() => {
		setError(undefined);
		setIsSubmitting(false);
	}, [target]);
	const handleOpenChange = (open) => {
		if (!open) onOpenChange(false);
	};
	const submit = async () => {
		if (!target || isSubmitting) return;
		setIsSubmitting(true);
		setError(undefined);
		try {
			await onDelete(target);
			onOpenChange(false);
		} catch (reason) {
			setError(errorMessage(reason));
		} finally {
			setIsSubmitting(false);
		}
	};
	return /* @__PURE__ */ _jsxDEV(AlertDialog, {
		open: target !== undefined,
		onOpenChange: handleOpenChange,
		children: /* @__PURE__ */ _jsxDEV(AlertDialogContent, { children: [/* @__PURE__ */ _jsxDEV(AlertDialogHeader, { children: [
			/* @__PURE__ */ _jsxDEV("div", {
				className: "flex size-10 items-center justify-center rounded-full bg-destructive/10 text-destructive",
				children: /* @__PURE__ */ _jsxDEV(TrashIcon, {
					className: "size-5",
					"aria-hidden": "true"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 198,
					columnNumber: 13
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 197,
				columnNumber: 11
			}, this),
			/* @__PURE__ */ _jsxDEV(AlertDialogTitle, { children: "永久删除此任务？" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 200,
				columnNumber: 11
			}, this),
			/* @__PURE__ */ _jsxDEV(AlertDialogDescription, { children: [
				"“",
				target?.title ?? "此任务",
				"”及 Agent Server 中的任务、消息与持久化状态将被永久删除，且无法恢复。"
			] }, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 201,
				columnNumber: 11
			}, this),
			error ? /* @__PURE__ */ _jsxDEV("p", {
				className: "text-sm text-destructive",
				role: "alert",
				children: error
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 204,
				columnNumber: 20
			}, this) : null
		] }, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 196,
			columnNumber: 9
		}, this), /* @__PURE__ */ _jsxDEV(AlertDialogFooter, { children: [/* @__PURE__ */ _jsxDEV(AlertDialogCancel, { children: isSubmitting ? "关闭" : "取消" }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 207,
			columnNumber: 11
		}, this), /* @__PURE__ */ _jsxDEV(AlertDialogAction, {
			type: "button",
			variant: "destructive",
			disabled: isSubmitting,
			onClick: () => void submit(),
			children: "永久删除"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 208,
			columnNumber: 11
		}, this)] }, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 206,
			columnNumber: 9
		}, this)] }, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 195,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 194,
		columnNumber: 5
	}, this);
}
_s2(ThreadDeleteDialog, "Zgc4S1ZgrK+wukZmm0o019yqnLY=");
_c2 = ThreadDeleteDialog;
export function useThreadActions() {
	_s3();
	const runtime = useAssistantRuntime();
	const [renameTarget, setRenameTarget] = useState();
	const [deleteTarget, setDeleteTarget] = useState();
	const getItem = (threadId) => runtime.threads.getItemById(threadId);
	const updateUnread = async (threadId, unread) => {
		const item = getItem(threadId);
		const custom = item.getState().custom;
		if (isThreadUnread(custom) === unread) return;
		await item.updateCustom(withThreadUnread(custom, unread));
	};
	const archive = async (threadId) => {
		await getItem(threadId).archive();
	};
	const unarchive = async (threadId) => {
		await getItem(threadId).unarchive();
	};
	const deleteThread = async (target) => {
		await getItem(target.id).delete();
	};
	const rename = async (target, title) => {
		await getItem(target.id).rename(title);
	};
	return {
		archive,
		deleteThread,
		dialogs: /* @__PURE__ */ _jsxDEV(_Fragment, { children: [/* @__PURE__ */ _jsxDEV(ThreadRenameDialog, {
			target: renameTarget,
			onOpenChange: (open) => !open && setRenameTarget(undefined),
			onRename: rename
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 257,
			columnNumber: 9
		}, this), /* @__PURE__ */ _jsxDEV(ThreadDeleteDialog, {
			target: deleteTarget,
			onOpenChange: (open) => !open && setDeleteTarget(undefined),
			onDelete: deleteThread
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 262,
			columnNumber: 9
		}, this)] }, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 256,
			columnNumber: 7
		}, this),
		markRead: (threadId) => updateUnread(threadId, false),
		markUnread: (threadId) => updateUnread(threadId, true),
		openRename: setRenameTarget,
		requestDelete: setDeleteTarget,
		unarchive
	};
}
_s3(useThreadActions, "b/+mz8SsLf0LXPZQP7Z6OYub8uk=", false, function() {
	return [useAssistantRuntime];
});
var _c, _c2;
$RefreshReg$(_c, "ThreadRenameDialog");
$RefreshReg$(_c2, "ThreadDeleteDialog");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/assistant-ui/thread-action-dialogs.tsx?t=1785498657891";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/thread-action-dialogs.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/thread-action-dialogs.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/thread-action-dialogs.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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Q0FBQyxRQUFRLGdCQUFnQixTQUFTO0dBQzFELFVBQVU7RUFDWDs7OztZQUNELHdCQUFDLG9CQUFEO0dBQ0UsUUFBUTtHQUNSLGVBQWUsU0FBUyxDQUFDLFFBQVEsZ0JBQWdCLFNBQVM7R0FDMUQsVUFBVTtFQUNYOzs7O1VBQ0Q7Ozs7O0VBRUosV0FBVyxhQUFxQixhQUFhLFVBQVUsS0FBSztFQUM1RCxhQUFhLGFBQXFCLGFBQWEsVUFBVSxJQUFJO0VBQzdELFlBQVk7RUFDWixlQUFlO0VBQ2Y7Q0FDRjtBQUNGIiwibmFtZXMiOltdLCJzb3VyY2VzIjpbInRocmVhZC1hY3Rpb24tZGlhbG9ncy50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHsgdXNlRWZmZWN0LCB1c2VSZWYsIHVzZVN0YXRlIH0gZnJvbSBcInJlYWN0XCI7XG5pbXBvcnQgeyB1c2VBc3Npc3RhbnRSdW50aW1lIH0gZnJvbSBcIkBhc3Npc3RhbnQtdWkvcmVhY3RcIjtcbmltcG9ydCB7IENoZWNrSWNvbiwgVHJhc2hJY29uLCBYSWNvbiB9IGZyb20gXCJsdWNpZGUtcmVhY3RcIjtcbmltcG9ydCB7XG4gIEFsZXJ0RGlhbG9nLFxuICBBbGVydERpYWxvZ0FjdGlvbixcbiAgQWxlcnREaWFsb2dDYW5jZWwsXG4gIEFsZXJ0RGlhbG9nQ29udGVudCxcbiAgQWxlcnREaWFsb2dEZXNjcmlwdGlvbixcbiAgQWxlcnREaWFsb2dGb290ZXIsXG4gIEFsZXJ0RGlhbG9nSGVhZGVyLFxuICBBbGVydERpYWxvZ1RpdGxlLFxufSBmcm9tIFwiQC9jb21wb25lbnRzL3VpL2FsZXJ0LWRpYWxvZ1wiO1xuaW1wb3J0IHsgQnV0dG9uIH0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9idXR0b25cIjtcbmltcG9ydCB7XG4gIERpYWxvZyxcbiAgRGlhbG9nQ2xvc2UsXG4gIERpYWxvZ0NvbnRlbnQsXG4gIERpYWxvZ0Rlc2NyaXB0aW9uLFxuICBEaWFsb2dGb290ZXIsXG4gIERpYWxvZ0hlYWRlcixcbiAgRGlhbG9nVGl0bGUsXG59IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvZGlhbG9nXCI7XG5pbXBvcnQgeyBJbnB1dCB9IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvaW5wdXRcIjtcbmltcG9ydCB7XG4gIFRIUkVBRF9USVRMRV9NQVhfTEVOR1RILFxuICBpc1RocmVhZFVucmVhZCxcbiAgd2l0aFRocmVhZFVucmVhZCxcbn0gZnJvbSBcIkAvYXNzaXN0YW50L3RocmVhZENhdGFsb2dNZXRhZGF0YVwiO1xuXG5leHBvcnQgdHlwZSBUaHJlYWRBY3Rpb25UYXJnZXQgPSB7XG4gIGlkOiBzdHJpbmc7XG4gIHRpdGxlOiBzdHJpbmc7XG59O1xuXG5mdW5jdGlvbiBlcnJvck1lc3NhZ2UoZXJyb3I6IHVua25vd24pOiBzdHJpbmcge1xuICByZXR1cm4gZXJyb3IgaW5zdGFuY2VvZiBFcnJvciAmJiBlcnJvci5tZXNzYWdlXG4gICAgPyBlcnJvci5tZXNzYWdlXG4gICAgOiBcIuaTjeS9nOacquWujOaIkO+8jOivt+mHjeivleOAglwiO1xufVxuXG5leHBvcnQgZnVuY3Rpb24gVGhyZWFkUmVuYW1lRGlhbG9nKHtcbiAgdGFyZ2V0LFxuICBvbk9wZW5DaGFuZ2UsXG4gIG9uUmVuYW1lLFxufToge1xuICB0YXJnZXQ6IFRocmVhZEFjdGlvblRhcmdldCB8IHVuZGVmaW5lZDtcbiAgb25PcGVuQ2hhbmdlOiAob3BlbjogYm9vbGVhbikgPT4gdm9pZDtcbiAgb25SZW5hbWU6ICh0YXJnZXQ6IFRocmVhZEFjdGlvblRhcmdldCwgdGl0bGU6IHN0cmluZykgPT4gUHJvbWlzZTx2b2lkPjtcbn0pIHtcbiAgY29uc3QgaW5wdXRSZWYgPSB1c2VSZWY8SFRNTElucHV0RWxlbWVudD4obnVsbCk7XG4gIGNvbnN0IFt0aXRsZSwgc2V0VGl0bGVdID0gdXNlU3RhdGUoXCJcIik7XG4gIGNvbnN0IFtlcnJvciwgc2V0RXJyb3JdID0gdXNlU3RhdGU8c3RyaW5nPigpO1xuICBjb25zdCBbaXNTdWJtaXR0aW5nLCBzZXRJc1N1Ym1pdHRpbmddID0gdXNlU3RhdGUoZmFsc2UpO1xuXG4gIHVzZUVmZmVjdCgoKSA9PiB7XG4gICAgc2V0VGl0bGUodGFyZ2V0Py50aXRsZSA/PyBcIlwiKTtcbiAgICBzZXRFcnJvcih1bmRlZmluZWQpO1xuICAgIGlmICh0YXJnZXQpIHtcbiAgICAgIHF1ZXVlTWljcm90YXNrKCgpID0+IGlucHV0UmVmLmN1cnJlbnQ/LmZvY3VzKCkpO1xuICAgIH1cbiAgfSwgW3RhcmdldF0pO1xuXG4gIGNvbnN0IHRyaW1tZWRUaXRsZSA9IHRpdGxlLnRyaW0oKTtcbiAgY29uc3QgaW52YWxpZCA9XG4gICAgIXRhcmdldCB8fFxuICAgICF0cmltbWVkVGl0bGUgfHxcbiAgICB0cmltbWVkVGl0bGUgPT09IHRhcmdldC50aXRsZSB8fFxuICAgIHRyaW1tZWRUaXRsZS5sZW5ndGggPiBUSFJFQURfVElUTEVfTUFYX0xFTkdUSDtcblxuICBjb25zdCBoYW5kbGVPcGVuQ2hhbmdlID0gKG9wZW46IGJvb2xlYW4pID0+IHtcbiAgICBpZiAoIW9wZW4gJiYgIWlzU3VibWl0dGluZykge1xuICAgICAgb25PcGVuQ2hhbmdlKGZhbHNlKTtcbiAgICB9XG4gIH07XG5cbiAgY29uc3Qgc3VibWl0ID0gYXN5bmMgKGV2ZW50OiBSZWFjdC5Gb3JtRXZlbnQ8SFRNTEZvcm1FbGVtZW50PikgPT4ge1xuICAgIGV2ZW50LnByZXZlbnREZWZhdWx0KCk7XG4gICAgaWYgKGludmFsaWQgfHwgIXRhcmdldCkgcmV0dXJuO1xuXG4gICAgc2V0SXNTdWJtaXR0aW5nKHRydWUpO1xuICAgIHNldEVycm9yKHVuZGVmaW5lZCk7XG4gICAgdHJ5IHtcbiAgICAgIGF3YWl0IG9uUmVuYW1lKHRhcmdldCwgdHJpbW1lZFRpdGxlKTtcbiAgICAgIG9uT3BlbkNoYW5nZShmYWxzZSk7XG4gICAgfSBjYXRjaCAocmVhc29uKSB7XG4gICAgICBzZXRFcnJvcihlcnJvck1lc3NhZ2UocmVhc29uKSk7XG4gICAgfSBmaW5hbGx5IHtcbiAgICAgIHNldElzU3VibWl0dGluZyhmYWxzZSk7XG4gICAgfVxuICB9O1xuXG4gIHJldHVybiAoXG4gICAgPERpYWxvZyBvcGVuPXt0YXJnZXQgIT09IHVuZGVmaW5lZH0gb25PcGVuQ2hhbmdlPXtoYW5kbGVPcGVuQ2hhbmdlfT5cbiAgICAgIDxEaWFsb2dDb250ZW50XG4gICAgICAgIHNob3dDbG9zZUJ1dHRvbj17ZmFsc2V9XG4gICAgICAgIGNsYXNzTmFtZT1cInctW21pbig2MDBweCxjYWxjKDEwMHZ3LTMycHgpKV0gbWF4LXctbm9uZSBnYXAtNSBiZy1jaHJvbWUgcC02IHRleHQtZm9yZWdyb3VuZCBzbTptYXgtdy1ub25lXCJcbiAgICAgID5cbiAgICAgICAgPERpYWxvZ0hlYWRlcj5cbiAgICAgICAgICA8RGlhbG9nVGl0bGUgY2xhc3NOYW1lPVwidGV4dC14bCBmb250LXNlbWlib2xkXCI+57yW6L6R5Lya6K+d5qCH6aKYPC9EaWFsb2dUaXRsZT5cbiAgICAgICAgICA8RGlhbG9nRGVzY3JpcHRpb24gY2xhc3NOYW1lPVwic3Itb25seVwiPlxuICAgICAgICAgICAg6L6T5YWl5paw55qE5Lya6K+d5qCH6aKY44CCXG4gICAgICAgICAgPC9EaWFsb2dEZXNjcmlwdGlvbj5cbiAgICAgICAgPC9EaWFsb2dIZWFkZXI+XG4gICAgICAgIDxEaWFsb2dDbG9zZVxuICAgICAgICAgIGRpc2FibGVkPXtpc1N1Ym1pdHRpbmd9XG4gICAgICAgICAgcmVuZGVyPXtcbiAgICAgICAgICAgIDxCdXR0b25cbiAgICAgICAgICAgICAgdHlwZT1cImJ1dHRvblwiXG4gICAgICAgICAgICAgIHZhcmlhbnQ9XCJnaG9zdFwiXG4gICAgICAgICAgICAgIHNpemU9XCJpY29uXCJcbiAgICAgICAgICAgICAgYXJpYS1sYWJlbD1cIuWFs+mXree8lui+kVwiXG4gICAgICAgICAgICAgIGNsYXNzTmFtZT1cImFic29sdXRlIHJpZ2h0LTMgdG9wLTNcIlxuICAgICAgICAgICAgLz5cbiAgICAgICAgICB9XG4gICAgICAgID5cbiAgICAgICAgICA8WEljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgYXJpYS1oaWRkZW49XCJ0cnVlXCIgLz5cbiAgICAgICAgPC9EaWFsb2dDbG9zZT5cbiAgICAgICAgPGZvcm0gb25TdWJtaXQ9e3N1Ym1pdH0+XG4gICAgICAgICAgPGxhYmVsIGh0bWxGb3I9XCJ0aHJlYWQtdGl0bGVcIiBjbGFzc05hbWU9XCJzci1vbmx5XCI+XG4gICAgICAgICAgICDkvJror53moIfpophcbiAgICAgICAgICA8L2xhYmVsPlxuICAgICAgICAgIDxJbnB1dFxuICAgICAgICAgICAgcmVmPXtpbnB1dFJlZn1cbiAgICAgICAgICAgIGlkPVwidGhyZWFkLXRpdGxlXCJcbiAgICAgICAgICAgIHZhbHVlPXt0aXRsZX1cbiAgICAgICAgICAgIGRpc2FibGVkPXtpc1N1Ym1pdHRpbmd9XG4gICAgICAgICAgICBvbkNoYW5nZT17KGV2ZW50KSA9PiBzZXRUaXRsZShldmVudC50YXJnZXQudmFsdWUpfVxuICAgICAgICAgICAgYXJpYS1pbnZhbGlkPXtCb29sZWFuKGVycm9yKSB8fCB0cmltbWVkVGl0bGUubGVuZ3RoID4gVEhSRUFEX1RJVExFX01BWF9MRU5HVEh9XG4gICAgICAgICAgICBjbGFzc05hbWU9XCJoLVs2MnB4XSByb3VuZGVkLTJ4bCBiZy1iYWNrZ3JvdW5kIHB4LTUgdGV4dC1iYXNlIGRhcms6YmctYmFja2dyb3VuZFwiXG4gICAgICAgICAgLz5cbiAgICAgICAgICB7dHJpbW1lZFRpdGxlLmxlbmd0aCA+IFRIUkVBRF9USVRMRV9NQVhfTEVOR1RIID8gKFxuICAgICAgICAgICAgPHAgY2xhc3NOYW1lPVwibXQtMiB0ZXh0LXNtIHRleHQtZGVzdHJ1Y3RpdmVcIiByb2xlPVwiYWxlcnRcIj5cbiAgICAgICAgICAgICAg5qCH6aKY5LiN6IO96LaF6L+HIHtUSFJFQURfVElUTEVfTUFYX0xFTkdUSH0g5Liq5a2X56ym44CCXG4gICAgICAgICAgICA8L3A+XG4gICAgICAgICAgKSA6IG51bGx9XG4gICAgICAgICAge2Vycm9yID8gKFxuICAgICAgICAgICAgPHAgY2xhc3NOYW1lPVwibXQtMiB0ZXh0LXNtIHRleHQtZGVzdHJ1Y3RpdmVcIiByb2xlPVwiYWxlcnRcIj5cbiAgICAgICAgICAgICAge2Vycm9yfVxuICAgICAgICAgICAgPC9wPlxuICAgICAgICAgICkgOiBudWxsfVxuICAgICAgICAgIDxEaWFsb2dGb290ZXIgY2xhc3NOYW1lPVwibXQtNSAtbXgtNiAtbWItNiBib3JkZXItMCBiZy10cmFuc3BhcmVudCBweC02IHB5LTRcIj5cbiAgICAgICAgICAgIDxCdXR0b25cbiAgICAgICAgICAgICAgdHlwZT1cInN1Ym1pdFwiXG4gICAgICAgICAgICAgIGRpc2FibGVkPXtpbnZhbGlkIHx8IGlzU3VibWl0dGluZ31cbiAgICAgICAgICAgICAgY2xhc3NOYW1lPVwibWluLXctMTYgYmctZm9yZWdyb3VuZCB0ZXh0LWJhY2tncm91bmQgaG92ZXI6YmctZm9yZWdyb3VuZC85MFwiXG4gICAgICAgICAgICA+XG4gICAgICAgICAgICAgIDxDaGVja0ljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgYXJpYS1oaWRkZW49XCJ0cnVlXCIgLz5cbiAgICAgICAgICAgICAg5L+d5a2YXG4gICAgICAgICAgICA8L0J1dHRvbj5cbiAgICAgICAgICA8L0RpYWxvZ0Zvb3Rlcj5cbiAgICAgICAgPC9mb3JtPlxuICAgICAgPC9EaWFsb2dDb250ZW50PlxuICAgIDwvRGlhbG9nPlxuICApO1xufVxuXG5leHBvcnQgZnVuY3Rpb24gVGhyZWFkRGVsZXRlRGlhbG9nKHtcbiAgdGFyZ2V0LFxuICBvbk9wZW5DaGFuZ2UsXG4gIG9uRGVsZXRlLFxufToge1xuICB0YXJnZXQ6IFRocmVhZEFjdGlvblRhcmdldCB8IHVuZGVmaW5lZDtcbiAgb25PcGVuQ2hhbmdlOiAob3BlbjogYm9vbGVhbikgPT4gdm9pZDtcbiAgb25EZWxldGU6ICh0YXJnZXQ6IFRocmVhZEFjdGlvblRhcmdldCkgPT4gUHJvbWlzZTx2b2lkPjtcbn0pIHtcbiAgY29uc3QgW2Vycm9yLCBzZXRFcnJvcl0gPSB1c2VTdGF0ZTxzdHJpbmc+KCk7XG4gIGNvbnN0IFtpc1N1Ym1pdHRpbmcsIHNldElzU3VibWl0dGluZ10gPSB1c2VTdGF0ZShmYWxzZSk7XG5cbiAgdXNlRWZmZWN0KCgpID0+IHtcbiAgICBzZXRFcnJvcih1bmRlZmluZWQpO1xuICAgIHNldElzU3VibWl0dGluZyhmYWxzZSk7XG4gIH0sIFt0YXJnZXRdKTtcblxuICBjb25zdCBoYW5kbGVPcGVuQ2hhbmdlID0gKG9wZW46IGJvb2xlYW4pID0+IHtcbiAgICBpZiAoIW9wZW4pIG9uT3BlbkNoYW5nZShmYWxzZSk7XG4gIH07XG5cbiAgY29uc3Qgc3VibWl0ID0gYXN5bmMgKCkgPT4ge1xuICAgIGlmICghdGFyZ2V0IHx8IGlzU3VibWl0dGluZykgcmV0dXJuO1xuICAgIHNldElzU3VibWl0dGluZyh0cnVlKTtcbiAgICBzZXRFcnJvcih1bmRlZmluZWQpO1xuICAgIHRyeSB7XG4gICAgICBhd2FpdCBvbkRlbGV0ZSh0YXJnZXQpO1xuICAgICAgb25PcGVuQ2hhbmdlKGZhbHNlKTtcbiAgICB9IGNhdGNoIChyZWFzb24pIHtcbiAgICAgIHNldEVycm9yKGVycm9yTWVzc2FnZShyZWFzb24pKTtcbiAgICB9IGZpbmFsbHkge1xuICAgICAgc2V0SXNTdWJtaXR0aW5nKGZhbHNlKTtcbiAgICB9XG4gIH07XG5cbiAgcmV0dXJuIChcbiAgICA8QWxlcnREaWFsb2cgb3Blbj17dGFyZ2V0ICE9PSB1bmRlZmluZWR9IG9uT3BlbkNoYW5nZT17aGFuZGxlT3BlbkNoYW5nZX0+XG4gICAgICA8QWxlcnREaWFsb2dDb250ZW50PlxuICAgICAgICA8QWxlcnREaWFsb2dIZWFkZXI+XG4gICAgICAgICAgPGRpdiBjbGFzc05hbWU9XCJmbGV4IHNpemUtMTAgaXRlbXMtY2VudGVyIGp1c3RpZnktY2VudGVyIHJvdW5kZWQtZnVsbCBiZy1kZXN0cnVjdGl2ZS8xMCB0ZXh0LWRlc3RydWN0aXZlXCI+XG4gICAgICAgICAgICA8VHJhc2hJY29uIGNsYXNzTmFtZT1cInNpemUtNVwiIGFyaWEtaGlkZGVuPVwidHJ1ZVwiIC8+XG4gICAgICAgICAgPC9kaXY+XG4gICAgICAgICAgPEFsZXJ0RGlhbG9nVGl0bGU+5rC45LmF5Yig6Zmk5q2k5Lu75Yqh77yfPC9BbGVydERpYWxvZ1RpdGxlPlxuICAgICAgICAgIDxBbGVydERpYWxvZ0Rlc2NyaXB0aW9uPlxuICAgICAgICAgICAg4oCce3RhcmdldD8udGl0bGUgPz8gXCLmraTku7vliqFcIn3igJ3lj4ogQWdlbnQgU2VydmVyIOS4reeahOS7u+WKoeOAgea2iOaBr+S4juaMgeS5heWMlueKtuaAgeWwhuiiq+awuOS5heWIoOmZpO+8jOS4lOaXoOazleaBouWkjeOAglxuICAgICAgICAgIDwvQWxlcnREaWFsb2dEZXNjcmlwdGlvbj5cbiAgICAgICAgICB7ZXJyb3IgPyA8cCBjbGFzc05hbWU9XCJ0ZXh0LXNtIHRleHQtZGVzdHJ1Y3RpdmVcIiByb2xlPVwiYWxlcnRcIj57ZXJyb3J9PC9wPiA6IG51bGx9XG4gICAgICAgIDwvQWxlcnREaWFsb2dIZWFkZXI+XG4gICAgICAgIDxBbGVydERpYWxvZ0Zvb3Rlcj5cbiAgICAgICAgICA8QWxlcnREaWFsb2dDYW5jZWw+e2lzU3VibWl0dGluZyA/IFwi5YWz6ZetXCIgOiBcIuWPlua2iFwifTwvQWxlcnREaWFsb2dDYW5jZWw+XG4gICAgICAgICAgPEFsZXJ0RGlhbG9nQWN0aW9uXG4gICAgICAgICAgICB0eXBlPVwiYnV0dG9uXCJcbiAgICAgICAgICAgIHZhcmlhbnQ9XCJkZXN0cnVjdGl2ZVwiXG4gICAgICAgICAgICBkaXNhYmxlZD17aXNTdWJtaXR0aW5nfVxuICAgICAgICAgICAgb25DbGljaz17KCkgPT4gdm9pZCBzdWJtaXQoKX1cbiAgICAgICAgICA+XG4gICAgICAgICAgICDmsLjkuYXliKDpmaRcbiAgICAgICAgICA8L0FsZXJ0RGlhbG9nQWN0aW9uPlxuICAgICAgICA8L0FsZXJ0RGlhbG9nRm9vdGVyPlxuICAgICAgPC9BbGVydERpYWxvZ0NvbnRlbnQ+XG4gICAgPC9BbGVydERpYWxvZz5cbiAgKTtcbn1cblxuZXhwb3J0IGZ1bmN0aW9uIHVzZVRocmVhZEFjdGlvbnMoKSB7XG4gIGNvbnN0IHJ1bnRpbWUgPSB1c2VBc3Npc3RhbnRSdW50aW1lKCk7XG4gIGNvbnN0IFtyZW5hbWVUYXJnZXQsIHNldFJlbmFtZVRhcmdldF0gPSB1c2VTdGF0ZTxUaHJlYWRBY3Rpb25UYXJnZXQ+KCk7XG4gIGNvbnN0IFtkZWxldGVUYXJnZXQsIHNldERlbGV0ZVRhcmdldF0gPSB1c2VTdGF0ZTxUaHJlYWRBY3Rpb25UYXJnZXQ+KCk7XG5cbiAgY29uc3QgZ2V0SXRlbSA9ICh0aHJlYWRJZDogc3RyaW5nKSA9PiBydW50aW1lLnRocmVhZHMuZ2V0SXRlbUJ5SWQodGhyZWFkSWQpO1xuXG4gIGNvbnN0IHVwZGF0ZVVucmVhZCA9IGFzeW5jICh0aHJlYWRJZDogc3RyaW5nLCB1bnJlYWQ6IGJvb2xlYW4pID0+IHtcbiAgICBjb25zdCBpdGVtID0gZ2V0SXRlbSh0aHJlYWRJZCk7XG4gICAgY29uc3QgY3VzdG9tID0gaXRlbS5nZXRTdGF0ZSgpLmN1c3RvbTtcbiAgICBpZiAoaXNUaHJlYWRVbnJlYWQoY3VzdG9tKSA9PT0gdW5yZWFkKSByZXR1cm47XG4gICAgYXdhaXQgaXRlbS51cGRhdGVDdXN0b20od2l0aFRocmVhZFVucmVhZChjdXN0b20sIHVucmVhZCkpO1xuICB9O1xuXG4gIGNvbnN0IGFyY2hpdmUgPSBhc3luYyAodGhyZWFkSWQ6IHN0cmluZykgPT4ge1xuICAgIGF3YWl0IGdldEl0ZW0odGhyZWFkSWQpLmFyY2hpdmUoKTtcbiAgfTtcblxuICBjb25zdCB1bmFyY2hpdmUgPSBhc3luYyAodGhyZWFkSWQ6IHN0cmluZykgPT4ge1xuICAgIGF3YWl0IGdldEl0ZW0odGhyZWFkSWQpLnVuYXJjaGl2ZSgpO1xuICB9O1xuXG4gIGNvbnN0IGRlbGV0ZVRocmVhZCA9IGFzeW5jICh0YXJnZXQ6IFRocmVhZEFjdGlvblRhcmdldCkgPT4ge1xuICAgIGF3YWl0IGdldEl0ZW0odGFyZ2V0LmlkKS5kZWxldGUoKTtcbiAgfTtcblxuICBjb25zdCByZW5hbWUgPSBhc3luYyAodGFyZ2V0OiBUaHJlYWRBY3Rpb25UYXJnZXQsIHRpdGxlOiBzdHJpbmcpID0+IHtcbiAgICBhd2FpdCBnZXRJdGVtKHRhcmdldC5pZCkucmVuYW1lKHRpdGxlKTtcbiAgfTtcblxuICByZXR1cm4ge1xuICAgIGFyY2hpdmUsXG4gICAgZGVsZXRlVGhyZWFkLFxuICAgIGRpYWxvZ3M6IChcbiAgICAgIDw+XG4gICAgICAgIDxUaHJlYWRSZW5hbWVEaWFsb2dcbiAgICAgICAgICB0YXJnZXQ9e3JlbmFtZVRhcmdldH1cbiAgICAgICAgICBvbk9wZW5DaGFuZ2U9eyhvcGVuKSA9PiAhb3BlbiAmJiBzZXRSZW5hbWVUYXJnZXQodW5kZWZpbmVkKX1cbiAgICAgICAgICBvblJlbmFtZT17cmVuYW1lfVxuICAgICAgICAvPlxuICAgICAgICA8VGhyZWFkRGVsZXRlRGlhbG9nXG4gICAgICAgICAgdGFyZ2V0PXtkZWxldGVUYXJnZXR9XG4gICAgICAgICAgb25PcGVuQ2hhbmdlPXsob3BlbikgPT4gIW9wZW4gJiYgc2V0RGVsZXRlVGFyZ2V0KHVuZGVmaW5lZCl9XG4gICAgICAgICAgb25EZWxldGU9e2RlbGV0ZVRocmVhZH1cbiAgICAgICAgLz5cbiAgICAgIDwvPlxuICAgICksXG4gICAgbWFya1JlYWQ6ICh0aHJlYWRJZDogc3RyaW5nKSA9PiB1cGRhdGVVbnJlYWQodGhyZWFkSWQsIGZhbHNlKSxcbiAgICBtYXJrVW5yZWFkOiAodGhyZWFkSWQ6IHN0cmluZykgPT4gdXBkYXRlVW5yZWFkKHRocmVhZElkLCB0cnVlKSxcbiAgICBvcGVuUmVuYW1lOiBzZXRSZW5hbWVUYXJnZXQsXG4gICAgcmVxdWVzdERlbGV0ZTogc2V0RGVsZXRlVGFyZ2V0LFxuICAgIHVuYXJjaGl2ZSxcbiAgfTtcbn1cbiJdfQ==