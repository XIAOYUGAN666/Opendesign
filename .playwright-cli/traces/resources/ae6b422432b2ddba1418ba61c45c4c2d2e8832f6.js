import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/assistant-ui/thread.tsx");const createContext = __vite__cjsImport14_react["createContext"]; const useCallback = __vite__cjsImport14_react["useCallback"]; const useContext = __vite__cjsImport14_react["useContext"]; const useEffect = __vite__cjsImport14_react["useEffect"]; const useRef = __vite__cjsImport14_react["useRef"]; const useState = __vite__cjsImport14_react["useState"];const _jsxDEV = __vite__cjsImport15_react_jsxDevRuntime["jsxDEV"]; const _Fragment = __vite__cjsImport15_react_jsxDevRuntime["Fragment"];import { ComposerAddAttachment, ComposerAttachments, UserMessageAttachments } from "/src/components/assistant-ui/attachment.tsx";
import { Reasoning, ReasoningContent, ReasoningRoot, ReasoningText, ReasoningTrigger } from "/src/components/assistant-ui/reasoning.tsx";
import { DotMatrix } from "/src/components/assistant-ui/dot-matrix.tsx";
import { ToolFallback } from "/src/components/assistant-ui/tool-fallback.tsx";
import { ToolGroupContent, ToolGroupRoot, ToolGroupTrigger } from "/src/components/assistant-ui/tool-group.tsx";
import { StreamdownText } from "/src/components/assistant-ui/streamdown-text.tsx";
import { TooltipIconButton } from "/src/components/assistant-ui/tooltip-icon-button.tsx";
import { Button } from "/src/components/ui/button.tsx";
import { cn } from "/src/lib/utils.ts";
import { useApprovalRuntime } from "/src/assistant/approval/ApprovalRuntimeProvider.tsx";
import { ThreadRuntimeStatus } from "/src/assistant/ThreadRuntimeStatus.tsx";
import { ActionBarPrimitive, AuiIf, BranchPickerPrimitive, ComposerPrimitive, ErrorPrimitive, groupPartByType, MessagePrimitive, SuggestionPrimitive, ThreadPrimitive, useAui, useAuiState } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { useLangChainStream } from "/node_modules/.vite/deps/@assistant-ui_react-langchain.js?v=b3a8897f";
import { ArrowDownIcon, ArrowUpIcon, CheckIcon, ChevronLeftIcon, ChevronRightIcon, ClipboardIcon, DownloadIcon, MicIcon, PencilIcon, RefreshCwIcon, SquareIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import __vite__cjsImport14_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/thread.tsx";
import __vite__cjsImport15_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$(), _s3 = $RefreshSig$(), _s4 = $RefreshSig$(), _s5 = $RefreshSig$(), _s6 = $RefreshSig$(), _s7 = $RefreshSig$();
const EMPTY_COMPONENTS = {};
const ThreadComponentsContext = createContext(EMPTY_COMPONENTS);
_c = ThreadComponentsContext;
// Startup exposes a loading placeholder thread; treat it as a new chat so
// the composer mounts centered. Loads after startup keep the docked layout.
const isNewChatView = (s) => s.thread.messages.length === 0 && (!s.thread.isLoading || s.threads.isLoading);
function firstSendError(error) {
	return error instanceof Error && error.message ? error.message : "无法创建任务，请重试。";
}
function useFirstSendGate() {
	_s();
	const aui = useAui();
	const localId = useAuiState((state) => state.threadListItem.id);
	const status = useAuiState((state) => state.threadListItem.status);
	const streamThreadId = useLangChainStream()?.threadId;
	const inFlight = useRef(undefined);
	const [pending, setPending] = useState();
	const [error, setError] = useState();
	const intercept = useCallback((event) => {
		if (status !== "new" && inFlight.current === undefined) return;
		event.preventDefault();
		if (inFlight.current !== undefined) return;
		const request = { localId };
		inFlight.current = request;
		setPending(request);
		setError(undefined);
		void aui.threadListItem().initialize().then(({ remoteId, externalId }) => {
			const ready = {
				localId,
				serverId: externalId ?? remoteId
			};
			inFlight.current = ready;
			setPending(ready);
		}).catch((reason) => {
			inFlight.current = undefined;
			setPending(undefined);
			setError(firstSendError(reason));
		});
	}, [
		aui,
		localId,
		status
	]);
	useEffect(() => {
		if (pending?.serverId === undefined) return;
		if (pending.localId !== localId) {
			inFlight.current = undefined;
			setPending(undefined);
			return;
		}
		if (streamThreadId !== pending.serverId) return;
		aui.composer().send();
		inFlight.current = undefined;
		setPending(undefined);
	}, [
		aui,
		localId,
		pending,
		streamThreadId
	]);
	useEffect(() => {
		setError(undefined);
	}, [localId]);
	return {
		error,
		intercept
	};
}
_s(useFirstSendGate, "0piUuZHvjqv1hKdeLQEtmBOdxIk=", false, function() {
	return [
		useAui,
		useAuiState,
		useAuiState,
		useLangChainStream
	];
});
export const Thread = ({ components = EMPTY_COMPONENTS, approvalDock, composerModelSelector, composerToolbar }) => {
	_s2();
	const isEmpty = useAuiState(isNewChatView);
	return /* @__PURE__ */ _jsxDEV(ThreadComponentsContext.Provider, {
		value: components,
		children: /* @__PURE__ */ _jsxDEV(ThreadRoot, {
			isEmpty,
			approvalDock,
			composerModelSelector,
			composerToolbar
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 188,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 187,
		columnNumber: 5
	}, this);
};
_s2(Thread, "iNHTDx1GGQn8W1bvzLaGHkzlSro=", false, function() {
	return [useAuiState];
});
_c2 = Thread;
const ThreadRoot = ({ isEmpty, approvalDock, composerModelSelector, composerToolbar }) => {
	_s3();
	const { Welcome = ThreadWelcome } = useContext(ThreadComponentsContext);
	return /* @__PURE__ */ _jsxDEV(ThreadPrimitive.Root, {
		className: "aui-root aui-thread-root bg-background @container flex h-full min-w-0 flex-col",
		style: {
			["--thread-max-width"]: "44rem",
			["--composer-bg"]: "color-mix(in oklab, var(--color-muted) 30%, var(--color-background))",
			["--composer-radius"]: "1.5rem",
			["--composer-padding"]: "8px"
		},
		children: /* @__PURE__ */ _jsxDEV(ThreadPrimitive.Viewport, {
			turnAnchor: "top",
			"data-slot": "aui_thread-viewport",
			className: "relative flex min-w-0 flex-1 flex-col overflow-x-hidden overflow-y-scroll scroll-smooth",
			children: /* @__PURE__ */ _jsxDEV("div", {
				className: cn("mx-auto flex w-full max-w-(--thread-max-width) flex-1 flex-col px-4 pt-4", isEmpty && "justify-center"),
				children: [
					/* @__PURE__ */ _jsxDEV(ThreadRuntimeStatus, {}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 228,
						columnNumber: 11
					}, this),
					/* @__PURE__ */ _jsxDEV(AuiIf, {
						condition: isNewChatView,
						children: /* @__PURE__ */ _jsxDEV(Welcome, {}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 230,
							columnNumber: 13
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 229,
						columnNumber: 11
					}, this),
					/* @__PURE__ */ _jsxDEV("div", {
						"data-slot": "aui_message-group",
						className: "mb-14 flex flex-col gap-y-6 empty:hidden",
						children: /* @__PURE__ */ _jsxDEV(ThreadPrimitive.Messages, { children: () => /* @__PURE__ */ _jsxDEV(ThreadMessage, {}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 238,
							columnNumber: 22
						}, this) }, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 237,
							columnNumber: 13
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 233,
						columnNumber: 11
					}, this),
					/* @__PURE__ */ _jsxDEV(ThreadPrimitive.ViewportFooter, {
						className: cn("aui-thread-viewport-footer bg-background flex flex-col gap-4 overflow-visible pb-4 md:pb-6", !isEmpty && "sticky bottom-0 mt-auto rounded-t-(--composer-radius)"),
						children: [
							/* @__PURE__ */ _jsxDEV(ThreadScrollToBottom, {}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 249,
								columnNumber: 13
							}, this),
							approvalDock,
							/* @__PURE__ */ _jsxDEV(Composer, {
								modelSelector: composerModelSelector,
								toolbar: composerToolbar
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 251,
								columnNumber: 13
							}, this),
							/* @__PURE__ */ _jsxDEV(AuiIf, {
								condition: (s) => isNewChatView(s) && s.composer.isEmpty,
								children: /* @__PURE__ */ _jsxDEV(ThreadSuggestions, {}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 256,
									columnNumber: 15
								}, this)
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 255,
								columnNumber: 13
							}, this)
						]
					}, void 0, true, {
						fileName: _jsxFileName,
						lineNumber: 242,
						columnNumber: 11
					}, this)
				]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 222,
				columnNumber: 9
			}, this)
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 217,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 207,
		columnNumber: 5
	}, this);
};
_s3(ThreadRoot, "s649FEug4AJsosqqd0txGfAdH2s=");
_c3 = ThreadRoot;
const ThreadMessage = () => {
	_s4();
	const { AssistantMessage: AssistantMessageComponent = AssistantMessage } = useContext(ThreadComponentsContext);
	const role = useAuiState((s) => s.message.role);
	const isEditing = useAuiState((s) => s.message.composer.isEditing);
	if (isEditing) return /* @__PURE__ */ _jsxDEV(EditComposer, {}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 271,
		columnNumber: 25
	}, this);
	if (role === "user") return /* @__PURE__ */ _jsxDEV(UserMessage, {}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 272,
		columnNumber: 31
	}, this);
	return /* @__PURE__ */ _jsxDEV(AssistantMessageComponent, {}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 273,
		columnNumber: 10
	}, this);
};
_s4(ThreadMessage, "UHZfFz2DZMbtRK+88GyRUbQ0XUw=", false, function() {
	return [useAuiState, useAuiState];
});
_c4 = ThreadMessage;
const ThreadScrollToBottom = () => {
	return /* @__PURE__ */ _jsxDEV(ThreadPrimitive.ScrollToBottom, {
		render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, {
			tooltip: "滚动到底部",
			variant: "outline",
			className: "aui-thread-scroll-to-bottom dark:border-border dark:bg-background dark:hover:bg-accent absolute -top-12 z-10 self-center rounded-full p-4 disabled:invisible"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 278,
			columnNumber: 45
		}, this),
		children: /* @__PURE__ */ _jsxDEV(ArrowDownIcon, {}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 278,
			columnNumber: 271
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 278,
		columnNumber: 5
	}, this);
};
_c5 = ThreadScrollToBottom;
const ThreadWelcome = () => {
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "aui-thread-welcome-root mb-6 flex flex-col items-center px-4 text-center",
		children: /* @__PURE__ */ _jsxDEV("h1", {
			className: "aui-thread-welcome-message-inner fade-in slide-in-from-bottom-1 animate-in fill-mode-both text-2xl font-semibold duration-200",
			children: "今天要处理什么？"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 285,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 284,
		columnNumber: 5
	}, this);
};
_c6 = ThreadWelcome;
const ThreadSuggestions = () => {
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "aui-thread-welcome-suggestions flex w-full flex-wrap items-center justify-center gap-2 px-4",
		children: /* @__PURE__ */ _jsxDEV(ThreadPrimitive.Suggestions, { children: () => /* @__PURE__ */ _jsxDEV(ThreadSuggestionItem, {}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 296,
			columnNumber: 16
		}, this) }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 295,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 294,
		columnNumber: 5
	}, this);
};
_c7 = ThreadSuggestions;
const ThreadSuggestionItem = () => {
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "aui-thread-welcome-suggestion-display fade-in slide-in-from-bottom-2 animate-in fill-mode-both duration-200",
		children: /* @__PURE__ */ _jsxDEV(SuggestionPrimitive.Trigger, {
			send: true,
			render: /* @__PURE__ */ _jsxDEV(Button, {
				variant: "ghost",
				className: "aui-thread-welcome-suggestion text-foreground hover:bg-muted border-border/60 h-auto gap-1.5 rounded-full border px-3.5 py-1.5 text-sm font-normal whitespace-nowrap transition-colors"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 305,
				columnNumber: 49
			}, this),
			children: [/* @__PURE__ */ _jsxDEV(SuggestionPrimitive.Title, { className: "aui-thread-welcome-suggestion-text-1" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 305,
				columnNumber: 272
			}, this), /* @__PURE__ */ _jsxDEV(SuggestionPrimitive.Description, { className: "aui-thread-welcome-suggestion-text-2 empty:hidden" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 305,
				columnNumber: 350
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 305,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 304,
		columnNumber: 5
	}, this);
};
_c8 = ThreadSuggestionItem;
const Composer = ({ modelSelector, toolbar }) => {
	_s5();
	const { error, intercept } = useFirstSendGate();
	return /* @__PURE__ */ _jsxDEV(ComposerPrimitive.Root, {
		onSubmit: intercept,
		className: "aui-composer-root relative flex w-full flex-col",
		children: [/* @__PURE__ */ _jsxDEV(ComposerPrimitive.AttachmentDropzone, {
			render: /* @__PURE__ */ _jsxDEV("div", {
				"data-slot": "aui_composer-shell",
				className: "border-border/60 data-[dragging=true]:border-ring focus-within:border-border dark:border-muted-foreground/15 dark:focus-within:border-muted-foreground/30 flex w-full flex-col gap-2 rounded-(--composer-radius) border bg-(--composer-bg) p-(--composer-padding) shadow-[0_4px_16px_-8px_rgba(0,0,0,0.08),0_1px_2px_rgba(0,0,0,0.04)] transition-[border-color,box-shadow] focus-within:shadow-[0_6px_24px_-8px_rgba(0,0,0,0.12),0_1px_2px_rgba(0,0,0,0.05)] data-[dragging=true]:border-dashed data-[dragging=true]:bg-[color-mix(in_oklab,var(--color-accent)_50%,var(--color-background))] dark:shadow-none"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 321,
				columnNumber: 53
			}, this),
			children: [
				/* @__PURE__ */ _jsxDEV(ComposerAttachments, {}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 321,
					columnNumber: 697
				}, this),
				/* @__PURE__ */ _jsxDEV(ComposerPrimitive.Input, {
					placeholder: "输入消息...",
					className: "aui-composer-input placeholder:text-muted-foreground/80 max-h-32 min-h-10 w-full resize-none bg-transparent px-2.5 py-1 text-base outline-none",
					rows: 1,
					autoFocus: true,
					"aria-label": "消息输入"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 321,
					columnNumber: 720
				}, this),
				/* @__PURE__ */ _jsxDEV(ComposerAction, {
					modelSelector,
					toolbar,
					onSend: intercept
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 327,
					columnNumber: 23
				}, this)
			]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 321,
			columnNumber: 7
		}, this), error ? /* @__PURE__ */ _jsxDEV("p", {
			role: "alert",
			className: "mt-2 px-2 text-sm text-destructive",
			children: error
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 329,
			columnNumber: 9
		}, this) : null]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 317,
		columnNumber: 5
	}, this);
};
_s5(Composer, "EfjXy+S1Dztd65Xh7VV6mFXlW8I=", false, function() {
	return [useFirstSendGate];
});
_c9 = Composer;
export const ComposerActionRow = ({ start, end }) => {
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-testid": "composer-action-row",
		"data-slot": "aui_composer-action-row",
		className: "aui-composer-action-wrapper relative flex min-w-0 flex-wrap items-center justify-between gap-2",
		children: [/* @__PURE__ */ _jsxDEV("div", {
			"data-testid": "composer-action-start",
			"data-slot": "aui_composer-action-start",
			className: "flex min-w-0 max-w-full items-center gap-1.5",
			children: start
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 347,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("div", {
			"data-slot": "aui_composer-action-end",
			className: "flex min-w-0 max-w-full items-center gap-1.5",
			children: end
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 354,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 342,
		columnNumber: 5
	}, this);
};
_c10 = ComposerActionRow;
const ComposerAction = ({ modelSelector, toolbar, onSend }) => {
	_s6();
	const { controlsLocked } = useApprovalRuntime();
	return /* @__PURE__ */ _jsxDEV(ComposerActionRow, {
		start: /* @__PURE__ */ _jsxDEV(_Fragment, { children: [/* @__PURE__ */ _jsxDEV(ComposerAddAttachment, { disabled: controlsLocked }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 375,
			columnNumber: 11
		}, this), toolbar ? /* @__PURE__ */ _jsxDEV("div", {
			className: "min-w-0 overflow-hidden",
			children: toolbar
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 377,
			columnNumber: 13
		}, this) : null] }, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 374,
			columnNumber: 9
		}, this),
		end: /* @__PURE__ */ _jsxDEV(_Fragment, { children: [
			modelSelector ? /* @__PURE__ */ _jsxDEV("div", {
				className: "min-w-0",
				children: modelSelector
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 384,
				columnNumber: 13
			}, this) : null,
			/* @__PURE__ */ _jsxDEV(AuiIf, {
				condition: (s) => s.thread.capabilities.dictation,
				children: [/* @__PURE__ */ _jsxDEV(AuiIf, {
					condition: (s) => s.composer.dictation == null,
					children: /* @__PURE__ */ _jsxDEV(ComposerPrimitive.Dictate, {
						disabled: controlsLocked,
						render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, {
							tooltip: "语音输入",
							side: "bottom",
							type: "button",
							variant: "ghost",
							size: "icon",
							className: "aui-composer-dictate size-7 rounded-full",
							"aria-label": "开始语音输入",
							disabled: controlsLocked
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 388,
							columnNumber: 76
						}, this),
						children: /* @__PURE__ */ _jsxDEV(MicIcon, { className: "aui-composer-dictate-icon size-4" }, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 388,
							columnNumber: 269
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 388,
						columnNumber: 15
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 387,
					columnNumber: 13
				}, this), /* @__PURE__ */ _jsxDEV(AuiIf, {
					condition: (s) => s.composer.dictation != null,
					children: /* @__PURE__ */ _jsxDEV(ComposerPrimitive.StopDictation, {
						render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, {
							tooltip: "停止语音",
							side: "bottom",
							type: "button",
							variant: "ghost",
							size: "icon",
							className: "aui-composer-stop-dictation text-destructive size-7 rounded-full",
							"aria-label": "停止语音输入"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 391,
							columnNumber: 56
						}, this),
						children: /* @__PURE__ */ _jsxDEV(SquareIcon, { className: "aui-composer-stop-dictation-icon size-3.5 animate-pulse fill-current" }, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 391,
							columnNumber: 247
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 391,
						columnNumber: 15
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 390,
					columnNumber: 13
				}, this)]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 386,
				columnNumber: 11
			}, this),
			/* @__PURE__ */ _jsxDEV(AuiIf, {
				condition: (s) => !s.thread.isRunning && !controlsLocked,
				children: /* @__PURE__ */ _jsxDEV(ComposerPrimitive.Send, {
					onClick: onSend,
					render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, {
						tooltip: "发送",
						side: "bottom",
						type: "button",
						variant: "default",
						size: "icon",
						className: "aui-composer-send size-7 rounded-full",
						"aria-label": "发送"
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 395,
						columnNumber: 62
					}, this),
					children: /* @__PURE__ */ _jsxDEV(ArrowUpIcon, { className: "aui-composer-send-icon size-4.5" }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 395,
						columnNumber: 222
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 395,
					columnNumber: 13
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 394,
				columnNumber: 11
			}, this),
			/* @__PURE__ */ _jsxDEV(AuiIf, {
				condition: (s) => s.thread.isRunning,
				children: /* @__PURE__ */ _jsxDEV(ComposerPrimitive.Cancel, {
					render: /* @__PURE__ */ _jsxDEV(Button, {
						type: "button",
						variant: "default",
						size: "icon",
						className: "aui-composer-cancel size-7 rounded-full",
						"aria-label": "停止生成"
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 398,
						columnNumber: 47
					}, this),
					children: /* @__PURE__ */ _jsxDEV(SquareIcon, { className: "aui-composer-cancel-icon size-3.5 fill-current" }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 398,
						columnNumber: 173
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 398,
					columnNumber: 13
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 397,
				columnNumber: 11
			}, this)
		] }, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 382,
			columnNumber: 9
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 372,
		columnNumber: 5
	}, this);
};
_s6(ComposerAction, "dO+9p/PIfz+vNeqe8M5ERws9aQ4=", false, function() {
	return [useApprovalRuntime];
});
_c11 = ComposerAction;
const MessageError = () => {
	return /* @__PURE__ */ _jsxDEV(MessagePrimitive.Error, { children: /* @__PURE__ */ _jsxDEV(ErrorPrimitive.Root, {
		className: "aui-message-error-root border-destructive bg-destructive/10 text-destructive dark:bg-destructive/5 mt-2 rounded-md border p-3 text-sm dark:text-red-200",
		children: /* @__PURE__ */ _jsxDEV(ErrorPrimitive.Message, { className: "aui-message-error-message line-clamp-2" }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 410,
			columnNumber: 9
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 409,
		columnNumber: 7
	}, this) }, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 408,
		columnNumber: 5
	}, this);
};
_c12 = MessageError;
export const AssistantMessageIndicator = () => {
	return /* @__PURE__ */ _jsxDEV(DotMatrix, {
		state: "loading",
		label: "助手正在处理",
		className: "aui-assistant-message-indicator text-muted-foreground"
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 418,
		columnNumber: 5
	}, this);
};
_c13 = AssistantMessageIndicator;
const MESSAGE_ACTION_BAR_CLASS = "text-muted-foreground inline-flex items-center gap-1 duration-200 " + "motion-safe:data-[floating]:animate-in motion-safe:data-[floating]:fade-in " + "motion-safe:data-[floating]:slide-in-from-bottom-1 " + "motion-reduce:data-[floating]:animate-none " + "data-[floating]:-ms-0.5 data-[floating]:rounded-lg " + "data-[floating]:border data-[floating]:border-border/60 " + "data-[floating]:bg-background/95 data-[floating]:p-0.5 " + "data-[floating]:shadow-sm data-[floating]:backdrop-blur-sm";
const MESSAGE_ACTION_BUTTON_CLASS = "size-7 p-1.5";
const MESSAGE_ACTION_ICON_CLASS = "size-4";
const AssistantMessage = () => {
	_s7();
	const { ToolFallback: ToolFallbackComponent = ToolFallback, ToolGroup, ReasoningGroup } = useContext(ThreadComponentsContext);
	// reserves space for action bar and compensates with `-mb` for consistent msg spacing
	// keeps hovered action bar from shifting layout (autohide doesn't support absolute positioning well)
	// for pt-[n] use -mb-[n + 6] & min-h-[n + 6] to preserve compensation
	const ACTION_BAR_PT = "pt-1.5";
	const ACTION_BAR_HEIGHT = `-mb-7.5 min-h-7.5 ${ACTION_BAR_PT}`;
	return /* @__PURE__ */ _jsxDEV(MessagePrimitive.Root, {
		"data-slot": "aui_assistant-message-root",
		"data-role": "assistant",
		className: "fade-in slide-in-from-bottom-1 animate-in relative duration-150",
		children: [/* @__PURE__ */ _jsxDEV("div", {
			"data-slot": "aui_assistant-message-content",
			// [contain-intrinsic-size:auto_24px] fixes issue #4104, don't change without checking for regressions
			className: "text-foreground px-2 leading-relaxed wrap-break-word [contain-intrinsic-size:auto_24px] [content-visibility:auto]",
			children: [/* @__PURE__ */ _jsxDEV(MessagePrimitive.GroupedParts, {
				groupBy: groupPartByType({
					reasoning: ["group-chainOfThought", "group-reasoning"],
					"tool-call": ["group-chainOfThought", "group-tool"],
					"standalone-tool-call": []
				}),
				children: ({ part, children }) => {
					switch (part.type) {
						case "group-chainOfThought": return /* @__PURE__ */ _jsxDEV("div", {
							"data-slot": "aui_chain-of-thought",
							children
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 473,
							columnNumber: 24
						}, this);
						case "group-tool":
							if (ToolGroup) {
								return /* @__PURE__ */ _jsxDEV(ToolGroup, {
									group: part,
									children
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 476,
									columnNumber: 26
								}, this);
							}
							return /* @__PURE__ */ _jsxDEV(ToolGroupRoot, {
								variant: "ghost",
								children: [/* @__PURE__ */ _jsxDEV(ToolGroupTrigger, {
									count: part.indices.length,
									active: part.status.type === "running"
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 480,
									columnNumber: 21
								}, this), /* @__PURE__ */ _jsxDEV(ToolGroupContent, { children }, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 484,
									columnNumber: 21
								}, this)]
							}, void 0, true, {
								fileName: _jsxFileName,
								lineNumber: 479,
								columnNumber: 19
							}, this);
						case "group-reasoning": {
							if (ReasoningGroup) {
								return /* @__PURE__ */ _jsxDEV(ReasoningGroup, {
									group: part,
									children
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 490,
									columnNumber: 21
								}, this);
							}
							const running = part.status.type === "running";
							return /* @__PURE__ */ _jsxDEV(ReasoningRoot, {
								variant: "ghost",
								streaming: running,
								children: [/* @__PURE__ */ _jsxDEV(ReasoningTrigger, { active: running }, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 496,
									columnNumber: 21
								}, this), /* @__PURE__ */ _jsxDEV(ReasoningContent, {
									"aria-busy": running,
									children: /* @__PURE__ */ _jsxDEV(ReasoningText, { children }, void 0, false, {
										fileName: _jsxFileName,
										lineNumber: 498,
										columnNumber: 23
									}, this)
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 497,
									columnNumber: 21
								}, this)]
							}, void 0, true, {
								fileName: _jsxFileName,
								lineNumber: 495,
								columnNumber: 19
							}, this);
						}
						case "text": return /* @__PURE__ */ _jsxDEV(StreamdownText, {}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 504,
							columnNumber: 24
						}, this);
						case "reasoning": return /* @__PURE__ */ _jsxDEV(Reasoning, { ...part }, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 506,
							columnNumber: 24
						}, this);
						case "tool-call": return part.toolUI ?? /* @__PURE__ */ _jsxDEV(ToolFallbackComponent, { ...part }, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 508,
							columnNumber: 39
						}, this);
						case "data": return part.dataRendererUI;
						case "indicator": return /* @__PURE__ */ _jsxDEV(AssistantMessageIndicator, {}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 512,
							columnNumber: 24
						}, this);
						default: return null;
					}
				}
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 463,
				columnNumber: 9
			}, this), /* @__PURE__ */ _jsxDEV(MessageError, {}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 518,
				columnNumber: 9
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 458,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("div", {
			"data-slot": "aui_assistant-message-footer",
			className: cn("ms-2 flex items-center", ACTION_BAR_HEIGHT),
			children: [/* @__PURE__ */ _jsxDEV("div", {
				"data-slot": "aui_assistant-action-bar-slot",
				className: "w-24 shrink-0",
				children: /* @__PURE__ */ _jsxDEV(AssistantActionBar, {}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 529,
					columnNumber: 11
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 525,
				columnNumber: 9
			}, this), /* @__PURE__ */ _jsxDEV(BranchPicker, {}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 531,
				columnNumber: 9
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 521,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 453,
		columnNumber: 5
	}, this);
};
_s7(AssistantMessage, "fTpEIHH/n28wHwdemBshWhzxDjc=");
_c14 = AssistantMessage;
const AssistantActionBar = () => {
	return /* @__PURE__ */ _jsxDEV(ActionBarPrimitive.Root, {
		hideWhenRunning: true,
		autohide: "not-last",
		autohideFloat: "always",
		className: cn("aui-assistant-action-bar-root", MESSAGE_ACTION_BAR_CLASS),
		children: [
			/* @__PURE__ */ _jsxDEV(ActionBarPrimitive.Copy, {
				copiedDuration: 2e3,
				render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, {
					tooltip: "复制",
					className: MESSAGE_ACTION_BUTTON_CLASS
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 551,
					columnNumber: 11
				}, this),
				children: [/* @__PURE__ */ _jsxDEV(AuiIf, {
					condition: (s) => s.message.isCopied,
					children: /* @__PURE__ */ _jsxDEV(CheckIcon, { className: cn(MESSAGE_ACTION_ICON_CLASS, "animate-in zoom-in-50 fade-in duration-200 ease-out") }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 558,
						columnNumber: 11
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 557,
					columnNumber: 9
				}, this), /* @__PURE__ */ _jsxDEV(AuiIf, {
					condition: (s) => !s.message.isCopied,
					children: /* @__PURE__ */ _jsxDEV(ClipboardIcon, { className: cn(MESSAGE_ACTION_ICON_CLASS, "animate-in zoom-in-75 fade-in duration-150") }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 566,
						columnNumber: 11
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 565,
					columnNumber: 9
				}, this)]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 548,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(ActionBarPrimitive.Reload, {
				render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, {
					tooltip: "重新生成",
					className: MESSAGE_ACTION_BUTTON_CLASS
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 576,
					columnNumber: 11
				}, this),
				children: /* @__PURE__ */ _jsxDEV(RefreshCwIcon, { className: MESSAGE_ACTION_ICON_CLASS }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 582,
					columnNumber: 9
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 574,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(ActionBarPrimitive.ExportMarkdown, {
				render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, {
					tooltip: "导出 Markdown",
					className: MESSAGE_ACTION_BUTTON_CLASS
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 586,
					columnNumber: 11
				}, this),
				children: /* @__PURE__ */ _jsxDEV(DownloadIcon, { className: MESSAGE_ACTION_ICON_CLASS }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 592,
					columnNumber: 9
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 584,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 539,
		columnNumber: 5
	}, this);
};
_c15 = AssistantActionBar;
const UserMessage = () => {
	return /* @__PURE__ */ _jsxDEV(MessagePrimitive.Root, {
		"data-slot": "aui_user-message-root",
		className: "fade-in slide-in-from-bottom-1 animate-in grid auto-rows-auto grid-cols-[minmax(72px,1fr)_auto] content-start gap-y-2 px-2 duration-150 [contain-intrinsic-size:auto_60px] [content-visibility:auto] [&:where(>*)]:col-start-2",
		"data-role": "user",
		children: [
			/* @__PURE__ */ _jsxDEV(UserMessageAttachments, {}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 605,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("div", {
				className: "aui-user-message-content-wrapper relative col-start-2 min-w-0",
				children: /* @__PURE__ */ _jsxDEV("div", {
					className: "aui-user-message-content bg-muted text-foreground rounded-xl px-4 py-2 wrap-break-word empty:hidden",
					children: /* @__PURE__ */ _jsxDEV(MessagePrimitive.Parts, {}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 609,
						columnNumber: 11
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 608,
					columnNumber: 9
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 607,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("div", {
				"data-slot": "aui_user-message-footer",
				className: "col-span-full col-start-1 row-start-3 -me-1 flex min-h-[34px] items-center justify-end",
				children: [/* @__PURE__ */ _jsxDEV("div", {
					"data-slot": "aui_user-action-bar-slot",
					className: "w-16 shrink-0",
					children: /* @__PURE__ */ _jsxDEV(UserActionBar, {}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 621,
						columnNumber: 11
					}, this)
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 617,
					columnNumber: 9
				}, this), /* @__PURE__ */ _jsxDEV(BranchPicker, {
					"data-slot": "aui_user-branch-picker",
					className: "justify-end"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 623,
					columnNumber: 9
				}, this)]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 613,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 600,
		columnNumber: 5
	}, this);
};
_c16 = UserMessage;
const UserActionBar = () => {
	return /* @__PURE__ */ _jsxDEV(ActionBarPrimitive.Root, {
		hideWhenRunning: true,
		autohide: "not-last",
		autohideFloat: "always",
		className: cn("aui-user-action-bar-root", MESSAGE_ACTION_BAR_CLASS),
		children: [/* @__PURE__ */ _jsxDEV(ActionBarPrimitive.Copy, {
			copiedDuration: 2e3,
			render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, {
				tooltip: "复制",
				className: MESSAGE_ACTION_BUTTON_CLASS
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 643,
				columnNumber: 11
			}, this),
			children: [/* @__PURE__ */ _jsxDEV(AuiIf, {
				condition: (s) => s.message.isCopied,
				children: /* @__PURE__ */ _jsxDEV(CheckIcon, { className: cn(MESSAGE_ACTION_ICON_CLASS, "animate-in zoom-in-50 fade-in duration-200 ease-out") }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 650,
					columnNumber: 11
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 649,
				columnNumber: 9
			}, this), /* @__PURE__ */ _jsxDEV(AuiIf, {
				condition: (s) => !s.message.isCopied,
				children: /* @__PURE__ */ _jsxDEV(ClipboardIcon, { className: cn(MESSAGE_ACTION_ICON_CLASS, "animate-in zoom-in-75 fade-in duration-150") }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 658,
					columnNumber: 11
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 657,
				columnNumber: 9
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 640,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV(ActionBarPrimitive.Edit, {
			render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, {
				tooltip: "编辑",
				className: cn("aui-user-action-edit", MESSAGE_ACTION_BUTTON_CLASS)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 668,
				columnNumber: 11
			}, this),
			children: /* @__PURE__ */ _jsxDEV(PencilIcon, { className: MESSAGE_ACTION_ICON_CLASS }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 674,
				columnNumber: 9
			}, this)
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 666,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 634,
		columnNumber: 5
	}, this);
};
_c17 = UserActionBar;
const EditComposer = () => {
	return /* @__PURE__ */ _jsxDEV(MessagePrimitive.Root, {
		"data-slot": "aui_edit-composer-wrapper",
		className: "flex flex-col px-2",
		children: /* @__PURE__ */ _jsxDEV(ComposerPrimitive.Root, {
			className: "aui-edit-composer-root border-border/60 dark:border-muted-foreground/15 ms-auto flex w-full max-w-[85%] flex-col rounded-(--composer-radius) border bg-(--composer-bg) shadow-[0_4px_16px_-8px_rgba(0,0,0,0.08),0_1px_2px_rgba(0,0,0,0.04)] dark:shadow-none",
			children: [/* @__PURE__ */ _jsxDEV(ComposerPrimitive.Input, {
				className: "aui-edit-composer-input text-foreground min-h-14 w-full resize-none bg-transparent px-4 pt-3 pb-1 text-base outline-none",
				autoFocus: true
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 687,
				columnNumber: 9
			}, this), /* @__PURE__ */ _jsxDEV("div", {
				className: "aui-edit-composer-footer mx-2.5 mb-2.5 flex items-center gap-1.5 self-end",
				children: [/* @__PURE__ */ _jsxDEV(ComposerPrimitive.Cancel, {
					render: /* @__PURE__ */ _jsxDEV(Button, {
						variant: "ghost",
						size: "sm",
						className: "h-8 rounded-full px-3.5"
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 692,
						columnNumber: 45
					}, this),
					children: "取消"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 692,
					columnNumber: 11
				}, this), /* @__PURE__ */ _jsxDEV(ComposerPrimitive.Send, {
					render: /* @__PURE__ */ _jsxDEV(Button, {
						size: "sm",
						className: "h-8 rounded-full px-3.5"
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 694,
						columnNumber: 43
					}, this),
					children: "更新"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 694,
					columnNumber: 11
				}, this)]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 691,
				columnNumber: 9
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 686,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 682,
		columnNumber: 5
	}, this);
};
_c18 = EditComposer;
const BranchPicker = ({ className, ...rest }) => {
	return /* @__PURE__ */ _jsxDEV(BranchPickerPrimitive.Root, {
		hideWhenSingleBranch: true,
		className: cn("aui-branch-picker-root text-muted-foreground -ms-2 me-2 inline-flex items-center text-xs", className),
		...rest,
		children: [
			/* @__PURE__ */ _jsxDEV(BranchPickerPrimitive.Previous, {
				render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, { tooltip: "上一个" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 715,
					columnNumber: 47
				}, this),
				children: /* @__PURE__ */ _jsxDEV(ChevronLeftIcon, {}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 715,
					columnNumber: 84
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 715,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("span", {
				className: "aui-branch-picker-state font-medium",
				children: [
					/* @__PURE__ */ _jsxDEV(BranchPickerPrimitive.Number, {}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 717,
						columnNumber: 9
					}, this),
					" / ",
					/* @__PURE__ */ _jsxDEV(BranchPickerPrimitive.Count, {}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 717,
						columnNumber: 44
					}, this)
				]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 716,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(BranchPickerPrimitive.Next, {
				render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, { tooltip: "下一个" }, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 719,
					columnNumber: 43
				}, this),
				children: /* @__PURE__ */ _jsxDEV(ChevronRightIcon, {}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 719,
					columnNumber: 80
				}, this)
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 719,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 707,
		columnNumber: 5
	}, this);
};
_c19 = BranchPicker;
var _c, _c2, _c3, _c4, _c5, _c6, _c7, _c8, _c9, _c10, _c11, _c12, _c13, _c14, _c15, _c16, _c17, _c18, _c19;
$RefreshReg$(_c, "ThreadComponentsContext");
$RefreshReg$(_c2, "Thread");
$RefreshReg$(_c3, "ThreadRoot");
$RefreshReg$(_c4, "ThreadMessage");
$RefreshReg$(_c5, "ThreadScrollToBottom");
$RefreshReg$(_c6, "ThreadWelcome");
$RefreshReg$(_c7, "ThreadSuggestions");
$RefreshReg$(_c8, "ThreadSuggestionItem");
$RefreshReg$(_c9, "Composer");
$RefreshReg$(_c10, "ComposerActionRow");
$RefreshReg$(_c11, "ComposerAction");
$RefreshReg$(_c12, "MessageError");
$RefreshReg$(_c13, "AssistantMessageIndicator");
$RefreshReg$(_c14, "AssistantMessage");
$RefreshReg$(_c15, "AssistantActionBar");
$RefreshReg$(_c16, "UserMessage");
$RefreshReg$(_c17, "UserActionBar");
$RefreshReg$(_c18, "EditComposer");
$RefreshReg$(_c19, "BranchPicker");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/assistant-ui/thread.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/thread.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/thread.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/thread.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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c0NvbnRlbnQiOlsiaW1wb3J0IHtcbiAgQ29tcG9zZXJBZGRBdHRhY2htZW50LFxuICBDb21wb3NlckF0dGFjaG1lbnRzLFxuICBVc2VyTWVzc2FnZUF0dGFjaG1lbnRzLFxufSBmcm9tIFwiQC9jb21wb25lbnRzL2Fzc2lzdGFudC11aS9hdHRhY2htZW50XCI7XG5pbXBvcnQge1xuICBSZWFzb25pbmcsXG4gIFJlYXNvbmluZ0NvbnRlbnQsXG4gIFJlYXNvbmluZ1Jvb3QsXG4gIFJlYXNvbmluZ1RleHQsXG4gIFJlYXNvbmluZ1RyaWdnZXIsXG59IGZyb20gXCJAL2NvbXBvbmVudHMvYXNzaXN0YW50LXVpL3JlYXNvbmluZ1wiO1xuaW1wb3J0IHsgRG90TWF0cml4IH0gZnJvbSBcIkAvY29tcG9uZW50cy9hc3Npc3RhbnQtdWkvZG90LW1hdHJpeFwiO1xuaW1wb3J0IHsgVG9vbEZhbGxiYWNrIH0gZnJvbSBcIkAvY29tcG9uZW50cy9hc3Npc3RhbnQtdWkvdG9vbC1mYWxsYmFja1wiO1xuaW1wb3J0IHtcbiAgVG9vbEdyb3VwQ29udGVudCxcbiAgVG9vbEdyb3VwUm9vdCxcbiAgVG9vbEdyb3VwVHJpZ2dlcixcbn0gZnJvbSBcIkAvY29tcG9uZW50cy9hc3Npc3RhbnQtdWkvdG9vbC1ncm91cFwiO1xuaW1wb3J0IHsgU3RyZWFtZG93blRleHQgfSBmcm9tIFwiQC9jb21wb25lbnRzL2Fzc2lzdGFudC11aS9zdHJlYW1kb3duLXRleHRcIjtcbmltcG9ydCB7IFRvb2x0aXBJY29uQnV0dG9uIH0gZnJvbSBcIkAvY29tcG9uZW50cy9hc3Npc3RhbnQtdWkvdG9vbHRpcC1pY29uLWJ1dHRvblwiO1xuaW1wb3J0IHsgQnV0dG9uIH0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9idXR0b25cIjtcbmltcG9ydCB7IGNuIH0gZnJvbSBcIkAvbGliL3V0aWxzXCI7XG5pbXBvcnQgeyB1c2VBcHByb3ZhbFJ1bnRpbWUgfSBmcm9tIFwiQC9hc3Npc3RhbnQvYXBwcm92YWwvQXBwcm92YWxSdW50aW1lUHJvdmlkZXJcIjtcbmltcG9ydCB7IFRocmVhZFJ1bnRpbWVTdGF0dXMgfSBmcm9tIFwiQC9hc3Npc3RhbnQvVGhyZWFkUnVudGltZVN0YXR1c1wiO1xuaW1wb3J0IHtcbiAgQWN0aW9uQmFyUHJpbWl0aXZlLFxuICBBdWlJZixcbiAgdHlwZSBBc3Npc3RhbnRTdGF0ZSxcbiAgQnJhbmNoUGlja2VyUHJpbWl0aXZlLFxuICBDb21wb3NlclByaW1pdGl2ZSxcbiAgRXJyb3JQcmltaXRpdmUsXG4gIGdyb3VwUGFydEJ5VHlwZSxcbiAgTWVzc2FnZVByaW1pdGl2ZSxcbiAgU3VnZ2VzdGlvblByaW1pdGl2ZSxcbiAgVGhyZWFkUHJpbWl0aXZlLFxuICB0eXBlIFRvb2xDYWxsTWVzc2FnZVBhcnRDb21wb25lbnQsXG4gIHVzZUF1aSxcbiAgdXNlQXVpU3RhdGUsXG59IGZyb20gXCJAYXNzaXN0YW50LXVpL3JlYWN0XCI7XG5pbXBvcnQgeyB1c2VMYW5nQ2hhaW5TdHJlYW0gfSBmcm9tIFwiQGFzc2lzdGFudC11aS9yZWFjdC1sYW5nY2hhaW5cIjtcbmltcG9ydCB7XG4gIEFycm93RG93bkljb24sXG4gIEFycm93VXBJY29uLFxuICBDaGVja0ljb24sXG4gIENoZXZyb25MZWZ0SWNvbixcbiAgQ2hldnJvblJpZ2h0SWNvbixcbiAgQ2xpcGJvYXJkSWNvbixcbiAgRG93bmxvYWRJY29uLFxuICBNaWNJY29uLFxuICBQZW5jaWxJY29uLFxuICBSZWZyZXNoQ3dJY29uLFxuICBTcXVhcmVJY29uLFxufSBmcm9tIFwibHVjaWRlLXJlYWN0XCI7XG5pbXBvcnQge1xuICBjcmVhdGVDb250ZXh0LFxuICB0eXBlIENvbXBvbmVudFR5cGUsXG4gIHR5cGUgRkMsXG4gIHR5cGUgUHJvcHNXaXRoQ2hpbGRyZW4sXG4gIHR5cGUgUmVhY3ROb2RlLFxuICB0eXBlIFN5bnRoZXRpY0V2ZW50LFxuICB1c2VDYWxsYmFjayxcbiAgdXNlQ29udGV4dCxcbiAgdXNlRWZmZWN0LFxuICB1c2VSZWYsXG4gIHVzZVN0YXRlLFxufSBmcm9tIFwicmVhY3RcIjtcblxuZXhwb3J0IHR5cGUgVGhyZWFkR3JvdXBQYXJ0ID0gTWVzc2FnZVByaW1pdGl2ZS5Hcm91cGVkUGFydHMuR3JvdXBQYXJ0O1xuXG4vKipcbiAqIE9wdGlvbmFsIGNvbXBvbmVudCBvdmVycmlkZXMgZm9yIHRoZSB0aHJlYWQuIGBBc3Npc3RhbnRNZXNzYWdlYCBhbmRcbiAqIGBXZWxjb21lYCByZXBsYWNlIHdob2xlIHNlY3Rpb25zOyB0aGUgcmVtYWluaW5nIHNsb3RzIG92ZXJyaWRlIGhvdyB0aGVcbiAqIGFzc2lzdGFudCBtZXNzYWdlIHJlbmRlcnMgdG9vbCBjYWxscyBhbmQgcGFydCBncm91cHMuIFRvb2wgVUlzIHJlZ2lzdGVyZWRcbiAqIGJ5IG5hbWUgKHRvb2xraXQgYHJlbmRlcmAsIGB1c2VBc3Npc3RhbnREYXRhVUlgKSB0YWtlIHByZWNlZGVuY2Ugb3ZlclxuICogYFRvb2xGYWxsYmFja2AuXG4gKi9cbmV4cG9ydCB0eXBlIFRocmVhZENvbXBvbmVudHMgPSB7XG4gIEFzc2lzdGFudE1lc3NhZ2U/OiBDb21wb25lbnRUeXBlIHwgdW5kZWZpbmVkO1xuICBXZWxjb21lPzogQ29tcG9uZW50VHlwZSB8IHVuZGVmaW5lZDtcbiAgVG9vbEZhbGxiYWNrPzogVG9vbENhbGxNZXNzYWdlUGFydENvbXBvbmVudCB8IHVuZGVmaW5lZDtcbiAgVG9vbEdyb3VwPzpcbiAgICB8IENvbXBvbmVudFR5cGU8UHJvcHNXaXRoQ2hpbGRyZW48eyBncm91cDogVGhyZWFkR3JvdXBQYXJ0IH0+PlxuICAgIHwgdW5kZWZpbmVkO1xuICBSZWFzb25pbmdHcm91cD86XG4gICAgfCBDb21wb25lbnRUeXBlPFByb3BzV2l0aENoaWxkcmVuPHsgZ3JvdXA6IFRocmVhZEdyb3VwUGFydCB9Pj5cbiAgICB8IHVuZGVmaW5lZDtcbn07XG5cbmV4cG9ydCB0eXBlIFRocmVhZFByb3BzID0ge1xuICBjb21wb25lbnRzPzogVGhyZWFkQ29tcG9uZW50cyB8IHVuZGVmaW5lZDtcbiAgYXBwcm92YWxEb2NrPzogUmVhY3ROb2RlO1xuICBjb21wb3Nlck1vZGVsU2VsZWN0b3I/OiBSZWFjdE5vZGU7XG4gIGNvbXBvc2VyVG9vbGJhcj86IFJlYWN0Tm9kZTtcbn07XG5cbmNvbnN0IEVNUFRZX0NPTVBPTkVOVFM6IFRocmVhZENvbXBvbmVudHMgPSB7fTtcblxuY29uc3QgVGhyZWFkQ29tcG9uZW50c0NvbnRleHQgPVxuICBjcmVhdGVDb250ZXh0PFRocmVhZENvbXBvbmVudHM+KEVNUFRZX0NPTVBPTkVOVFMpO1xuXG4vLyBTdGFydHVwIGV4cG9zZXMgYSBsb2FkaW5nIHBsYWNlaG9sZGVyIHRocmVhZDsgdHJlYXQgaXQgYXMgYSBuZXcgY2hhdCBzb1xuLy8gdGhlIGNvbXBvc2VyIG1vdW50cyBjZW50ZXJlZC4gTG9hZHMgYWZ0ZXIgc3RhcnR1cCBrZWVwIHRoZSBkb2NrZWQgbGF5b3V0LlxuY29uc3QgaXNOZXdDaGF0VmlldyA9IChzOiBBc3Npc3RhbnRTdGF0ZSkgPT5cbiAgcy50aHJlYWQubWVzc2FnZXMubGVuZ3RoID09PSAwICYmXG4gICghcy50aHJlYWQuaXNMb2FkaW5nIHx8IHMudGhyZWFkcy5pc0xvYWRpbmcpO1xuXG50eXBlIFBlbmRpbmdGaXJzdFNlbmQgPSB7XG4gIGxvY2FsSWQ6IHN0cmluZztcbiAgc2VydmVySWQ/OiBzdHJpbmc7XG59O1xuXG5mdW5jdGlvbiBmaXJzdFNlbmRFcnJvcihlcnJvcjogdW5rbm93bik6IHN0cmluZyB7XG4gIHJldHVybiBlcnJvciBpbnN0YW5jZW9mIEVycm9yICYmIGVycm9yLm1lc3NhZ2VcbiAgICA/IGVycm9yLm1lc3NhZ2VcbiAgICA6IFwi5peg5rOV5Yib5bu65Lu75Yqh77yM6K+36YeN6K+V44CCXCI7XG59XG5cbmZ1bmN0aW9uIHVzZUZpcnN0U2VuZEdhdGUoKSB7XG4gIGNvbnN0IGF1aSA9IHVzZUF1aSgpO1xuICBjb25zdCBsb2NhbElkID0gdXNlQXVpU3RhdGUoKHN0YXRlKSA9PiBzdGF0ZS50aHJlYWRMaXN0SXRlbS5pZCk7XG4gIGNvbnN0IHN0YXR1cyA9IHVzZUF1aVN0YXRlKChzdGF0ZSkgPT4gc3RhdGUudGhyZWFkTGlzdEl0ZW0uc3RhdHVzKTtcbiAgY29uc3Qgc3RyZWFtVGhyZWFkSWQgPSB1c2VMYW5nQ2hhaW5TdHJlYW0oKT8udGhyZWFkSWQ7XG4gIGNvbnN0IGluRmxpZ2h0ID0gdXNlUmVmPFBlbmRpbmdGaXJzdFNlbmQgfCB1bmRlZmluZWQ+KHVuZGVmaW5lZCk7XG4gIGNvbnN0IFtwZW5kaW5nLCBzZXRQZW5kaW5nXSA9IHVzZVN0YXRlPFBlbmRpbmdGaXJzdFNlbmQ+KCk7XG4gIGNvbnN0IFtlcnJvciwgc2V0RXJyb3JdID0gdXNlU3RhdGU8c3RyaW5nPigpO1xuXG4gIGNvbnN0IGludGVyY2VwdCA9IHVzZUNhbGxiYWNrKFxuICAgIChldmVudDogU3ludGhldGljRXZlbnQpID0+IHtcbiAgICAgIGlmIChzdGF0dXMgIT09IFwibmV3XCIgJiYgaW5GbGlnaHQuY3VycmVudCA9PT0gdW5kZWZpbmVkKSByZXR1cm47XG5cbiAgICAgIGV2ZW50LnByZXZlbnREZWZhdWx0KCk7XG4gICAgICBpZiAoaW5GbGlnaHQuY3VycmVudCAhPT0gdW5kZWZpbmVkKSByZXR1cm47XG5cbiAgICAgIGNvbnN0IHJlcXVlc3QgPSB7IGxvY2FsSWQgfTtcbiAgICAgIGluRmxpZ2h0LmN1cnJlbnQgPSByZXF1ZXN0O1xuICAgICAgc2V0UGVuZGluZyhyZXF1ZXN0KTtcbiAgICAgIHNldEVycm9yKHVuZGVmaW5lZCk7XG5cbiAgICAgIHZvaWQgYXVpXG4gICAgICAgIC50aHJlYWRMaXN0SXRlbSgpXG4gICAgICAgIC5pbml0aWFsaXplKClcbiAgICAgICAgLnRoZW4oKHsgcmVtb3RlSWQsIGV4dGVybmFsSWQgfSkgPT4ge1xuICAgICAgICAgIGNvbnN0IHJlYWR5ID0geyBsb2NhbElkLCBzZXJ2ZXJJZDogZXh0ZXJuYWxJZCA/PyByZW1vdGVJZCB9O1xuICAgICAgICAgIGluRmxpZ2h0LmN1cnJlbnQgPSByZWFkeTtcbiAgICAgICAgICBzZXRQZW5kaW5nKHJlYWR5KTtcbiAgICAgICAgfSlcbiAgICAgICAgLmNhdGNoKChyZWFzb246IHVua25vd24pID0+IHtcbiAgICAgICAgICBpbkZsaWdodC5jdXJyZW50ID0gdW5kZWZpbmVkO1xuICAgICAgICAgIHNldFBlbmRpbmcodW5kZWZpbmVkKTtcbiAgICAgICAgICBzZXRFcnJvcihmaXJzdFNlbmRFcnJvcihyZWFzb24pKTtcbiAgICAgICAgfSk7XG4gICAgfSxcbiAgICBbYXVpLCBsb2NhbElkLCBzdGF0dXNdLFxuICApO1xuXG4gIHVzZUVmZmVjdCgoKSA9PiB7XG4gICAgaWYgKHBlbmRpbmc/LnNlcnZlcklkID09PSB1bmRlZmluZWQpIHJldHVybjtcbiAgICBpZiAocGVuZGluZy5sb2NhbElkICE9PSBsb2NhbElkKSB7XG4gICAgICBpbkZsaWdodC5jdXJyZW50ID0gdW5kZWZpbmVkO1xuICAgICAgc2V0UGVuZGluZyh1bmRlZmluZWQpO1xuICAgICAgcmV0dXJuO1xuICAgIH1cbiAgICBpZiAoc3RyZWFtVGhyZWFkSWQgIT09IHBlbmRpbmcuc2VydmVySWQpIHJldHVybjtcblxuICAgIGF1aS5jb21wb3NlcigpLnNlbmQoKTtcbiAgICBpbkZsaWdodC5jdXJyZW50ID0gdW5kZWZpbmVkO1xuICAgIHNldFBlbmRpbmcodW5kZWZpbmVkKTtcbiAgfSwgW2F1aSwgbG9jYWxJZCwgcGVuZGluZywgc3RyZWFtVGhyZWFkSWRdKTtcblxuICB1c2VFZmZlY3QoKCkgPT4ge1xuICAgIHNldEVycm9yKHVuZGVmaW5lZCk7XG4gIH0sIFtsb2NhbElkXSk7XG5cbiAgcmV0dXJuIHsgZXJyb3IsIGludGVyY2VwdCB9O1xufVxuXG5leHBvcnQgY29uc3QgVGhyZWFkOiBGQzxUaHJlYWRQcm9wcz4gPSAoe1xuICBjb21wb25lbnRzID0gRU1QVFlfQ09NUE9ORU5UUyxcbiAgYXBwcm92YWxEb2NrLFxuICBjb21wb3Nlck1vZGVsU2VsZWN0b3IsXG4gIGNvbXBvc2VyVG9vbGJhcixcbn0pID0+IHtcbiAgY29uc3QgaXNFbXB0eSA9IHVzZUF1aVN0YXRlKGlzTmV3Q2hhdFZpZXcpO1xuXG4gIHJldHVybiAoXG4gICAgPFRocmVhZENvbXBvbmVudHNDb250ZXh0LlByb3ZpZGVyIHZhbHVlPXtjb21wb25lbnRzfT5cbiAgICAgIDxUaHJlYWRSb290XG4gICAgICAgIGlzRW1wdHk9e2lzRW1wdHl9XG4gICAgICAgIGFwcHJvdmFsRG9jaz17YXBwcm92YWxEb2NrfVxuICAgICAgICBjb21wb3Nlck1vZGVsU2VsZWN0b3I9e2NvbXBvc2VyTW9kZWxTZWxlY3Rvcn1cbiAgICAgICAgY29tcG9zZXJUb29sYmFyPXtjb21wb3NlclRvb2xiYXJ9XG4gICAgICAvPlxuICAgIDwvVGhyZWFkQ29tcG9uZW50c0NvbnRleHQuUHJvdmlkZXI+XG4gICk7XG59O1xuXG5jb25zdCBUaHJlYWRSb290OiBGQzx7XG4gIGlzRW1wdHk6IGJvb2xlYW47XG4gIGFwcHJvdmFsRG9jaz86IFJlYWN0Tm9kZTtcbiAgY29tcG9zZXJNb2RlbFNlbGVjdG9yPzogUmVhY3ROb2RlO1xuICBjb21wb3NlclRvb2xiYXI/OiBSZWFjdE5vZGU7XG59PiA9ICh7IGlzRW1wdHksIGFwcHJvdmFsRG9jaywgY29tcG9zZXJNb2RlbFNlbGVjdG9yLCBjb21wb3NlclRvb2xiYXIgfSkgPT4ge1xuICBjb25zdCB7IFdlbGNvbWUgPSBUaHJlYWRXZWxjb21lIH0gPSB1c2VDb250ZXh0KFRocmVhZENvbXBvbmVudHNDb250ZXh0KTtcblxuICByZXR1cm4gKFxuICAgIDxUaHJlYWRQcmltaXRpdmUuUm9vdFxuICAgICAgY2xhc3NOYW1lPVwiYXVpLXJvb3QgYXVpLXRocmVhZC1yb290IGJnLWJhY2tncm91bmQgQGNvbnRhaW5lciBmbGV4IGgtZnVsbCBtaW4tdy0wIGZsZXgtY29sXCJcbiAgICAgIHN0eWxlPXt7XG4gICAgICAgIFtcIi0tdGhyZWFkLW1heC13aWR0aFwiIGFzIHN0cmluZ106IFwiNDRyZW1cIixcbiAgICAgICAgW1wiLS1jb21wb3Nlci1iZ1wiIGFzIHN0cmluZ106XG4gICAgICAgICAgXCJjb2xvci1taXgoaW4gb2tsYWIsIHZhcigtLWNvbG9yLW11dGVkKSAzMCUsIHZhcigtLWNvbG9yLWJhY2tncm91bmQpKVwiLFxuICAgICAgICBbXCItLWNvbXBvc2VyLXJhZGl1c1wiIGFzIHN0cmluZ106IFwiMS41cmVtXCIsXG4gICAgICAgIFtcIi0tY29tcG9zZXItcGFkZGluZ1wiIGFzIHN0cmluZ106IFwiOHB4XCIsXG4gICAgICB9fVxuICAgID5cbiAgICAgIDxUaHJlYWRQcmltaXRpdmUuVmlld3BvcnRcbiAgICAgICAgdHVybkFuY2hvcj1cInRvcFwiXG4gICAgICAgIGRhdGEtc2xvdD1cImF1aV90aHJlYWQtdmlld3BvcnRcIlxuICAgICAgICBjbGFzc05hbWU9XCJyZWxhdGl2ZSBmbGV4IG1pbi13LTAgZmxleC0xIGZsZXgtY29sIG92ZXJmbG93LXgtaGlkZGVuIG92ZXJmbG93LXktc2Nyb2xsIHNjcm9sbC1zbW9vdGhcIlxuICAgICAgPlxuICAgICAgICA8ZGl2XG4gICAgICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgICAgIFwibXgtYXV0byBmbGV4IHctZnVsbCBtYXgtdy0oLS10aHJlYWQtbWF4LXdpZHRoKSBmbGV4LTEgZmxleC1jb2wgcHgtNCBwdC00XCIsXG4gICAgICAgICAgICBpc0VtcHR5ICYmIFwianVzdGlmeS1jZW50ZXJcIixcbiAgICAgICAgICApfVxuICAgICAgICA+XG4gICAgICAgICAgPFRocmVhZFJ1bnRpbWVTdGF0dXMgLz5cbiAgICAgICAgICA8QXVpSWYgY29uZGl0aW9uPXtpc05ld0NoYXRWaWV3fT5cbiAgICAgICAgICAgIDxXZWxjb21lIC8+XG4gICAgICAgICAgPC9BdWlJZj5cblxuICAgICAgICAgIDxkaXZcbiAgICAgICAgICAgIGRhdGEtc2xvdD1cImF1aV9tZXNzYWdlLWdyb3VwXCJcbiAgICAgICAgICAgIGNsYXNzTmFtZT1cIm1iLTE0IGZsZXggZmxleC1jb2wgZ2FwLXktNiBlbXB0eTpoaWRkZW5cIlxuICAgICAgICAgID5cbiAgICAgICAgICAgIDxUaHJlYWRQcmltaXRpdmUuTWVzc2FnZXM+XG4gICAgICAgICAgICAgIHsoKSA9PiA8VGhyZWFkTWVzc2FnZSAvPn1cbiAgICAgICAgICAgIDwvVGhyZWFkUHJpbWl0aXZlLk1lc3NhZ2VzPlxuICAgICAgICAgIDwvZGl2PlxuXG4gICAgICAgICAgPFRocmVhZFByaW1pdGl2ZS5WaWV3cG9ydEZvb3RlclxuICAgICAgICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgICAgICAgXCJhdWktdGhyZWFkLXZpZXdwb3J0LWZvb3RlciBiZy1iYWNrZ3JvdW5kIGZsZXggZmxleC1jb2wgZ2FwLTQgb3ZlcmZsb3ctdmlzaWJsZSBwYi00IG1kOnBiLTZcIixcbiAgICAgICAgICAgICAgIWlzRW1wdHkgJiZcbiAgICAgICAgICAgICAgICBcInN0aWNreSBib3R0b20tMCBtdC1hdXRvIHJvdW5kZWQtdC0oLS1jb21wb3Nlci1yYWRpdXMpXCIsXG4gICAgICAgICAgICApfVxuICAgICAgICAgID5cbiAgICAgICAgICAgIDxUaHJlYWRTY3JvbGxUb0JvdHRvbSAvPlxuICAgICAgICAgICAge2FwcHJvdmFsRG9ja31cbiAgICAgICAgICAgIDxDb21wb3NlclxuICAgICAgICAgICAgICBtb2RlbFNlbGVjdG9yPXtjb21wb3Nlck1vZGVsU2VsZWN0b3J9XG4gICAgICAgICAgICAgIHRvb2xiYXI9e2NvbXBvc2VyVG9vbGJhcn1cbiAgICAgICAgICAgIC8+XG4gICAgICAgICAgICA8QXVpSWYgY29uZGl0aW9uPXsocykgPT4gaXNOZXdDaGF0VmlldyhzKSAmJiBzLmNvbXBvc2VyLmlzRW1wdHl9PlxuICAgICAgICAgICAgICA8VGhyZWFkU3VnZ2VzdGlvbnMgLz5cbiAgICAgICAgICAgIDwvQXVpSWY+XG4gICAgICAgICAgPC9UaHJlYWRQcmltaXRpdmUuVmlld3BvcnRGb290ZXI+XG4gICAgICAgIDwvZGl2PlxuICAgICAgPC9UaHJlYWRQcmltaXRpdmUuVmlld3BvcnQ+XG4gICAgPC9UaHJlYWRQcmltaXRpdmUuUm9vdD5cbiAgKTtcbn07XG5cbmNvbnN0IFRocmVhZE1lc3NhZ2U6IEZDID0gKCkgPT4ge1xuICBjb25zdCB7IEFzc2lzdGFudE1lc3NhZ2U6IEFzc2lzdGFudE1lc3NhZ2VDb21wb25lbnQgPSBBc3Npc3RhbnRNZXNzYWdlIH0gPVxuICAgIHVzZUNvbnRleHQoVGhyZWFkQ29tcG9uZW50c0NvbnRleHQpO1xuICBjb25zdCByb2xlID0gdXNlQXVpU3RhdGUoKHMpID0+IHMubWVzc2FnZS5yb2xlKTtcbiAgY29uc3QgaXNFZGl0aW5nID0gdXNlQXVpU3RhdGUoKHMpID0+IHMubWVzc2FnZS5jb21wb3Nlci5pc0VkaXRpbmcpO1xuXG4gIGlmIChpc0VkaXRpbmcpIHJldHVybiA8RWRpdENvbXBvc2VyIC8+O1xuICBpZiAocm9sZSA9PT0gXCJ1c2VyXCIpIHJldHVybiA8VXNlck1lc3NhZ2UgLz47XG4gIHJldHVybiA8QXNzaXN0YW50TWVzc2FnZUNvbXBvbmVudCAvPjtcbn07XG5cbmNvbnN0IFRocmVhZFNjcm9sbFRvQm90dG9tOiBGQyA9ICgpID0+IHtcbiAgcmV0dXJuIChcbiAgICA8VGhyZWFkUHJpbWl0aXZlLlNjcm9sbFRvQm90dG9tIHJlbmRlcj17PFRvb2x0aXBJY29uQnV0dG9uIHRvb2x0aXA9XCLmu5rliqjliLDlupXpg6hcIiB2YXJpYW50PVwib3V0bGluZVwiIGNsYXNzTmFtZT1cImF1aS10aHJlYWQtc2Nyb2xsLXRvLWJvdHRvbSBkYXJrOmJvcmRlci1ib3JkZXIgZGFyazpiZy1iYWNrZ3JvdW5kIGRhcms6aG92ZXI6YmctYWNjZW50IGFic29sdXRlIC10b3AtMTIgei0xMCBzZWxmLWNlbnRlciByb3VuZGVkLWZ1bGwgcC00IGRpc2FibGVkOmludmlzaWJsZVwiIC8+fT48QXJyb3dEb3duSWNvbiAvPjwvVGhyZWFkUHJpbWl0aXZlLlNjcm9sbFRvQm90dG9tPlxuICApO1xufTtcblxuY29uc3QgVGhyZWFkV2VsY29tZTogRkMgPSAoKSA9PiB7XG4gIHJldHVybiAoXG4gICAgPGRpdiBjbGFzc05hbWU9XCJhdWktdGhyZWFkLXdlbGNvbWUtcm9vdCBtYi02IGZsZXggZmxleC1jb2wgaXRlbXMtY2VudGVyIHB4LTQgdGV4dC1jZW50ZXJcIj5cbiAgICAgIDxoMSBjbGFzc05hbWU9XCJhdWktdGhyZWFkLXdlbGNvbWUtbWVzc2FnZS1pbm5lciBmYWRlLWluIHNsaWRlLWluLWZyb20tYm90dG9tLTEgYW5pbWF0ZS1pbiBmaWxsLW1vZGUtYm90aCB0ZXh0LTJ4bCBmb250LXNlbWlib2xkIGR1cmF0aW9uLTIwMFwiPlxuICAgICAgICDku4rlpKnopoHlpITnkIbku4DkuYjvvJ9cbiAgICAgIDwvaDE+XG4gICAgPC9kaXY+XG4gICk7XG59O1xuXG5jb25zdCBUaHJlYWRTdWdnZXN0aW9uczogRkMgPSAoKSA9PiB7XG4gIHJldHVybiAoXG4gICAgPGRpdiBjbGFzc05hbWU9XCJhdWktdGhyZWFkLXdlbGNvbWUtc3VnZ2VzdGlvbnMgZmxleCB3LWZ1bGwgZmxleC13cmFwIGl0ZW1zLWNlbnRlciBqdXN0aWZ5LWNlbnRlciBnYXAtMiBweC00XCI+XG4gICAgICA8VGhyZWFkUHJpbWl0aXZlLlN1Z2dlc3Rpb25zPlxuICAgICAgICB7KCkgPT4gPFRocmVhZFN1Z2dlc3Rpb25JdGVtIC8+fVxuICAgICAgPC9UaHJlYWRQcmltaXRpdmUuU3VnZ2VzdGlvbnM+XG4gICAgPC9kaXY+XG4gICk7XG59O1xuXG5jb25zdCBUaHJlYWRTdWdnZXN0aW9uSXRlbTogRkMgPSAoKSA9PiB7XG4gIHJldHVybiAoXG4gICAgPGRpdiBjbGFzc05hbWU9XCJhdWktdGhyZWFkLXdlbGNvbWUtc3VnZ2VzdGlvbi1kaXNwbGF5IGZhZGUtaW4gc2xpZGUtaW4tZnJvbS1ib3R0b20tMiBhbmltYXRlLWluIGZpbGwtbW9kZS1ib3RoIGR1cmF0aW9uLTIwMFwiPlxuICAgICAgPFN1Z2dlc3Rpb25QcmltaXRpdmUuVHJpZ2dlciBzZW5kIHJlbmRlcj17PEJ1dHRvbiB2YXJpYW50PVwiZ2hvc3RcIiBjbGFzc05hbWU9XCJhdWktdGhyZWFkLXdlbGNvbWUtc3VnZ2VzdGlvbiB0ZXh0LWZvcmVncm91bmQgaG92ZXI6YmctbXV0ZWQgYm9yZGVyLWJvcmRlci82MCBoLWF1dG8gZ2FwLTEuNSByb3VuZGVkLWZ1bGwgYm9yZGVyIHB4LTMuNSBweS0xLjUgdGV4dC1zbSBmb250LW5vcm1hbCB3aGl0ZXNwYWNlLW5vd3JhcCB0cmFuc2l0aW9uLWNvbG9yc1wiIC8+fT48U3VnZ2VzdGlvblByaW1pdGl2ZS5UaXRsZSBjbGFzc05hbWU9XCJhdWktdGhyZWFkLXdlbGNvbWUtc3VnZ2VzdGlvbi10ZXh0LTFcIiAvPjxTdWdnZXN0aW9uUHJpbWl0aXZlLkRlc2NyaXB0aW9uIGNsYXNzTmFtZT1cImF1aS10aHJlYWQtd2VsY29tZS1zdWdnZXN0aW9uLXRleHQtMiBlbXB0eTpoaWRkZW5cIiAvPjwvU3VnZ2VzdGlvblByaW1pdGl2ZS5UcmlnZ2VyPlxuICAgIDwvZGl2PlxuICApO1xufTtcblxuY29uc3QgQ29tcG9zZXI6IEZDPHtcbiAgbW9kZWxTZWxlY3Rvcj86IFJlYWN0Tm9kZTtcbiAgdG9vbGJhcj86IFJlYWN0Tm9kZTtcbn0+ID0gKHsgbW9kZWxTZWxlY3RvciwgdG9vbGJhciB9KSA9PiB7XG4gIGNvbnN0IHsgZXJyb3IsIGludGVyY2VwdCB9ID0gdXNlRmlyc3RTZW5kR2F0ZSgpO1xuXG4gIHJldHVybiAoXG4gICAgPENvbXBvc2VyUHJpbWl0aXZlLlJvb3RcbiAgICAgIG9uU3VibWl0PXtpbnRlcmNlcHR9XG4gICAgICBjbGFzc05hbWU9XCJhdWktY29tcG9zZXItcm9vdCByZWxhdGl2ZSBmbGV4IHctZnVsbCBmbGV4LWNvbFwiXG4gICAgPlxuICAgICAgPENvbXBvc2VyUHJpbWl0aXZlLkF0dGFjaG1lbnREcm9wem9uZSByZW5kZXI9ezxkaXYgZGF0YS1zbG90PVwiYXVpX2NvbXBvc2VyLXNoZWxsXCIgY2xhc3NOYW1lPVwiYm9yZGVyLWJvcmRlci82MCBkYXRhLVtkcmFnZ2luZz10cnVlXTpib3JkZXItcmluZyBmb2N1cy13aXRoaW46Ym9yZGVyLWJvcmRlciBkYXJrOmJvcmRlci1tdXRlZC1mb3JlZ3JvdW5kLzE1IGRhcms6Zm9jdXMtd2l0aGluOmJvcmRlci1tdXRlZC1mb3JlZ3JvdW5kLzMwIGZsZXggdy1mdWxsIGZsZXgtY29sIGdhcC0yIHJvdW5kZWQtKC0tY29tcG9zZXItcmFkaXVzKSBib3JkZXIgYmctKC0tY29tcG9zZXItYmcpIHAtKC0tY29tcG9zZXItcGFkZGluZykgc2hhZG93LVswXzRweF8xNnB4Xy04cHhfcmdiYSgwLDAsMCwwLjA4KSwwXzFweF8ycHhfcmdiYSgwLDAsMCwwLjA0KV0gdHJhbnNpdGlvbi1bYm9yZGVyLWNvbG9yLGJveC1zaGFkb3ddIGZvY3VzLXdpdGhpbjpzaGFkb3ctWzBfNnB4XzI0cHhfLThweF9yZ2JhKDAsMCwwLDAuMTIpLDBfMXB4XzJweF9yZ2JhKDAsMCwwLDAuMDUpXSBkYXRhLVtkcmFnZ2luZz10cnVlXTpib3JkZXItZGFzaGVkIGRhdGEtW2RyYWdnaW5nPXRydWVdOmJnLVtjb2xvci1taXgoaW5fb2tsYWIsdmFyKC0tY29sb3ItYWNjZW50KV81MCUsdmFyKC0tY29sb3ItYmFja2dyb3VuZCkpXSBkYXJrOnNoYWRvdy1ub25lXCIgLz59PjxDb21wb3NlckF0dGFjaG1lbnRzIC8+PENvbXBvc2VyUHJpbWl0aXZlLklucHV0XG4gICAgICAgICAgICAgICAgICAgICAgcGxhY2Vob2xkZXI9XCLovpPlhaXmtojmga8uLi5cIlxuICAgICAgICAgICAgICAgICAgICAgIGNsYXNzTmFtZT1cImF1aS1jb21wb3Nlci1pbnB1dCBwbGFjZWhvbGRlcjp0ZXh0LW11dGVkLWZvcmVncm91bmQvODAgbWF4LWgtMzIgbWluLWgtMTAgdy1mdWxsIHJlc2l6ZS1ub25lIGJnLXRyYW5zcGFyZW50IHB4LTIuNSBweS0xIHRleHQtYmFzZSBvdXRsaW5lLW5vbmVcIlxuICAgICAgICAgICAgICAgICAgICAgIHJvd3M9ezF9XG4gICAgICAgICAgICAgICAgICAgICAgYXV0b0ZvY3VzXG4gICAgICAgICAgICAgICAgICAgICAgYXJpYS1sYWJlbD1cIua2iOaBr+i+k+WFpVwiXG4gICAgICAgICAgICAgICAgICAgIC8+PENvbXBvc2VyQWN0aW9uIG1vZGVsU2VsZWN0b3I9e21vZGVsU2VsZWN0b3J9IHRvb2xiYXI9e3Rvb2xiYXJ9IG9uU2VuZD17aW50ZXJjZXB0fSAvPjwvQ29tcG9zZXJQcmltaXRpdmUuQXR0YWNobWVudERyb3B6b25lPlxuICAgICAge2Vycm9yID8gKFxuICAgICAgICA8cCByb2xlPVwiYWxlcnRcIiBjbGFzc05hbWU9XCJtdC0yIHB4LTIgdGV4dC1zbSB0ZXh0LWRlc3RydWN0aXZlXCI+XG4gICAgICAgICAge2Vycm9yfVxuICAgICAgICA8L3A+XG4gICAgICApIDogbnVsbH1cbiAgICA8L0NvbXBvc2VyUHJpbWl0aXZlLlJvb3Q+XG4gICk7XG59O1xuXG5leHBvcnQgY29uc3QgQ29tcG9zZXJBY3Rpb25Sb3c6IEZDPHtcbiAgc3RhcnQ6IFJlYWN0Tm9kZTtcbiAgZW5kOiBSZWFjdE5vZGU7XG59PiA9ICh7IHN0YXJ0LCBlbmQgfSkgPT4ge1xuICByZXR1cm4gKFxuICAgIDxkaXZcbiAgICAgIGRhdGEtdGVzdGlkPVwiY29tcG9zZXItYWN0aW9uLXJvd1wiXG4gICAgICBkYXRhLXNsb3Q9XCJhdWlfY29tcG9zZXItYWN0aW9uLXJvd1wiXG4gICAgICBjbGFzc05hbWU9XCJhdWktY29tcG9zZXItYWN0aW9uLXdyYXBwZXIgcmVsYXRpdmUgZmxleCBtaW4tdy0wIGZsZXgtd3JhcCBpdGVtcy1jZW50ZXIganVzdGlmeS1iZXR3ZWVuIGdhcC0yXCJcbiAgICA+XG4gICAgICA8ZGl2XG4gICAgICAgIGRhdGEtdGVzdGlkPVwiY29tcG9zZXItYWN0aW9uLXN0YXJ0XCJcbiAgICAgICAgZGF0YS1zbG90PVwiYXVpX2NvbXBvc2VyLWFjdGlvbi1zdGFydFwiXG4gICAgICAgIGNsYXNzTmFtZT1cImZsZXggbWluLXctMCBtYXgtdy1mdWxsIGl0ZW1zLWNlbnRlciBnYXAtMS41XCJcbiAgICAgID5cbiAgICAgICAge3N0YXJ0fVxuICAgICAgPC9kaXY+XG4gICAgICA8ZGl2XG4gICAgICAgIGRhdGEtc2xvdD1cImF1aV9jb21wb3Nlci1hY3Rpb24tZW5kXCJcbiAgICAgICAgY2xhc3NOYW1lPVwiZmxleCBtaW4tdy0wIG1heC13LWZ1bGwgaXRlbXMtY2VudGVyIGdhcC0xLjVcIlxuICAgICAgPlxuICAgICAgICB7ZW5kfVxuICAgICAgPC9kaXY+XG4gICAgPC9kaXY+XG4gICk7XG59O1xuXG5jb25zdCBDb21wb3NlckFjdGlvbjogRkM8e1xuICBtb2RlbFNlbGVjdG9yPzogUmVhY3ROb2RlO1xuICB0b29sYmFyPzogUmVhY3ROb2RlO1xuICBvblNlbmQ6IChldmVudDogU3ludGhldGljRXZlbnQpID0+IHZvaWQ7XG59PiA9ICh7IG1vZGVsU2VsZWN0b3IsIHRvb2xiYXIsIG9uU2VuZCB9KSA9PiB7XG4gIGNvbnN0IHsgY29udHJvbHNMb2NrZWQgfSA9IHVzZUFwcHJvdmFsUnVudGltZSgpO1xuXG4gIHJldHVybiAoXG4gICAgPENvbXBvc2VyQWN0aW9uUm93XG4gICAgICBzdGFydD17XG4gICAgICAgIDw+XG4gICAgICAgICAgPENvbXBvc2VyQWRkQXR0YWNobWVudCBkaXNhYmxlZD17Y29udHJvbHNMb2NrZWR9IC8+XG4gICAgICAgICAge3Rvb2xiYXIgPyAoXG4gICAgICAgICAgICA8ZGl2IGNsYXNzTmFtZT1cIm1pbi13LTAgb3ZlcmZsb3ctaGlkZGVuXCI+e3Rvb2xiYXJ9PC9kaXY+XG4gICAgICAgICAgKSA6IG51bGx9XG4gICAgICAgIDwvPlxuICAgICAgfVxuICAgICAgZW5kPXtcbiAgICAgICAgPD5cbiAgICAgICAgICB7bW9kZWxTZWxlY3RvciA/IChcbiAgICAgICAgICAgIDxkaXYgY2xhc3NOYW1lPVwibWluLXctMFwiPnttb2RlbFNlbGVjdG9yfTwvZGl2PlxuICAgICAgICAgICkgOiBudWxsfVxuICAgICAgICAgIDxBdWlJZiBjb25kaXRpb249eyhzKSA9PiBzLnRocmVhZC5jYXBhYmlsaXRpZXMuZGljdGF0aW9ufT5cbiAgICAgICAgICAgIDxBdWlJZiBjb25kaXRpb249eyhzKSA9PiBzLmNvbXBvc2VyLmRpY3RhdGlvbiA9PSBudWxsfT5cbiAgICAgICAgICAgICAgPENvbXBvc2VyUHJpbWl0aXZlLkRpY3RhdGUgZGlzYWJsZWQ9e2NvbnRyb2xzTG9ja2VkfSByZW5kZXI9ezxUb29sdGlwSWNvbkJ1dHRvbiB0b29sdGlwPVwi6K+t6Z+z6L6T5YWlXCIgc2lkZT1cImJvdHRvbVwiIHR5cGU9XCJidXR0b25cIiB2YXJpYW50PVwiZ2hvc3RcIiBzaXplPVwiaWNvblwiIGNsYXNzTmFtZT1cImF1aS1jb21wb3Nlci1kaWN0YXRlIHNpemUtNyByb3VuZGVkLWZ1bGxcIiBhcmlhLWxhYmVsPVwi5byA5aeL6K+t6Z+z6L6T5YWlXCIgZGlzYWJsZWQ9e2NvbnRyb2xzTG9ja2VkfSAvPn0+PE1pY0ljb24gY2xhc3NOYW1lPVwiYXVpLWNvbXBvc2VyLWRpY3RhdGUtaWNvbiBzaXplLTRcIiAvPjwvQ29tcG9zZXJQcmltaXRpdmUuRGljdGF0ZT5cbiAgICAgICAgICAgIDwvQXVpSWY+XG4gICAgICAgICAgICA8QXVpSWYgY29uZGl0aW9uPXsocykgPT4gcy5jb21wb3Nlci5kaWN0YXRpb24gIT0gbnVsbH0+XG4gICAgICAgICAgICAgIDxDb21wb3NlclByaW1pdGl2ZS5TdG9wRGljdGF0aW9uIHJlbmRlcj17PFRvb2x0aXBJY29uQnV0dG9uIHRvb2x0aXA9XCLlgZzmraLor63pn7NcIiBzaWRlPVwiYm90dG9tXCIgdHlwZT1cImJ1dHRvblwiIHZhcmlhbnQ9XCJnaG9zdFwiIHNpemU9XCJpY29uXCIgY2xhc3NOYW1lPVwiYXVpLWNvbXBvc2VyLXN0b3AtZGljdGF0aW9uIHRleHQtZGVzdHJ1Y3RpdmUgc2l6ZS03IHJvdW5kZWQtZnVsbFwiIGFyaWEtbGFiZWw9XCLlgZzmraLor63pn7PovpPlhaVcIiAvPn0+PFNxdWFyZUljb24gY2xhc3NOYW1lPVwiYXVpLWNvbXBvc2VyLXN0b3AtZGljdGF0aW9uLWljb24gc2l6ZS0zLjUgYW5pbWF0ZS1wdWxzZSBmaWxsLWN1cnJlbnRcIiAvPjwvQ29tcG9zZXJQcmltaXRpdmUuU3RvcERpY3RhdGlvbj5cbiAgICAgICAgICAgIDwvQXVpSWY+XG4gICAgICAgICAgPC9BdWlJZj5cbiAgICAgICAgICA8QXVpSWYgY29uZGl0aW9uPXsocykgPT4gIXMudGhyZWFkLmlzUnVubmluZyAmJiAhY29udHJvbHNMb2NrZWR9PlxuICAgICAgICAgICAgPENvbXBvc2VyUHJpbWl0aXZlLlNlbmQgb25DbGljaz17b25TZW5kfSByZW5kZXI9ezxUb29sdGlwSWNvbkJ1dHRvbiB0b29sdGlwPVwi5Y+R6YCBXCIgc2lkZT1cImJvdHRvbVwiIHR5cGU9XCJidXR0b25cIiB2YXJpYW50PVwiZGVmYXVsdFwiIHNpemU9XCJpY29uXCIgY2xhc3NOYW1lPVwiYXVpLWNvbXBvc2VyLXNlbmQgc2l6ZS03IHJvdW5kZWQtZnVsbFwiIGFyaWEtbGFiZWw9XCLlj5HpgIFcIiAvPn0+PEFycm93VXBJY29uIGNsYXNzTmFtZT1cImF1aS1jb21wb3Nlci1zZW5kLWljb24gc2l6ZS00LjVcIiAvPjwvQ29tcG9zZXJQcmltaXRpdmUuU2VuZD5cbiAgICAgICAgICA8L0F1aUlmPlxuICAgICAgICAgIDxBdWlJZiBjb25kaXRpb249eyhzKSA9PiBzLnRocmVhZC5pc1J1bm5pbmd9PlxuICAgICAgICAgICAgPENvbXBvc2VyUHJpbWl0aXZlLkNhbmNlbCByZW5kZXI9ezxCdXR0b24gdHlwZT1cImJ1dHRvblwiIHZhcmlhbnQ9XCJkZWZhdWx0XCIgc2l6ZT1cImljb25cIiBjbGFzc05hbWU9XCJhdWktY29tcG9zZXItY2FuY2VsIHNpemUtNyByb3VuZGVkLWZ1bGxcIiBhcmlhLWxhYmVsPVwi5YGc5q2i55Sf5oiQXCIgLz59PjxTcXVhcmVJY29uIGNsYXNzTmFtZT1cImF1aS1jb21wb3Nlci1jYW5jZWwtaWNvbiBzaXplLTMuNSBmaWxsLWN1cnJlbnRcIiAvPjwvQ29tcG9zZXJQcmltaXRpdmUuQ2FuY2VsPlxuICAgICAgICAgIDwvQXVpSWY+XG4gICAgICAgIDwvPlxuICAgICAgfVxuICAgIC8+XG4gICk7XG59O1xuXG5jb25zdCBNZXNzYWdlRXJyb3I6IEZDID0gKCkgPT4ge1xuICByZXR1cm4gKFxuICAgIDxNZXNzYWdlUHJpbWl0aXZlLkVycm9yPlxuICAgICAgPEVycm9yUHJpbWl0aXZlLlJvb3QgY2xhc3NOYW1lPVwiYXVpLW1lc3NhZ2UtZXJyb3Itcm9vdCBib3JkZXItZGVzdHJ1Y3RpdmUgYmctZGVzdHJ1Y3RpdmUvMTAgdGV4dC1kZXN0cnVjdGl2ZSBkYXJrOmJnLWRlc3RydWN0aXZlLzUgbXQtMiByb3VuZGVkLW1kIGJvcmRlciBwLTMgdGV4dC1zbSBkYXJrOnRleHQtcmVkLTIwMFwiPlxuICAgICAgICA8RXJyb3JQcmltaXRpdmUuTWVzc2FnZSBjbGFzc05hbWU9XCJhdWktbWVzc2FnZS1lcnJvci1tZXNzYWdlIGxpbmUtY2xhbXAtMlwiIC8+XG4gICAgICA8L0Vycm9yUHJpbWl0aXZlLlJvb3Q+XG4gICAgPC9NZXNzYWdlUHJpbWl0aXZlLkVycm9yPlxuICApO1xufTtcblxuZXhwb3J0IGNvbnN0IEFzc2lzdGFudE1lc3NhZ2VJbmRpY2F0b3I6IEZDID0gKCkgPT4ge1xuICByZXR1cm4gKFxuICAgIDxEb3RNYXRyaXhcbiAgICAgIHN0YXRlPVwibG9hZGluZ1wiXG4gICAgICBsYWJlbD1cIuWKqeaJi+ato+WcqOWkhOeQhlwiXG4gICAgICBjbGFzc05hbWU9XCJhdWktYXNzaXN0YW50LW1lc3NhZ2UtaW5kaWNhdG9yIHRleHQtbXV0ZWQtZm9yZWdyb3VuZFwiXG4gICAgLz5cbiAgKTtcbn07XG5cbmNvbnN0IE1FU1NBR0VfQUNUSU9OX0JBUl9DTEFTUyA9XG4gIFwidGV4dC1tdXRlZC1mb3JlZ3JvdW5kIGlubGluZS1mbGV4IGl0ZW1zLWNlbnRlciBnYXAtMSBkdXJhdGlvbi0yMDAgXCIgK1xuICBcIm1vdGlvbi1zYWZlOmRhdGEtW2Zsb2F0aW5nXTphbmltYXRlLWluIG1vdGlvbi1zYWZlOmRhdGEtW2Zsb2F0aW5nXTpmYWRlLWluIFwiICtcbiAgXCJtb3Rpb24tc2FmZTpkYXRhLVtmbG9hdGluZ106c2xpZGUtaW4tZnJvbS1ib3R0b20tMSBcIiArXG4gIFwibW90aW9uLXJlZHVjZTpkYXRhLVtmbG9hdGluZ106YW5pbWF0ZS1ub25lIFwiICtcbiAgXCJkYXRhLVtmbG9hdGluZ106LW1zLTAuNSBkYXRhLVtmbG9hdGluZ106cm91bmRlZC1sZyBcIiArXG4gIFwiZGF0YS1bZmxvYXRpbmddOmJvcmRlciBkYXRhLVtmbG9hdGluZ106Ym9yZGVyLWJvcmRlci82MCBcIiArXG4gIFwiZGF0YS1bZmxvYXRpbmddOmJnLWJhY2tncm91bmQvOTUgZGF0YS1bZmxvYXRpbmddOnAtMC41IFwiICtcbiAgXCJkYXRhLVtmbG9hdGluZ106c2hhZG93LXNtIGRhdGEtW2Zsb2F0aW5nXTpiYWNrZHJvcC1ibHVyLXNtXCI7XG5cbmNvbnN0IE1FU1NBR0VfQUNUSU9OX0JVVFRPTl9DTEFTUyA9IFwic2l6ZS03IHAtMS41XCI7XG5jb25zdCBNRVNTQUdFX0FDVElPTl9JQ09OX0NMQVNTID0gXCJzaXplLTRcIjtcblxuY29uc3QgQXNzaXN0YW50TWVzc2FnZTogRkMgPSAoKSA9PiB7XG4gIGNvbnN0IHtcbiAgICBUb29sRmFsbGJhY2s6IFRvb2xGYWxsYmFja0NvbXBvbmVudCA9IFRvb2xGYWxsYmFjayxcbiAgICBUb29sR3JvdXAsXG4gICAgUmVhc29uaW5nR3JvdXAsXG4gIH0gPSB1c2VDb250ZXh0KFRocmVhZENvbXBvbmVudHNDb250ZXh0KTtcblxuICAvLyByZXNlcnZlcyBzcGFjZSBmb3IgYWN0aW9uIGJhciBhbmQgY29tcGVuc2F0ZXMgd2l0aCBgLW1iYCBmb3IgY29uc2lzdGVudCBtc2cgc3BhY2luZ1xuICAvLyBrZWVwcyBob3ZlcmVkIGFjdGlvbiBiYXIgZnJvbSBzaGlmdGluZyBsYXlvdXQgKGF1dG9oaWRlIGRvZXNuJ3Qgc3VwcG9ydCBhYnNvbHV0ZSBwb3NpdGlvbmluZyB3ZWxsKVxuICAvLyBmb3IgcHQtW25dIHVzZSAtbWItW24gKyA2XSAmIG1pbi1oLVtuICsgNl0gdG8gcHJlc2VydmUgY29tcGVuc2F0aW9uXG4gIGNvbnN0IEFDVElPTl9CQVJfUFQgPSBcInB0LTEuNVwiO1xuICBjb25zdCBBQ1RJT05fQkFSX0hFSUdIVCA9IGAtbWItNy41IG1pbi1oLTcuNSAke0FDVElPTl9CQVJfUFR9YDtcblxuICByZXR1cm4gKFxuICAgIDxNZXNzYWdlUHJpbWl0aXZlLlJvb3RcbiAgICAgIGRhdGEtc2xvdD1cImF1aV9hc3Npc3RhbnQtbWVzc2FnZS1yb290XCJcbiAgICAgIGRhdGEtcm9sZT1cImFzc2lzdGFudFwiXG4gICAgICBjbGFzc05hbWU9XCJmYWRlLWluIHNsaWRlLWluLWZyb20tYm90dG9tLTEgYW5pbWF0ZS1pbiByZWxhdGl2ZSBkdXJhdGlvbi0xNTBcIlxuICAgID5cbiAgICAgIDxkaXZcbiAgICAgICAgZGF0YS1zbG90PVwiYXVpX2Fzc2lzdGFudC1tZXNzYWdlLWNvbnRlbnRcIlxuICAgICAgICAvLyBbY29udGFpbi1pbnRyaW5zaWMtc2l6ZTphdXRvXzI0cHhdIGZpeGVzIGlzc3VlICM0MTA0LCBkb24ndCBjaGFuZ2Ugd2l0aG91dCBjaGVja2luZyBmb3IgcmVncmVzc2lvbnNcbiAgICAgICAgY2xhc3NOYW1lPVwidGV4dC1mb3JlZ3JvdW5kIHB4LTIgbGVhZGluZy1yZWxheGVkIHdyYXAtYnJlYWstd29yZCBbY29udGFpbi1pbnRyaW5zaWMtc2l6ZTphdXRvXzI0cHhdIFtjb250ZW50LXZpc2liaWxpdHk6YXV0b11cIlxuICAgICAgPlxuICAgICAgICA8TWVzc2FnZVByaW1pdGl2ZS5Hcm91cGVkUGFydHNcbiAgICAgICAgICBncm91cEJ5PXtncm91cFBhcnRCeVR5cGUoe1xuICAgICAgICAgICAgcmVhc29uaW5nOiBbXCJncm91cC1jaGFpbk9mVGhvdWdodFwiLCBcImdyb3VwLXJlYXNvbmluZ1wiXSxcbiAgICAgICAgICAgIFwidG9vbC1jYWxsXCI6IFtcImdyb3VwLWNoYWluT2ZUaG91Z2h0XCIsIFwiZ3JvdXAtdG9vbFwiXSxcbiAgICAgICAgICAgIFwic3RhbmRhbG9uZS10b29sLWNhbGxcIjogW10sXG4gICAgICAgICAgfSl9XG4gICAgICAgID5cbiAgICAgICAgICB7KHsgcGFydCwgY2hpbGRyZW4gfSkgPT4ge1xuICAgICAgICAgICAgc3dpdGNoIChwYXJ0LnR5cGUpIHtcbiAgICAgICAgICAgICAgY2FzZSBcImdyb3VwLWNoYWluT2ZUaG91Z2h0XCI6XG4gICAgICAgICAgICAgICAgcmV0dXJuIDxkaXYgZGF0YS1zbG90PVwiYXVpX2NoYWluLW9mLXRob3VnaHRcIj57Y2hpbGRyZW59PC9kaXY+O1xuICAgICAgICAgICAgICBjYXNlIFwiZ3JvdXAtdG9vbFwiOlxuICAgICAgICAgICAgICAgIGlmIChUb29sR3JvdXApIHtcbiAgICAgICAgICAgICAgICAgIHJldHVybiA8VG9vbEdyb3VwIGdyb3VwPXtwYXJ0fT57Y2hpbGRyZW59PC9Ub29sR3JvdXA+O1xuICAgICAgICAgICAgICAgIH1cbiAgICAgICAgICAgICAgICByZXR1cm4gKFxuICAgICAgICAgICAgICAgICAgPFRvb2xHcm91cFJvb3QgdmFyaWFudD1cImdob3N0XCI+XG4gICAgICAgICAgICAgICAgICAgIDxUb29sR3JvdXBUcmlnZ2VyXG4gICAgICAgICAgICAgICAgICAgICAgY291bnQ9e3BhcnQuaW5kaWNlcy5sZW5ndGh9XG4gICAgICAgICAgICAgICAgICAgICAgYWN0aXZlPXtwYXJ0LnN0YXR1cy50eXBlID09PSBcInJ1bm5pbmdcIn1cbiAgICAgICAgICAgICAgICAgICAgLz5cbiAgICAgICAgICAgICAgICAgICAgPFRvb2xHcm91cENvbnRlbnQ+e2NoaWxkcmVufTwvVG9vbEdyb3VwQ29udGVudD5cbiAgICAgICAgICAgICAgICAgIDwvVG9vbEdyb3VwUm9vdD5cbiAgICAgICAgICAgICAgICApO1xuICAgICAgICAgICAgICBjYXNlIFwiZ3JvdXAtcmVhc29uaW5nXCI6IHtcbiAgICAgICAgICAgICAgICBpZiAoUmVhc29uaW5nR3JvdXApIHtcbiAgICAgICAgICAgICAgICAgIHJldHVybiAoXG4gICAgICAgICAgICAgICAgICAgIDxSZWFzb25pbmdHcm91cCBncm91cD17cGFydH0+e2NoaWxkcmVufTwvUmVhc29uaW5nR3JvdXA+XG4gICAgICAgICAgICAgICAgICApO1xuICAgICAgICAgICAgICAgIH1cbiAgICAgICAgICAgICAgICBjb25zdCBydW5uaW5nID0gcGFydC5zdGF0dXMudHlwZSA9PT0gXCJydW5uaW5nXCI7XG4gICAgICAgICAgICAgICAgcmV0dXJuIChcbiAgICAgICAgICAgICAgICAgIDxSZWFzb25pbmdSb290IHZhcmlhbnQ9XCJnaG9zdFwiIHN0cmVhbWluZz17cnVubmluZ30+XG4gICAgICAgICAgICAgICAgICAgIDxSZWFzb25pbmdUcmlnZ2VyIGFjdGl2ZT17cnVubmluZ30gLz5cbiAgICAgICAgICAgICAgICAgICAgPFJlYXNvbmluZ0NvbnRlbnQgYXJpYS1idXN5PXtydW5uaW5nfT5cbiAgICAgICAgICAgICAgICAgICAgICA8UmVhc29uaW5nVGV4dD57Y2hpbGRyZW59PC9SZWFzb25pbmdUZXh0PlxuICAgICAgICAgICAgICAgICAgICA8L1JlYXNvbmluZ0NvbnRlbnQ+XG4gICAgICAgICAgICAgICAgICA8L1JlYXNvbmluZ1Jvb3Q+XG4gICAgICAgICAgICAgICAgKTtcbiAgICAgICAgICAgICAgfVxuICAgICAgICAgICAgICBjYXNlIFwidGV4dFwiOlxuICAgICAgICAgICAgICAgIHJldHVybiA8U3RyZWFtZG93blRleHQgLz47XG4gICAgICAgICAgICAgIGNhc2UgXCJyZWFzb25pbmdcIjpcbiAgICAgICAgICAgICAgICByZXR1cm4gPFJlYXNvbmluZyB7Li4ucGFydH0gLz47XG4gICAgICAgICAgICAgIGNhc2UgXCJ0b29sLWNhbGxcIjpcbiAgICAgICAgICAgICAgICByZXR1cm4gcGFydC50b29sVUkgPz8gPFRvb2xGYWxsYmFja0NvbXBvbmVudCB7Li4ucGFydH0gLz47XG4gICAgICAgICAgICAgIGNhc2UgXCJkYXRhXCI6XG4gICAgICAgICAgICAgICAgcmV0dXJuIHBhcnQuZGF0YVJlbmRlcmVyVUk7XG4gICAgICAgICAgICAgIGNhc2UgXCJpbmRpY2F0b3JcIjpcbiAgICAgICAgICAgICAgICByZXR1cm4gPEFzc2lzdGFudE1lc3NhZ2VJbmRpY2F0b3IgLz47XG4gICAgICAgICAgICAgIGRlZmF1bHQ6XG4gICAgICAgICAgICAgICAgcmV0dXJuIG51bGw7XG4gICAgICAgICAgICB9XG4gICAgICAgICAgfX1cbiAgICAgICAgPC9NZXNzYWdlUHJpbWl0aXZlLkdyb3VwZWRQYXJ0cz5cbiAgICAgICAgPE1lc3NhZ2VFcnJvciAvPlxuICAgICAgPC9kaXY+XG5cbiAgICAgIDxkaXZcbiAgICAgICAgZGF0YS1zbG90PVwiYXVpX2Fzc2lzdGFudC1tZXNzYWdlLWZvb3RlclwiXG4gICAgICAgIGNsYXNzTmFtZT17Y24oXCJtcy0yIGZsZXggaXRlbXMtY2VudGVyXCIsIEFDVElPTl9CQVJfSEVJR0hUKX1cbiAgICAgID5cbiAgICAgICAgPGRpdlxuICAgICAgICAgIGRhdGEtc2xvdD1cImF1aV9hc3Npc3RhbnQtYWN0aW9uLWJhci1zbG90XCJcbiAgICAgICAgICBjbGFzc05hbWU9XCJ3LTI0IHNocmluay0wXCJcbiAgICAgICAgPlxuICAgICAgICAgIDxBc3Npc3RhbnRBY3Rpb25CYXIgLz5cbiAgICAgICAgPC9kaXY+XG4gICAgICAgIDxCcmFuY2hQaWNrZXIgLz5cbiAgICAgIDwvZGl2PlxuICAgIDwvTWVzc2FnZVByaW1pdGl2ZS5Sb290PlxuICApO1xufTtcblxuY29uc3QgQXNzaXN0YW50QWN0aW9uQmFyOiBGQyA9ICgpID0+IHtcbiAgcmV0dXJuIChcbiAgICA8QWN0aW9uQmFyUHJpbWl0aXZlLlJvb3RcbiAgICAgIGhpZGVXaGVuUnVubmluZ1xuICAgICAgYXV0b2hpZGU9XCJub3QtbGFzdFwiXG4gICAgICBhdXRvaGlkZUZsb2F0PVwiYWx3YXlzXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwiYXVpLWFzc2lzdGFudC1hY3Rpb24tYmFyLXJvb3RcIixcbiAgICAgICAgTUVTU0FHRV9BQ1RJT05fQkFSX0NMQVNTLFxuICAgICAgKX1cbiAgICA+XG4gICAgICA8QWN0aW9uQmFyUHJpbWl0aXZlLkNvcHlcbiAgICAgICAgY29waWVkRHVyYXRpb249ezIwMDB9XG4gICAgICAgIHJlbmRlcj17XG4gICAgICAgICAgPFRvb2x0aXBJY29uQnV0dG9uXG4gICAgICAgICAgICB0b29sdGlwPVwi5aSN5Yi2XCJcbiAgICAgICAgICAgIGNsYXNzTmFtZT17TUVTU0FHRV9BQ1RJT05fQlVUVE9OX0NMQVNTfVxuICAgICAgICAgIC8+XG4gICAgICAgIH1cbiAgICAgID5cbiAgICAgICAgPEF1aUlmIGNvbmRpdGlvbj17KHMpID0+IHMubWVzc2FnZS5pc0NvcGllZH0+XG4gICAgICAgICAgPENoZWNrSWNvblxuICAgICAgICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgICAgICAgTUVTU0FHRV9BQ1RJT05fSUNPTl9DTEFTUyxcbiAgICAgICAgICAgICAgXCJhbmltYXRlLWluIHpvb20taW4tNTAgZmFkZS1pbiBkdXJhdGlvbi0yMDAgZWFzZS1vdXRcIixcbiAgICAgICAgICAgICl9XG4gICAgICAgICAgLz5cbiAgICAgICAgPC9BdWlJZj5cbiAgICAgICAgPEF1aUlmIGNvbmRpdGlvbj17KHMpID0+ICFzLm1lc3NhZ2UuaXNDb3BpZWR9PlxuICAgICAgICAgIDxDbGlwYm9hcmRJY29uXG4gICAgICAgICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICAgICAgICBNRVNTQUdFX0FDVElPTl9JQ09OX0NMQVNTLFxuICAgICAgICAgICAgICBcImFuaW1hdGUtaW4gem9vbS1pbi03NSBmYWRlLWluIGR1cmF0aW9uLTE1MFwiLFxuICAgICAgICAgICAgKX1cbiAgICAgICAgICAvPlxuICAgICAgICA8L0F1aUlmPlxuICAgICAgPC9BY3Rpb25CYXJQcmltaXRpdmUuQ29weT5cbiAgICAgIDxBY3Rpb25CYXJQcmltaXRpdmUuUmVsb2FkXG4gICAgICAgIHJlbmRlcj17XG4gICAgICAgICAgPFRvb2x0aXBJY29uQnV0dG9uXG4gICAgICAgICAgICB0b29sdGlwPVwi6YeN5paw55Sf5oiQXCJcbiAgICAgICAgICAgIGNsYXNzTmFtZT17TUVTU0FHRV9BQ1RJT05fQlVUVE9OX0NMQVNTfVxuICAgICAgICAgIC8+XG4gICAgICAgIH1cbiAgICAgID5cbiAgICAgICAgPFJlZnJlc2hDd0ljb24gY2xhc3NOYW1lPXtNRVNTQUdFX0FDVElPTl9JQ09OX0NMQVNTfSAvPlxuICAgICAgPC9BY3Rpb25CYXJQcmltaXRpdmUuUmVsb2FkPlxuICAgICAgPEFjdGlvbkJhclByaW1pdGl2ZS5FeHBvcnRNYXJrZG93blxuICAgICAgICByZW5kZXI9e1xuICAgICAgICAgIDxUb29sdGlwSWNvbkJ1dHRvblxuICAgICAgICAgICAgdG9vbHRpcD1cIuWvvOWHuiBNYXJrZG93blwiXG4gICAgICAgICAgICBjbGFzc05hbWU9e01FU1NBR0VfQUNUSU9OX0JVVFRPTl9DTEFTU31cbiAgICAgICAgICAvPlxuICAgICAgICB9XG4gICAgICA+XG4gICAgICAgIDxEb3dubG9hZEljb24gY2xhc3NOYW1lPXtNRVNTQUdFX0FDVElPTl9JQ09OX0NMQVNTfSAvPlxuICAgICAgPC9BY3Rpb25CYXJQcmltaXRpdmUuRXhwb3J0TWFya2Rvd24+XG4gICAgPC9BY3Rpb25CYXJQcmltaXRpdmUuUm9vdD5cbiAgKTtcbn07XG5cbmNvbnN0IFVzZXJNZXNzYWdlOiBGQyA9ICgpID0+IHtcbiAgcmV0dXJuIChcbiAgICA8TWVzc2FnZVByaW1pdGl2ZS5Sb290XG4gICAgICBkYXRhLXNsb3Q9XCJhdWlfdXNlci1tZXNzYWdlLXJvb3RcIlxuICAgICAgY2xhc3NOYW1lPVwiZmFkZS1pbiBzbGlkZS1pbi1mcm9tLWJvdHRvbS0xIGFuaW1hdGUtaW4gZ3JpZCBhdXRvLXJvd3MtYXV0byBncmlkLWNvbHMtW21pbm1heCg3MnB4LDFmcilfYXV0b10gY29udGVudC1zdGFydCBnYXAteS0yIHB4LTIgZHVyYXRpb24tMTUwIFtjb250YWluLWludHJpbnNpYy1zaXplOmF1dG9fNjBweF0gW2NvbnRlbnQtdmlzaWJpbGl0eTphdXRvXSBbJjp3aGVyZSg+KildOmNvbC1zdGFydC0yXCJcbiAgICAgIGRhdGEtcm9sZT1cInVzZXJcIlxuICAgID5cbiAgICAgIDxVc2VyTWVzc2FnZUF0dGFjaG1lbnRzIC8+XG5cbiAgICAgIDxkaXYgY2xhc3NOYW1lPVwiYXVpLXVzZXItbWVzc2FnZS1jb250ZW50LXdyYXBwZXIgcmVsYXRpdmUgY29sLXN0YXJ0LTIgbWluLXctMFwiPlxuICAgICAgICA8ZGl2IGNsYXNzTmFtZT1cImF1aS11c2VyLW1lc3NhZ2UtY29udGVudCBiZy1tdXRlZCB0ZXh0LWZvcmVncm91bmQgcm91bmRlZC14bCBweC00IHB5LTIgd3JhcC1icmVhay13b3JkIGVtcHR5OmhpZGRlblwiPlxuICAgICAgICAgIDxNZXNzYWdlUHJpbWl0aXZlLlBhcnRzIC8+XG4gICAgICAgIDwvZGl2PlxuICAgICAgPC9kaXY+XG5cbiAgICAgIDxkaXZcbiAgICAgICAgZGF0YS1zbG90PVwiYXVpX3VzZXItbWVzc2FnZS1mb290ZXJcIlxuICAgICAgICBjbGFzc05hbWU9XCJjb2wtc3Bhbi1mdWxsIGNvbC1zdGFydC0xIHJvdy1zdGFydC0zIC1tZS0xIGZsZXggbWluLWgtWzM0cHhdIGl0ZW1zLWNlbnRlciBqdXN0aWZ5LWVuZFwiXG4gICAgICA+XG4gICAgICAgIDxkaXZcbiAgICAgICAgICBkYXRhLXNsb3Q9XCJhdWlfdXNlci1hY3Rpb24tYmFyLXNsb3RcIlxuICAgICAgICAgIGNsYXNzTmFtZT1cInctMTYgc2hyaW5rLTBcIlxuICAgICAgICA+XG4gICAgICAgICAgPFVzZXJBY3Rpb25CYXIgLz5cbiAgICAgICAgPC9kaXY+XG4gICAgICAgIDxCcmFuY2hQaWNrZXJcbiAgICAgICAgICBkYXRhLXNsb3Q9XCJhdWlfdXNlci1icmFuY2gtcGlja2VyXCJcbiAgICAgICAgICBjbGFzc05hbWU9XCJqdXN0aWZ5LWVuZFwiXG4gICAgICAgIC8+XG4gICAgICA8L2Rpdj5cbiAgICA8L01lc3NhZ2VQcmltaXRpdmUuUm9vdD5cbiAgKTtcbn07XG5cbmNvbnN0IFVzZXJBY3Rpb25CYXI6IEZDID0gKCkgPT4ge1xuICByZXR1cm4gKFxuICAgIDxBY3Rpb25CYXJQcmltaXRpdmUuUm9vdFxuICAgICAgaGlkZVdoZW5SdW5uaW5nXG4gICAgICBhdXRvaGlkZT1cIm5vdC1sYXN0XCJcbiAgICAgIGF1dG9oaWRlRmxvYXQ9XCJhbHdheXNcIlxuICAgICAgY2xhc3NOYW1lPXtjbihcImF1aS11c2VyLWFjdGlvbi1iYXItcm9vdFwiLCBNRVNTQUdFX0FDVElPTl9CQVJfQ0xBU1MpfVxuICAgID5cbiAgICAgIDxBY3Rpb25CYXJQcmltaXRpdmUuQ29weVxuICAgICAgICBjb3BpZWREdXJhdGlvbj17MjAwMH1cbiAgICAgICAgcmVuZGVyPXtcbiAgICAgICAgICA8VG9vbHRpcEljb25CdXR0b25cbiAgICAgICAgICAgIHRvb2x0aXA9XCLlpI3liLZcIlxuICAgICAgICAgICAgY2xhc3NOYW1lPXtNRVNTQUdFX0FDVElPTl9CVVRUT05fQ0xBU1N9XG4gICAgICAgICAgLz5cbiAgICAgICAgfVxuICAgICAgPlxuICAgICAgICA8QXVpSWYgY29uZGl0aW9uPXsocykgPT4gcy5tZXNzYWdlLmlzQ29waWVkfT5cbiAgICAgICAgICA8Q2hlY2tJY29uXG4gICAgICAgICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICAgICAgICBNRVNTQUdFX0FDVElPTl9JQ09OX0NMQVNTLFxuICAgICAgICAgICAgICBcImFuaW1hdGUtaW4gem9vbS1pbi01MCBmYWRlLWluIGR1cmF0aW9uLTIwMCBlYXNlLW91dFwiLFxuICAgICAgICAgICAgKX1cbiAgICAgICAgICAvPlxuICAgICAgICA8L0F1aUlmPlxuICAgICAgICA8QXVpSWYgY29uZGl0aW9uPXsocykgPT4gIXMubWVzc2FnZS5pc0NvcGllZH0+XG4gICAgICAgICAgPENsaXBib2FyZEljb25cbiAgICAgICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgICAgIE1FU1NBR0VfQUNUSU9OX0lDT05fQ0xBU1MsXG4gICAgICAgICAgICAgIFwiYW5pbWF0ZS1pbiB6b29tLWluLTc1IGZhZGUtaW4gZHVyYXRpb24tMTUwXCIsXG4gICAgICAgICAgICApfVxuICAgICAgICAgIC8+XG4gICAgICAgIDwvQXVpSWY+XG4gICAgICA8L0FjdGlvbkJhclByaW1pdGl2ZS5Db3B5PlxuICAgICAgPEFjdGlvbkJhclByaW1pdGl2ZS5FZGl0XG4gICAgICAgIHJlbmRlcj17XG4gICAgICAgICAgPFRvb2x0aXBJY29uQnV0dG9uXG4gICAgICAgICAgICB0b29sdGlwPVwi57yW6L6RXCJcbiAgICAgICAgICAgIGNsYXNzTmFtZT17Y24oXCJhdWktdXNlci1hY3Rpb24tZWRpdFwiLCBNRVNTQUdFX0FDVElPTl9CVVRUT05fQ0xBU1MpfVxuICAgICAgICAgIC8+XG4gICAgICAgIH1cbiAgICAgID5cbiAgICAgICAgPFBlbmNpbEljb24gY2xhc3NOYW1lPXtNRVNTQUdFX0FDVElPTl9JQ09OX0NMQVNTfSAvPlxuICAgICAgPC9BY3Rpb25CYXJQcmltaXRpdmUuRWRpdD5cbiAgICA8L0FjdGlvbkJhclByaW1pdGl2ZS5Sb290PlxuICApO1xufTtcblxuY29uc3QgRWRpdENvbXBvc2VyOiBGQyA9ICgpID0+IHtcbiAgcmV0dXJuIChcbiAgICA8TWVzc2FnZVByaW1pdGl2ZS5Sb290XG4gICAgICBkYXRhLXNsb3Q9XCJhdWlfZWRpdC1jb21wb3Nlci13cmFwcGVyXCJcbiAgICAgIGNsYXNzTmFtZT1cImZsZXggZmxleC1jb2wgcHgtMlwiXG4gICAgPlxuICAgICAgPENvbXBvc2VyUHJpbWl0aXZlLlJvb3QgY2xhc3NOYW1lPVwiYXVpLWVkaXQtY29tcG9zZXItcm9vdCBib3JkZXItYm9yZGVyLzYwIGRhcms6Ym9yZGVyLW11dGVkLWZvcmVncm91bmQvMTUgbXMtYXV0byBmbGV4IHctZnVsbCBtYXgtdy1bODUlXSBmbGV4LWNvbCByb3VuZGVkLSgtLWNvbXBvc2VyLXJhZGl1cykgYm9yZGVyIGJnLSgtLWNvbXBvc2VyLWJnKSBzaGFkb3ctWzBfNHB4XzE2cHhfLThweF9yZ2JhKDAsMCwwLDAuMDgpLDBfMXB4XzJweF9yZ2JhKDAsMCwwLDAuMDQpXSBkYXJrOnNoYWRvdy1ub25lXCI+XG4gICAgICAgIDxDb21wb3NlclByaW1pdGl2ZS5JbnB1dFxuICAgICAgICAgIGNsYXNzTmFtZT1cImF1aS1lZGl0LWNvbXBvc2VyLWlucHV0IHRleHQtZm9yZWdyb3VuZCBtaW4taC0xNCB3LWZ1bGwgcmVzaXplLW5vbmUgYmctdHJhbnNwYXJlbnQgcHgtNCBwdC0zIHBiLTEgdGV4dC1iYXNlIG91dGxpbmUtbm9uZVwiXG4gICAgICAgICAgYXV0b0ZvY3VzXG4gICAgICAgIC8+XG4gICAgICAgIDxkaXYgY2xhc3NOYW1lPVwiYXVpLWVkaXQtY29tcG9zZXItZm9vdGVyIG14LTIuNSBtYi0yLjUgZmxleCBpdGVtcy1jZW50ZXIgZ2FwLTEuNSBzZWxmLWVuZFwiPlxuICAgICAgICAgIDxDb21wb3NlclByaW1pdGl2ZS5DYW5jZWwgcmVuZGVyPXs8QnV0dG9uIHZhcmlhbnQ9XCJnaG9zdFwiIHNpemU9XCJzbVwiIGNsYXNzTmFtZT1cImgtOCByb3VuZGVkLWZ1bGwgcHgtMy41XCIgLz59PuWPlua2iFxuICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgPC9Db21wb3NlclByaW1pdGl2ZS5DYW5jZWw+XG4gICAgICAgICAgPENvbXBvc2VyUHJpbWl0aXZlLlNlbmQgcmVuZGVyPXs8QnV0dG9uIHNpemU9XCJzbVwiIGNsYXNzTmFtZT1cImgtOCByb3VuZGVkLWZ1bGwgcHgtMy41XCIgLz59PuabtOaWsFxuICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgPC9Db21wb3NlclByaW1pdGl2ZS5TZW5kPlxuICAgICAgICA8L2Rpdj5cbiAgICAgIDwvQ29tcG9zZXJQcmltaXRpdmUuUm9vdD5cbiAgICA8L01lc3NhZ2VQcmltaXRpdmUuUm9vdD5cbiAgKTtcbn07XG5cbmNvbnN0IEJyYW5jaFBpY2tlcjogRkM8QnJhbmNoUGlja2VyUHJpbWl0aXZlLlJvb3QuUHJvcHM+ID0gKHtcbiAgY2xhc3NOYW1lLFxuICAuLi5yZXN0XG59KSA9PiB7XG4gIHJldHVybiAoXG4gICAgPEJyYW5jaFBpY2tlclByaW1pdGl2ZS5Sb290XG4gICAgICBoaWRlV2hlblNpbmdsZUJyYW5jaFxuICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgXCJhdWktYnJhbmNoLXBpY2tlci1yb290IHRleHQtbXV0ZWQtZm9yZWdyb3VuZCAtbXMtMiBtZS0yIGlubGluZS1mbGV4IGl0ZW1zLWNlbnRlciB0ZXh0LXhzXCIsXG4gICAgICAgIGNsYXNzTmFtZSxcbiAgICAgICl9XG4gICAgICB7Li4ucmVzdH1cbiAgICA+XG4gICAgICA8QnJhbmNoUGlja2VyUHJpbWl0aXZlLlByZXZpb3VzIHJlbmRlcj17PFRvb2x0aXBJY29uQnV0dG9uIHRvb2x0aXA9XCLkuIrkuIDkuKpcIiAvPn0+PENoZXZyb25MZWZ0SWNvbiAvPjwvQnJhbmNoUGlja2VyUHJpbWl0aXZlLlByZXZpb3VzPlxuICAgICAgPHNwYW4gY2xhc3NOYW1lPVwiYXVpLWJyYW5jaC1waWNrZXItc3RhdGUgZm9udC1tZWRpdW1cIj5cbiAgICAgICAgPEJyYW5jaFBpY2tlclByaW1pdGl2ZS5OdW1iZXIgLz4gLyA8QnJhbmNoUGlja2VyUHJpbWl0aXZlLkNvdW50IC8+XG4gICAgICA8L3NwYW4+XG4gICAgICA8QnJhbmNoUGlja2VyUHJpbWl0aXZlLk5leHQgcmVuZGVyPXs8VG9vbHRpcEljb25CdXR0b24gdG9vbHRpcD1cIuS4i+S4gOS4qlwiIC8+fT48Q2hldnJvblJpZ2h0SWNvbiAvPjwvQnJhbmNoUGlja2VyUHJpbWl0aXZlLk5leHQ+XG4gICAgPC9CcmFuY2hQaWNrZXJQcmltaXRpdmUuUm9vdD5cbiAgKTtcbn07XG4iXX0=