import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/AssistantShell.tsx");const useEffect = __vite__cjsImport0_react["useEffect"]; const useRef = __vite__cjsImport0_react["useRef"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport14_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { PanelRightIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { DeepAgentProgressSection } from "/src/assistant/runStatus/DeepAgentProgressSection.tsx";
import { RUN_STATUS_PANEL_ID, RunStatusPanel } from "/src/assistant/runStatus/RunStatusPanel.tsx";
import { ThreadView } from "/src/assistant/ThreadView.tsx";
import { Button } from "/src/components/ui/button.tsx";
import { PluginCatalogSidebar } from "/src/plugins/PluginCatalogSidebar.tsx";
import { PluginDetailsView } from "/src/plugins/PluginDetailsView.tsx";
import { PrimarySidebar } from "/src/shell/PrimarySidebar.tsx?t=1785498657891";
import { SettingsDialog } from "/src/settings/SettingsDialog.tsx?t=1785498657891";
import { WindowTitleBar } from "/src/shell/WindowTitleBar.tsx";
import { useMcpServerManager } from "/src/mcp/McpServerManagerProvider.tsx";
import { useAppNavigation } from "/src/navigation/AppNavigation.tsx";
import { cn } from "/src/lib/utils.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/AssistantShell.tsx";
import __vite__cjsImport14_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
export function AssistantShell({ composerToolbar }) {
	_s();
	const navigation = useAppNavigation();
	const manager = useMcpServerManager();
	const [settingsOpen, setSettingsOpen] = useState(false);
	const settingsButtonRef = useRef(null);
	const [statusPanelOpen, setStatusPanelOpen] = useState(false);
	const statusPanelButtonRef = useRef(null);
	const chatWorkspaceRef = useRef(null);
	const compactRef = useRef(undefined);
	const location = navigation.location;
	const selectedPluginId = location.surface === "plugins" ? location.pluginId ?? manager.catalog[0]?.id : undefined;
	useEffect(() => {
		if (location.surface !== "chat") return;
		const workspace = chatWorkspaceRef.current;
		if (!workspace || typeof ResizeObserver === "undefined") return;
		const observer = new ResizeObserver(([entry]) => {
			if (!entry) return;
			const compact = entry.contentRect.width < 920;
			if (compact && compactRef.current !== true) {
				setStatusPanelOpen(false);
			}
			compactRef.current = compact;
		});
		observer.observe(workspace);
		return () => observer.disconnect();
	}, [location.surface]);
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "app-shell bg-background text-foreground flex h-dvh min-h-0 flex-col overflow-hidden",
		children: [
			/* @__PURE__ */ _jsxDEV(WindowTitleBar, {}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 58,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("div", {
				className: "app-body bg-chrome [&_.primary-sidebar]:border-r-0 flex min-h-0 flex-1 overflow-hidden",
				children: [
					/* @__PURE__ */ _jsxDEV("div", {
						"data-slot": "primary-sidebar-shell",
						"data-state": navigation.sidebarOpen ? "open" : "closed",
						"aria-hidden": !navigation.sidebarOpen,
						inert: !navigation.sidebarOpen,
						className: cn("shrink-0 overflow-hidden transition-[width] duration-[220ms] ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none", navigation.sidebarOpen ? "w-[var(--primary-sidebar-width)]" : "pointer-events-none w-0"),
						children: /* @__PURE__ */ _jsxDEV(PrimarySidebar, {
							settingsOpen,
							onOpenSettings: () => setSettingsOpen(true),
							settingsButtonRef
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 72,
							columnNumber: 11
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 60,
						columnNumber: 9
					}, this),
					location.surface === "plugins" ? /* @__PURE__ */ _jsxDEV(PluginCatalogSidebar, {
						selectedPluginId,
						onSelectPlugin: navigation.openPlugin
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 79,
						columnNumber: 11
					}, this) : null,
					/* @__PURE__ */ _jsxDEV("section", {
						className: "min-w-0 flex-1 overflow-hidden rounded-tl-2xl border-border border-l border-t bg-background",
						children: location.surface === "plugins" ? /* @__PURE__ */ _jsxDEV(PluginDetailsView, { pluginId: selectedPluginId }, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 86,
							columnNumber: 13
						}, this) : /* @__PURE__ */ _jsxDEV("div", {
							ref: chatWorkspaceRef,
							"data-slot": "chat-workspace",
							className: "flex h-full min-h-0 min-w-0",
							children: [/* @__PURE__ */ _jsxDEV("div", {
								className: "relative flex h-full min-h-0 min-w-0 flex-1",
								children: [/* @__PURE__ */ _jsxDEV(ThreadView, { composerToolbar }, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 94,
									columnNumber: 17
								}, this), /* @__PURE__ */ _jsxDEV(Button, {
									ref: statusPanelButtonRef,
									type: "button",
									variant: "outline",
									size: "icon",
									"data-slot": "run-status-panel-toggle",
									"aria-label": statusPanelOpen ? "折叠任务状态栏" : "展开任务状态栏",
									"aria-controls": RUN_STATUS_PANEL_ID,
									"aria-expanded": statusPanelOpen,
									onClick: () => setStatusPanelOpen((open) => !open),
									className: "absolute top-3 right-3 z-10 size-8 rounded-md bg-background/90 shadow-sm backdrop-blur-sm",
									children: /* @__PURE__ */ _jsxDEV(PanelRightIcon, {
										"aria-hidden": "true",
										className: "size-4"
									}, void 0, false, {
										fileName: _jsxFileName,
										lineNumber: 107,
										columnNumber: 19
									}, this)
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 95,
									columnNumber: 17
								}, this)]
							}, void 0, true, {
								fileName: _jsxFileName,
								lineNumber: 93,
								columnNumber: 15
							}, this), /* @__PURE__ */ _jsxDEV(RunStatusPanel, {
								open: statusPanelOpen,
								returnFocusRef: statusPanelButtonRef,
								children: /* @__PURE__ */ _jsxDEV(DeepAgentProgressSection, {}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 114,
									columnNumber: 17
								}, this)
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 110,
								columnNumber: 15
							}, this)]
						}, void 0, true, {
							fileName: _jsxFileName,
							lineNumber: 88,
							columnNumber: 13
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 84,
						columnNumber: 9
					}, this)
				]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 59,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(SettingsDialog, {
				open: settingsOpen,
				onOpenChange: setSettingsOpen,
				returnFocusRef: settingsButtonRef
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 120,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 57,
		columnNumber: 5
	}, this);
}
_s(AssistantShell, "MYw5ItQ0ZK/FGff3uG1p77GIs1w=", false, function() {
	return [useAppNavigation, useMcpServerManager];
});
_c = AssistantShell;
var _c;
$RefreshReg$(_c, "AssistantShell");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/AssistantShell.tsx?t=1785498657891";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/AssistantShell.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/AssistantShell.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/AssistantShell.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxXQUFXLFFBQVEsZ0JBQWdDO0FBQzVELFNBQVMsc0JBQXNCO0FBQy9CLFNBQVMsZ0NBQWdDO0FBQ3pDLFNBQ0UscUJBQ0Esc0JBQ0s7QUFDUCxTQUFTLGtCQUFrQjtBQUMzQixTQUFTLGNBQWM7QUFDdkIsU0FBUyw0QkFBNEI7QUFDckMsU0FBUyx5QkFBeUI7QUFDbEMsU0FBUyxzQkFBc0I7QUFDL0IsU0FBUyxzQkFBc0I7QUFDL0IsU0FBUyxzQkFBc0I7QUFDL0IsU0FBUywyQkFBMkI7QUFDcEMsU0FBUyx3QkFBd0I7QUFDakMsU0FBUyxVQUFVOzs7O0FBRW5CLE9BQU8sU0FBUyxlQUFlLEVBQzdCLG1CQUdDOztDQUNELE1BQU0sYUFBYSxpQkFBaUI7Q0FDcEMsTUFBTSxVQUFVLG9CQUFvQjtDQUNwQyxNQUFNLENBQUMsY0FBYyxtQkFBbUIsU0FBUyxLQUFLO0NBQ3RELE1BQU0sb0JBQW9CLE9BQTBCLElBQUk7Q0FDeEQsTUFBTSxDQUFDLGlCQUFpQixzQkFBc0IsU0FBUyxLQUFLO0NBQzVELE1BQU0sdUJBQXVCLE9BQTBCLElBQUk7Q0FDM0QsTUFBTSxtQkFBbUIsT0FBdUIsSUFBSTtDQUNwRCxNQUFNLGFBQWEsT0FBNEIsU0FBUztDQUN4RCxNQUFNLFdBQVcsV0FBVztDQUM1QixNQUFNLG1CQUNKLFNBQVMsWUFBWSxZQUNoQixTQUFTLFlBQVksUUFBUSxRQUFRLElBQUksS0FDMUM7Q0FFTixnQkFBZ0I7RUFDZCxJQUFJLFNBQVMsWUFBWSxRQUFRO0VBQ2pDLE1BQU0sWUFBWSxpQkFBaUI7RUFDbkMsSUFBSSxDQUFDLGFBQWEsT0FBTyxtQkFBbUIsYUFBYTtFQUV6RCxNQUFNLFdBQVcsSUFBSSxnQkFBZ0IsQ0FBQyxXQUFXO0dBQy9DLElBQUksQ0FBQyxPQUFPO0dBQ1osTUFBTSxVQUFVLE1BQU0sWUFBWSxRQUFRO0dBQzFDLElBQUksV0FBVyxXQUFXLFlBQVksTUFBTTtJQUMxQyxtQkFBbUIsS0FBSztHQUMxQjtHQUNBLFdBQVcsVUFBVTtFQUN2QixDQUFDO0VBRUQsU0FBUyxRQUFRLFNBQVM7RUFDMUIsYUFBYSxTQUFTLFdBQVc7Q0FDbkMsR0FBRyxDQUFDLFNBQVMsT0FBTyxDQUFDO0NBRXJCLE9BQ0Usd0JBQUMsT0FBRDtFQUFLLFdBQVU7WUFBZjtHQUNFLHdCQUFDLGdCQUFELENBQWlCOzs7OztHQUNqQix3QkFBQyxPQUFEO0lBQUssV0FBVTtjQUFmO0tBQ0Usd0JBQUMsT0FBRDtNQUNFLGFBQVU7TUFDVixjQUFZLFdBQVcsY0FBYyxTQUFTO01BQzlDLGVBQWEsQ0FBQyxXQUFXO01BQ3pCLE9BQU8sQ0FBQyxXQUFXO01BQ25CLFdBQVcsR0FDVCxpSUFDQSxXQUFXLGNBQ1AscUNBQ0EseUJBQ047Z0JBRUEsd0JBQUMsZ0JBQUQ7T0FDZ0I7T0FDZCxzQkFBc0IsZ0JBQWdCLElBQUk7T0FDdkI7TUFDcEI7Ozs7O0tBQ0U7Ozs7O0tBQ0osU0FBUyxZQUFZLFlBQ3BCLHdCQUFDLHNCQUFEO01BQ29CO01BQ2xCLGdCQUFnQixXQUFXO0tBQzVCOzs7O2dCQUNDO0tBQ0osd0JBQUMsV0FBRDtNQUFTLFdBQVU7Z0JBQ2hCLFNBQVMsWUFBWSxZQUNwQix3QkFBQyxtQkFBRCxFQUFtQixVQUFVLGlCQUFtQjs7OztpQkFFaEQsd0JBQUMsT0FBRDtPQUNFLEtBQUs7T0FDTCxhQUFVO09BQ1YsV0FBVTtpQkFIWixDQUtFLHdCQUFDLE9BQUQ7UUFBSyxXQUFVO2tCQUFmLENBQ0Usd0JBQUMsWUFBRCxFQUE2QixnQkFBa0I7Ozs7a0JBQy9DLHdCQUFDLFFBQUQ7U0FDRSxLQUFLO1NBQ0wsTUFBSztTQUNMLFNBQVE7U0FDUixNQUFLO1NBQ0wsYUFBVTtTQUNWLGNBQVksa0JBQWtCLFlBQVk7U0FDMUMsaUJBQWU7U0FDZixpQkFBZTtTQUNmLGVBQWUsb0JBQW9CLFNBQVMsQ0FBQyxJQUFJO1NBQ2pELFdBQVU7bUJBRVYsd0JBQUMsZ0JBQUQ7VUFBZ0IsZUFBWTtVQUFPLFdBQVU7U0FBVTs7Ozs7UUFDakQ7Ozs7Z0JBQ0w7Ozs7O2lCQUNMLHdCQUFDLGdCQUFEO1FBQ0UsTUFBTTtRQUNOLGdCQUFnQjtrQkFFaEIsd0JBQUMsMEJBQUQsQ0FBMkI7Ozs7O09BQ2I7Ozs7ZUFDYjs7Ozs7O0tBRUE7Ozs7O0lBQ047Ozs7OztHQUNMLHdCQUFDLGdCQUFEO0lBQ0UsTUFBTTtJQUNOLGNBQWM7SUFDZCxnQkFBZ0I7R0FDakI7Ozs7O0VBQ0U7Ozs7OztBQUVUIiwibmFtZXMiOltdLCJzb3VyY2VzIjpbIkFzc2lzdGFudFNoZWxsLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyB1c2VFZmZlY3QsIHVzZVJlZiwgdXNlU3RhdGUsIHR5cGUgUmVhY3ROb2RlIH0gZnJvbSBcInJlYWN0XCI7XG5pbXBvcnQgeyBQYW5lbFJpZ2h0SWNvbiB9IGZyb20gXCJsdWNpZGUtcmVhY3RcIjtcbmltcG9ydCB7IERlZXBBZ2VudFByb2dyZXNzU2VjdGlvbiB9IGZyb20gXCJAL2Fzc2lzdGFudC9ydW5TdGF0dXMvRGVlcEFnZW50UHJvZ3Jlc3NTZWN0aW9uXCI7XG5pbXBvcnQge1xuICBSVU5fU1RBVFVTX1BBTkVMX0lELFxuICBSdW5TdGF0dXNQYW5lbCxcbn0gZnJvbSBcIkAvYXNzaXN0YW50L3J1blN0YXR1cy9SdW5TdGF0dXNQYW5lbFwiO1xuaW1wb3J0IHsgVGhyZWFkVmlldyB9IGZyb20gXCJAL2Fzc2lzdGFudC9UaHJlYWRWaWV3XCI7XG5pbXBvcnQgeyBCdXR0b24gfSBmcm9tIFwiQC9jb21wb25lbnRzL3VpL2J1dHRvblwiO1xuaW1wb3J0IHsgUGx1Z2luQ2F0YWxvZ1NpZGViYXIgfSBmcm9tIFwiQC9wbHVnaW5zL1BsdWdpbkNhdGFsb2dTaWRlYmFyXCI7XG5pbXBvcnQgeyBQbHVnaW5EZXRhaWxzVmlldyB9IGZyb20gXCJAL3BsdWdpbnMvUGx1Z2luRGV0YWlsc1ZpZXdcIjtcbmltcG9ydCB7IFByaW1hcnlTaWRlYmFyIH0gZnJvbSBcIkAvc2hlbGwvUHJpbWFyeVNpZGViYXJcIjtcbmltcG9ydCB7IFNldHRpbmdzRGlhbG9nIH0gZnJvbSBcIkAvc2V0dGluZ3MvU2V0dGluZ3NEaWFsb2dcIjtcbmltcG9ydCB7IFdpbmRvd1RpdGxlQmFyIH0gZnJvbSBcIkAvc2hlbGwvV2luZG93VGl0bGVCYXJcIjtcbmltcG9ydCB7IHVzZU1jcFNlcnZlck1hbmFnZXIgfSBmcm9tIFwiQC9tY3AvTWNwU2VydmVyTWFuYWdlclByb3ZpZGVyXCI7XG5pbXBvcnQgeyB1c2VBcHBOYXZpZ2F0aW9uIH0gZnJvbSBcIkAvbmF2aWdhdGlvbi9BcHBOYXZpZ2F0aW9uXCI7XG5pbXBvcnQgeyBjbiB9IGZyb20gXCJAL2xpYi91dGlsc1wiO1xuXG5leHBvcnQgZnVuY3Rpb24gQXNzaXN0YW50U2hlbGwoe1xuICBjb21wb3NlclRvb2xiYXIsXG59OiB7XG4gIGNvbXBvc2VyVG9vbGJhcj86IFJlYWN0Tm9kZTtcbn0pIHtcbiAgY29uc3QgbmF2aWdhdGlvbiA9IHVzZUFwcE5hdmlnYXRpb24oKTtcbiAgY29uc3QgbWFuYWdlciA9IHVzZU1jcFNlcnZlck1hbmFnZXIoKTtcbiAgY29uc3QgW3NldHRpbmdzT3Blbiwgc2V0U2V0dGluZ3NPcGVuXSA9IHVzZVN0YXRlKGZhbHNlKTtcbiAgY29uc3Qgc2V0dGluZ3NCdXR0b25SZWYgPSB1c2VSZWY8SFRNTEJ1dHRvbkVsZW1lbnQ+KG51bGwpO1xuICBjb25zdCBbc3RhdHVzUGFuZWxPcGVuLCBzZXRTdGF0dXNQYW5lbE9wZW5dID0gdXNlU3RhdGUoZmFsc2UpO1xuICBjb25zdCBzdGF0dXNQYW5lbEJ1dHRvblJlZiA9IHVzZVJlZjxIVE1MQnV0dG9uRWxlbWVudD4obnVsbCk7XG4gIGNvbnN0IGNoYXRXb3Jrc3BhY2VSZWYgPSB1c2VSZWY8SFRNTERpdkVsZW1lbnQ+KG51bGwpO1xuICBjb25zdCBjb21wYWN0UmVmID0gdXNlUmVmPGJvb2xlYW4gfCB1bmRlZmluZWQ+KHVuZGVmaW5lZCk7XG4gIGNvbnN0IGxvY2F0aW9uID0gbmF2aWdhdGlvbi5sb2NhdGlvbjtcbiAgY29uc3Qgc2VsZWN0ZWRQbHVnaW5JZCA9XG4gICAgbG9jYXRpb24uc3VyZmFjZSA9PT0gXCJwbHVnaW5zXCJcbiAgICAgID8gKGxvY2F0aW9uLnBsdWdpbklkID8/IG1hbmFnZXIuY2F0YWxvZ1swXT8uaWQpXG4gICAgICA6IHVuZGVmaW5lZDtcblxuICB1c2VFZmZlY3QoKCkgPT4ge1xuICAgIGlmIChsb2NhdGlvbi5zdXJmYWNlICE9PSBcImNoYXRcIikgcmV0dXJuO1xuICAgIGNvbnN0IHdvcmtzcGFjZSA9IGNoYXRXb3Jrc3BhY2VSZWYuY3VycmVudDtcbiAgICBpZiAoIXdvcmtzcGFjZSB8fCB0eXBlb2YgUmVzaXplT2JzZXJ2ZXIgPT09IFwidW5kZWZpbmVkXCIpIHJldHVybjtcblxuICAgIGNvbnN0IG9ic2VydmVyID0gbmV3IFJlc2l6ZU9ic2VydmVyKChbZW50cnldKSA9PiB7XG4gICAgICBpZiAoIWVudHJ5KSByZXR1cm47XG4gICAgICBjb25zdCBjb21wYWN0ID0gZW50cnkuY29udGVudFJlY3Qud2lkdGggPCA5MjA7XG4gICAgICBpZiAoY29tcGFjdCAmJiBjb21wYWN0UmVmLmN1cnJlbnQgIT09IHRydWUpIHtcbiAgICAgICAgc2V0U3RhdHVzUGFuZWxPcGVuKGZhbHNlKTtcbiAgICAgIH1cbiAgICAgIGNvbXBhY3RSZWYuY3VycmVudCA9IGNvbXBhY3Q7XG4gICAgfSk7XG5cbiAgICBvYnNlcnZlci5vYnNlcnZlKHdvcmtzcGFjZSk7XG4gICAgcmV0dXJuICgpID0+IG9ic2VydmVyLmRpc2Nvbm5lY3QoKTtcbiAgfSwgW2xvY2F0aW9uLnN1cmZhY2VdKTtcblxuICByZXR1cm4gKFxuICAgIDxkaXYgY2xhc3NOYW1lPVwiYXBwLXNoZWxsIGJnLWJhY2tncm91bmQgdGV4dC1mb3JlZ3JvdW5kIGZsZXggaC1kdmggbWluLWgtMCBmbGV4LWNvbCBvdmVyZmxvdy1oaWRkZW5cIj5cbiAgICAgIDxXaW5kb3dUaXRsZUJhciAvPlxuICAgICAgPGRpdiBjbGFzc05hbWU9XCJhcHAtYm9keSBiZy1jaHJvbWUgWyZfLnByaW1hcnktc2lkZWJhcl06Ym9yZGVyLXItMCBmbGV4IG1pbi1oLTAgZmxleC0xIG92ZXJmbG93LWhpZGRlblwiPlxuICAgICAgICA8ZGl2XG4gICAgICAgICAgZGF0YS1zbG90PVwicHJpbWFyeS1zaWRlYmFyLXNoZWxsXCJcbiAgICAgICAgICBkYXRhLXN0YXRlPXtuYXZpZ2F0aW9uLnNpZGViYXJPcGVuID8gXCJvcGVuXCIgOiBcImNsb3NlZFwifVxuICAgICAgICAgIGFyaWEtaGlkZGVuPXshbmF2aWdhdGlvbi5zaWRlYmFyT3Blbn1cbiAgICAgICAgICBpbmVydD17IW5hdmlnYXRpb24uc2lkZWJhck9wZW59XG4gICAgICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgICAgIFwic2hyaW5rLTAgb3ZlcmZsb3ctaGlkZGVuIHRyYW5zaXRpb24tW3dpZHRoXSBkdXJhdGlvbi1bMjIwbXNdIGVhc2UtW2N1YmljLWJlemllcigwLjIyLDEsMC4zNiwxKV0gbW90aW9uLXJlZHVjZTp0cmFuc2l0aW9uLW5vbmVcIixcbiAgICAgICAgICAgIG5hdmlnYXRpb24uc2lkZWJhck9wZW5cbiAgICAgICAgICAgICAgPyBcInctW3ZhcigtLXByaW1hcnktc2lkZWJhci13aWR0aCldXCJcbiAgICAgICAgICAgICAgOiBcInBvaW50ZXItZXZlbnRzLW5vbmUgdy0wXCIsXG4gICAgICAgICAgKX1cbiAgICAgICAgPlxuICAgICAgICAgIDxQcmltYXJ5U2lkZWJhclxuICAgICAgICAgICAgc2V0dGluZ3NPcGVuPXtzZXR0aW5nc09wZW59XG4gICAgICAgICAgICBvbk9wZW5TZXR0aW5ncz17KCkgPT4gc2V0U2V0dGluZ3NPcGVuKHRydWUpfVxuICAgICAgICAgICAgc2V0dGluZ3NCdXR0b25SZWY9e3NldHRpbmdzQnV0dG9uUmVmfVxuICAgICAgICAgIC8+XG4gICAgICAgIDwvZGl2PlxuICAgICAgICB7bG9jYXRpb24uc3VyZmFjZSA9PT0gXCJwbHVnaW5zXCIgPyAoXG4gICAgICAgICAgPFBsdWdpbkNhdGFsb2dTaWRlYmFyXG4gICAgICAgICAgICBzZWxlY3RlZFBsdWdpbklkPXtzZWxlY3RlZFBsdWdpbklkfVxuICAgICAgICAgICAgb25TZWxlY3RQbHVnaW49e25hdmlnYXRpb24ub3BlblBsdWdpbn1cbiAgICAgICAgICAvPlxuICAgICAgICApIDogbnVsbH1cbiAgICAgICAgPHNlY3Rpb24gY2xhc3NOYW1lPVwibWluLXctMCBmbGV4LTEgb3ZlcmZsb3ctaGlkZGVuIHJvdW5kZWQtdGwtMnhsIGJvcmRlci1ib3JkZXIgYm9yZGVyLWwgYm9yZGVyLXQgYmctYmFja2dyb3VuZFwiPlxuICAgICAgICAgIHtsb2NhdGlvbi5zdXJmYWNlID09PSBcInBsdWdpbnNcIiA/IChcbiAgICAgICAgICAgIDxQbHVnaW5EZXRhaWxzVmlldyBwbHVnaW5JZD17c2VsZWN0ZWRQbHVnaW5JZH0gLz5cbiAgICAgICAgICApIDogKFxuICAgICAgICAgICAgPGRpdlxuICAgICAgICAgICAgICByZWY9e2NoYXRXb3Jrc3BhY2VSZWZ9XG4gICAgICAgICAgICAgIGRhdGEtc2xvdD1cImNoYXQtd29ya3NwYWNlXCJcbiAgICAgICAgICAgICAgY2xhc3NOYW1lPVwiZmxleCBoLWZ1bGwgbWluLWgtMCBtaW4tdy0wXCJcbiAgICAgICAgICAgID5cbiAgICAgICAgICAgICAgPGRpdiBjbGFzc05hbWU9XCJyZWxhdGl2ZSBmbGV4IGgtZnVsbCBtaW4taC0wIG1pbi13LTAgZmxleC0xXCI+XG4gICAgICAgICAgICAgICAgPFRocmVhZFZpZXcgY29tcG9zZXJUb29sYmFyPXtjb21wb3NlclRvb2xiYXJ9IC8+XG4gICAgICAgICAgICAgICAgPEJ1dHRvblxuICAgICAgICAgICAgICAgICAgcmVmPXtzdGF0dXNQYW5lbEJ1dHRvblJlZn1cbiAgICAgICAgICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgICAgICAgICAgdmFyaWFudD1cIm91dGxpbmVcIlxuICAgICAgICAgICAgICAgICAgc2l6ZT1cImljb25cIlxuICAgICAgICAgICAgICAgICAgZGF0YS1zbG90PVwicnVuLXN0YXR1cy1wYW5lbC10b2dnbGVcIlxuICAgICAgICAgICAgICAgICAgYXJpYS1sYWJlbD17c3RhdHVzUGFuZWxPcGVuID8gXCLmipjlj6Dku7vliqHnirbmgIHmoI9cIiA6IFwi5bGV5byA5Lu75Yqh54q25oCB5qCPXCJ9XG4gICAgICAgICAgICAgICAgICBhcmlhLWNvbnRyb2xzPXtSVU5fU1RBVFVTX1BBTkVMX0lEfVxuICAgICAgICAgICAgICAgICAgYXJpYS1leHBhbmRlZD17c3RhdHVzUGFuZWxPcGVufVxuICAgICAgICAgICAgICAgICAgb25DbGljaz17KCkgPT4gc2V0U3RhdHVzUGFuZWxPcGVuKChvcGVuKSA9PiAhb3Blbil9XG4gICAgICAgICAgICAgICAgICBjbGFzc05hbWU9XCJhYnNvbHV0ZSB0b3AtMyByaWdodC0zIHotMTAgc2l6ZS04IHJvdW5kZWQtbWQgYmctYmFja2dyb3VuZC85MCBzaGFkb3ctc20gYmFja2Ryb3AtYmx1ci1zbVwiXG4gICAgICAgICAgICAgICAgPlxuICAgICAgICAgICAgICAgICAgPFBhbmVsUmlnaHRJY29uIGFyaWEtaGlkZGVuPVwidHJ1ZVwiIGNsYXNzTmFtZT1cInNpemUtNFwiIC8+XG4gICAgICAgICAgICAgICAgPC9CdXR0b24+XG4gICAgICAgICAgICAgIDwvZGl2PlxuICAgICAgICAgICAgICA8UnVuU3RhdHVzUGFuZWxcbiAgICAgICAgICAgICAgICBvcGVuPXtzdGF0dXNQYW5lbE9wZW59XG4gICAgICAgICAgICAgICAgcmV0dXJuRm9jdXNSZWY9e3N0YXR1c1BhbmVsQnV0dG9uUmVmfVxuICAgICAgICAgICAgICA+XG4gICAgICAgICAgICAgICAgPERlZXBBZ2VudFByb2dyZXNzU2VjdGlvbiAvPlxuICAgICAgICAgICAgICA8L1J1blN0YXR1c1BhbmVsPlxuICAgICAgICAgICAgPC9kaXY+XG4gICAgICAgICAgKX1cbiAgICAgICAgPC9zZWN0aW9uPlxuICAgICAgPC9kaXY+XG4gICAgICA8U2V0dGluZ3NEaWFsb2dcbiAgICAgICAgb3Blbj17c2V0dGluZ3NPcGVufVxuICAgICAgICBvbk9wZW5DaGFuZ2U9e3NldFNldHRpbmdzT3Blbn1cbiAgICAgICAgcmV0dXJuRm9jdXNSZWY9e3NldHRpbmdzQnV0dG9uUmVmfVxuICAgICAgLz5cbiAgICA8L2Rpdj5cbiAgKTtcbn1cbiJdfQ==