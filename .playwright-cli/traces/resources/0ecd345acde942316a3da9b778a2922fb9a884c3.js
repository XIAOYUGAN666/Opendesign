import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/assistant/approval/ApprovalCard.tsx");const _jsxDEV = __vite__cjsImport2_react_jsxDevRuntime["jsxDEV"];import { Button } from "/src/components/ui/button.tsx";
import { ReadonlyToolArguments } from "/src/assistant/approval/ReadonlyToolArguments.tsx";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ApprovalCard.tsx";
import __vite__cjsImport2_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
const ACTION_LABELS = {
	deny: "Deny",
	allow_once: "Allow once",
	allow_task: "Allow for this task",
	allow_all: "Allow for all tasks"
};
export function ApprovalCard({ action, draft, connectorName, disabled = false, onSelect }) {
	const saving = draft?.scopeWrite === "saving_store";
	const reserved = action.evaluation.reserved_action;
	const buttonDisabled = disabled || saving;
	return /* @__PURE__ */ _jsxDEV("article", {
		"data-testid": `approval-card-${action.id}`,
		className: "border-border/70 bg-background/95 flex flex-col gap-3 rounded-xl border px-3 py-3 shadow-sm",
		children: [
			/* @__PURE__ */ _jsxDEV("div", {
				className: "min-w-0",
				children: [/* @__PURE__ */ _jsxDEV("p", {
					className: "text-sm font-medium",
					children: [
						connectorName,
						" · ",
						action.toolName
					]
				}, void 0, true, {
					fileName: _jsxFileName,
					lineNumber: 39,
					columnNumber: 9
				}, this), action.description ? /* @__PURE__ */ _jsxDEV("p", {
					className: "text-muted-foreground truncate text-xs",
					title: action.description,
					children: action.description
				}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 41,
					columnNumber: 11
				}, this) : null]
			}, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 38,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(ReadonlyToolArguments, {
				args: action.args,
				toolName: action.toolName
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 46,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("div", {
				className: "flex flex-wrap gap-1.5",
				children: [
					"deny",
					"allow_once",
					"allow_task",
					"allow_all"
				].map((scope) => {
					const scopeBlocked = reserved && (scope === "allow_task" || scope === "allow_all");
					const active = draft?.action === scope;
					const blockedTitle = scopeBlocked ? "保留操作不能授予任务或全局权限。" : undefined;
					return /* @__PURE__ */ _jsxDEV(Button, {
						type: "button",
						size: "sm",
						variant: scope === "deny" ? "outline" : active ? "default" : "secondary",
						className: "h-7 px-2 text-xs",
						title: blockedTitle,
						"aria-pressed": active,
						disabled: buttonDisabled || scopeBlocked,
						onClick: () => onSelect(scope),
						children: ACTION_LABELS[scope]
					}, scope, false, {
						fileName: _jsxFileName,
						lineNumber: 57,
						columnNumber: 13
					}, this);
				})
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 47,
				columnNumber: 7
			}, this),
			draft?.scopeWrite === "saving_store" ? /* @__PURE__ */ _jsxDEV("p", {
				className: "text-muted-foreground text-xs",
				children: "正在保存全局工具策略…"
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 74,
				columnNumber: 9
			}, this) : null,
			draft?.scopeWrite === "error" && draft.error ? /* @__PURE__ */ _jsxDEV("p", {
				className: "text-destructive text-xs",
				role: "alert",
				children: draft.error
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 77,
				columnNumber: 9
			}, this) : null
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 34,
		columnNumber: 5
	}, this);
}
_c = ApprovalCard;
var _c;
$RefreshReg$(_c, "ApprovalCard");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/assistant/approval/ApprovalCard.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ApprovalCard.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ApprovalCard.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/assistant/approval/ApprovalCard.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEsU0FBUyxjQUFjO0FBQ3ZCLFNBQVMsNkJBQTZCOzs7QUFPdEMsTUFBTSxnQkFBcUQ7Q0FDekQsTUFBTTtDQUNOLFlBQVk7Q0FDWixZQUFZO0NBQ1osV0FBVztBQUNiO0FBRUEsT0FBTyxTQUFTLGFBQWEsRUFDM0IsUUFDQSxPQUNBLGVBQ0EsV0FBVyxPQUNYLFlBT0M7Q0FDRCxNQUFNLFNBQVMsT0FBTyxlQUFlO0NBQ3JDLE1BQU0sV0FBVyxPQUFPLFdBQVc7Q0FDbkMsTUFBTSxpQkFBaUIsWUFBWTtDQUVuQyxPQUNFLHdCQUFDLFdBQUQ7RUFDRSxlQUFhLGlCQUFpQixPQUFPO0VBQ3JDLFdBQVU7WUFGWjtHQUlFLHdCQUFDLE9BQUQ7SUFBSyxXQUFVO2NBQWYsQ0FDRSx3QkFBQyxLQUFEO0tBQUcsV0FBVTtlQUFiO01BQW9DO01BQWM7TUFBSSxPQUFPO0tBQVk7Ozs7O2NBQ3hFLE9BQU8sY0FDTix3QkFBQyxLQUFEO0tBQUcsV0FBVTtLQUF5QyxPQUFPLE9BQU87ZUFDakUsT0FBTztJQUNQOzs7O2VBQ0QsSUFDRDs7Ozs7O0dBQ0wsd0JBQUMsdUJBQUQ7SUFBdUIsTUFBTSxPQUFPO0lBQU0sVUFBVSxPQUFPO0dBQVc7Ozs7O0dBQ3RFLHdCQUFDLE9BQUQ7SUFBSyxXQUFVO2NBRVg7S0FBQztLQUFRO0tBQWM7S0FBYztJQUFXLEVBQ2hELEtBQUssVUFBVTtLQUNmLE1BQU0sZUFBZSxhQUFhLFVBQVUsZ0JBQWdCLFVBQVU7S0FDdEUsTUFBTSxTQUFTLE9BQU8sV0FBVztLQUNqQyxNQUFNLGVBQWUsZUFDakIscUJBQ0E7S0FDSixPQUNFLHdCQUFDLFFBQUQ7TUFFRSxNQUFLO01BQ0wsTUFBSztNQUNMLFNBQVMsVUFBVSxTQUFTLFlBQVksU0FBUyxZQUFZO01BQzdELFdBQVU7TUFDVixPQUFPO01BQ1AsZ0JBQWM7TUFDZCxVQUFVLGtCQUFrQjtNQUM1QixlQUFlLFNBQVMsS0FBSztnQkFFNUIsY0FBYztLQUNULEdBWEQ7Ozs7WUFXQztJQUVaLENBQUM7R0FDRTs7Ozs7R0FDSixPQUFPLGVBQWUsaUJBQ3JCLHdCQUFDLEtBQUQ7SUFBRyxXQUFVO2NBQWdDO0dBQWM7Ozs7Y0FDekQ7R0FDSCxPQUFPLGVBQWUsV0FBVyxNQUFNLFFBQ3RDLHdCQUFDLEtBQUQ7SUFBRyxXQUFVO0lBQTJCLE1BQUs7Y0FBUyxNQUFNO0dBQVM7Ozs7Y0FDbkU7RUFDRzs7Ozs7O0FBRWIiLCJuYW1lcyI6W10sInNvdXJjZXMiOlsiQXBwcm92YWxDYXJkLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgeyBCdXR0b24gfSBmcm9tIFwiQC9jb21wb25lbnRzL3VpL2J1dHRvblwiO1xuaW1wb3J0IHsgUmVhZG9ubHlUb29sQXJndW1lbnRzIH0gZnJvbSBcIi4vUmVhZG9ubHlUb29sQXJndW1lbnRzXCI7XG5pbXBvcnQgdHlwZSB7XG4gIEFwcHJvdmFsQWN0aW9uLFxuICBBcHByb3ZhbERyYWZ0RGVjaXNpb24sXG4gIEFwcHJvdmFsU2NvcGVBY3Rpb24sXG59IGZyb20gXCIuL2FwcHJvdmFsSW50ZXJydXB0c1wiO1xuXG5jb25zdCBBQ1RJT05fTEFCRUxTOiBSZWNvcmQ8QXBwcm92YWxTY29wZUFjdGlvbiwgc3RyaW5nPiA9IHtcbiAgZGVueTogXCJEZW55XCIsXG4gIGFsbG93X29uY2U6IFwiQWxsb3cgb25jZVwiLFxuICBhbGxvd190YXNrOiBcIkFsbG93IGZvciB0aGlzIHRhc2tcIixcbiAgYWxsb3dfYWxsOiBcIkFsbG93IGZvciBhbGwgdGFza3NcIixcbn07XG5cbmV4cG9ydCBmdW5jdGlvbiBBcHByb3ZhbENhcmQoe1xuICBhY3Rpb24sXG4gIGRyYWZ0LFxuICBjb25uZWN0b3JOYW1lLFxuICBkaXNhYmxlZCA9IGZhbHNlLFxuICBvblNlbGVjdCxcbn06IHtcbiAgYWN0aW9uOiBBcHByb3ZhbEFjdGlvbjtcbiAgZHJhZnQ/OiBBcHByb3ZhbERyYWZ0RGVjaXNpb247XG4gIGNvbm5lY3Rvck5hbWU6IHN0cmluZztcbiAgZGlzYWJsZWQ/OiBib29sZWFuO1xuICBvblNlbGVjdChhY3Rpb246IEFwcHJvdmFsU2NvcGVBY3Rpb24pOiB2b2lkO1xufSkge1xuICBjb25zdCBzYXZpbmcgPSBkcmFmdD8uc2NvcGVXcml0ZSA9PT0gXCJzYXZpbmdfc3RvcmVcIjtcbiAgY29uc3QgcmVzZXJ2ZWQgPSBhY3Rpb24uZXZhbHVhdGlvbi5yZXNlcnZlZF9hY3Rpb247XG4gIGNvbnN0IGJ1dHRvbkRpc2FibGVkID0gZGlzYWJsZWQgfHwgc2F2aW5nO1xuXG4gIHJldHVybiAoXG4gICAgPGFydGljbGVcbiAgICAgIGRhdGEtdGVzdGlkPXtgYXBwcm92YWwtY2FyZC0ke2FjdGlvbi5pZH1gfVxuICAgICAgY2xhc3NOYW1lPVwiYm9yZGVyLWJvcmRlci83MCBiZy1iYWNrZ3JvdW5kLzk1IGZsZXggZmxleC1jb2wgZ2FwLTMgcm91bmRlZC14bCBib3JkZXIgcHgtMyBweS0zIHNoYWRvdy1zbVwiXG4gICAgPlxuICAgICAgPGRpdiBjbGFzc05hbWU9XCJtaW4tdy0wXCI+XG4gICAgICAgIDxwIGNsYXNzTmFtZT1cInRleHQtc20gZm9udC1tZWRpdW1cIj57Y29ubmVjdG9yTmFtZX0gwrcge2FjdGlvbi50b29sTmFtZX08L3A+XG4gICAgICAgIHthY3Rpb24uZGVzY3JpcHRpb24gPyAoXG4gICAgICAgICAgPHAgY2xhc3NOYW1lPVwidGV4dC1tdXRlZC1mb3JlZ3JvdW5kIHRydW5jYXRlIHRleHQteHNcIiB0aXRsZT17YWN0aW9uLmRlc2NyaXB0aW9ufT5cbiAgICAgICAgICAgIHthY3Rpb24uZGVzY3JpcHRpb259XG4gICAgICAgICAgPC9wPlxuICAgICAgICApIDogbnVsbH1cbiAgICAgIDwvZGl2PlxuICAgICAgPFJlYWRvbmx5VG9vbEFyZ3VtZW50cyBhcmdzPXthY3Rpb24uYXJnc30gdG9vbE5hbWU9e2FjdGlvbi50b29sTmFtZX0gLz5cbiAgICAgIDxkaXYgY2xhc3NOYW1lPVwiZmxleCBmbGV4LXdyYXAgZ2FwLTEuNVwiPlxuICAgICAgICB7KFxuICAgICAgICAgIFtcImRlbnlcIiwgXCJhbGxvd19vbmNlXCIsIFwiYWxsb3dfdGFza1wiLCBcImFsbG93X2FsbFwiXSBhcyBjb25zdFxuICAgICAgICApLm1hcCgoc2NvcGUpID0+IHtcbiAgICAgICAgICBjb25zdCBzY29wZUJsb2NrZWQgPSByZXNlcnZlZCAmJiAoc2NvcGUgPT09IFwiYWxsb3dfdGFza1wiIHx8IHNjb3BlID09PSBcImFsbG93X2FsbFwiKTtcbiAgICAgICAgICBjb25zdCBhY3RpdmUgPSBkcmFmdD8uYWN0aW9uID09PSBzY29wZTtcbiAgICAgICAgICBjb25zdCBibG9ja2VkVGl0bGUgPSBzY29wZUJsb2NrZWRcbiAgICAgICAgICAgID8gXCLkv53nlZnmk43kvZzkuI3og73mjojkuojku7vliqHmiJblhajlsYDmnYPpmZDjgIJcIlxuICAgICAgICAgICAgOiB1bmRlZmluZWQ7XG4gICAgICAgICAgcmV0dXJuIChcbiAgICAgICAgICAgIDxCdXR0b25cbiAgICAgICAgICAgICAga2V5PXtzY29wZX1cbiAgICAgICAgICAgICAgdHlwZT1cImJ1dHRvblwiXG4gICAgICAgICAgICAgIHNpemU9XCJzbVwiXG4gICAgICAgICAgICAgIHZhcmlhbnQ9e3Njb3BlID09PSBcImRlbnlcIiA/IFwib3V0bGluZVwiIDogYWN0aXZlID8gXCJkZWZhdWx0XCIgOiBcInNlY29uZGFyeVwifVxuICAgICAgICAgICAgICBjbGFzc05hbWU9XCJoLTcgcHgtMiB0ZXh0LXhzXCJcbiAgICAgICAgICAgICAgdGl0bGU9e2Jsb2NrZWRUaXRsZX1cbiAgICAgICAgICAgICAgYXJpYS1wcmVzc2VkPXthY3RpdmV9XG4gICAgICAgICAgICAgIGRpc2FibGVkPXtidXR0b25EaXNhYmxlZCB8fCBzY29wZUJsb2NrZWR9XG4gICAgICAgICAgICAgIG9uQ2xpY2s9eygpID0+IG9uU2VsZWN0KHNjb3BlKX1cbiAgICAgICAgICAgID5cbiAgICAgICAgICAgICAge0FDVElPTl9MQUJFTFNbc2NvcGVdfVxuICAgICAgICAgICAgPC9CdXR0b24+XG4gICAgICAgICAgKTtcbiAgICAgICAgfSl9XG4gICAgICA8L2Rpdj5cbiAgICAgIHtkcmFmdD8uc2NvcGVXcml0ZSA9PT0gXCJzYXZpbmdfc3RvcmVcIiA/IChcbiAgICAgICAgPHAgY2xhc3NOYW1lPVwidGV4dC1tdXRlZC1mb3JlZ3JvdW5kIHRleHQteHNcIj7mraPlnKjkv53lrZjlhajlsYDlt6XlhbfnrZbnlaXigKY8L3A+XG4gICAgICApIDogbnVsbH1cbiAgICAgIHtkcmFmdD8uc2NvcGVXcml0ZSA9PT0gXCJlcnJvclwiICYmIGRyYWZ0LmVycm9yID8gKFxuICAgICAgICA8cCBjbGFzc05hbWU9XCJ0ZXh0LWRlc3RydWN0aXZlIHRleHQteHNcIiByb2xlPVwiYWxlcnRcIj57ZHJhZnQuZXJyb3J9PC9wPlxuICAgICAgKSA6IG51bGx9XG4gICAgPC9hcnRpY2xlPlxuICApO1xufVxuIl19