import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/assistant-ui/attachment.tsx");const useEffect = __vite__cjsImport0_react["useEffect"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport9_react_jsxDevRuntime["jsxDEV"];"use client";
import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { XIcon, PlusIcon, FileText } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { AttachmentPrimitive, ComposerPrimitive, MessagePrimitive, useAuiState, useAui } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { useShallow } from "/node_modules/.vite/deps/zustand_shallow.js?v=1cbaae4d";
import { Tooltip, TooltipContent, TooltipTrigger } from "/src/components/ui/tooltip.tsx";
import { Dialog, DialogTitle, DialogContent, DialogTrigger } from "/src/components/ui/dialog.tsx";
import { Avatar, AvatarImage, AvatarFallback } from "/src/components/ui/avatar.tsx";
import { TooltipIconButton } from "/src/components/assistant-ui/tooltip-icon-button.tsx";
import { cn } from "/src/lib/utils.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/attachment.tsx";
import __vite__cjsImport9_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$(), _s3 = $RefreshSig$(), _s4 = $RefreshSig$(), _s5 = $RefreshSig$(), _s6 = $RefreshSig$();
const useFileSrc = (file) => {
	_s();
	const [src, setSrc] = useState(undefined);
	useEffect(() => {
		if (!file) {
			setSrc(undefined);
			return;
		}
		const objectUrl = URL.createObjectURL(file);
		setSrc(objectUrl);
		return () => {
			URL.revokeObjectURL(objectUrl);
		};
	}, [file]);
	return src;
};
_s(useFileSrc, "nW9vrIWnkOXeUvL6SHopCuupUSA=");
const useAttachmentSrc = () => {
	_s2();
	const { file, src } = useAuiState(useShallow((s) => {
		if (s.attachment.type !== "image") return {};
		if (s.attachment.file) return { file: s.attachment.file };
		const src = s.attachment.content?.filter((c) => c.type === "image")[0]?.image;
		if (!src) return {};
		return { src };
	}));
	return useFileSrc(file) ?? src;
};
_s2(useAttachmentSrc, "BOeWldxenktRjZpqe8OQz95JKKA=", false, function() {
	return [
		useAuiState,
		useShallow,
		useFileSrc
	];
});
const AttachmentPreview = ({ src }) => {
	_s3();
	const [isLoaded, setIsLoaded] = useState(false);
	return /* @__PURE__ */ _jsxDEV("img", {
		src,
		alt: "Attachment preview",
		className: cn("block h-auto max-h-[80vh] w-auto max-w-full object-contain", isLoaded ? "aui-attachment-preview-image-loaded" : "aui-attachment-preview-image-loading invisible"),
		onLoad: () => setIsLoaded(true)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 70,
		columnNumber: 5
	}, this);
};
_s3(AttachmentPreview, "IYJBVyHsXBw9t28YX/YBiMCcttM=");
_c = AttachmentPreview;
const AttachmentPreviewDialog = ({ children }) => {
	_s4();
	const src = useAttachmentSrc();
	if (!src) return children;
	return /* @__PURE__ */ _jsxDEV(Dialog, { children: [/* @__PURE__ */ _jsxDEV(DialogTrigger, {
		className: "aui-attachment-preview-trigger hover:bg-accent/50 cursor-pointer transition-colors",
		children
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 91,
		columnNumber: 7
	}, this), /* @__PURE__ */ _jsxDEV(DialogContent, {
		className: "aui-attachment-preview-dialog-content [&>button]:bg-foreground/60 [&_svg]:text-background [&>button]:hover:[&_svg]:text-destructive p-2 sm:max-w-3xl [&>button]:rounded-full [&>button]:p-1 [&>button]:opacity-100 [&>button]:ring-0!",
		children: [/* @__PURE__ */ _jsxDEV(DialogTitle, {
			className: "aui-sr-only sr-only",
			children: "Image Attachment Preview"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 97,
			columnNumber: 9
		}, this), /* @__PURE__ */ _jsxDEV("div", {
			className: "aui-attachment-preview bg-background relative mx-auto flex max-h-[80dvh] w-full items-center justify-center overflow-hidden",
			children: /* @__PURE__ */ _jsxDEV(AttachmentPreview, { src }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 101,
				columnNumber: 11
			}, this)
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 100,
			columnNumber: 9
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 96,
		columnNumber: 7
	}, this)] }, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 90,
		columnNumber: 5
	}, this);
};
_s4(AttachmentPreviewDialog, "h3DJTaGkPYbKgK4XIg+5XH3ov88=", false, function() {
	return [useAttachmentSrc];
});
_c2 = AttachmentPreviewDialog;
const AttachmentThumb = () => {
	_s5();
	const src = useAttachmentSrc();
	return /* @__PURE__ */ _jsxDEV(Avatar, {
		className: "aui-attachment-tile-avatar h-full w-full rounded-none",
		children: [/* @__PURE__ */ _jsxDEV(AvatarImage, {
			src,
			alt: "Attachment preview",
			className: "aui-attachment-tile-image object-cover"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 113,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV(AvatarFallback, { children: /* @__PURE__ */ _jsxDEV(FileText, { className: "aui-attachment-tile-fallback-icon text-muted-foreground size-8" }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 119,
			columnNumber: 9
		}, this) }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 118,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 112,
		columnNumber: 5
	}, this);
};
_s5(AttachmentThumb, "h3DJTaGkPYbKgK4XIg+5XH3ov88=", false, function() {
	return [useAttachmentSrc];
});
_c3 = AttachmentThumb;
const AttachmentUI = () => {
	_s6();
	const aui = useAui();
	const isComposer = aui.attachment.source !== "message";
	const isImage = useAuiState((s) => s.attachment.type === "image");
	const typeLabel = useAuiState((s) => {
		const type = s.attachment.type;
		switch (type) {
			case "image": return "Image";
			case "document": return "Document";
			case "file": return "File";
			default: return type;
		}
	});
	return /* @__PURE__ */ _jsxDEV(Tooltip, { children: [/* @__PURE__ */ _jsxDEV(AttachmentPrimitive.Root, {
		className: cn("aui-attachment-root relative", isImage && !isComposer && "aui-attachment-root-message only:*:first:size-24"),
		children: [/* @__PURE__ */ _jsxDEV(AttachmentPreviewDialog, { children: /* @__PURE__ */ _jsxDEV(TooltipTrigger, {
			render: /* @__PURE__ */ _jsxDEV("div", {
				className: "aui-attachment-tile bg-muted size-14 cursor-pointer overflow-hidden rounded-[calc(var(--composer-radius)-var(--composer-padding))] border transition-opacity hover:opacity-75",
				role: "button",
				tabIndex: 0,
				"aria-label": `${typeLabel} attachment`
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 155,
				columnNumber: 35
			}, this),
			children: /* @__PURE__ */ _jsxDEV(AttachmentThumb, {}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 155,
				columnNumber: 296
			}, this)
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 155,
			columnNumber: 11
		}, this) }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 154,
			columnNumber: 9
		}, this), isComposer && /* @__PURE__ */ _jsxDEV(AttachmentRemove, {}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 157,
			columnNumber: 24
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 146,
		columnNumber: 7
	}, this), /* @__PURE__ */ _jsxDEV(TooltipContent, {
		side: "top",
		children: /* @__PURE__ */ _jsxDEV(AttachmentPrimitive.Name, {}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 160,
			columnNumber: 9
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 159,
		columnNumber: 7
	}, this)] }, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 145,
		columnNumber: 5
	}, this);
};
_s6(AttachmentUI, "fD9Qy/9MuiZy7+kVcSwJTYXDzn4=", false, function() {
	return [
		useAui,
		useAuiState,
		useAuiState
	];
});
_c4 = AttachmentUI;
const AttachmentRemove = () => {
	return /* @__PURE__ */ _jsxDEV(AttachmentPrimitive.Remove, {
		render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, {
			tooltip: "Remove file",
			className: "aui-attachment-tile-remove text-muted-foreground hover:[&_svg]:text-destructive absolute end-1.5 top-1.5 size-3.5 rounded-full bg-white opacity-100 shadow-sm hover:bg-white! [&_svg]:text-black",
			side: "top"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 168,
			columnNumber: 41
		}, this),
		children: /* @__PURE__ */ _jsxDEV(XIcon, { className: "aui-attachment-remove-icon size-3 dark:stroke-[2.5px]" }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 168,
			columnNumber: 302
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 168,
		columnNumber: 5
	}, this);
};
_c5 = AttachmentRemove;
export const UserMessageAttachments = () => {
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "aui-user-message-attachments-end col-span-full col-start-1 row-start-1 flex w-full flex-row justify-end gap-2",
		children: /* @__PURE__ */ _jsxDEV(MessagePrimitive.Attachments, { children: () => /* @__PURE__ */ _jsxDEV(AttachmentUI, {}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 176,
			columnNumber: 16
		}, this) }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 175,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 174,
		columnNumber: 5
	}, this);
};
_c6 = UserMessageAttachments;
export const ComposerAttachments = () => {
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "aui-composer-attachments flex w-full flex-row items-center gap-2 overflow-x-auto empty:hidden",
		children: /* @__PURE__ */ _jsxDEV(ComposerPrimitive.Attachments, { children: () => /* @__PURE__ */ _jsxDEV(AttachmentUI, {}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 186,
			columnNumber: 16
		}, this) }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 185,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 184,
		columnNumber: 5
	}, this);
};
_c7 = ComposerAttachments;
export const ComposerAddAttachment = ({ disabled = false }) => {
	return /* @__PURE__ */ _jsxDEV(ComposerPrimitive.AddAttachment, {
		disabled,
		render: /* @__PURE__ */ _jsxDEV(TooltipIconButton, {
			tooltip: "Add Attachment",
			side: "bottom",
			variant: "ghost",
			size: "icon",
			className: "aui-composer-add-attachment hover:bg-muted-foreground/15 dark:border-muted-foreground/15 dark:hover:bg-muted-foreground/30 size-7 rounded-full p-1 text-xs font-semibold",
			"aria-label": "Add Attachment",
			disabled
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 196,
			columnNumber: 66
		}, this),
		children: /* @__PURE__ */ _jsxDEV(PlusIcon, { className: "aui-attachment-add-icon size-4.5 stroke-[1.5px]" }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 196,
			columnNumber: 385
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 196,
		columnNumber: 5
	}, this);
};
_c8 = ComposerAddAttachment;
var _c, _c2, _c3, _c4, _c5, _c6, _c7, _c8;
$RefreshReg$(_c, "AttachmentPreview");
$RefreshReg$(_c2, "AttachmentPreviewDialog");
$RefreshReg$(_c3, "AttachmentThumb");
$RefreshReg$(_c4, "AttachmentUI");
$RefreshReg$(_c5, "AttachmentRemove");
$RefreshReg$(_c6, "UserMessageAttachments");
$RefreshReg$(_c7, "ComposerAttachments");
$RefreshReg$(_c8, "ComposerAddAttachment");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/assistant-ui/attachment.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/attachment.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/attachment.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/attachment.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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QVE7R0FBaUIsTUFBSztHQUFTLFNBQVE7R0FBUSxNQUFLO0dBQU8sV0FBVTtHQUEySyxjQUFXO0dBQTJCO0VBQVc7Ozs7O1lBQUcsd0JBQUMsVUFBRCxFQUFVLFdBQVUsa0RBQW1EOzs7OztDQUFrQzs7Ozs7QUFFemUiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiYXR0YWNobWVudC50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiXCJ1c2UgY2xpZW50XCI7XG5cbmltcG9ydCB7IHR5cGUgUHJvcHNXaXRoQ2hpbGRyZW4sIHVzZUVmZmVjdCwgdXNlU3RhdGUsIHR5cGUgRkMgfSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB7IFhJY29uLCBQbHVzSWNvbiwgRmlsZVRleHQgfSBmcm9tIFwibHVjaWRlLXJlYWN0XCI7XG5pbXBvcnQge1xuICBBdHRhY2htZW50UHJpbWl0aXZlLFxuICBDb21wb3NlclByaW1pdGl2ZSxcbiAgTWVzc2FnZVByaW1pdGl2ZSxcbiAgdXNlQXVpU3RhdGUsXG4gIHVzZUF1aSxcbn0gZnJvbSBcIkBhc3Npc3RhbnQtdWkvcmVhY3RcIjtcbmltcG9ydCB7IHVzZVNoYWxsb3cgfSBmcm9tIFwienVzdGFuZC9zaGFsbG93XCI7XG5pbXBvcnQge1xuICBUb29sdGlwLFxuICBUb29sdGlwQ29udGVudCxcbiAgVG9vbHRpcFRyaWdnZXIsXG59IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvdG9vbHRpcFwiO1xuaW1wb3J0IHtcbiAgRGlhbG9nLFxuICBEaWFsb2dUaXRsZSxcbiAgRGlhbG9nQ29udGVudCxcbiAgRGlhbG9nVHJpZ2dlcixcbn0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9kaWFsb2dcIjtcbmltcG9ydCB7IEF2YXRhciwgQXZhdGFySW1hZ2UsIEF2YXRhckZhbGxiYWNrIH0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9hdmF0YXJcIjtcbmltcG9ydCB7IFRvb2x0aXBJY29uQnV0dG9uIH0gZnJvbSBcIkAvY29tcG9uZW50cy9hc3Npc3RhbnQtdWkvdG9vbHRpcC1pY29uLWJ1dHRvblwiO1xuaW1wb3J0IHsgY24gfSBmcm9tIFwiQC9saWIvdXRpbHNcIjtcblxuY29uc3QgdXNlRmlsZVNyYyA9IChmaWxlOiBGaWxlIHwgdW5kZWZpbmVkKSA9PiB7XG4gIGNvbnN0IFtzcmMsIHNldFNyY10gPSB1c2VTdGF0ZTxzdHJpbmcgfCB1bmRlZmluZWQ+KHVuZGVmaW5lZCk7XG5cbiAgdXNlRWZmZWN0KCgpID0+IHtcbiAgICBpZiAoIWZpbGUpIHtcbiAgICAgIHNldFNyYyh1bmRlZmluZWQpO1xuICAgICAgcmV0dXJuO1xuICAgIH1cblxuICAgIGNvbnN0IG9iamVjdFVybCA9IFVSTC5jcmVhdGVPYmplY3RVUkwoZmlsZSk7XG4gICAgc2V0U3JjKG9iamVjdFVybCk7XG5cbiAgICByZXR1cm4gKCkgPT4ge1xuICAgICAgVVJMLnJldm9rZU9iamVjdFVSTChvYmplY3RVcmwpO1xuICAgIH07XG4gIH0sIFtmaWxlXSk7XG5cbiAgcmV0dXJuIHNyYztcbn07XG5cbmNvbnN0IHVzZUF0dGFjaG1lbnRTcmMgPSAoKSA9PiB7XG4gIGNvbnN0IHsgZmlsZSwgc3JjIH0gPSB1c2VBdWlTdGF0ZShcbiAgICB1c2VTaGFsbG93KChzKTogeyBmaWxlPzogRmlsZTsgc3JjPzogc3RyaW5nIH0gPT4ge1xuICAgICAgaWYgKHMuYXR0YWNobWVudC50eXBlICE9PSBcImltYWdlXCIpIHJldHVybiB7fTtcbiAgICAgIGlmIChzLmF0dGFjaG1lbnQuZmlsZSkgcmV0dXJuIHsgZmlsZTogcy5hdHRhY2htZW50LmZpbGUgfTtcbiAgICAgIGNvbnN0IHNyYyA9IHMuYXR0YWNobWVudC5jb250ZW50Py5maWx0ZXIoKGMpID0+IGMudHlwZSA9PT0gXCJpbWFnZVwiKVswXVxuICAgICAgICA/LmltYWdlO1xuICAgICAgaWYgKCFzcmMpIHJldHVybiB7fTtcbiAgICAgIHJldHVybiB7IHNyYyB9O1xuICAgIH0pLFxuICApO1xuXG4gIHJldHVybiB1c2VGaWxlU3JjKGZpbGUpID8/IHNyYztcbn07XG5cbnR5cGUgQXR0YWNobWVudFByZXZpZXdQcm9wcyA9IHtcbiAgc3JjOiBzdHJpbmc7XG59O1xuXG5jb25zdCBBdHRhY2htZW50UHJldmlldzogRkM8QXR0YWNobWVudFByZXZpZXdQcm9wcz4gPSAoeyBzcmMgfSkgPT4ge1xuICBjb25zdCBbaXNMb2FkZWQsIHNldElzTG9hZGVkXSA9IHVzZVN0YXRlKGZhbHNlKTtcbiAgcmV0dXJuIChcbiAgICA8aW1nXG4gICAgICBzcmM9e3NyY31cbiAgICAgIGFsdD1cIkF0dGFjaG1lbnQgcHJldmlld1wiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcImJsb2NrIGgtYXV0byBtYXgtaC1bODB2aF0gdy1hdXRvIG1heC13LWZ1bGwgb2JqZWN0LWNvbnRhaW5cIixcbiAgICAgICAgaXNMb2FkZWRcbiAgICAgICAgICA/IFwiYXVpLWF0dGFjaG1lbnQtcHJldmlldy1pbWFnZS1sb2FkZWRcIlxuICAgICAgICAgIDogXCJhdWktYXR0YWNobWVudC1wcmV2aWV3LWltYWdlLWxvYWRpbmcgaW52aXNpYmxlXCIsXG4gICAgICApfVxuICAgICAgb25Mb2FkPXsoKSA9PiBzZXRJc0xvYWRlZCh0cnVlKX1cbiAgICAvPlxuICApO1xufTtcblxuY29uc3QgQXR0YWNobWVudFByZXZpZXdEaWFsb2c6IEZDPFByb3BzV2l0aENoaWxkcmVuPiA9ICh7IGNoaWxkcmVuIH0pID0+IHtcbiAgY29uc3Qgc3JjID0gdXNlQXR0YWNobWVudFNyYygpO1xuXG4gIGlmICghc3JjKSByZXR1cm4gY2hpbGRyZW47XG5cbiAgcmV0dXJuIChcbiAgICA8RGlhbG9nPlxuICAgICAgPERpYWxvZ1RyaWdnZXJcbiAgICAgICAgY2xhc3NOYW1lPVwiYXVpLWF0dGFjaG1lbnQtcHJldmlldy10cmlnZ2VyIGhvdmVyOmJnLWFjY2VudC81MCBjdXJzb3ItcG9pbnRlciB0cmFuc2l0aW9uLWNvbG9yc1wiXG4gICAgICA+XG4gICAgICAgIHtjaGlsZHJlbn1cbiAgICAgIDwvRGlhbG9nVHJpZ2dlcj5cbiAgICAgIDxEaWFsb2dDb250ZW50IGNsYXNzTmFtZT1cImF1aS1hdHRhY2htZW50LXByZXZpZXctZGlhbG9nLWNvbnRlbnQgWyY+YnV0dG9uXTpiZy1mb3JlZ3JvdW5kLzYwIFsmX3N2Z106dGV4dC1iYWNrZ3JvdW5kIFsmPmJ1dHRvbl06aG92ZXI6WyZfc3ZnXTp0ZXh0LWRlc3RydWN0aXZlIHAtMiBzbTptYXgtdy0zeGwgWyY+YnV0dG9uXTpyb3VuZGVkLWZ1bGwgWyY+YnV0dG9uXTpwLTEgWyY+YnV0dG9uXTpvcGFjaXR5LTEwMCBbJj5idXR0b25dOnJpbmctMCFcIj5cbiAgICAgICAgPERpYWxvZ1RpdGxlIGNsYXNzTmFtZT1cImF1aS1zci1vbmx5IHNyLW9ubHlcIj5cbiAgICAgICAgICBJbWFnZSBBdHRhY2htZW50IFByZXZpZXdcbiAgICAgICAgPC9EaWFsb2dUaXRsZT5cbiAgICAgICAgPGRpdiBjbGFzc05hbWU9XCJhdWktYXR0YWNobWVudC1wcmV2aWV3IGJnLWJhY2tncm91bmQgcmVsYXRpdmUgbXgtYXV0byBmbGV4IG1heC1oLVs4MGR2aF0gdy1mdWxsIGl0ZW1zLWNlbnRlciBqdXN0aWZ5LWNlbnRlciBvdmVyZmxvdy1oaWRkZW5cIj5cbiAgICAgICAgICA8QXR0YWNobWVudFByZXZpZXcgc3JjPXtzcmN9IC8+XG4gICAgICAgIDwvZGl2PlxuICAgICAgPC9EaWFsb2dDb250ZW50PlxuICAgIDwvRGlhbG9nPlxuICApO1xufTtcblxuY29uc3QgQXR0YWNobWVudFRodW1iOiBGQyA9ICgpID0+IHtcbiAgY29uc3Qgc3JjID0gdXNlQXR0YWNobWVudFNyYygpO1xuXG4gIHJldHVybiAoXG4gICAgPEF2YXRhciBjbGFzc05hbWU9XCJhdWktYXR0YWNobWVudC10aWxlLWF2YXRhciBoLWZ1bGwgdy1mdWxsIHJvdW5kZWQtbm9uZVwiPlxuICAgICAgPEF2YXRhckltYWdlXG4gICAgICAgIHNyYz17c3JjfVxuICAgICAgICBhbHQ9XCJBdHRhY2htZW50IHByZXZpZXdcIlxuICAgICAgICBjbGFzc05hbWU9XCJhdWktYXR0YWNobWVudC10aWxlLWltYWdlIG9iamVjdC1jb3ZlclwiXG4gICAgICAvPlxuICAgICAgPEF2YXRhckZhbGxiYWNrPlxuICAgICAgICA8RmlsZVRleHQgY2xhc3NOYW1lPVwiYXVpLWF0dGFjaG1lbnQtdGlsZS1mYWxsYmFjay1pY29uIHRleHQtbXV0ZWQtZm9yZWdyb3VuZCBzaXplLThcIiAvPlxuICAgICAgPC9BdmF0YXJGYWxsYmFjaz5cbiAgICA8L0F2YXRhcj5cbiAgKTtcbn07XG5cbmNvbnN0IEF0dGFjaG1lbnRVSTogRkMgPSAoKSA9PiB7XG4gIGNvbnN0IGF1aSA9IHVzZUF1aSgpO1xuICBjb25zdCBpc0NvbXBvc2VyID0gYXVpLmF0dGFjaG1lbnQuc291cmNlICE9PSBcIm1lc3NhZ2VcIjtcblxuICBjb25zdCBpc0ltYWdlID0gdXNlQXVpU3RhdGUoKHMpID0+IHMuYXR0YWNobWVudC50eXBlID09PSBcImltYWdlXCIpO1xuICBjb25zdCB0eXBlTGFiZWwgPSB1c2VBdWlTdGF0ZSgocykgPT4ge1xuICAgIGNvbnN0IHR5cGUgPSBzLmF0dGFjaG1lbnQudHlwZTtcbiAgICBzd2l0Y2ggKHR5cGUpIHtcbiAgICAgIGNhc2UgXCJpbWFnZVwiOlxuICAgICAgICByZXR1cm4gXCJJbWFnZVwiO1xuICAgICAgY2FzZSBcImRvY3VtZW50XCI6XG4gICAgICAgIHJldHVybiBcIkRvY3VtZW50XCI7XG4gICAgICBjYXNlIFwiZmlsZVwiOlxuICAgICAgICByZXR1cm4gXCJGaWxlXCI7XG4gICAgICBkZWZhdWx0OlxuICAgICAgICByZXR1cm4gdHlwZTtcbiAgICB9XG4gIH0pO1xuXG4gIHJldHVybiAoXG4gICAgPFRvb2x0aXA+XG4gICAgICA8QXR0YWNobWVudFByaW1pdGl2ZS5Sb290XG4gICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgXCJhdWktYXR0YWNobWVudC1yb290IHJlbGF0aXZlXCIsXG4gICAgICAgICAgaXNJbWFnZSAmJlxuICAgICAgICAgICAgIWlzQ29tcG9zZXIgJiZcbiAgICAgICAgICAgIFwiYXVpLWF0dGFjaG1lbnQtcm9vdC1tZXNzYWdlIG9ubHk6KjpmaXJzdDpzaXplLTI0XCIsXG4gICAgICAgICl9XG4gICAgICA+XG4gICAgICAgIDxBdHRhY2htZW50UHJldmlld0RpYWxvZz5cbiAgICAgICAgICA8VG9vbHRpcFRyaWdnZXIgcmVuZGVyPXs8ZGl2IGNsYXNzTmFtZT1cImF1aS1hdHRhY2htZW50LXRpbGUgYmctbXV0ZWQgc2l6ZS0xNCBjdXJzb3ItcG9pbnRlciBvdmVyZmxvdy1oaWRkZW4gcm91bmRlZC1bY2FsYyh2YXIoLS1jb21wb3Nlci1yYWRpdXMpLXZhcigtLWNvbXBvc2VyLXBhZGRpbmcpKV0gYm9yZGVyIHRyYW5zaXRpb24tb3BhY2l0eSBob3ZlcjpvcGFjaXR5LTc1XCIgcm9sZT1cImJ1dHRvblwiIHRhYkluZGV4PXswfSBhcmlhLWxhYmVsPXtgJHt0eXBlTGFiZWx9IGF0dGFjaG1lbnRgfSAvPn0+PEF0dGFjaG1lbnRUaHVtYiAvPjwvVG9vbHRpcFRyaWdnZXI+XG4gICAgICAgIDwvQXR0YWNobWVudFByZXZpZXdEaWFsb2c+XG4gICAgICAgIHtpc0NvbXBvc2VyICYmIDxBdHRhY2htZW50UmVtb3ZlIC8+fVxuICAgICAgPC9BdHRhY2htZW50UHJpbWl0aXZlLlJvb3Q+XG4gICAgICA8VG9vbHRpcENvbnRlbnQgc2lkZT1cInRvcFwiPlxuICAgICAgICA8QXR0YWNobWVudFByaW1pdGl2ZS5OYW1lIC8+XG4gICAgICA8L1Rvb2x0aXBDb250ZW50PlxuICAgIDwvVG9vbHRpcD5cbiAgKTtcbn07XG5cbmNvbnN0IEF0dGFjaG1lbnRSZW1vdmU6IEZDID0gKCkgPT4ge1xuICByZXR1cm4gKFxuICAgIDxBdHRhY2htZW50UHJpbWl0aXZlLlJlbW92ZSByZW5kZXI9ezxUb29sdGlwSWNvbkJ1dHRvbiB0b29sdGlwPVwiUmVtb3ZlIGZpbGVcIiBjbGFzc05hbWU9XCJhdWktYXR0YWNobWVudC10aWxlLXJlbW92ZSB0ZXh0LW11dGVkLWZvcmVncm91bmQgaG92ZXI6WyZfc3ZnXTp0ZXh0LWRlc3RydWN0aXZlIGFic29sdXRlIGVuZC0xLjUgdG9wLTEuNSBzaXplLTMuNSByb3VuZGVkLWZ1bGwgYmctd2hpdGUgb3BhY2l0eS0xMDAgc2hhZG93LXNtIGhvdmVyOmJnLXdoaXRlISBbJl9zdmddOnRleHQtYmxhY2tcIiBzaWRlPVwidG9wXCIgLz59PjxYSWNvbiBjbGFzc05hbWU9XCJhdWktYXR0YWNobWVudC1yZW1vdmUtaWNvbiBzaXplLTMgZGFyazpzdHJva2UtWzIuNXB4XVwiIC8+PC9BdHRhY2htZW50UHJpbWl0aXZlLlJlbW92ZT5cbiAgKTtcbn07XG5cbmV4cG9ydCBjb25zdCBVc2VyTWVzc2FnZUF0dGFjaG1lbnRzOiBGQyA9ICgpID0+IHtcbiAgcmV0dXJuIChcbiAgICA8ZGl2IGNsYXNzTmFtZT1cImF1aS11c2VyLW1lc3NhZ2UtYXR0YWNobWVudHMtZW5kIGNvbC1zcGFuLWZ1bGwgY29sLXN0YXJ0LTEgcm93LXN0YXJ0LTEgZmxleCB3LWZ1bGwgZmxleC1yb3cganVzdGlmeS1lbmQgZ2FwLTJcIj5cbiAgICAgIDxNZXNzYWdlUHJpbWl0aXZlLkF0dGFjaG1lbnRzPlxuICAgICAgICB7KCkgPT4gPEF0dGFjaG1lbnRVSSAvPn1cbiAgICAgIDwvTWVzc2FnZVByaW1pdGl2ZS5BdHRhY2htZW50cz5cbiAgICA8L2Rpdj5cbiAgKTtcbn07XG5cbmV4cG9ydCBjb25zdCBDb21wb3NlckF0dGFjaG1lbnRzOiBGQyA9ICgpID0+IHtcbiAgcmV0dXJuIChcbiAgICA8ZGl2IGNsYXNzTmFtZT1cImF1aS1jb21wb3Nlci1hdHRhY2htZW50cyBmbGV4IHctZnVsbCBmbGV4LXJvdyBpdGVtcy1jZW50ZXIgZ2FwLTIgb3ZlcmZsb3cteC1hdXRvIGVtcHR5OmhpZGRlblwiPlxuICAgICAgPENvbXBvc2VyUHJpbWl0aXZlLkF0dGFjaG1lbnRzPlxuICAgICAgICB7KCkgPT4gPEF0dGFjaG1lbnRVSSAvPn1cbiAgICAgIDwvQ29tcG9zZXJQcmltaXRpdmUuQXR0YWNobWVudHM+XG4gICAgPC9kaXY+XG4gICk7XG59O1xuXG5leHBvcnQgY29uc3QgQ29tcG9zZXJBZGRBdHRhY2htZW50OiBGQzx7IGRpc2FibGVkPzogYm9vbGVhbiB9PiA9ICh7XG4gIGRpc2FibGVkID0gZmFsc2UsXG59KSA9PiB7XG4gIHJldHVybiAoXG4gICAgPENvbXBvc2VyUHJpbWl0aXZlLkFkZEF0dGFjaG1lbnQgZGlzYWJsZWQ9e2Rpc2FibGVkfSByZW5kZXI9ezxUb29sdGlwSWNvbkJ1dHRvbiB0b29sdGlwPVwiQWRkIEF0dGFjaG1lbnRcIiBzaWRlPVwiYm90dG9tXCIgdmFyaWFudD1cImdob3N0XCIgc2l6ZT1cImljb25cIiBjbGFzc05hbWU9XCJhdWktY29tcG9zZXItYWRkLWF0dGFjaG1lbnQgaG92ZXI6YmctbXV0ZWQtZm9yZWdyb3VuZC8xNSBkYXJrOmJvcmRlci1tdXRlZC1mb3JlZ3JvdW5kLzE1IGRhcms6aG92ZXI6YmctbXV0ZWQtZm9yZWdyb3VuZC8zMCBzaXplLTcgcm91bmRlZC1mdWxsIHAtMSB0ZXh0LXhzIGZvbnQtc2VtaWJvbGRcIiBhcmlhLWxhYmVsPVwiQWRkIEF0dGFjaG1lbnRcIiBkaXNhYmxlZD17ZGlzYWJsZWR9IC8+fT48UGx1c0ljb24gY2xhc3NOYW1lPVwiYXVpLWF0dGFjaG1lbnQtYWRkLWljb24gc2l6ZS00LjUgc3Ryb2tlLVsxLjVweF1cIiAvPjwvQ29tcG9zZXJQcmltaXRpdmUuQWRkQXR0YWNobWVudD5cbiAgKTtcbn07XG4iXX0=