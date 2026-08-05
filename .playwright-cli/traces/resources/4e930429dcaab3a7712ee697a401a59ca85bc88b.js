import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/approval/ApprovalDock.tsx");const useCallback = __vite__cjsImport0_react["useCallback"]; const useEffect = __vite__cjsImport0_react["useEffect"]; const useMemo = __vite__cjsImport0_react["useMemo"]; const useState = __vite__cjsImport0_react["useState"];const _jsxDEV = __vite__cjsImport11_react_jsxDevRuntime["jsxDEV"];import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { useAuiState } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { useLangChainState, useLangChainSubmit, useLangChainToolCalls } from "/node_modules/.vite/deps/@assistant-ui_react-langchain.js?v=b3a8897f";
import { Button } from "/src/components/ui/button.tsx";
import { agentRuntimeContextFromRunConfig } from "/src/assistant/modelCatalog.ts";
import { useLangGraphResumeRunConfig } from "/src/assistant/interrupts/LangGraphRunConfigProvider.tsx";
import { useResolvedLangGraphInterruptState } from "/src/assistant/interrupts/useResolvedLangGraphInterrupts.ts";
import { useApprovalRuntime } from "/src/assistant/approval/ApprovalRuntimeProvider.tsx";
import { useMcpServerManager } from "/src/mcp/McpServerManagerProvider.tsx";
import { buildResumeSubmission, projectApprovalInterrupts } from "/src/assistant/approval/approvalInterrupts.ts";
import { ApprovalCard } from "/src/assistant/approval/ApprovalCard.tsx";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ApprovalDock.tsx";
import __vite__cjsImport11_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$();
function isRecord(value) {
	return typeof value === "object" && value !== null && !Array.isArray(value);
}
function draftFor(scope) {
	switch (scope) {
		case "deny": return {
			action: scope,
			decision: { type: "reject" },
			scopeWrite: "none"
		};
		case "allow_all": return {
			action: scope,
			decision: { type: "approve" },
			scopeWrite: "saving_store"
		};
		default: return {
			action: scope,
			decision: { type: "approve" },
			scopeWrite: "none"
		};
	}
}
function decisionsReady(actionIds, drafts) {
	return actionIds.every((id) => {
		const draft = drafts[id];
		return draft && draft.scopeWrite !== "saving_store" && draft.scopeWrite !== "error";
	});
}
function isConflictError(error) {
	const message = error instanceof Error ? error.message : String(error);
	return /\b409\b|active.?run|already.?resolved|resolved interrupt/i.test(message);
}
export function ApprovalDock() {
	_s();
	const runtime = useApprovalRuntime();
	const { catalog } = useMcpServerManager();
	const { interrupts, recoveryError } = useResolvedLangGraphInterruptState();
	const toolCalls = useLangChainToolCalls();
	const evaluations = useLangChainState("approval_evaluations", []);
	const taskGrants = useLangChainState("task_approval_grants", []);
	const submit = useLangChainSubmit();
	const currentRunConfig = useAuiState((state) => state.composer.runConfig);
	const resumeRunConfig = useLangGraphResumeRunConfig(currentRunConfig);
	const [preparedSubmission, setPreparedSubmission] = useState();
	const [submitError, setSubmitError] = useState();
	const [submitting, setSubmitting] = useState(false);
	const projection = useMemo(() => projectApprovalInterrupts({
		interrupts,
		evaluations,
		toolCalls: toolCalls.flatMap((toolCall) => typeof toolCall.id === "string" && typeof toolCall.name === "string" && isRecord(toolCall.args) ? [{
			id: toolCall.id,
			name: toolCall.name,
			args: toolCall.args
		}] : [])
	}), [
		evaluations,
		interrupts,
		toolCalls
	]);
	const connectorNameById = useMemo(() => new Map(catalog.flatMap((entry) => entry.connectorInstanceId ? [[entry.connectorInstanceId, entry.name]] : [])), [catalog]);
	const unavailableActions = projection.actions.filter((action) => !connectorNameById.has(action.evaluation.connector_instance_id));
	const actions = projection.actions.filter((action) => connectorNameById.has(action.evaluation.connector_instance_id));
	const actionIds = useMemo(() => actions.map((action) => action.id), [actions]);
	useEffect(() => {
		const staleKeys = Object.keys(runtime.drafts).filter((key) => !actionIds.includes(key));
		if (staleKeys.length > 0) runtime.clearDrafts(staleKeys);
	}, [actionIds, runtime]);
	const dispatch = useCallback(async (submission) => {
		setSubmitting(true);
		setSubmitError(undefined);
		try {
			await submit(null, {
				...submission,
				config: { configurable: agentRuntimeContextFromRunConfig(resumeRunConfig) }
			});
			setPreparedSubmission(undefined);
		} catch (error) {
			if (isConflictError(error)) {
				setPreparedSubmission(undefined);
				await runtime.refresh();
				setSubmitError("审批状态已变化。已刷新任务；如仍待审批，请明确重试。");
			} else {
				setPreparedSubmission(submission);
				setSubmitError("提交审批失败。你的选择已保留，可以重试。");
			}
		} finally {
			setSubmitting(false);
		}
	}, [
		resumeRunConfig,
		runtime,
		submit
	]);
	const prepareAndDispatch = useCallback((nextDrafts) => {
		if (projection.errors.length > 0 || unavailableActions.length > 0 || !decisionsReady(actionIds, nextDrafts)) {
			return;
		}
		const decisionsByInterrupt = new Map();
		const selectedTaskGrants = [];
		for (const action of actions) {
			const draft = nextDrafts[action.id];
			if (!draft) return;
			const decisions = decisionsByInterrupt.get(action.interruptId) ?? [];
			decisions.push(draft.decision);
			decisionsByInterrupt.set(action.interruptId, decisions);
			if (draft.action === "allow_task") {
				selectedTaskGrants.push({
					connector_instance_id: action.evaluation.connector_instance_id,
					tool_name: action.evaluation.tool_name
				});
			}
		}
		const submission = buildResumeSubmission([...decisionsByInterrupt].map(([interruptId, decisions]) => ({
			interruptId,
			decisions
		})), taskGrants, selectedTaskGrants);
		void dispatch(submission);
	}, [
		actionIds,
		actions,
		dispatch,
		projection.errors.length,
		taskGrants,
		unavailableActions.length
	]);
	const select = useCallback(async (actionId, scope) => {
		const action = actions.find((candidate) => candidate.id === actionId);
		if (!action || submitting) return;
		const draft = draftFor(scope);
		const nextDrafts = {
			...runtime.drafts,
			[actionId]: draft
		};
		runtime.setDraft(actionId, draft);
		setPreparedSubmission(undefined);
		setSubmitError(undefined);
		if (scope === "allow_all") {
			try {
				await runtime.setToolPolicy({
					connectorInstanceId: action.evaluation.connector_instance_id,
					toolName: action.evaluation.tool_name
				}, "always_allow");
				const saved = {
					...nextDrafts,
					[actionId]: {
						...draft,
						scopeWrite: "store_saved"
					}
				};
				runtime.setDraft(actionId, saved[actionId]);
				prepareAndDispatch(saved);
			} catch {
				runtime.setDraft(actionId, {
					...draft,
					scopeWrite: "error",
					error: "全局工具策略未能保存。请重试。"
				});
			}
			return;
		}
		prepareAndDispatch(nextDrafts);
	}, [
		actions,
		prepareAndDispatch,
		runtime,
		submitting
	]);
	if (actions.length === 0 && projection.errors.length === 0 && unavailableActions.length === 0 && !recoveryError) return null;
	return /* @__PURE__ */ _jsxDEV("section", {
		"aria-label": "工具审批",
		className: "mx-auto flex w-full max-w-(--thread-max-width) flex-col gap-2 px-4",
		children: [
			recoveryError ? /* @__PURE__ */ _jsxDEV("p", {
				className: "border-destructive/40 bg-destructive/5 text-destructive rounded-lg border px-3 py-2 text-xs",
				role: "alert",
				children: recoveryError
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 232,
				columnNumber: 9
			}, this) : null,
			projection.errors.map((error, index) => /* @__PURE__ */ _jsxDEV("p", {
				className: "border-destructive/40 bg-destructive/5 text-destructive rounded-lg border px-3 py-2 text-xs",
				role: "alert",
				children: error.message
			}, `${error.interruptId ?? "recovery"}-${index}`, false, {
				fileName: _jsxFileName,
				lineNumber: 240,
				columnNumber: 9
			}, this)),
			unavailableActions.map((action) => /* @__PURE__ */ _jsxDEV("p", {
				className: "border-destructive/40 bg-destructive/5 text-destructive rounded-lg border px-3 py-2 text-xs",
				role: "alert",
				children: [
					"连接器不可用，无法安全恢复 ",
					action.toolName,
					" 的审批。请恢复连接器后刷新任务。"
				]
			}, action.id, true, {
				fileName: _jsxFileName,
				lineNumber: 249,
				columnNumber: 9
			}, this)),
			actions.map((action) => /* @__PURE__ */ _jsxDEV(ApprovalCard, {
				action,
				connectorName: connectorNameById.get(action.evaluation.connector_instance_id) ?? "Connector unavailable",
				draft: runtime.drafts[action.id],
				disabled: submitting,
				onSelect: (scope) => void select(action.id, scope)
			}, action.id, false, {
				fileName: _jsxFileName,
				lineNumber: 258,
				columnNumber: 9
			}, this)),
			submitError ? /* @__PURE__ */ _jsxDEV("div", {
				className: "border-destructive/40 bg-destructive/5 flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs",
				children: [/* @__PURE__ */ _jsxDEV("span", {
					className: "text-destructive",
					children: submitError
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 269,
					columnNumber: 11
				}, this), preparedSubmission ? /* @__PURE__ */ _jsxDEV(Button, {
					type: "button",
					size: "sm",
					variant: "outline",
					disabled: submitting,
					onClick: () => void dispatch(preparedSubmission),
					children: "Retry"
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 271,
					columnNumber: 13
				}, this) : null]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 268,
				columnNumber: 9
			}, this) : null
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 227,
		columnNumber: 5
	}, this);
}
_s(ApprovalDock, "uEJl5HTJcCCumdZ1i0lrDU/Lg68=", false, function() {
	return [
		useApprovalRuntime,
		useMcpServerManager,
		useResolvedLangGraphInterruptState,
		useLangChainToolCalls,
		useLangChainState,
		useLangChainState,
		useLangChainSubmit,
		useAuiState,
		useLangGraphResumeRunConfig
	];
});
_c = ApprovalDock;
var _c;
$RefreshReg$(_c, "ApprovalDock");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/approval/ApprovalDock.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ApprovalDock.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ApprovalDock.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ApprovalDock.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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IjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyB1c2VDYWxsYmFjaywgdXNlRWZmZWN0LCB1c2VNZW1vLCB1c2VTdGF0ZSB9IGZyb20gXCJyZWFjdFwiO1xuaW1wb3J0IHsgdXNlQXVpU3RhdGUgfSBmcm9tIFwiQGFzc2lzdGFudC11aS9yZWFjdFwiO1xuaW1wb3J0IHtcbiAgdXNlTGFuZ0NoYWluU3RhdGUsXG4gIHVzZUxhbmdDaGFpblN1Ym1pdCxcbiAgdXNlTGFuZ0NoYWluVG9vbENhbGxzLFxufSBmcm9tIFwiQGFzc2lzdGFudC11aS9yZWFjdC1sYW5nY2hhaW5cIjtcbmltcG9ydCB7IEJ1dHRvbiB9IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvYnV0dG9uXCI7XG5pbXBvcnQgeyBhZ2VudFJ1bnRpbWVDb250ZXh0RnJvbVJ1bkNvbmZpZyB9IGZyb20gXCJAL2Fzc2lzdGFudC9tb2RlbENhdGFsb2dcIjtcbmltcG9ydCB7IHVzZUxhbmdHcmFwaFJlc3VtZVJ1bkNvbmZpZyB9IGZyb20gXCJAL2Fzc2lzdGFudC9pbnRlcnJ1cHRzL0xhbmdHcmFwaFJ1bkNvbmZpZ1Byb3ZpZGVyXCI7XG5pbXBvcnQgeyB1c2VSZXNvbHZlZExhbmdHcmFwaEludGVycnVwdFN0YXRlIH0gZnJvbSBcIkAvYXNzaXN0YW50L2ludGVycnVwdHMvdXNlUmVzb2x2ZWRMYW5nR3JhcGhJbnRlcnJ1cHRzXCI7XG5pbXBvcnQgeyB1c2VBcHByb3ZhbFJ1bnRpbWUgfSBmcm9tIFwiLi9BcHByb3ZhbFJ1bnRpbWVQcm92aWRlclwiO1xuaW1wb3J0IHsgdXNlTWNwU2VydmVyTWFuYWdlciB9IGZyb20gXCJAL21jcC9NY3BTZXJ2ZXJNYW5hZ2VyUHJvdmlkZXJcIjtcbmltcG9ydCB7XG4gIGJ1aWxkUmVzdW1lU3VibWlzc2lvbixcbiAgcHJvamVjdEFwcHJvdmFsSW50ZXJydXB0cyxcbiAgdHlwZSBBcHByb3ZhbERyYWZ0RGVjaXNpb24sXG4gIHR5cGUgQXBwcm92YWxTY29wZUFjdGlvbixcbiAgdHlwZSBSZXN1bWVTdWJtaXNzaW9uLFxufSBmcm9tIFwiLi9hcHByb3ZhbEludGVycnVwdHNcIjtcbmltcG9ydCB0eXBlIHsgQXBwcm92YWxFdmFsdWF0aW9uLCBUYXNrQXBwcm92YWxHcmFudCB9IGZyb20gXCIuL3R5cGVzXCI7XG5pbXBvcnQgeyBBcHByb3ZhbENhcmQgfSBmcm9tIFwiLi9BcHByb3ZhbENhcmRcIjtcblxuZnVuY3Rpb24gaXNSZWNvcmQodmFsdWU6IHVua25vd24pOiB2YWx1ZSBpcyBSZWNvcmQ8c3RyaW5nLCB1bmtub3duPiB7XG4gIHJldHVybiB0eXBlb2YgdmFsdWUgPT09IFwib2JqZWN0XCIgJiYgdmFsdWUgIT09IG51bGwgJiYgIUFycmF5LmlzQXJyYXkodmFsdWUpO1xufVxuXG5mdW5jdGlvbiBkcmFmdEZvcihzY29wZTogQXBwcm92YWxTY29wZUFjdGlvbik6IEFwcHJvdmFsRHJhZnREZWNpc2lvbiB7XG4gIHN3aXRjaCAoc2NvcGUpIHtcbiAgICBjYXNlIFwiZGVueVwiOlxuICAgICAgcmV0dXJuIHsgYWN0aW9uOiBzY29wZSwgZGVjaXNpb246IHsgdHlwZTogXCJyZWplY3RcIiB9LCBzY29wZVdyaXRlOiBcIm5vbmVcIiB9O1xuICAgIGNhc2UgXCJhbGxvd19hbGxcIjpcbiAgICAgIHJldHVybiB7IGFjdGlvbjogc2NvcGUsIGRlY2lzaW9uOiB7IHR5cGU6IFwiYXBwcm92ZVwiIH0sIHNjb3BlV3JpdGU6IFwic2F2aW5nX3N0b3JlXCIgfTtcbiAgICBkZWZhdWx0OlxuICAgICAgcmV0dXJuIHsgYWN0aW9uOiBzY29wZSwgZGVjaXNpb246IHsgdHlwZTogXCJhcHByb3ZlXCIgfSwgc2NvcGVXcml0ZTogXCJub25lXCIgfTtcbiAgfVxufVxuXG5mdW5jdGlvbiBkZWNpc2lvbnNSZWFkeShcbiAgYWN0aW9uSWRzOiByZWFkb25seSBzdHJpbmdbXSxcbiAgZHJhZnRzOiBSZWFkb25seTxSZWNvcmQ8c3RyaW5nLCBBcHByb3ZhbERyYWZ0RGVjaXNpb24+Pixcbik6IGJvb2xlYW4ge1xuICByZXR1cm4gYWN0aW9uSWRzLmV2ZXJ5KChpZCkgPT4ge1xuICAgIGNvbnN0IGRyYWZ0ID0gZHJhZnRzW2lkXTtcbiAgICByZXR1cm4gZHJhZnQgJiYgZHJhZnQuc2NvcGVXcml0ZSAhPT0gXCJzYXZpbmdfc3RvcmVcIiAmJiBkcmFmdC5zY29wZVdyaXRlICE9PSBcImVycm9yXCI7XG4gIH0pO1xufVxuXG5mdW5jdGlvbiBpc0NvbmZsaWN0RXJyb3IoZXJyb3I6IHVua25vd24pOiBib29sZWFuIHtcbiAgY29uc3QgbWVzc2FnZSA9IGVycm9yIGluc3RhbmNlb2YgRXJyb3IgPyBlcnJvci5tZXNzYWdlIDogU3RyaW5nKGVycm9yKTtcbiAgcmV0dXJuIC9cXGI0MDlcXGJ8YWN0aXZlLj9ydW58YWxyZWFkeS4/cmVzb2x2ZWR8cmVzb2x2ZWQgaW50ZXJydXB0L2kudGVzdChtZXNzYWdlKTtcbn1cblxuZXhwb3J0IGZ1bmN0aW9uIEFwcHJvdmFsRG9jaygpIHtcbiAgY29uc3QgcnVudGltZSA9IHVzZUFwcHJvdmFsUnVudGltZSgpO1xuICBjb25zdCB7IGNhdGFsb2cgfSA9IHVzZU1jcFNlcnZlck1hbmFnZXIoKTtcbiAgY29uc3QgeyBpbnRlcnJ1cHRzLCByZWNvdmVyeUVycm9yIH0gPSB1c2VSZXNvbHZlZExhbmdHcmFwaEludGVycnVwdFN0YXRlKCk7XG4gIGNvbnN0IHRvb2xDYWxscyA9IHVzZUxhbmdDaGFpblRvb2xDYWxscygpO1xuICBjb25zdCBldmFsdWF0aW9ucyA9IHVzZUxhbmdDaGFpblN0YXRlPHJlYWRvbmx5IEFwcHJvdmFsRXZhbHVhdGlvbltdPihcbiAgICBcImFwcHJvdmFsX2V2YWx1YXRpb25zXCIsXG4gICAgW10sXG4gICk7XG4gIGNvbnN0IHRhc2tHcmFudHMgPSB1c2VMYW5nQ2hhaW5TdGF0ZTxyZWFkb25seSBUYXNrQXBwcm92YWxHcmFudFtdPihcbiAgICBcInRhc2tfYXBwcm92YWxfZ3JhbnRzXCIsXG4gICAgW10sXG4gICk7XG4gIGNvbnN0IHN1Ym1pdCA9IHVzZUxhbmdDaGFpblN1Ym1pdCgpO1xuICBjb25zdCBjdXJyZW50UnVuQ29uZmlnID0gdXNlQXVpU3RhdGUoKHN0YXRlKSA9PiBzdGF0ZS5jb21wb3Nlci5ydW5Db25maWcpO1xuICBjb25zdCByZXN1bWVSdW5Db25maWcgPSB1c2VMYW5nR3JhcGhSZXN1bWVSdW5Db25maWcoY3VycmVudFJ1bkNvbmZpZyk7XG4gIGNvbnN0IFtwcmVwYXJlZFN1Ym1pc3Npb24sIHNldFByZXBhcmVkU3VibWlzc2lvbl0gPSB1c2VTdGF0ZTxSZXN1bWVTdWJtaXNzaW9uPigpO1xuICBjb25zdCBbc3VibWl0RXJyb3IsIHNldFN1Ym1pdEVycm9yXSA9IHVzZVN0YXRlPHN0cmluZz4oKTtcbiAgY29uc3QgW3N1Ym1pdHRpbmcsIHNldFN1Ym1pdHRpbmddID0gdXNlU3RhdGUoZmFsc2UpO1xuXG4gIGNvbnN0IHByb2plY3Rpb24gPSB1c2VNZW1vKFxuICAgICgpID0+XG4gICAgICBwcm9qZWN0QXBwcm92YWxJbnRlcnJ1cHRzKHtcbiAgICAgICAgaW50ZXJydXB0cyxcbiAgICAgICAgZXZhbHVhdGlvbnMsXG4gICAgICAgIHRvb2xDYWxsczogdG9vbENhbGxzLmZsYXRNYXAoKHRvb2xDYWxsKSA9PlxuICAgICAgICAgIHR5cGVvZiB0b29sQ2FsbC5pZCA9PT0gXCJzdHJpbmdcIiAmJlxuICAgICAgICAgIHR5cGVvZiB0b29sQ2FsbC5uYW1lID09PSBcInN0cmluZ1wiICYmXG4gICAgICAgICAgaXNSZWNvcmQodG9vbENhbGwuYXJncylcbiAgICAgICAgICAgID8gW3sgaWQ6IHRvb2xDYWxsLmlkLCBuYW1lOiB0b29sQ2FsbC5uYW1lLCBhcmdzOiB0b29sQ2FsbC5hcmdzIH1dXG4gICAgICAgICAgICA6IFtdLFxuICAgICAgICApLFxuICAgICAgfSksXG4gICAgW2V2YWx1YXRpb25zLCBpbnRlcnJ1cHRzLCB0b29sQ2FsbHNdLFxuICApO1xuICBjb25zdCBjb25uZWN0b3JOYW1lQnlJZCA9IHVzZU1lbW8oXG4gICAgKCkgPT5cbiAgICAgIG5ldyBNYXAoXG4gICAgICAgIGNhdGFsb2cuZmxhdE1hcCgoZW50cnkpID0+XG4gICAgICAgICAgZW50cnkuY29ubmVjdG9ySW5zdGFuY2VJZFxuICAgICAgICAgICAgPyBbW2VudHJ5LmNvbm5lY3Rvckluc3RhbmNlSWQsIGVudHJ5Lm5hbWVdIGFzIGNvbnN0XVxuICAgICAgICAgICAgOiBbXSxcbiAgICAgICAgKSxcbiAgICAgICksXG4gICAgW2NhdGFsb2ddLFxuICApO1xuICBjb25zdCB1bmF2YWlsYWJsZUFjdGlvbnMgPSBwcm9qZWN0aW9uLmFjdGlvbnMuZmlsdGVyKFxuICAgIChhY3Rpb24pID0+ICFjb25uZWN0b3JOYW1lQnlJZC5oYXMoYWN0aW9uLmV2YWx1YXRpb24uY29ubmVjdG9yX2luc3RhbmNlX2lkKSxcbiAgKTtcbiAgY29uc3QgYWN0aW9ucyA9IHByb2plY3Rpb24uYWN0aW9ucy5maWx0ZXIoKGFjdGlvbikgPT5cbiAgICBjb25uZWN0b3JOYW1lQnlJZC5oYXMoYWN0aW9uLmV2YWx1YXRpb24uY29ubmVjdG9yX2luc3RhbmNlX2lkKSxcbiAgKTtcbiAgY29uc3QgYWN0aW9uSWRzID0gdXNlTWVtbygoKSA9PiBhY3Rpb25zLm1hcCgoYWN0aW9uKSA9PiBhY3Rpb24uaWQpLCBbYWN0aW9uc10pO1xuXG4gIHVzZUVmZmVjdCgoKSA9PiB7XG4gICAgY29uc3Qgc3RhbGVLZXlzID0gT2JqZWN0LmtleXMocnVudGltZS5kcmFmdHMpLmZpbHRlcihcbiAgICAgIChrZXkpID0+ICFhY3Rpb25JZHMuaW5jbHVkZXMoa2V5KSxcbiAgICApO1xuICAgIGlmIChzdGFsZUtleXMubGVuZ3RoID4gMCkgcnVudGltZS5jbGVhckRyYWZ0cyhzdGFsZUtleXMpO1xuICB9LCBbYWN0aW9uSWRzLCBydW50aW1lXSk7XG5cbiAgY29uc3QgZGlzcGF0Y2ggPSB1c2VDYWxsYmFjayhcbiAgICBhc3luYyAoc3VibWlzc2lvbjogUmVzdW1lU3VibWlzc2lvbikgPT4ge1xuICAgICAgc2V0U3VibWl0dGluZyh0cnVlKTtcbiAgICAgIHNldFN1Ym1pdEVycm9yKHVuZGVmaW5lZCk7XG4gICAgICB0cnkge1xuICAgICAgICBhd2FpdCBzdWJtaXQobnVsbCwge1xuICAgICAgICAgIC4uLnN1Ym1pc3Npb24sXG4gICAgICAgICAgY29uZmlnOiB7XG4gICAgICAgICAgICBjb25maWd1cmFibGU6IGFnZW50UnVudGltZUNvbnRleHRGcm9tUnVuQ29uZmlnKHJlc3VtZVJ1bkNvbmZpZyksXG4gICAgICAgICAgfSxcbiAgICAgICAgfSk7XG4gICAgICAgIHNldFByZXBhcmVkU3VibWlzc2lvbih1bmRlZmluZWQpO1xuICAgICAgfSBjYXRjaCAoZXJyb3IpIHtcbiAgICAgICAgaWYgKGlzQ29uZmxpY3RFcnJvcihlcnJvcikpIHtcbiAgICAgICAgICBzZXRQcmVwYXJlZFN1Ym1pc3Npb24odW5kZWZpbmVkKTtcbiAgICAgICAgICBhd2FpdCBydW50aW1lLnJlZnJlc2goKTtcbiAgICAgICAgICBzZXRTdWJtaXRFcnJvcihcIuWuoeaJueeKtuaAgeW3suWPmOWMluOAguW3suWIt+aWsOS7u+WKoe+8m+WmguS7jeW+heWuoeaJue+8jOivt+aYjuehrumHjeivleOAglwiKTtcbiAgICAgICAgfSBlbHNlIHtcbiAgICAgICAgICBzZXRQcmVwYXJlZFN1Ym1pc3Npb24oc3VibWlzc2lvbik7XG4gICAgICAgICAgc2V0U3VibWl0RXJyb3IoXCLmj5DkuqTlrqHmibnlpLHotKXjgILkvaDnmoTpgInmi6nlt7Lkv53nlZnvvIzlj6/ku6Xph43or5XjgIJcIik7XG4gICAgICAgIH1cbiAgICAgIH0gZmluYWxseSB7XG4gICAgICAgIHNldFN1Ym1pdHRpbmcoZmFsc2UpO1xuICAgICAgfVxuICAgIH0sXG4gICAgW3Jlc3VtZVJ1bkNvbmZpZywgcnVudGltZSwgc3VibWl0XSxcbiAgKTtcblxuICBjb25zdCBwcmVwYXJlQW5kRGlzcGF0Y2ggPSB1c2VDYWxsYmFjayhcbiAgICAobmV4dERyYWZ0czogUmVhZG9ubHk8UmVjb3JkPHN0cmluZywgQXBwcm92YWxEcmFmdERlY2lzaW9uPj4pID0+IHtcbiAgICAgIGlmIChcbiAgICAgICAgcHJvamVjdGlvbi5lcnJvcnMubGVuZ3RoID4gMCB8fCB1bmF2YWlsYWJsZUFjdGlvbnMubGVuZ3RoID4gMCB8fFxuICAgICAgICAhZGVjaXNpb25zUmVhZHkoYWN0aW9uSWRzLCBuZXh0RHJhZnRzKVxuICAgICAgKSB7XG4gICAgICAgIHJldHVybjtcbiAgICAgIH1cblxuICAgICAgY29uc3QgZGVjaXNpb25zQnlJbnRlcnJ1cHQgPSBuZXcgTWFwPHN0cmluZywgQXJyYXk8eyB0eXBlOiBcImFwcHJvdmVcIiB9IHwgeyB0eXBlOiBcInJlamVjdFwiIH0+PigpO1xuICAgICAgY29uc3Qgc2VsZWN0ZWRUYXNrR3JhbnRzOiBUYXNrQXBwcm92YWxHcmFudFtdID0gW107XG4gICAgICBmb3IgKGNvbnN0IGFjdGlvbiBvZiBhY3Rpb25zKSB7XG4gICAgICAgIGNvbnN0IGRyYWZ0ID0gbmV4dERyYWZ0c1thY3Rpb24uaWRdO1xuICAgICAgICBpZiAoIWRyYWZ0KSByZXR1cm47XG4gICAgICAgIGNvbnN0IGRlY2lzaW9ucyA9IGRlY2lzaW9uc0J5SW50ZXJydXB0LmdldChhY3Rpb24uaW50ZXJydXB0SWQpID8/IFtdO1xuICAgICAgICBkZWNpc2lvbnMucHVzaChkcmFmdC5kZWNpc2lvbik7XG4gICAgICAgIGRlY2lzaW9uc0J5SW50ZXJydXB0LnNldChhY3Rpb24uaW50ZXJydXB0SWQsIGRlY2lzaW9ucyk7XG4gICAgICAgIGlmIChkcmFmdC5hY3Rpb24gPT09IFwiYWxsb3dfdGFza1wiKSB7XG4gICAgICAgICAgc2VsZWN0ZWRUYXNrR3JhbnRzLnB1c2goe1xuICAgICAgICAgICAgY29ubmVjdG9yX2luc3RhbmNlX2lkOiBhY3Rpb24uZXZhbHVhdGlvbi5jb25uZWN0b3JfaW5zdGFuY2VfaWQsXG4gICAgICAgICAgICB0b29sX25hbWU6IGFjdGlvbi5ldmFsdWF0aW9uLnRvb2xfbmFtZSxcbiAgICAgICAgICB9KTtcbiAgICAgICAgfVxuICAgICAgfVxuXG4gICAgICBjb25zdCBzdWJtaXNzaW9uID0gYnVpbGRSZXN1bWVTdWJtaXNzaW9uKFxuICAgICAgICBbLi4uZGVjaXNpb25zQnlJbnRlcnJ1cHRdLm1hcCgoW2ludGVycnVwdElkLCBkZWNpc2lvbnNdKSA9PiAoe1xuICAgICAgICAgIGludGVycnVwdElkLFxuICAgICAgICAgIGRlY2lzaW9ucyxcbiAgICAgICAgfSkpLFxuICAgICAgICB0YXNrR3JhbnRzLFxuICAgICAgICBzZWxlY3RlZFRhc2tHcmFudHMsXG4gICAgICApO1xuICAgICAgdm9pZCBkaXNwYXRjaChzdWJtaXNzaW9uKTtcbiAgICB9LFxuICAgIFthY3Rpb25JZHMsIGFjdGlvbnMsIGRpc3BhdGNoLCBwcm9qZWN0aW9uLmVycm9ycy5sZW5ndGgsIHRhc2tHcmFudHMsIHVuYXZhaWxhYmxlQWN0aW9ucy5sZW5ndGhdLFxuICApO1xuXG4gIGNvbnN0IHNlbGVjdCA9IHVzZUNhbGxiYWNrKFxuICAgIGFzeW5jIChhY3Rpb25JZDogc3RyaW5nLCBzY29wZTogQXBwcm92YWxTY29wZUFjdGlvbikgPT4ge1xuICAgICAgY29uc3QgYWN0aW9uID0gYWN0aW9ucy5maW5kKChjYW5kaWRhdGUpID0+IGNhbmRpZGF0ZS5pZCA9PT0gYWN0aW9uSWQpO1xuICAgICAgaWYgKCFhY3Rpb24gfHwgc3VibWl0dGluZykgcmV0dXJuO1xuXG4gICAgICBjb25zdCBkcmFmdCA9IGRyYWZ0Rm9yKHNjb3BlKTtcbiAgICAgIGNvbnN0IG5leHREcmFmdHMgPSB7IC4uLnJ1bnRpbWUuZHJhZnRzLCBbYWN0aW9uSWRdOiBkcmFmdCB9O1xuICAgICAgcnVudGltZS5zZXREcmFmdChhY3Rpb25JZCwgZHJhZnQpO1xuICAgICAgc2V0UHJlcGFyZWRTdWJtaXNzaW9uKHVuZGVmaW5lZCk7XG4gICAgICBzZXRTdWJtaXRFcnJvcih1bmRlZmluZWQpO1xuXG4gICAgICBpZiAoc2NvcGUgPT09IFwiYWxsb3dfYWxsXCIpIHtcbiAgICAgICAgdHJ5IHtcbiAgICAgICAgICBhd2FpdCBydW50aW1lLnNldFRvb2xQb2xpY3koXG4gICAgICAgICAgICB7XG4gICAgICAgICAgICAgIGNvbm5lY3Rvckluc3RhbmNlSWQ6IGFjdGlvbi5ldmFsdWF0aW9uLmNvbm5lY3Rvcl9pbnN0YW5jZV9pZCxcbiAgICAgICAgICAgICAgdG9vbE5hbWU6IGFjdGlvbi5ldmFsdWF0aW9uLnRvb2xfbmFtZSxcbiAgICAgICAgICAgIH0sXG4gICAgICAgICAgICBcImFsd2F5c19hbGxvd1wiLFxuICAgICAgICAgICk7XG4gICAgICAgICAgY29uc3Qgc2F2ZWQgPSB7XG4gICAgICAgICAgICAuLi5uZXh0RHJhZnRzLFxuICAgICAgICAgICAgW2FjdGlvbklkXTogeyAuLi5kcmFmdCwgc2NvcGVXcml0ZTogXCJzdG9yZV9zYXZlZFwiIGFzIGNvbnN0IH0sXG4gICAgICAgICAgfTtcbiAgICAgICAgICBydW50aW1lLnNldERyYWZ0KGFjdGlvbklkLCBzYXZlZFthY3Rpb25JZF0pO1xuICAgICAgICAgIHByZXBhcmVBbmREaXNwYXRjaChzYXZlZCk7XG4gICAgICAgIH0gY2F0Y2gge1xuICAgICAgICAgIHJ1bnRpbWUuc2V0RHJhZnQoYWN0aW9uSWQsIHtcbiAgICAgICAgICAgIC4uLmRyYWZ0LFxuICAgICAgICAgICAgc2NvcGVXcml0ZTogXCJlcnJvclwiLFxuICAgICAgICAgICAgZXJyb3I6IFwi5YWo5bGA5bel5YW3562W55Wl5pyq6IO95L+d5a2Y44CC6K+36YeN6K+V44CCXCIsXG4gICAgICAgICAgfSk7XG4gICAgICAgIH1cbiAgICAgICAgcmV0dXJuO1xuICAgICAgfVxuICAgICAgcHJlcGFyZUFuZERpc3BhdGNoKG5leHREcmFmdHMpO1xuICAgIH0sXG4gICAgW2FjdGlvbnMsIHByZXBhcmVBbmREaXNwYXRjaCwgcnVudGltZSwgc3VibWl0dGluZ10sXG4gICk7XG5cbiAgaWYgKFxuICAgIGFjdGlvbnMubGVuZ3RoID09PSAwICYmIHByb2plY3Rpb24uZXJyb3JzLmxlbmd0aCA9PT0gMCAmJlxuICAgIHVuYXZhaWxhYmxlQWN0aW9ucy5sZW5ndGggPT09IDAgJiYgIXJlY292ZXJ5RXJyb3JcbiAgKSByZXR1cm4gbnVsbDtcblxuICByZXR1cm4gKFxuICAgIDxzZWN0aW9uXG4gICAgICBhcmlhLWxhYmVsPVwi5bel5YW35a6h5om5XCJcbiAgICAgIGNsYXNzTmFtZT1cIm14LWF1dG8gZmxleCB3LWZ1bGwgbWF4LXctKC0tdGhyZWFkLW1heC13aWR0aCkgZmxleC1jb2wgZ2FwLTIgcHgtNFwiXG4gICAgPlxuICAgICAge3JlY292ZXJ5RXJyb3IgPyAoXG4gICAgICAgIDxwXG4gICAgICAgICAgY2xhc3NOYW1lPVwiYm9yZGVyLWRlc3RydWN0aXZlLzQwIGJnLWRlc3RydWN0aXZlLzUgdGV4dC1kZXN0cnVjdGl2ZSByb3VuZGVkLWxnIGJvcmRlciBweC0zIHB5LTIgdGV4dC14c1wiXG4gICAgICAgICAgcm9sZT1cImFsZXJ0XCJcbiAgICAgICAgPlxuICAgICAgICAgIHtyZWNvdmVyeUVycm9yfVxuICAgICAgICA8L3A+XG4gICAgICApIDogbnVsbH1cbiAgICAgIHtwcm9qZWN0aW9uLmVycm9ycy5tYXAoKGVycm9yLCBpbmRleCkgPT4gKFxuICAgICAgICA8cFxuICAgICAgICAgIGtleT17YCR7ZXJyb3IuaW50ZXJydXB0SWQgPz8gXCJyZWNvdmVyeVwifS0ke2luZGV4fWB9XG4gICAgICAgICAgY2xhc3NOYW1lPVwiYm9yZGVyLWRlc3RydWN0aXZlLzQwIGJnLWRlc3RydWN0aXZlLzUgdGV4dC1kZXN0cnVjdGl2ZSByb3VuZGVkLWxnIGJvcmRlciBweC0zIHB5LTIgdGV4dC14c1wiXG4gICAgICAgICAgcm9sZT1cImFsZXJ0XCJcbiAgICAgICAgPlxuICAgICAgICAgIHtlcnJvci5tZXNzYWdlfVxuICAgICAgICA8L3A+XG4gICAgICApKX1cbiAgICAgIHt1bmF2YWlsYWJsZUFjdGlvbnMubWFwKChhY3Rpb24pID0+IChcbiAgICAgICAgPHBcbiAgICAgICAgICBrZXk9e2FjdGlvbi5pZH1cbiAgICAgICAgICBjbGFzc05hbWU9XCJib3JkZXItZGVzdHJ1Y3RpdmUvNDAgYmctZGVzdHJ1Y3RpdmUvNSB0ZXh0LWRlc3RydWN0aXZlIHJvdW5kZWQtbGcgYm9yZGVyIHB4LTMgcHktMiB0ZXh0LXhzXCJcbiAgICAgICAgICByb2xlPVwiYWxlcnRcIlxuICAgICAgICA+XG4gICAgICAgICAg6L+e5o6l5Zmo5LiN5Y+v55So77yM5peg5rOV5a6J5YWo5oGi5aSNIHthY3Rpb24udG9vbE5hbWV9IOeahOWuoeaJueOAguivt+aBouWkjei/nuaOpeWZqOWQjuWIt+aWsOS7u+WKoeOAglxuICAgICAgICA8L3A+XG4gICAgICApKX1cbiAgICAgIHthY3Rpb25zLm1hcCgoYWN0aW9uKSA9PiAoXG4gICAgICAgIDxBcHByb3ZhbENhcmRcbiAgICAgICAgICBrZXk9e2FjdGlvbi5pZH1cbiAgICAgICAgICBhY3Rpb249e2FjdGlvbn1cbiAgICAgICAgICBjb25uZWN0b3JOYW1lPXtjb25uZWN0b3JOYW1lQnlJZC5nZXQoYWN0aW9uLmV2YWx1YXRpb24uY29ubmVjdG9yX2luc3RhbmNlX2lkKSA/PyBcIkNvbm5lY3RvciB1bmF2YWlsYWJsZVwifVxuICAgICAgICAgIGRyYWZ0PXtydW50aW1lLmRyYWZ0c1thY3Rpb24uaWRdfVxuICAgICAgICAgIGRpc2FibGVkPXtzdWJtaXR0aW5nfVxuICAgICAgICAgIG9uU2VsZWN0PXsoc2NvcGUpID0+IHZvaWQgc2VsZWN0KGFjdGlvbi5pZCwgc2NvcGUpfVxuICAgICAgICAvPlxuICAgICAgKSl9XG4gICAgICB7c3VibWl0RXJyb3IgPyAoXG4gICAgICAgIDxkaXYgY2xhc3NOYW1lPVwiYm9yZGVyLWRlc3RydWN0aXZlLzQwIGJnLWRlc3RydWN0aXZlLzUgZmxleCBpdGVtcy1jZW50ZXIganVzdGlmeS1iZXR3ZWVuIGdhcC0yIHJvdW5kZWQtbGcgYm9yZGVyIHB4LTMgcHktMiB0ZXh0LXhzXCI+XG4gICAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwidGV4dC1kZXN0cnVjdGl2ZVwiPntzdWJtaXRFcnJvcn08L3NwYW4+XG4gICAgICAgICAge3ByZXBhcmVkU3VibWlzc2lvbiA/IChcbiAgICAgICAgICAgIDxCdXR0b25cbiAgICAgICAgICAgICAgdHlwZT1cImJ1dHRvblwiXG4gICAgICAgICAgICAgIHNpemU9XCJzbVwiXG4gICAgICAgICAgICAgIHZhcmlhbnQ9XCJvdXRsaW5lXCJcbiAgICAgICAgICAgICAgZGlzYWJsZWQ9e3N1Ym1pdHRpbmd9XG4gICAgICAgICAgICAgIG9uQ2xpY2s9eygpID0+IHZvaWQgZGlzcGF0Y2gocHJlcGFyZWRTdWJtaXNzaW9uKX1cbiAgICAgICAgICAgID5cbiAgICAgICAgICAgICAgUmV0cnlcbiAgICAgICAgICAgIDwvQnV0dG9uPlxuICAgICAgICAgICkgOiBudWxsfVxuICAgICAgICA8L2Rpdj5cbiAgICAgICkgOiBudWxsfVxuICAgIDwvc2VjdGlvbj5cbiAgKTtcbn1cbiJdfQ==