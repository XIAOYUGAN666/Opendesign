import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/mcp/McpServerManagerProvider.tsx");const createContext = __vite__cjsImport0_react["createContext"]; const useCallback = __vite__cjsImport0_react["useCallback"]; const useContext = __vite__cjsImport0_react["useContext"]; const useEffect = __vite__cjsImport0_react["useEffect"]; const useMemo = __vite__cjsImport0_react["useMemo"]; const useRef = __vite__cjsImport0_react["useRef"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport6_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { listen } from "/node_modules/.vite/deps/@tauri-apps_api_event.js?v=0130bdcd";
import { clearMcpServerLogs, getMcpServerLogs, installMcpServer, listMcpTools, listPlugins, refreshMcpHealth, setMcpToolVisibility, startMcpServer, stopMcpServer, uninstallMcpServer } from "/src/lib/commands.ts";
import { createApprovalApi } from "/src/assistant/approval/approvalApi.ts";
import { policyForVisibleTool, toolShouldBeVisible } from "/src/assistant/approval/toolPolicyMigration.ts";
import { useLangChainStream } from "/node_modules/.vite/deps/@assistant-ui_react-langchain.js?v=b3a8897f";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/mcp/McpServerManagerProvider.tsx";
import __vite__cjsImport6_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$();
const McpServerManagerContext = createContext(null);
_c = McpServerManagerContext;
export function McpServerManagerProvider({ children }) {
	_s();
	const stream = useLangChainStream();
	const approvalClient = stream?.client;
	const approvalApi = useMemo(() => approvalClient ? createApprovalApi(approvalClient) : undefined, [approvalClient]);
	const [catalog, setCatalog] = useState([]);
	const [servers, setServers] = useState({});
	const [visibleTools, setVisibleTools] = useState({});
	const visibleToolsRef = useRef({});
	const [toolPolicies, setToolPolicies] = useState({});
	const [inconsistentTools, setInconsistentTools] = useState(new Set());
	const [toolPolicyAvailable, setToolPolicyAvailable] = useState(Boolean(approvalApi));
	const [logs, setLogs] = useState({});
	const [isLoading, setIsLoading] = useState(true);
	const [mutatingServerId, setMutatingServerId] = useState(null);
	const [error, setError] = useState(null);
	const toolMutationQueues = useRef(new Map());
	const policyCleanupDebt = useRef(new Set());
	const [policyCleanupDebtCount, setPolicyCleanupDebtCount] = useState(0);
	const addPolicyCleanupDebt = useCallback((connectorInstanceId) => {
		policyCleanupDebt.current.add(connectorInstanceId);
		setPolicyCleanupDebtCount(policyCleanupDebt.current.size);
	}, []);
	useEffect(() => {
		setToolPolicyAvailable(Boolean(approvalApi));
	}, [approvalApi]);
	const replaceVisibleTools = useCallback((serverId, tools) => {
		visibleToolsRef.current = {
			...visibleToolsRef.current,
			[serverId]: tools
		};
		setVisibleTools(visibleToolsRef.current);
	}, []);
	const replaceToolPolicy = useCallback((serverId, toolName, policy) => {
		setToolPolicies((previous) => ({
			...previous,
			[serverId]: {
				...previous[serverId],
				[toolName]: policy
			}
		}));
	}, []);
	const clearInconsistentTool = useCallback((serverId, toolName) => {
		const key = toolMutationKey(serverId, toolName);
		setInconsistentTools((previous) => {
			if (!previous.has(key)) return previous;
			const next = new Set(previous);
			next.delete(key);
			return next;
		});
	}, []);
	const markInconsistentTool = useCallback((serverId, toolName) => {
		const key = toolMutationKey(serverId, toolName);
		setInconsistentTools((previous) => new Set(previous).add(key));
	}, []);
	const enqueueToolMutation = useCallback(async (serverId, toolName, action) => {
		const key = toolMutationKey(serverId, toolName);
		const previous = toolMutationQueues.current.get(key) ?? Promise.resolve();
		const next = previous.catch(() => undefined).then(action);
		toolMutationQueues.current.set(key, next);
		try {
			return await next;
		} finally {
			if (toolMutationQueues.current.get(key) === next) {
				toolMutationQueues.current.delete(key);
			}
		}
	}, []);
	const toolIdentity = useCallback((serverId, toolName) => {
		const connectorInstanceId = catalog.find((plugin) => plugin.id === serverId)?.connectorInstanceId;
		if (!connectorInstanceId) {
			throw new Error("连接器身份尚未就绪。请刷新连接器后重试。");
		}
		return {
			connectorInstanceId,
			toolName
		};
	}, [catalog]);
	const readPersistedToolPolicy = useCallback(async (serverId, tool) => {
		if (!approvalApi) {
			setToolPolicyAvailable(false);
			throw new Error("审批策略 Store 暂不可用。请等待 Agent Server 就绪后重试。");
		}
		const identity = toolIdentity(serverId, tool.name);
		const stored = await approvalApi.getToolPolicy(identity);
		if (!stored.available) {
			setToolPolicyAvailable(false);
			throw new Error("审批策略 Store 暂不可用。请等待 Agent Server 就绪后重试。");
		}
		setToolPolicyAvailable(true);
		return {
			api: approvalApi,
			identity,
			policy: stored.policy ?? policyForVisibleTool(tool),
			persisted: stored.policy !== undefined
		};
	}, [approvalApi, toolIdentity]);
	const reconcileToolPolicies = useCallback(async (serverId, snapshot) => {
		for (const tool of snapshot.tools) {
			await enqueueToolMutation(serverId, tool.name, async () => {
				const { api, identity, policy, persisted } = await readPersistedToolPolicy(serverId, tool);
				if (!persisted) {
					try {
						await api.putToolPolicy(identity, policy);
					} catch {
						setToolPolicyAvailable(false);
						throw new Error("审批策略 Store 暂不可用。请等待 Agent Server 就绪后重试。");
					}
				}
				replaceToolPolicy(serverId, tool.name, policy);
				if (tool.enabled !== toolShouldBeVisible(policy)) {
					const corrected = await setMcpToolVisibility(serverId, tool.name, toolShouldBeVisible(policy));
					replaceVisibleTools(serverId, corrected.tools);
				}
				clearInconsistentTool(serverId, tool.name);
			});
		}
	}, [
		clearInconsistentTool,
		enqueueToolMutation,
		readPersistedToolPolicy,
		replaceToolPolicy,
		replaceVisibleTools
	]);
	const reload = useCallback(async () => {
		setIsLoading(true);
		try {
			const plugins = await listPlugins();
			setCatalog(plugins);
			setServers((previous) => reconcileServerItems(previous, plugins));
			setError(null);
		} catch (caught) {
			setError(errorMessage(caught));
		} finally {
			setIsLoading(false);
		}
	}, []);
	useEffect(() => {
		void reload();
	}, [reload]);
	useEffect(() => {
		let unlisten;
		let disposed = false;
		void listen("mcp-server-log", (event) => {
			const entry = event.payload;
			setLogs((previous) => ({
				...previous,
				[entry.serverId]: appendLogEntry(previous[entry.serverId] ?? [], entry)
			}));
		}).then((nextUnlisten) => {
			if (disposed) {
				nextUnlisten();
			} else {
				unlisten = nextUnlisten;
			}
		}).catch(() => undefined);
		return () => {
			disposed = true;
			unlisten?.();
		};
	}, []);
	const refreshTools = useCallback(async (serverId) => {
		try {
			const snapshot = await listMcpTools(serverId);
			replaceVisibleTools(serverId, snapshot.tools);
			await reconcileToolPolicies(serverId, snapshot);
			setError(null);
		} catch (caught) {
			setError(errorMessage(caught));
		}
	}, [reconcileToolPolicies, replaceVisibleTools]);
	const refreshLogs = useCallback(async (serverId) => {
		try {
			const entries = await getMcpServerLogs(serverId);
			setLogs((previous) => ({
				...previous,
				[serverId]: entries
			}));
			setError(null);
		} catch (caught) {
			setError(errorMessage(caught));
		}
	}, []);
	const clearLogs = useCallback(async (serverId) => {
		try {
			await clearMcpServerLogs(serverId);
			setLogs((previous) => ({
				...previous,
				[serverId]: []
			}));
			setError(null);
		} catch (caught) {
			setError(errorMessage(caught));
		}
	}, []);
	const setToolPolicy = useCallback(async (serverId, toolName, nextPolicy) => {
		setMutatingServerId(serverId);
		setError(null);
		try {
			await enqueueToolMutation(serverId, toolName, async () => {
				const currentTool = visibleToolsRef.current[serverId]?.find((tool) => tool.name === toolName);
				if (!currentTool) {
					throw new Error("工具清单已过期。请刷新工具后重试。");
				}
				const { api, identity, policy: previousPolicy } = await readPersistedToolPolicy(serverId, currentTool);
				if (previousPolicy === nextPolicy) {
					replaceToolPolicy(serverId, toolName, nextPolicy);
					clearInconsistentTool(serverId, toolName);
					return;
				}
				if (nextPolicy === "block") {
					try {
						await api.putToolPolicy(identity, nextPolicy);
					} catch {
						setToolPolicyAvailable(false);
						throw new Error("审批策略 Store 暂不可用。请等待 Agent Server 就绪后重试。");
					}
					try {
						const snapshot = await setMcpToolVisibility(serverId, toolName, false);
						replaceVisibleTools(serverId, snapshot.tools);
						replaceToolPolicy(serverId, toolName, nextPolicy);
						clearInconsistentTool(serverId, toolName);
						return;
					} catch (caught) {
						markInconsistentTool(serverId, toolName);
						try {
							await api.putToolPolicy(identity, previousPolicy);
							const reread = await api.getToolPolicy(identity);
							if (!reread.available || reread.policy !== previousPolicy) {
								markInconsistentTool(serverId, toolName);
							}
						} catch {
							setToolPolicyAvailable(false);
							markInconsistentTool(serverId, toolName);
						}
						throw new Error(`无法阻止 ${toolName}；已尝试恢复原审批策略。${errorMessage(caught)}`);
					}
				}
				try {
					const snapshot = await setMcpToolVisibility(serverId, toolName, true);
					replaceVisibleTools(serverId, snapshot.tools);
				} catch (caught) {
					throw new Error(`无法重新启用 ${toolName}。${errorMessage(caught)}`);
				}
				try {
					await api.putToolPolicy(identity, nextPolicy);
					replaceToolPolicy(serverId, toolName, nextPolicy);
					clearInconsistentTool(serverId, toolName);
				} catch {
					setToolPolicyAvailable(false);
					try {
						const snapshot = await setMcpToolVisibility(serverId, toolName, false);
						replaceVisibleTools(serverId, snapshot.tools);
						const reread = await api.getToolPolicy(identity);
						if (!reread.available || reread.policy !== previousPolicy) {
							markInconsistentTool(serverId, toolName);
						}
					} catch {
						markInconsistentTool(serverId, toolName);
					}
					throw new Error(`审批策略未能保存；${toolName} 已重新隐藏。请刷新后重试。`);
				}
			});
		} catch (caught) {
			setError(errorMessage(caught));
		} finally {
			setMutatingServerId(null);
		}
	}, [
		clearInconsistentTool,
		enqueueToolMutation,
		markInconsistentTool,
		readPersistedToolPolicy,
		replaceToolPolicy,
		replaceVisibleTools
	]);
	const visibleToolsForServer = useCallback((serverId) => visibleTools[serverId] ?? [], [visibleTools]);
	const toolPolicyForServer = useCallback((serverId, toolName) => toolPolicies[serverId]?.[toolName], [toolPolicies]);
	const isToolPolicyChangeDisabled = useCallback((serverId, toolName) => inconsistentTools.has(toolMutationKey(serverId, toolName)), [inconsistentTools]);
	const logsForServer = useCallback((serverId) => logs[serverId] ?? [], [logs]);
	const applyServerAction = useCallback(async (serverId, action) => {
		setMutatingServerId(serverId);
		setError(null);
		try {
			const snapshot = await action();
			setCatalog((previous) => previous.map((plugin) => plugin.id === serverId ? {
				...plugin,
				installState: "installed"
			} : plugin));
			setServers((previous) => ({
				...previous,
				[serverId]: serverItemFromSnapshot(snapshot)
			}));
			if (snapshot.status === "running") {
				void refreshTools(serverId);
				void refreshLogs(serverId);
			}
			void reload();
		} catch (caught) {
			const message = errorMessage(caught);
			setError(message);
			setServers((previous) => ({
				...previous,
				[serverId]: {
					...previous[serverId],
					serverId,
					status: "error",
					error: message
				}
			}));
		} finally {
			setMutatingServerId(null);
		}
	}, [
		refreshLogs,
		refreshTools,
		reload
	]);
	const installServer = useCallback((serverId) => applyServerAction(serverId, () => installMcpServer(serverId)), [applyServerAction]);
	const retryPolicyCleanup = useCallback(async () => {
		if (!approvalApi || policyCleanupDebt.current.size === 0) return;
		for (const connectorInstanceId of [...policyCleanupDebt.current]) {
			try {
				await approvalApi.deleteConnectorPolicies(connectorInstanceId);
				policyCleanupDebt.current.delete(connectorInstanceId);
			} catch {
				setToolPolicyAvailable(false);
			}
		}
		setPolicyCleanupDebtCount(policyCleanupDebt.current.size);
	}, [approvalApi]);
	useEffect(() => {
		void retryPolicyCleanup();
	}, [retryPolicyCleanup]);
	const uninstallServer = useCallback(async (serverId) => {
		setMutatingServerId(serverId);
		setError(null);
		try {
			const result = await uninstallMcpServer(serverId);
			setVisibleTools((previous) => {
				const next = { ...previous };
				delete next[serverId];
				visibleToolsRef.current = next;
				return next;
			});
			setToolPolicies((previous) => {
				const next = { ...previous };
				delete next[serverId];
				return next;
			});
			setLogs((previous) => {
				const next = { ...previous };
				delete next[serverId];
				return next;
			});
			if (!approvalApi) {
				addPolicyCleanupDebt(result.connectorInstanceId);
				setToolPolicyAvailable(false);
				setError("连接器已卸载；审批策略将在 Agent Server 恢复后清理。");
			} else {
				try {
					await approvalApi.deleteConnectorPolicies(result.connectorInstanceId);
				} catch {
					addPolicyCleanupDebt(result.connectorInstanceId);
					setToolPolicyAvailable(false);
					setError("连接器已卸载；审批策略清理将在稍后自动重试。");
				}
			}
			await retryPolicyCleanup();
			await reload();
		} catch (caught) {
			setError(errorMessage(caught));
		} finally {
			setMutatingServerId(null);
		}
	}, [
		addPolicyCleanupDebt,
		approvalApi,
		reload,
		retryPolicyCleanup
	]);
	const startServer = useCallback((serverId) => applyServerAction(serverId, () => startMcpServer(serverId)), [applyServerAction]);
	const stopServer = useCallback((serverId) => applyServerAction(serverId, () => stopMcpServer(serverId)), [applyServerAction]);
	const refreshHealth = useCallback((serverId) => applyServerAction(serverId, () => refreshMcpHealth(serverId)), [applyServerAction]);
	const serverById = useCallback((serverId) => servers[serverId] ?? null, [servers]);
	const statusForPlugin = useCallback((plugin) => servers[plugin.id]?.status ?? (plugin.installState === "installed" ? "stopped" : "not_installed"), [servers]);
	const value = useMemo(() => ({
		catalog,
		isLoading,
		isMutating: mutatingServerId !== null,
		mutatingServerId,
		error,
		installServer,
		uninstallServer,
		startServer,
		stopServer,
		refreshHealth,
		visibleToolsForServer,
		logsForServer,
		refreshTools,
		refreshLogs,
		clearLogs,
		toolPolicyAvailable,
		toolPolicyForServer,
		isToolPolicyChangeDisabled,
		setToolPolicy,
		hasPolicyCleanupDebt: policyCleanupDebtCount > 0,
		retryPolicyCleanup,
		reload,
		serverById,
		statusForPlugin
	}), [
		catalog,
		clearLogs,
		error,
		installServer,
		uninstallServer,
		isLoading,
		logsForServer,
		mutatingServerId,
		refreshHealth,
		refreshLogs,
		refreshTools,
		reload,
		serverById,
		toolPolicyAvailable,
		toolPolicyForServer,
		isToolPolicyChangeDisabled,
		setToolPolicy,
		policyCleanupDebtCount,
		retryPolicyCleanup,
		startServer,
		statusForPlugin,
		stopServer,
		visibleToolsForServer
	]);
	return /* @__PURE__ */ _jsxDEV(McpServerManagerContext.Provider, {
		value,
		children
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 640,
		columnNumber: 5
	}, this);
}
_s(McpServerManagerProvider, "4Fi2JdoYYJ3JKdeXvfHLcReLW60=", false, function() {
	return [useLangChainStream];
});
_c2 = McpServerManagerProvider;
export function useMcpServerManager() {
	_s2();
	const context = useContext(McpServerManagerContext);
	if (!context) {
		throw new Error("useMcpServerManager must be used inside McpServerManagerProvider");
	}
	return context;
}
_s2(useMcpServerManager, "b9L3QQ+jgeyIrH0NfHrJ8nn7VMU=");
function reconcileServerItems(previous, plugins) {
	const next = {};
	for (const plugin of plugins) {
		if (plugin.installState === "installed") {
			next[plugin.id] = previous[plugin.id] ?? {
				serverId: plugin.id,
				status: "stopped"
			};
		}
	}
	return next;
}
function serverItemFromSnapshot(snapshot) {
	return {
		serverId: snapshot.serverId,
		status: snapshot.status,
		url: snapshot.url ?? undefined,
		error: snapshot.error ?? undefined
	};
}
function appendLogEntry(previous, entry) {
	const withoutDuplicate = previous.filter((candidate) => candidate.sequence !== entry.sequence);
	return [...withoutDuplicate, entry].sort((left, right) => left.sequence - right.sequence);
}
function errorMessage(error) {
	return error instanceof Error ? error.message : String(error);
}
function toolMutationKey(serverId, toolName) {
	return `${serverId}:${toolName}`;
}
var _c, _c2;
$RefreshReg$(_c, "McpServerManagerContext");
$RefreshReg$(_c2, "McpServerManagerProvider");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/mcp/McpServerManagerProvider.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/mcp/McpServerManagerProvider.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/mcp/McpServerManagerProvider.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/mcp/McpServerManagerProvider.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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TztBQUNUOztBQUVBLFNBQVMscUJBQ1AsVUFDQSxTQUMrQjtDQUMvQixNQUFNLE9BQXNDLENBQUM7Q0FDN0MsS0FBSyxNQUFNLFVBQVUsU0FBUztFQUM1QixJQUFJLE9BQU8saUJBQWlCLGFBQWE7R0FDdkMsS0FBSyxPQUFPLE1BQU0sU0FBUyxPQUFPLE9BQU87SUFDdkMsVUFBVSxPQUFPO0lBQ2pCLFFBQVE7R0FDVjtFQUNGO0NBQ0Y7Q0FDQSxPQUFPO0FBQ1Q7QUFFQSxTQUFTLHVCQUF1QixVQUE0QztDQUMxRSxPQUFPO0VBQ0wsVUFBVSxTQUFTO0VBQ25CLFFBQVEsU0FBUztFQUNqQixLQUFLLFNBQVMsT0FBTztFQUNyQixPQUFPLFNBQVMsU0FBUztDQUMzQjtBQUNGO0FBRUEsU0FBUyxlQUNQLFVBQ0EsT0FDcUI7Q0FDckIsTUFBTSxtQkFBbUIsU0FBUyxRQUMvQixjQUFjLFVBQVUsYUFBYSxNQUFNLFFBQzlDO0NBQ0EsT0FBTyxDQUFDLEdBQUcsa0JBQWtCLEtBQUssRUFBRSxNQUNqQyxNQUFNLFVBQVUsS0FBSyxXQUFXLE1BQU0sUUFDekM7QUFDRjtBQUVBLFNBQVMsYUFBYSxPQUFnQjtDQUNwQyxPQUFPLGlCQUFpQixRQUFRLE1BQU0sVUFBVSxPQUFPLEtBQUs7QUFDOUQ7QUFFQSxTQUFTLGdCQUFnQixVQUFrQixVQUEwQjtDQUNuRSxPQUFPLEdBQUcsU0FBUyxHQUFHO0FBQ3hCIiwibmFtZXMiOltdLCJzb3VyY2VzIjpbIk1jcFNlcnZlck1hbmFnZXJQcm92aWRlci50c3giXSwidmVyc2lvbiI6Mywic291cmNlc0NvbnRlbnQiOlsiaW1wb3J0IHtcbiAgY3JlYXRlQ29udGV4dCxcbiAgdXNlQ2FsbGJhY2ssXG4gIHVzZUNvbnRleHQsXG4gIHVzZUVmZmVjdCxcbiAgdXNlTWVtbyxcbiAgdXNlUmVmLFxuICB1c2VTdGF0ZSxcbiAgdHlwZSBQcm9wc1dpdGhDaGlsZHJlbixcbn0gZnJvbSBcInJlYWN0XCI7XG5pbXBvcnQgeyBsaXN0ZW4gfSBmcm9tIFwiQHRhdXJpLWFwcHMvYXBpL2V2ZW50XCI7XG5pbXBvcnQge1xuICBjbGVhck1jcFNlcnZlckxvZ3MsXG4gIGdldE1jcFNlcnZlckxvZ3MsXG4gIGluc3RhbGxNY3BTZXJ2ZXIsXG4gIGxpc3RNY3BUb29scyxcbiAgbGlzdFBsdWdpbnMsXG4gIHJlZnJlc2hNY3BIZWFsdGgsXG4gIHNldE1jcFRvb2xWaXNpYmlsaXR5LFxuICBzdGFydE1jcFNlcnZlcixcbiAgc3RvcE1jcFNlcnZlcixcbiAgdW5pbnN0YWxsTWNwU2VydmVyLFxufSBmcm9tIFwiQC9saWIvY29tbWFuZHNcIjtcbmltcG9ydCB7XG4gIGNyZWF0ZUFwcHJvdmFsQXBpLFxuICB0eXBlIEFwcHJvdmFsQXBpQ2xpZW50LFxufSBmcm9tIFwiQC9hc3Npc3RhbnQvYXBwcm92YWwvYXBwcm92YWxBcGlcIjtcbmltcG9ydCB7XG4gIHBvbGljeUZvclZpc2libGVUb29sLFxuICB0b29sU2hvdWxkQmVWaXNpYmxlLFxufSBmcm9tIFwiQC9hc3Npc3RhbnQvYXBwcm92YWwvdG9vbFBvbGljeU1pZ3JhdGlvblwiO1xuaW1wb3J0IHR5cGUgeyBUb29sSWRlbnRpdHksIFRvb2xQb2xpY3kgfSBmcm9tIFwiQC9hc3Npc3RhbnQvYXBwcm92YWwvdHlwZXNcIjtcbmltcG9ydCB7IHVzZUxhbmdDaGFpblN0cmVhbSB9IGZyb20gXCJAYXNzaXN0YW50LXVpL3JlYWN0LWxhbmdjaGFpblwiO1xuaW1wb3J0IHR5cGUge1xuICBNY3BTZXJ2ZXJMb2dFbnRyeSxcbiAgTWNwU2VydmVyU25hcHNob3QsXG4gIE1jcFZpc2libGVUb29sLFxuICBQbHVnaW5DYXRhbG9nRW50cnksXG59IGZyb20gXCJAL2xpYi9wbHVnaW5DYXRhbG9nXCI7XG5cbmV4cG9ydCB0eXBlIE1jcFNlcnZlclN0YXR1cyA9IFwibm90X2luc3RhbGxlZFwiIHwgTWNwU2VydmVyU25hcHNob3RbXCJzdGF0dXNcIl07XG5cbmV4cG9ydCB0eXBlIE1jcFNlcnZlckl0ZW0gPSB7XG4gIHNlcnZlcklkOiBzdHJpbmc7XG4gIHN0YXR1czogRXhjbHVkZTxNY3BTZXJ2ZXJTdGF0dXMsIFwibm90X2luc3RhbGxlZFwiPjtcbiAgdXJsPzogc3RyaW5nO1xuICBlcnJvcj86IHN0cmluZztcbn07XG5cbnR5cGUgTWNwU2VydmVyTWFuYWdlckNvbnRleHRWYWx1ZSA9IHtcbiAgY2F0YWxvZzogUGx1Z2luQ2F0YWxvZ0VudHJ5W107XG4gIGlzTG9hZGluZzogYm9vbGVhbjtcbiAgaXNNdXRhdGluZzogYm9vbGVhbjtcbiAgbXV0YXRpbmdTZXJ2ZXJJZDogc3RyaW5nIHwgbnVsbDtcbiAgZXJyb3I6IHN0cmluZyB8IG51bGw7XG4gIGluc3RhbGxTZXJ2ZXI6IChzZXJ2ZXJJZDogc3RyaW5nKSA9PiBQcm9taXNlPHZvaWQ+O1xuICB1bmluc3RhbGxTZXJ2ZXI6IChzZXJ2ZXJJZDogc3RyaW5nKSA9PiBQcm9taXNlPHZvaWQ+O1xuICBzdGFydFNlcnZlcjogKHNlcnZlcklkOiBzdHJpbmcpID0+IFByb21pc2U8dm9pZD47XG4gIHN0b3BTZXJ2ZXI6IChzZXJ2ZXJJZDogc3RyaW5nKSA9PiBQcm9taXNlPHZvaWQ+O1xuICByZWZyZXNoSGVhbHRoOiAoc2VydmVySWQ6IHN0cmluZykgPT4gUHJvbWlzZTx2b2lkPjtcbiAgdmlzaWJsZVRvb2xzRm9yU2VydmVyOiAoc2VydmVySWQ6IHN0cmluZykgPT4gTWNwVmlzaWJsZVRvb2xbXTtcbiAgbG9nc0ZvclNlcnZlcjogKHNlcnZlcklkOiBzdHJpbmcpID0+IE1jcFNlcnZlckxvZ0VudHJ5W107XG4gIHJlZnJlc2hUb29sczogKHNlcnZlcklkOiBzdHJpbmcpID0+IFByb21pc2U8dm9pZD47XG4gIHJlZnJlc2hMb2dzOiAoc2VydmVySWQ6IHN0cmluZykgPT4gUHJvbWlzZTx2b2lkPjtcbiAgY2xlYXJMb2dzOiAoc2VydmVySWQ6IHN0cmluZykgPT4gUHJvbWlzZTx2b2lkPjtcbiAgdG9vbFBvbGljeUF2YWlsYWJsZTogYm9vbGVhbjtcbiAgdG9vbFBvbGljeUZvclNlcnZlcjogKFxuICAgIHNlcnZlcklkOiBzdHJpbmcsXG4gICAgdG9vbE5hbWU6IHN0cmluZyxcbiAgKSA9PiBUb29sUG9saWN5IHwgdW5kZWZpbmVkO1xuICBpc1Rvb2xQb2xpY3lDaGFuZ2VEaXNhYmxlZDogKHNlcnZlcklkOiBzdHJpbmcsIHRvb2xOYW1lOiBzdHJpbmcpID0+IGJvb2xlYW47XG4gIHNldFRvb2xQb2xpY3k6IChcbiAgICBzZXJ2ZXJJZDogc3RyaW5nLFxuICAgIHRvb2xOYW1lOiBzdHJpbmcsXG4gICAgcG9saWN5OiBUb29sUG9saWN5LFxuICApID0+IFByb21pc2U8dm9pZD47XG4gIGhhc1BvbGljeUNsZWFudXBEZWJ0OiBib29sZWFuO1xuICByZXRyeVBvbGljeUNsZWFudXA6ICgpID0+IFByb21pc2U8dm9pZD47XG4gIHJlbG9hZDogKCkgPT4gUHJvbWlzZTx2b2lkPjtcbiAgc2VydmVyQnlJZDogKHNlcnZlcklkOiBzdHJpbmcpID0+IE1jcFNlcnZlckl0ZW0gfCBudWxsO1xuICBzdGF0dXNGb3JQbHVnaW46IChwbHVnaW46IFBsdWdpbkNhdGFsb2dFbnRyeSkgPT4gTWNwU2VydmVyU3RhdHVzO1xufTtcblxuY29uc3QgTWNwU2VydmVyTWFuYWdlckNvbnRleHQgPVxuICBjcmVhdGVDb250ZXh0PE1jcFNlcnZlck1hbmFnZXJDb250ZXh0VmFsdWUgfCBudWxsPihudWxsKTtcblxuZXhwb3J0IGZ1bmN0aW9uIE1jcFNlcnZlck1hbmFnZXJQcm92aWRlcih7IGNoaWxkcmVuIH06IFByb3BzV2l0aENoaWxkcmVuKSB7XG4gIGNvbnN0IHN0cmVhbSA9IHVzZUxhbmdDaGFpblN0cmVhbSgpO1xuICBjb25zdCBhcHByb3ZhbENsaWVudCA9IHN0cmVhbT8uY2xpZW50IGFzIHVua25vd24gYXMgQXBwcm92YWxBcGlDbGllbnQgfCB1bmRlZmluZWQ7XG4gIGNvbnN0IGFwcHJvdmFsQXBpID0gdXNlTWVtbyhcbiAgICAoKSA9PiAoYXBwcm92YWxDbGllbnQgPyBjcmVhdGVBcHByb3ZhbEFwaShhcHByb3ZhbENsaWVudCkgOiB1bmRlZmluZWQpLFxuICAgIFthcHByb3ZhbENsaWVudF0sXG4gICk7XG4gIGNvbnN0IFtjYXRhbG9nLCBzZXRDYXRhbG9nXSA9IHVzZVN0YXRlPFBsdWdpbkNhdGFsb2dFbnRyeVtdPihbXSk7XG4gIGNvbnN0IFtzZXJ2ZXJzLCBzZXRTZXJ2ZXJzXSA9IHVzZVN0YXRlPFJlY29yZDxzdHJpbmcsIE1jcFNlcnZlckl0ZW0+Pih7fSk7XG4gIGNvbnN0IFt2aXNpYmxlVG9vbHMsIHNldFZpc2libGVUb29sc10gPSB1c2VTdGF0ZTxcbiAgICBSZWNvcmQ8c3RyaW5nLCBNY3BWaXNpYmxlVG9vbFtdPlxuICA+KHt9KTtcbiAgY29uc3QgdmlzaWJsZVRvb2xzUmVmID0gdXNlUmVmPFJlY29yZDxzdHJpbmcsIE1jcFZpc2libGVUb29sW10+Pih7fSk7XG4gIGNvbnN0IFt0b29sUG9saWNpZXMsIHNldFRvb2xQb2xpY2llc10gPSB1c2VTdGF0ZTxcbiAgICBSZWNvcmQ8c3RyaW5nLCBSZWNvcmQ8c3RyaW5nLCBUb29sUG9saWN5Pj5cbiAgPih7fSk7XG4gIGNvbnN0IFtpbmNvbnNpc3RlbnRUb29scywgc2V0SW5jb25zaXN0ZW50VG9vbHNdID0gdXNlU3RhdGU8XG4gICAgUmVhZG9ubHlTZXQ8c3RyaW5nPlxuICA+KG5ldyBTZXQoKSk7XG4gIGNvbnN0IFt0b29sUG9saWN5QXZhaWxhYmxlLCBzZXRUb29sUG9saWN5QXZhaWxhYmxlXSA9IHVzZVN0YXRlKFxuICAgIEJvb2xlYW4oYXBwcm92YWxBcGkpLFxuICApO1xuICBjb25zdCBbbG9ncywgc2V0TG9nc10gPSB1c2VTdGF0ZTxSZWNvcmQ8c3RyaW5nLCBNY3BTZXJ2ZXJMb2dFbnRyeVtdPj4oe30pO1xuICBjb25zdCBbaXNMb2FkaW5nLCBzZXRJc0xvYWRpbmddID0gdXNlU3RhdGUodHJ1ZSk7XG4gIGNvbnN0IFttdXRhdGluZ1NlcnZlcklkLCBzZXRNdXRhdGluZ1NlcnZlcklkXSA9IHVzZVN0YXRlPHN0cmluZyB8IG51bGw+KG51bGwpO1xuICBjb25zdCBbZXJyb3IsIHNldEVycm9yXSA9IHVzZVN0YXRlPHN0cmluZyB8IG51bGw+KG51bGwpO1xuICBjb25zdCB0b29sTXV0YXRpb25RdWV1ZXMgPSB1c2VSZWYobmV3IE1hcDxzdHJpbmcsIFByb21pc2U8dW5rbm93bj4+KCkpO1xuICBjb25zdCBwb2xpY3lDbGVhbnVwRGVidCA9IHVzZVJlZihuZXcgU2V0PHN0cmluZz4oKSk7XG4gIGNvbnN0IFtwb2xpY3lDbGVhbnVwRGVidENvdW50LCBzZXRQb2xpY3lDbGVhbnVwRGVidENvdW50XSA9IHVzZVN0YXRlKDApO1xuXG4gIGNvbnN0IGFkZFBvbGljeUNsZWFudXBEZWJ0ID0gdXNlQ2FsbGJhY2soKGNvbm5lY3Rvckluc3RhbmNlSWQ6IHN0cmluZykgPT4ge1xuICAgIHBvbGljeUNsZWFudXBEZWJ0LmN1cnJlbnQuYWRkKGNvbm5lY3Rvckluc3RhbmNlSWQpO1xuICAgIHNldFBvbGljeUNsZWFudXBEZWJ0Q291bnQocG9saWN5Q2xlYW51cERlYnQuY3VycmVudC5zaXplKTtcbiAgfSwgW10pO1xuXG4gIHVzZUVmZmVjdCgoKSA9PiB7XG4gICAgc2V0VG9vbFBvbGljeUF2YWlsYWJsZShCb29sZWFuKGFwcHJvdmFsQXBpKSk7XG4gIH0sIFthcHByb3ZhbEFwaV0pO1xuXG4gIGNvbnN0IHJlcGxhY2VWaXNpYmxlVG9vbHMgPSB1c2VDYWxsYmFjayhcbiAgICAoc2VydmVySWQ6IHN0cmluZywgdG9vbHM6IE1jcFZpc2libGVUb29sW10pID0+IHtcbiAgICAgIHZpc2libGVUb29sc1JlZi5jdXJyZW50ID0geyAuLi52aXNpYmxlVG9vbHNSZWYuY3VycmVudCwgW3NlcnZlcklkXTogdG9vbHMgfTtcbiAgICAgIHNldFZpc2libGVUb29scyh2aXNpYmxlVG9vbHNSZWYuY3VycmVudCk7XG4gICAgfSxcbiAgICBbXSxcbiAgKTtcblxuICBjb25zdCByZXBsYWNlVG9vbFBvbGljeSA9IHVzZUNhbGxiYWNrKFxuICAgIChzZXJ2ZXJJZDogc3RyaW5nLCB0b29sTmFtZTogc3RyaW5nLCBwb2xpY3k6IFRvb2xQb2xpY3kpID0+IHtcbiAgICAgIHNldFRvb2xQb2xpY2llcygocHJldmlvdXMpID0+ICh7XG4gICAgICAgIC4uLnByZXZpb3VzLFxuICAgICAgICBbc2VydmVySWRdOiB7IC4uLnByZXZpb3VzW3NlcnZlcklkXSwgW3Rvb2xOYW1lXTogcG9saWN5IH0sXG4gICAgICB9KSk7XG4gICAgfSxcbiAgICBbXSxcbiAgKTtcblxuICBjb25zdCBjbGVhckluY29uc2lzdGVudFRvb2wgPSB1c2VDYWxsYmFjaygoc2VydmVySWQ6IHN0cmluZywgdG9vbE5hbWU6IHN0cmluZykgPT4ge1xuICAgIGNvbnN0IGtleSA9IHRvb2xNdXRhdGlvbktleShzZXJ2ZXJJZCwgdG9vbE5hbWUpO1xuICAgIHNldEluY29uc2lzdGVudFRvb2xzKChwcmV2aW91cykgPT4ge1xuICAgICAgaWYgKCFwcmV2aW91cy5oYXMoa2V5KSkgcmV0dXJuIHByZXZpb3VzO1xuICAgICAgY29uc3QgbmV4dCA9IG5ldyBTZXQocHJldmlvdXMpO1xuICAgICAgbmV4dC5kZWxldGUoa2V5KTtcbiAgICAgIHJldHVybiBuZXh0O1xuICAgIH0pO1xuICB9LCBbXSk7XG5cbiAgY29uc3QgbWFya0luY29uc2lzdGVudFRvb2wgPSB1c2VDYWxsYmFjaygoc2VydmVySWQ6IHN0cmluZywgdG9vbE5hbWU6IHN0cmluZykgPT4ge1xuICAgIGNvbnN0IGtleSA9IHRvb2xNdXRhdGlvbktleShzZXJ2ZXJJZCwgdG9vbE5hbWUpO1xuICAgIHNldEluY29uc2lzdGVudFRvb2xzKChwcmV2aW91cykgPT4gbmV3IFNldChwcmV2aW91cykuYWRkKGtleSkpO1xuICB9LCBbXSk7XG5cbiAgY29uc3QgZW5xdWV1ZVRvb2xNdXRhdGlvbiA9IHVzZUNhbGxiYWNrKFxuICAgIGFzeW5jIDxULD4oc2VydmVySWQ6IHN0cmluZywgdG9vbE5hbWU6IHN0cmluZywgYWN0aW9uOiAoKSA9PiBQcm9taXNlPFQ+KSA9PiB7XG4gICAgICBjb25zdCBrZXkgPSB0b29sTXV0YXRpb25LZXkoc2VydmVySWQsIHRvb2xOYW1lKTtcbiAgICAgIGNvbnN0IHByZXZpb3VzID0gdG9vbE11dGF0aW9uUXVldWVzLmN1cnJlbnQuZ2V0KGtleSkgPz8gUHJvbWlzZS5yZXNvbHZlKCk7XG4gICAgICBjb25zdCBuZXh0ID0gcHJldmlvdXMuY2F0Y2goKCkgPT4gdW5kZWZpbmVkKS50aGVuKGFjdGlvbik7XG4gICAgICB0b29sTXV0YXRpb25RdWV1ZXMuY3VycmVudC5zZXQoa2V5LCBuZXh0KTtcbiAgICAgIHRyeSB7XG4gICAgICAgIHJldHVybiBhd2FpdCBuZXh0O1xuICAgICAgfSBmaW5hbGx5IHtcbiAgICAgICAgaWYgKHRvb2xNdXRhdGlvblF1ZXVlcy5jdXJyZW50LmdldChrZXkpID09PSBuZXh0KSB7XG4gICAgICAgICAgdG9vbE11dGF0aW9uUXVldWVzLmN1cnJlbnQuZGVsZXRlKGtleSk7XG4gICAgICAgIH1cbiAgICAgIH1cbiAgICB9LFxuICAgIFtdLFxuICApO1xuXG4gIGNvbnN0IHRvb2xJZGVudGl0eSA9IHVzZUNhbGxiYWNrKFxuICAgIChzZXJ2ZXJJZDogc3RyaW5nLCB0b29sTmFtZTogc3RyaW5nKTogVG9vbElkZW50aXR5ID0+IHtcbiAgICAgIGNvbnN0IGNvbm5lY3Rvckluc3RhbmNlSWQgPSBjYXRhbG9nLmZpbmQoKHBsdWdpbikgPT4gcGx1Z2luLmlkID09PSBzZXJ2ZXJJZClcbiAgICAgICAgPy5jb25uZWN0b3JJbnN0YW5jZUlkO1xuICAgICAgaWYgKCFjb25uZWN0b3JJbnN0YW5jZUlkKSB7XG4gICAgICAgIHRocm93IG5ldyBFcnJvcihcIui/nuaOpeWZqOi6q+S7veWwmuacquWwsee7quOAguivt+WIt+aWsOi/nuaOpeWZqOWQjumHjeivleOAglwiKTtcbiAgICAgIH1cbiAgICAgIHJldHVybiB7IGNvbm5lY3Rvckluc3RhbmNlSWQsIHRvb2xOYW1lIH07XG4gICAgfSxcbiAgICBbY2F0YWxvZ10sXG4gICk7XG5cbiAgY29uc3QgcmVhZFBlcnNpc3RlZFRvb2xQb2xpY3kgPSB1c2VDYWxsYmFjayhcbiAgICBhc3luYyAoXG4gICAgICBzZXJ2ZXJJZDogc3RyaW5nLFxuICAgICAgdG9vbDogTWNwVmlzaWJsZVRvb2wsXG4gICAgKTogUHJvbWlzZTx7IGFwaTogTm9uTnVsbGFibGU8dHlwZW9mIGFwcHJvdmFsQXBpPjsgaWRlbnRpdHk6IFRvb2xJZGVudGl0eTsgcG9saWN5OiBUb29sUG9saWN5OyBwZXJzaXN0ZWQ6IGJvb2xlYW4gfT4gPT4ge1xuICAgICAgaWYgKCFhcHByb3ZhbEFwaSkge1xuICAgICAgICBzZXRUb29sUG9saWN5QXZhaWxhYmxlKGZhbHNlKTtcbiAgICAgICAgdGhyb3cgbmV3IEVycm9yKFwi5a6h5om5562W55WlIFN0b3JlIOaaguS4jeWPr+eUqOOAguivt+etieW+hSBBZ2VudCBTZXJ2ZXIg5bCx57uq5ZCO6YeN6K+V44CCXCIpO1xuICAgICAgfVxuICAgICAgY29uc3QgaWRlbnRpdHkgPSB0b29sSWRlbnRpdHkoc2VydmVySWQsIHRvb2wubmFtZSk7XG4gICAgICBjb25zdCBzdG9yZWQgPSBhd2FpdCBhcHByb3ZhbEFwaS5nZXRUb29sUG9saWN5KGlkZW50aXR5KTtcbiAgICAgIGlmICghc3RvcmVkLmF2YWlsYWJsZSkge1xuICAgICAgICBzZXRUb29sUG9saWN5QXZhaWxhYmxlKGZhbHNlKTtcbiAgICAgICAgdGhyb3cgbmV3IEVycm9yKFwi5a6h5om5562W55WlIFN0b3JlIOaaguS4jeWPr+eUqOOAguivt+etieW+hSBBZ2VudCBTZXJ2ZXIg5bCx57uq5ZCO6YeN6K+V44CCXCIpO1xuICAgICAgfVxuICAgICAgc2V0VG9vbFBvbGljeUF2YWlsYWJsZSh0cnVlKTtcbiAgICAgIHJldHVybiB7XG4gICAgICAgIGFwaTogYXBwcm92YWxBcGksXG4gICAgICAgIGlkZW50aXR5LFxuICAgICAgICBwb2xpY3k6IHN0b3JlZC5wb2xpY3kgPz8gcG9saWN5Rm9yVmlzaWJsZVRvb2wodG9vbCksXG4gICAgICAgIHBlcnNpc3RlZDogc3RvcmVkLnBvbGljeSAhPT0gdW5kZWZpbmVkLFxuICAgICAgfTtcbiAgICB9LFxuICAgIFthcHByb3ZhbEFwaSwgdG9vbElkZW50aXR5XSxcbiAgKTtcblxuICBjb25zdCByZWNvbmNpbGVUb29sUG9saWNpZXMgPSB1c2VDYWxsYmFjayhcbiAgICBhc3luYyAoc2VydmVySWQ6IHN0cmluZywgc25hcHNob3Q6IHsgdG9vbHM6IE1jcFZpc2libGVUb29sW10gfSkgPT4ge1xuICAgICAgZm9yIChjb25zdCB0b29sIG9mIHNuYXBzaG90LnRvb2xzKSB7XG4gICAgICAgIGF3YWl0IGVucXVldWVUb29sTXV0YXRpb24oc2VydmVySWQsIHRvb2wubmFtZSwgYXN5bmMgKCkgPT4ge1xuICAgICAgICAgIGNvbnN0IHsgYXBpLCBpZGVudGl0eSwgcG9saWN5LCBwZXJzaXN0ZWQgfSA9IGF3YWl0IHJlYWRQZXJzaXN0ZWRUb29sUG9saWN5KFxuICAgICAgICAgICAgc2VydmVySWQsXG4gICAgICAgICAgICB0b29sLFxuICAgICAgICAgICk7XG4gICAgICAgICAgaWYgKCFwZXJzaXN0ZWQpIHtcbiAgICAgICAgICAgIHRyeSB7XG4gICAgICAgICAgICAgIGF3YWl0IGFwaS5wdXRUb29sUG9saWN5KGlkZW50aXR5LCBwb2xpY3kpO1xuICAgICAgICAgICAgfSBjYXRjaCB7XG4gICAgICAgICAgICAgIHNldFRvb2xQb2xpY3lBdmFpbGFibGUoZmFsc2UpO1xuICAgICAgICAgICAgICB0aHJvdyBuZXcgRXJyb3IoXCLlrqHmibnnrZbnlaUgU3RvcmUg5pqC5LiN5Y+v55So44CC6K+3562J5b6FIEFnZW50IFNlcnZlciDlsLHnu6rlkI7ph43or5XjgIJcIik7XG4gICAgICAgICAgICB9XG4gICAgICAgICAgfVxuICAgICAgICAgIHJlcGxhY2VUb29sUG9saWN5KHNlcnZlcklkLCB0b29sLm5hbWUsIHBvbGljeSk7XG4gICAgICAgICAgaWYgKHRvb2wuZW5hYmxlZCAhPT0gdG9vbFNob3VsZEJlVmlzaWJsZShwb2xpY3kpKSB7XG4gICAgICAgICAgICBjb25zdCBjb3JyZWN0ZWQgPSBhd2FpdCBzZXRNY3BUb29sVmlzaWJpbGl0eShcbiAgICAgICAgICAgICAgc2VydmVySWQsXG4gICAgICAgICAgICAgIHRvb2wubmFtZSxcbiAgICAgICAgICAgICAgdG9vbFNob3VsZEJlVmlzaWJsZShwb2xpY3kpLFxuICAgICAgICAgICAgKTtcbiAgICAgICAgICAgIHJlcGxhY2VWaXNpYmxlVG9vbHMoc2VydmVySWQsIGNvcnJlY3RlZC50b29scyk7XG4gICAgICAgICAgfVxuICAgICAgICAgIGNsZWFySW5jb25zaXN0ZW50VG9vbChzZXJ2ZXJJZCwgdG9vbC5uYW1lKTtcbiAgICAgICAgfSk7XG4gICAgICB9XG4gICAgfSxcbiAgICBbXG4gICAgICBjbGVhckluY29uc2lzdGVudFRvb2wsXG4gICAgICBlbnF1ZXVlVG9vbE11dGF0aW9uLFxuICAgICAgcmVhZFBlcnNpc3RlZFRvb2xQb2xpY3ksXG4gICAgICByZXBsYWNlVG9vbFBvbGljeSxcbiAgICAgIHJlcGxhY2VWaXNpYmxlVG9vbHMsXG4gICAgXSxcbiAgKTtcblxuICBjb25zdCByZWxvYWQgPSB1c2VDYWxsYmFjayhhc3luYyAoKSA9PiB7XG4gICAgc2V0SXNMb2FkaW5nKHRydWUpO1xuICAgIHRyeSB7XG4gICAgICBjb25zdCBwbHVnaW5zID0gYXdhaXQgbGlzdFBsdWdpbnMoKTtcbiAgICAgIHNldENhdGFsb2cocGx1Z2lucyk7XG4gICAgICBzZXRTZXJ2ZXJzKChwcmV2aW91cykgPT4gcmVjb25jaWxlU2VydmVySXRlbXMocHJldmlvdXMsIHBsdWdpbnMpKTtcbiAgICAgIHNldEVycm9yKG51bGwpO1xuICAgIH0gY2F0Y2ggKGNhdWdodCkge1xuICAgICAgc2V0RXJyb3IoZXJyb3JNZXNzYWdlKGNhdWdodCkpO1xuICAgIH0gZmluYWxseSB7XG4gICAgICBzZXRJc0xvYWRpbmcoZmFsc2UpO1xuICAgIH1cbiAgfSwgW10pO1xuXG4gIHVzZUVmZmVjdCgoKSA9PiB7XG4gICAgdm9pZCByZWxvYWQoKTtcbiAgfSwgW3JlbG9hZF0pO1xuXG4gIHVzZUVmZmVjdCgoKSA9PiB7XG4gICAgbGV0IHVubGlzdGVuOiAoKCkgPT4gdm9pZCkgfCB1bmRlZmluZWQ7XG4gICAgbGV0IGRpc3Bvc2VkID0gZmFsc2U7XG5cbiAgICB2b2lkIGxpc3RlbjxNY3BTZXJ2ZXJMb2dFbnRyeT4oXCJtY3Atc2VydmVyLWxvZ1wiLCAoZXZlbnQpID0+IHtcbiAgICAgIGNvbnN0IGVudHJ5ID0gZXZlbnQucGF5bG9hZDtcbiAgICAgIHNldExvZ3MoKHByZXZpb3VzKSA9PiAoe1xuICAgICAgICAuLi5wcmV2aW91cyxcbiAgICAgICAgW2VudHJ5LnNlcnZlcklkXTogYXBwZW5kTG9nRW50cnkocHJldmlvdXNbZW50cnkuc2VydmVySWRdID8/IFtdLCBlbnRyeSksXG4gICAgICB9KSk7XG4gICAgfSlcbiAgICAgIC50aGVuKChuZXh0VW5saXN0ZW4pID0+IHtcbiAgICAgICAgaWYgKGRpc3Bvc2VkKSB7XG4gICAgICAgICAgbmV4dFVubGlzdGVuKCk7XG4gICAgICAgIH0gZWxzZSB7XG4gICAgICAgICAgdW5saXN0ZW4gPSBuZXh0VW5saXN0ZW47XG4gICAgICAgIH1cbiAgICAgIH0pXG4gICAgICAuY2F0Y2goKCkgPT4gdW5kZWZpbmVkKTtcblxuICAgIHJldHVybiAoKSA9PiB7XG4gICAgICBkaXNwb3NlZCA9IHRydWU7XG4gICAgICB1bmxpc3Rlbj8uKCk7XG4gICAgfTtcbiAgfSwgW10pO1xuXG4gIGNvbnN0IHJlZnJlc2hUb29scyA9IHVzZUNhbGxiYWNrKGFzeW5jIChzZXJ2ZXJJZDogc3RyaW5nKSA9PiB7XG4gICAgdHJ5IHtcbiAgICAgIGNvbnN0IHNuYXBzaG90ID0gYXdhaXQgbGlzdE1jcFRvb2xzKHNlcnZlcklkKTtcbiAgICAgIHJlcGxhY2VWaXNpYmxlVG9vbHMoc2VydmVySWQsIHNuYXBzaG90LnRvb2xzKTtcbiAgICAgIGF3YWl0IHJlY29uY2lsZVRvb2xQb2xpY2llcyhzZXJ2ZXJJZCwgc25hcHNob3QpO1xuICAgICAgc2V0RXJyb3IobnVsbCk7XG4gICAgfSBjYXRjaCAoY2F1Z2h0KSB7XG4gICAgICBzZXRFcnJvcihlcnJvck1lc3NhZ2UoY2F1Z2h0KSk7XG4gICAgfVxuICB9LCBbcmVjb25jaWxlVG9vbFBvbGljaWVzLCByZXBsYWNlVmlzaWJsZVRvb2xzXSk7XG5cbiAgY29uc3QgcmVmcmVzaExvZ3MgPSB1c2VDYWxsYmFjayhhc3luYyAoc2VydmVySWQ6IHN0cmluZykgPT4ge1xuICAgIHRyeSB7XG4gICAgICBjb25zdCBlbnRyaWVzID0gYXdhaXQgZ2V0TWNwU2VydmVyTG9ncyhzZXJ2ZXJJZCk7XG4gICAgICBzZXRMb2dzKChwcmV2aW91cykgPT4gKHtcbiAgICAgICAgLi4ucHJldmlvdXMsXG4gICAgICAgIFtzZXJ2ZXJJZF06IGVudHJpZXMsXG4gICAgICB9KSk7XG4gICAgICBzZXRFcnJvcihudWxsKTtcbiAgICB9IGNhdGNoIChjYXVnaHQpIHtcbiAgICAgIHNldEVycm9yKGVycm9yTWVzc2FnZShjYXVnaHQpKTtcbiAgICB9XG4gIH0sIFtdKTtcblxuICBjb25zdCBjbGVhckxvZ3MgPSB1c2VDYWxsYmFjayhhc3luYyAoc2VydmVySWQ6IHN0cmluZykgPT4ge1xuICAgIHRyeSB7XG4gICAgICBhd2FpdCBjbGVhck1jcFNlcnZlckxvZ3Moc2VydmVySWQpO1xuICAgICAgc2V0TG9ncygocHJldmlvdXMpID0+ICh7XG4gICAgICAgIC4uLnByZXZpb3VzLFxuICAgICAgICBbc2VydmVySWRdOiBbXSxcbiAgICAgIH0pKTtcbiAgICAgIHNldEVycm9yKG51bGwpO1xuICAgIH0gY2F0Y2ggKGNhdWdodCkge1xuICAgICAgc2V0RXJyb3IoZXJyb3JNZXNzYWdlKGNhdWdodCkpO1xuICAgIH1cbiAgfSwgW10pO1xuXG4gIGNvbnN0IHNldFRvb2xQb2xpY3kgPSB1c2VDYWxsYmFjayhcbiAgICBhc3luYyAoc2VydmVySWQ6IHN0cmluZywgdG9vbE5hbWU6IHN0cmluZywgbmV4dFBvbGljeTogVG9vbFBvbGljeSkgPT4ge1xuICAgICAgc2V0TXV0YXRpbmdTZXJ2ZXJJZChzZXJ2ZXJJZCk7XG4gICAgICBzZXRFcnJvcihudWxsKTtcbiAgICAgIHRyeSB7XG4gICAgICAgIGF3YWl0IGVucXVldWVUb29sTXV0YXRpb24oc2VydmVySWQsIHRvb2xOYW1lLCBhc3luYyAoKSA9PiB7XG4gICAgICAgICAgY29uc3QgY3VycmVudFRvb2wgPSB2aXNpYmxlVG9vbHNSZWYuY3VycmVudFtzZXJ2ZXJJZF0/LmZpbmQoXG4gICAgICAgICAgICAodG9vbCkgPT4gdG9vbC5uYW1lID09PSB0b29sTmFtZSxcbiAgICAgICAgICApO1xuICAgICAgICAgIGlmICghY3VycmVudFRvb2wpIHtcbiAgICAgICAgICAgIHRocm93IG5ldyBFcnJvcihcIuW3peWFt+a4heWNleW3sui/h+acn+OAguivt+WIt+aWsOW3peWFt+WQjumHjeivleOAglwiKTtcbiAgICAgICAgICB9XG5cbiAgICAgICAgICBjb25zdCB7IGFwaSwgaWRlbnRpdHksIHBvbGljeTogcHJldmlvdXNQb2xpY3kgfSA9XG4gICAgICAgICAgICBhd2FpdCByZWFkUGVyc2lzdGVkVG9vbFBvbGljeShzZXJ2ZXJJZCwgY3VycmVudFRvb2wpO1xuICAgICAgICAgIGlmIChwcmV2aW91c1BvbGljeSA9PT0gbmV4dFBvbGljeSkge1xuICAgICAgICAgICAgcmVwbGFjZVRvb2xQb2xpY3koc2VydmVySWQsIHRvb2xOYW1lLCBuZXh0UG9saWN5KTtcbiAgICAgICAgICAgIGNsZWFySW5jb25zaXN0ZW50VG9vbChzZXJ2ZXJJZCwgdG9vbE5hbWUpO1xuICAgICAgICAgICAgcmV0dXJuO1xuICAgICAgICAgIH1cblxuICAgICAgICAgIGlmIChuZXh0UG9saWN5ID09PSBcImJsb2NrXCIpIHtcbiAgICAgICAgICAgIHRyeSB7XG4gICAgICAgICAgICAgIGF3YWl0IGFwaS5wdXRUb29sUG9saWN5KGlkZW50aXR5LCBuZXh0UG9saWN5KTtcbiAgICAgICAgICAgIH0gY2F0Y2gge1xuICAgICAgICAgICAgICBzZXRUb29sUG9saWN5QXZhaWxhYmxlKGZhbHNlKTtcbiAgICAgICAgICAgICAgdGhyb3cgbmV3IEVycm9yKFwi5a6h5om5562W55WlIFN0b3JlIOaaguS4jeWPr+eUqOOAguivt+etieW+hSBBZ2VudCBTZXJ2ZXIg5bCx57uq5ZCO6YeN6K+V44CCXCIpO1xuICAgICAgICAgICAgfVxuICAgICAgICAgICAgdHJ5IHtcbiAgICAgICAgICAgICAgY29uc3Qgc25hcHNob3QgPSBhd2FpdCBzZXRNY3BUb29sVmlzaWJpbGl0eShzZXJ2ZXJJZCwgdG9vbE5hbWUsIGZhbHNlKTtcbiAgICAgICAgICAgICAgcmVwbGFjZVZpc2libGVUb29scyhzZXJ2ZXJJZCwgc25hcHNob3QudG9vbHMpO1xuICAgICAgICAgICAgICByZXBsYWNlVG9vbFBvbGljeShzZXJ2ZXJJZCwgdG9vbE5hbWUsIG5leHRQb2xpY3kpO1xuICAgICAgICAgICAgICBjbGVhckluY29uc2lzdGVudFRvb2woc2VydmVySWQsIHRvb2xOYW1lKTtcbiAgICAgICAgICAgICAgcmV0dXJuO1xuICAgICAgICAgICAgfSBjYXRjaCAoY2F1Z2h0KSB7XG4gICAgICAgICAgICAgIG1hcmtJbmNvbnNpc3RlbnRUb29sKHNlcnZlcklkLCB0b29sTmFtZSk7XG4gICAgICAgICAgICAgIHRyeSB7XG4gICAgICAgICAgICAgICAgYXdhaXQgYXBpLnB1dFRvb2xQb2xpY3koaWRlbnRpdHksIHByZXZpb3VzUG9saWN5KTtcbiAgICAgICAgICAgICAgICBjb25zdCByZXJlYWQgPSBhd2FpdCBhcGkuZ2V0VG9vbFBvbGljeShpZGVudGl0eSk7XG4gICAgICAgICAgICAgICAgaWYgKCFyZXJlYWQuYXZhaWxhYmxlIHx8IHJlcmVhZC5wb2xpY3kgIT09IHByZXZpb3VzUG9saWN5KSB7XG4gICAgICAgICAgICAgICAgICBtYXJrSW5jb25zaXN0ZW50VG9vbChzZXJ2ZXJJZCwgdG9vbE5hbWUpO1xuICAgICAgICAgICAgICAgIH1cbiAgICAgICAgICAgICAgfSBjYXRjaCB7XG4gICAgICAgICAgICAgICAgc2V0VG9vbFBvbGljeUF2YWlsYWJsZShmYWxzZSk7XG4gICAgICAgICAgICAgICAgbWFya0luY29uc2lzdGVudFRvb2woc2VydmVySWQsIHRvb2xOYW1lKTtcbiAgICAgICAgICAgICAgfVxuICAgICAgICAgICAgICB0aHJvdyBuZXcgRXJyb3IoXG4gICAgICAgICAgICAgICAgYOaXoOazlemYu+atoiAke3Rvb2xOYW1lfe+8m+W3suWwneivleaBouWkjeWOn+WuoeaJueetlueVpeOAgiR7ZXJyb3JNZXNzYWdlKGNhdWdodCl9YCxcbiAgICAgICAgICAgICAgKTtcbiAgICAgICAgICAgIH1cbiAgICAgICAgICB9XG5cbiAgICAgICAgICB0cnkge1xuICAgICAgICAgICAgY29uc3Qgc25hcHNob3QgPSBhd2FpdCBzZXRNY3BUb29sVmlzaWJpbGl0eShzZXJ2ZXJJZCwgdG9vbE5hbWUsIHRydWUpO1xuICAgICAgICAgICAgcmVwbGFjZVZpc2libGVUb29scyhzZXJ2ZXJJZCwgc25hcHNob3QudG9vbHMpO1xuICAgICAgICAgIH0gY2F0Y2ggKGNhdWdodCkge1xuICAgICAgICAgICAgdGhyb3cgbmV3IEVycm9yKGDml6Dms5Xph43mlrDlkK/nlKggJHt0b29sTmFtZX3jgIIke2Vycm9yTWVzc2FnZShjYXVnaHQpfWApO1xuICAgICAgICAgIH1cblxuICAgICAgICAgIHRyeSB7XG4gICAgICAgICAgICBhd2FpdCBhcGkucHV0VG9vbFBvbGljeShpZGVudGl0eSwgbmV4dFBvbGljeSk7XG4gICAgICAgICAgICByZXBsYWNlVG9vbFBvbGljeShzZXJ2ZXJJZCwgdG9vbE5hbWUsIG5leHRQb2xpY3kpO1xuICAgICAgICAgICAgY2xlYXJJbmNvbnNpc3RlbnRUb29sKHNlcnZlcklkLCB0b29sTmFtZSk7XG4gICAgICAgICAgfSBjYXRjaCB7XG4gICAgICAgICAgICBzZXRUb29sUG9saWN5QXZhaWxhYmxlKGZhbHNlKTtcbiAgICAgICAgICAgIHRyeSB7XG4gICAgICAgICAgICAgIGNvbnN0IHNuYXBzaG90ID0gYXdhaXQgc2V0TWNwVG9vbFZpc2liaWxpdHkoc2VydmVySWQsIHRvb2xOYW1lLCBmYWxzZSk7XG4gICAgICAgICAgICAgIHJlcGxhY2VWaXNpYmxlVG9vbHMoc2VydmVySWQsIHNuYXBzaG90LnRvb2xzKTtcbiAgICAgICAgICAgICAgY29uc3QgcmVyZWFkID0gYXdhaXQgYXBpLmdldFRvb2xQb2xpY3koaWRlbnRpdHkpO1xuICAgICAgICAgICAgICBpZiAoIXJlcmVhZC5hdmFpbGFibGUgfHwgcmVyZWFkLnBvbGljeSAhPT0gcHJldmlvdXNQb2xpY3kpIHtcbiAgICAgICAgICAgICAgICBtYXJrSW5jb25zaXN0ZW50VG9vbChzZXJ2ZXJJZCwgdG9vbE5hbWUpO1xuICAgICAgICAgICAgICB9XG4gICAgICAgICAgICB9IGNhdGNoIHtcbiAgICAgICAgICAgICAgbWFya0luY29uc2lzdGVudFRvb2woc2VydmVySWQsIHRvb2xOYW1lKTtcbiAgICAgICAgICAgIH1cbiAgICAgICAgICAgIHRocm93IG5ldyBFcnJvcihcbiAgICAgICAgICAgICAgYOWuoeaJueetlueVpeacquiDveS/neWtmO+8myR7dG9vbE5hbWV9IOW3sumHjeaWsOmakOiXj+OAguivt+WIt+aWsOWQjumHjeivleOAgmAsXG4gICAgICAgICAgICApO1xuICAgICAgICAgIH1cbiAgICAgICAgfSk7XG4gICAgICB9IGNhdGNoIChjYXVnaHQpIHtcbiAgICAgICAgc2V0RXJyb3IoZXJyb3JNZXNzYWdlKGNhdWdodCkpO1xuICAgICAgfSBmaW5hbGx5IHtcbiAgICAgICAgc2V0TXV0YXRpbmdTZXJ2ZXJJZChudWxsKTtcbiAgICAgIH1cbiAgICB9LFxuICAgIFtcbiAgICAgIGNsZWFySW5jb25zaXN0ZW50VG9vbCxcbiAgICAgIGVucXVldWVUb29sTXV0YXRpb24sXG4gICAgICBtYXJrSW5jb25zaXN0ZW50VG9vbCxcbiAgICAgIHJlYWRQZXJzaXN0ZWRUb29sUG9saWN5LFxuICAgICAgcmVwbGFjZVRvb2xQb2xpY3ksXG4gICAgICByZXBsYWNlVmlzaWJsZVRvb2xzLFxuICAgIF0sXG4gICk7XG5cbiAgY29uc3QgdmlzaWJsZVRvb2xzRm9yU2VydmVyID0gdXNlQ2FsbGJhY2soXG4gICAgKHNlcnZlcklkOiBzdHJpbmcpID0+IHZpc2libGVUb29sc1tzZXJ2ZXJJZF0gPz8gW10sXG4gICAgW3Zpc2libGVUb29sc10sXG4gICk7XG5cbiAgY29uc3QgdG9vbFBvbGljeUZvclNlcnZlciA9IHVzZUNhbGxiYWNrKFxuICAgIChzZXJ2ZXJJZDogc3RyaW5nLCB0b29sTmFtZTogc3RyaW5nKSA9PiB0b29sUG9saWNpZXNbc2VydmVySWRdPy5bdG9vbE5hbWVdLFxuICAgIFt0b29sUG9saWNpZXNdLFxuICApO1xuXG4gIGNvbnN0IGlzVG9vbFBvbGljeUNoYW5nZURpc2FibGVkID0gdXNlQ2FsbGJhY2soXG4gICAgKHNlcnZlcklkOiBzdHJpbmcsIHRvb2xOYW1lOiBzdHJpbmcpID0+XG4gICAgICBpbmNvbnNpc3RlbnRUb29scy5oYXModG9vbE11dGF0aW9uS2V5KHNlcnZlcklkLCB0b29sTmFtZSkpLFxuICAgIFtpbmNvbnNpc3RlbnRUb29sc10sXG4gICk7XG5cbiAgY29uc3QgbG9nc0ZvclNlcnZlciA9IHVzZUNhbGxiYWNrKFxuICAgIChzZXJ2ZXJJZDogc3RyaW5nKSA9PiBsb2dzW3NlcnZlcklkXSA/PyBbXSxcbiAgICBbbG9nc10sXG4gICk7XG5cbiAgY29uc3QgYXBwbHlTZXJ2ZXJBY3Rpb24gPSB1c2VDYWxsYmFjayhcbiAgICBhc3luYyAoXG4gICAgICBzZXJ2ZXJJZDogc3RyaW5nLFxuICAgICAgYWN0aW9uOiAoKSA9PiBQcm9taXNlPE1jcFNlcnZlclNuYXBzaG90PixcbiAgICApID0+IHtcbiAgICAgIHNldE11dGF0aW5nU2VydmVySWQoc2VydmVySWQpO1xuICAgICAgc2V0RXJyb3IobnVsbCk7XG4gICAgICB0cnkge1xuICAgICAgICBjb25zdCBzbmFwc2hvdCA9IGF3YWl0IGFjdGlvbigpO1xuICAgICAgICBzZXRDYXRhbG9nKChwcmV2aW91cykgPT5cbiAgICAgICAgICBwcmV2aW91cy5tYXAoKHBsdWdpbikgPT5cbiAgICAgICAgICAgIHBsdWdpbi5pZCA9PT0gc2VydmVySWQgPyB7IC4uLnBsdWdpbiwgaW5zdGFsbFN0YXRlOiBcImluc3RhbGxlZFwiIH0gOiBwbHVnaW4sXG4gICAgICAgICAgKSxcbiAgICAgICAgKTtcbiAgICAgICAgc2V0U2VydmVycygocHJldmlvdXMpID0+ICh7XG4gICAgICAgICAgLi4ucHJldmlvdXMsXG4gICAgICAgICAgW3NlcnZlcklkXTogc2VydmVySXRlbUZyb21TbmFwc2hvdChzbmFwc2hvdCksXG4gICAgICAgIH0pKTtcbiAgICAgICAgaWYgKHNuYXBzaG90LnN0YXR1cyA9PT0gXCJydW5uaW5nXCIpIHtcbiAgICAgICAgICB2b2lkIHJlZnJlc2hUb29scyhzZXJ2ZXJJZCk7XG4gICAgICAgICAgdm9pZCByZWZyZXNoTG9ncyhzZXJ2ZXJJZCk7XG4gICAgICAgIH1cbiAgICAgICAgdm9pZCByZWxvYWQoKTtcbiAgICAgIH0gY2F0Y2ggKGNhdWdodCkge1xuICAgICAgICBjb25zdCBtZXNzYWdlID0gZXJyb3JNZXNzYWdlKGNhdWdodCk7XG4gICAgICAgIHNldEVycm9yKG1lc3NhZ2UpO1xuICAgICAgICBzZXRTZXJ2ZXJzKChwcmV2aW91cykgPT4gKHtcbiAgICAgICAgICAuLi5wcmV2aW91cyxcbiAgICAgICAgICBbc2VydmVySWRdOiB7XG4gICAgICAgICAgICAuLi5wcmV2aW91c1tzZXJ2ZXJJZF0sXG4gICAgICAgICAgICBzZXJ2ZXJJZCxcbiAgICAgICAgICAgIHN0YXR1czogXCJlcnJvclwiLFxuICAgICAgICAgICAgZXJyb3I6IG1lc3NhZ2UsXG4gICAgICAgICAgfSxcbiAgICAgICAgfSkpO1xuICAgICAgfSBmaW5hbGx5IHtcbiAgICAgICAgc2V0TXV0YXRpbmdTZXJ2ZXJJZChudWxsKTtcbiAgICAgIH1cbiAgICB9LFxuICAgIFtyZWZyZXNoTG9ncywgcmVmcmVzaFRvb2xzLCByZWxvYWRdLFxuICApO1xuXG4gIGNvbnN0IGluc3RhbGxTZXJ2ZXIgPSB1c2VDYWxsYmFjayhcbiAgICAoc2VydmVySWQ6IHN0cmluZykgPT5cbiAgICAgIGFwcGx5U2VydmVyQWN0aW9uKHNlcnZlcklkLCAoKSA9PiBpbnN0YWxsTWNwU2VydmVyKHNlcnZlcklkKSksXG4gICAgW2FwcGx5U2VydmVyQWN0aW9uXSxcbiAgKTtcbiAgY29uc3QgcmV0cnlQb2xpY3lDbGVhbnVwID0gdXNlQ2FsbGJhY2soYXN5bmMgKCkgPT4ge1xuICAgIGlmICghYXBwcm92YWxBcGkgfHwgcG9saWN5Q2xlYW51cERlYnQuY3VycmVudC5zaXplID09PSAwKSByZXR1cm47XG4gICAgZm9yIChjb25zdCBjb25uZWN0b3JJbnN0YW5jZUlkIG9mIFsuLi5wb2xpY3lDbGVhbnVwRGVidC5jdXJyZW50XSkge1xuICAgICAgdHJ5IHtcbiAgICAgICAgYXdhaXQgYXBwcm92YWxBcGkuZGVsZXRlQ29ubmVjdG9yUG9saWNpZXMoY29ubmVjdG9ySW5zdGFuY2VJZCk7XG4gICAgICAgIHBvbGljeUNsZWFudXBEZWJ0LmN1cnJlbnQuZGVsZXRlKGNvbm5lY3Rvckluc3RhbmNlSWQpO1xuICAgICAgfSBjYXRjaCB7XG4gICAgICAgIHNldFRvb2xQb2xpY3lBdmFpbGFibGUoZmFsc2UpO1xuICAgICAgfVxuICAgIH1cbiAgICBzZXRQb2xpY3lDbGVhbnVwRGVidENvdW50KHBvbGljeUNsZWFudXBEZWJ0LmN1cnJlbnQuc2l6ZSk7XG4gIH0sIFthcHByb3ZhbEFwaV0pO1xuXG4gIHVzZUVmZmVjdCgoKSA9PiB7XG4gICAgdm9pZCByZXRyeVBvbGljeUNsZWFudXAoKTtcbiAgfSwgW3JldHJ5UG9saWN5Q2xlYW51cF0pO1xuXG4gIGNvbnN0IHVuaW5zdGFsbFNlcnZlciA9IHVzZUNhbGxiYWNrKFxuICAgIGFzeW5jIChzZXJ2ZXJJZDogc3RyaW5nKSA9PiB7XG4gICAgICBzZXRNdXRhdGluZ1NlcnZlcklkKHNlcnZlcklkKTtcbiAgICAgIHNldEVycm9yKG51bGwpO1xuICAgICAgdHJ5IHtcbiAgICAgICAgY29uc3QgcmVzdWx0ID0gYXdhaXQgdW5pbnN0YWxsTWNwU2VydmVyKHNlcnZlcklkKTtcbiAgICAgICAgc2V0VmlzaWJsZVRvb2xzKChwcmV2aW91cykgPT4ge1xuICAgICAgICAgIGNvbnN0IG5leHQgPSB7IC4uLnByZXZpb3VzIH07XG4gICAgICAgICAgZGVsZXRlIG5leHRbc2VydmVySWRdO1xuICAgICAgICAgIHZpc2libGVUb29sc1JlZi5jdXJyZW50ID0gbmV4dDtcbiAgICAgICAgICByZXR1cm4gbmV4dDtcbiAgICAgICAgfSk7XG4gICAgICAgIHNldFRvb2xQb2xpY2llcygocHJldmlvdXMpID0+IHtcbiAgICAgICAgICBjb25zdCBuZXh0ID0geyAuLi5wcmV2aW91cyB9O1xuICAgICAgICAgIGRlbGV0ZSBuZXh0W3NlcnZlcklkXTtcbiAgICAgICAgICByZXR1cm4gbmV4dDtcbiAgICAgICAgfSk7XG4gICAgICAgIHNldExvZ3MoKHByZXZpb3VzKSA9PiB7XG4gICAgICAgICAgY29uc3QgbmV4dCA9IHsgLi4ucHJldmlvdXMgfTtcbiAgICAgICAgICBkZWxldGUgbmV4dFtzZXJ2ZXJJZF07XG4gICAgICAgICAgcmV0dXJuIG5leHQ7XG4gICAgICAgIH0pO1xuICAgICAgICBpZiAoIWFwcHJvdmFsQXBpKSB7XG4gICAgICAgICAgYWRkUG9saWN5Q2xlYW51cERlYnQocmVzdWx0LmNvbm5lY3Rvckluc3RhbmNlSWQpO1xuICAgICAgICAgIHNldFRvb2xQb2xpY3lBdmFpbGFibGUoZmFsc2UpO1xuICAgICAgICAgIHNldEVycm9yKFwi6L+e5o6l5Zmo5bey5Y246L2977yb5a6h5om5562W55Wl5bCG5ZyoIEFnZW50IFNlcnZlciDmgaLlpI3lkI7muIXnkIbjgIJcIik7XG4gICAgICAgIH0gZWxzZSB7XG4gICAgICAgICAgdHJ5IHtcbiAgICAgICAgICAgIGF3YWl0IGFwcHJvdmFsQXBpLmRlbGV0ZUNvbm5lY3RvclBvbGljaWVzKHJlc3VsdC5jb25uZWN0b3JJbnN0YW5jZUlkKTtcbiAgICAgICAgICB9IGNhdGNoIHtcbiAgICAgICAgICAgIGFkZFBvbGljeUNsZWFudXBEZWJ0KHJlc3VsdC5jb25uZWN0b3JJbnN0YW5jZUlkKTtcbiAgICAgICAgICAgIHNldFRvb2xQb2xpY3lBdmFpbGFibGUoZmFsc2UpO1xuICAgICAgICAgICAgc2V0RXJyb3IoXCLov57mjqXlmajlt7Lljbjovb3vvJvlrqHmibnnrZbnlaXmuIXnkIblsIblnKjnqI3lkI7oh6rliqjph43or5XjgIJcIik7XG4gICAgICAgICAgfVxuICAgICAgICB9XG4gICAgICAgIGF3YWl0IHJldHJ5UG9saWN5Q2xlYW51cCgpO1xuICAgICAgICBhd2FpdCByZWxvYWQoKTtcbiAgICAgIH0gY2F0Y2ggKGNhdWdodCkge1xuICAgICAgICBzZXRFcnJvcihlcnJvck1lc3NhZ2UoY2F1Z2h0KSk7XG4gICAgICB9IGZpbmFsbHkge1xuICAgICAgICBzZXRNdXRhdGluZ1NlcnZlcklkKG51bGwpO1xuICAgICAgfVxuICAgIH0sXG4gICAgW2FkZFBvbGljeUNsZWFudXBEZWJ0LCBhcHByb3ZhbEFwaSwgcmVsb2FkLCByZXRyeVBvbGljeUNsZWFudXBdLFxuICApO1xuICBjb25zdCBzdGFydFNlcnZlciA9IHVzZUNhbGxiYWNrKFxuICAgIChzZXJ2ZXJJZDogc3RyaW5nKSA9PlxuICAgICAgYXBwbHlTZXJ2ZXJBY3Rpb24oc2VydmVySWQsICgpID0+IHN0YXJ0TWNwU2VydmVyKHNlcnZlcklkKSksXG4gICAgW2FwcGx5U2VydmVyQWN0aW9uXSxcbiAgKTtcbiAgY29uc3Qgc3RvcFNlcnZlciA9IHVzZUNhbGxiYWNrKFxuICAgIChzZXJ2ZXJJZDogc3RyaW5nKSA9PlxuICAgICAgYXBwbHlTZXJ2ZXJBY3Rpb24oc2VydmVySWQsICgpID0+IHN0b3BNY3BTZXJ2ZXIoc2VydmVySWQpKSxcbiAgICBbYXBwbHlTZXJ2ZXJBY3Rpb25dLFxuICApO1xuICBjb25zdCByZWZyZXNoSGVhbHRoID0gdXNlQ2FsbGJhY2soXG4gICAgKHNlcnZlcklkOiBzdHJpbmcpID0+XG4gICAgICBhcHBseVNlcnZlckFjdGlvbihzZXJ2ZXJJZCwgKCkgPT4gcmVmcmVzaE1jcEhlYWx0aChzZXJ2ZXJJZCkpLFxuICAgIFthcHBseVNlcnZlckFjdGlvbl0sXG4gICk7XG4gIGNvbnN0IHNlcnZlckJ5SWQgPSB1c2VDYWxsYmFjayhcbiAgICAoc2VydmVySWQ6IHN0cmluZykgPT4gc2VydmVyc1tzZXJ2ZXJJZF0gPz8gbnVsbCxcbiAgICBbc2VydmVyc10sXG4gICk7XG4gIGNvbnN0IHN0YXR1c0ZvclBsdWdpbiA9IHVzZUNhbGxiYWNrKFxuICAgIChwbHVnaW46IFBsdWdpbkNhdGFsb2dFbnRyeSk6IE1jcFNlcnZlclN0YXR1cyA9PlxuICAgICAgc2VydmVyc1twbHVnaW4uaWRdPy5zdGF0dXMgPz9cbiAgICAgIChwbHVnaW4uaW5zdGFsbFN0YXRlID09PSBcImluc3RhbGxlZFwiID8gXCJzdG9wcGVkXCIgOiBcIm5vdF9pbnN0YWxsZWRcIiksXG4gICAgW3NlcnZlcnNdLFxuICApO1xuXG4gIGNvbnN0IHZhbHVlID0gdXNlTWVtbzxNY3BTZXJ2ZXJNYW5hZ2VyQ29udGV4dFZhbHVlPihcbiAgICAoKSA9PiAoe1xuICAgICAgY2F0YWxvZyxcbiAgICAgIGlzTG9hZGluZyxcbiAgICAgIGlzTXV0YXRpbmc6IG11dGF0aW5nU2VydmVySWQgIT09IG51bGwsXG4gICAgICBtdXRhdGluZ1NlcnZlcklkLFxuICAgICAgZXJyb3IsXG4gICAgICBpbnN0YWxsU2VydmVyLFxuICAgICAgdW5pbnN0YWxsU2VydmVyLFxuICAgICAgc3RhcnRTZXJ2ZXIsXG4gICAgICBzdG9wU2VydmVyLFxuICAgICAgcmVmcmVzaEhlYWx0aCxcbiAgICAgIHZpc2libGVUb29sc0ZvclNlcnZlcixcbiAgICAgIGxvZ3NGb3JTZXJ2ZXIsXG4gICAgICByZWZyZXNoVG9vbHMsXG4gICAgICByZWZyZXNoTG9ncyxcbiAgICAgIGNsZWFyTG9ncyxcbiAgICAgIHRvb2xQb2xpY3lBdmFpbGFibGUsXG4gICAgICB0b29sUG9saWN5Rm9yU2VydmVyLFxuICAgICAgaXNUb29sUG9saWN5Q2hhbmdlRGlzYWJsZWQsXG4gICAgICBzZXRUb29sUG9saWN5LFxuICAgICAgaGFzUG9saWN5Q2xlYW51cERlYnQ6IHBvbGljeUNsZWFudXBEZWJ0Q291bnQgPiAwLFxuICAgICAgcmV0cnlQb2xpY3lDbGVhbnVwLFxuICAgICAgcmVsb2FkLFxuICAgICAgc2VydmVyQnlJZCxcbiAgICAgIHN0YXR1c0ZvclBsdWdpbixcbiAgICB9KSxcbiAgICBbXG4gICAgICBjYXRhbG9nLFxuICAgICAgY2xlYXJMb2dzLFxuICAgICAgZXJyb3IsXG4gICAgICBpbnN0YWxsU2VydmVyLFxuICAgICAgdW5pbnN0YWxsU2VydmVyLFxuICAgICAgaXNMb2FkaW5nLFxuICAgICAgbG9nc0ZvclNlcnZlcixcbiAgICAgIG11dGF0aW5nU2VydmVySWQsXG4gICAgICByZWZyZXNoSGVhbHRoLFxuICAgICAgcmVmcmVzaExvZ3MsXG4gICAgICByZWZyZXNoVG9vbHMsXG4gICAgICByZWxvYWQsXG4gICAgICBzZXJ2ZXJCeUlkLFxuICAgICAgdG9vbFBvbGljeUF2YWlsYWJsZSxcbiAgICAgIHRvb2xQb2xpY3lGb3JTZXJ2ZXIsXG4gICAgICBpc1Rvb2xQb2xpY3lDaGFuZ2VEaXNhYmxlZCxcbiAgICAgIHNldFRvb2xQb2xpY3ksXG4gICAgICBwb2xpY3lDbGVhbnVwRGVidENvdW50LFxuICAgICAgcmV0cnlQb2xpY3lDbGVhbnVwLFxuICAgICAgc3RhcnRTZXJ2ZXIsXG4gICAgICBzdGF0dXNGb3JQbHVnaW4sXG4gICAgICBzdG9wU2VydmVyLFxuICAgICAgdmlzaWJsZVRvb2xzRm9yU2VydmVyLFxuICAgIF0sXG4gICk7XG5cbiAgcmV0dXJuIChcbiAgICA8TWNwU2VydmVyTWFuYWdlckNvbnRleHQuUHJvdmlkZXIgdmFsdWU9e3ZhbHVlfT5cbiAgICAgIHtjaGlsZHJlbn1cbiAgICA8L01jcFNlcnZlck1hbmFnZXJDb250ZXh0LlByb3ZpZGVyPlxuICApO1xufVxuXG5leHBvcnQgZnVuY3Rpb24gdXNlTWNwU2VydmVyTWFuYWdlcigpIHtcbiAgY29uc3QgY29udGV4dCA9IHVzZUNvbnRleHQoTWNwU2VydmVyTWFuYWdlckNvbnRleHQpO1xuICBpZiAoIWNvbnRleHQpIHtcbiAgICB0aHJvdyBuZXcgRXJyb3IoXCJ1c2VNY3BTZXJ2ZXJNYW5hZ2VyIG11c3QgYmUgdXNlZCBpbnNpZGUgTWNwU2VydmVyTWFuYWdlclByb3ZpZGVyXCIpO1xuICB9XG4gIHJldHVybiBjb250ZXh0O1xufVxuXG5mdW5jdGlvbiByZWNvbmNpbGVTZXJ2ZXJJdGVtcyhcbiAgcHJldmlvdXM6IFJlY29yZDxzdHJpbmcsIE1jcFNlcnZlckl0ZW0+LFxuICBwbHVnaW5zOiBQbHVnaW5DYXRhbG9nRW50cnlbXSxcbik6IFJlY29yZDxzdHJpbmcsIE1jcFNlcnZlckl0ZW0+IHtcbiAgY29uc3QgbmV4dDogUmVjb3JkPHN0cmluZywgTWNwU2VydmVySXRlbT4gPSB7fTtcbiAgZm9yIChjb25zdCBwbHVnaW4gb2YgcGx1Z2lucykge1xuICAgIGlmIChwbHVnaW4uaW5zdGFsbFN0YXRlID09PSBcImluc3RhbGxlZFwiKSB7XG4gICAgICBuZXh0W3BsdWdpbi5pZF0gPSBwcmV2aW91c1twbHVnaW4uaWRdID8/IHtcbiAgICAgICAgc2VydmVySWQ6IHBsdWdpbi5pZCxcbiAgICAgICAgc3RhdHVzOiBcInN0b3BwZWRcIixcbiAgICAgIH07XG4gICAgfVxuICB9XG4gIHJldHVybiBuZXh0O1xufVxuXG5mdW5jdGlvbiBzZXJ2ZXJJdGVtRnJvbVNuYXBzaG90KHNuYXBzaG90OiBNY3BTZXJ2ZXJTbmFwc2hvdCk6IE1jcFNlcnZlckl0ZW0ge1xuICByZXR1cm4ge1xuICAgIHNlcnZlcklkOiBzbmFwc2hvdC5zZXJ2ZXJJZCxcbiAgICBzdGF0dXM6IHNuYXBzaG90LnN0YXR1cyxcbiAgICB1cmw6IHNuYXBzaG90LnVybCA/PyB1bmRlZmluZWQsXG4gICAgZXJyb3I6IHNuYXBzaG90LmVycm9yID8/IHVuZGVmaW5lZCxcbiAgfTtcbn1cblxuZnVuY3Rpb24gYXBwZW5kTG9nRW50cnkoXG4gIHByZXZpb3VzOiBNY3BTZXJ2ZXJMb2dFbnRyeVtdLFxuICBlbnRyeTogTWNwU2VydmVyTG9nRW50cnksXG4pOiBNY3BTZXJ2ZXJMb2dFbnRyeVtdIHtcbiAgY29uc3Qgd2l0aG91dER1cGxpY2F0ZSA9IHByZXZpb3VzLmZpbHRlcihcbiAgICAoY2FuZGlkYXRlKSA9PiBjYW5kaWRhdGUuc2VxdWVuY2UgIT09IGVudHJ5LnNlcXVlbmNlLFxuICApO1xuICByZXR1cm4gWy4uLndpdGhvdXREdXBsaWNhdGUsIGVudHJ5XS5zb3J0KFxuICAgIChsZWZ0LCByaWdodCkgPT4gbGVmdC5zZXF1ZW5jZSAtIHJpZ2h0LnNlcXVlbmNlLFxuICApO1xufVxuXG5mdW5jdGlvbiBlcnJvck1lc3NhZ2UoZXJyb3I6IHVua25vd24pIHtcbiAgcmV0dXJuIGVycm9yIGluc3RhbmNlb2YgRXJyb3IgPyBlcnJvci5tZXNzYWdlIDogU3RyaW5nKGVycm9yKTtcbn1cblxuZnVuY3Rpb24gdG9vbE11dGF0aW9uS2V5KHNlcnZlcklkOiBzdHJpbmcsIHRvb2xOYW1lOiBzdHJpbmcpOiBzdHJpbmcge1xuICByZXR1cm4gYCR7c2VydmVySWR9OiR7dG9vbE5hbWV9YDtcbn1cbiJdfQ==