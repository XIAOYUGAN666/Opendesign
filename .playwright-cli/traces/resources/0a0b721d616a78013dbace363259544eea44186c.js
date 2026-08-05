import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/plugins/PluginDetailsView.tsx");const _jsxDEV = __vite__cjsImport7_react_jsxDevRuntime["jsxDEV"];const useEffect = __vite__cjsImport6_react["useEffect"]; const useRef = __vite__cjsImport6_react["useRef"]; const useState = __vite__cjsImport6_react["useState"];import { policyForVisibleTool } from "/src/assistant/approval/toolPolicyMigration.ts";
import { Button } from "/src/components/ui/button.tsx";
import { cn } from "/src/lib/utils.ts";
import { McpStatusBadge, mcpStatusLabel } from "/src/mcp/McpStatusBadge.tsx";
import { useMcpServerManager } from "/src/mcp/McpServerManagerProvider.tsx";
import { DownloadIcon, PauseIcon, PlayIcon, PowerIcon, RefreshCwIcon, SquareIcon, Trash2Icon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import __vite__cjsImport6_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/plugins/PluginDetailsView.tsx";
import __vite__cjsImport7_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$();
export function PluginDetailsView({ pluginId }) {
	_s();
	const manager = useMcpServerManager();
	const plugin = manager.catalog.find((candidate) => candidate.id === pluginId) ?? manager.catalog[0];
	if (!plugin) {
		return /* @__PURE__ */ _jsxDEV("main", {
			"aria-label": "连接器详情",
			className: "flex h-full items-center justify-center text-sm text-muted-foreground",
			children: "暂无可安装连接器"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 30,
			columnNumber: 7
		}, this);
	}
	const server = manager.serverById(plugin.id);
	const status = manager.statusForPlugin(plugin);
	const isInstalled = plugin.installState === "installed" || status !== "not_installed";
	const isRunning = status === "running";
	const isMutating = manager.mutatingServerId === plugin.id || manager.isMutating;
	const visibleTools = manager.visibleToolsForServer(plugin.id);
	const logs = manager.logsForServer(plugin.id);
	const refreshLogs = manager.refreshLogs;
	const refreshTools = manager.refreshTools;
	const [isLogPaused, setIsLogPaused] = useState(false);
	const logViewportRef = useRef(null);
	useEffect(() => {
		if (isInstalled) {
			void refreshLogs(plugin.id);
		}
	}, [
		isInstalled,
		plugin.id,
		refreshLogs
	]);
	useEffect(() => {
		if (isRunning) {
			void refreshTools(plugin.id);
		}
	}, [
		isRunning,
		plugin.id,
		refreshTools
	]);
	useEffect(() => {
		if (!isLogPaused) {
			const viewport = logViewportRef.current;
			if (viewport) {
				viewport.scrollTop = viewport.scrollHeight;
			}
		}
	}, [isLogPaused, logs]);
	return /* @__PURE__ */ _jsxDEV("main", {
		"aria-label": "连接器详情",
		className: "plugin-details flex h-full min-h-0 flex-col bg-background",
		children: [/* @__PURE__ */ _jsxDEV("div", {
			className: "border-b px-6 py-5",
			children: [
				/* @__PURE__ */ _jsxDEV("div", {
					className: "flex flex-wrap items-start justify-between gap-4",
					children: [/* @__PURE__ */ _jsxDEV("div", {
						className: "min-w-0",
						children: [
							/* @__PURE__ */ _jsxDEV("h1", {
								className: "truncate text-2xl font-semibold tracking-tight",
								children: plugin.name
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 80,
								columnNumber: 13
							}, this),
							/* @__PURE__ */ _jsxDEV("p", {
								className: "mt-2 max-w-2xl text-sm text-muted-foreground",
								children: plugin.description
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 83,
								columnNumber: 13
							}, this),
							/* @__PURE__ */ _jsxDEV("div", {
								className: "mt-3 flex flex-wrap items-center gap-2 text-xs text-muted-foreground",
								children: [/* @__PURE__ */ _jsxDEV("span", { children: ["Version ", plugin.version] }, void 0, true, {
									fileName: _jsxFileName,
									lineNumber: 87,
									columnNumber: 15
								}, this), /* @__PURE__ */ _jsxDEV("span", { children: ["MCP Server ID: ", plugin.id] }, void 0, true, {
									fileName: _jsxFileName,
									lineNumber: 88,
									columnNumber: 15
								}, this)]
							}, void 0, true, {
								fileName: _jsxFileName,
								lineNumber: 86,
								columnNumber: 13
							}, this)
						]
					}, void 0, true, {
						fileName: _jsxFileName,
						lineNumber: 79,
						columnNumber: 11
					}, this), /* @__PURE__ */ _jsxDEV(McpStatusBadge, { status }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 91,
						columnNumber: 11
					}, this)]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 78,
					columnNumber: 9
				}, this),
				/* @__PURE__ */ _jsxDEV("div", {
					className: "mt-5 flex flex-wrap items-center gap-2",
					children: [
						!isInstalled ? /* @__PURE__ */ _jsxDEV(Button, {
							type: "button",
							onClick: () => void manager.installServer(plugin.id),
							disabled: isMutating,
							"aria-label": "安装 " + plugin.name,
							children: [/* @__PURE__ */ _jsxDEV(DownloadIcon, { className: "size-4" }, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 102,
								columnNumber: 15
							}, this), manager.mutatingServerId === plugin.id ? "安装中" : "安装"]
						}, void 0, true, {
							fileName: _jsxFileName,
							lineNumber: 96,
							columnNumber: 13
						}, this) : isRunning ? /* @__PURE__ */ _jsxDEV(Button, {
							type: "button",
							variant: "outline",
							onClick: () => void manager.stopServer(plugin.id),
							disabled: isMutating,
							children: [/* @__PURE__ */ _jsxDEV(SquareIcon, { className: "size-4" }, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 112,
								columnNumber: 15
							}, this), "停止"]
						}, void 0, true, {
							fileName: _jsxFileName,
							lineNumber: 106,
							columnNumber: 13
						}, this) : /* @__PURE__ */ _jsxDEV(Button, {
							type: "button",
							onClick: () => void manager.startServer(plugin.id),
							disabled: isMutating,
							children: [/* @__PURE__ */ _jsxDEV(PowerIcon, { className: "size-4" }, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 121,
								columnNumber: 15
							}, this), status === "error" ? "重试启动" : "启动"]
						}, void 0, true, {
							fileName: _jsxFileName,
							lineNumber: 116,
							columnNumber: 13
						}, this),
						isInstalled ? /* @__PURE__ */ _jsxDEV(Button, {
							type: "button",
							variant: "outline",
							onClick: () => void manager.refreshHealth(plugin.id),
							disabled: isMutating,
							children: [/* @__PURE__ */ _jsxDEV(RefreshCwIcon, { className: "size-4" }, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 132,
								columnNumber: 15
							}, this), "重新检查"]
						}, void 0, true, {
							fileName: _jsxFileName,
							lineNumber: 126,
							columnNumber: 13
						}, this) : null,
						isInstalled ? /* @__PURE__ */ _jsxDEV(Button, {
							type: "button",
							variant: "destructive",
							onClick: () => {
								if (window.confirm(`确定卸载 ${plugin.name} 吗？这会停止连接器并清理其审批策略。`)) {
									void manager.uninstallServer(plugin.id);
								}
							},
							disabled: isMutating,
							children: [/* @__PURE__ */ _jsxDEV(Trash2Icon, { className: "size-4" }, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 151,
								columnNumber: 15
							}, this), "卸载"]
						}, void 0, true, {
							fileName: _jsxFileName,
							lineNumber: 137,
							columnNumber: 13
						}, this) : null
					]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 94,
					columnNumber: 9
				}, this),
				manager.error || server?.error ? /* @__PURE__ */ _jsxDEV("div", {
					className: "mt-4 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive",
					children: [/* @__PURE__ */ _jsxDEV("p", { children: manager.error || server?.error }, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 159,
						columnNumber: 13
					}, this), manager.hasPolicyCleanupDebt ? /* @__PURE__ */ _jsxDEV(Button, {
						type: "button",
						variant: "outline",
						size: "sm",
						onClick: () => void manager.retryPolicyCleanup(),
						disabled: isMutating,
						children: "重试清理审批策略"
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 161,
						columnNumber: 15
					}, this) : null]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 158,
					columnNumber: 11
				}, this) : null
			]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 77,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("div", {
			className: "min-h-0 flex-1 space-y-6 overflow-y-auto px-6 py-5",
			children: [
				/* @__PURE__ */ _jsxDEV("section", {
					className: "grid gap-3 text-sm sm:grid-cols-2 xl:grid-cols-3",
					children: [
						/* @__PURE__ */ _jsxDEV(Detail, {
							label: "安装状态",
							value: isInstalled ? "已安装" : "未安装"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 177,
							columnNumber: 11
						}, this),
						/* @__PURE__ */ _jsxDEV(Detail, {
							label: "运行状态",
							value: mcpStatusLabel(status)
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 178,
							columnNumber: 11
						}, this),
						/* @__PURE__ */ _jsxDEV(Detail, {
							label: "Endpoint",
							value: server?.url ?? "未连接",
							mono: true
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 179,
							columnNumber: 11
						}, this)
					]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 176,
					columnNumber: 9
				}, this),
				isInstalled ? /* @__PURE__ */ _jsxDEV("section", {
					className: "space-y-2",
					children: [/* @__PURE__ */ _jsxDEV("div", {
						className: "flex items-center justify-between gap-3",
						children: [/* @__PURE__ */ _jsxDEV("h2", {
							className: "text-sm font-medium",
							children: "MCP 工具"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 185,
							columnNumber: 15
						}, this), /* @__PURE__ */ _jsxDEV(Button, {
							type: "button",
							variant: "outline",
							size: "sm",
							onClick: () => void manager.refreshTools(plugin.id),
							disabled: isMutating || !isRunning,
							children: [/* @__PURE__ */ _jsxDEV(RefreshCwIcon, { className: "size-4" }, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 193,
								columnNumber: 17
							}, this), "刷新工具"]
						}, void 0, true, {
							fileName: _jsxFileName,
							lineNumber: 186,
							columnNumber: 15
						}, this)]
					}, void 0, true, {
						fileName: _jsxFileName,
						lineNumber: 184,
						columnNumber: 13
					}, this), /* @__PURE__ */ _jsxDEV("ul", {
						className: "space-y-1.5",
						"aria-label": "MCP 工具",
						children: [visibleTools.map((tool) => /* @__PURE__ */ _jsxDEV("li", {
							className: cn("flex items-center justify-between gap-3 rounded-lg border border-border/60 px-3 py-2 text-xs", manager.toolPolicyForServer(plugin.id, tool.name) === "block" && "bg-muted/30 text-muted-foreground"),
							children: [/* @__PURE__ */ _jsxDEV("div", {
								className: "min-w-0",
								children: [
									/* @__PURE__ */ _jsxDEV("div", {
										className: "truncate font-medium",
										children: tool.title || tool.name
									}, void 0, false, {
										fileName: _jsxFileName,
										lineNumber: 208,
										columnNumber: 21
									}, this),
									/* @__PURE__ */ _jsxDEV("div", {
										className: "truncate font-mono text-muted-foreground",
										children: tool.name
									}, void 0, false, {
										fileName: _jsxFileName,
										lineNumber: 211,
										columnNumber: 21
									}, this),
									tool.description ? /* @__PURE__ */ _jsxDEV("div", {
										className: "mt-1 line-clamp-1 text-muted-foreground",
										children: tool.description
									}, void 0, false, {
										fileName: _jsxFileName,
										lineNumber: 215,
										columnNumber: 23
									}, this) : null,
									/* @__PURE__ */ _jsxDEV("div", {
										className: "mt-1 flex flex-wrap gap-1 text-muted-foreground",
										children: [tool.annotations.readOnlyHint ? /* @__PURE__ */ _jsxDEV("span", {
											className: "rounded border px-1 py-0.5",
											children: "只读"
										}, void 0, false, {
											fileName: _jsxFileName,
											lineNumber: 221,
											columnNumber: 25
										}, this) : /* @__PURE__ */ _jsxDEV("span", {
											className: "rounded border px-1 py-0.5",
											children: "写入"
										}, void 0, false, {
											fileName: _jsxFileName,
											lineNumber: 223,
											columnNumber: 25
										}, this), tool.annotations.destructiveHint ? /* @__PURE__ */ _jsxDEV("span", {
											className: "rounded border px-1 py-0.5",
											children: "破坏性"
										}, void 0, false, {
											fileName: _jsxFileName,
											lineNumber: 226,
											columnNumber: 25
										}, this) : null]
									}, void 0, true, {
										fileName: _jsxFileName,
										lineNumber: 219,
										columnNumber: 21
									}, this)
								]
							}, void 0, true, {
								fileName: _jsxFileName,
								lineNumber: 207,
								columnNumber: 19
							}, this), /* @__PURE__ */ _jsxDEV(ToolPolicyControl, {
								toolName: tool.name,
								value: manager.toolPolicyForServer(plugin.id, tool.name) ?? policyForVisibleTool(tool),
								disabled: isMutating || !isRunning || !manager.toolPolicyAvailable || manager.isToolPolicyChangeDisabled(plugin.id, tool.name),
								onValueChange: (policy) => void manager.setToolPolicy(plugin.id, tool.name, policy)
							}, void 0, false, {
								fileName: _jsxFileName,
								lineNumber: 230,
								columnNumber: 19
							}, this)]
						}, tool.key, true, {
							fileName: _jsxFileName,
							lineNumber: 199,
							columnNumber: 17
						}, this)), visibleTools.length === 0 ? /* @__PURE__ */ _jsxDEV("li", {
							className: "rounded-lg border border-dashed px-3 py-6 text-center text-sm text-muted-foreground",
							children: isRunning ? "当前没有可配置工具" : "启动连接器后加载工具策略"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 249,
							columnNumber: 17
						}, this) : null]
					}, void 0, true, {
						fileName: _jsxFileName,
						lineNumber: 197,
						columnNumber: 13
					}, this)]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 183,
					columnNumber: 11
				}, this) : null,
				isInstalled ? /* @__PURE__ */ _jsxDEV("section", {
					className: "space-y-2",
					children: [/* @__PURE__ */ _jsxDEV("div", {
						className: "flex flex-wrap items-center justify-between gap-3",
						children: [/* @__PURE__ */ _jsxDEV("h2", {
							className: "text-sm font-medium",
							children: "运行日志"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 262,
							columnNumber: 15
						}, this), /* @__PURE__ */ _jsxDEV("div", {
							className: "flex flex-wrap items-center justify-end gap-2",
							children: [
								/* @__PURE__ */ _jsxDEV(Button, {
									type: "button",
									variant: "outline",
									size: "sm",
									onClick: () => setIsLogPaused((value) => !value),
									children: [isLogPaused ? /* @__PURE__ */ _jsxDEV(PlayIcon, { className: "size-4" }, void 0, false, {
										fileName: _jsxFileName,
										lineNumber: 271,
										columnNumber: 21
									}, this) : /* @__PURE__ */ _jsxDEV(PauseIcon, { className: "size-4" }, void 0, false, {
										fileName: _jsxFileName,
										lineNumber: 273,
										columnNumber: 21
									}, this), isLogPaused ? "自动滚动" : "暂停滚动"]
								}, void 0, true, {
									fileName: _jsxFileName,
									lineNumber: 264,
									columnNumber: 17
								}, this),
								/* @__PURE__ */ _jsxDEV(Button, {
									type: "button",
									variant: "outline",
									size: "sm",
									onClick: () => void manager.refreshLogs(plugin.id),
									disabled: isMutating,
									children: [/* @__PURE__ */ _jsxDEV(RefreshCwIcon, { className: "size-4" }, void 0, false, {
										fileName: _jsxFileName,
										lineNumber: 284,
										columnNumber: 19
									}, this), "刷新日志"]
								}, void 0, true, {
									fileName: _jsxFileName,
									lineNumber: 277,
									columnNumber: 17
								}, this),
								/* @__PURE__ */ _jsxDEV(Button, {
									type: "button",
									variant: "outline",
									size: "sm",
									onClick: () => void manager.clearLogs(plugin.id),
									disabled: isMutating,
									children: [/* @__PURE__ */ _jsxDEV(Trash2Icon, { className: "size-4" }, void 0, false, {
										fileName: _jsxFileName,
										lineNumber: 294,
										columnNumber: 19
									}, this), "清空日志"]
								}, void 0, true, {
									fileName: _jsxFileName,
									lineNumber: 287,
									columnNumber: 17
								}, this)
							]
						}, void 0, true, {
							fileName: _jsxFileName,
							lineNumber: 263,
							columnNumber: 15
						}, this)]
					}, void 0, true, {
						fileName: _jsxFileName,
						lineNumber: 261,
						columnNumber: 13
					}, this), /* @__PURE__ */ _jsxDEV("div", {
						ref: logViewportRef,
						role: "log",
						"aria-label": "MCP 运行日志",
						className: "h-64 overflow-y-auto rounded-lg border border-border bg-zinc-950 px-3 py-2 font-mono text-xs leading-5 text-zinc-100",
						children: logs.length > 0 ? logs.map((entry) => /* @__PURE__ */ _jsxDEV("div", {
							className: "grid grid-cols-[5.5rem_5rem_1fr] gap-2",
							children: [
								/* @__PURE__ */ _jsxDEV("span", {
									className: "text-zinc-500",
									children: formatLogTime(entry.timestamp)
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 308,
									columnNumber: 21
								}, this),
								/* @__PURE__ */ _jsxDEV("span", {
									className: cn("uppercase", entry.stream === "stderr" && "text-amber-300", entry.stream === "stdout" && "text-emerald-300", entry.stream === "lifecycle" && "text-sky-300"),
									children: entry.stream
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 309,
									columnNumber: 21
								}, this),
								/* @__PURE__ */ _jsxDEV("span", {
									className: "min-w-0 whitespace-pre-wrap break-words",
									children: entry.message
								}, void 0, false, {
									fileName: _jsxFileName,
									lineNumber: 319,
									columnNumber: 21
								}, this)
							]
						}, entry.sequence, true, {
							fileName: _jsxFileName,
							lineNumber: 307,
							columnNumber: 19
						}, this)) : /* @__PURE__ */ _jsxDEV("div", {
							className: "py-6 text-center text-zinc-500",
							children: "暂无日志"
						}, void 0, false, {
							fileName: _jsxFileName,
							lineNumber: 325,
							columnNumber: 17
						}, this)
					}, void 0, false, {
						fileName: _jsxFileName,
						lineNumber: 299,
						columnNumber: 13
					}, this)]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 260,
					columnNumber: 11
				}, this) : null
			]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 175,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 73,
		columnNumber: 5
	}, this);
}
_s(PluginDetailsView, "yGNS4y1SJuKlCe77BnLA+RpFrPQ=", false, function() {
	return [useMcpServerManager];
});
_c = PluginDetailsView;
function ToolPolicyControl({ toolName, value, disabled, onValueChange }) {
	_s2();
	const options = [
		{
			value: "always_allow",
			label: "始终允许"
		},
		{
			value: "ask",
			label: "询问"
		},
		{
			value: "block",
			label: "阻止"
		}
	];
	const optionRefs = useRef([]);
	const moveFocus = (index, direction) => {
		const nextIndex = (index + direction + options.length) % options.length;
		optionRefs.current[nextIndex]?.focus();
		onValueChange(options[nextIndex].value);
	};
	return /* @__PURE__ */ _jsxDEV("div", {
		role: "radiogroup",
		"aria-label": `${toolName} 审批策略`,
		className: "flex shrink-0 overflow-hidden rounded-md border border-border/70 bg-background",
		children: options.map((option) => /* @__PURE__ */ _jsxDEV("button", {
			type: "button",
			role: "radio",
			"aria-checked": value === option.value,
			"aria-label": `${toolName}：${option.label}`,
			disabled,
			onClick: () => onValueChange(option.value),
			onKeyDown: (event) => {
				if (event.key === "ArrowRight" || event.key === "ArrowDown") {
					event.preventDefault();
					moveFocus(options.indexOf(option), 1);
				}
				if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
					event.preventDefault();
					moveFocus(options.indexOf(option), -1);
				}
			},
			ref: (element) => {
				optionRefs.current[options.indexOf(option)] = element;
			},
			className: cn("border-r border-border/70 px-2 py-1 text-xs last:border-r-0 hover:bg-muted disabled:pointer-events-none disabled:opacity-50", value === option.value && "bg-primary text-primary-foreground hover:bg-primary"),
			children: option.label
		}, option.value, false, {
			fileName: _jsxFileName,
			lineNumber: 366,
			columnNumber: 9
		}, this))
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 360,
		columnNumber: 5
	}, this);
}
_s2(ToolPolicyControl, "ewcEIWKAFHFXRZJt+H5qIqeiCTQ=");
_c2 = ToolPolicyControl;
function Detail({ label, value, mono = false }) {
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "min-w-0 rounded-lg border border-border/60 px-3 py-2",
		children: [/* @__PURE__ */ _jsxDEV("div", {
			className: "text-xs text-muted-foreground",
			children: label
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 410,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV("div", {
			className: cn("mt-1 truncate", mono && "font-mono text-xs"),
			children: value
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 411,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 409,
		columnNumber: 5
	}, this);
}
_c3 = Detail;
function formatLogTime(timestamp) {
	const date = new Date(timestamp);
	if (Number.isNaN(date.getTime())) {
		return "--:--:--";
	}
	return date.toLocaleTimeString("zh-CN", {
		hour12: false,
		hour: "2-digit",
		minute: "2-digit",
		second: "2-digit"
	});
}
var _c, _c2, _c3;
$RefreshReg$(_c, "PluginDetailsView");
$RefreshReg$(_c2, "ToolPolicyControl");
$RefreshReg$(_c3, "Detail");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/plugins/PluginDetailsView.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/plugins/PluginDetailsView.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/plugins/PluginDetailsView.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/plugins/PluginDetailsView.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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QUFTO0NBQy9CLElBQUksT0FBTyxNQUFNLEtBQUssUUFBUSxDQUFDLEdBQUc7RUFDaEMsT0FBTztDQUNUO0NBQ0EsT0FBTyxLQUFLLG1CQUFtQixTQUFTO0VBQ3RDLFFBQVE7RUFDUixNQUFNO0VBQ04sUUFBUTtFQUNSLFFBQVE7Q0FDVixDQUFDO0FBQ0giLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiUGx1Z2luRGV0YWlsc1ZpZXcudHN4Il0sInZlcnNpb24iOjMsInNvdXJjZXNDb250ZW50IjpbImltcG9ydCB7IHBvbGljeUZvclZpc2libGVUb29sIH0gZnJvbSBcIkAvYXNzaXN0YW50L2FwcHJvdmFsL3Rvb2xQb2xpY3lNaWdyYXRpb25cIjtcbmltcG9ydCB0eXBlIHsgVG9vbFBvbGljeSB9IGZyb20gXCJAL2Fzc2lzdGFudC9hcHByb3ZhbC90eXBlc1wiO1xuaW1wb3J0IHsgQnV0dG9uIH0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9idXR0b25cIjtcbmltcG9ydCB7IGNuIH0gZnJvbSBcIkAvbGliL3V0aWxzXCI7XG5pbXBvcnQgeyBNY3BTdGF0dXNCYWRnZSwgbWNwU3RhdHVzTGFiZWwgfSBmcm9tIFwiQC9tY3AvTWNwU3RhdHVzQmFkZ2VcIjtcbmltcG9ydCB7IHVzZU1jcFNlcnZlck1hbmFnZXIgfSBmcm9tIFwiQC9tY3AvTWNwU2VydmVyTWFuYWdlclByb3ZpZGVyXCI7XG5pbXBvcnQge1xuICBEb3dubG9hZEljb24sXG4gIFBhdXNlSWNvbixcbiAgUGxheUljb24sXG4gIFBvd2VySWNvbixcbiAgUmVmcmVzaEN3SWNvbixcbiAgU3F1YXJlSWNvbixcbiAgVHJhc2gySWNvbixcbn0gZnJvbSBcImx1Y2lkZS1yZWFjdFwiO1xuaW1wb3J0IHsgdXNlRWZmZWN0LCB1c2VSZWYsIHVzZVN0YXRlIH0gZnJvbSBcInJlYWN0XCI7XG5cbnR5cGUgUGx1Z2luRGV0YWlsc1ZpZXdQcm9wcyA9IHtcbiAgcGx1Z2luSWQ/OiBzdHJpbmc7XG59O1xuXG5leHBvcnQgZnVuY3Rpb24gUGx1Z2luRGV0YWlsc1ZpZXcoeyBwbHVnaW5JZCB9OiBQbHVnaW5EZXRhaWxzVmlld1Byb3BzKSB7XG4gIGNvbnN0IG1hbmFnZXIgPSB1c2VNY3BTZXJ2ZXJNYW5hZ2VyKCk7XG4gIGNvbnN0IHBsdWdpbiA9XG4gICAgbWFuYWdlci5jYXRhbG9nLmZpbmQoKGNhbmRpZGF0ZSkgPT4gY2FuZGlkYXRlLmlkID09PSBwbHVnaW5JZCkgPz9cbiAgICBtYW5hZ2VyLmNhdGFsb2dbMF07XG5cbiAgaWYgKCFwbHVnaW4pIHtcbiAgICByZXR1cm4gKFxuICAgICAgPG1haW5cbiAgICAgICAgYXJpYS1sYWJlbD1cIui/nuaOpeWZqOivpuaDhVwiXG4gICAgICAgIGNsYXNzTmFtZT1cImZsZXggaC1mdWxsIGl0ZW1zLWNlbnRlciBqdXN0aWZ5LWNlbnRlciB0ZXh0LXNtIHRleHQtbXV0ZWQtZm9yZWdyb3VuZFwiXG4gICAgICA+XG4gICAgICAgIOaaguaXoOWPr+Wuieijhei/nuaOpeWZqFxuICAgICAgPC9tYWluPlxuICAgICk7XG4gIH1cblxuICBjb25zdCBzZXJ2ZXIgPSBtYW5hZ2VyLnNlcnZlckJ5SWQocGx1Z2luLmlkKTtcbiAgY29uc3Qgc3RhdHVzID0gbWFuYWdlci5zdGF0dXNGb3JQbHVnaW4ocGx1Z2luKTtcbiAgY29uc3QgaXNJbnN0YWxsZWQgPSBwbHVnaW4uaW5zdGFsbFN0YXRlID09PSBcImluc3RhbGxlZFwiIHx8IHN0YXR1cyAhPT0gXCJub3RfaW5zdGFsbGVkXCI7XG4gIGNvbnN0IGlzUnVubmluZyA9IHN0YXR1cyA9PT0gXCJydW5uaW5nXCI7XG4gIGNvbnN0IGlzTXV0YXRpbmcgPSBtYW5hZ2VyLm11dGF0aW5nU2VydmVySWQgPT09IHBsdWdpbi5pZCB8fCBtYW5hZ2VyLmlzTXV0YXRpbmc7XG4gIGNvbnN0IHZpc2libGVUb29scyA9IG1hbmFnZXIudmlzaWJsZVRvb2xzRm9yU2VydmVyKHBsdWdpbi5pZCk7XG4gIGNvbnN0IGxvZ3MgPSBtYW5hZ2VyLmxvZ3NGb3JTZXJ2ZXIocGx1Z2luLmlkKTtcbiAgY29uc3QgcmVmcmVzaExvZ3MgPSBtYW5hZ2VyLnJlZnJlc2hMb2dzO1xuICBjb25zdCByZWZyZXNoVG9vbHMgPSBtYW5hZ2VyLnJlZnJlc2hUb29scztcbiAgY29uc3QgW2lzTG9nUGF1c2VkLCBzZXRJc0xvZ1BhdXNlZF0gPSB1c2VTdGF0ZShmYWxzZSk7XG4gIGNvbnN0IGxvZ1ZpZXdwb3J0UmVmID0gdXNlUmVmPEhUTUxEaXZFbGVtZW50IHwgbnVsbD4obnVsbCk7XG5cbiAgdXNlRWZmZWN0KCgpID0+IHtcbiAgICBpZiAoaXNJbnN0YWxsZWQpIHtcbiAgICAgIHZvaWQgcmVmcmVzaExvZ3MocGx1Z2luLmlkKTtcbiAgICB9XG4gIH0sIFtpc0luc3RhbGxlZCwgcGx1Z2luLmlkLCByZWZyZXNoTG9nc10pO1xuXG4gIHVzZUVmZmVjdCgoKSA9PiB7XG4gICAgaWYgKGlzUnVubmluZykge1xuICAgICAgdm9pZCByZWZyZXNoVG9vbHMocGx1Z2luLmlkKTtcbiAgICB9XG4gIH0sIFtpc1J1bm5pbmcsIHBsdWdpbi5pZCwgcmVmcmVzaFRvb2xzXSk7XG5cbiAgdXNlRWZmZWN0KCgpID0+IHtcbiAgICBpZiAoIWlzTG9nUGF1c2VkKSB7XG4gICAgICBjb25zdCB2aWV3cG9ydCA9IGxvZ1ZpZXdwb3J0UmVmLmN1cnJlbnQ7XG4gICAgICBpZiAodmlld3BvcnQpIHtcbiAgICAgICAgdmlld3BvcnQuc2Nyb2xsVG9wID0gdmlld3BvcnQuc2Nyb2xsSGVpZ2h0O1xuICAgICAgfVxuICAgIH1cbiAgfSwgW2lzTG9nUGF1c2VkLCBsb2dzXSk7XG5cbiAgcmV0dXJuIChcbiAgICA8bWFpblxuICAgICAgYXJpYS1sYWJlbD1cIui/nuaOpeWZqOivpuaDhVwiXG4gICAgICBjbGFzc05hbWU9XCJwbHVnaW4tZGV0YWlscyBmbGV4IGgtZnVsbCBtaW4taC0wIGZsZXgtY29sIGJnLWJhY2tncm91bmRcIlxuICAgID5cbiAgICAgIDxkaXYgY2xhc3NOYW1lPVwiYm9yZGVyLWIgcHgtNiBweS01XCI+XG4gICAgICAgIDxkaXYgY2xhc3NOYW1lPVwiZmxleCBmbGV4LXdyYXAgaXRlbXMtc3RhcnQganVzdGlmeS1iZXR3ZWVuIGdhcC00XCI+XG4gICAgICAgICAgPGRpdiBjbGFzc05hbWU9XCJtaW4tdy0wXCI+XG4gICAgICAgICAgICA8aDEgY2xhc3NOYW1lPVwidHJ1bmNhdGUgdGV4dC0yeGwgZm9udC1zZW1pYm9sZCB0cmFja2luZy10aWdodFwiPlxuICAgICAgICAgICAgICB7cGx1Z2luLm5hbWV9XG4gICAgICAgICAgICA8L2gxPlxuICAgICAgICAgICAgPHAgY2xhc3NOYW1lPVwibXQtMiBtYXgtdy0yeGwgdGV4dC1zbSB0ZXh0LW11dGVkLWZvcmVncm91bmRcIj5cbiAgICAgICAgICAgICAge3BsdWdpbi5kZXNjcmlwdGlvbn1cbiAgICAgICAgICAgIDwvcD5cbiAgICAgICAgICAgIDxkaXYgY2xhc3NOYW1lPVwibXQtMyBmbGV4IGZsZXgtd3JhcCBpdGVtcy1jZW50ZXIgZ2FwLTIgdGV4dC14cyB0ZXh0LW11dGVkLWZvcmVncm91bmRcIj5cbiAgICAgICAgICAgICAgPHNwYW4+VmVyc2lvbiB7cGx1Z2luLnZlcnNpb259PC9zcGFuPlxuICAgICAgICAgICAgICA8c3Bhbj5NQ1AgU2VydmVyIElEOiB7cGx1Z2luLmlkfTwvc3Bhbj5cbiAgICAgICAgICAgIDwvZGl2PlxuICAgICAgICAgIDwvZGl2PlxuICAgICAgICAgIDxNY3BTdGF0dXNCYWRnZSBzdGF0dXM9e3N0YXR1c30gLz5cbiAgICAgICAgPC9kaXY+XG5cbiAgICAgICAgPGRpdiBjbGFzc05hbWU9XCJtdC01IGZsZXggZmxleC13cmFwIGl0ZW1zLWNlbnRlciBnYXAtMlwiPlxuICAgICAgICAgIHshaXNJbnN0YWxsZWQgPyAoXG4gICAgICAgICAgICA8QnV0dG9uXG4gICAgICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgICAgICBvbkNsaWNrPXsoKSA9PiB2b2lkIG1hbmFnZXIuaW5zdGFsbFNlcnZlcihwbHVnaW4uaWQpfVxuICAgICAgICAgICAgICBkaXNhYmxlZD17aXNNdXRhdGluZ31cbiAgICAgICAgICAgICAgYXJpYS1sYWJlbD17XCLlronoo4UgXCIgKyBwbHVnaW4ubmFtZX1cbiAgICAgICAgICAgID5cbiAgICAgICAgICAgICAgPERvd25sb2FkSWNvbiBjbGFzc05hbWU9XCJzaXplLTRcIiAvPlxuICAgICAgICAgICAgICB7bWFuYWdlci5tdXRhdGluZ1NlcnZlcklkID09PSBwbHVnaW4uaWQgPyBcIuWuieijheS4rVwiIDogXCLlronoo4VcIn1cbiAgICAgICAgICAgIDwvQnV0dG9uPlxuICAgICAgICAgICkgOiBpc1J1bm5pbmcgPyAoXG4gICAgICAgICAgICA8QnV0dG9uXG4gICAgICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgICAgICB2YXJpYW50PVwib3V0bGluZVwiXG4gICAgICAgICAgICAgIG9uQ2xpY2s9eygpID0+IHZvaWQgbWFuYWdlci5zdG9wU2VydmVyKHBsdWdpbi5pZCl9XG4gICAgICAgICAgICAgIGRpc2FibGVkPXtpc011dGF0aW5nfVxuICAgICAgICAgICAgPlxuICAgICAgICAgICAgICA8U3F1YXJlSWNvbiBjbGFzc05hbWU9XCJzaXplLTRcIiAvPlxuICAgICAgICAgICAgICDlgZzmraJcbiAgICAgICAgICAgIDwvQnV0dG9uPlxuICAgICAgICAgICkgOiAoXG4gICAgICAgICAgICA8QnV0dG9uXG4gICAgICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgICAgICBvbkNsaWNrPXsoKSA9PiB2b2lkIG1hbmFnZXIuc3RhcnRTZXJ2ZXIocGx1Z2luLmlkKX1cbiAgICAgICAgICAgICAgZGlzYWJsZWQ9e2lzTXV0YXRpbmd9XG4gICAgICAgICAgICA+XG4gICAgICAgICAgICAgIDxQb3dlckljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgLz5cbiAgICAgICAgICAgICAge3N0YXR1cyA9PT0gXCJlcnJvclwiID8gXCLph43or5XlkK/liqhcIiA6IFwi5ZCv5YqoXCJ9XG4gICAgICAgICAgICA8L0J1dHRvbj5cbiAgICAgICAgICApfVxuICAgICAgICAgIHtpc0luc3RhbGxlZCA/IChcbiAgICAgICAgICAgIDxCdXR0b25cbiAgICAgICAgICAgICAgdHlwZT1cImJ1dHRvblwiXG4gICAgICAgICAgICAgIHZhcmlhbnQ9XCJvdXRsaW5lXCJcbiAgICAgICAgICAgICAgb25DbGljaz17KCkgPT4gdm9pZCBtYW5hZ2VyLnJlZnJlc2hIZWFsdGgocGx1Z2luLmlkKX1cbiAgICAgICAgICAgICAgZGlzYWJsZWQ9e2lzTXV0YXRpbmd9XG4gICAgICAgICAgICA+XG4gICAgICAgICAgICAgIDxSZWZyZXNoQ3dJY29uIGNsYXNzTmFtZT1cInNpemUtNFwiIC8+XG4gICAgICAgICAgICAgIOmHjeaWsOajgOafpVxuICAgICAgICAgICAgPC9CdXR0b24+XG4gICAgICAgICAgKSA6IG51bGx9XG4gICAgICAgICAge2lzSW5zdGFsbGVkID8gKFxuICAgICAgICAgICAgPEJ1dHRvblxuICAgICAgICAgICAgICB0eXBlPVwiYnV0dG9uXCJcbiAgICAgICAgICAgICAgdmFyaWFudD1cImRlc3RydWN0aXZlXCJcbiAgICAgICAgICAgICAgb25DbGljaz17KCkgPT4ge1xuICAgICAgICAgICAgICAgIGlmIChcbiAgICAgICAgICAgICAgICAgIHdpbmRvdy5jb25maXJtKFxuICAgICAgICAgICAgICAgICAgICBg56Gu5a6a5Y246L29ICR7cGx1Z2luLm5hbWV9IOWQl++8n+i/meS8muWBnOatoui/nuaOpeWZqOW5tua4heeQhuWFtuWuoeaJueetlueVpeOAgmAsXG4gICAgICAgICAgICAgICAgICApXG4gICAgICAgICAgICAgICAgKSB7XG4gICAgICAgICAgICAgICAgICB2b2lkIG1hbmFnZXIudW5pbnN0YWxsU2VydmVyKHBsdWdpbi5pZCk7XG4gICAgICAgICAgICAgICAgfVxuICAgICAgICAgICAgICB9fVxuICAgICAgICAgICAgICBkaXNhYmxlZD17aXNNdXRhdGluZ31cbiAgICAgICAgICAgID5cbiAgICAgICAgICAgICAgPFRyYXNoMkljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgLz5cbiAgICAgICAgICAgICAg5Y246L29XG4gICAgICAgICAgICA8L0J1dHRvbj5cbiAgICAgICAgICApIDogbnVsbH1cbiAgICAgICAgPC9kaXY+XG5cbiAgICAgICAge21hbmFnZXIuZXJyb3IgfHwgc2VydmVyPy5lcnJvciA/IChcbiAgICAgICAgICA8ZGl2IGNsYXNzTmFtZT1cIm10LTQgZmxleCBmbGV4LXdyYXAgaXRlbXMtY2VudGVyIGp1c3RpZnktYmV0d2VlbiBnYXAtMiByb3VuZGVkLWxnIGJnLWRlc3RydWN0aXZlLzEwIHB4LTMgcHktMiB0ZXh0LXNtIHRleHQtZGVzdHJ1Y3RpdmVcIj5cbiAgICAgICAgICAgIDxwPnttYW5hZ2VyLmVycm9yIHx8IHNlcnZlcj8uZXJyb3J9PC9wPlxuICAgICAgICAgICAge21hbmFnZXIuaGFzUG9saWN5Q2xlYW51cERlYnQgPyAoXG4gICAgICAgICAgICAgIDxCdXR0b25cbiAgICAgICAgICAgICAgICB0eXBlPVwiYnV0dG9uXCJcbiAgICAgICAgICAgICAgICB2YXJpYW50PVwib3V0bGluZVwiXG4gICAgICAgICAgICAgICAgc2l6ZT1cInNtXCJcbiAgICAgICAgICAgICAgICBvbkNsaWNrPXsoKSA9PiB2b2lkIG1hbmFnZXIucmV0cnlQb2xpY3lDbGVhbnVwKCl9XG4gICAgICAgICAgICAgICAgZGlzYWJsZWQ9e2lzTXV0YXRpbmd9XG4gICAgICAgICAgICAgID5cbiAgICAgICAgICAgICAgICDph43or5XmuIXnkIblrqHmibnnrZbnlaVcbiAgICAgICAgICAgICAgPC9CdXR0b24+XG4gICAgICAgICAgICApIDogbnVsbH1cbiAgICAgICAgICA8L2Rpdj5cbiAgICAgICAgKSA6IG51bGx9XG4gICAgICA8L2Rpdj5cblxuICAgICAgPGRpdiBjbGFzc05hbWU9XCJtaW4taC0wIGZsZXgtMSBzcGFjZS15LTYgb3ZlcmZsb3cteS1hdXRvIHB4LTYgcHktNVwiPlxuICAgICAgICA8c2VjdGlvbiBjbGFzc05hbWU9XCJncmlkIGdhcC0zIHRleHQtc20gc206Z3JpZC1jb2xzLTIgeGw6Z3JpZC1jb2xzLTNcIj5cbiAgICAgICAgICA8RGV0YWlsIGxhYmVsPVwi5a6J6KOF54q25oCBXCIgdmFsdWU9e2lzSW5zdGFsbGVkID8gXCLlt7Llronoo4VcIiA6IFwi5pyq5a6J6KOFXCJ9IC8+XG4gICAgICAgICAgPERldGFpbCBsYWJlbD1cIui/kOihjOeKtuaAgVwiIHZhbHVlPXttY3BTdGF0dXNMYWJlbChzdGF0dXMpfSAvPlxuICAgICAgICAgIDxEZXRhaWwgbGFiZWw9XCJFbmRwb2ludFwiIHZhbHVlPXtzZXJ2ZXI/LnVybCA/PyBcIuacqui/nuaOpVwifSBtb25vIC8+XG4gICAgICAgIDwvc2VjdGlvbj5cblxuICAgICAgICB7aXNJbnN0YWxsZWQgPyAoXG4gICAgICAgICAgPHNlY3Rpb24gY2xhc3NOYW1lPVwic3BhY2UteS0yXCI+XG4gICAgICAgICAgICA8ZGl2IGNsYXNzTmFtZT1cImZsZXggaXRlbXMtY2VudGVyIGp1c3RpZnktYmV0d2VlbiBnYXAtM1wiPlxuICAgICAgICAgICAgICA8aDIgY2xhc3NOYW1lPVwidGV4dC1zbSBmb250LW1lZGl1bVwiPk1DUCDlt6Xlhbc8L2gyPlxuICAgICAgICAgICAgICA8QnV0dG9uXG4gICAgICAgICAgICAgICAgdHlwZT1cImJ1dHRvblwiXG4gICAgICAgICAgICAgICAgdmFyaWFudD1cIm91dGxpbmVcIlxuICAgICAgICAgICAgICAgIHNpemU9XCJzbVwiXG4gICAgICAgICAgICAgICAgb25DbGljaz17KCkgPT4gdm9pZCBtYW5hZ2VyLnJlZnJlc2hUb29scyhwbHVnaW4uaWQpfVxuICAgICAgICAgICAgICAgIGRpc2FibGVkPXtpc011dGF0aW5nIHx8ICFpc1J1bm5pbmd9XG4gICAgICAgICAgICAgID5cbiAgICAgICAgICAgICAgICA8UmVmcmVzaEN3SWNvbiBjbGFzc05hbWU9XCJzaXplLTRcIiAvPlxuICAgICAgICAgICAgICAgIOWIt+aWsOW3peWFt1xuICAgICAgICAgICAgICA8L0J1dHRvbj5cbiAgICAgICAgICAgIDwvZGl2PlxuICAgICAgICAgICAgPHVsIGNsYXNzTmFtZT1cInNwYWNlLXktMS41XCIgYXJpYS1sYWJlbD1cIk1DUCDlt6XlhbdcIj5cbiAgICAgICAgICAgICAge3Zpc2libGVUb29scy5tYXAoKHRvb2wpID0+IChcbiAgICAgICAgICAgICAgICA8bGlcbiAgICAgICAgICAgICAgICAgIGtleT17dG9vbC5rZXl9XG4gICAgICAgICAgICAgICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICAgICAgICAgICAgICBcImZsZXggaXRlbXMtY2VudGVyIGp1c3RpZnktYmV0d2VlbiBnYXAtMyByb3VuZGVkLWxnIGJvcmRlciBib3JkZXItYm9yZGVyLzYwIHB4LTMgcHktMiB0ZXh0LXhzXCIsXG4gICAgICAgICAgICAgICAgICAgIG1hbmFnZXIudG9vbFBvbGljeUZvclNlcnZlcihwbHVnaW4uaWQsIHRvb2wubmFtZSkgPT09IFwiYmxvY2tcIiAmJlxuICAgICAgICAgICAgICAgICAgICAgIFwiYmctbXV0ZWQvMzAgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCIsXG4gICAgICAgICAgICAgICAgICApfVxuICAgICAgICAgICAgICAgID5cbiAgICAgICAgICAgICAgICAgIDxkaXYgY2xhc3NOYW1lPVwibWluLXctMFwiPlxuICAgICAgICAgICAgICAgICAgICA8ZGl2IGNsYXNzTmFtZT1cInRydW5jYXRlIGZvbnQtbWVkaXVtXCI+XG4gICAgICAgICAgICAgICAgICAgICAge3Rvb2wudGl0bGUgfHwgdG9vbC5uYW1lfVxuICAgICAgICAgICAgICAgICAgICA8L2Rpdj5cbiAgICAgICAgICAgICAgICAgICAgPGRpdiBjbGFzc05hbWU9XCJ0cnVuY2F0ZSBmb250LW1vbm8gdGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCI+XG4gICAgICAgICAgICAgICAgICAgICAge3Rvb2wubmFtZX1cbiAgICAgICAgICAgICAgICAgICAgPC9kaXY+XG4gICAgICAgICAgICAgICAgICAgIHt0b29sLmRlc2NyaXB0aW9uID8gKFxuICAgICAgICAgICAgICAgICAgICAgIDxkaXYgY2xhc3NOYW1lPVwibXQtMSBsaW5lLWNsYW1wLTEgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCI+XG4gICAgICAgICAgICAgICAgICAgICAgICB7dG9vbC5kZXNjcmlwdGlvbn1cbiAgICAgICAgICAgICAgICAgICAgICA8L2Rpdj5cbiAgICAgICAgICAgICAgICAgICAgKSA6IG51bGx9XG4gICAgICAgICAgICAgICAgICAgIDxkaXYgY2xhc3NOYW1lPVwibXQtMSBmbGV4IGZsZXgtd3JhcCBnYXAtMSB0ZXh0LW11dGVkLWZvcmVncm91bmRcIj5cbiAgICAgICAgICAgICAgICAgICAgICB7dG9vbC5hbm5vdGF0aW9ucy5yZWFkT25seUhpbnQgPyAoXG4gICAgICAgICAgICAgICAgICAgICAgICA8c3BhbiBjbGFzc05hbWU9XCJyb3VuZGVkIGJvcmRlciBweC0xIHB5LTAuNVwiPuWPquivuzwvc3Bhbj5cbiAgICAgICAgICAgICAgICAgICAgICApIDogKFxuICAgICAgICAgICAgICAgICAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwicm91bmRlZCBib3JkZXIgcHgtMSBweS0wLjVcIj7lhpnlhaU8L3NwYW4+XG4gICAgICAgICAgICAgICAgICAgICAgKX1cbiAgICAgICAgICAgICAgICAgICAgICB7dG9vbC5hbm5vdGF0aW9ucy5kZXN0cnVjdGl2ZUhpbnQgPyAoXG4gICAgICAgICAgICAgICAgICAgICAgICA8c3BhbiBjbGFzc05hbWU9XCJyb3VuZGVkIGJvcmRlciBweC0xIHB5LTAuNVwiPuegtOWdj+aApzwvc3Bhbj5cbiAgICAgICAgICAgICAgICAgICAgICApIDogbnVsbH1cbiAgICAgICAgICAgICAgICAgICAgPC9kaXY+XG4gICAgICAgICAgICAgICAgICA8L2Rpdj5cbiAgICAgICAgICAgICAgICAgIDxUb29sUG9saWN5Q29udHJvbFxuICAgICAgICAgICAgICAgICAgICB0b29sTmFtZT17dG9vbC5uYW1lfVxuICAgICAgICAgICAgICAgICAgICB2YWx1ZT17XG4gICAgICAgICAgICAgICAgICAgICAgbWFuYWdlci50b29sUG9saWN5Rm9yU2VydmVyKHBsdWdpbi5pZCwgdG9vbC5uYW1lKSA/P1xuICAgICAgICAgICAgICAgICAgICAgIHBvbGljeUZvclZpc2libGVUb29sKHRvb2wpXG4gICAgICAgICAgICAgICAgICAgIH1cbiAgICAgICAgICAgICAgICAgICAgZGlzYWJsZWQ9e1xuICAgICAgICAgICAgICAgICAgICAgIGlzTXV0YXRpbmcgfHxcbiAgICAgICAgICAgICAgICAgICAgICAhaXNSdW5uaW5nIHx8XG4gICAgICAgICAgICAgICAgICAgICAgIW1hbmFnZXIudG9vbFBvbGljeUF2YWlsYWJsZSB8fFxuICAgICAgICAgICAgICAgICAgICAgIG1hbmFnZXIuaXNUb29sUG9saWN5Q2hhbmdlRGlzYWJsZWQocGx1Z2luLmlkLCB0b29sLm5hbWUpXG4gICAgICAgICAgICAgICAgICAgIH1cbiAgICAgICAgICAgICAgICAgICAgb25WYWx1ZUNoYW5nZT17KHBvbGljeSkgPT5cbiAgICAgICAgICAgICAgICAgICAgICB2b2lkIG1hbmFnZXIuc2V0VG9vbFBvbGljeShwbHVnaW4uaWQsIHRvb2wubmFtZSwgcG9saWN5KVxuICAgICAgICAgICAgICAgICAgICB9XG4gICAgICAgICAgICAgICAgICAvPlxuICAgICAgICAgICAgICAgIDwvbGk+XG4gICAgICAgICAgICAgICkpfVxuICAgICAgICAgICAgICB7dmlzaWJsZVRvb2xzLmxlbmd0aCA9PT0gMCA/IChcbiAgICAgICAgICAgICAgICA8bGkgY2xhc3NOYW1lPVwicm91bmRlZC1sZyBib3JkZXIgYm9yZGVyLWRhc2hlZCBweC0zIHB5LTYgdGV4dC1jZW50ZXIgdGV4dC1zbSB0ZXh0LW11dGVkLWZvcmVncm91bmRcIj5cbiAgICAgICAgICAgICAgICAgIHtpc1J1bm5pbmdcbiAgICAgICAgICAgICAgICAgICAgPyBcIuW9k+WJjeayoeacieWPr+mFjee9ruW3peWFt1wiXG4gICAgICAgICAgICAgICAgICAgIDogXCLlkK/liqjov57mjqXlmajlkI7liqDovb3lt6XlhbfnrZbnlaVcIn1cbiAgICAgICAgICAgICAgICA8L2xpPlxuICAgICAgICAgICAgICApIDogbnVsbH1cbiAgICAgICAgICAgIDwvdWw+XG4gICAgICAgICAgPC9zZWN0aW9uPlxuICAgICAgICApIDogbnVsbH1cblxuICAgICAgICB7aXNJbnN0YWxsZWQgPyAoXG4gICAgICAgICAgPHNlY3Rpb24gY2xhc3NOYW1lPVwic3BhY2UteS0yXCI+XG4gICAgICAgICAgICA8ZGl2IGNsYXNzTmFtZT1cImZsZXggZmxleC13cmFwIGl0ZW1zLWNlbnRlciBqdXN0aWZ5LWJldHdlZW4gZ2FwLTNcIj5cbiAgICAgICAgICAgICAgPGgyIGNsYXNzTmFtZT1cInRleHQtc20gZm9udC1tZWRpdW1cIj7ov5DooYzml6Xlv5c8L2gyPlxuICAgICAgICAgICAgICA8ZGl2IGNsYXNzTmFtZT1cImZsZXggZmxleC13cmFwIGl0ZW1zLWNlbnRlciBqdXN0aWZ5LWVuZCBnYXAtMlwiPlxuICAgICAgICAgICAgICAgIDxCdXR0b25cbiAgICAgICAgICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgICAgICAgICAgdmFyaWFudD1cIm91dGxpbmVcIlxuICAgICAgICAgICAgICAgICAgc2l6ZT1cInNtXCJcbiAgICAgICAgICAgICAgICAgIG9uQ2xpY2s9eygpID0+IHNldElzTG9nUGF1c2VkKCh2YWx1ZSkgPT4gIXZhbHVlKX1cbiAgICAgICAgICAgICAgICA+XG4gICAgICAgICAgICAgICAgICB7aXNMb2dQYXVzZWQgPyAoXG4gICAgICAgICAgICAgICAgICAgIDxQbGF5SWNvbiBjbGFzc05hbWU9XCJzaXplLTRcIiAvPlxuICAgICAgICAgICAgICAgICAgKSA6IChcbiAgICAgICAgICAgICAgICAgICAgPFBhdXNlSWNvbiBjbGFzc05hbWU9XCJzaXplLTRcIiAvPlxuICAgICAgICAgICAgICAgICAgKX1cbiAgICAgICAgICAgICAgICAgIHtpc0xvZ1BhdXNlZCA/IFwi6Ieq5Yqo5rua5YqoXCIgOiBcIuaaguWBnOa7muWKqFwifVxuICAgICAgICAgICAgICAgIDwvQnV0dG9uPlxuICAgICAgICAgICAgICAgIDxCdXR0b25cbiAgICAgICAgICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgICAgICAgICAgdmFyaWFudD1cIm91dGxpbmVcIlxuICAgICAgICAgICAgICAgICAgc2l6ZT1cInNtXCJcbiAgICAgICAgICAgICAgICAgIG9uQ2xpY2s9eygpID0+IHZvaWQgbWFuYWdlci5yZWZyZXNoTG9ncyhwbHVnaW4uaWQpfVxuICAgICAgICAgICAgICAgICAgZGlzYWJsZWQ9e2lzTXV0YXRpbmd9XG4gICAgICAgICAgICAgICAgPlxuICAgICAgICAgICAgICAgICAgPFJlZnJlc2hDd0ljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgLz5cbiAgICAgICAgICAgICAgICAgIOWIt+aWsOaXpeW/l1xuICAgICAgICAgICAgICAgIDwvQnV0dG9uPlxuICAgICAgICAgICAgICAgIDxCdXR0b25cbiAgICAgICAgICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgICAgICAgICAgdmFyaWFudD1cIm91dGxpbmVcIlxuICAgICAgICAgICAgICAgICAgc2l6ZT1cInNtXCJcbiAgICAgICAgICAgICAgICAgIG9uQ2xpY2s9eygpID0+IHZvaWQgbWFuYWdlci5jbGVhckxvZ3MocGx1Z2luLmlkKX1cbiAgICAgICAgICAgICAgICAgIGRpc2FibGVkPXtpc011dGF0aW5nfVxuICAgICAgICAgICAgICAgID5cbiAgICAgICAgICAgICAgICAgIDxUcmFzaDJJY29uIGNsYXNzTmFtZT1cInNpemUtNFwiIC8+XG4gICAgICAgICAgICAgICAgICDmuIXnqbrml6Xlv5dcbiAgICAgICAgICAgICAgICA8L0J1dHRvbj5cbiAgICAgICAgICAgICAgPC9kaXY+XG4gICAgICAgICAgICA8L2Rpdj5cbiAgICAgICAgICAgIDxkaXZcbiAgICAgICAgICAgICAgcmVmPXtsb2dWaWV3cG9ydFJlZn1cbiAgICAgICAgICAgICAgcm9sZT1cImxvZ1wiXG4gICAgICAgICAgICAgIGFyaWEtbGFiZWw9XCJNQ1Ag6L+Q6KGM5pel5b+XXCJcbiAgICAgICAgICAgICAgY2xhc3NOYW1lPVwiaC02NCBvdmVyZmxvdy15LWF1dG8gcm91bmRlZC1sZyBib3JkZXIgYm9yZGVyLWJvcmRlciBiZy16aW5jLTk1MCBweC0zIHB5LTIgZm9udC1tb25vIHRleHQteHMgbGVhZGluZy01IHRleHQtemluYy0xMDBcIlxuICAgICAgICAgICAgPlxuICAgICAgICAgICAgICB7bG9ncy5sZW5ndGggPiAwID8gKFxuICAgICAgICAgICAgICAgIGxvZ3MubWFwKChlbnRyeSkgPT4gKFxuICAgICAgICAgICAgICAgICAgPGRpdiBrZXk9e2VudHJ5LnNlcXVlbmNlfSBjbGFzc05hbWU9XCJncmlkIGdyaWQtY29scy1bNS41cmVtXzVyZW1fMWZyXSBnYXAtMlwiPlxuICAgICAgICAgICAgICAgICAgICA8c3BhbiBjbGFzc05hbWU9XCJ0ZXh0LXppbmMtNTAwXCI+e2Zvcm1hdExvZ1RpbWUoZW50cnkudGltZXN0YW1wKX08L3NwYW4+XG4gICAgICAgICAgICAgICAgICAgIDxzcGFuXG4gICAgICAgICAgICAgICAgICAgICAgY2xhc3NOYW1lPXtjbihcbiAgICAgICAgICAgICAgICAgICAgICAgIFwidXBwZXJjYXNlXCIsXG4gICAgICAgICAgICAgICAgICAgICAgICBlbnRyeS5zdHJlYW0gPT09IFwic3RkZXJyXCIgJiYgXCJ0ZXh0LWFtYmVyLTMwMFwiLFxuICAgICAgICAgICAgICAgICAgICAgICAgZW50cnkuc3RyZWFtID09PSBcInN0ZG91dFwiICYmIFwidGV4dC1lbWVyYWxkLTMwMFwiLFxuICAgICAgICAgICAgICAgICAgICAgICAgZW50cnkuc3RyZWFtID09PSBcImxpZmVjeWNsZVwiICYmIFwidGV4dC1za3ktMzAwXCIsXG4gICAgICAgICAgICAgICAgICAgICAgKX1cbiAgICAgICAgICAgICAgICAgICAgPlxuICAgICAgICAgICAgICAgICAgICAgIHtlbnRyeS5zdHJlYW19XG4gICAgICAgICAgICAgICAgICAgIDwvc3Bhbj5cbiAgICAgICAgICAgICAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwibWluLXctMCB3aGl0ZXNwYWNlLXByZS13cmFwIGJyZWFrLXdvcmRzXCI+XG4gICAgICAgICAgICAgICAgICAgICAge2VudHJ5Lm1lc3NhZ2V9XG4gICAgICAgICAgICAgICAgICAgIDwvc3Bhbj5cbiAgICAgICAgICAgICAgICAgIDwvZGl2PlxuICAgICAgICAgICAgICAgICkpXG4gICAgICAgICAgICAgICkgOiAoXG4gICAgICAgICAgICAgICAgPGRpdiBjbGFzc05hbWU9XCJweS02IHRleHQtY2VudGVyIHRleHQtemluYy01MDBcIj7mmoLml6Dml6Xlv5c8L2Rpdj5cbiAgICAgICAgICAgICAgKX1cbiAgICAgICAgICAgIDwvZGl2PlxuICAgICAgICAgIDwvc2VjdGlvbj5cbiAgICAgICAgKSA6IG51bGx9XG4gICAgICA8L2Rpdj5cbiAgICA8L21haW4+XG4gICk7XG59XG5cbmZ1bmN0aW9uIFRvb2xQb2xpY3lDb250cm9sKHtcbiAgdG9vbE5hbWUsXG4gIHZhbHVlLFxuICBkaXNhYmxlZCxcbiAgb25WYWx1ZUNoYW5nZSxcbn06IHtcbiAgdG9vbE5hbWU6IHN0cmluZztcbiAgdmFsdWU6IFRvb2xQb2xpY3k7XG4gIGRpc2FibGVkOiBib29sZWFuO1xuICBvblZhbHVlQ2hhbmdlOiAocG9saWN5OiBUb29sUG9saWN5KSA9PiB2b2lkO1xufSkge1xuICBjb25zdCBvcHRpb25zOiByZWFkb25seSB7IHZhbHVlOiBUb29sUG9saWN5OyBsYWJlbDogc3RyaW5nIH1bXSA9IFtcbiAgICB7IHZhbHVlOiBcImFsd2F5c19hbGxvd1wiLCBsYWJlbDogXCLlp4vnu4jlhYHorrhcIiB9LFxuICAgIHsgdmFsdWU6IFwiYXNrXCIsIGxhYmVsOiBcIuivoumXrlwiIH0sXG4gICAgeyB2YWx1ZTogXCJibG9ja1wiLCBsYWJlbDogXCLpmLvmraJcIiB9LFxuICBdO1xuICBjb25zdCBvcHRpb25SZWZzID0gdXNlUmVmPEFycmF5PEhUTUxCdXR0b25FbGVtZW50IHwgbnVsbD4+KFtdKTtcblxuICBjb25zdCBtb3ZlRm9jdXMgPSAoaW5kZXg6IG51bWJlciwgZGlyZWN0aW9uOiAxIHwgLTEpID0+IHtcbiAgICBjb25zdCBuZXh0SW5kZXggPSAoaW5kZXggKyBkaXJlY3Rpb24gKyBvcHRpb25zLmxlbmd0aCkgJSBvcHRpb25zLmxlbmd0aDtcbiAgICBvcHRpb25SZWZzLmN1cnJlbnRbbmV4dEluZGV4XT8uZm9jdXMoKTtcbiAgICBvblZhbHVlQ2hhbmdlKG9wdGlvbnNbbmV4dEluZGV4XS52YWx1ZSk7XG4gIH07XG5cbiAgcmV0dXJuIChcbiAgICA8ZGl2XG4gICAgICByb2xlPVwicmFkaW9ncm91cFwiXG4gICAgICBhcmlhLWxhYmVsPXtgJHt0b29sTmFtZX0g5a6h5om5562W55WlYH1cbiAgICAgIGNsYXNzTmFtZT1cImZsZXggc2hyaW5rLTAgb3ZlcmZsb3ctaGlkZGVuIHJvdW5kZWQtbWQgYm9yZGVyIGJvcmRlci1ib3JkZXIvNzAgYmctYmFja2dyb3VuZFwiXG4gICAgPlxuICAgICAge29wdGlvbnMubWFwKChvcHRpb24pID0+IChcbiAgICAgICAgPGJ1dHRvblxuICAgICAgICAgIGtleT17b3B0aW9uLnZhbHVlfVxuICAgICAgICAgIHR5cGU9XCJidXR0b25cIlxuICAgICAgICAgIHJvbGU9XCJyYWRpb1wiXG4gICAgICAgICAgYXJpYS1jaGVja2VkPXt2YWx1ZSA9PT0gb3B0aW9uLnZhbHVlfVxuICAgICAgICAgIGFyaWEtbGFiZWw9e2Ake3Rvb2xOYW1lfe+8miR7b3B0aW9uLmxhYmVsfWB9XG4gICAgICAgICAgZGlzYWJsZWQ9e2Rpc2FibGVkfVxuICAgICAgICAgIG9uQ2xpY2s9eygpID0+IG9uVmFsdWVDaGFuZ2Uob3B0aW9uLnZhbHVlKX1cbiAgICAgICAgICBvbktleURvd249eyhldmVudCkgPT4ge1xuICAgICAgICAgICAgaWYgKGV2ZW50LmtleSA9PT0gXCJBcnJvd1JpZ2h0XCIgfHwgZXZlbnQua2V5ID09PSBcIkFycm93RG93blwiKSB7XG4gICAgICAgICAgICAgIGV2ZW50LnByZXZlbnREZWZhdWx0KCk7XG4gICAgICAgICAgICAgIG1vdmVGb2N1cyhvcHRpb25zLmluZGV4T2Yob3B0aW9uKSwgMSk7XG4gICAgICAgICAgICB9XG4gICAgICAgICAgICBpZiAoZXZlbnQua2V5ID09PSBcIkFycm93TGVmdFwiIHx8IGV2ZW50LmtleSA9PT0gXCJBcnJvd1VwXCIpIHtcbiAgICAgICAgICAgICAgZXZlbnQucHJldmVudERlZmF1bHQoKTtcbiAgICAgICAgICAgICAgbW92ZUZvY3VzKG9wdGlvbnMuaW5kZXhPZihvcHRpb24pLCAtMSk7XG4gICAgICAgICAgICB9XG4gICAgICAgICAgfX1cbiAgICAgICAgICByZWY9eyhlbGVtZW50KSA9PiB7XG4gICAgICAgICAgICBvcHRpb25SZWZzLmN1cnJlbnRbb3B0aW9ucy5pbmRleE9mKG9wdGlvbildID0gZWxlbWVudDtcbiAgICAgICAgICB9fVxuICAgICAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgICAgICBcImJvcmRlci1yIGJvcmRlci1ib3JkZXIvNzAgcHgtMiBweS0xIHRleHQteHMgbGFzdDpib3JkZXItci0wIGhvdmVyOmJnLW11dGVkIGRpc2FibGVkOnBvaW50ZXItZXZlbnRzLW5vbmUgZGlzYWJsZWQ6b3BhY2l0eS01MFwiLFxuICAgICAgICAgICAgdmFsdWUgPT09IG9wdGlvbi52YWx1ZSAmJiBcImJnLXByaW1hcnkgdGV4dC1wcmltYXJ5LWZvcmVncm91bmQgaG92ZXI6YmctcHJpbWFyeVwiLFxuICAgICAgICAgICl9XG4gICAgICAgID5cbiAgICAgICAgICB7b3B0aW9uLmxhYmVsfVxuICAgICAgICA8L2J1dHRvbj5cbiAgICAgICkpfVxuICAgIDwvZGl2PlxuICApO1xufVxuXG5mdW5jdGlvbiBEZXRhaWwoe1xuICBsYWJlbCxcbiAgdmFsdWUsXG4gIG1vbm8gPSBmYWxzZSxcbn06IHtcbiAgbGFiZWw6IHN0cmluZztcbiAgdmFsdWU6IHN0cmluZztcbiAgbW9ubz86IGJvb2xlYW47XG59KSB7XG4gIHJldHVybiAoXG4gICAgPGRpdiBjbGFzc05hbWU9XCJtaW4tdy0wIHJvdW5kZWQtbGcgYm9yZGVyIGJvcmRlci1ib3JkZXIvNjAgcHgtMyBweS0yXCI+XG4gICAgICA8ZGl2IGNsYXNzTmFtZT1cInRleHQteHMgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCI+e2xhYmVsfTwvZGl2PlxuICAgICAgPGRpdiBjbGFzc05hbWU9e2NuKFwibXQtMSB0cnVuY2F0ZVwiLCBtb25vICYmIFwiZm9udC1tb25vIHRleHQteHNcIil9PlxuICAgICAgICB7dmFsdWV9XG4gICAgICA8L2Rpdj5cbiAgICA8L2Rpdj5cbiAgKTtcbn1cblxuZnVuY3Rpb24gZm9ybWF0TG9nVGltZSh0aW1lc3RhbXA6IHN0cmluZyk6IHN0cmluZyB7XG4gIGNvbnN0IGRhdGUgPSBuZXcgRGF0ZSh0aW1lc3RhbXApO1xuICBpZiAoTnVtYmVyLmlzTmFOKGRhdGUuZ2V0VGltZSgpKSkge1xuICAgIHJldHVybiBcIi0tOi0tOi0tXCI7XG4gIH1cbiAgcmV0dXJuIGRhdGUudG9Mb2NhbGVUaW1lU3RyaW5nKFwiemgtQ05cIiwge1xuICAgIGhvdXIxMjogZmFsc2UsXG4gICAgaG91cjogXCIyLWRpZ2l0XCIsXG4gICAgbWludXRlOiBcIjItZGlnaXRcIixcbiAgICBzZWNvbmQ6IFwiMi1kaWdpdFwiLFxuICB9KTtcbn1cbiJdfQ==