import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/ui/command.tsx");const React = ((m, n) => n || !m?.__esModule ? {	...typeof m === "object" && !Array.isArray(m) || typeof m === "function" ? m : {},	default: m} : m)(__vite__cjsImport0_react, 1);const _jsxDEV = __vite__cjsImport6_react_jsxDevRuntime["jsxDEV"];"use client";
import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { Command as CommandPrimitive } from "/node_modules/.vite/deps/cmdk.js?v=732862b3";
import { cn } from "/src/lib/utils.ts";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "/src/components/ui/dialog.tsx";
import { InputGroup, InputGroupAddon } from "/src/components/ui/input-group.tsx";
import { SearchIcon, CheckIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/ui/command.tsx";
import __vite__cjsImport6_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
function Command({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(CommandPrimitive, {
		"data-slot": "command",
		className: cn("flex size-full flex-col overflow-hidden rounded-xl! bg-popover p-1 text-popover-foreground", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 25,
		columnNumber: 5
	}, this);
}
_c = Command;
function CommandDialog({ title = "Command Palette", description = "Search for a command to run...", children, className, showCloseButton = false, ...props }) {
	return /* @__PURE__ */ _jsxDEV(Dialog, {
		...props,
		children: [/* @__PURE__ */ _jsxDEV(DialogHeader, {
			className: "sr-only",
			children: [/* @__PURE__ */ _jsxDEV(DialogTitle, { children: title }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 53,
				columnNumber: 9
			}, this), /* @__PURE__ */ _jsxDEV(DialogDescription, { children: description }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 54,
				columnNumber: 9
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 52,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV(DialogContent, {
			className: cn("top-1/3 translate-y-0 overflow-hidden rounded-xl! p-0", className),
			showCloseButton,
			children
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 56,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 51,
		columnNumber: 5
	}, this);
}
_c2 = CommandDialog;
function CommandInput({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "command-input-wrapper",
		className: "p-1 pb-0",
		children: /* @__PURE__ */ _jsxDEV(InputGroup, {
			className: "h-8! rounded-lg! border-input/30 bg-input/30 shadow-none! *:data-[slot=input-group-addon]:pl-2!",
			children: [/* @__PURE__ */ _jsxDEV(CommandPrimitive.Input, {
				"data-slot": "command-input",
				className: cn("w-full text-sm outline-hidden disabled:cursor-not-allowed disabled:opacity-50", className),
				...props
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 76,
				columnNumber: 9
			}, this), /* @__PURE__ */ _jsxDEV(InputGroupAddon, { children: /* @__PURE__ */ _jsxDEV(SearchIcon, { className: "size-4 shrink-0 opacity-50" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 85,
				columnNumber: 11
			}, this) }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 84,
				columnNumber: 9
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 75,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 74,
		columnNumber: 5
	}, this);
}
_c3 = CommandInput;
function CommandList({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(CommandPrimitive.List, {
		"data-slot": "command-list",
		className: cn("no-scrollbar max-h-72 scroll-py-1 overflow-x-hidden overflow-y-auto outline-none", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 97,
		columnNumber: 5
	}, this);
}
_c4 = CommandList;
function CommandEmpty({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(CommandPrimitive.Empty, {
		"data-slot": "command-empty",
		className: cn("py-6 text-center text-sm", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 113,
		columnNumber: 5
	}, this);
}
_c5 = CommandEmpty;
function CommandGroup({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(CommandPrimitive.Group, {
		"data-slot": "command-group",
		className: cn("overflow-hidden p-1 text-foreground **:[[cmdk-group-heading]]:px-2 **:[[cmdk-group-heading]]:py-1.5 **:[[cmdk-group-heading]]:text-xs **:[[cmdk-group-heading]]:font-medium **:[[cmdk-group-heading]]:text-muted-foreground", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 126,
		columnNumber: 5
	}, this);
}
_c6 = CommandGroup;
function CommandSeparator({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV(CommandPrimitive.Separator, {
		"data-slot": "command-separator",
		className: cn("-mx-1 h-px bg-border", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 142,
		columnNumber: 5
	}, this);
}
_c7 = CommandSeparator;
function CommandItem({ className, children, ...props }) {
	return /* @__PURE__ */ _jsxDEV(CommandPrimitive.Item, {
		"data-slot": "command-item",
		className: cn("group/command-item relative flex cursor-default items-center gap-2 rounded-sm px-2 py-1.5 text-sm outline-hidden select-none in-data-[slot=dialog-content]:rounded-lg! data-[disabled=true]:pointer-events-none data-[disabled=true]:opacity-50 data-[selected=true]:bg-muted data-[selected=true]:text-foreground [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4 data-[selected=true]:*:[svg]:text-foreground", className),
		...props,
		children: [children, /* @__PURE__ */ _jsxDEV(CheckIcon, { className: "ml-auto opacity-0 group-has-data-[slot=command-shortcut]/command-item:hidden group-data-[checked=true]/command-item:opacity-100" }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 165,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 156,
		columnNumber: 5
	}, this);
}
_c8 = CommandItem;
function CommandShortcut({ className, ...props }) {
	return /* @__PURE__ */ _jsxDEV("span", {
		"data-slot": "command-shortcut",
		className: cn("ml-auto text-xs tracking-widest text-muted-foreground group-data-[selected=true]/command-item:text-foreground", className),
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 175,
		columnNumber: 5
	}, this);
}
_c9 = CommandShortcut;
export { Command, CommandDialog, CommandInput, CommandList, CommandEmpty, CommandGroup, CommandItem, CommandShortcut, CommandSeparator };
var _c, _c2, _c3, _c4, _c5, _c6, _c7, _c8, _c9;
$RefreshReg$(_c, "Command");
$RefreshReg$(_c2, "CommandDialog");
$RefreshReg$(_c3, "CommandInput");
$RefreshReg$(_c4, "CommandList");
$RefreshReg$(_c5, "CommandEmpty");
$RefreshReg$(_c6, "CommandGroup");
$RefreshReg$(_c7, "CommandSeparator");
$RefreshReg$(_c8, "CommandItem");
$RefreshReg$(_c9, "CommandShortcut");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/ui/command.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/ui/command.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/ui/command.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/ui/command.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUE7QUFFQSxZQUFZLFdBQVc7QUFDdkIsU0FBUyxXQUFXLHdCQUF3QjtBQUU1QyxTQUFTLFVBQVU7QUFDbkIsU0FDRSxRQUNBLGVBQ0EsbUJBQ0EsY0FDQSxtQkFDSztBQUNQLFNBQ0UsWUFDQSx1QkFDSztBQUNQLFNBQVMsWUFBWSxpQkFBaUI7OztBQUV0QyxTQUFTLFFBQVEsRUFDZixXQUNBLEdBQUcsU0FDNkM7Q0FDaEQsT0FDRSx3QkFBQyxrQkFBRDtFQUNFLGFBQVU7RUFDVixXQUFXLEdBQ1QsOEZBQ0EsU0FDRjtFQUNBLEdBQUk7Q0FDTDs7Ozs7QUFFTDs7QUFFQSxTQUFTLGNBQWMsRUFDckIsUUFBUSxtQkFDUixjQUFjLGtDQUNkLFVBQ0EsV0FDQSxrQkFBa0IsT0FDbEIsR0FBRyxTQU9GO0NBQ0QsT0FDRSx3QkFBQyxRQUFEO0VBQVEsR0FBSTtZQUFaLENBQ0Usd0JBQUMsY0FBRDtHQUFjLFdBQVU7YUFBeEIsQ0FDRSx3QkFBQyxhQUFELFlBQWMsTUFBbUI7Ozs7YUFDakMsd0JBQUMsbUJBQUQsWUFBb0IsWUFBK0I7Ozs7V0FDdkM7Ozs7O1lBQ2Qsd0JBQUMsZUFBRDtHQUNFLFdBQVcsR0FDVCx5REFDQSxTQUNGO0dBQ2lCO0dBRWhCO0VBQ1k7Ozs7VUFDVDs7Ozs7O0FBRVo7O0FBRUEsU0FBUyxhQUFhLEVBQ3BCLFdBQ0EsR0FBRyxTQUNtRDtDQUN0RCxPQUNFLHdCQUFDLE9BQUQ7RUFBSyxhQUFVO0VBQXdCLFdBQVU7WUFDL0Msd0JBQUMsWUFBRDtHQUFZLFdBQVU7YUFBdEIsQ0FDRSx3QkFBQyxpQkFBaUIsT0FBbEI7SUFDRSxhQUFVO0lBQ1YsV0FBVyxHQUNULGlGQUNBLFNBQ0Y7SUFDQSxHQUFJO0dBQ0w7Ozs7YUFDRCx3QkFBQyxpQkFBRCxZQUNFLHdCQUFDLFlBQUQsRUFBWSxXQUFVLDZCQUE4Qjs7OztZQUNyQzs7OztXQUNQOzs7Ozs7Q0FDVDs7Ozs7QUFFVDs7QUFFQSxTQUFTLFlBQVksRUFDbkIsV0FDQSxHQUFHLFNBQ2tEO0NBQ3JELE9BQ0Usd0JBQUMsaUJBQWlCLE1BQWxCO0VBQ0UsYUFBVTtFQUNWLFdBQVcsR0FDVCxvRkFDQSxTQUNGO0VBQ0EsR0FBSTtDQUNMOzs7OztBQUVMOztBQUVBLFNBQVMsYUFBYSxFQUNwQixXQUNBLEdBQUcsU0FDbUQ7Q0FDdEQsT0FDRSx3QkFBQyxpQkFBaUIsT0FBbEI7RUFDRSxhQUFVO0VBQ1YsV0FBVyxHQUFHLDRCQUE0QixTQUFTO0VBQ25ELEdBQUk7Q0FDTDs7Ozs7QUFFTDs7QUFFQSxTQUFTLGFBQWEsRUFDcEIsV0FDQSxHQUFHLFNBQ21EO0NBQ3RELE9BQ0Usd0JBQUMsaUJBQWlCLE9BQWxCO0VBQ0UsYUFBVTtFQUNWLFdBQVcsR0FDVCwrTkFDQSxTQUNGO0VBQ0EsR0FBSTtDQUNMOzs7OztBQUVMOztBQUVBLFNBQVMsaUJBQWlCLEVBQ3hCLFdBQ0EsR0FBRyxTQUN1RDtDQUMxRCxPQUNFLHdCQUFDLGlCQUFpQixXQUFsQjtFQUNFLGFBQVU7RUFDVixXQUFXLEdBQUcsd0JBQXdCLFNBQVM7RUFDL0MsR0FBSTtDQUNMOzs7OztBQUVMOztBQUVBLFNBQVMsWUFBWSxFQUNuQixXQUNBLFVBQ0EsR0FBRyxTQUNrRDtDQUNyRCxPQUNFLHdCQUFDLGlCQUFpQixNQUFsQjtFQUNFLGFBQVU7RUFDVixXQUFXLEdBQ1QscWJBQ0EsU0FDRjtFQUNBLEdBQUk7WUFOTixDQVFHLFVBQ0Qsd0JBQUMsV0FBRCxFQUFXLFdBQVUsa0lBQW1JOzs7O1VBQ25JOzs7Ozs7QUFFM0I7O0FBRUEsU0FBUyxnQkFBZ0IsRUFDdkIsV0FDQSxHQUFHLFNBQzRCO0NBQy9CLE9BQ0Usd0JBQUMsUUFBRDtFQUNFLGFBQVU7RUFDVixXQUFXLEdBQ1QsaUhBQ0EsU0FDRjtFQUNBLEdBQUk7Q0FDTDs7Ozs7QUFFTDs7QUFFQSxTQUNFLFNBQ0EsZUFDQSxjQUNBLGFBQ0EsY0FDQSxjQUNBLGFBQ0EsaUJBQ0EiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiY29tbWFuZC50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiXCJ1c2UgY2xpZW50XCJcblxuaW1wb3J0ICogYXMgUmVhY3QgZnJvbSBcInJlYWN0XCJcbmltcG9ydCB7IENvbW1hbmQgYXMgQ29tbWFuZFByaW1pdGl2ZSB9IGZyb20gXCJjbWRrXCJcblxuaW1wb3J0IHsgY24gfSBmcm9tIFwiQC9saWIvdXRpbHNcIlxuaW1wb3J0IHtcbiAgRGlhbG9nLFxuICBEaWFsb2dDb250ZW50LFxuICBEaWFsb2dEZXNjcmlwdGlvbixcbiAgRGlhbG9nSGVhZGVyLFxuICBEaWFsb2dUaXRsZSxcbn0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9kaWFsb2dcIlxuaW1wb3J0IHtcbiAgSW5wdXRHcm91cCxcbiAgSW5wdXRHcm91cEFkZG9uLFxufSBmcm9tIFwiQC9jb21wb25lbnRzL3VpL2lucHV0LWdyb3VwXCJcbmltcG9ydCB7IFNlYXJjaEljb24sIENoZWNrSWNvbiB9IGZyb20gXCJsdWNpZGUtcmVhY3RcIlxuXG5mdW5jdGlvbiBDb21tYW5kKHtcbiAgY2xhc3NOYW1lLFxuICAuLi5wcm9wc1xufTogUmVhY3QuQ29tcG9uZW50UHJvcHM8dHlwZW9mIENvbW1hbmRQcmltaXRpdmU+KSB7XG4gIHJldHVybiAoXG4gICAgPENvbW1hbmRQcmltaXRpdmVcbiAgICAgIGRhdGEtc2xvdD1cImNvbW1hbmRcIlxuICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgXCJmbGV4IHNpemUtZnVsbCBmbGV4LWNvbCBvdmVyZmxvdy1oaWRkZW4gcm91bmRlZC14bCEgYmctcG9wb3ZlciBwLTEgdGV4dC1wb3BvdmVyLWZvcmVncm91bmRcIixcbiAgICAgICAgY2xhc3NOYW1lXG4gICAgICApfVxuICAgICAgey4uLnByb3BzfVxuICAgIC8+XG4gIClcbn1cblxuZnVuY3Rpb24gQ29tbWFuZERpYWxvZyh7XG4gIHRpdGxlID0gXCJDb21tYW5kIFBhbGV0dGVcIixcbiAgZGVzY3JpcHRpb24gPSBcIlNlYXJjaCBmb3IgYSBjb21tYW5kIHRvIHJ1bi4uLlwiLFxuICBjaGlsZHJlbixcbiAgY2xhc3NOYW1lLFxuICBzaG93Q2xvc2VCdXR0b24gPSBmYWxzZSxcbiAgLi4ucHJvcHNcbn06IE9taXQ8UmVhY3QuQ29tcG9uZW50UHJvcHM8dHlwZW9mIERpYWxvZz4sIFwiY2hpbGRyZW5cIj4gJiB7XG4gIHRpdGxlPzogc3RyaW5nXG4gIGRlc2NyaXB0aW9uPzogc3RyaW5nXG4gIGNsYXNzTmFtZT86IHN0cmluZ1xuICBzaG93Q2xvc2VCdXR0b24/OiBib29sZWFuXG4gIGNoaWxkcmVuOiBSZWFjdC5SZWFjdE5vZGVcbn0pIHtcbiAgcmV0dXJuIChcbiAgICA8RGlhbG9nIHsuLi5wcm9wc30+XG4gICAgICA8RGlhbG9nSGVhZGVyIGNsYXNzTmFtZT1cInNyLW9ubHlcIj5cbiAgICAgICAgPERpYWxvZ1RpdGxlPnt0aXRsZX08L0RpYWxvZ1RpdGxlPlxuICAgICAgICA8RGlhbG9nRGVzY3JpcHRpb24+e2Rlc2NyaXB0aW9ufTwvRGlhbG9nRGVzY3JpcHRpb24+XG4gICAgICA8L0RpYWxvZ0hlYWRlcj5cbiAgICAgIDxEaWFsb2dDb250ZW50XG4gICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgXCJ0b3AtMS8zIHRyYW5zbGF0ZS15LTAgb3ZlcmZsb3ctaGlkZGVuIHJvdW5kZWQteGwhIHAtMFwiLFxuICAgICAgICAgIGNsYXNzTmFtZVxuICAgICAgICApfVxuICAgICAgICBzaG93Q2xvc2VCdXR0b249e3Nob3dDbG9zZUJ1dHRvbn1cbiAgICAgID5cbiAgICAgICAge2NoaWxkcmVufVxuICAgICAgPC9EaWFsb2dDb250ZW50PlxuICAgIDwvRGlhbG9nPlxuICApXG59XG5cbmZ1bmN0aW9uIENvbW1hbmRJbnB1dCh7XG4gIGNsYXNzTmFtZSxcbiAgLi4ucHJvcHNcbn06IFJlYWN0LkNvbXBvbmVudFByb3BzPHR5cGVvZiBDb21tYW5kUHJpbWl0aXZlLklucHV0Pikge1xuICByZXR1cm4gKFxuICAgIDxkaXYgZGF0YS1zbG90PVwiY29tbWFuZC1pbnB1dC13cmFwcGVyXCIgY2xhc3NOYW1lPVwicC0xIHBiLTBcIj5cbiAgICAgIDxJbnB1dEdyb3VwIGNsYXNzTmFtZT1cImgtOCEgcm91bmRlZC1sZyEgYm9yZGVyLWlucHV0LzMwIGJnLWlucHV0LzMwIHNoYWRvdy1ub25lISAqOmRhdGEtW3Nsb3Q9aW5wdXQtZ3JvdXAtYWRkb25dOnBsLTIhXCI+XG4gICAgICAgIDxDb21tYW5kUHJpbWl0aXZlLklucHV0XG4gICAgICAgICAgZGF0YS1zbG90PVwiY29tbWFuZC1pbnB1dFwiXG4gICAgICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgICAgIFwidy1mdWxsIHRleHQtc20gb3V0bGluZS1oaWRkZW4gZGlzYWJsZWQ6Y3Vyc29yLW5vdC1hbGxvd2VkIGRpc2FibGVkOm9wYWNpdHktNTBcIixcbiAgICAgICAgICAgIGNsYXNzTmFtZVxuICAgICAgICAgICl9XG4gICAgICAgICAgey4uLnByb3BzfVxuICAgICAgICAvPlxuICAgICAgICA8SW5wdXRHcm91cEFkZG9uPlxuICAgICAgICAgIDxTZWFyY2hJY29uIGNsYXNzTmFtZT1cInNpemUtNCBzaHJpbmstMCBvcGFjaXR5LTUwXCIgLz5cbiAgICAgICAgPC9JbnB1dEdyb3VwQWRkb24+XG4gICAgICA8L0lucHV0R3JvdXA+XG4gICAgPC9kaXY+XG4gIClcbn1cblxuZnVuY3Rpb24gQ29tbWFuZExpc3Qoe1xuICBjbGFzc05hbWUsXG4gIC4uLnByb3BzXG59OiBSZWFjdC5Db21wb25lbnRQcm9wczx0eXBlb2YgQ29tbWFuZFByaW1pdGl2ZS5MaXN0Pikge1xuICByZXR1cm4gKFxuICAgIDxDb21tYW5kUHJpbWl0aXZlLkxpc3RcbiAgICAgIGRhdGEtc2xvdD1cImNvbW1hbmQtbGlzdFwiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcIm5vLXNjcm9sbGJhciBtYXgtaC03MiBzY3JvbGwtcHktMSBvdmVyZmxvdy14LWhpZGRlbiBvdmVyZmxvdy15LWF1dG8gb3V0bGluZS1ub25lXCIsXG4gICAgICAgIGNsYXNzTmFtZVxuICAgICAgKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmZ1bmN0aW9uIENvbW1hbmRFbXB0eSh7XG4gIGNsYXNzTmFtZSxcbiAgLi4ucHJvcHNcbn06IFJlYWN0LkNvbXBvbmVudFByb3BzPHR5cGVvZiBDb21tYW5kUHJpbWl0aXZlLkVtcHR5Pikge1xuICByZXR1cm4gKFxuICAgIDxDb21tYW5kUHJpbWl0aXZlLkVtcHR5XG4gICAgICBkYXRhLXNsb3Q9XCJjb21tYW5kLWVtcHR5XCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXCJweS02IHRleHQtY2VudGVyIHRleHQtc21cIiwgY2xhc3NOYW1lKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmZ1bmN0aW9uIENvbW1hbmRHcm91cCh7XG4gIGNsYXNzTmFtZSxcbiAgLi4ucHJvcHNcbn06IFJlYWN0LkNvbXBvbmVudFByb3BzPHR5cGVvZiBDb21tYW5kUHJpbWl0aXZlLkdyb3VwPikge1xuICByZXR1cm4gKFxuICAgIDxDb21tYW5kUHJpbWl0aXZlLkdyb3VwXG4gICAgICBkYXRhLXNsb3Q9XCJjb21tYW5kLWdyb3VwXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwib3ZlcmZsb3ctaGlkZGVuIHAtMSB0ZXh0LWZvcmVncm91bmQgKio6W1tjbWRrLWdyb3VwLWhlYWRpbmddXTpweC0yICoqOltbY21kay1ncm91cC1oZWFkaW5nXV06cHktMS41ICoqOltbY21kay1ncm91cC1oZWFkaW5nXV06dGV4dC14cyAqKjpbW2NtZGstZ3JvdXAtaGVhZGluZ11dOmZvbnQtbWVkaXVtICoqOltbY21kay1ncm91cC1oZWFkaW5nXV06dGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCIsXG4gICAgICAgIGNsYXNzTmFtZVxuICAgICAgKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmZ1bmN0aW9uIENvbW1hbmRTZXBhcmF0b3Ioe1xuICBjbGFzc05hbWUsXG4gIC4uLnByb3BzXG59OiBSZWFjdC5Db21wb25lbnRQcm9wczx0eXBlb2YgQ29tbWFuZFByaW1pdGl2ZS5TZXBhcmF0b3I+KSB7XG4gIHJldHVybiAoXG4gICAgPENvbW1hbmRQcmltaXRpdmUuU2VwYXJhdG9yXG4gICAgICBkYXRhLXNsb3Q9XCJjb21tYW5kLXNlcGFyYXRvclwiXG4gICAgICBjbGFzc05hbWU9e2NuKFwiLW14LTEgaC1weCBiZy1ib3JkZXJcIiwgY2xhc3NOYW1lKX1cbiAgICAgIHsuLi5wcm9wc31cbiAgICAvPlxuICApXG59XG5cbmZ1bmN0aW9uIENvbW1hbmRJdGVtKHtcbiAgY2xhc3NOYW1lLFxuICBjaGlsZHJlbixcbiAgLi4ucHJvcHNcbn06IFJlYWN0LkNvbXBvbmVudFByb3BzPHR5cGVvZiBDb21tYW5kUHJpbWl0aXZlLkl0ZW0+KSB7XG4gIHJldHVybiAoXG4gICAgPENvbW1hbmRQcmltaXRpdmUuSXRlbVxuICAgICAgZGF0YS1zbG90PVwiY29tbWFuZC1pdGVtXCJcbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIFwiZ3JvdXAvY29tbWFuZC1pdGVtIHJlbGF0aXZlIGZsZXggY3Vyc29yLWRlZmF1bHQgaXRlbXMtY2VudGVyIGdhcC0yIHJvdW5kZWQtc20gcHgtMiBweS0xLjUgdGV4dC1zbSBvdXRsaW5lLWhpZGRlbiBzZWxlY3Qtbm9uZSBpbi1kYXRhLVtzbG90PWRpYWxvZy1jb250ZW50XTpyb3VuZGVkLWxnISBkYXRhLVtkaXNhYmxlZD10cnVlXTpwb2ludGVyLWV2ZW50cy1ub25lIGRhdGEtW2Rpc2FibGVkPXRydWVdOm9wYWNpdHktNTAgZGF0YS1bc2VsZWN0ZWQ9dHJ1ZV06YmctbXV0ZWQgZGF0YS1bc2VsZWN0ZWQ9dHJ1ZV06dGV4dC1mb3JlZ3JvdW5kIFsmX3N2Z106cG9pbnRlci1ldmVudHMtbm9uZSBbJl9zdmddOnNocmluay0wIFsmX3N2Zzpub3QoW2NsYXNzKj0nc2l6ZS0nXSldOnNpemUtNCBkYXRhLVtzZWxlY3RlZD10cnVlXToqOltzdmddOnRleHQtZm9yZWdyb3VuZFwiLFxuICAgICAgICBjbGFzc05hbWVcbiAgICAgICl9XG4gICAgICB7Li4ucHJvcHN9XG4gICAgPlxuICAgICAge2NoaWxkcmVufVxuICAgICAgPENoZWNrSWNvbiBjbGFzc05hbWU9XCJtbC1hdXRvIG9wYWNpdHktMCBncm91cC1oYXMtZGF0YS1bc2xvdD1jb21tYW5kLXNob3J0Y3V0XS9jb21tYW5kLWl0ZW06aGlkZGVuIGdyb3VwLWRhdGEtW2NoZWNrZWQ9dHJ1ZV0vY29tbWFuZC1pdGVtOm9wYWNpdHktMTAwXCIgLz5cbiAgICA8L0NvbW1hbmRQcmltaXRpdmUuSXRlbT5cbiAgKVxufVxuXG5mdW5jdGlvbiBDb21tYW5kU2hvcnRjdXQoe1xuICBjbGFzc05hbWUsXG4gIC4uLnByb3BzXG59OiBSZWFjdC5Db21wb25lbnRQcm9wczxcInNwYW5cIj4pIHtcbiAgcmV0dXJuIChcbiAgICA8c3BhblxuICAgICAgZGF0YS1zbG90PVwiY29tbWFuZC1zaG9ydGN1dFwiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcIm1sLWF1dG8gdGV4dC14cyB0cmFja2luZy13aWRlc3QgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kIGdyb3VwLWRhdGEtW3NlbGVjdGVkPXRydWVdL2NvbW1hbmQtaXRlbTp0ZXh0LWZvcmVncm91bmRcIixcbiAgICAgICAgY2xhc3NOYW1lXG4gICAgICApfVxuICAgICAgey4uLnByb3BzfVxuICAgIC8+XG4gIClcbn1cblxuZXhwb3J0IHtcbiAgQ29tbWFuZCxcbiAgQ29tbWFuZERpYWxvZyxcbiAgQ29tbWFuZElucHV0LFxuICBDb21tYW5kTGlzdCxcbiAgQ29tbWFuZEVtcHR5LFxuICBDb21tYW5kR3JvdXAsXG4gIENvbW1hbmRJdGVtLFxuICBDb21tYW5kU2hvcnRjdXQsXG4gIENvbW1hbmRTZXBhcmF0b3IsXG59XG4iXX0=