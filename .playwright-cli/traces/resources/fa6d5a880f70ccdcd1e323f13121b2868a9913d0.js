import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { t as require_react_dom } from "/node_modules/.vite/deps/react-dom.js?v=1c84469f";
import { t as require_jsx_runtime } from "/node_modules/.vite/deps/react_jsx-runtime.js?v=1c84469f";
import { $ as attachTransformScopes, A as MessageRepository, B as BaseSubscribable, C as BaseThreadRuntimeCore, Ct as useSyncExternalStore, G as create, H as getExternalStoreMessages, I as useRuntimeAdapters, J as useAuiState, K as ThreadListItemClient$1, L as ThreadRuntimeImpl, M as fromThreadMessageLike, N as BaseAssistantRuntimeCore, O as EMPTY_QUEUE_ITEMS$1, P as AssistantRuntimeImpl, Q as normalizeEventSelector, R as resolveToolApprovalResponse, S as useExternalStoreRuntime, St as useState, W as generateId, X as useAssistantClientRef, Y as useAui, Z as useAssistantEmit, _t as useEffect, b as convertExternalMessages, bt as useMemo, c as AssistantFrameHost, ct as flushTapSync, d as tool, dt as c, et as Derived, f as createMessageQueue, ft as createContext, gt as useDebugValue, h as InMemoryThreadListAdapter, ht as useContext, it as CompositeContextProvider, j as getAutoStatus, k as ExportedMessageRepository, lt as withKey, m as useCloudThreadListAdapter, mt as useCallback, nt as ClientResource, ot as useResources, p as isMcpAppUri, pt as react_shim_exports, q as useSubscribable, r as unstable_defaultDirectiveFormatter, rt as useClientResource, st as useResource, t as createRequestHeaders, tt as AuiProvider, ut as resource, v as useRemoteThreadListRuntime, vt as useEffectEvent$1, w as DefaultThreadComposerRuntimeCore, x as useExternalMessageConverter, xt as useRef, yt as useLayoutEffect$1, z as getThreadMessageText } from "/node_modules/.vite/deps/dist-CJvs4kO3.js?v=0cbe1635";
import { O as DataStreamDecoder, S as getPartialJsonObjectMeta, a as toJSONSchema, b as asAsyncIterableStream, m as AssistantTransportDecoder, o as toPartialJSONSchema, s as toToolsJSONSchema, v as AssistantMessageAccumulator, x as getPartialJsonObjectFieldState, y as createInitialMessage } from "/node_modules/.vite/deps/dist-B7AFgo39.js?v=0cbe1635";
import { t as useShallow } from "/node_modules/.vite/deps/shallow-B61V5v2B.js?v=0cbe1635";
import { D as useCallbackRef, E as useEscapeKeydown, L as useComposedRefs, M as Slot, O as composeEventHandlers, k as Primitive$1 } from "/node_modules/.vite/deps/dist-CCZxnnao.js?v=0cbe1635";
import { A as Portal2, M as Separator2, N as Trigger, O as Content2, P as createDropdownMenuScope, _ as Root2$1, g as Portal, h as Content2$1, j as Root2, k as Item2, m as Anchor2, v as Trigger$1, y as createPopoverScope } from "/node_modules/.vite/deps/dist-888s9gSa.js?v=0cbe1635";
//#region node_modules/@assistant-ui/core/dist/react/client/DataRenderers.js
var import_react = /* @__PURE__ */ __toESM(require_react());
/**
* Registers renderers for `data` message parts.
*
* Data renderers are looked up by the part's `name` field. Use this resource
* directly for a renderer scope, or prefer {@link useAssistantDataUI} /
* {@link makeAssistantDataUI} when registering from React components.
*/
var useDataRenderers = () => {
	const $ = c(4);
	const [state, setState] = useState(_temp$76);
	let t0;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t0 = (name, render) => {
			setState((prev) => ({
				...prev,
				renderers: {
					...prev.renderers,
					[name]: [...prev.renderers[name] ?? [], render]
				}
			}));
			return () => {
				setState((prev_0) => ({
					...prev_0,
					renderers: {
						...prev_0.renderers,
						[name]: prev_0.renderers[name]?.filter((r) => r !== render) ?? []
					}
				}));
			};
		};
		$[0] = t0;
	} else t0 = $[0];
	const setDataUI = t0;
	let t1;
	if ($[1] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = (render_0) => {
			setState((prev_1) => ({
				...prev_1,
				fallbacks: [...prev_1.fallbacks, render_0]
			}));
			return () => {
				setState((prev_2) => ({
					...prev_2,
					fallbacks: prev_2.fallbacks.filter((r_0) => r_0 !== render_0)
				}));
			};
		};
		$[1] = t1;
	} else t1 = $[1];
	const setFallbackDataUI = t1;
	let t2;
	if ($[2] !== state) {
		t2 = {
			getState: () => state,
			setDataUI,
			setFallbackDataUI
		};
		$[2] = state;
		$[3] = t2;
	} else t2 = $[3];
	return t2;
};
var DataRenderers = resource(useDataRenderers);
function _temp$76() {
	return {
		renderers: {},
		fallbacks: []
	};
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/clients/model-context-client.js
var EMPTY_TOOL_NAMES = [];
var INITIAL_STATE = {
	modelName: void 0,
	toolNames: EMPTY_TOOL_NAMES
};
var toolNamesEqual = (a, b) => a === b || a.length === b.length && a.every((v, i) => v === b[i]);
var deriveState = (composite, prev) => {
	const ctx = composite.getModelContext();
	const modelName = ctx.config?.modelName;
	const keys = ctx.tools ? Object.keys(ctx.tools).sort() : EMPTY_TOOL_NAMES;
	const toolNames = keys.length ? keys : EMPTY_TOOL_NAMES;
	if (modelName === prev.modelName && toolNamesEqual(toolNames, prev.toolNames)) return prev;
	return {
		modelName,
		toolNames
	};
};
var useModelContext = () => {
	const $ = c(11);
	let t0;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t0 = new CompositeContextProvider();
		$[0] = t0;
	} else t0 = $[0];
	const composite = t0;
	let t1;
	if ($[1] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = () => deriveState(composite, INITIAL_STATE);
		$[1] = t1;
	} else t1 = $[1];
	const [state, setState] = useState(t1);
	let t2;
	let t3;
	if ($[2] === Symbol.for("react.memo_cache_sentinel")) {
		t2 = () => {
			setState((prev) => deriveState(composite, prev));
			return composite.subscribe(() => {
				setState((prev_0) => deriveState(composite, prev_0));
			});
		};
		t3 = [composite];
		$[2] = t2;
		$[3] = t3;
	} else {
		t2 = $[2];
		t3 = $[3];
	}
	useEffect(t2, t3);
	let t4;
	if ($[4] !== state) {
		t4 = () => deriveState(composite, state);
		$[4] = state;
		$[5] = t4;
	} else t4 = $[5];
	let t5;
	let t6;
	let t7;
	if ($[6] === Symbol.for("react.memo_cache_sentinel")) {
		t5 = () => composite.getModelContext();
		t6 = (callback) => composite.subscribe(callback);
		t7 = (provider) => composite.registerModelContextProvider(provider);
		$[6] = t5;
		$[7] = t6;
		$[8] = t7;
	} else {
		t5 = $[6];
		t6 = $[7];
		t7 = $[8];
	}
	let t8;
	if ($[9] !== t4) {
		t8 = {
			getState: t4,
			getModelContext: t5,
			subscribe: t6,
			register: t7
		};
		$[9] = t4;
		$[10] = t8;
	} else t8 = $[10];
	return t8;
};
var ModelContext = resource(useModelContext);
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/toolbox.js
/**
* Resolves whether a tool's UI should be presented standalone (outside the
* chain-of-thought grouping), applying the type-based defaults.
*
* An explicit `display` wins. Otherwise `human` tools default to standalone
* (they prompt the user), and every other tool defaults to inline (a trace of
* what the model is doing). MCP-app tool calls are detected separately from
* the part itself and are not resolved here.
*/
var isStandaloneToolDisplay = (tool) => {
	if (tool.display !== void 0) return tool.display === "standalone";
	return tool.type === "human";
};
var resolveToolCallText = (text, part) => {
	if (!(part.status?.type === "running" || part.status?.type === "requires-action")) {
		const value = text.complete;
		if (typeof value !== "function") return value ?? null;
		return value({
			args: part.args,
			result: part.result
		});
	}
	const value = text.running;
	if (typeof value !== "function") return value ?? null;
	return value({ args: part.args });
};
var makeToolCallTextComponent = (text) => {
	return function ToolCallTextComponent(part) {
		return resolveToolCallText(text, part);
	};
};
//#endregion
//#region node_modules/@assistant-ui/store/dist/AuiIf.js
/**
* Conditionally renders children based on a slice of assistant state.
*
* A thin wrapper around {@link useAuiState} that renders its children
* when `condition` returns `true` and unmounts them when it returns
* `false`. Keeps render logic declarative without mounting unused
* subtrees.
*
* @example
* ```tsx
* <AuiIf condition={(s) => s.thread.isRunning}>
*   <CancelButton />
* </AuiIf>
* ```
*
* @example
* ```tsx
* <AuiIf condition={(s) => s.thread.messages.length === 0}>
*   <EmptyState />
* </AuiIf>
* ```
*/
var AuiIf = (t0) => {
	const { children, condition } = t0;
	return useAuiState(condition) ? children : null;
};
AuiIf.displayName = "AuiIf";
//#endregion
//#region node_modules/@assistant-ui/store/dist/RenderChildrenWithAccessor.js
var useGetItemAccessor = (getItemState) => {
	const aui = useAui();
	const accessedRef = useRef(false);
	const currentValue = accessedRef.current ? null : getItemState(aui);
	useAuiState(() => {
		if (!accessedRef.current) return currentValue;
		return getItemState(aui);
	});
	return () => {
		accessedRef.current = true;
		return getItemState(aui);
	};
};
var EMPTY_OBJECT = Object.freeze({});
/**
* Component that sets up a lazy item accessor and memoizes propless children.
*
* For the common pattern where children returns a component without props
* (e.g. `<Foo />`), the output is memoized and not re-created on parent re-renders.
*
* @example
* ```tsx
* <RenderChildrenWithAccessor
*   getItemState={(aui) => aui.fooList().foo({ index }).getState()}
* >
*   {() => <Foo />}
* </RenderChildrenWithAccessor>
* ```
*/
function RenderChildrenWithAccessor(t0) {
	const $ = c(3);
	const { getItemState, children } = t0;
	const getItem = useGetItemAccessor(getItemState);
	let t1;
	if ($[0] !== children || $[1] !== getItem) {
		t1 = children(getItem);
		$[0] = children;
		$[1] = getItem;
		$[2] = t1;
	} else t1 = $[2];
	return useMemoizedProplessComponent(t1);
}
var useMemoizedProplessComponent = (node) => {
	const el = typeof node === "object" && node != null && "type" in node ? node : null;
	const resultType = el?.type;
	const resultKey = el?.key;
	return useMemo(() => el, [
		resultType,
		resultKey,
		typeof el?.props === "object" && el.props != null && Object.entries(el.props).length === 0 ? EMPTY_OBJECT : el?.props
	]) ?? node;
};
//#endregion
//#region node_modules/use-effect-event/dist/index.js
var context = import_react.createContext(!0);
function forbiddenInRender() {
	throw new Error("A function wrapped in useEffectEvent can't be called during rendering.");
}
var isInvalidExecutionContextForEventFunction = "use" in import_react.default ? () => {
	try {
		return import_react.use(context);
	} catch {
		return !1;
	}
} : () => !1;
function useEffectEvent(fn) {
	const ref = import_react.useRef(forbiddenInRender);
	return import_react.useInsertionEffect(() => {
		ref.current = fn;
	}, [fn]), (...args) => {
		isInvalidExecutionContextForEventFunction() && forbiddenInRender();
		const latestFn = ref.current;
		return latestFn(...args);
	};
}
//#endregion
//#region node_modules/@assistant-ui/store/dist/useAuiEvent.js
/**
* Subscribes to an assistant event for the lifetime of the component.
*
* The subscription is established on mount and re-established whenever the
* scope or event name changes. The `callback` is wrapped in an effect-event
* shim, so the latest closure is invoked on each emission — you do not
* need to memoize it.
*
* @param selector - Either a dotted event name like
*   `"thread.modelContextUpdate"` or an object `{ scope, event }`. Use
*   `scope: "*"` to subscribe at the root client and receive emissions
*   from any descendant scope, regardless of which one is in React
*   context.
* @param callback - Invoked with the event payload. The most recent
*   reference is always called. Return values are ignored, async callbacks
*   are not awaited, and the callback cannot be called during render.
*
* @example
* ```tsx
* // React to transient model-context changes.
* useAuiEvent("thread.modelContextUpdate", ({ threadId }) => {
*   analytics.track("model_context_update", { threadId });
* });
* ```
*
* @example
* ```tsx
* // React to thread switches.
* useAuiEvent("threadListItem.switchedTo", () => {
*   resetLocalState();
* });
* ```
*
* @example
* ```tsx
* // Listen from the root client rather than the current React context.
* useAuiEvent({ scope: "*", event: "thread.modelContextUpdate" }, (payload) => {
*   analytics.track("model_context_update", payload);
* });
* ```
*/
var useAuiEvent = (selector, callback) => {
	const $ = c(11);
	const aui = useAui();
	const callbackRef = useEffectEvent(callback);
	let t0;
	if ($[0] !== selector) {
		t0 = normalizeEventSelector(selector);
		$[0] = selector;
		$[1] = t0;
	} else t0 = $[1];
	const { scope, event } = t0;
	let t1;
	if ($[2] !== aui || $[3] !== callbackRef || $[4] !== event || $[5] !== scope) {
		t1 = () => aui.on({
			scope,
			event
		}, callbackRef);
		$[2] = aui;
		$[3] = callbackRef;
		$[4] = event;
		$[5] = scope;
		$[6] = t1;
	} else t1 = $[6];
	let t2;
	if ($[7] !== aui || $[8] !== event || $[9] !== scope) {
		t2 = [
			aui,
			scope,
			event
		];
		$[7] = aui;
		$[8] = event;
		$[9] = scope;
		$[10] = t2;
	} else t2 = $[10];
	useEffect(t1, t2);
};
//#endregion
//#region node_modules/@assistant-ui/store/dist/useClientLookup.js
var getElementKey = (el) => {
	if (el.key === void 0) throw new Error("useClientLookup: Element has no key");
	return el.key;
};
function useClientLookup(elements) {
	const $ = c(15);
	let t0;
	if ($[0] !== elements) {
		t0 = elements.map(_temp$75);
		$[0] = elements;
		$[1] = t0;
	} else t0 = $[1];
	const resources = useResources(t0);
	let t1;
	if ($[2] !== resources) {
		t1 = Object.keys(resources);
		$[2] = resources;
		$[3] = t1;
	} else t1 = $[3];
	const keys = t1;
	let t2;
	if ($[4] !== resources) {
		t2 = resources.reduce(_temp2$23, {});
		$[4] = resources;
		$[5] = t2;
	} else t2 = $[5];
	const keyToIndex = t2;
	let t3;
	if ($[6] !== resources) {
		t3 = resources.map(_temp3$12);
		$[6] = resources;
		$[7] = t3;
	} else t3 = $[7];
	const state = t3;
	let t4;
	if ($[8] !== keyToIndex || $[9] !== keys || $[10] !== resources) {
		t4 = (lookup) => {
			if ("index" in lookup) {
				if (lookup.index < 0 || lookup.index >= keys.length) throw new Error(`useClientLookup: Index ${lookup.index} out of bounds (length: ${keys.length})`);
				return resources[lookup.index].methods;
			}
			const index_0 = keyToIndex[lookup.key];
			if (index_0 === void 0) throw new Error(`useClientLookup: Key "${lookup.key}" not found`);
			return resources[index_0].methods;
		};
		$[8] = keyToIndex;
		$[9] = keys;
		$[10] = resources;
		$[11] = t4;
	} else t4 = $[11];
	let t5;
	if ($[12] !== state || $[13] !== t4) {
		t5 = {
			state,
			get: t4
		};
		$[12] = state;
		$[13] = t4;
		$[14] = t5;
	} else t5 = $[14];
	return t5;
}
function _temp3$12(r) {
	return r.state;
}
function _temp2$23(acc, resource, index) {
	acc[resource.key] = index;
	return acc;
}
function _temp$75(el) {
	return withKey(getElementKey(el), ClientResource(el), el.deps);
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/client/Tools.js
/**
* Registers tools with model context and installs tool-call renderers.
*
* Mount this resource near an assistant subtree when you want to expose a
* group of tools declaratively. Tool definitions are registered with model
* context, while each tool renderer is registered with the tools scope for
* message rendering.
*/
var useTools = (t0) => {
	const $ = c(15);
	const { toolkit, mcpApp } = t0;
	let t1;
	if ($[0] !== mcpApp) {
		t1 = mcpApp ? [withKey("mcpApp", mcpApp)] : [];
		$[0] = mcpApp;
		$[1] = t1;
	} else t1 = $[1];
	const mcpAppOutput = useResources(t1)[0];
	const [toolUIs, setToolUIs] = useState(_temp$74);
	let t2;
	if ($[2] !== toolUIs) {
		t2 = Object.fromEntries(Object.entries(toolUIs).map(_temp3$11));
		$[2] = toolUIs;
		$[3] = t2;
	} else t2 = $[3];
	let t3;
	if ($[4] !== mcpAppOutput || $[5] !== t2 || $[6] !== toolUIs) {
		t3 = {
			toolUIs,
			mcpApp: mcpAppOutput,
			tools: t2
		};
		$[4] = mcpAppOutput;
		$[5] = t2;
		$[6] = toolUIs;
		$[7] = t3;
	} else t3 = $[7];
	const state = t3;
	const clientRef = useAssistantClientRef();
	let t4;
	if ($[8] === Symbol.for("react.memo_cache_sentinel")) {
		t4 = (toolName, render, options) => {
			const registration = {
				render,
				standalone: options?.standalone ?? false
			};
			setToolUIs((prev) => ({
				...prev,
				[toolName]: [...prev[toolName] ?? [], registration]
			}));
			return () => {
				setToolUIs((prev_0) => {
					const next = prev_0[toolName]?.filter((r_0) => r_0 !== registration) ?? [];
					if (next.length > 0) return {
						...prev_0,
						[toolName]: next
					};
					const rest = { ...prev_0 };
					delete rest[toolName];
					return rest;
				});
			};
		};
		$[8] = t4;
	} else t4 = $[8];
	const setToolUI = t4;
	let t5;
	let t6;
	if ($[9] !== clientRef || $[10] !== toolkit) {
		t5 = () => {
			if (!toolkit) return;
			const unsubscribes = [];
			for (const [toolName_0, tool] of Object.entries(toolkit)) {
				const toolRender = "render" in tool ? tool.render : void 0;
				const toolRenderText = "renderText" in tool ? tool.renderText : void 0;
				const render_0 = toolRender ?? (toolRenderText ? makeToolCallTextComponent(toolRenderText) : void 0);
				if (render_0) unsubscribes.push(setToolUI(toolName_0, render_0, { standalone: isStandaloneToolDisplay(tool) }));
			}
			const toolsWithoutRender = Object.entries(toolkit).reduce(_temp4$9, {});
			unsubscribes.push(clientRef.current.modelContext().register({ getModelContext: () => ({ tools: toolsWithoutRender }) }));
			return () => {
				unsubscribes.forEach(_temp5$7);
			};
		};
		t6 = [
			toolkit,
			setToolUI,
			clientRef
		];
		$[9] = clientRef;
		$[10] = toolkit;
		$[11] = t5;
		$[12] = t6;
	} else {
		t5 = $[11];
		t6 = $[12];
	}
	useEffect(t5, t6);
	let t7;
	if ($[13] !== state) {
		t7 = {
			getState: () => state,
			setToolUI
		};
		$[13] = state;
		$[14] = t7;
	} else t7 = $[14];
	return t7;
};
var Tools = resource(useTools);
attachTransformScopes(useTools, (scopes, parent) => {
	if (!scopes.modelContext && parent.modelContext.source === null) scopes.modelContext = ModelContext();
});
function _temp$74() {
	return {};
}
function _temp2$22(r) {
	return r.render;
}
function _temp3$11(t0) {
	const [name, regs] = t0;
	return [name, regs.map(_temp2$22)];
}
function _temp4$9(acc, t0) {
	const [name_0, tool_0] = t0;
	if (tool_0.type === "mcp") return acc;
	const { display: _display, render: _render, renderText: _renderText, ...rest_0 } = tool_0;
	acc[name_0] = rest_0;
	return acc;
}
function _temp5$7(fn) {
	return fn();
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/runtime-clients/attachment-runtime-client.js
var useAttachmentRuntimeClient = (t0) => {
	const $ = c(8);
	const { runtime } = t0;
	const state = useSubscribable(runtime);
	let t1;
	if ($[0] !== state) {
		t1 = () => state;
		$[0] = state;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== runtime) {
		t2 = () => runtime;
		$[2] = runtime;
		$[3] = t2;
	} else t2 = $[3];
	let t3;
	if ($[4] !== runtime.remove || $[5] !== t1 || $[6] !== t2) {
		t3 = {
			getState: t1,
			remove: runtime.remove,
			__internal_getRuntime: t2
		};
		$[4] = runtime.remove;
		$[5] = t1;
		$[6] = t2;
		$[7] = t3;
	} else t3 = $[7];
	return t3;
};
var AttachmentRuntimeClient = resource(useAttachmentRuntimeClient);
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/runtime-clients/composer-runtime-client.js
var useComposerAttachmentClientByIndex = (t0) => {
	const $ = c(5);
	const { runtime, index } = t0;
	let t1;
	if ($[0] !== index || $[1] !== runtime) {
		t1 = runtime.getAttachmentByIndex(index);
		$[0] = index;
		$[1] = runtime;
		$[2] = t1;
	} else t1 = $[2];
	const attachmentRuntime = t1;
	let t2;
	if ($[3] !== attachmentRuntime) {
		t2 = AttachmentRuntimeClient({ runtime: attachmentRuntime });
		$[3] = attachmentRuntime;
		$[4] = t2;
	} else t2 = $[4];
	return useResource(t2);
};
var ComposerAttachmentClientByIndex = resource(useComposerAttachmentClientByIndex);
var useQueueItemClient$1 = ({ item, onSteer, onRemove }) => {
	return {
		getState: () => item,
		steer: onSteer,
		remove: onRemove
	};
};
var QueueItemClient$1 = resource(useQueueItemClient$1);
var useComposerClient = (t0) => {
	const $ = c(55);
	const { threadIdRef, messageIdRef, runtime } = t0;
	const runtimeState = useSubscribable(runtime);
	const emit = useAssistantEmit();
	let t1;
	let t2;
	if ($[0] !== emit || $[1] !== messageIdRef || $[2] !== runtime || $[3] !== threadIdRef) {
		t1 = () => {
			const unsubscribers = [];
			for (const event of ["send", "attachmentAdd"]) {
				const unsubscribe = runtime.unstable_on(event, () => {
					emit(`composer.${event}`, {
						threadId: threadIdRef.current,
						...messageIdRef && { messageId: messageIdRef.current }
					});
				});
				unsubscribers.push(unsubscribe);
			}
			unsubscribers.push(runtime.unstable_on("attachmentAddError", (payload) => {
				emit("composer.attachmentAddError", {
					threadId: threadIdRef.current,
					...messageIdRef && { messageId: messageIdRef.current },
					...payload.attachmentId && { attachmentId: payload.attachmentId },
					reason: payload.reason,
					message: payload.message
				});
			}));
			return () => {
				for (const unsub of unsubscribers) unsub();
			};
		};
		t2 = [
			runtime,
			emit,
			threadIdRef,
			messageIdRef
		];
		$[0] = emit;
		$[1] = messageIdRef;
		$[2] = runtime;
		$[3] = threadIdRef;
		$[4] = t1;
		$[5] = t2;
	} else {
		t1 = $[4];
		t2 = $[5];
	}
	useEffect(t1, t2);
	let t3;
	if ($[6] !== runtime || $[7] !== runtimeState.attachments) {
		let t4;
		if ($[9] !== runtime) {
			t4 = (attachment, idx) => withKey(attachment.id, ComposerAttachmentClientByIndex({
				runtime,
				index: idx
			}), [runtime, idx]);
			$[9] = runtime;
			$[10] = t4;
		} else t4 = $[10];
		t3 = runtimeState.attachments.map(t4);
		$[6] = runtime;
		$[7] = runtimeState.attachments;
		$[8] = t3;
	} else t3 = $[8];
	const attachments = useClientLookup(t3);
	const queue = runtimeState.queue;
	let t4;
	if ($[11] !== queue || $[12] !== runtime) {
		let t5;
		if ($[14] !== runtime) {
			t5 = (item) => withKey(item.id, QueueItemClient$1({
				item,
				onSteer: () => runtime.steerQueueItem(item.id),
				onRemove: () => runtime.removeQueueItem(item.id)
			}));
			$[14] = runtime;
			$[15] = t5;
		} else t5 = $[15];
		t4 = queue.map(t5);
		$[11] = queue;
		$[12] = runtime;
		$[13] = t4;
	} else t4 = $[13];
	const queueItems = useClientLookup(t4);
	const t5 = runtimeState.type ?? "thread";
	let t6;
	if ($[16] !== attachments.state || $[17] !== queue || $[18] !== runtimeState.attachmentAccept || $[19] !== runtimeState.canCancel || $[20] !== runtimeState.canSend || $[21] !== runtimeState.dictation || $[22] !== runtimeState.isEditing || $[23] !== runtimeState.isEmpty || $[24] !== runtimeState.quote || $[25] !== runtimeState.role || $[26] !== runtimeState.runConfig || $[27] !== runtimeState.text || $[28] !== t5) {
		t6 = {
			text: runtimeState.text,
			role: runtimeState.role,
			attachments: attachments.state,
			runConfig: runtimeState.runConfig,
			isEditing: runtimeState.isEditing,
			canCancel: runtimeState.canCancel,
			canSend: runtimeState.canSend,
			attachmentAccept: runtimeState.attachmentAccept,
			isEmpty: runtimeState.isEmpty,
			type: t5,
			dictation: runtimeState.dictation,
			quote: runtimeState.quote,
			queue
		};
		$[16] = attachments.state;
		$[17] = queue;
		$[18] = runtimeState.attachmentAccept;
		$[19] = runtimeState.canCancel;
		$[20] = runtimeState.canSend;
		$[21] = runtimeState.dictation;
		$[22] = runtimeState.isEditing;
		$[23] = runtimeState.isEmpty;
		$[24] = runtimeState.quote;
		$[25] = runtimeState.role;
		$[26] = runtimeState.runConfig;
		$[27] = runtimeState.text;
		$[28] = t5;
		$[29] = t6;
	} else t6 = $[29];
	const state = t6;
	let t7;
	if ($[30] !== state) {
		t7 = () => state;
		$[30] = state;
		$[31] = t7;
	} else t7 = $[31];
	const t8 = runtime.beginEdit ?? _temp$73;
	let t9;
	if ($[32] !== attachments) {
		t9 = (selector) => {
			if ("id" in selector) return attachments.get({ key: selector.id });
			else return attachments.get(selector);
		};
		$[32] = attachments;
		$[33] = t9;
	} else t9 = $[33];
	let t10;
	if ($[34] !== queueItems) {
		t10 = (selector_0) => queueItems.get(selector_0);
		$[34] = queueItems;
		$[35] = t10;
	} else t10 = $[35];
	let t11;
	if ($[36] !== runtime) {
		t11 = () => runtime;
		$[36] = runtime;
		$[37] = t11;
	} else t11 = $[37];
	let t12;
	if ($[38] !== runtime.addAttachment || $[39] !== runtime.cancel || $[40] !== runtime.clearAttachments || $[41] !== runtime.reset || $[42] !== runtime.send || $[43] !== runtime.setQuote || $[44] !== runtime.setRole || $[45] !== runtime.setRunConfig || $[46] !== runtime.setText || $[47] !== runtime.startDictation || $[48] !== runtime.stopDictation || $[49] !== t10 || $[50] !== t11 || $[51] !== t7 || $[52] !== t8 || $[53] !== t9) {
		t12 = {
			getState: t7,
			setText: runtime.setText,
			setRole: runtime.setRole,
			setRunConfig: runtime.setRunConfig,
			addAttachment: runtime.addAttachment,
			reset: runtime.reset,
			clearAttachments: runtime.clearAttachments,
			send: runtime.send,
			cancel: runtime.cancel,
			beginEdit: t8,
			startDictation: runtime.startDictation,
			stopDictation: runtime.stopDictation,
			setQuote: runtime.setQuote,
			attachment: t9,
			queueItem: t10,
			__internal_getRuntime: t11
		};
		$[38] = runtime.addAttachment;
		$[39] = runtime.cancel;
		$[40] = runtime.clearAttachments;
		$[41] = runtime.reset;
		$[42] = runtime.send;
		$[43] = runtime.setQuote;
		$[44] = runtime.setRole;
		$[45] = runtime.setRunConfig;
		$[46] = runtime.setText;
		$[47] = runtime.startDictation;
		$[48] = runtime.stopDictation;
		$[49] = t10;
		$[50] = t11;
		$[51] = t7;
		$[52] = t8;
		$[53] = t9;
		$[54] = t12;
	} else t12 = $[54];
	return t12;
};
var ComposerClient = resource(useComposerClient);
function _temp$73() {
	throw new Error("beginEdit is not supported in this runtime");
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/runtime-clients/liveRef.js
var liveRef = (get) => ({ get current() {
	return get();
} });
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/runtime-clients/message-part-runtime-client.js
var useMessagePartClient = (t0) => {
	const $ = c(13);
	const { runtime } = t0;
	const state = useSubscribable(runtime);
	let t1;
	if ($[0] !== state) {
		t1 = () => state;
		$[0] = state;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	let t3;
	let t4;
	let t5;
	if ($[2] !== runtime) {
		t2 = (result) => runtime.addToolResult(result);
		t3 = (payload) => runtime.resumeToolCall(payload);
		t4 = (response) => runtime.respondToToolApproval(response);
		t5 = () => runtime;
		$[2] = runtime;
		$[3] = t2;
		$[4] = t3;
		$[5] = t4;
		$[6] = t5;
	} else {
		t2 = $[3];
		t3 = $[4];
		t4 = $[5];
		t5 = $[6];
	}
	let t6;
	if ($[7] !== t1 || $[8] !== t2 || $[9] !== t3 || $[10] !== t4 || $[11] !== t5) {
		t6 = {
			getState: t1,
			addToolResult: t2,
			resumeToolCall: t3,
			respondToToolApproval: t4,
			__internal_getRuntime: t5
		};
		$[7] = t1;
		$[8] = t2;
		$[9] = t3;
		$[10] = t4;
		$[11] = t5;
		$[12] = t6;
	} else t6 = $[12];
	return t6;
};
var MessagePartClient = resource(useMessagePartClient);
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/runtime-clients/message-runtime-client.js
var useMessageAttachmentClientByIndex = (t0) => {
	const $ = c(5);
	const { runtime, index } = t0;
	let t1;
	if ($[0] !== index || $[1] !== runtime) {
		t1 = runtime.getAttachmentByIndex(index);
		$[0] = index;
		$[1] = runtime;
		$[2] = t1;
	} else t1 = $[2];
	const attachmentRuntime = t1;
	let t2;
	if ($[3] !== attachmentRuntime) {
		t2 = AttachmentRuntimeClient({ runtime: attachmentRuntime });
		$[3] = attachmentRuntime;
		$[4] = t2;
	} else t2 = $[4];
	return useResource(t2);
};
var MessageAttachmentClientByIndex = resource(useMessageAttachmentClientByIndex);
var useMessagePartByIndex = (t0) => {
	const $ = c(5);
	const { runtime, index } = t0;
	let t1;
	if ($[0] !== index || $[1] !== runtime) {
		t1 = runtime.getMessagePartByIndex(index);
		$[0] = index;
		$[1] = runtime;
		$[2] = t1;
	} else t1 = $[2];
	const partRuntime = t1;
	let t2;
	if ($[3] !== partRuntime) {
		t2 = MessagePartClient({ runtime: partRuntime });
		$[3] = partRuntime;
		$[4] = t2;
	} else t2 = $[4];
	return useResource(t2);
};
var MessagePartByIndex = resource(useMessagePartByIndex);
var useMessageClient$1 = (t0) => {
	const $ = c(55);
	const { runtime, threadIdRef } = t0;
	const runtimeState = useSubscribable(runtime);
	const [isCopiedState, setIsCopied] = useState(false);
	const [isHoveringState, setIsHovering] = useState(false);
	let t1;
	if ($[0] !== runtime) {
		t1 = liveRef(() => runtime.getState().id);
		$[0] = runtime;
		$[1] = t1;
	} else t1 = $[1];
	const messageIdRef = t1;
	let t2;
	if ($[2] !== messageIdRef || $[3] !== runtime.composer || $[4] !== threadIdRef) {
		t2 = ComposerClient({
			runtime: runtime.composer,
			threadIdRef,
			messageIdRef
		});
		$[2] = messageIdRef;
		$[3] = runtime.composer;
		$[4] = threadIdRef;
		$[5] = t2;
	} else t2 = $[5];
	const composer = useClientResource(t2);
	let t3;
	if ($[6] !== runtime || $[7] !== runtimeState.content) {
		let t4;
		if ($[9] !== runtime) {
			t4 = (part, idx) => withKey("toolCallId" in part && part.toolCallId != null ? `toolCallId-${part.toolCallId}` : `index-${idx}`, MessagePartByIndex({
				runtime,
				index: idx
			}), [runtime, idx]);
			$[9] = runtime;
			$[10] = t4;
		} else t4 = $[10];
		t3 = runtimeState.content.map(t4);
		$[6] = runtime;
		$[7] = runtimeState.content;
		$[8] = t3;
	} else t3 = $[8];
	const parts = useClientLookup(t3);
	let t4;
	if ($[11] !== runtimeState.attachments) {
		t4 = runtimeState.attachments ?? [];
		$[11] = runtimeState.attachments;
		$[12] = t4;
	} else t4 = $[12];
	let t5;
	if ($[13] !== runtime || $[14] !== t4) {
		let t6;
		if ($[16] !== runtime) {
			t6 = (attachment, idx_0) => withKey(attachment.id, MessageAttachmentClientByIndex({
				runtime,
				index: idx_0
			}), [runtime, idx_0]);
			$[16] = runtime;
			$[17] = t6;
		} else t6 = $[17];
		t5 = t4.map(t6);
		$[13] = runtime;
		$[14] = t4;
		$[15] = t5;
	} else t5 = $[15];
	const attachments = useClientLookup(t5);
	const t6 = runtimeState;
	let t7;
	if ($[18] !== composer.state || $[19] !== isCopiedState || $[20] !== isHoveringState || $[21] !== parts.state || $[22] !== t6) {
		t7 = {
			...t6,
			parts: parts.state,
			composer: composer.state,
			isCopied: isCopiedState,
			isHovering: isHoveringState
		};
		$[18] = composer.state;
		$[19] = isCopiedState;
		$[20] = isHoveringState;
		$[21] = parts.state;
		$[22] = t6;
		$[23] = t7;
	} else t7 = $[23];
	const state = t7;
	let t8;
	if ($[24] !== state) {
		t8 = () => state;
		$[24] = state;
		$[25] = t8;
	} else t8 = $[25];
	let t9;
	if ($[26] !== composer.methods) {
		t9 = () => composer.methods;
		$[26] = composer.methods;
		$[27] = t9;
	} else t9 = $[27];
	let t10;
	let t11;
	let t12;
	let t13;
	let t14;
	let t15;
	let t16;
	if ($[28] !== runtime) {
		t10 = () => runtime.delete();
		t11 = (config) => runtime.reload(config);
		t12 = () => runtime.speak();
		t13 = () => runtime.stopSpeaking();
		t14 = (feedback) => runtime.submitFeedback(feedback);
		t15 = (options) => runtime.switchToBranch(options);
		t16 = () => runtime.unstable_getCopyText();
		$[28] = runtime;
		$[29] = t10;
		$[30] = t11;
		$[31] = t12;
		$[32] = t13;
		$[33] = t14;
		$[34] = t15;
		$[35] = t16;
	} else {
		t10 = $[29];
		t11 = $[30];
		t12 = $[31];
		t13 = $[32];
		t14 = $[33];
		t15 = $[34];
		t16 = $[35];
	}
	let t17;
	if ($[36] !== parts) {
		t17 = (selector) => {
			if ("index" in selector) return parts.get({ index: selector.index });
			else return parts.get({ key: `toolCallId-${selector.toolCallId}` });
		};
		$[36] = parts;
		$[37] = t17;
	} else t17 = $[37];
	let t18;
	if ($[38] !== attachments) {
		t18 = (selector_0) => {
			if ("id" in selector_0) return attachments.get({ key: selector_0.id });
			else return attachments.get(selector_0);
		};
		$[38] = attachments;
		$[39] = t18;
	} else t18 = $[39];
	let t19;
	if ($[40] !== runtime) {
		t19 = () => runtime;
		$[40] = runtime;
		$[41] = t19;
	} else t19 = $[41];
	let t20;
	if ($[42] !== t10 || $[43] !== t11 || $[44] !== t12 || $[45] !== t13 || $[46] !== t14 || $[47] !== t15 || $[48] !== t16 || $[49] !== t17 || $[50] !== t18 || $[51] !== t19 || $[52] !== t8 || $[53] !== t9) {
		t20 = {
			getState: t8,
			composer: t9,
			delete: t10,
			reload: t11,
			speak: t12,
			stopSpeaking: t13,
			submitFeedback: t14,
			switchToBranch: t15,
			getCopyText: t16,
			part: t17,
			attachment: t18,
			setIsCopied,
			setIsHovering,
			__internal_getRuntime: t19
		};
		$[42] = t10;
		$[43] = t11;
		$[44] = t12;
		$[45] = t13;
		$[46] = t14;
		$[47] = t15;
		$[48] = t16;
		$[49] = t17;
		$[50] = t18;
		$[51] = t19;
		$[52] = t8;
		$[53] = t9;
		$[54] = t20;
	} else t20 = $[54];
	return t20;
};
var MessageClient$1 = resource(useMessageClient$1);
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/runtime-clients/thread-runtime-client.js
var useMessageClientById = (t0) => {
	const $ = c(6);
	const { runtime, id, threadIdRef } = t0;
	let t1;
	if ($[0] !== id || $[1] !== runtime) {
		t1 = runtime.getMessageById(id);
		$[0] = id;
		$[1] = runtime;
		$[2] = t1;
	} else t1 = $[2];
	const messageRuntime = t1;
	let t2;
	if ($[3] !== messageRuntime || $[4] !== threadIdRef) {
		t2 = MessageClient$1({
			runtime: messageRuntime,
			threadIdRef
		});
		$[3] = messageRuntime;
		$[4] = threadIdRef;
		$[5] = t2;
	} else t2 = $[5];
	return useResource(t2);
};
var MessageClientById = resource(useMessageClientById);
var useThreadClient = (t0) => {
	const $ = c(58);
	const { runtime } = t0;
	const runtimeState = useSubscribable(runtime);
	const emit = useAssistantEmit();
	let t1;
	let t2;
	if ($[0] !== emit || $[1] !== runtime) {
		t1 = () => {
			const unsubscribers = [];
			for (const event of [
				"runStart",
				"runEnd",
				"initialize",
				"modelContextUpdate"
			]) {
				const unsubscribe = runtime.unstable_on(event, () => {
					const threadId = runtime.getState()?.threadId || "unknown";
					emit(`thread.${event}`, { threadId });
				});
				unsubscribers.push(unsubscribe);
			}
			return () => {
				for (const unsub of unsubscribers) unsub();
			};
		};
		t2 = [runtime, emit];
		$[0] = emit;
		$[1] = runtime;
		$[2] = t1;
		$[3] = t2;
	} else {
		t1 = $[2];
		t2 = $[3];
	}
	useEffect(t1, t2);
	let t3;
	if ($[4] !== runtime) {
		t3 = liveRef(() => runtime.getState().threadId);
		$[4] = runtime;
		$[5] = t3;
	} else t3 = $[5];
	const threadIdRef = t3;
	let t4;
	if ($[6] !== runtime.composer || $[7] !== threadIdRef) {
		t4 = ComposerClient({
			runtime: runtime.composer,
			threadIdRef
		});
		$[6] = runtime.composer;
		$[7] = threadIdRef;
		$[8] = t4;
	} else t4 = $[8];
	const composer = useClientResource(t4);
	let t5;
	if ($[9] !== runtime || $[10] !== runtimeState.messages || $[11] !== threadIdRef) {
		let t6;
		if ($[13] !== runtime || $[14] !== threadIdRef) {
			t6 = (m) => withKey(m.id, MessageClientById({
				runtime,
				id: m.id,
				threadIdRef
			}), [
				runtime,
				m.id,
				threadIdRef
			]);
			$[13] = runtime;
			$[14] = threadIdRef;
			$[15] = t6;
		} else t6 = $[15];
		t5 = runtimeState.messages.map(t6);
		$[9] = runtime;
		$[10] = runtimeState.messages;
		$[11] = threadIdRef;
		$[12] = t5;
	} else t5 = $[12];
	const messages = useClientLookup(t5);
	const t6 = messages.state.length === 0 && !runtimeState.isLoading;
	let t7;
	if ($[16] !== composer.state || $[17] !== messages.state || $[18] !== runtimeState.capabilities || $[19] !== runtimeState.extras || $[20] !== runtimeState.isDisabled || $[21] !== runtimeState.isLoading || $[22] !== runtimeState.isRunning || $[23] !== runtimeState.speech || $[24] !== runtimeState.state || $[25] !== runtimeState.suggestions || $[26] !== runtimeState.voice || $[27] !== t6) {
		t7 = {
			isEmpty: t6,
			isDisabled: runtimeState.isDisabled,
			isLoading: runtimeState.isLoading,
			isRunning: runtimeState.isRunning,
			capabilities: runtimeState.capabilities,
			state: runtimeState.state,
			suggestions: runtimeState.suggestions,
			extras: runtimeState.extras,
			speech: runtimeState.speech,
			voice: runtimeState.voice,
			composer: composer.state,
			messages: messages.state
		};
		$[16] = composer.state;
		$[17] = messages.state;
		$[18] = runtimeState.capabilities;
		$[19] = runtimeState.extras;
		$[20] = runtimeState.isDisabled;
		$[21] = runtimeState.isLoading;
		$[22] = runtimeState.isRunning;
		$[23] = runtimeState.speech;
		$[24] = runtimeState.state;
		$[25] = runtimeState.suggestions;
		$[26] = runtimeState.voice;
		$[27] = t6;
		$[28] = t7;
	} else t7 = $[28];
	const state = t7;
	let t8;
	if ($[29] !== state) {
		t8 = () => state;
		$[29] = state;
		$[30] = t8;
	} else t8 = $[30];
	let t9;
	if ($[31] !== composer.methods) {
		t9 = () => composer.methods;
		$[31] = composer.methods;
		$[32] = t9;
	} else t9 = $[32];
	let t10;
	if ($[33] !== messages) {
		t10 = (selector) => {
			if ("id" in selector) return messages.get({ key: selector.id });
			else return messages.get(selector);
		};
		$[33] = messages;
		$[34] = t10;
	} else t10 = $[34];
	let t11;
	if ($[35] !== runtime) {
		t11 = () => runtime;
		$[35] = runtime;
		$[36] = t11;
	} else t11 = $[36];
	let t12;
	if ($[37] !== runtime.append || $[38] !== runtime.cancelRun || $[39] !== runtime.connectVoice || $[40] !== runtime.deleteMessage || $[41] !== runtime.disconnectVoice || $[42] !== runtime.export || $[43] !== runtime.getModelContext || $[44] !== runtime.getVoiceVolume || $[45] !== runtime.import || $[46] !== runtime.muteVoice || $[47] !== runtime.reset || $[48] !== runtime.resumeRun || $[49] !== runtime.startRun || $[50] !== runtime.stopSpeaking || $[51] !== runtime.subscribeVoiceVolume || $[52] !== runtime.unmuteVoice || $[53] !== t10 || $[54] !== t11 || $[55] !== t8 || $[56] !== t9) {
		t12 = {
			getState: t8,
			composer: t9,
			append: runtime.append,
			deleteMessage: runtime.deleteMessage,
			startRun: runtime.startRun,
			resumeRun: runtime.resumeRun,
			cancelRun: runtime.cancelRun,
			getModelContext: runtime.getModelContext,
			export: runtime.export,
			import: runtime.import,
			reset: runtime.reset,
			stopSpeaking: runtime.stopSpeaking,
			connectVoice: runtime.connectVoice,
			disconnectVoice: runtime.disconnectVoice,
			getVoiceVolume: runtime.getVoiceVolume,
			subscribeVoiceVolume: runtime.subscribeVoiceVolume,
			muteVoice: runtime.muteVoice,
			unmuteVoice: runtime.unmuteVoice,
			message: t10,
			__internal_getRuntime: t11
		};
		$[37] = runtime.append;
		$[38] = runtime.cancelRun;
		$[39] = runtime.connectVoice;
		$[40] = runtime.deleteMessage;
		$[41] = runtime.disconnectVoice;
		$[42] = runtime.export;
		$[43] = runtime.getModelContext;
		$[44] = runtime.getVoiceVolume;
		$[45] = runtime.import;
		$[46] = runtime.muteVoice;
		$[47] = runtime.reset;
		$[48] = runtime.resumeRun;
		$[49] = runtime.startRun;
		$[50] = runtime.stopSpeaking;
		$[51] = runtime.subscribeVoiceVolume;
		$[52] = runtime.unmuteVoice;
		$[53] = t10;
		$[54] = t11;
		$[55] = t8;
		$[56] = t9;
		$[57] = t12;
	} else t12 = $[57];
	return t12;
};
var ThreadClient = resource(useThreadClient);
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/runtime-clients/thread-list-runtime-client.js
var useThreadListItemClientById = (t0) => {
	const $ = c(5);
	const { runtime, id } = t0;
	let t1;
	if ($[0] !== id || $[1] !== runtime) {
		t1 = runtime.getItemById(id);
		$[0] = id;
		$[1] = runtime;
		$[2] = t1;
	} else t1 = $[2];
	const threadListItemRuntime = t1;
	let t2;
	if ($[3] !== threadListItemRuntime) {
		t2 = ThreadListItemClient$1({ runtime: threadListItemRuntime });
		$[3] = threadListItemRuntime;
		$[4] = t2;
	} else t2 = $[4];
	return useResource(t2);
};
var ThreadListItemClientById = resource(useThreadListItemClientById);
var useThreadListClient = (t0) => {
	const $ = c(40);
	const { runtime, __internal_assistantRuntime } = t0;
	const runtimeState = useSubscribable(runtime);
	let t1;
	if ($[0] !== runtime.main) {
		t1 = ThreadClient({ runtime: runtime.main });
		$[0] = runtime.main;
		$[1] = t1;
	} else t1 = $[1];
	const main = useClientResource(t1);
	let t2;
	if ($[2] !== runtime || $[3] !== runtimeState.threadItems) {
		t2 = Object.keys(runtimeState.threadItems).map((id) => withKey(id, ThreadListItemClientById({
			runtime,
			id
		}), [runtime, id]));
		$[2] = runtime;
		$[3] = runtimeState.threadItems;
		$[4] = t2;
	} else t2 = $[4];
	const threadItems = useClientLookup(t2);
	const t3 = runtimeState.newThreadId ?? null;
	let t4;
	if ($[5] !== main.state || $[6] !== runtimeState.archivedThreadIds || $[7] !== runtimeState.hasMore || $[8] !== runtimeState.isLoading || $[9] !== runtimeState.isLoadingMore || $[10] !== runtimeState.mainThreadId || $[11] !== runtimeState.threadIds || $[12] !== t3 || $[13] !== threadItems.state) {
		t4 = {
			mainThreadId: runtimeState.mainThreadId,
			newThreadId: t3,
			isLoading: runtimeState.isLoading,
			isLoadingMore: runtimeState.isLoadingMore,
			hasMore: runtimeState.hasMore,
			threadIds: runtimeState.threadIds,
			archivedThreadIds: runtimeState.archivedThreadIds,
			threadItems: threadItems.state,
			main: main.state
		};
		$[5] = main.state;
		$[6] = runtimeState.archivedThreadIds;
		$[7] = runtimeState.hasMore;
		$[8] = runtimeState.isLoading;
		$[9] = runtimeState.isLoadingMore;
		$[10] = runtimeState.mainThreadId;
		$[11] = runtimeState.threadIds;
		$[12] = t3;
		$[13] = threadItems.state;
		$[14] = t4;
	} else t4 = $[14];
	const state = t4;
	let t5;
	if ($[15] !== state) {
		t5 = () => state;
		$[15] = state;
		$[16] = t5;
	} else t5 = $[16];
	let t6;
	if ($[17] !== main.methods) {
		t6 = () => main.methods;
		$[17] = main.methods;
		$[18] = t6;
	} else t6 = $[18];
	let t7;
	if ($[19] !== state || $[20] !== threadItems) {
		t7 = (threadIdOrOptions) => {
			if (threadIdOrOptions === "main") return threadItems.get({ key: state.mainThreadId });
			if ("id" in threadIdOrOptions) return threadItems.get({ key: threadIdOrOptions.id });
			const { index, archived: t8 } = threadIdOrOptions;
			const id_0 = (t8 === void 0 ? false : t8) ? state.archivedThreadIds[index] : state.threadIds[index];
			return threadItems.get({ key: id_0 });
		};
		$[19] = state;
		$[20] = threadItems;
		$[21] = t7;
	} else t7 = $[21];
	let t10;
	let t11;
	let t12;
	let t8;
	let t9;
	if ($[22] !== runtime) {
		t8 = async (threadId, options) => {
			await runtime.switchToThread(threadId, options);
		};
		t9 = async () => {
			await runtime.switchToNewThread();
		};
		t10 = () => runtime.getLoadThreadsPromise();
		t11 = () => runtime.reload();
		t12 = () => runtime.loadMore();
		$[22] = runtime;
		$[23] = t10;
		$[24] = t11;
		$[25] = t12;
		$[26] = t8;
		$[27] = t9;
	} else {
		t10 = $[23];
		t11 = $[24];
		t12 = $[25];
		t8 = $[26];
		t9 = $[27];
	}
	let t13;
	if ($[28] !== __internal_assistantRuntime) {
		t13 = () => __internal_assistantRuntime;
		$[28] = __internal_assistantRuntime;
		$[29] = t13;
	} else t13 = $[29];
	let t14;
	if ($[30] !== t10 || $[31] !== t11 || $[32] !== t12 || $[33] !== t13 || $[34] !== t5 || $[35] !== t6 || $[36] !== t7 || $[37] !== t8 || $[38] !== t9) {
		t14 = {
			getState: t5,
			thread: t6,
			item: t7,
			switchToThread: t8,
			switchToNewThread: t9,
			getLoadThreadsPromise: t10,
			reload: t11,
			loadMore: t12,
			__internal_getAssistantRuntime: t13
		};
		$[30] = t10;
		$[31] = t11;
		$[32] = t12;
		$[33] = t13;
		$[34] = t5;
		$[35] = t6;
		$[36] = t7;
		$[37] = t8;
		$[38] = t9;
		$[39] = t14;
	} else t14 = $[39];
	return t14;
};
var ThreadListClient = resource(useThreadListClient);
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/clients/suggestions.js
var useSuggestionClient = (state) => {
	return { getState: () => state };
};
var SuggestionClient = resource(useSuggestionClient);
var useSuggestionsResource = (suggestions) => {
	const $ = c(11);
	let t0;
	if ($[0] !== suggestions) {
		t0 = () => {
			return { suggestions: (suggestions ?? []).map(_temp$72) };
		};
		$[0] = suggestions;
		$[1] = t0;
	} else t0 = $[1];
	const [state] = useState(t0);
	let t1;
	if ($[2] !== state.suggestions) {
		t1 = state.suggestions.map(_temp2$21);
		$[2] = state.suggestions;
		$[3] = t1;
	} else t1 = $[3];
	const suggestionClients = useClientLookup(t1);
	let t2;
	if ($[4] !== state) {
		t2 = () => state;
		$[4] = state;
		$[5] = t2;
	} else t2 = $[5];
	let t3;
	if ($[6] !== suggestionClients) {
		t3 = (t4) => {
			const { index: index_0 } = t4;
			return suggestionClients.get({ index: index_0 });
		};
		$[6] = suggestionClients;
		$[7] = t3;
	} else t3 = $[7];
	let t4;
	if ($[8] !== t2 || $[9] !== t3) {
		t4 = {
			getState: t2,
			suggestion: t3
		};
		$[8] = t2;
		$[9] = t3;
		$[10] = t4;
	} else t4 = $[10];
	return t4;
};
var Suggestions = resource(useSuggestionsResource);
function _temp$72(s) {
	if (typeof s === "string") return {
		title: s,
		label: "",
		prompt: s
	};
	return {
		title: s.title,
		label: s.label,
		prompt: s.prompt
	};
}
function _temp2$21(suggestion, index) {
	return withKey(index, SuggestionClient(suggestion), [suggestion]);
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/clients/runtime-adapter.js
var baseRuntimeAdapterTransformScopes = (scopes, parent) => {
	scopes.thread ??= Derived({
		source: "threads",
		query: { type: "main" },
		get: (aui) => aui.threads().thread("main")
	});
	scopes.threadListItem ??= Derived({
		source: "threads",
		query: { type: "main" },
		get: (aui) => aui.threads().item("main")
	});
	scopes.composer ??= Derived({
		source: "thread",
		query: {},
		get: (aui) => aui.threads().thread("main").composer()
	});
	if (!scopes.modelContext && parent.modelContext.source === null) scopes.modelContext = ModelContext();
	if (!scopes.suggestions && parent.suggestions.source === null) scopes.suggestions = Suggestions();
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/RuntimeAdapter.js
var useRuntimeAdapter = (runtime) => {
	const $ = c(6);
	const clientRef = useAssistantClientRef();
	let t0;
	let t1;
	if ($[0] !== clientRef || $[1] !== runtime) {
		t0 = () => runtime.registerModelContextProvider(clientRef.current.modelContext());
		t1 = [runtime, clientRef];
		$[0] = clientRef;
		$[1] = runtime;
		$[2] = t0;
		$[3] = t1;
	} else {
		t0 = $[2];
		t1 = $[3];
	}
	useEffect(t0, t1);
	let t2;
	if ($[4] !== runtime) {
		t2 = ThreadListClient({
			runtime: runtime.threads,
			__internal_assistantRuntime: runtime
		});
		$[4] = runtime;
		$[5] = t2;
	} else t2 = $[5];
	return useResource(t2);
};
var RuntimeAdapter = resource(useRuntimeAdapter);
attachTransformScopes(useRuntimeAdapter, (scopes, parent) => {
	baseRuntimeAdapterTransformScopes(scopes, parent);
	if (!scopes.tools && parent.tools.source === null) scopes.tools = Tools({});
	if (!scopes.dataRenderers && parent.dataRenderers.source === null) scopes.dataRenderers = DataRenderers();
});
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/AssistantProvider.js
var import_jsx_runtime = require_jsx_runtime();
var getRenderComponent = (runtime) => {
	return runtime._core?.RenderComponent;
};
var AssistantProviderBase = (0, react_shim_exports.memo)(({ runtime, aui: parent = null, children }) => {
	"use no memo";
	const aui = useAui({ threads: RuntimeAdapter(runtime) }, { parent });
	const RenderComponent = getRenderComponent(runtime);
	const inner = /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AuiProvider, {
		value: aui,
		children: [RenderComponent && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RenderComponent, {}), children]
	});
	if (!parent) return inner;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
		value: parent,
		children: inner
	});
});
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/useAssistantTool.js
/**
* Registers a tool with the assistant model context while the component is
* mounted.
*
* If `render` is provided, it is also installed as the renderer for matching
* tool-call message parts. The registration is removed automatically when the
* component unmounts or the tool definition changes.
*
* Pass a referentially stable tool object, such as one declared at module
* scope or memoized with `useMemo`, to avoid re-registering on every render.
*
* @param tool - Tool definition and name to register.
*
* @deprecated Use a toolkit with `Tools({ toolkit })` and register it via
* `useAui({ tools: Tools({ toolkit }) })` instead. See
* https://assistant-ui.com/docs/migrations/toolkit-tools.
*
* @example
* ```tsx
* const weatherTool = {
*   toolName: "get_weather",
*   type: "frontend",
*   description: "Get the weather for a city.",
*   parameters: weatherSchema,
*   execute: async ({ city }: { city: string }) => fetchWeather(city),
*   render: WeatherToolUI,
* } satisfies AssistantToolProps<{ city: string }, Weather>;
*
* function WeatherToolRegistration() {
*   useAssistantTool(weatherTool);
*   return null;
* }
* ```
*/
var useAssistantTool = (tool) => {
	const $ = c(14);
	const aui = useAui();
	let t0;
	if ($[0] !== tool) {
		t0 = isStandaloneToolDisplay(tool);
		$[0] = tool;
		$[1] = t0;
	} else t0 = $[1];
	const standalone = t0;
	let t1;
	if ($[2] !== tool.renderText) {
		t1 = tool.renderText ? makeToolCallTextComponent(tool.renderText) : void 0;
		$[2] = tool.renderText;
		$[3] = t1;
	} else t1 = $[3];
	const renderTextComponent = t1;
	const render = tool.render ?? renderTextComponent;
	let t2;
	let t3;
	if ($[4] !== aui || $[5] !== render || $[6] !== standalone || $[7] !== tool.toolName) {
		t2 = () => {
			if (!render) return;
			return aui.tools().setToolUI(tool.toolName, render, { standalone });
		};
		t3 = [
			aui,
			tool.toolName,
			render,
			standalone
		];
		$[4] = aui;
		$[5] = render;
		$[6] = standalone;
		$[7] = tool.toolName;
		$[8] = t2;
		$[9] = t3;
	} else {
		t2 = $[8];
		t3 = $[9];
	}
	useEffect(t2, t3);
	let t4;
	let t5;
	if ($[10] !== aui || $[11] !== tool) {
		t4 = () => {
			const { toolName, render: render_0, renderText, display, ...rest } = tool;
			const context = { tools: { [toolName]: rest } };
			return aui.modelContext().register({ getModelContext: () => context });
		};
		t5 = [aui, tool];
		$[10] = aui;
		$[11] = tool;
		$[12] = t4;
		$[13] = t5;
	} else {
		t4 = $[12];
		t5 = $[13];
	}
	useEffect(t4, t5);
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/makeAssistantTool.js
/**
* Creates a React component that registers an assistant tool when rendered.
*
* Use this when exporting reusable tool modules that can be included in JSX
* rather than calling {@link useAssistantTool} directly.
*
* @param tool - Tool definition and name to register.
*
* @deprecated Use a toolkit with `Tools({ toolkit })` and register it via
* `useAui({ tools: Tools({ toolkit }) })` instead. See
* https://assistant-ui.com/docs/migrations/toolkit-tools.
*/
var makeAssistantTool = (tool) => {
	const Tool = () => {
		useAssistantTool(tool);
		return null;
	};
	Tool.unstable_tool = tool;
	return Tool;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/useAssistantToolUI.js
/**
* Registers a tool-call renderer while the component is mounted.
*
* This only affects rendering. Pair it with {@link Tools} or a backend tool
* registry to expose the actual tool definition to the model.
*
* @param tool - Tool renderer registration, or `null` to skip registration.
*
* @deprecated Put `render`/`renderText` on the matching toolkit entry, or use
* `MessagePrimitive.Parts` inline tool render overrides for per-message UI.
* See https://assistant-ui.com/docs/migrations/toolkit-tools.
*/
var useAssistantToolUI = (tool) => {
	const $ = c(9);
	const aui = useAui();
	const standalone = tool?.display === "standalone";
	let t0;
	if ($[0] !== aui || $[1] !== standalone || $[2] !== tool) {
		t0 = () => {
			if (!tool?.toolName || !tool?.render) return;
			return aui.tools().setToolUI(tool.toolName, tool.render, { standalone });
		};
		$[0] = aui;
		$[1] = standalone;
		$[2] = tool;
		$[3] = t0;
	} else t0 = $[3];
	const t1 = tool?.toolName;
	const t2 = tool?.render;
	let t3;
	if ($[4] !== aui || $[5] !== standalone || $[6] !== t1 || $[7] !== t2) {
		t3 = [
			aui,
			t1,
			t2,
			standalone
		];
		$[4] = aui;
		$[5] = standalone;
		$[6] = t1;
		$[7] = t2;
		$[8] = t3;
	} else t3 = $[8];
	useEffect(t0, t3);
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/makeAssistantToolUI.js
/**
* Creates a React component that registers a tool-call renderer when rendered.
*
* Use this to package reusable display components for tools whose definitions
* are registered elsewhere.
*
* @param tool - Tool renderer registration.
*
* @deprecated Put `render`/`renderText` on the matching toolkit entry, or use
* `MessagePrimitive.Parts` inline tool render overrides for per-message UI.
* See https://assistant-ui.com/docs/migrations/toolkit-tools.
*/
var makeAssistantToolUI = (tool) => {
	const ToolUI = () => {
		useAssistantToolUI(tool);
		return null;
	};
	ToolUI.unstable_tool = tool;
	return ToolUI;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/useAssistantDataUI.js
/**
* Registers a renderer for named `data` message parts while the component is
* mounted.
*
* @param dataUI - Data renderer registration, or `null` to skip registration.
*/
var useAssistantDataUI = (dataUI) => {
	const $ = c(7);
	const aui = useAui();
	let t0;
	if ($[0] !== aui || $[1] !== dataUI) {
		t0 = () => {
			if (!dataUI?.name || !dataUI?.render) return;
			return aui.dataRenderers().setDataUI(dataUI.name, dataUI.render);
		};
		$[0] = aui;
		$[1] = dataUI;
		$[2] = t0;
	} else t0 = $[2];
	const t1 = dataUI?.name;
	const t2 = dataUI?.render;
	let t3;
	if ($[3] !== aui || $[4] !== t1 || $[5] !== t2) {
		t3 = [
			aui,
			t1,
			t2
		];
		$[3] = aui;
		$[4] = t1;
		$[5] = t2;
		$[6] = t3;
	} else t3 = $[6];
	useEffect(t0, t3);
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/makeAssistantDataUI.js
/**
* Creates a React component that registers a named data-part renderer when
* rendered.
*
* @param dataUI - Data renderer registration.
*/
var makeAssistantDataUI = (dataUI) => {
	const DataUI = () => {
		useAssistantDataUI(dataUI);
		return null;
	};
	DataUI.unstable_data = dataUI;
	return DataUI;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/useAssistantInstructions.js
var getInstructions = (instruction) => {
	if (typeof instruction === "string") return { instruction };
	return instruction;
};
var useAssistantInstructions = (config) => {
	const $ = c(7);
	let t0;
	if ($[0] !== config) {
		t0 = getInstructions(config);
		$[0] = config;
		$[1] = t0;
	} else t0 = $[1];
	const { instruction, disabled: t1 } = t0;
	const disabled = t1 === void 0 ? false : t1;
	const aui = useAui();
	let t2;
	let t3;
	if ($[2] !== aui || $[3] !== disabled || $[4] !== instruction) {
		t2 = () => {
			if (disabled) return;
			const config_0 = { system: instruction };
			return aui.modelContext().register({ getModelContext: () => config_0 });
		};
		t3 = [
			aui,
			instruction,
			disabled
		];
		$[2] = aui;
		$[3] = disabled;
		$[4] = instruction;
		$[5] = t2;
		$[6] = t3;
	} else {
		t2 = $[5];
		t3 = $[6];
	}
	useEffect(t2, t3);
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/useAssistantContext.js
var useAssistantContext = (config) => {
	const { getContext, disabled = false } = config;
	const aui = useAui();
	const getContextRef = useRef(getContext);
	getContextRef.current = getContext;
	useEffect(() => {
		if (disabled) return;
		return aui.modelContext().register({ getModelContext: () => ({ system: getContextRef.current() }) });
	}, [aui, disabled]);
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/useInlineRender.js
var useInlineRender = (toolUI) => {
	const $ = c(8);
	let t0;
	if ($[0] !== toolUI) {
		t0 = () => create(() => ({ toolUI }));
		$[0] = toolUI;
		$[1] = t0;
	} else t0 = $[1];
	const [useToolUIStore] = useState(t0);
	let t1;
	let t2;
	if ($[2] !== toolUI || $[3] !== useToolUIStore) {
		t1 = () => {
			useToolUIStore.setState({ toolUI });
		};
		t2 = [toolUI, useToolUIStore];
		$[2] = toolUI;
		$[3] = useToolUIStore;
		$[4] = t1;
		$[5] = t2;
	} else {
		t1 = $[4];
		t2 = $[5];
	}
	useEffect(t1, t2);
	let t3;
	if ($[6] !== useToolUIStore) {
		t3 = function ToolUI(args) {
			return useToolUIStore().toolUI(args);
		};
		$[6] = useToolUIStore;
		$[7] = t3;
	} else t3 = $[7];
	return t3;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/define-toolkit.js
function defineToolkit(_definition) {
	return _definition;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/stub-tool.js
/**
* Marks a generative toolkit entry as a frontend tool whose executor will be
* supplied by `useAuiToolOverrides(...)`.
*
* `stubTool()` has no runtime implementation. It must be used inside a
* `"use generative"` toolkit file so the compiler can strip it.
*/
function stubTool() {
	throw new Error("[assistant-ui] stubTool() has no runtime implementation - it marks a tool executor that must be supplied via useAuiToolOverrides(...). Make sure this module is compiled as \"use generative\".");
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/external-tool.js
/**
* Marks a generative toolkit entry as an externally executed backend tool.
*
* Use this when another system (for example a backend route or LangGraph node)
* already defines and executes the tool, but assistant-ui should render its
* tool calls. The use-generative compiler omits `execute: externalTool()`
* entries from the server build and keeps a `type: "backend"` renderer on the
* client build.
*/
function externalTool() {
	throw new Error("[assistant-ui] externalTool() has no runtime implementation - it marks a tool that executes outside assistant-ui and is stripped at build time by the use-generative compiler. Make sure this module is compiled as \"use generative\".");
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/useAuiToolOverrides.js
/**
* Overrides toolkit entries for the current assistant scope.
*
* This is intended for dynamic local-state tools whose model-facing contract is
* declared in a `"use generative"` toolkit file with `execute: stubTool()`, but
* whose actual executor must close over React state in the mounted component.
* Keep the override keys stable after mount; dynamic key addition/removal is not
* currently observed.
* Overrides are registered at priority 1000, above toolkit defaults. Only one
* mounted override provider may define a given tool name at a time.
*
* @deprecated Experimental, API may change.
*/
function useAuiToolOverrides(overrides) {
	const aui = useAui();
	const overridesRef = useRef(overrides);
	overridesRef.current = overrides;
	useEffect(() => {
		return aui.modelContext().register({ getModelContext: () => ({
			priority: 1e3,
			tools: overridesRef.current
		}) });
	}, [aui]);
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/human-tool.js
/**
* Marks a tool as **human-in-the-loop**: the agent pauses and the UI (`render`)
* supplies the result instead of code. Use it as the tool's `execute`:
*
* ```tsx
* confirm: { execute: humanTool(), render: (props) => <Confirm {...props} /> }
* ```
*
* Unlike {@link defineToolkit}, it has **no runtime implementation**: a
* `"use generative"` compiler (e.g. `@assistant-ui/next` or `@assistant-ui/vite`)
* detects `execute: humanTool()`, drops it, and stamps the tool `type: "human"`.
* Reaching it at runtime means the module wasn't compiled (used outside a
* `"use generative"` file), so it throws.
*/
function humanTool() {
	throw new Error("[assistant-ui] humanTool() has no runtime implementation — it marks a human-in-the-loop tool and is stripped at build time by the use-generative compiler. Reaching it means this module was not compiled (e.g. humanTool() used outside a \"use generative\" file).");
}
/**
* @deprecated Use {@link humanTool}.
*/
var hitlTool = humanTool;
/**
* @deprecated Use {@link humanTool}.
*/
var hitl = humanTool;
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/provider-tool.js
/**
* Marks a tool as provider-executed. The use-generative compiler converts
* `execute: providerTool(...)` into a `type: "provider"` tool entry.
*/
function providerTool(_config) {
	throw new Error("[assistant-ui] providerTool() has no runtime implementation — it marks a provider-executed tool and is stripped at build time by the use-generative compiler. Reaching it means this module was not compiled (e.g. providerTool() used outside a \"use generative\" file).");
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/define-mcp-toolkit.js
/**
* Defines MCP server tools as a spreadable toolkit fragment.
*/
function defineMcpToolkit(definition) {
	return Object.fromEntries(Object.entries(definition).map(([name, server]) => [name, {
		type: "mcp",
		server
	}]));
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/interactables-legacy/useAssistantInteractable.js
/**
* @deprecated Since 2026-06-14 — migrate to the Unstable / Experimental API.
* Scheduled for removal on/after 2026-09-14. See
* {@link https://www.assistant-ui.com/docs/tools/interactables#migrating-from-the-previous-api | Interactables migration guide}.
*
* Registers an interactable with the AI assistant.
*
* This hook handles registration only. To read and write the interactable's
* state, use {@link useInteractableState} with the returned id.
*
* @returns The interactable instance id.
*/
var useAssistantInteractable = (name, config) => {
	const aui = useAui();
	const autoId = (0, react_shim_exports.useId)().replace(/[^a-zA-Z0-9]/g, "");
	const id = config.id ?? autoId;
	const stateSchemaRef = useRef(config.stateSchema);
	stateSchemaRef.current = config.stateSchema;
	const initialStateRef = useRef(config.initialState);
	initialStateRef.current = config.initialState;
	useEffect(() => {
		return aui.interactables().register({
			id,
			name,
			description: config.description,
			stateSchema: stateSchemaRef.current,
			initialState: initialStateRef.current,
			selected: config.selected
		});
	}, [
		aui,
		id,
		name,
		config.description,
		config.selected
	]);
	return id;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/interactables-legacy/useInteractableState.js
/**
* Reads and writes the state of a registered interactable.
*
* Pair with {@link useAssistantInteractable} which handles registration.
*
* @deprecated Since 2026-06-14 — migrate to the Unstable / Experimental API.
* Scheduled for removal on/after 2026-09-14. See
* {@link https://www.assistant-ui.com/docs/tools/interactables#migrating-from-the-previous-api | Interactables migration guide}.
*/
var useInteractableState = (id, fallback) => {
	const $ = c(19);
	const aui = useAui();
	const state = useAuiState((s) => s.interactables.definitions[id]?.state) ?? fallback;
	let t0;
	if ($[0] !== id) {
		t0 = (s_0) => s_0.interactables.persistence[id];
		$[0] = id;
		$[1] = t0;
	} else t0 = $[1];
	const persistenceStatus = useAuiState(t0);
	let t1;
	if ($[2] !== aui || $[3] !== id) {
		t1 = (updater) => {
			aui.interactables().setState(id, (prev) => {
				if (typeof updater === "function") return updater(prev);
				return updater;
			});
		};
		$[2] = aui;
		$[3] = id;
		$[4] = t1;
	} else t1 = $[4];
	const setState = t1;
	let t2;
	if ($[5] !== aui || $[6] !== id) {
		t2 = (selected) => {
			aui.interactables().setSelected(id, selected);
		};
		$[5] = aui;
		$[6] = id;
		$[7] = t2;
	} else t2 = $[7];
	const setSelected = t2;
	let t3;
	if ($[8] !== aui) {
		t3 = () => aui.interactables().flush();
		$[8] = aui;
		$[9] = t3;
	} else t3 = $[9];
	const flush = t3;
	const t4 = persistenceStatus?.isPending ?? false;
	const t5 = persistenceStatus?.error;
	let t6;
	if ($[10] !== flush || $[11] !== setSelected || $[12] !== setState || $[13] !== t4 || $[14] !== t5) {
		t6 = {
			setState,
			setSelected,
			isPending: t4,
			error: t5,
			flush
		};
		$[10] = flush;
		$[11] = setSelected;
		$[12] = setState;
		$[13] = t4;
		$[14] = t5;
		$[15] = t6;
	} else t6 = $[15];
	let t7;
	if ($[16] !== state || $[17] !== t6) {
		t7 = [state, t6];
		$[16] = state;
		$[17] = t6;
		$[18] = t7;
	} else t7 = $[18];
	return t7;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/model-context/useToolArgsStatus.js
/**
* Reads whether each argument field for the current tool-call message part is
* still streaming or complete.
*
* Use inside a tool-call renderer to avoid showing incomplete argument values
* as final.
*
* @throws If called outside a tool-call message part.
*
* @example
* ```tsx
* function WeatherToolUI({
*   args,
* }: ToolCallMessagePartProps<{ city: string }>) {
*   const { propStatus } = useToolArgsStatus<{ city: string }>();
*
*   return (
*     <span>
*       {propStatus.city === "streaming" ? "Reading city..." : args.city}
*     </span>
*   );
* }
* ```
*/
var useToolArgsStatus = () => {
	const $ = c(9);
	const part = useAuiState(_temp$71);
	let t0;
	const statusType = part.status.type;
	if (part.type !== "tool-call") throw new Error("useToolArgsStatus can only be used inside tool-call message parts");
	const isStreaming = statusType === "running";
	const args = part.args;
	const t1 = args;
	let t2;
	if ($[0] !== t1) {
		t2 = getPartialJsonObjectMeta(t1);
		$[0] = t1;
		$[1] = t2;
	} else t2 = $[1];
	const meta = t2;
	let propStatus;
	if ($[2] !== args || $[3] !== isStreaming || $[4] !== meta) {
		propStatus = {};
		for (const key of Object.keys(args)) if (meta) {
			const fieldState = getPartialJsonObjectFieldState(args, [key]);
			propStatus[key] = fieldState === "complete" || !isStreaming ? "complete" : "streaming";
		} else propStatus[key] = isStreaming ? "streaming" : "complete";
		$[2] = args;
		$[3] = isStreaming;
		$[4] = meta;
		$[5] = propStatus;
	} else propStatus = $[5];
	const t3 = propStatus;
	let t4;
	if ($[6] !== statusType || $[7] !== t3) {
		t4 = {
			status: statusType,
			propStatus: t3
		};
		$[6] = statusType;
		$[7] = t3;
		$[8] = t4;
	} else t4 = $[8];
	t0 = t4;
	return t0;
};
function _temp$71(s) {
	return s.part;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/interactables-legacy/interactable-model-context.js
function shallowMerge(prev, partial) {
	if (typeof prev !== "object" || prev === null || typeof partial !== "object" || partial === null || Array.isArray(prev) || Array.isArray(partial)) return partial;
	return {
		...prev,
		...partial
	};
}
function buildInteractableModelContext(definitions, partialSchemaCache, setDefState) {
	const entries = Object.values(definitions);
	if (entries.length === 0) return void 0;
	const byName = /* @__PURE__ */ new Map();
	for (const def of entries) {
		const list = byName.get(def.name) ?? [];
		list.push(def);
		byName.set(def.name, list);
	}
	const systemParts = [];
	const tools = {};
	for (const [name, instances] of byName) {
		const isMulti = instances.length > 1;
		for (const def of instances) {
			const selectedTag = def.selected ? " (SELECTED)" : "";
			const idTag = isMulti ? ` [id="${def.id}"]` : "";
			systemParts.push(`Interactable component "${name}"${idTag}${selectedTag} (${def.description}). Current state: ${JSON.stringify(def.state)}`);
			const safeName = name.replace(/[^a-zA-Z0-9_-]/g, "_");
			const safeId = def.id.replace(/[^a-zA-Z0-9_-]/g, "_");
			const toolName = isMulti ? `update_${safeName}_${safeId}` : `update_${safeName}`;
			const partialSchema = partialSchemaCache.get(def.id) ?? def.stateSchema;
			tools[toolName] = {
				type: "frontend",
				description: `Update the state of interactable component "${name}"${isMulti ? ` (id: ${def.id})` : ""}. Only include the fields you want to change; omitted fields keep their current values. ${def.description}`,
				parameters: partialSchema,
				streamCall: async (reader) => {
					try {
						for await (const partialArgs of reader.args.streamValues()) setDefState(def.id, (prev) => shallowMerge(prev, partialArgs));
					} catch {}
				},
				execute: async (partialState) => {
					setDefState(def.id, (prev) => shallowMerge(prev, partialState));
					return { success: true };
				}
			};
		}
	}
	return {
		system: systemParts.join("\n"),
		tools
	};
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/interactables-legacy/Interactables.js
var PERSISTENCE_DEBOUNCE_MS = 500;
var useInteractables = () => {
	const [state, setState] = useState(() => ({
		definitions: {},
		persistence: {}
	}));
	const clientRef = useAssistantClientRef();
	const stateRef = useRef(state);
	useEffect(() => {
		stateRef.current = state;
	}, [state]);
	const subscribersRef = useRef(/* @__PURE__ */ new Set());
	const partialSchemaCacheRef = useRef(/* @__PURE__ */ new Map());
	const detachedStateRef = useRef(/* @__PURE__ */ new Map());
	const adapterRef = useRef(void 0);
	const debounceTimerRef = useRef(void 0);
	const syncSeqRef = useRef(0);
	const hasPendingLocalChangeRef = useRef(false);
	const flushResolversRef = useRef([]);
	const dirtyIdsRef = useRef(/* @__PURE__ */ new Set());
	const runPersistence = useCallback(async () => {
		const adapter = adapterRef.current;
		if (!adapter) {
			for (const resolve of flushResolversRef.current) resolve();
			flushResolversRef.current = [];
			return;
		}
		const seq = ++syncSeqRef.current;
		const dirtyIds = new Set(dirtyIdsRef.current);
		dirtyIdsRef.current.clear();
		hasPendingLocalChangeRef.current = true;
		const exported = stateRef.current.definitions;
		const payload = {};
		for (const [id, def] of Object.entries(exported)) payload[id] = {
			name: def.name,
			state: def.state
		};
		setState((prev) => ({
			...prev,
			persistence: {
				...prev.persistence,
				...Object.fromEntries([...dirtyIds].map((id_0) => [id_0, {
					isPending: true,
					error: void 0
				}]))
			}
		}));
		try {
			await adapter.save(payload);
			if (syncSeqRef.current === seq) {
				hasPendingLocalChangeRef.current = false;
				setState((prev_1) => {
					const persistence = { ...prev_1.persistence };
					for (const id_2 of dirtyIds) delete persistence[id_2];
					return {
						...prev_1,
						persistence
					};
				});
			}
		} catch (e) {
			if (syncSeqRef.current === seq) {
				hasPendingLocalChangeRef.current = false;
				setState((prev_0) => ({
					...prev_0,
					persistence: {
						...prev_0.persistence,
						...Object.fromEntries([...dirtyIds].map((id_1) => [id_1, {
							isPending: false,
							error: e
						}]))
					}
				}));
			}
		} finally {
			if (dirtyIdsRef.current.size > 0 && adapterRef.current) runPersistence();
			else {
				for (const resolve of flushResolversRef.current) resolve();
				flushResolversRef.current = [];
			}
		}
	}, []);
	const schedulePersistence = useCallback((id_3) => {
		if (!adapterRef.current) return;
		dirtyIdsRef.current.add(id_3);
		if (debounceTimerRef.current !== void 0) clearTimeout(debounceTimerRef.current);
		debounceTimerRef.current = setTimeout(() => {
			debounceTimerRef.current = void 0;
			if (!hasPendingLocalChangeRef.current) runPersistence();
			else debounceTimerRef.current = setTimeout(() => {
				debounceTimerRef.current = void 0;
				runPersistence();
			}, PERSISTENCE_DEBOUNCE_MS);
		}, PERSISTENCE_DEBOUNCE_MS);
	}, [runPersistence]);
	const exportState = useCallback(() => {
		const result = {};
		for (const [id_4, def_0] of Object.entries(stateRef.current.definitions)) result[id_4] = {
			name: def_0.name,
			state: def_0.state
		};
		return result;
	}, []);
	const importState = useCallback((saved) => {
		for (const [id_5, entry] of Object.entries(saved)) detachedStateRef.current.set(id_5, entry.state);
		setState((prev_2) => {
			let changed = false;
			const definitions = { ...prev_2.definitions };
			for (const [id_6, entry_0] of Object.entries(saved)) if (definitions[id_6]) {
				definitions[id_6] = {
					...definitions[id_6],
					state: entry_0.state
				};
				changed = true;
			}
			return changed ? {
				...prev_2,
				definitions
			} : prev_2;
		});
	}, []);
	const setPersistenceAdapter = useCallback((adapter_0) => {
		adapterRef.current = adapter_0;
	}, []);
	const flush = useCallback(async () => {
		if (debounceTimerRef.current !== void 0) {
			clearTimeout(debounceTimerRef.current);
			debounceTimerRef.current = void 0;
		}
		if (!adapterRef.current) return;
		if (!hasPendingLocalChangeRef.current && dirtyIdsRef.current.size === 0) return;
		const p = new Promise((resolve_0) => {
			flushResolversRef.current.push(resolve_0);
		});
		if (!hasPendingLocalChangeRef.current) runPersistence();
		return p;
	}, [runPersistence]);
	const flushIfPending = useCallback(() => {
		if (adapterRef.current && debounceTimerRef.current !== void 0) {
			clearTimeout(debounceTimerRef.current);
			debounceTimerRef.current = void 0;
			runPersistence();
		}
	}, [runPersistence]);
	const setDefState = useCallback((id_7, updater) => {
		setState((prev_3) => {
			const existing = prev_3.definitions[id_7];
			if (!existing) return prev_3;
			return {
				...prev_3,
				definitions: {
					...prev_3.definitions,
					[id_7]: {
						...existing,
						state: updater(existing.state)
					}
				}
			};
		});
		if (stateRef.current.definitions[id_7]) schedulePersistence(id_7);
	}, [schedulePersistence]);
	const setDefSelected = useCallback((id_8, selected) => {
		setState((prev_4) => {
			const existing_0 = prev_4.definitions[id_8];
			if (!existing_0) return prev_4;
			return {
				...prev_4,
				definitions: {
					...prev_4.definitions,
					[id_8]: {
						...existing_0,
						selected
					}
				}
			};
		});
	}, []);
	const provider = useMemo(() => ({
		getModelContext: () => {
			const defs = stateRef.current.definitions;
			return buildInteractableModelContext(defs, partialSchemaCacheRef.current, setDefState) ?? {};
		},
		subscribe: (callback) => {
			subscribersRef.current.add(callback);
			return () => {
				subscribersRef.current.delete(callback);
			};
		}
	}), [setDefState]);
	useEffect(() => {
		for (const cb of subscribersRef.current) cb();
	}, [state]);
	useEffect(() => {
		return clientRef.current.modelContext().register(provider);
	}, [clientRef, provider]);
	return {
		getState: () => state,
		register: useCallback((def_1) => {
			try {
				const jsonSchema = toJSONSchema(def_1.stateSchema);
				partialSchemaCacheRef.current.set(def_1.id, toPartialJSONSchema(jsonSchema));
			} catch (e_0) {
				console.warn(`[Interactables] Failed to create partial schema for "${def_1.name}". The update tool will require all fields.`, e_0);
			}
			const detached = detachedStateRef.current.get(def_1.id);
			detachedStateRef.current.delete(def_1.id);
			setState((prev_5) => ({
				...prev_5,
				definitions: {
					...prev_5.definitions,
					[def_1.id]: {
						id: def_1.id,
						name: def_1.name,
						description: def_1.description,
						stateSchema: def_1.stateSchema,
						state: prev_5.definitions[def_1.id]?.state ?? detached ?? def_1.initialState,
						selected: def_1.selected
					}
				}
			}));
			return () => {
				flushIfPending();
				setState((prev_6) => {
					const existing_1 = prev_6.definitions[def_1.id];
					if (existing_1) detachedStateRef.current.set(def_1.id, existing_1.state);
					partialSchemaCacheRef.current.delete(def_1.id);
					const { [def_1.id]: _, ...rest } = prev_6.definitions;
					const { [def_1.id]: __, ...restPersistence } = prev_6.persistence;
					return {
						...prev_6,
						definitions: rest,
						persistence: restPersistence
					};
				});
			};
		}, [flushIfPending]),
		setState: setDefState,
		setSelected: setDefSelected,
		exportState,
		importState,
		setPersistenceAdapter,
		flush
	};
};
/**
* @deprecated Since 2026-06-14 — migrate to the Unstable / Experimental API.
* Scheduled for removal on/after 2026-09-14. See
* {@link https://www.assistant-ui.com/docs/tools/interactables#migrating-from-the-previous-api | Interactables migration guide}.
*/
var Interactables = resource(useInteractables);
attachTransformScopes(useInteractables, (scopes, parent) => {
	if (!scopes.modelContext && parent.modelContext.source === null) scopes.modelContext = ModelContext();
});
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/providers/AttachmentByIndexProvider.js
var MessageAttachmentByIndexProvider = (t0) => {
	const $ = c(7);
	const { index, children } = t0;
	let t1;
	if ($[0] !== index) {
		t1 = Derived({
			source: "message",
			query: {
				type: "index",
				index
			},
			get: (aui) => aui.message().attachment({ index })
		});
		$[0] = index;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== t1) {
		t2 = { attachment: t1 };
		$[2] = t1;
		$[3] = t2;
	} else t2 = $[3];
	const aui_0 = useAui(t2);
	let t3;
	if ($[4] !== aui_0 || $[5] !== children) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui_0,
			children
		});
		$[4] = aui_0;
		$[5] = children;
		$[6] = t3;
	} else t3 = $[6];
	return t3;
};
var ComposerAttachmentByIndexProvider = (t0) => {
	const $ = c(7);
	const { index, children } = t0;
	let t1;
	if ($[0] !== index) {
		t1 = Derived({
			source: "composer",
			query: {
				type: "index",
				index
			},
			get: (aui) => aui.composer().attachment({ index })
		});
		$[0] = index;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== t1) {
		t2 = { attachment: t1 };
		$[2] = t1;
		$[3] = t2;
	} else t2 = $[3];
	const aui_0 = useAui(t2);
	let t3;
	if ($[4] !== aui_0 || $[5] !== children) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui_0,
			children
		});
		$[4] = aui_0;
		$[5] = children;
		$[6] = t3;
	} else t3 = $[6];
	return t3;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/providers/MessageByIndexProvider.js
var MessageByIndexProvider = (t0) => {
	const $ = c(10);
	const { index, children } = t0;
	let t1;
	if ($[0] !== index) {
		t1 = Derived({
			source: "thread",
			query: {
				type: "index",
				index
			},
			get: (aui) => aui.thread().message({ index })
		});
		$[0] = index;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== index) {
		t2 = Derived({
			source: "message",
			query: {},
			get: (aui_0) => aui_0.thread().message({ index }).composer()
		});
		$[2] = index;
		$[3] = t2;
	} else t2 = $[3];
	let t3;
	if ($[4] !== t1 || $[5] !== t2) {
		t3 = {
			message: t1,
			composer: t2
		};
		$[4] = t1;
		$[5] = t2;
		$[6] = t3;
	} else t3 = $[6];
	const aui_1 = useAui(t3);
	let t4;
	if ($[7] !== aui_1 || $[8] !== children) {
		t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui_1,
			children
		});
		$[7] = aui_1;
		$[8] = children;
		$[9] = t4;
	} else t4 = $[9];
	return t4;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/providers/PartByIndexProvider.js
var PartByIndexProvider = (t0) => {
	const $ = c(7);
	const { index, children } = t0;
	let t1;
	if ($[0] !== index) {
		t1 = Derived({
			source: "message",
			query: {
				type: "index",
				index
			},
			get: (aui) => aui.message().part({ index })
		});
		$[0] = index;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== t1) {
		t2 = { part: t1 };
		$[2] = t1;
		$[3] = t2;
	} else t2 = $[3];
	const aui_0 = useAui(t2);
	let t3;
	if ($[4] !== aui_0 || $[5] !== children) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui_0,
			children
		});
		$[4] = aui_0;
		$[5] = children;
		$[6] = t3;
	} else t3 = $[6];
	return t3;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/providers/TextMessagePartProvider.js
var useTextMessagePartClient = (t0) => {
	const $ = c(7);
	const { text, isRunning } = t0;
	let t1;
	if ($[0] !== isRunning) {
		t1 = isRunning ? { type: "running" } : { type: "complete" };
		$[0] = isRunning;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== t1 || $[3] !== text) {
		t2 = {
			type: "text",
			text,
			status: t1
		};
		$[2] = t1;
		$[3] = text;
		$[4] = t2;
	} else t2 = $[4];
	const state = t2;
	let t3;
	if ($[5] !== state) {
		t3 = {
			getState: () => state,
			addToolResult: _temp$70,
			resumeToolCall: _temp2$20,
			respondToToolApproval: _temp3$10
		};
		$[5] = state;
		$[6] = t3;
	} else t3 = $[6];
	return t3;
};
var TextMessagePartClient = resource(useTextMessagePartClient);
var TextMessagePartProvider = (t0) => {
	const $ = c(8);
	const { text, isRunning: t1, children } = t0;
	const isRunning = t1 === void 0 ? false : t1;
	let t2;
	if ($[0] !== isRunning || $[1] !== text) {
		t2 = TextMessagePartClient({
			text,
			isRunning
		});
		$[0] = isRunning;
		$[1] = text;
		$[2] = t2;
	} else t2 = $[2];
	let t3;
	if ($[3] !== t2) {
		t3 = { part: t2 };
		$[3] = t2;
		$[4] = t3;
	} else t3 = $[4];
	const aui = useAui(t3);
	let t4;
	if ($[5] !== aui || $[6] !== children) {
		t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui,
			children
		});
		$[5] = aui;
		$[6] = children;
		$[7] = t4;
	} else t4 = $[7];
	return t4;
};
function _temp$70() {
	throw new Error("Not supported");
}
function _temp2$20() {
	throw new Error("Not supported");
}
function _temp3$10() {
	throw new Error("Not supported");
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/clients/chain-of-thought-client.js
var COMPLETE_STATUS$3 = Object.freeze({ type: "complete" });
var useChainOfThoughtClient = (t0) => {
	const $ = c(9);
	const { parts, getMessagePart } = t0;
	const [collapsed, setCollapsed] = useState(true);
	const status = parts[parts.length - 1]?.status ?? COMPLETE_STATUS$3;
	let t1;
	if ($[0] !== collapsed || $[1] !== parts || $[2] !== status) {
		t1 = {
			parts,
			collapsed,
			status
		};
		$[0] = collapsed;
		$[1] = parts;
		$[2] = status;
		$[3] = t1;
	} else t1 = $[3];
	const state = t1;
	let t2;
	if ($[4] !== state) {
		t2 = () => state;
		$[4] = state;
		$[5] = t2;
	} else t2 = $[5];
	let t3;
	if ($[6] !== getMessagePart || $[7] !== t2) {
		t3 = {
			getState: t2,
			setCollapsed,
			part: getMessagePart
		};
		$[6] = getMessagePart;
		$[7] = t2;
		$[8] = t3;
	} else t3 = $[8];
	return t3;
};
var ChainOfThoughtClient = resource(useChainOfThoughtClient);
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/providers/ChainOfThoughtByIndicesProvider.js
var ChainOfThoughtByIndicesProvider = (t0) => {
	const $ = c(5);
	const { startIndex, endIndex, children } = t0;
	const parts = useAuiState(_temp$69).slice(startIndex, endIndex + 1);
	const parentAui = useAui();
	const t2 = ChainOfThoughtClient({
		parts,
		getMessagePart: (t1) => {
			const { index } = t1;
			if (index < 0 || index >= parts.length) throw new Error(`ChainOfThought part index ${index} is out of bounds (0..${parts.length - 1})`);
			return parentAui.message().part({ index: startIndex + index });
		}
	});
	let t3;
	if ($[0] !== t2) {
		t3 = { chainOfThought: t2 };
		$[0] = t2;
		$[1] = t3;
	} else t3 = $[1];
	const aui = useAui(t3);
	let t4;
	if ($[2] !== aui || $[3] !== children) {
		t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui,
			children
		});
		$[2] = aui;
		$[3] = children;
		$[4] = t4;
	} else t4 = $[4];
	return t4;
};
function _temp$69(s) {
	return s.message.parts;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/providers/ThreadListItemByIndexProvider.js
var ThreadListItemByIndexProvider = (t0) => {
	const $ = c(8);
	const { index, archived, children } = t0;
	let t1;
	if ($[0] !== archived || $[1] !== index) {
		t1 = Derived({
			source: "threads",
			query: {
				type: "index",
				index,
				archived
			},
			get: (aui) => aui.threads().item({
				index,
				archived
			})
		});
		$[0] = archived;
		$[1] = index;
		$[2] = t1;
	} else t1 = $[2];
	let t2;
	if ($[3] !== t1) {
		t2 = { threadListItem: t1 };
		$[3] = t1;
		$[4] = t2;
	} else t2 = $[4];
	const aui_0 = useAui(t2);
	let t3;
	if ($[5] !== aui_0 || $[6] !== children) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui_0,
			children
		});
		$[5] = aui_0;
		$[6] = children;
		$[7] = t3;
	} else t3 = $[7];
	return t3;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/providers/ChainOfThoughtPartByIndexProvider.js
var ChainOfThoughtPartByIndexProvider = (t0) => {
	const $ = c(7);
	const { index, children } = t0;
	let t1;
	if ($[0] !== index) {
		t1 = Derived({
			source: "chainOfThought",
			query: {
				type: "index",
				index
			},
			get: (aui) => aui.chainOfThought().part({ index })
		});
		$[0] = index;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== t1) {
		t2 = { part: t1 };
		$[2] = t1;
		$[3] = t2;
	} else t2 = $[3];
	const aui_0 = useAui(t2);
	let t3;
	if ($[4] !== aui_0 || $[5] !== children) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui_0,
			children
		});
		$[4] = aui_0;
		$[5] = children;
		$[6] = t3;
	} else t3 = $[6];
	return t3;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/providers/SuggestionByIndexProvider.js
var SuggestionByIndexProvider = (t0) => {
	const $ = c(7);
	const { index, children } = t0;
	let t1;
	if ($[0] !== index) {
		t1 = Derived({
			source: "suggestions",
			query: { index },
			get: (aui) => aui.suggestions().suggestion({ index })
		});
		$[0] = index;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== t1) {
		t2 = { suggestion: t1 };
		$[2] = t1;
		$[3] = t2;
	} else t2 = $[3];
	const aui_0 = useAui(t2);
	let t3;
	if ($[4] !== aui_0 || $[5] !== children) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui_0,
			children
		});
		$[4] = aui_0;
		$[5] = children;
		$[6] = t3;
	} else t3 = $[6];
	return t3;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/providers/QueueItemByIndexProvider.js
var QueueItemByIndexProvider = (t0) => {
	const $ = c(7);
	const { index, children } = t0;
	let t1;
	if ($[0] !== index) {
		t1 = Derived({
			source: "composer",
			query: { index },
			get: (aui) => aui.composer().queueItem({ index })
		});
		$[0] = index;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== t1) {
		t2 = { queueItem: t1 };
		$[2] = t1;
		$[3] = t2;
	} else t2 = $[3];
	const aui_0 = useAui(t2);
	let t3;
	if ($[4] !== aui_0 || $[5] !== children) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui_0,
			children
		});
		$[4] = aui_0;
		$[5] = children;
		$[6] = t3;
	} else t3 = $[6];
	return t3;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/readonly/ReadonlyThreadRuntimeCore.js
var READONLY_THREAD_ERROR = /* @__PURE__ */ new Error("This is a readonly thread. You cannot perform mutations on readonly threads.");
var ReadonlyThreadRuntimeCore = class extends BaseSubscribable {
	_messages = [];
	get messages() {
		return this._messages;
	}
	setMessages(messages) {
		if (this._messages === messages) return;
		this._messages = messages;
		this._notifySubscribers();
	}
	getMessageById(messageId) {
		const idx = this._messages.findIndex((m) => m.id === messageId);
		if (idx === -1) return void 0;
		return {
			parentId: this._messages[idx - 1]?.id ?? null,
			message: this._messages[idx],
			index: idx
		};
	}
	getBranches(messageId) {
		if (this._messages.findIndex((m) => m.id === messageId) === -1) return [];
		return [messageId];
	}
	switchToBranch() {
		throw READONLY_THREAD_ERROR;
	}
	append() {
		throw READONLY_THREAD_ERROR;
	}
	deleteMessage() {
		throw READONLY_THREAD_ERROR;
	}
	startRun() {
		throw READONLY_THREAD_ERROR;
	}
	resumeRun() {
		throw READONLY_THREAD_ERROR;
	}
	cancelRun() {}
	addToolResult() {
		throw READONLY_THREAD_ERROR;
	}
	resumeToolCall() {
		throw READONLY_THREAD_ERROR;
	}
	respondToToolApproval() {
		throw READONLY_THREAD_ERROR;
	}
	speak() {
		throw READONLY_THREAD_ERROR;
	}
	stopSpeaking() {}
	connectVoice() {
		throw READONLY_THREAD_ERROR;
	}
	disconnectVoice() {}
	getVoiceVolume = () => 0;
	subscribeVoiceVolume = () => () => {};
	muteVoice() {
		throw READONLY_THREAD_ERROR;
	}
	unmuteVoice() {
		throw READONLY_THREAD_ERROR;
	}
	submitFeedback() {
		throw READONLY_THREAD_ERROR;
	}
	getModelContext() {
		return {};
	}
	exportExternalState() {
		throw READONLY_THREAD_ERROR;
	}
	importExternalState() {
		throw READONLY_THREAD_ERROR;
	}
	composer = {
		attachments: [],
		attachmentAccept: "*",
		async addAttachment() {
			throw READONLY_THREAD_ERROR;
		},
		async removeAttachment() {
			throw READONLY_THREAD_ERROR;
		},
		isEditing: false,
		canCancel: false,
		canSend: false,
		isEmpty: true,
		text: "",
		setText() {
			throw READONLY_THREAD_ERROR;
		},
		role: "user",
		setRole() {
			throw READONLY_THREAD_ERROR;
		},
		runConfig: {},
		setRunConfig() {
			throw READONLY_THREAD_ERROR;
		},
		async reset() {},
		async clearAttachments() {},
		send() {
			throw READONLY_THREAD_ERROR;
		},
		cancel() {},
		queue: [],
		steerQueueItem() {},
		removeQueueItem() {},
		dictation: void 0,
		startDictation() {
			throw READONLY_THREAD_ERROR;
		},
		stopDictation() {},
		quote: void 0,
		setQuote() {
			throw READONLY_THREAD_ERROR;
		},
		subscribe() {
			return () => {};
		},
		unstable_on() {
			return () => {};
		}
	};
	getEditComposer() {}
	beginEdit() {
		throw READONLY_THREAD_ERROR;
	}
	speech = void 0;
	voice = void 0;
	capabilities = {
		switchToBranch: false,
		switchBranchDuringRun: false,
		edit: false,
		delete: false,
		reload: false,
		cancel: false,
		unstable_copy: false,
		speech: false,
		dictation: false,
		voice: false,
		attachments: false,
		feedback: false,
		queue: false
	};
	isDisabled = false;
	isSendDisabled = false;
	isLoading = false;
	state = null;
	suggestions = [];
	extras = void 0;
	import() {
		throw READONLY_THREAD_ERROR;
	}
	export() {
		return { messages: this._messages.map((message, idx) => ({
			message,
			parentId: this._messages[idx - 1]?.id ?? null
		})) };
	}
	reset() {
		throw READONLY_THREAD_ERROR;
	}
	unstable_on() {
		return () => {};
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/providers/ReadonlyThreadProvider.js
var READONLY_THREAD_PATH = Object.freeze({
	ref: "readonly-thread",
	threadSelector: { type: "main" }
});
var READONLY_THREAD_LIST_ITEM = Object.freeze({
	id: "readonly",
	remoteId: void 0,
	externalId: void 0,
	isMain: true,
	status: "regular",
	title: void 0
});
var READONLY_THREAD_LIST_ITEM_BINDING = Object.freeze({
	path: READONLY_THREAD_PATH,
	getState: () => READONLY_THREAD_LIST_ITEM,
	subscribe: () => () => {}
});
var ReadonlyThreadProvider = (t0) => {
	const $ = c(16);
	const { messages, children } = t0;
	let t1;
	if ($[0] !== messages) {
		t1 = () => {
			const c = new ReadonlyThreadRuntimeCore();
			c.setMessages(messages);
			return c;
		};
		$[0] = messages;
		$[1] = t1;
	} else t1 = $[1];
	const [core] = useState(t1);
	let t2;
	let t3;
	if ($[2] !== core || $[3] !== messages) {
		t2 = () => {
			core.setMessages(messages);
		};
		t3 = [core, messages];
		$[2] = core;
		$[3] = messages;
		$[4] = t2;
		$[5] = t3;
	} else {
		t2 = $[4];
		t3 = $[5];
	}
	useEffect(t2, t3);
	let t4;
	if ($[6] !== core) {
		t4 = new ThreadRuntimeImpl({
			path: READONLY_THREAD_PATH,
			getState: () => core,
			subscribe: (callback) => core.subscribe(callback),
			outerSubscribe: (callback_0) => core.subscribe(callback_0)
		}, READONLY_THREAD_LIST_ITEM_BINDING);
		$[6] = core;
		$[7] = t4;
	} else t4 = $[7];
	const threadRuntime = t4;
	let t5;
	if ($[8] !== threadRuntime) {
		t5 = ThreadClient({ runtime: threadRuntime });
		$[8] = threadRuntime;
		$[9] = t5;
	} else t5 = $[9];
	let t6;
	if ($[10] === Symbol.for("react.memo_cache_sentinel")) {
		t6 = Derived({
			source: "thread",
			query: {},
			get: _temp$68
		});
		$[10] = t6;
	} else t6 = $[10];
	let t7;
	if ($[11] !== t5) {
		t7 = {
			thread: t5,
			composer: t6
		};
		$[11] = t5;
		$[12] = t7;
	} else t7 = $[12];
	const aui_0 = useAui(t7);
	let t8;
	if ($[13] !== aui_0 || $[14] !== children) {
		t8 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui_0,
			children
		});
		$[13] = aui_0;
		$[14] = children;
		$[15] = t8;
	} else t8 = $[15];
	return t8;
};
function _temp$68(aui) {
	return aui.thread().composer();
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/useExternalStoreSharedOptions.js
var useExternalStoreSharedOptions = (options) => {
	const $ = c(5);
	const { isDisabled, isSendDisabled, unstable_capabilities, suggestions } = options;
	let t0;
	if ($[0] !== isDisabled || $[1] !== isSendDisabled || $[2] !== suggestions || $[3] !== unstable_capabilities) {
		t0 = {
			isDisabled,
			isSendDisabled,
			unstable_capabilities,
			suggestions
		};
		$[0] = isDisabled;
		$[1] = isSendDisabled;
		$[2] = suggestions;
		$[3] = unstable_capabilities;
		$[4] = t0;
	} else t0 = $[4];
	return t0;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/createMessageConverter.js
var createMessageConverter = (callback) => {
	const result = {
		useThreadMessages: ({ messages, isRunning, joinStrategy, metadata }) => {
			return useExternalMessageConverter({
				callback,
				messages,
				isRunning,
				joinStrategy,
				metadata
			});
		},
		toThreadMessages: (messages, isRunning = false, metadata = {}) => {
			return convertExternalMessages(messages, callback, isRunning, metadata);
		},
		toOriginalMessages: (input) => {
			const messages = getExternalStoreMessages(input);
			if (messages.length === 0) throw new Error("No original messages found");
			return messages;
		},
		toOriginalMessage: (input) => {
			return result.toOriginalMessages(input)[0];
		},
		useOriginalMessage: () => {
			return result.useOriginalMessages()[0];
		},
		useOriginalMessages: () => {
			const aui = useAui();
			const partMessages = useAuiState((s) => {
				if (aui.part.source) return getExternalStoreMessages(s.part);
			});
			const messageMessages = useAuiState((s) => getExternalStoreMessages(s.message));
			const messages = partMessages ?? messageMessages;
			if (messages.length === 0) throw new Error("No original messages found");
			return messages;
		}
	};
	return result;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/providers/MessageByIdProvider.js
var MessageByIdProvider = (t0) => {
	const $ = c(10);
	const { id, children } = t0;
	let t1;
	if ($[0] !== id) {
		t1 = Derived({
			source: "thread",
			query: {
				type: "id",
				id
			},
			get: (aui) => aui.thread().message({ id })
		});
		$[0] = id;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== id) {
		t2 = Derived({
			source: "message",
			query: {},
			get: (aui_0) => aui_0.thread().message({ id }).composer()
		});
		$[2] = id;
		$[3] = t2;
	} else t2 = $[3];
	let t3;
	if ($[4] !== t1 || $[5] !== t2) {
		t3 = {
			message: t1,
			composer: t2
		};
		$[4] = t1;
		$[5] = t2;
		$[6] = t3;
	} else t3 = $[6];
	const aui_1 = useAui(t3);
	let t4;
	if ($[7] !== aui_1 || $[8] !== children) {
		t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui_1,
			children
		});
		$[7] = aui_1;
		$[8] = children;
		$[9] = t4;
	} else t4 = $[9];
	return t4;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/thread/ThreadMessages.js
var isComponentsSame = (prev, next) => {
	return prev.Message === next.Message && prev.EditComposer === next.EditComposer && prev.UserEditComposer === next.UserEditComposer && prev.AssistantEditComposer === next.AssistantEditComposer && prev.SystemEditComposer === next.SystemEditComposer && prev.UserMessage === next.UserMessage && prev.AssistantMessage === next.AssistantMessage && prev.SystemMessage === next.SystemMessage;
};
var DEFAULT_SYSTEM_MESSAGE = () => null;
var messageIdSetCache = /* @__PURE__ */ new WeakMap();
var hasMessageId = (messages, messageId) => {
	let ids = messageIdSetCache.get(messages);
	if (!ids) {
		ids = new Set(messages.map((m) => m.id));
		messageIdSetCache.set(messages, ids);
	}
	return ids.has(messageId);
};
var getComponent$2 = (components, role, isEditing) => {
	switch (role) {
		case "user": if (isEditing) return components.UserEditComposer ?? components.EditComposer ?? components.UserMessage ?? components.Message;
		else return components.UserMessage ?? components.Message;
		case "assistant": if (isEditing) return components.AssistantEditComposer ?? components.EditComposer ?? components.AssistantMessage ?? components.Message;
		else return components.AssistantMessage ?? components.Message;
		case "system": if (isEditing) return components.SystemEditComposer ?? components.EditComposer ?? components.SystemMessage ?? components.Message;
		else return components.SystemMessage ?? components.Message ?? DEFAULT_SYSTEM_MESSAGE;
		default: throw new Error(`Unknown message role: ${role}`);
	}
};
var ThreadMessageComponent = (t0) => {
	const $ = c(6);
	const { components } = t0;
	const role = useAuiState(_temp$67);
	const isEditing = useAuiState(_temp2$19);
	let t1;
	if ($[0] !== components || $[1] !== isEditing || $[2] !== role) {
		t1 = getComponent$2(components, role, isEditing);
		$[0] = components;
		$[1] = isEditing;
		$[2] = role;
		$[3] = t1;
	} else t1 = $[3];
	const Component = t1;
	let t2;
	if ($[4] !== Component) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Component, {});
		$[4] = Component;
		$[5] = t2;
	} else t2 = $[5];
	return t2;
};
/**
* Renders a single message at the specified index in the current thread.
*/
var ThreadPrimitiveMessageByIndex = (0, react_shim_exports.memo)((t0) => {
	const $ = c(5);
	const { index, components } = t0;
	let t1;
	if ($[0] !== components) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadMessageComponent, { components });
		$[0] = components;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== index || $[3] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageByIndexProvider, {
			index,
			children: t1
		});
		$[2] = index;
		$[3] = t1;
		$[4] = t2;
	} else t2 = $[4];
	return t2;
}, (prev, next) => prev.index === next.index && isComponentsSame(prev.components, next.components));
ThreadPrimitiveMessageByIndex.displayName = "ThreadPrimitive.MessageByIndex";
/**
* Renders the message with the given id in the current thread.
*
* Unlike {@link ThreadPrimitiveMessageByIndex}, this keys off the message id,
* so it stays attached to the same message across reordering and windowing -
* the shape needed to drive a virtualized or custom message list together with
* `unstable_useThreadMessageIds`. A missing or removed id renders `null` rather
* than throwing.
*
* @deprecated Unstable / Experimental - may change in any release.
*
* @example
* ```tsx
* const messageIds = unstable_useThreadMessageIds();
* return messageIds.map((messageId) => (
*   <ThreadPrimitive.Unstable_MessageById
*     key={messageId}
*     messageId={messageId}
*     components={MESSAGE_COMPONENTS}
*   />
* ));
* ```
*/
var ThreadPrimitiveUnstable_MessageById = (0, react_shim_exports.memo)((t0) => {
	const $ = c(7);
	const { messageId, components } = t0;
	let t1;
	if ($[0] !== messageId) {
		t1 = (s) => hasMessageId(s.thread.messages, messageId);
		$[0] = messageId;
		$[1] = t1;
	} else t1 = $[1];
	if (!useAuiState(t1)) return null;
	let t2;
	if ($[2] !== components) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadMessageComponent, { components });
		$[2] = components;
		$[3] = t2;
	} else t2 = $[3];
	let t3;
	if ($[4] !== messageId || $[5] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageByIdProvider, {
			id: messageId,
			children: t2
		});
		$[4] = messageId;
		$[5] = t2;
		$[6] = t3;
	} else t3 = $[6];
	return t3;
}, (prev, next) => prev.messageId === next.messageId && isComponentsSame(prev.components, next.components));
ThreadPrimitiveUnstable_MessageById.displayName = "ThreadPrimitive.Unstable_MessageById";
var ThreadPrimitiveMessagesInner = ({ children }) => {
	const messagesLength = useAuiState((s) => s.thread.messages.length);
	return useMemo(() => {
		if (messagesLength === 0) return null;
		return Array.from({ length: messagesLength }, (_, index) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageByIndexProvider, {
			index,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RenderChildrenWithAccessor, {
				getItemState: (aui) => aui.thread().message({ index }).getState(),
				children: (getItem) => children({ get message() {
					return getItem();
				} })
			})
		}, index));
	}, [messagesLength, children]);
};
/**
* Renders all messages in the current thread.
*
* @example
* ```tsx
* <ThreadPrimitive.Messages>
*   {({ message }) => {
*     if (message.role === "user") return <MyUserMessage />;
*     return <MyAssistantMessage />;
*   }}
* </ThreadPrimitive.Messages>
* ```
*/
var ThreadPrimitiveMessagesImpl = (t0) => {
	const $ = c(4);
	const { components, children } = t0;
	if (components) {
		let t1;
		if ($[0] !== components) {
			t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadPrimitiveMessagesInner, { children: () => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadMessageComponent, { components }) });
			$[0] = components;
			$[1] = t1;
		} else t1 = $[1];
		return t1;
	}
	let t1;
	if ($[2] !== children) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadPrimitiveMessagesInner, { children });
		$[2] = children;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
};
ThreadPrimitiveMessagesImpl.displayName = "ThreadPrimitive.Messages";
var ThreadPrimitiveMessages = (0, react_shim_exports.memo)(ThreadPrimitiveMessagesImpl, (prev, next) => {
	if (prev.children || next.children) return prev.children === next.children;
	return isComponentsSame(prev.components, next.components);
});
function _temp$67(s) {
	return s.message.role;
}
function _temp2$19(s_0) {
	return s_0.message.composer.isEditing;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/utils/getMessageQuote.js
var getMessageQuote = (state) => {
	const metadata = state.message.metadata;
	if (!metadata || typeof metadata !== "object") return void 0;
	return metadata.custom?.quote;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/generativeUI/GenerativeUI.js
/**
* Thrown when a generative-ui spec references a component name that is not
* present in the consumer-provided allowlist. The allowlist is the security
* boundary in the same-realm rendering path — there is no fallback by
* default. Pass `Fallback` to opt into a soft-fail UX.
*/
var GenerativeUIRenderError = class extends Error {
	componentName;
	constructor(componentName, message = `Component "${componentName}" is not in the generative-ui allowlist.`) {
		super(message);
		this.name = "GenerativeUIRenderError";
		this.componentName = componentName;
	}
};
var isObjectNode = (node) => typeof node === "object" && node !== null;
var renderNode$1 = (node, components, Fallback, path) => {
	if (node === void 0 || node === null) return null;
	if (typeof node === "string") return node;
	if (!isObjectNode(node) || !("component" in node)) {
		if (typeof process !== "undefined" && true) console.warn(`[generative-ui] Skipping malformed node at ${path}:`, node);
		return null;
	}
	const { component, props, children, key } = node;
	const Resolved = components[component];
	if (!Resolved) {
		if (Fallback) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Fallback, {
			component,
			props
		}, key ?? path);
		throw new GenerativeUIRenderError(component);
	}
	const renderedChildren = children?.length ? children.map((child, i) => renderNode$1(child, components, Fallback, `${path}/${i}`)) : void 0;
	return (0, react_shim_exports.createElement)(Resolved, {
		...props ?? {},
		key: key ?? path
	}, ...renderedChildren ?? []);
};
var normalizeRoot = (spec) => {
	if (!spec || spec.root === void 0 || spec.root === null) return [];
	const root = spec.root;
	return Array.isArray(root) ? root : [root];
};
/**
* Internal renderer. Resolves a {@link GenerativeUISpec} against the consumer
* allowlist. Used by `MessagePrimitive.GenerativeUI` and by
* `MessagePrimitive.Parts` when handling a `generative-ui` part.
*/
var GenerativeUIRender = (t0) => {
	const $ = c(11);
	const { spec, components, Fallback } = t0;
	let t1;
	if ($[0] !== spec) {
		t1 = normalizeRoot(spec);
		$[0] = spec;
		$[1] = t1;
	} else t1 = $[1];
	const nodes = t1;
	let t2;
	if ($[2] !== Fallback || $[3] !== components || $[4] !== nodes) {
		let t3;
		if ($[6] !== Fallback || $[7] !== components) {
			t3 = (node, i) => renderNode$1(node, components, Fallback, `${i}`);
			$[6] = Fallback;
			$[7] = components;
			$[8] = t3;
		} else t3 = $[8];
		t2 = nodes.map(t3);
		$[2] = Fallback;
		$[3] = components;
		$[4] = nodes;
		$[5] = t2;
	} else t2 = $[5];
	let t3;
	if ($[9] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: t2 });
		$[9] = t2;
		$[10] = t3;
	} else t3 = $[10];
	return t3;
};
GenerativeUIRender.displayName = "GenerativeUIRender";
/**
* Renders a generative-ui message part using a consumer-provided allowlist.
*
* The agent emits a `generative-ui` message part containing a JSON spec
* (see {@link GenerativeUISpec}). This primitive walks the spec and resolves
* each `component` name against the allowlist. Names not in the allowlist
* throw {@link GenerativeUIRenderError} unless a `Fallback` is provided.
*
* Stream-friendly: a partial spec renders progressively as it is filled in.
*
* @example
* ```tsx
* <MessagePrimitive.GenerativeUI
*   components={{ Card: MyCard, Button: MyButton }}
* />
* ```
*/
var MessagePrimitiveGenerativeUI = (t0) => {
	const $ = c(4);
	const { components, spec, Fallback } = t0;
	const storeSpec = useAuiState(_temp$66);
	const partSpec = spec ?? storeSpec;
	if (!partSpec) return null;
	let t1;
	if ($[0] !== Fallback || $[1] !== components || $[2] !== partSpec) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(GenerativeUIRender, {
			spec: partSpec,
			components,
			Fallback
		});
		$[0] = Fallback;
		$[1] = components;
		$[2] = partSpec;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
};
MessagePrimitiveGenerativeUI.displayName = "MessagePrimitive.GenerativeUI";
function _temp$66(s) {
	const part = s.part;
	return part?.type === "generative-ui" ? part.spec : void 0;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/message/MessageParts.js
/**
* Creates a group state manager for a specific part type.
* Returns functions to start, end, and finalize groups.
*/
var createGroupState = (groupType) => {
	let start = -1;
	return {
		startGroup: (index) => {
			if (start === -1) start = index;
		},
		endGroup: (endIndex, ranges) => {
			if (start !== -1) {
				ranges.push({
					type: groupType,
					startIndex: start,
					endIndex
				});
				start = -1;
			}
		},
		finalize: (endIndex, ranges) => {
			if (start !== -1) ranges.push({
				type: groupType,
				startIndex: start,
				endIndex
			});
		}
	};
};
/**
* Groups consecutive tool-call and reasoning message parts into ranges.
* Always groups tool calls and reasoning parts, even if there's only one.
* When useChainOfThought is true, groups tool-call and reasoning parts together.
* `partIds[i]` optionally carries a stable identity for part `i`; group
* ranges derive an `idKey` from their first part's id (first claim wins).
*/
var groupMessageParts = (messageTypes, useChainOfThought, partIds) => {
	const ranges = [];
	if (useChainOfThought) {
		const chainOfThoughtGroup = createGroupState("chainOfThoughtGroup");
		for (let i = 0; i < messageTypes.length; i++) {
			const type = messageTypes[i];
			if (type === "tool-call" || type === "reasoning") chainOfThoughtGroup.startGroup(i);
			else {
				chainOfThoughtGroup.endGroup(i - 1, ranges);
				ranges.push({
					type: "single",
					index: i
				});
			}
		}
		chainOfThoughtGroup.finalize(messageTypes.length - 1, ranges);
	} else {
		const toolGroup = createGroupState("toolGroup");
		const reasoningGroup = createGroupState("reasoningGroup");
		for (let i = 0; i < messageTypes.length; i++) {
			const type = messageTypes[i];
			if (type === "tool-call") {
				reasoningGroup.endGroup(i - 1, ranges);
				toolGroup.startGroup(i);
			} else if (type === "reasoning") {
				toolGroup.endGroup(i - 1, ranges);
				reasoningGroup.startGroup(i);
			} else {
				toolGroup.endGroup(i - 1, ranges);
				reasoningGroup.endGroup(i - 1, ranges);
				ranges.push({
					type: "single",
					index: i
				});
			}
		}
		toolGroup.finalize(messageTypes.length - 1, ranges);
		reasoningGroup.finalize(messageTypes.length - 1, ranges);
	}
	if (partIds) {
		const claimed = /* @__PURE__ */ new Set();
		for (const range of ranges) {
			if (range.type === "single") continue;
			const id = partIds[range.startIndex];
			if (id !== void 0 && !claimed.has(id)) {
				claimed.add(id);
				range.idKey = `id:${id}`;
			}
		}
	}
	return ranges;
};
var useMessagePartsGroups = (useChainOfThought) => {
	const $ = c(10);
	const messageTypes = useAuiState(useShallow(_temp2$18));
	const partIds = useAuiState(useShallow(_temp4$8));
	let t0;
	bb0: {
		if (messageTypes.length === 0) {
			let t1;
			if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
				t1 = [];
				$[0] = t1;
			} else t1 = $[0];
			let t2;
			if ($[1] !== partIds) {
				t2 = {
					ranges: t1,
					partIds
				};
				$[1] = partIds;
				$[2] = t2;
			} else t2 = $[2];
			t0 = t2;
			break bb0;
		}
		let t1;
		if ($[3] !== messageTypes || $[4] !== partIds || $[5] !== useChainOfThought) {
			t1 = groupMessageParts(messageTypes, useChainOfThought, partIds);
			$[3] = messageTypes;
			$[4] = partIds;
			$[5] = useChainOfThought;
			$[6] = t1;
		} else t1 = $[6];
		let t2;
		if ($[7] !== partIds || $[8] !== t1) {
			t2 = {
				ranges: t1,
				partIds
			};
			$[7] = partIds;
			$[8] = t1;
			$[9] = t2;
		} else t2 = $[9];
		t0 = t2;
	}
	return t0;
};
var ToolUIDisplay$1 = (t0) => {
	const $ = c(9);
	let Fallback;
	let props;
	if ($[0] !== t0) {
		({Fallback, ...props} = t0);
		$[0] = t0;
		$[1] = Fallback;
		$[2] = props;
	} else {
		Fallback = $[1];
		props = $[2];
	}
	let t1;
	if ($[3] !== Fallback || $[4] !== props.toolName) {
		t1 = (s) => s.tools.toolUIs[props.toolName]?.[0]?.render ?? Fallback;
		$[3] = Fallback;
		$[4] = props.toolName;
		$[5] = t1;
	} else t1 = $[5];
	const Render = useAuiState(t1);
	if (!Render) return null;
	let t2;
	if ($[6] !== Render || $[7] !== props) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Render, { ...props });
		$[6] = Render;
		$[7] = props;
		$[8] = t2;
	} else t2 = $[8];
	return t2;
};
var getDataRenderer = (dataRenderers, name, inlineFallback) => {
	const named = dataRenderers.renderers[name]?.[0];
	if (named) return named;
	return dataRenderers.fallbacks[0] ?? inlineFallback;
};
var DataUIDisplay$1 = (t0) => {
	const $ = c(9);
	let Fallback;
	let props;
	if ($[0] !== t0) {
		({Fallback, ...props} = t0);
		$[0] = t0;
		$[1] = Fallback;
		$[2] = props;
	} else {
		Fallback = $[1];
		props = $[2];
	}
	let t1;
	if ($[3] !== Fallback || $[4] !== props.name) {
		t1 = (s) => getDataRenderer(s.dataRenderers, props.name, Fallback);
		$[3] = Fallback;
		$[4] = props.name;
		$[5] = t1;
	} else t1 = $[5];
	const Render = useAuiState(t1);
	if (!Render) return null;
	let t2;
	if ($[6] !== Render || $[7] !== props) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Render, { ...props });
		$[6] = Render;
		$[7] = props;
		$[8] = t2;
	} else t2 = $[8];
	return t2;
};
/**
* Platform-agnostic no-op default components.
* Each platform (web, RN) wraps MessagePrimitiveParts with its own defaults.
*/
var defaultComponents$1 = {
	Text: () => null,
	Reasoning: () => null,
	Source: () => null,
	Image: () => null,
	File: () => null,
	Unstable_Audio: () => null,
	ToolGroup: ({ children }) => children,
	ReasoningGroup: ({ children }) => children
};
var MessagePartComponent$1 = (t0) => {
	const $ = c(47);
	const { components: t1 } = t0;
	let t2;
	if ($[0] !== t1) {
		t2 = t1 === void 0 ? {} : t1;
		$[0] = t1;
		$[1] = t2;
	} else t2 = $[1];
	const { Text: t3, Reasoning: t4, Image: t5, Source: t6, File: t7, Unstable_Audio: t8, tools: t9, data, generativeUI } = t2;
	const Text = t3 === void 0 ? defaultComponents$1.Text : t3;
	const Reasoning = t4 === void 0 ? defaultComponents$1.Reasoning : t4;
	const Image = t5 === void 0 ? defaultComponents$1.Image : t5;
	const Source = t6 === void 0 ? defaultComponents$1.Source : t6;
	const File = t7 === void 0 ? defaultComponents$1.File : t7;
	const Audio = t8 === void 0 ? defaultComponents$1.Unstable_Audio : t8;
	let t10;
	if ($[2] !== t9) {
		t10 = t9 === void 0 ? {} : t9;
		$[2] = t9;
		$[3] = t10;
	} else t10 = $[3];
	const tools = t10;
	const aui = useAui();
	const part = useAuiState(_temp5$6);
	const type = part.type;
	if (type === "tool-call") {
		let t11;
		if ($[4] !== aui) {
			t11 = aui.part();
			$[4] = aui;
			$[5] = t11;
		} else t11 = $[5];
		const addResult = t11.addToolResult;
		let t12;
		if ($[6] !== aui) {
			t12 = aui.part();
			$[6] = aui;
			$[7] = t12;
		} else t12 = $[7];
		const resume = t12.resumeToolCall;
		let t13;
		if ($[8] !== aui) {
			t13 = aui.part();
			$[8] = aui;
			$[9] = t13;
		} else t13 = $[9];
		const respondToApproval = t13.respondToToolApproval;
		if ("Override" in tools) {
			let t14;
			if ($[10] !== addResult || $[11] !== part || $[12] !== respondToApproval || $[13] !== resume || $[14] !== tools.Override) {
				t14 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(tools.Override, {
					...part,
					addResult,
					resume,
					respondToApproval
				});
				$[10] = addResult;
				$[11] = part;
				$[12] = respondToApproval;
				$[13] = resume;
				$[14] = tools.Override;
				$[15] = t14;
			} else t14 = $[15];
			return t14;
		}
		const Tool = tools.by_name?.[part.toolName] ?? tools.Fallback;
		let t14;
		if ($[16] !== Tool || $[17] !== addResult || $[18] !== part || $[19] !== respondToApproval || $[20] !== resume) {
			t14 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ToolUIDisplay$1, {
				...part,
				Fallback: Tool,
				addResult,
				resume,
				respondToApproval
			});
			$[16] = Tool;
			$[17] = addResult;
			$[18] = part;
			$[19] = respondToApproval;
			$[20] = resume;
			$[21] = t14;
		} else t14 = $[21];
		return t14;
	}
	if (part.status?.type === "requires-action") throw new Error("Encountered unexpected requires-action status");
	switch (type) {
		case "text": {
			let t11;
			if ($[22] !== Text || $[23] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Text, { ...part });
				$[22] = Text;
				$[23] = part;
				$[24] = t11;
			} else t11 = $[24];
			return t11;
		}
		case "reasoning": {
			let t11;
			if ($[25] !== Reasoning || $[26] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Reasoning, { ...part });
				$[25] = Reasoning;
				$[26] = part;
				$[27] = t11;
			} else t11 = $[27];
			return t11;
		}
		case "source": {
			let t11;
			if ($[28] !== Source || $[29] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Source, { ...part });
				$[28] = Source;
				$[29] = part;
				$[30] = t11;
			} else t11 = $[30];
			return t11;
		}
		case "image": {
			let t11;
			if ($[31] !== Image || $[32] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Image, { ...part });
				$[31] = Image;
				$[32] = part;
				$[33] = t11;
			} else t11 = $[33];
			return t11;
		}
		case "file": {
			let t11;
			if ($[34] !== File || $[35] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(File, { ...part });
				$[34] = File;
				$[35] = part;
				$[36] = t11;
			} else t11 = $[36];
			return t11;
		}
		case "audio": {
			let t11;
			if ($[37] !== Audio || $[38] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Audio, { ...part });
				$[37] = Audio;
				$[38] = part;
				$[39] = t11;
			} else t11 = $[39];
			return t11;
		}
		case "data": {
			const Data = data?.by_name?.[part.name] ?? data?.Fallback;
			let t11;
			if ($[40] !== Data || $[41] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DataUIDisplay$1, {
					...part,
					Fallback: Data
				});
				$[40] = Data;
				$[41] = part;
				$[42] = t11;
			} else t11 = $[42];
			return t11;
		}
		case "generative-ui": {
			if (!generativeUI?.components) {
				if (typeof process !== "undefined" && true) console.warn("MessagePrimitive.Parts received a generative-ui part but no `components.generativeUI.components` allowlist was provided. Pass an allowlist or render with <MessagePrimitive.GenerativeUI />.");
				return null;
			}
			const t11 = part;
			let t12;
			if ($[43] !== generativeUI.Fallback || $[44] !== generativeUI.components || $[45] !== t11.spec) {
				t12 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(GenerativeUIRender, {
					spec: t11.spec,
					components: generativeUI.components,
					Fallback: generativeUI.Fallback
				});
				$[43] = generativeUI.Fallback;
				$[44] = generativeUI.components;
				$[45] = t11.spec;
				$[46] = t12;
			} else t12 = $[46];
			return t12;
		}
		default:
			console.warn(`Unknown message part type: ${type}`);
			return null;
	}
};
/**
* Renders a single message part at the specified index.
*/
var MessagePrimitivePartByIndex = (0, react_shim_exports.memo)((t0) => {
	const $ = c(5);
	const { index, components } = t0;
	let t1;
	if ($[0] !== components) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePartComponent$1, { components });
		$[0] = components;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== index || $[3] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(PartByIndexProvider, {
			index,
			children: t1
		});
		$[2] = index;
		$[3] = t1;
		$[4] = t2;
	} else t2 = $[4];
	return t2;
}, (prev, next) => prev.index === next.index && prev.components?.Text === next.components?.Text && prev.components?.Reasoning === next.components?.Reasoning && prev.components?.Source === next.components?.Source && prev.components?.Image === next.components?.Image && prev.components?.File === next.components?.File && prev.components?.Unstable_Audio === next.components?.Unstable_Audio && prev.components?.tools === next.components?.tools && prev.components?.data === next.components?.data && prev.components?.generativeUI === next.components?.generativeUI && prev.components?.ToolGroup === next.components?.ToolGroup && prev.components?.ReasoningGroup === next.components?.ReasoningGroup);
MessagePrimitivePartByIndex.displayName = "MessagePrimitive.PartByIndex";
var EmptyPartFallback$1 = (t0) => {
	const $ = c(6);
	const { status, component: Component } = t0;
	const t1 = status.type === "running";
	let t2;
	if ($[0] !== Component || $[1] !== status) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Component, {
			type: "text",
			text: "",
			status
		});
		$[0] = Component;
		$[1] = status;
		$[2] = t2;
	} else t2 = $[2];
	let t3;
	if ($[3] !== t1 || $[4] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TextMessagePartProvider, {
			text: "",
			isRunning: t1,
			children: t2
		});
		$[3] = t1;
		$[4] = t2;
		$[5] = t3;
	} else t3 = $[5];
	return t3;
};
var COMPLETE_STATUS$2 = Object.freeze({ type: "complete" });
var RUNNING_STATUS = Object.freeze({ type: "running" });
var EmptyPartsImpl$1 = (t0) => {
	const $ = c(6);
	const { components } = t0;
	const status = useAuiState(_temp6$6);
	if (components?.Empty) {
		let t1;
		if ($[0] !== components.Empty || $[1] !== status) {
			t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(components.Empty, { status });
			$[0] = components.Empty;
			$[1] = status;
			$[2] = t1;
		} else t1 = $[2];
		return t1;
	}
	if (status.type !== "running") return null;
	const t1 = components?.Text ?? defaultComponents$1.Text;
	let t2;
	if ($[3] !== status || $[4] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(EmptyPartFallback$1, {
			status,
			component: t1
		});
		$[3] = status;
		$[4] = t1;
		$[5] = t2;
	} else t2 = $[5];
	return t2;
};
var EmptyParts$1 = (0, react_shim_exports.memo)(EmptyPartsImpl$1, (prev, next) => prev.components?.Empty === next.components?.Empty && prev.components?.Text === next.components?.Text);
var ConditionalEmptyImpl = (t0) => {
	const $ = c(4);
	const { components, enabled } = t0;
	let t1;
	if ($[0] !== enabled) {
		t1 = (s) => {
			if (!enabled) return false;
			if (s.message.parts.length === 0) return false;
			const lastPart = s.message.parts[s.message.parts.length - 1];
			return lastPart?.type !== "text" && lastPart?.type !== "reasoning";
		};
		$[0] = enabled;
		$[1] = t1;
	} else t1 = $[1];
	if (!useAuiState(t1)) return null;
	let t2;
	if ($[2] !== components) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(EmptyParts$1, { components });
		$[2] = components;
		$[3] = t2;
	} else t2 = $[3];
	return t2;
};
var ConditionalEmpty = (0, react_shim_exports.memo)(ConditionalEmptyImpl, (prev, next) => prev.enabled === next.enabled && prev.components?.Empty === next.components?.Empty && prev.components?.Text === next.components?.Text);
var QuoteRendererImpl = (t0) => {
	const $ = c(4);
	const { Quote } = t0;
	const quoteInfo = useAuiState(getMessageQuote);
	if (!quoteInfo) return null;
	let t1;
	if ($[0] !== Quote || $[1] !== quoteInfo.messageId || $[2] !== quoteInfo.text) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Quote, {
			text: quoteInfo.text,
			messageId: quoteInfo.messageId
		});
		$[0] = Quote;
		$[1] = quoteInfo.messageId;
		$[2] = quoteInfo.text;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
};
var QuoteRenderer = (0, react_shim_exports.memo)(QuoteRendererImpl);
function resolveToolRender(toolsState, part) {
	const named = toolsState.toolUIs[part.toolName]?.[0]?.render ?? null;
	if (named) return named;
	if (isMcpAppUri(part.mcp?.app?.resourceUri) && toolsState.mcpApp) return toolsState.mcpApp.render;
	return null;
}
/**
* Stable propless component that renders the registered tool UI for the
* current part context. Reads tool registry and part state from context.
*/
var RegisteredToolUI = () => {
	const $ = c(12);
	const aui = useAui();
	const part = useAuiState(_temp7$6);
	const Render = useAuiState(_temp8$5);
	if (!Render || part.type !== "tool-call") return null;
	let t0;
	if ($[0] !== aui) {
		t0 = aui.part();
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const t1 = t0.addToolResult;
	let t2;
	if ($[2] !== aui) {
		t2 = aui.part();
		$[2] = aui;
		$[3] = t2;
	} else t2 = $[3];
	const t3 = t2.resumeToolCall;
	let t4;
	if ($[4] !== aui) {
		t4 = aui.part();
		$[4] = aui;
		$[5] = t4;
	} else t4 = $[5];
	let t5;
	if ($[6] !== Render || $[7] !== part || $[8] !== t0.addToolResult || $[9] !== t2.resumeToolCall || $[10] !== t4.respondToToolApproval) {
		t5 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Render, {
			...part,
			addResult: t1,
			resume: t3,
			respondToApproval: t4.respondToToolApproval
		});
		$[6] = Render;
		$[7] = part;
		$[8] = t0.addToolResult;
		$[9] = t2.resumeToolCall;
		$[10] = t4.respondToToolApproval;
		$[11] = t5;
	} else t5 = $[11];
	return t5;
};
/**
* Stable propless component that renders the registered data renderer UI
* for the current part context.
*/
var RegisteredDataRendererUI = () => {
	const $ = c(3);
	const part = useAuiState(_temp9$5);
	const Render = useAuiState(_temp0$5);
	if (!Render || part.type !== "data") return null;
	const t0 = part;
	let t1;
	if ($[0] !== Render || $[1] !== t0) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Render, { ...t0 });
		$[0] = Render;
		$[1] = t0;
		$[2] = t1;
	} else t1 = $[2];
	return t1;
};
/**
* Fallback component rendered when the children render function returns null.
* Renders registered tool/data UIs via context.
* For all other part types, renders nothing.
*
* This allows users to write:
*   {({ part }) => {
*     if (part.type === "text") return <MyText />;
*     return null; // tool UIs and data UIs still render via registry
*   }}
*
* To explicitly render nothing (suppressing registered UIs), return <></>.
*/
var DefaultPartFallback = () => {
	const $ = c(2);
	const partType = useAuiState(_temp1$5);
	if (partType === "tool-call") {
		let t0;
		if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
			t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RegisteredToolUI, {});
			$[0] = t0;
		} else t0 = $[0];
		return t0;
	}
	if (partType === "data") {
		let t0;
		if ($[1] === Symbol.for("react.memo_cache_sentinel")) {
			t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RegisteredDataRendererUI, {});
			$[1] = t0;
		} else t0 = $[1];
		return t0;
	}
	return null;
};
var EMPTY_RUNNING_TEXT_PART = Object.freeze({
	type: "text",
	text: "",
	status: RUNNING_STATUS
});
/**
* @internal
* Renders a single part by index, calling `children` with the
* {@link EnrichedPartState} (tool/data UI enrichments + addResult/resume
* for tool calls). Shared between `<MessagePrimitive.Parts>` and
* `<MessagePrimitive.GroupedParts>`. Returns whatever `children`
* returns — callers decide how to handle a `null` return.
*/
var MessagePartChildren = ({ index, children }) => {
	const aui = useAui();
	const dataRenderers = useAuiState((s) => s.dataRenderers);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(PartByIndexProvider, {
		index,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RenderChildrenWithAccessor, {
			getItemState: (aui_0) => aui_0.message().part({ index }).getState(),
			children: (getItem) => children({ get part() {
				const state = getItem();
				if (state.type === "tool-call") {
					const hasUI = resolveToolRender(aui.tools().getState(), state) !== null;
					const partMethods = aui.message().part({ index });
					return {
						...state,
						toolUI: hasUI ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RegisteredToolUI, {}) : null,
						addResult: partMethods.addToolResult,
						resume: partMethods.resumeToolCall,
						respondToApproval: partMethods.respondToToolApproval
					};
				}
				if (state.type === "data") {
					const hasUI = getDataRenderer(dataRenderers, state.name, void 0) !== void 0;
					return {
						...state,
						dataRendererUI: hasUI ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RegisteredDataRendererUI, {}) : null
					};
				}
				return state;
			} })
		})
	});
};
var MessagePrimitivePartsInner = (t0) => {
	const $ = c(9);
	const { children } = t0;
	const contentLength = useAuiState(_temp10$3);
	const isRunning = useAuiState(_temp11$3);
	const isEmptyRunning = contentLength === 0 && isRunning;
	if (contentLength === 0) {
		if (!isEmptyRunning) return null;
		let t1;
		if ($[0] !== children) {
			t1 = children({ part: EMPTY_RUNNING_TEXT_PART });
			$[0] = children;
			$[1] = t1;
		} else t1 = $[1];
		let t2;
		if ($[2] !== t1) {
			t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TextMessagePartProvider, {
				text: "",
				isRunning: true,
				children: t1
			});
			$[2] = t1;
			$[3] = t2;
		} else t2 = $[3];
		return t2;
	}
	let t1;
	if ($[4] !== children || $[5] !== contentLength) {
		let t2;
		if ($[7] !== children) {
			t2 = (_, index) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePartChildren, {
				index,
				children: (value) => children(value) ?? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DefaultPartFallback, {})
			}, index);
			$[7] = children;
			$[8] = t2;
		} else t2 = $[8];
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: Array.from({ length: contentLength }, t2) });
		$[4] = children;
		$[5] = contentLength;
		$[6] = t1;
	} else t1 = $[6];
	return t1;
};
/**
* Renders the parts of a message with support for multiple content types.
*
* This is the platform-agnostic base. Each platform wraps this with its own
* default components (web uses `<p>`, `<span>`; RN would use `<Text>`, etc.).
*/
var MessagePrimitiveParts$1 = (t0) => {
	const $ = c(5);
	const { components, unstable_showEmptyOnNonTextEnd: t1, children } = t0;
	const unstable_showEmptyOnNonTextEnd = t1 === void 0 ? true : t1;
	if (children) {
		let t2;
		if ($[0] !== children) {
			t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitivePartsInner, { children });
			$[0] = children;
			$[1] = t2;
		} else t2 = $[1];
		return t2;
	}
	let t2;
	if ($[2] !== components || $[3] !== unstable_showEmptyOnNonTextEnd) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitivePartsCompat, {
			components,
			unstable_showEmptyOnNonTextEnd
		});
		$[2] = components;
		$[3] = unstable_showEmptyOnNonTextEnd;
		$[4] = t2;
	} else t2 = $[4];
	return t2;
};
MessagePrimitiveParts$1.displayName = "MessagePrimitive.Parts";
var MessagePrimitivePartsCompat = (t0) => {
	const $ = c(15);
	const { components, unstable_showEmptyOnNonTextEnd } = t0;
	const contentLength = useAuiState(_temp12$2);
	const { ranges: messageRanges, partIds } = useMessagePartsGroups(!!components?.ChainOfThought);
	let t1;
	bb0: {
		if (contentLength === 0) {
			let t2;
			if ($[0] !== components) {
				t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(EmptyParts$1, { components });
				$[0] = components;
				$[1] = t2;
			} else t2 = $[1];
			t1 = t2;
			break bb0;
		}
		let t2;
		if ($[2] !== components || $[3] !== messageRanges || $[4] !== partIds) {
			const claimed = /* @__PURE__ */ new Set();
			const toolLeafKey = (partIndex) => {
				const id = partIds[partIndex];
				if (id !== void 0 && !claimed.has(id)) {
					claimed.add(id);
					return `part-id:${id}`;
				}
				return `part-${partIndex}`;
			};
			t2 = messageRanges.map((range) => {
				if (range.type === "single") return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitivePartByIndex, {
					index: range.index,
					components
				}, range.index);
				else if (range.type === "chainOfThoughtGroup") {
					const ChainOfThoughtComponent = components?.ChainOfThought;
					if (!ChainOfThoughtComponent) return null;
					return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ChainOfThoughtByIndicesProvider, {
						startIndex: range.startIndex,
						endIndex: range.endIndex,
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ChainOfThoughtComponent, {})
					}, `chainOfThought-${range.idKey ?? range.startIndex}`);
				} else if (range.type === "toolGroup") return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(components?.ToolGroup ?? defaultComponents$1.ToolGroup, {
					startIndex: range.startIndex,
					endIndex: range.endIndex,
					children: Array.from({ length: range.endIndex - range.startIndex + 1 }, (_, i) => {
						const partIndex_0 = range.startIndex + i;
						return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitivePartByIndex, {
							index: partIndex_0,
							components
						}, toolLeafKey(partIndex_0));
					})
				}, `tool-${range.idKey ?? range.startIndex}`);
				else return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(components?.ReasoningGroup ?? defaultComponents$1.ReasoningGroup, {
					startIndex: range.startIndex,
					endIndex: range.endIndex,
					children: Array.from({ length: range.endIndex - range.startIndex + 1 }, (__0, i_0) => {
						const partIndex_1 = range.startIndex + i_0;
						return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitivePartByIndex, {
							index: partIndex_1,
							components
						}, `part-${partIndex_1}`);
					})
				}, `reasoning-${range.startIndex}`);
			});
			$[2] = components;
			$[3] = messageRanges;
			$[4] = partIds;
			$[5] = t2;
		} else t2 = $[5];
		t1 = t2;
	}
	const partsElements = t1;
	let t2;
	if ($[6] !== components) {
		t2 = components?.Quote && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(QuoteRenderer, { Quote: components.Quote });
		$[6] = components;
		$[7] = t2;
	} else t2 = $[7];
	let t3;
	if ($[8] !== components || $[9] !== unstable_showEmptyOnNonTextEnd) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ConditionalEmpty, {
			components,
			enabled: unstable_showEmptyOnNonTextEnd
		});
		$[8] = components;
		$[9] = unstable_showEmptyOnNonTextEnd;
		$[10] = t3;
	} else t3 = $[10];
	let t4;
	if ($[11] !== partsElements || $[12] !== t2 || $[13] !== t3) {
		t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
			t2,
			partsElements,
			t3
		] });
		$[11] = partsElements;
		$[12] = t2;
		$[13] = t3;
		$[14] = t4;
	} else t4 = $[14];
	return t4;
};
function _temp$65(c) {
	return c.type;
}
function _temp2$18(s) {
	return s.message.parts.map(_temp$65);
}
function _temp3$9(c_0) {
	return c_0.type === "tool-call" ? c_0.toolCallId : void 0;
}
function _temp4$8(s_0) {
	return s_0.message.parts.map(_temp3$9);
}
function _temp5$6(s) {
	return s.part;
}
function _temp6$6(s) {
	return s.message.status ?? COMPLETE_STATUS$2;
}
function _temp7$6(s) {
	return s.part;
}
function _temp8$5(s_0) {
	return s_0.part.type === "tool-call" ? resolveToolRender(s_0.tools, s_0.part) : null;
}
function _temp9$5(s) {
	return s.part;
}
function _temp0$5(s_0) {
	return s_0.part.type === "data" ? getDataRenderer(s_0.dataRenderers, s_0.part.name, void 0) ?? null : null;
}
function _temp1$5(s) {
	return s.part.type;
}
function _temp10$3(s) {
	return s.message.parts.length;
}
function _temp11$3(s_0) {
	return (s_0.message.status?.type ?? "complete") === "running";
}
function _temp12$2(s) {
	return s.message.parts.length;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/utils/groupParts.js
/**
* Hierarchical adjacent-coalescing grouping for message parts.
*
* Given a group path per part (from `groupBy`), builds a tree of group
* nodes wrapping individual parts. Adjacent parts sharing a path prefix
* coalesce into the same group; ungrouped parts are direct children of
* the root.
*
* Each node gets a structural `nodeKey` built from sibling indices
* (`"0.1.0"`), stable under append-only streaming.
*/
/**
* Symbol attached to memoizable `groupBy` functions (e.g. those returned
* by {@link groupPartByType}). Carries a string fingerprint of the config
* so `MessagePrimitive.GroupedParts` can memo the tree on
* `[parts, memoKey]` across renders — even when the helper call site
* reconstructs the function each render.
*/
var GROUPBY_MEMO_KEY = Symbol.for("@assistant-ui/groupBy.memoKey");
/**
* Build a `groupBy` from a `part.type → group-key path` lookup.
* Parts whose type isn't in the map are left ungrouped. The returned
* function carries a stable {@link GROUPBY_MEMO_KEY} fingerprint so
* `<MessagePrimitive.GroupedParts>` can memoize its tree across renders.
*
* The synthetic `"standalone-tool-call"` key matches tool calls that should
* render outside the chain-of-thought grouping. MCP-app calls are detected from
* the part alone; the registry-driven cases (human tools, the generative-UI
* tool, `display: "standalone"` opt-ins) are resolved from the
* {@link GroupByContext} that `<MessagePrimitive.GroupedParts>` passes to the
* `groupBy` function — the helper needs nothing threaded into it.
*
* @example
* ```tsx
* <MessagePrimitive.GroupedParts
*   groupBy={groupPartByType({
*     reasoning: ["group-thought", "group-reasoning"],
*     "tool-call": ["group-thought", "group-tool"],
*     "standalone-tool-call": [],
*   })}
* >
*   {({ part, children }) => { ... }}
* </MessagePrimitive.GroupedParts>
* ```
*/
var groupPartByType = (map) => {
	const lookup = map;
	const fn = ((part, context) => {
		if (part.type === "tool-call") {
			const isMcpApp = isMcpAppUri(part.mcp?.app?.resourceUri);
			if ((isMcpApp || (context?.toolUIs?.[part.toolName]?.[0]?.standalone ?? false)) && lookup["standalone-tool-call"] !== void 0) return lookup["standalone-tool-call"];
			if (isMcpApp && lookup["mcp-app"] !== void 0) return lookup["mcp-app"];
		}
		return lookup[part.type] ?? [];
	});
	const sortedEntries = Object.keys(map).sort().map((k) => [k, map[k]]);
	fn[GROUPBY_MEMO_KEY] = `groupPartByType:${JSON.stringify(sortedEntries)}`;
	return fn;
};
var makeChildNodeKey = (parent) => {
	const idx = parent.nextChildIdx++;
	return parent.nodeKey === "" ? String(idx) : `${parent.nodeKey}.${idx}`;
};
var claimIdKey = (frame, id) => {
	if (id === void 0 || frame.claimed.has(id)) return void 0;
	frame.claimed.add(id);
	return `id:${id}`;
};
/**
* Build the group tree from an array of normalized group paths.
* `paths[i]` is the path for part `i`. The output tree contains one
* `part` node per part and one `group` node per coalesced run.
* `partIds[i]` optionally carries a stable identity for part `i` (e.g. a
* tool call id), from which nodes derive an `idKey`.
*/
var buildGroupTree = (paths, partIds) => {
	const root = {
		key: "",
		nodeKey: "",
		indices: [],
		children: [],
		nextChildIdx: 0,
		claimed: /* @__PURE__ */ new Set()
	};
	const stack = [root];
	const closeTop = () => {
		const closing = stack.pop();
		const parent = stack[stack.length - 1];
		parent.children.push({
			type: "group",
			key: closing.key,
			nodeKey: closing.nodeKey,
			idKey: claimIdKey(parent, partIds?.[closing.indices[0]]),
			indices: closing.indices,
			children: closing.children
		});
	};
	for (let i = 0; i < paths.length; i++) {
		const path = paths[i];
		let common = 0;
		while (common < stack.length - 1 && common < path.length && stack[common + 1].key === path[common]) common++;
		while (stack.length - 1 > common) closeTop();
		while (stack.length - 1 < path.length) {
			const parent = stack[stack.length - 1];
			stack.push({
				key: path[stack.length - 1],
				nodeKey: makeChildNodeKey(parent),
				indices: [],
				children: [],
				nextChildIdx: 0,
				claimed: /* @__PURE__ */ new Set()
			});
		}
		const top = stack[stack.length - 1];
		top.children.push({
			type: "part",
			index: i,
			nodeKey: makeChildNodeKey(top),
			idKey: claimIdKey(top, partIds?.[i])
		});
		for (let s = 1; s < stack.length; s++) stack[s].indices.push(i);
	}
	while (stack.length > 1) closeTop();
	return root.children;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/message/MessageGroupedParts.js
var COMPLETE_STATUS$1 = Object.freeze({ type: "complete" });
var shouldShowIndicator = (mode, parts, isRunning) => {
	if (!isRunning) return false;
	switch (mode) {
		case "never": return false;
		case "always": return true;
		case "empty": return parts.length === 0;
		case "no-text": {
			const last = parts[parts.length - 1];
			return last === void 0 || last.type !== "text" && last.type !== "reasoning";
		}
	}
};
/**
* `children` placeholder passed for leaf-part renders. Leaf parts have no
* inner subtree; rendering this sentinel signals the consumer wrote
* `default: return children;` and accidentally fell through for a part —
* surface the bug loudly instead of silently rendering nothing.
*/
var PartChildrenSentinel = () => {
	throw new Error("MessagePrimitive.GroupedParts: rendered `children` under a leaf part. `children` is only meaningful for `group-…` cases — add a matching case for the part type or return `null` to skip it.");
};
var renderNode = (node, parts, render) => {
	if (node.type === "part") return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePartChildren, {
		index: node.index,
		children: ({ part }) => render({
			part,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(PartChildrenSentinel, {})
		})
	}, node.idKey ? `part-${node.idKey}` : `part-${node.index}`);
	const status = parts[node.indices.at(-1)]?.status ?? COMPLETE_STATUS$1;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(react_shim_exports.Fragment, { children: render({
		part: {
			type: node.key,
			status,
			indices: node.indices
		},
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: node.children.map((child) => renderNode(child, parts, render)) })
	}) }, node.idKey ?? node.nodeKey);
};
/**
* Groups adjacent message parts into a tree of coalesced runs and
* renders each node — group or part — through a single `children`
* function.
*
* The render function receives `{ part, children }` where `part.type`
* is either a `"group-…"` literal (for a group, `children` is the
* recursively-rendered subtree) or a real part type (`"text"`,
* `"tool-call"`, …) for a leaf (`children` is a sentinel that throws
* if rendered — use `part.type` to distinguish).
*
* @example
* ```tsx
* <MessagePrimitive.GroupedParts
*   groupBy={groupPartByType({
*     reasoning: ["group-thought", "group-reasoning"],
*     "tool-call": ["group-thought", "group-tool"],
*   })}
* >
*   {({ part, children }) => {
*     switch (part.type) {
*       case "group-thought":   return <Thought>{children}</Thought>;
*       case "group-reasoning": return <Reasoning>{children}</Reasoning>;
*       case "group-tool":      return <ToolStack>{children}</ToolStack>;
*       case "text":            return <MarkdownText />;
*       case "tool-call":       return part.toolUI ?? <ToolFallback {...part} />;
*       case "indicator":       return <LoadingDots />;
*       default:                return null;
*     }
*   }}
* </MessagePrimitive.GroupedParts>
* ```
*/
var MessagePrimitiveGroupedParts = ({ groupBy, indicator = "no-text", children }) => {
	const parts = useAuiState(useShallow((s) => s.message.parts));
	const toolUIs = useAuiState((s_0) => s_0.tools.toolUIs);
	const isRunning = useAuiState((s_1) => indicator === "never" ? false : s_1.message.status?.type === "running");
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [useMemo(() => {
		const context = { toolUIs };
		return buildGroupTree(parts.map((part) => groupBy(part, context) ?? []), parts.map((part_0) => part_0.type === "tool-call" ? part_0.toolCallId : void 0));
	}, [
		parts,
		groupBy[GROUPBY_MEMO_KEY] ?? groupBy,
		toolUIs
	]).map((node) => renderNode(node, parts, children)), shouldShowIndicator(indicator, parts, isRunning) && children({
		part: { type: "indicator" },
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(PartChildrenSentinel, {})
	})] });
};
MessagePrimitiveGroupedParts.displayName = "MessagePrimitive.GroupedParts";
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/message/MessageQuote.js
/**
* Renders a quote block if the message has quote metadata.
* Place this above `MessagePrimitive.Parts` in your message layout.
*
* @example
* ```tsx
* <MessagePrimitive.Quote>
*   {({ text, messageId }) => <QuoteBlock text={text} messageId={messageId} />}
* </MessagePrimitive.Quote>
* <MessagePrimitive.Parts>
*   {({ part }) => { ... }}
* </MessagePrimitive.Parts>
* ```
*/
var MessagePrimitiveQuoteImpl = (t0) => {
	const $ = c(5);
	const { children } = t0;
	const quoteInfo = useAuiState(getMessageQuote);
	if (!quoteInfo) return null;
	let t1;
	if ($[0] !== children || $[1] !== quoteInfo) {
		t1 = children(quoteInfo);
		$[0] = children;
		$[1] = quoteInfo;
		$[2] = t1;
	} else t1 = $[2];
	let t2;
	if ($[3] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: t1 });
		$[3] = t1;
		$[4] = t2;
	} else t2 = $[4];
	return t2;
};
var MessagePrimitiveQuote = (0, react_shim_exports.memo)(MessagePrimitiveQuoteImpl);
MessagePrimitiveQuote.displayName = "MessagePrimitive.Quote";
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/message/MessageAttachments.js
var getComponent$1 = (components, attachment) => {
	switch (attachment.type) {
		case "image": return components?.Image ?? components?.Attachment;
		case "document": return components?.Document ?? components?.Attachment;
		case "file": return components?.File ?? components?.Attachment;
		default: return components?.Attachment;
	}
};
var AttachmentComponent$1 = (t0) => {
	const $ = c(5);
	const { components } = t0;
	const attachment = useAuiState(_temp$64);
	if (!attachment) return null;
	const t1 = attachment;
	let t2;
	if ($[0] !== components || $[1] !== t1) {
		t2 = getComponent$1(components, t1);
		$[0] = components;
		$[1] = t1;
		$[2] = t2;
	} else t2 = $[2];
	const Component = t2;
	if (!Component) return null;
	let t3;
	if ($[3] !== Component) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Component, {});
		$[3] = Component;
		$[4] = t3;
	} else t3 = $[4];
	return t3;
};
/**
* Renders a single attachment at the specified index within the current message.
*/
var MessagePrimitiveAttachmentByIndex = (0, react_shim_exports.memo)((t0) => {
	const $ = c(5);
	const { index, components } = t0;
	let t1;
	if ($[0] !== components) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AttachmentComponent$1, { components });
		$[0] = components;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== index || $[3] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageAttachmentByIndexProvider, {
			index,
			children: t1
		});
		$[2] = index;
		$[3] = t1;
		$[4] = t2;
	} else t2 = $[4];
	return t2;
}, (prev, next) => prev.index === next.index && prev.components?.Image === next.components?.Image && prev.components?.Document === next.components?.Document && prev.components?.File === next.components?.File && prev.components?.Attachment === next.components?.Attachment);
MessagePrimitiveAttachmentByIndex.displayName = "MessagePrimitive.AttachmentByIndex";
var MessagePrimitiveAttachmentsInner = ({ children }) => {
	const attachmentsCount = useAuiState((s) => {
		if (s.message.role !== "user") return 0;
		return (s.message.attachments ?? []).length;
	});
	return useMemo(() => Array.from({ length: attachmentsCount }, (_, index) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageAttachmentByIndexProvider, {
		index,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RenderChildrenWithAccessor, {
			getItemState: (aui) => aui.message().attachment({ index }).getState(),
			children: (getItem) => children({ get attachment() {
				return getItem();
			} })
		})
	}, index)), [attachmentsCount, children]);
};
var MessagePrimitiveAttachments = (t0) => {
	const $ = c(4);
	const { components, children } = t0;
	if (components) {
		let t1;
		if ($[0] !== components) {
			t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitiveAttachmentsInner, { children: (t2) => {
				const { attachment } = t2;
				const Component = getComponent$1(components, attachment);
				if (!Component) return null;
				return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Component, {});
			} });
			$[0] = components;
			$[1] = t1;
		} else t1 = $[1];
		return t1;
	}
	let t1;
	if ($[2] !== children) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitiveAttachmentsInner, { children });
		$[2] = children;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
};
MessagePrimitiveAttachments.displayName = "MessagePrimitive.Attachments";
function _temp$64(s) {
	return s.attachment;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/composer/ComposerAttachments.js
var getComponent = (components, attachment) => {
	switch (attachment.type) {
		case "image": return components?.Image ?? components?.Attachment;
		case "document": return components?.Document ?? components?.Attachment;
		case "file": return components?.File ?? components?.Attachment;
		default: return components?.Attachment;
	}
};
var AttachmentComponent = (t0) => {
	const $ = c(5);
	const { components } = t0;
	const attachment = useAuiState(_temp$63);
	if (!attachment) return null;
	let t1;
	if ($[0] !== attachment || $[1] !== components) {
		t1 = getComponent(components, attachment);
		$[0] = attachment;
		$[1] = components;
		$[2] = t1;
	} else t1 = $[2];
	const Component = t1;
	if (!Component) return null;
	let t2;
	if ($[3] !== Component) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Component, {});
		$[3] = Component;
		$[4] = t2;
	} else t2 = $[4];
	return t2;
};
/**
* Renders a single attachment at the specified index within the composer.
*/
var ComposerPrimitiveAttachmentByIndex = (0, react_shim_exports.memo)((t0) => {
	const $ = c(5);
	const { index, components } = t0;
	let t1;
	if ($[0] !== components) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AttachmentComponent, { components });
		$[0] = components;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== index || $[3] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ComposerAttachmentByIndexProvider, {
			index,
			children: t1
		});
		$[2] = index;
		$[3] = t1;
		$[4] = t2;
	} else t2 = $[4];
	return t2;
}, (prev, next) => prev.index === next.index && prev.components?.Image === next.components?.Image && prev.components?.Document === next.components?.Document && prev.components?.File === next.components?.File && prev.components?.Attachment === next.components?.Attachment);
ComposerPrimitiveAttachmentByIndex.displayName = "ComposerPrimitive.AttachmentByIndex";
var ComposerPrimitiveAttachmentsInner = ({ children }) => {
	const attachmentsCount = useAuiState((s) => s.composer.attachments.length);
	return useMemo(() => Array.from({ length: attachmentsCount }, (_, index) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ComposerAttachmentByIndexProvider, {
		index,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RenderChildrenWithAccessor, {
			getItemState: (aui) => aui.composer().attachment({ index }).getState(),
			children: (getItem) => children({ get attachment() {
				return getItem();
			} })
		})
	}, index)), [attachmentsCount, children]);
};
var ComposerPrimitiveAttachments = (t0) => {
	const $ = c(4);
	const { components, children } = t0;
	if (components) {
		let t1;
		if ($[0] !== components) {
			t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ComposerPrimitiveAttachmentsInner, { children: (t2) => {
				const { attachment } = t2;
				const Component = getComponent(components, attachment);
				if (!Component) return null;
				return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Component, {});
			} });
			$[0] = components;
			$[1] = t1;
		} else t1 = $[1];
		return t1;
	}
	let t1;
	if ($[2] !== children) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ComposerPrimitiveAttachmentsInner, { children });
		$[2] = children;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
};
ComposerPrimitiveAttachments.displayName = "ComposerPrimitive.Attachments";
function _temp$63(s) {
	return s.attachment;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/composer/ComposerQueue.js
var ComposerPrimitiveQueueInner = ({ children }) => {
	const queue = useAuiState((s) => s.composer.queue.length);
	return useMemo(() => Array.from({ length: queue }, (_, index) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(QueueItemByIndexProvider, {
		index,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RenderChildrenWithAccessor, {
			getItemState: (aui) => aui.composer().queueItem({ index }).getState(),
			children: (getItem) => children({ get queueItem() {
				return getItem();
			} })
		})
	}, index)), [queue, children]);
};
/**
* Renders all queue items in the composer.
*
* @example
* ```tsx
* <ComposerPrimitive.Queue>
*   {({ queueItem }) => (
*     <div>
*       <QueueItemPrimitive.Text />
*       <QueueItemPrimitive.Steer>Run Now</QueueItemPrimitive.Steer>
*     </div>
*   )}
* </ComposerPrimitive.Queue>
* ```
*/
var ComposerPrimitiveQueue = (0, react_shim_exports.memo)(ComposerPrimitiveQueueInner);
ComposerPrimitiveQueue.displayName = "ComposerPrimitive.Queue";
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/threadList/ThreadListItems.js
/**
* Renders a single thread list item at the specified index.
*/
var ThreadListPrimitiveItemByIndex = (0, react_shim_exports.memo)((t0) => {
	const $ = c(6);
	const { index, archived: t1, components } = t0;
	const archived = t1 === void 0 ? false : t1;
	const ThreadListItemComponent = components.ThreadListItem;
	let t2;
	if ($[0] !== ThreadListItemComponent) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadListItemComponent, {});
		$[0] = ThreadListItemComponent;
		$[1] = t2;
	} else t2 = $[1];
	let t3;
	if ($[2] !== archived || $[3] !== index || $[4] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadListItemByIndexProvider, {
			index,
			archived,
			children: t2
		});
		$[2] = archived;
		$[3] = index;
		$[4] = t2;
		$[5] = t3;
	} else t3 = $[5];
	return t3;
}, (prev, next) => prev.index === next.index && prev.archived === next.archived && prev.components.ThreadListItem === next.components.ThreadListItem);
ThreadListPrimitiveItemByIndex.displayName = "ThreadListPrimitive.ItemByIndex";
var ThreadListPrimitiveItemsInner = ({ archived, children }) => {
	const contentLength = useAuiState((s) => archived ? s.threads.archivedThreadIds.length : s.threads.threadIds.length);
	return useMemo(() => Array.from({ length: contentLength }, (_, index) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadListItemByIndexProvider, {
		index,
		archived,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RenderChildrenWithAccessor, {
			getItemState: (aui) => aui.threads().item({
				index,
				archived
			}).getState(),
			children: (getItem) => children({ get threadListItem() {
				return getItem();
			} })
		})
	}, index)), [
		contentLength,
		archived,
		children
	]);
};
var ThreadListPrimitiveItems = (t0) => {
	const $ = c(8);
	const { archived: t1, components, children } = t0;
	const archived = t1 === void 0 ? false : t1;
	if (components) {
		const ThreadListItemComponent = components.ThreadListItem;
		let t2;
		if ($[0] !== ThreadListItemComponent) {
			t2 = () => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadListItemComponent, {});
			$[0] = ThreadListItemComponent;
			$[1] = t2;
		} else t2 = $[1];
		let t3;
		if ($[2] !== archived || $[3] !== t2) {
			t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadListPrimitiveItemsInner, {
				archived,
				children: t2
			});
			$[2] = archived;
			$[3] = t2;
			$[4] = t3;
		} else t3 = $[4];
		return t3;
	}
	let t2;
	if ($[5] !== archived || $[6] !== children) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadListPrimitiveItemsInner, {
			archived,
			children
		});
		$[5] = archived;
		$[6] = children;
		$[7] = t2;
	} else t2 = $[7];
	return t2;
};
ThreadListPrimitiveItems.displayName = "ThreadListPrimitive.Items";
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/chainOfThought/ChainOfThoughtParts.js
var ChainOfThoughtPrimitivePartsInner = ({ children }) => {
	const partsLength = useAuiState((s) => s.chainOfThought.parts.length);
	return useMemo(() => Array.from({ length: partsLength }, (_, index) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ChainOfThoughtPartByIndexProvider, {
		index,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RenderChildrenWithAccessor, {
			getItemState: (aui) => aui.chainOfThought().part({ index }).getState(),
			children: (getItem) => children({ get part() {
				return getItem();
			} })
		})
	}, index)), [partsLength, children]);
};
/**
* Renders the parts within a chain of thought, with support for collapsed/expanded states.
*
* When collapsed, no parts are shown. When expanded, all parts are rendered
* using the provided component configuration through the part scope mechanism.
*/
var ChainOfThoughtPrimitiveParts = (t0) => {
	const $ = c(10);
	const { components, children } = t0;
	if (children) {
		let t1;
		if ($[0] !== children) {
			t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ChainOfThoughtPrimitivePartsInner, { children });
			$[0] = children;
			$[1] = t1;
		} else t1 = $[1];
		return t1;
	}
	components?.Reasoning;
	components?.tools?.Fallback;
	const t1 = components?.Reasoning;
	const t2 = components?.tools?.Fallback;
	let t3;
	if ($[2] !== t2) {
		t3 = { Fallback: t2 };
		$[2] = t2;
		$[3] = t3;
	} else t3 = $[3];
	let t4;
	if ($[4] !== t1 || $[5] !== t3) {
		t4 = {
			Reasoning: t1,
			tools: t3
		};
		$[4] = t1;
		$[5] = t3;
		$[6] = t4;
	} else t4 = $[6];
	const messageComponents = t4;
	const Layout = components?.Layout;
	let t5;
	if ($[7] !== Layout || $[8] !== messageComponents) {
		t5 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ChainOfThoughtPrimitivePartsInner, { children: () => Layout ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Layout, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePartComponent$1, { components: messageComponents }) }) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePartComponent$1, { components: messageComponents }) });
		$[7] = Layout;
		$[8] = messageComponents;
		$[9] = t5;
	} else t5 = $[9];
	return t5;
};
ChainOfThoughtPrimitiveParts.displayName = "ChainOfThoughtPrimitive.Parts";
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/part/PartMessages.js
var usePartMessages = () => {
	return useAuiState(_temp$62);
};
/**
* Renders the nested messages of a tool call part (e.g. sub-agent conversation).
*
* This primitive reads `messages` from the current tool call part in the PartScope
* and renders them using a readonly thread context. All existing message and part
* primitives work inside, and parent tool UI registrations are inherited.
*
* @example
* ```tsx
* const toolkit = defineToolkit({
*   invoke_sub_agent: {
*     type: "backend",
*     render: () => (
*       <PartPrimitive.Messages>
*         {({ message }) => {
*           if (message.role === "user") return <MyUserMessage />;
*           return <MyAssistantMessage />;
*         }}
*       </PartPrimitive.Messages>
*     ),
*   },
* });
* ```
*/
var PartPrimitiveMessagesImpl = (t0) => {
	const $ = c(10);
	const { components, children } = t0;
	const messages = usePartMessages();
	if (!messages?.length) return null;
	if (components) {
		let t1;
		if ($[0] !== components) {
			t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadPrimitiveMessagesImpl, { components });
			$[0] = components;
			$[1] = t1;
		} else t1 = $[1];
		let t2;
		if ($[2] !== messages || $[3] !== t1) {
			t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ReadonlyThreadProvider, {
				messages,
				children: t1
			});
			$[2] = messages;
			$[3] = t1;
			$[4] = t2;
		} else t2 = $[4];
		return t2;
	}
	let t1;
	if ($[5] !== children) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadPrimitiveMessagesImpl, { children });
		$[5] = children;
		$[6] = t1;
	} else t1 = $[6];
	let t2;
	if ($[7] !== messages || $[8] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ReadonlyThreadProvider, {
			messages,
			children: t1
		});
		$[7] = messages;
		$[8] = t1;
		$[9] = t2;
	} else t2 = $[9];
	return t2;
};
PartPrimitiveMessagesImpl.displayName = "PartPrimitive.Messages";
var PartPrimitiveMessages = (0, react_shim_exports.memo)(PartPrimitiveMessagesImpl);
function _temp$62(s) {
	const part = s.part;
	if (part.type !== "tool-call") return;
	return "messages" in part ? part.messages : void 0;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/messagePart/MessagePartInProgress.js
var MessagePartPrimitiveInProgress = (t0) => {
	const { children } = t0;
	return useAuiState(_temp$61) ? children : null;
};
MessagePartPrimitiveInProgress.displayName = "MessagePartPrimitive.InProgress";
function _temp$61(s) {
	return s.part.status.type === "running";
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/threadListItem/ThreadListItemTitle.js
var ThreadListItemPrimitiveTitle = (t0) => {
	const $ = c(2);
	const { fallback } = t0;
	const t1 = useAuiState(_temp$60) || fallback;
	let t2;
	if ($[0] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: t1 });
		$[0] = t1;
		$[1] = t2;
	} else t2 = $[1];
	return t2;
};
ThreadListItemPrimitiveTitle.displayName = "ThreadListItemPrimitive.Title";
function _temp$60(s) {
	return s.threadListItem.title;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/thread/ThreadSuggestions.js
var SuggestionComponent = (t0) => {
	const $ = c(2);
	const { components } = t0;
	const Component = components.Suggestion;
	let t1;
	if ($[0] !== Component) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Component, {});
		$[0] = Component;
		$[1] = t1;
	} else t1 = $[1];
	return t1;
};
/**
* Renders a single suggestion at the specified index.
*/
var ThreadPrimitiveSuggestionByIndex = (0, react_shim_exports.memo)((t0) => {
	const $ = c(5);
	const { index, components } = t0;
	let t1;
	if ($[0] !== components) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SuggestionComponent, { components });
		$[0] = components;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== index || $[3] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SuggestionByIndexProvider, {
			index,
			children: t1
		});
		$[2] = index;
		$[3] = t1;
		$[4] = t2;
	} else t2 = $[4];
	return t2;
}, (prev, next) => prev.index === next.index && prev.components.Suggestion === next.components.Suggestion);
ThreadPrimitiveSuggestionByIndex.displayName = "ThreadPrimitive.SuggestionByIndex";
var ThreadPrimitiveSuggestionsInner = ({ children }) => {
	const suggestionsLength = useAuiState((s) => s.suggestions.suggestions.length);
	return useMemo(() => {
		if (suggestionsLength === 0) return null;
		return Array.from({ length: suggestionsLength }, (_, index) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SuggestionByIndexProvider, {
			index,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RenderChildrenWithAccessor, {
				getItemState: (aui) => aui.suggestions().suggestion({ index }).getState(),
				children: (getItem) => children({ get suggestion() {
					return getItem();
				} })
			})
		}, index));
	}, [suggestionsLength, children]);
};
/**
* Renders all suggestions.
*/
var ThreadPrimitiveSuggestionsImpl = (t0) => {
	const $ = c(4);
	const { components, children } = t0;
	if (components) {
		let t1;
		if ($[0] !== components) {
			t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadPrimitiveSuggestionsInner, { children: () => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SuggestionComponent, { components }) });
			$[0] = components;
			$[1] = t1;
		} else t1 = $[1];
		return t1;
	}
	let t1;
	if ($[2] !== children) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadPrimitiveSuggestionsInner, { children });
		$[2] = children;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
};
ThreadPrimitiveSuggestionsImpl.displayName = "ThreadPrimitive.Suggestions";
var ThreadPrimitiveSuggestions = (0, react_shim_exports.memo)(ThreadPrimitiveSuggestionsImpl, (prev, next) => {
	if (prev.children || next.children) return prev.children === next.children;
	return prev.components.Suggestion === next.components.Suggestion;
});
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitives/composer/ComposerIf.js
var useComposerIf = (props) => {
	const $ = c(3);
	let t0;
	if ($[0] !== props.dictation || $[1] !== props.editing) {
		t0 = (s) => {
			if (props.editing === true && !s.composer.isEditing) return false;
			if (props.editing === false && s.composer.isEditing) return false;
			const isDictating = s.composer.dictation != null;
			if (props.dictation === true && !isDictating) return false;
			if (props.dictation === false && isDictating) return false;
			return true;
		};
		$[0] = props.dictation;
		$[1] = props.editing;
		$[2] = t0;
	} else t0 = $[2];
	return useAuiState(t0);
};
/**
* @deprecated Use `<AuiIf condition={(s) => s.composer...} />` instead.
*/
var ComposerPrimitiveIf = (t0) => {
	const $ = c(3);
	let children;
	let query;
	if ($[0] !== t0) {
		({children, ...query} = t0);
		$[0] = t0;
		$[1] = children;
		$[2] = query;
	} else {
		children = $[1];
		query = $[2];
	}
	return useComposerIf(query) ? children : null;
};
ComposerPrimitiveIf.displayName = "ComposerPrimitive.If";
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useComposerSend.js
var useComposerSend$1 = () => {
	const $ = c(5);
	const aui = useAui();
	const disabled = useAuiState(_temp$59);
	let t0;
	if ($[0] !== aui) {
		t0 = (opts) => {
			aui.composer().send(opts);
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const send = t0;
	let t1;
	if ($[2] !== disabled || $[3] !== send) {
		t1 = {
			send,
			disabled
		};
		$[2] = disabled;
		$[3] = send;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
function _temp$59(s) {
	return !s.composer.canSend || s.thread.isRunning && !s.thread.capabilities.queue;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useComposerCancel.js
var useComposerCancel = () => {
	const $ = c(5);
	const aui = useAui();
	const disabled = useAuiState(_temp$58);
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.composer().cancel();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const cancel = t0;
	let t1;
	if ($[2] !== cancel || $[3] !== disabled) {
		t1 = {
			cancel,
			disabled
		};
		$[2] = cancel;
		$[3] = disabled;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
function _temp$58(s) {
	return !s.composer.canCancel;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useComposerDictate.js
var useComposerDictate = () => {
	const $ = c(5);
	const aui = useAui();
	const disabled = useAuiState(_temp$57);
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.composer().startDictation();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const startDictation = t0;
	let t1;
	if ($[2] !== disabled || $[3] !== startDictation) {
		t1 = {
			startDictation,
			disabled
		};
		$[2] = disabled;
		$[3] = startDictation;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
function _temp$57(s) {
	return s.composer.dictation != null || !s.thread.capabilities.dictation || !s.composer.isEditing;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useComposerAddAttachment.js
var useComposerAddAttachment = () => {
	const $ = c(5);
	const aui = useAui();
	const disabled = useAuiState(_temp$56);
	let t0;
	if ($[0] !== aui) {
		t0 = (file) => aui.composer().addAttachment(file);
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const addAttachment = t0;
	let t1;
	if ($[2] !== addAttachment || $[3] !== disabled) {
		t1 = {
			addAttachment,
			disabled
		};
		$[2] = addAttachment;
		$[3] = disabled;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
function _temp$56(s) {
	return !s.composer.isEditing;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useActionBarCopy.js
var useActionBarCopy = (t0) => {
	const $ = c(12);
	let t1;
	if ($[0] !== t0) {
		t1 = t0 === void 0 ? {} : t0;
		$[0] = t0;
		$[1] = t1;
	} else t1 = $[1];
	const { copiedDuration: t2, copyToClipboard } = t1;
	const copiedDuration = t2 === void 0 ? 3e3 : t2;
	const aui = useAui();
	const disabled = useAuiState(_temp2$17);
	const isCopied = useAuiState(_temp3$8);
	const isEditing = useAuiState(_temp4$7);
	const composerValue = useAuiState(_temp5$5);
	let t3;
	if ($[2] !== aui || $[3] !== composerValue || $[4] !== copiedDuration || $[5] !== copyToClipboard || $[6] !== isEditing) {
		t3 = () => {
			const valueToCopy = isEditing ? composerValue : aui.message().getCopyText();
			if (!valueToCopy) return;
			const write = copyToClipboard ?? _temp6$5;
			Promise.resolve(write(valueToCopy)).then(() => {
				aui.message().setIsCopied(true);
				setTimeout(() => aui.message().setIsCopied(false), copiedDuration);
			}, _temp7$5);
		};
		$[2] = aui;
		$[3] = composerValue;
		$[4] = copiedDuration;
		$[5] = copyToClipboard;
		$[6] = isEditing;
		$[7] = t3;
	} else t3 = $[7];
	const copy = t3;
	let t4;
	if ($[8] !== copy || $[9] !== disabled || $[10] !== isCopied) {
		t4 = {
			copy,
			disabled,
			isCopied
		};
		$[8] = copy;
		$[9] = disabled;
		$[10] = isCopied;
		$[11] = t4;
	} else t4 = $[11];
	return t4;
};
function _temp$55(c) {
	return c.type === "text" && c.text.length > 0;
}
function _temp2$17(s) {
	return !((s.message.role !== "assistant" || s.message.status?.type !== "running") && s.message.parts.some(_temp$55));
}
function _temp3$8(s_0) {
	return s_0.message.isCopied;
}
function _temp4$7(s_1) {
	return s_1.composer.isEditing;
}
function _temp5$5(s_2) {
	return s_2.composer.text;
}
function _temp6$5() {}
function _temp7$5() {}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useActionBarEdit.js
var useActionBarEdit = () => {
	const $ = c(5);
	const aui = useAui();
	const disabled = useAuiState(_temp$54);
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.composer().beginEdit();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const edit = t0;
	let t1;
	if ($[2] !== disabled || $[3] !== edit) {
		t1 = {
			edit,
			disabled
		};
		$[2] = disabled;
		$[3] = edit;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
function _temp$54(s) {
	return s.composer.isEditing;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useActionBarReload.js
var useActionBarReload = () => {
	const $ = c(5);
	const aui = useAui();
	const disabled = useAuiState(_temp$53);
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.message().reload();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const reload = t0;
	let t1;
	if ($[2] !== disabled || $[3] !== reload) {
		t1 = {
			reload,
			disabled
		};
		$[2] = disabled;
		$[3] = reload;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
function _temp$53(s) {
	return s.thread.isRunning || s.thread.isDisabled || s.message.role !== "assistant";
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useActionBarFeedback.js
var useActionBarFeedbackPositive = () => {
	const $ = c(5);
	const aui = useAui();
	const isSubmitted = useAuiState(_temp$52);
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.message().submitFeedback({ type: "positive" });
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const submit = t0;
	let t1;
	if ($[2] !== isSubmitted || $[3] !== submit) {
		t1 = {
			submit,
			isSubmitted
		};
		$[2] = isSubmitted;
		$[3] = submit;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
var useActionBarFeedbackNegative = () => {
	const $ = c(5);
	const aui = useAui();
	const isSubmitted = useAuiState(_temp2$16);
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.message().submitFeedback({ type: "negative" });
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const submit = t0;
	let t1;
	if ($[2] !== isSubmitted || $[3] !== submit) {
		t1 = {
			submit,
			isSubmitted
		};
		$[2] = isSubmitted;
		$[3] = submit;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
function _temp$52(s) {
	return s.message.metadata.submittedFeedback?.type === "positive";
}
function _temp2$16(s) {
	return s.message.metadata.submittedFeedback?.type === "negative";
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useActionBarSpeak.js
var useActionBarSpeak = () => {
	const $ = c(5);
	const aui = useAui();
	const disabled = useAuiState(_temp2$15);
	let t0;
	if ($[0] !== aui) {
		t0 = async () => {
			aui.message().speak();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const speak = t0;
	let t1;
	if ($[2] !== disabled || $[3] !== speak) {
		t1 = {
			speak,
			disabled
		};
		$[2] = disabled;
		$[3] = speak;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
function _temp$51(c) {
	return c.type === "text" && c.text.length > 0;
}
function _temp2$15(s) {
	return !((s.message.role !== "assistant" || s.message.status?.type !== "running") && s.message.parts.some(_temp$51));
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useActionBarStopSpeaking.js
var useActionBarStopSpeaking = () => {
	const $ = c(5);
	const aui = useAui();
	const disabled = useAuiState(_temp$50);
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.message().stopSpeaking();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const stopSpeaking = t0;
	let t1;
	if ($[2] !== disabled || $[3] !== stopSpeaking) {
		t1 = {
			stopSpeaking,
			disabled
		};
		$[2] = disabled;
		$[3] = stopSpeaking;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
function _temp$50(s) {
	return s.message.speech == null;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useVoice.js
var useVoiceState = () => {
	return useAuiState(_temp$49);
};
var getServerVolume = () => 0;
var useVoiceVolume = () => {
	const $ = c(2);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = aui.thread();
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const thread = t0;
	return useSyncExternalStore(thread.subscribeVoiceVolume, thread.getVoiceVolume, getServerVolume);
};
var useVoiceControls = () => {
	const $ = c(13);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.thread().connectVoice();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const connect = t0;
	let t1;
	if ($[2] !== aui) {
		t1 = () => {
			aui.thread().disconnectVoice();
		};
		$[2] = aui;
		$[3] = t1;
	} else t1 = $[3];
	const disconnect = t1;
	let t2;
	if ($[4] !== aui) {
		t2 = () => {
			aui.thread().muteVoice();
		};
		$[4] = aui;
		$[5] = t2;
	} else t2 = $[5];
	const mute = t2;
	let t3;
	if ($[6] !== aui) {
		t3 = () => {
			aui.thread().unmuteVoice();
		};
		$[6] = aui;
		$[7] = t3;
	} else t3 = $[7];
	const unmute = t3;
	let t4;
	if ($[8] !== connect || $[9] !== disconnect || $[10] !== mute || $[11] !== unmute) {
		t4 = {
			connect,
			disconnect,
			mute,
			unmute
		};
		$[8] = connect;
		$[9] = disconnect;
		$[10] = mute;
		$[11] = unmute;
		$[12] = t4;
	} else t4 = $[12];
	return t4;
};
function _temp$49(s) {
	return s.thread.voice;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useBranchPickerNext.js
var useBranchPickerNext = () => {
	const $ = c(5);
	const aui = useAui();
	const disabled = useAuiState(_temp$48);
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.message().switchToBranch({ position: "next" });
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const next = t0;
	let t1;
	if ($[2] !== disabled || $[3] !== next) {
		t1 = {
			next,
			disabled
		};
		$[2] = disabled;
		$[3] = next;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
function _temp$48(s) {
	if (s.message.branchNumber >= s.message.branchCount) return true;
	if (s.thread.isRunning && !s.thread.capabilities.switchBranchDuringRun) return true;
	return false;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useBranchPickerPrevious.js
var useBranchPickerPrevious = () => {
	const $ = c(5);
	const aui = useAui();
	const disabled = useAuiState(_temp$47);
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.message().switchToBranch({ position: "previous" });
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const previous = t0;
	let t1;
	if ($[2] !== disabled || $[3] !== previous) {
		t1 = {
			previous,
			disabled
		};
		$[2] = disabled;
		$[3] = previous;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
function _temp$47(s) {
	if (s.message.branchNumber <= 1) return true;
	if (s.thread.isRunning && !s.thread.capabilities.switchBranchDuringRun) return true;
	return false;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useSuggestionTrigger.js
var useSuggestionTrigger$1 = (t0) => {
	const $ = c(8);
	const { prompt, send, clearComposer: t1 } = t0;
	const clearComposer = t1 === void 0 ? true : t1;
	const aui = useAui();
	const disabled = useAuiState(_temp$46);
	const resolvedSend = send ?? false;
	let t2;
	if ($[0] !== aui || $[1] !== clearComposer || $[2] !== prompt || $[3] !== resolvedSend) {
		t2 = () => {
			const isRunning = aui.thread().getState().isRunning;
			if (resolvedSend && !isRunning) {
				aui.thread().append({
					content: [{
						type: "text",
						text: prompt
					}],
					runConfig: aui.composer().getState().runConfig
				});
				if (clearComposer) aui.composer().setText("");
			} else if (clearComposer) aui.composer().setText(prompt);
			else {
				const currentText = aui.composer().getState().text;
				aui.composer().setText(currentText.trim() ? `${currentText} ${prompt}` : prompt);
			}
		};
		$[0] = aui;
		$[1] = clearComposer;
		$[2] = prompt;
		$[3] = resolvedSend;
		$[4] = t2;
	} else t2 = $[4];
	const trigger = t2;
	let t3;
	if ($[5] !== disabled || $[6] !== trigger) {
		t3 = {
			trigger,
			disabled
		};
		$[5] = disabled;
		$[6] = trigger;
		$[7] = t3;
	} else t3 = $[7];
	return t3;
};
function _temp$46(s) {
	return s.thread.isDisabled;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useThreadListItemArchive.js
var useThreadListItemArchive = () => {
	const $ = c(4);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.threadListItem().archive();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const archive = t0;
	let t1;
	if ($[2] !== archive) {
		t1 = { archive };
		$[2] = archive;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useThreadListItemDelete.js
var useThreadListItemDelete = () => {
	const $ = c(4);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.threadListItem().delete();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const deleteThread = t0;
	let t1;
	if ($[2] !== deleteThread) {
		t1 = { delete: deleteThread };
		$[2] = deleteThread;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useThreadListItemUnarchive.js
var useThreadListItemUnarchive = () => {
	const $ = c(4);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.threadListItem().unarchive();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const unarchive = t0;
	let t1;
	if ($[2] !== unarchive) {
		t1 = { unarchive };
		$[2] = unarchive;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useThreadListItemTrigger.js
var useThreadListItemTrigger = () => {
	const $ = c(4);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.threadListItem().switchTo();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const switchTo = t0;
	let t1;
	if ($[2] !== switchTo) {
		t1 = { switchTo };
		$[2] = switchTo;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useThreadListNew.js
var useThreadListNew = () => {
	const $ = c(4);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.threads().switchToNewThread();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const switchToNewThread = t0;
	let t1;
	if ($[2] !== switchToNewThread) {
		t1 = { switchToNewThread };
		$[2] = switchToNewThread;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useThreadListLoadMore.js
var useThreadListLoadMore = () => {
	const $ = c(5);
	const aui = useAui();
	const disabled = useAuiState(_temp$45);
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.threads().loadMore();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const loadMore = t0;
	let t1;
	if ($[2] !== disabled || $[3] !== loadMore) {
		t1 = {
			loadMore,
			disabled
		};
		$[2] = disabled;
		$[3] = loadMore;
		$[4] = t1;
	} else t1 = $[4];
	return t1;
};
function _temp$45(s) {
	return !s.threads.hasMore || s.threads.isLoading || s.threads.isLoadingMore;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/primitive-hooks/useMessageError.js
var useMessageError = () => {
	return useAuiState(_temp$44);
};
function _temp$44(s) {
	return s.message.status?.type === "incomplete" && s.message.status.reason === "error" ? s.message.status.error ?? "An error occurred" : void 0;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/local/should-continue.js
var shouldContinue = (result, humanToolNames) => {
	if (result.status?.type !== "requires-action" || result.status.reason !== "tool-calls") return false;
	if (result.content.some((c) => c.type === "tool-call" && c.result === void 0 && c.approval !== void 0 && c.approval.approved === void 0 && c.approval.resolution === void 0)) return false;
	if (humanToolNames === void 0) return result.content.every((c) => c.type !== "tool-call" || !!c.result || c.approval !== void 0);
	return result.content.every((c) => c.type !== "tool-call" || !!c.result || c.approval !== void 0 || !humanToolNames.includes(c.toolName));
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/local/local-thread-runtime-core.js
var AbortError = class extends Error {
	name = "AbortError";
	detach;
	constructor(detach, message) {
		super(message);
		this.detach = detach;
	}
};
var LocalThreadRuntimeCore = class extends BaseThreadRuntimeCore {
	capabilities = {
		switchToBranch: true,
		switchBranchDuringRun: true,
		edit: true,
		delete: false,
		reload: true,
		cancel: true,
		unstable_copy: true,
		speech: false,
		dictation: false,
		voice: false,
		attachments: false,
		feedback: false,
		queue: false
	};
	abortController = null;
	_queue = null;
	_queueRunInFlight = false;
	isDisabled = false;
	isSendDisabled = false;
	_isLoading = false;
	get isLoading() {
		return this._isLoading;
	}
	_suggestions = [];
	_suggestionsController = null;
	get suggestions() {
		return this._suggestions;
	}
	get adapters() {
		return this._options.adapters;
	}
	constructor(contextProvider, options) {
		super(contextProvider);
		this.__internal_setOptions(options);
	}
	_options;
	_lastRunConfig = {};
	_getThreadId;
	__internal_setGetThreadId(getThreadId) {
		this._getThreadId = getThreadId;
	}
	_getInitializePromise;
	__internal_setGetInitializePromise(getPromise) {
		this._getInitializePromise = getPromise;
	}
	get extras() {}
	__internal_setOptions(options) {
		if (this._options === options) return;
		this._options = options;
		let hasUpdates = false;
		const canSpeak = options.adapters?.speech !== void 0;
		if (this.capabilities.speech !== canSpeak) {
			this.capabilities.speech = canSpeak;
			hasUpdates = true;
		}
		const canDictate = options.adapters?.dictation !== void 0;
		if (this.capabilities.dictation !== canDictate) {
			this.capabilities.dictation = canDictate;
			hasUpdates = true;
		}
		const canVoice = options.adapters?.voice !== void 0;
		if (this.capabilities.voice !== canVoice) {
			this.capabilities.voice = canVoice;
			hasUpdates = true;
		}
		const canAttach = options.adapters?.attachments !== void 0;
		if (this.capabilities.attachments !== canAttach) {
			this.capabilities.attachments = canAttach;
			hasUpdates = true;
		}
		const canFeedback = options.adapters?.feedback !== void 0;
		if (this.capabilities.feedback !== canFeedback) {
			this.capabilities.feedback = canFeedback;
			hasUpdates = true;
		}
		const canDelete = options.adapters?.history?.delete !== void 0;
		if (this.capabilities.delete !== canDelete) {
			this.capabilities.delete = canDelete;
			hasUpdates = true;
		}
		const canQueue = options.unstable_enableMessageQueue === true;
		if (canQueue && !this._queue) {
			this._queue = createMessageQueue({ run: (message) => {
				this._queueRunInFlight = true;
				this._runAppend(message).finally(() => {
					this._queueRunInFlight = false;
					this._queue?.notifyIdle();
				}).catch(() => {});
			} });
			this._queue.subscribe(() => this._notifySubscribers());
		} else if (!canQueue && this._queue) {
			this._queue.adapter.clear("cancel-run");
			this._queue = null;
		}
		if (this.capabilities.queue !== canQueue) {
			this.capabilities.queue = canQueue;
			hasUpdates = true;
		}
		if (hasUpdates) this._notifySubscribers();
	}
	_loadPromise;
	__internal_load() {
		if (this._loadPromise) return this._loadPromise;
		const promise = this.adapters.history?.load() ?? Promise.resolve(null);
		this._isLoading = true;
		this._notifySubscribers();
		this._loadPromise = promise.then((repo) => {
			if (!repo) return;
			this.repository.import(repo);
			if (repo.messages.length > 0) this.ensureInitialized();
			this._notifySubscribers();
			const resume = this.adapters.history?.resume?.bind(this.adapters.history);
			if (repo.unstable_resume && resume) this.startRun({
				parentId: this.repository.headId,
				sourceId: this.repository.headId,
				runConfig: this._lastRunConfig
			}, resume).catch(() => {});
		}).finally(() => {
			this._isLoading = false;
			this._notifySubscribers();
		});
		return this._loadPromise;
	}
	async append(message) {
		const isTail = message.parentId === (this.messages.at(-1)?.id ?? null);
		const willRun = message.startRun ?? message.role === "user";
		if (this._queue && willRun && isTail) {
			this._queue.adapter.enqueue(message, { steer: message.steer ?? false });
			return;
		}
		if (this._queue && !isTail) this._queue.adapter.clear("edit");
		return this._runAppend(message);
	}
	getQueueItems() {
		return this._queue?.adapter.items ?? EMPTY_QUEUE_ITEMS$1;
	}
	steerQueueItem(queueItemId) {
		this._queue?.adapter.steer(queueItemId);
	}
	removeQueueItem(queueItemId) {
		this._queue?.adapter.remove(queueItemId);
	}
	async _runAppend(message) {
		this.ensureInitialized();
		const initPromise = this._getInitializePromise?.();
		if (initPromise) await initPromise;
		const newMessage = fromThreadMessageLike(message, generateId(), {
			type: "complete",
			reason: "unknown"
		});
		this.repository.addOrUpdateMessage(message.parentId, newMessage);
		this._options.adapters.history?.append({
			parentId: message.parentId,
			message: newMessage,
			...message.runConfig !== void 0 && { runConfig: message.runConfig }
		});
		if (message.startRun ?? message.role === "user") await this.startRun({
			parentId: newMessage.id,
			sourceId: message.sourceId,
			runConfig: message.runConfig ?? {}
		});
		else {
			this.repository.resetHead(newMessage.id);
			this._notifySubscribers();
		}
	}
	async deleteMessage(messageId) {
		const adapter = this._options.adapters.history;
		if (!adapter?.delete) throw new Error("Runtime does not support deleting messages.");
		const messages = this.repository.getMessages();
		const messageIndex = messages.findIndex((m) => m.id === messageId);
		if (messageIndex === -1) throw new Error("Message not found.");
		const message = messages[messageIndex];
		const items = [{
			parentId: messages[messageIndex - 1]?.id ?? null,
			message
		}];
		await adapter.delete(items);
		this.repository.deleteMessage(messageId);
		this._notifySubscribers();
	}
	resumeRun({ stream, ...startConfig }) {
		if (!stream) throw new Error("You must pass a stream parameter to resume runs.");
		return this.startRun(startConfig, stream);
	}
	exportExternalState() {
		throw new Error("Runtime does not support exporting external states.");
	}
	importExternalState() {
		throw new Error("Runtime does not support importing external states.");
	}
	async startRun({ parentId, runConfig }, runCallback) {
		this.ensureInitialized();
		const message = {
			id: generateId(),
			role: "assistant",
			status: { type: "running" },
			content: [],
			metadata: {
				unstable_state: this.state,
				unstable_annotations: [],
				unstable_data: [],
				steps: [],
				custom: {}
			},
			createdAt: /* @__PURE__ */ new Date()
		};
		return this._runLoop(parentId, message, runConfig, runCallback);
	}
	async _runLoop(parentId, message, runConfig, runCallback) {
		this._notifyEventSubscribers("runStart", {});
		try {
			this._queue?.notifyBusy();
			this._suggestions = [];
			this._suggestionsController?.abort();
			this._suggestionsController = null;
			this._notifySubscribers();
			do {
				message = await this.performRoundtrip(parentId, message, runConfig, runCallback);
				runCallback = void 0;
			} while (shouldContinue(message, this._options.unstable_humanToolNames));
		} finally {
			this._notifyEventSubscribers("runEnd", {});
			if (!this._queueRunInFlight) queueMicrotask(() => this._queue?.notifyIdle());
		}
		this._suggestionsController = new AbortController();
		const signal = this._suggestionsController.signal;
		if (this.adapters.suggestion && message.status?.type !== "requires-action") {
			const promiseOrGenerator = this.adapters.suggestion?.generate({ messages: this.messages });
			if (Symbol.asyncIterator in promiseOrGenerator) for await (const r of promiseOrGenerator) {
				if (signal.aborted) break;
				this._suggestions = r;
				this._notifySubscribers();
			}
			else {
				const result = await promiseOrGenerator;
				if (signal.aborted) return;
				this._suggestions = result;
				this._notifySubscribers();
			}
		}
	}
	async performRoundtrip(parentId, message, runConfig, runCallback) {
		const messages = parentId ? this.repository.getMessages(parentId) : [];
		this.abortController?.abort();
		this.abortController = new AbortController();
		const initialContent = message.content;
		const initialAnnotations = message.metadata?.unstable_annotations;
		const initialData = message.metadata?.unstable_data;
		const initialSteps = message.metadata?.steps;
		const initialCustom = message.metadata?.custom;
		const updateMessage = (m) => {
			const newSteps = m.metadata?.steps;
			const steps = newSteps ? [...initialSteps ?? [], ...newSteps] : void 0;
			const newAnnotations = m.metadata?.unstable_annotations;
			const newData = m.metadata?.unstable_data;
			const annotations = newAnnotations ? [...initialAnnotations ?? [], ...newAnnotations] : void 0;
			const data = newData ? [...initialData ?? [], ...newData] : void 0;
			message = {
				...message,
				...m.content ? { content: [...initialContent, ...m.content ?? []] } : void 0,
				status: m.status ?? message.status,
				...m.metadata ? { metadata: {
					...message.metadata,
					...m.metadata.unstable_state ? { unstable_state: m.metadata.unstable_state } : void 0,
					...annotations ? { unstable_annotations: annotations } : void 0,
					...data ? { unstable_data: data } : void 0,
					...steps ? { steps } : void 0,
					...m.metadata?.timing ? { timing: m.metadata.timing } : void 0,
					...m.metadata?.custom ? { custom: {
						...initialCustom ?? {},
						...m.metadata.custom
					} } : void 0
				} } : void 0
			};
			this.repository.addOrUpdateMessage(parentId, message);
			this._notifySubscribers();
		};
		const maxSteps = this._options.maxSteps ?? 2;
		if ((message.metadata?.steps?.length ?? 0) >= maxSteps) {
			updateMessage({ status: {
				type: "incomplete",
				reason: "tool-calls"
			} });
			return message;
		} else {
			updateMessage({ status: { type: "running" } });
			this.repository.resetHead(message.id);
			this._notifySubscribers();
		}
		try {
			this._lastRunConfig = runConfig ?? {};
			const { unstable_composerMetadata: _, ...context } = this.getModelContext();
			runCallback = runCallback ?? this.adapters.chatModel.run.bind(this.adapters.chatModel);
			const abortSignal = this.abortController.signal;
			const threadId = this._getThreadId?.();
			const promiseOrGenerator = runCallback({
				messages,
				runConfig: this._lastRunConfig,
				abortSignal,
				context,
				unstable_assistantMessageId: message.id,
				unstable_threadId: threadId,
				unstable_parentId: parentId,
				unstable_getMessage() {
					return message;
				}
			});
			if (Symbol.asyncIterator in promiseOrGenerator) for await (const r of promiseOrGenerator) {
				if (abortSignal.aborted) {
					updateMessage({ status: {
						type: "incomplete",
						reason: "cancelled"
					} });
					break;
				}
				updateMessage(r);
			}
			else updateMessage(await promiseOrGenerator);
			if (message.status.type === "running") updateMessage({ status: {
				type: "complete",
				reason: "unknown"
			} });
		} catch (e) {
			if (e instanceof AbortError) updateMessage({ status: {
				type: "incomplete",
				reason: "cancelled"
			} });
			else if (e instanceof Error && e.name === "AbortError") updateMessage({ status: {
				type: "incomplete",
				reason: "cancelled"
			} });
			else {
				updateMessage({ status: {
					type: "incomplete",
					reason: "error",
					error: e instanceof Error ? e.message : `[${typeof e}] ${new String(e).toString()}`
				} });
				throw e;
			}
		} finally {
			this.abortController = null;
			if (message.status.type === "complete" || message.status.type === "incomplete") await this._options.adapters.history?.append({
				parentId,
				message,
				runConfig: this._lastRunConfig
			});
		}
		return message;
	}
	detach() {
		this._queue?.adapter.clear("cancel-run");
		const error = new AbortError(true);
		this.abortController?.abort(error);
		this.abortController = null;
	}
	cancelRun() {
		this._queue?.adapter.clear("cancel-run");
		const error = new AbortError(false);
		this.abortController?.abort(error);
		this.abortController = null;
	}
	addToolResult({ messageId, toolCallId, result, isError, artifact }) {
		const messageData = this.repository.getMessage(messageId);
		const { parentId } = messageData;
		let { message } = messageData;
		if (message.role !== "assistant") throw new Error("Tried to add tool result to non-assistant message");
		let added = false;
		let found = false;
		const newContent = message.content.map((c) => {
			if (c.type !== "tool-call") return c;
			if (c.toolCallId !== toolCallId) return c;
			found = true;
			if (!c.result) added = true;
			return {
				...c,
				result,
				artifact,
				isError
			};
		});
		if (!found) throw new Error("Tried to add tool result to non-existing tool call");
		message = {
			...message,
			content: newContent
		};
		this.repository.addOrUpdateMessage(parentId, message);
		this._notifySubscribers();
		if (added && shouldContinue(message, this._options.unstable_humanToolNames)) this._runLoop(parentId, message, this._lastRunConfig).catch(() => {});
	}
	resumeToolCall(_options) {
		throw new Error("Local runtime does not support resuming tool calls. For human-in-the-loop tools, list the tool in unstable_humanToolNames and complete the call with addToolResult.");
	}
	respondToToolApproval({ approvalId, approved, optionId, reason }) {
		let message = this.repository.getMessages().findLast((m) => m.role === "assistant" && m.content.some((c) => c.type === "tool-call" && c.approval?.id === approvalId));
		if (!message) throw new Error("Tried to respond to a non-existing tool approval");
		if (this.abortController !== null) throw new Error("Tried to respond to a tool approval while a run is in progress");
		if (message.status?.type !== "requires-action") throw new Error("Tried to respond to a tool approval on a message whose status is not requires-action");
		const target = message.content.find((c) => c.type === "tool-call" && c.approval?.id === approvalId);
		if (target?.type !== "tool-call" || !target.approval) throw new Error("Tried to respond to a non-existing tool approval");
		if (target.approval.resolution !== void 0) throw new Error("Tried to respond to a tool approval that was cancelled or expired");
		if (target.approval.approved !== void 0) throw new Error("Tried to respond to an already decided tool approval");
		const targetApproval = target.approval;
		const newContent = message.content.map((c) => {
			if (c !== target) return c;
			const approval = {
				...targetApproval,
				approved,
				...optionId != null && { optionId },
				...reason != null && { reason }
			};
			if (approved) return {
				...c,
				approval
			};
			return {
				...c,
				approval,
				result: { error: reason || "Tool approval denied" },
				isError: true
			};
		});
		message = {
			...message,
			content: newContent
		};
		const { parentId } = this.repository.getMessage(message.id);
		this.repository.addOrUpdateMessage(parentId, message);
		this._notifySubscribers();
		if (this.repository.headId === message.id && shouldContinue(message, this._options.unstable_humanToolNames)) this._runLoop(parentId, message, this._lastRunConfig).catch(() => {});
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/local/local-thread-list-runtime-core.js
var EMPTY_ARRAY = Object.freeze([]);
var DEFAULT_THREAD_ID = "__DEFAULT_ID__";
var DEFAULT_THREAD_DATA = Object.freeze({ [DEFAULT_THREAD_ID]: {
	id: DEFAULT_THREAD_ID,
	remoteId: void 0,
	externalId: void 0,
	status: "regular",
	title: void 0
} });
var LocalThreadListRuntimeCore = class extends BaseSubscribable {
	_mainThread;
	constructor(_threadFactory) {
		super();
		this._mainThread = _threadFactory();
	}
	get isLoading() {
		return false;
	}
	getMainThreadRuntimeCore() {
		return this._mainThread;
	}
	get newThreadId() {}
	get threadIds() {
		return EMPTY_ARRAY;
	}
	get archivedThreadIds() {
		return EMPTY_ARRAY;
	}
	get mainThreadId() {
		return DEFAULT_THREAD_ID;
	}
	get threadItems() {
		return DEFAULT_THREAD_DATA;
	}
	getThreadRuntimeCore() {
		throw new Error("Method not implemented.");
	}
	getLoadThreadsPromise() {
		return Promise.resolve();
	}
	getItemById(threadId) {
		if (threadId === this.mainThreadId) return {
			status: "regular",
			id: this.mainThreadId,
			remoteId: this.mainThreadId,
			externalId: void 0,
			title: void 0,
			isMain: true
		};
		throw new Error("Method not implemented");
	}
	async switchToThread() {
		throw new Error("Method not implemented.");
	}
	switchToNewThread() {
		throw new Error("Method not implemented.");
	}
	rename() {
		throw new Error("Method not implemented.");
	}
	archive() {
		throw new Error("Method not implemented.");
	}
	detach() {
		throw new Error("Method not implemented.");
	}
	unarchive() {
		throw new Error("Method not implemented.");
	}
	delete() {
		throw new Error("Method not implemented.");
	}
	initialize(threadId) {
		return Promise.resolve({
			remoteId: threadId,
			externalId: void 0
		});
	}
	generateTitle() {
		throw new Error("Method not implemented.");
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/local/local-runtime-core.js
var LocalRuntimeCore = class extends BaseAssistantRuntimeCore {
	threads;
	Provider = void 0;
	_options;
	constructor(options, initialMessages) {
		super();
		this._options = options;
		this.threads = new LocalThreadListRuntimeCore(() => {
			return new LocalThreadRuntimeCore(this._contextProvider, this._options);
		});
		if (initialMessages) this.threads.getMainThreadRuntimeCore().import(ExportedMessageRepository.fromArray(initialMessages));
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/useLocalRuntime.js
var useLocalThreadRuntime = (chatModel, { initialMessages, ...options }) => {
	const { modelContext, ...threadListAdapters } = useRuntimeAdapters() ?? {};
	const opt = {
		...options,
		adapters: {
			...threadListAdapters,
			...options.adapters,
			chatModel
		}
	};
	const [runtime] = useState(() => new LocalRuntimeCore(opt, initialMessages));
	const threadIdRef = useRef(void 0);
	threadIdRef.current = useAuiState((s) => s.threadListItem.remoteId);
	useEffect(() => {
		runtime.threads.getMainThreadRuntimeCore().__internal_setGetThreadId(() => threadIdRef.current);
	}, [runtime]);
	useEffect(() => {
		return () => {
			runtime.threads.getMainThreadRuntimeCore().detach();
		};
	}, [runtime]);
	useEffect(() => {
		runtime.threads.getMainThreadRuntimeCore().__internal_setOptions(opt);
		runtime.threads.getMainThreadRuntimeCore().__internal_load();
	});
	useEffect(() => {
		if (!modelContext) return void 0;
		return runtime.registerModelContextProvider(modelContext);
	}, [modelContext, runtime]);
	return useMemo(() => new AssistantRuntimeImpl(runtime), [runtime]);
};
var splitLocalRuntimeOptions = (options) => {
	const { cloud, initialMessages, maxSteps, adapters, unstable_humanToolNames, unstable_enableMessageQueue, ...rest } = options;
	return {
		localRuntimeOptions: {
			cloud,
			initialMessages,
			maxSteps,
			adapters,
			unstable_humanToolNames,
			unstable_enableMessageQueue
		},
		otherOptions: rest
	};
};
var useLocalRuntime = (chatModel, { cloud, ...options } = {}) => {
	return useRemoteThreadListRuntime({
		runtimeHook: function RuntimeHook() {
			return useLocalThreadRuntime(chatModel, options);
		},
		adapter: useCloudThreadListAdapter({ cloud }),
		allowNesting: true
	});
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/cloud/useCloudThreadListRuntime.js
function useCloudThreadListRuntime(t0) {
	const $ = c(6);
	let adapterOptions;
	let runtimeHook;
	if ($[0] !== t0) {
		({runtimeHook, ...adapterOptions} = t0);
		$[0] = t0;
		$[1] = adapterOptions;
		$[2] = runtimeHook;
	} else {
		adapterOptions = $[1];
		runtimeHook = $[2];
	}
	const adapter = useCloudThreadListAdapter(adapterOptions);
	let t1;
	if ($[3] !== adapter || $[4] !== runtimeHook) {
		t1 = {
			runtimeHook,
			adapter,
			allowNesting: true
		};
		$[3] = adapter;
		$[4] = runtimeHook;
		$[5] = t1;
	} else t1 = $[5];
	return useRemoteThreadListRuntime(t1);
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/runtime-cores/assistant-transport/commandQueue.js
var createInitialQueueState = () => ({
	queued: [],
	inTransit: []
});
var useCommandQueue = (opts) => {
	const onQueueRef = useRef(opts.onQueue);
	useEffect(() => {
		onQueueRef.current = opts.onQueue;
	});
	const [, rerender] = useState(0);
	const queueStateRef = useRef(createInitialQueueState());
	const enqueue = (command) => {
		queueStateRef.current = {
			queued: [...queueStateRef.current.queued, command],
			inTransit: queueStateRef.current.inTransit
		};
		rerender((prev) => prev + 1);
		onQueueRef.current();
	};
	const flush = () => {
		if (queueStateRef.current.queued.length === 0) return [];
		const queued = queueStateRef.current.queued;
		queueStateRef.current = {
			queued: [],
			inTransit: [...queueStateRef.current.inTransit, ...queued]
		};
		rerender((prev_0) => prev_0 + 1);
		return queued;
	};
	const markDelivered = () => {
		queueStateRef.current = {
			...queueStateRef.current,
			inTransit: []
		};
		rerender((prev_1) => prev_1 + 1);
	};
	const reset = useCallback(() => {
		queueStateRef.current = createInitialQueueState();
		rerender((prev_2) => prev_2 + 1);
	}, []);
	return {
		state: queueStateRef.current,
		enqueue,
		flush,
		markDelivered,
		reset
	};
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/runtime-cores/assistant-transport/replayBoundaryStream.js
var REPLAY_CONTENT_LENGTH_HEADER = "Aui-Replay-Content-Length";
var useReplayRenderWait = () => {
	const $ = c(8);
	const [renderTicket, setRenderTicket] = useState(0);
	const mountedRef = useRef(true);
	const nextTicketRef = useRef(0);
	let t0;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t0 = [];
		$[0] = t0;
	} else t0 = $[0];
	const waitersRef = useRef(t0);
	let t1;
	if ($[1] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = (committedTicket) => {
			const pendingWaiters = [];
			for (const waiter of waitersRef.current) if (committedTicket === void 0 || waiter.ticket <= committedTicket) waiter.resolve();
			else pendingWaiters.push(waiter);
			waitersRef.current = pendingWaiters;
		};
		$[1] = t1;
	} else t1 = $[1];
	const resolveWaiters = t1;
	let t2;
	let t3;
	if ($[2] !== renderTicket) {
		t2 = () => {
			mountedRef.current = true;
			resolveWaiters(renderTicket);
		};
		t3 = [renderTicket, resolveWaiters];
		$[2] = renderTicket;
		$[3] = t2;
		$[4] = t3;
	} else {
		t2 = $[3];
		t3 = $[4];
	}
	useEffect(t2, t3);
	let t4;
	let t5;
	if ($[5] === Symbol.for("react.memo_cache_sentinel")) {
		t4 = () => () => {
			mountedRef.current = false;
			resolveWaiters();
		};
		t5 = [resolveWaiters];
		$[5] = t4;
		$[6] = t5;
	} else {
		t4 = $[5];
		t5 = $[6];
	}
	useEffect(t4, t5);
	let t6;
	if ($[7] === Symbol.for("react.memo_cache_sentinel")) {
		t6 = () => new Promise((resolve) => {
			setTimeout(() => {
				if (!mountedRef.current) {
					resolve();
					return;
				}
				const ticket = nextTicketRef.current + 1;
				nextTicketRef.current = ticket;
				waitersRef.current.push({
					ticket,
					resolve
				});
				setRenderTicket(ticket);
			}, 0);
		});
		$[7] = t6;
	} else t6 = $[7];
	return t6;
};
var parseReplayContentLength = (headers) => {
	const raw = headers.get(REPLAY_CONTENT_LENGTH_HEADER);
	if (raw == null) return 0;
	const boundary = Number(raw);
	return Number.isSafeInteger(boundary) && boundary > 0 ? boundary : 0;
};
var createReplayBoundaryStream = async (response, { setReplaying, waitForRender: waitForReplayRender }) => {
	const body = response.body;
	const replayContentLength = parseReplayContentLength(response.headers);
	if (replayContentLength <= 0) return body;
	setReplaying(true);
	await waitForReplayRender();
	const reader = body.getReader();
	let bytesForwarded = 0;
	let replayFinished = false;
	const finishReplay = async () => {
		if (replayFinished) return;
		replayFinished = true;
		await waitForReplayRender();
		setReplaying(false);
		await waitForReplayRender();
	};
	return new ReadableStream({
		async pull(controller) {
			const { done, value } = await reader.read();
			if (done) {
				await finishReplay();
				controller.close();
				return;
			}
			if (replayFinished) {
				controller.enqueue(value);
				return;
			}
			const nextBytesForwarded = bytesForwarded + value.byteLength;
			if (nextBytesForwarded < replayContentLength) {
				bytesForwarded = nextBytesForwarded;
				controller.enqueue(value);
				return;
			}
			if (nextBytesForwarded === replayContentLength) {
				controller.enqueue(value);
				await finishReplay();
				return;
			}
			const replayBytesInChunk = replayContentLength - bytesForwarded;
			controller.enqueue(value.subarray(0, replayBytesInChunk));
			await finishReplay();
			controller.enqueue(value.subarray(replayBytesInChunk));
		},
		async cancel(reason) {
			const wasFinished = replayFinished;
			replayFinished = true;
			if (!wasFinished) setReplaying(false);
			await reader.cancel(reason);
		}
	});
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/runtime-cores/assistant-transport/useLatestRef.js
function useLatestRef(value) {
	const $ = c(3);
	const ref = useRef(value);
	let t0;
	let t1;
	if ($[0] !== value) {
		t0 = () => {
			ref.current = value;
		};
		t1 = [value];
		$[0] = value;
		$[1] = t0;
		$[2] = t1;
	} else {
		t0 = $[1];
		t1 = $[2];
	}
	useEffect(t0, t1);
	return ref;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/runtime-cores/assistant-transport/runManager.js
function useRunManager(config) {
	const [isRunning, setIsRunning] = useState(false);
	const stateRef = useRef({
		pending: false,
		abortController: null
	});
	const onRunRef = useLatestRef(config.onRun);
	const onFinishRef = useLatestRef(config.onFinish);
	const onCancelRef = useLatestRef(config.onCancel);
	const onErrorRef = useLatestRef(config.onError);
	const startRun = useCallback(() => {
		setIsRunning(true);
		stateRef.current.pending = false;
		const ac = new AbortController();
		stateRef.current.abortController = ac;
		queueMicrotask(async () => {
			try {
				await onRunRef.current(ac.signal);
			} catch (error) {
				stateRef.current.pending = false;
				if (ac.signal.aborted) onCancelRef.current?.();
				else await onErrorRef.current?.(error);
			} finally {
				onFinishRef.current?.();
				if (stateRef.current.pending) startRun();
				else {
					setIsRunning(false);
					stateRef.current.abortController = null;
				}
			}
		});
	}, [
		onRunRef,
		onFinishRef,
		onErrorRef,
		onCancelRef
	]);
	return {
		isRunning,
		schedule: useCallback(() => {
			if (stateRef.current.abortController) {
				stateRef.current.pending = true;
				return;
			}
			startRun();
		}, [startRun]),
		cancel: useCallback(() => {
			stateRef.current.pending = false;
			stateRef.current.abortController?.abort();
		}, [])
	};
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/runtime-cores/assistant-transport/useConvertedState.js
function useConvertedState(converter, agentState, pendingCommands, isSending, toolStatuses) {
	const $ = c(6);
	let t0;
	if ($[0] !== agentState || $[1] !== converter || $[2] !== isSending || $[3] !== pendingCommands || $[4] !== toolStatuses) {
		t0 = converter(agentState, {
			pendingCommands,
			isSending,
			toolStatuses
		});
		$[0] = agentState;
		$[1] = converter;
		$[2] = isSending;
		$[3] = pendingCommands;
		$[4] = toolStatuses;
		$[5] = t0;
	} else t0 = $[5];
	return t0;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/runtime-cores/assistant-transport/useAssistantTransportRuntime.js
var convertAppendMessageToCommand = (message) => {
	if (message.role !== "user") throw new Error("Only user messages are supported");
	const parts = [];
	const content = [...message.content, ...message.attachments?.flatMap((a) => a.content) ?? []];
	for (const contentPart of content) if (contentPart.type === "text") parts.push({
		type: "text",
		text: contentPart.text
	});
	else if (contentPart.type === "image") parts.push({
		type: "image",
		image: contentPart.image
	});
	return {
		type: "add-message",
		message: {
			role: "user",
			parts
		},
		parentId: message.parentId,
		sourceId: message.sourceId
	};
};
var symbolAssistantTransportExtras = Symbol("assistant-transport-extras");
var asAssistantTransportExtras = (extras) => {
	if (typeof extras !== "object" || extras == null || !(symbolAssistantTransportExtras in extras)) throw new Error("This method can only be called when you are using useAssistantTransportRuntime");
	return extras;
};
var useAssistantTransportSendCommand = () => {
	const $ = c(2);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = (command) => {
			const extras = aui.thread().getState().extras;
			asAssistantTransportExtras(extras).sendCommand(command);
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	return t0;
};
function useAssistantTransportState(selector = (t) => t) {
	return useAuiState((s) => selector(asAssistantTransportExtras(s.thread.extras).state));
}
var useAssistantTransportThreadRuntime = (options) => {
	const agentStateRef = useRef(options.initialState);
	const [, rerender] = useState(0);
	const resumeFlagRef = useRef(false);
	const [isReplaying, setIsReplaying] = useState(false);
	const waitForReplayRender = useReplayRenderWait();
	const parentIdRef = useRef(void 0);
	const commandQueue = useCommandQueue({ onQueue: () => runManager.schedule() });
	const threadId = useAuiState((s) => s.threadListItem.remoteId);
	const runManager = useRunManager({
		onRun: async (signal) => {
			const isResume = resumeFlagRef.current;
			resumeFlagRef.current = false;
			setIsReplaying(false);
			const commands = isResume ? [] : commandQueue.flush();
			if (commands.length === 0 && !isResume) throw new Error("No commands to send");
			const headers = await createRequestHeaders(options.headers);
			const bodyValue = typeof options.body === "function" ? await options.body() : options.body;
			const context = runtime.thread.getModelContext();
			let requestBody = {
				commands,
				state: agentStateRef.current,
				system: context.system,
				tools: context.tools ? toToolsJSONSchema(context.tools) : void 0,
				threadId,
				...parentIdRef.current !== void 0 && { parentId: parentIdRef.current },
				callSettings: context.callSettings,
				config: context.config,
				...context.callSettings,
				...context.config,
				...bodyValue ?? {}
			};
			if (options.prepareSendCommandsRequest) requestBody = await options.prepareSendCommandsRequest(requestBody);
			const response = await fetch(isResume ? options.resumeApi : options.api, {
				method: "POST",
				headers,
				body: JSON.stringify(requestBody),
				signal
			});
			options.onResponse?.(response);
			if (!response.ok) throw new Error(`Status ${response.status}: ${await response.text()}`);
			if (!response.body) throw new Error("Response body is null");
			const body = await createReplayBoundaryStream(response, {
				setReplaying: setIsReplaying,
				waitForRender: waitForReplayRender
			});
			const decoder = (options.protocol ?? "data-stream") === "assistant-transport" ? new AssistantTransportDecoder() : new DataStreamDecoder();
			let err;
			const stream = body.pipeThrough(decoder).pipeThrough(new AssistantMessageAccumulator({
				initialMessage: createInitialMessage({ unstable_state: agentStateRef.current ?? null }),
				throttle: isResume,
				onError: (error) => {
					err = error;
				}
			}));
			let markedDelivered = false;
			for await (const chunk of asAsyncIterableStream(stream)) {
				if (chunk.metadata.unstable_state === agentStateRef.current) continue;
				if (!markedDelivered) {
					commandQueue.markDelivered();
					markedDelivered = true;
				}
				agentStateRef.current = chunk.metadata.unstable_state;
				rerender((prev) => prev + 1);
			}
			if (err) throw new Error(err);
		},
		onFinish: options.onFinish,
		onCancel: () => {
			setIsReplaying(false);
			const cmds = [...commandQueue.state.inTransit, ...commandQueue.state.queued];
			commandQueue.reset();
			options.onCancel?.({
				commands: cmds,
				updateState: (updater) => {
					agentStateRef.current = updater(agentStateRef.current);
					rerender((prev) => prev + 1);
				}
			});
		},
		onError: async (error_0) => {
			setIsReplaying(false);
			const inTransitCmds = [...commandQueue.state.inTransit];
			const queuedCmds = [...commandQueue.state.queued];
			commandQueue.reset();
			try {
				await options.onError?.(error_0, {
					commands: inTransitCmds,
					updateState: (updater) => {
						agentStateRef.current = updater(agentStateRef.current);
						rerender((prev) => prev + 1);
					}
				});
			} finally {
				options.onCancel?.({
					commands: queuedCmds,
					updateState: (updater) => {
						agentStateRef.current = updater(agentStateRef.current);
						rerender((prev) => prev + 1);
					},
					error: error_0
				});
			}
		}
	});
	const [toolStatuses, setToolStatuses] = useState({});
	const pendingCommands = useMemo(() => [...commandQueue.state.inTransit, ...commandQueue.state.queued], [commandQueue.state]);
	const converted = useConvertedState(options.converter, agentStateRef.current, pendingCommands, runManager.isRunning, toolStatuses);
	const runtime = useExternalStoreRuntime({
		messages: converted.messages,
		state: converted.state,
		isRunning: converted.isRunning,
		isLoading: isReplaying,
		adapters: options.adapters,
		unstable_enableToolInvocations: true,
		setToolStatuses,
		extras: {
			[symbolAssistantTransportExtras]: true,
			sendCommand: (command) => {
				commandQueue.enqueue(command);
			},
			state: agentStateRef.current
		},
		onNew: async (message) => {
			parentIdRef.current = message.parentId;
			const command_0 = convertAppendMessageToCommand(message);
			commandQueue.enqueue(command_0);
		},
		...options.capabilities?.edit && { onEdit: async (message_0) => {
			parentIdRef.current = message_0.parentId;
			const command_1 = convertAppendMessageToCommand(message_0);
			commandQueue.enqueue(command_1);
		} },
		onCancel: async () => {
			runManager.cancel();
		},
		onResume: async () => {
			if (!options.resumeApi) throw new Error("Must pass resumeApi to options to resume runs");
			resumeFlagRef.current = true;
			runManager.schedule();
		},
		onAddToolResult: async (toolOptions) => {
			const command_2 = {
				type: "add-tool-result",
				toolCallId: toolOptions.toolCallId,
				result: toolOptions.result,
				toolName: toolOptions.toolName,
				isError: toolOptions.isError,
				...toolOptions.artifact && { artifact: toolOptions.artifact },
				...toolOptions.modelContent !== void 0 && { modelContent: toolOptions.modelContent }
			};
			commandQueue.enqueue(command_2);
		},
		onLoadExternalState: async (state) => {
			agentStateRef.current = state;
			rerender((prev_0) => prev_0 + 1);
		}
	});
	return runtime;
};
/**
* @alpha This is an experimental API that is subject to change.
*/
var useAssistantTransportRuntime = (options) => {
	return useRemoteThreadListRuntime({
		runtimeHook: function RuntimeHook() {
			return useAssistantTransportThreadRuntime(options);
		},
		adapter: new InMemoryThreadListAdapter(),
		allowNesting: true
	});
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/context/react/utils/createContextHook.js
/**
* Creates a context hook with optional support.
* @param context - The React context to consume.
* @param providerName - The name of the provider for error messages.
* @returns A hook function that provides the context value.
*/
function createContextHook(context, providerName) {
	function useContextHook(options) {
		const contextValue = useContext(context);
		if (!options?.optional && !contextValue) throw new Error(`This component must be used within ${providerName}.`);
		return contextValue;
	}
	return useContextHook;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/context/react/utils/createContextStoreHook.js
/**
* Creates hooks for accessing a store within a context.
* @param contextHook - The hook to access the context.
* @param contextKey - The key of the store in the context.
* @returns An object containing the hooks: `use...` and `use...Store`.
*/
function createContextStoreHook(contextHook, contextKey) {
	function useStoreStoreHook(options) {
		const context = contextHook(options);
		if (!context) return null;
		return context[contextKey];
	}
	function useStoreHook(param) {
		let optional = false;
		let selector;
		if (typeof param === "function") selector = param;
		else if (param && typeof param === "object") {
			optional = !!param.optional;
			selector = param.selector;
		}
		const useStore = useStoreStoreHook({ optional });
		if (!useStore) return null;
		return selector ? useStore(selector) : useStore();
	}
	return {
		[contextKey]: useStoreHook,
		[`${contextKey}Store`]: useStoreStoreHook
	};
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/context/react/ThreadViewportContext.js
var ThreadViewportContext = createContext(null);
var { useThreadViewport, useThreadViewportStore } = createContextStoreHook(createContextHook(ThreadViewportContext, "ThreadPrimitive.Viewport"), "useThreadViewport");
//#endregion
//#region node_modules/@assistant-ui/react/dist/devtools/DevToolsHooks.js
var cachedHook;
var getHook = () => {
	if (cachedHook) return cachedHook;
	const createHook = () => ({
		apis: /* @__PURE__ */ new Map(),
		nextId: 0,
		listeners: /* @__PURE__ */ new Set()
	});
	if (typeof window === "undefined") {
		cachedHook = createHook();
		return cachedHook;
	}
	const existingHook = window.__ASSISTANT_UI_DEVTOOLS_HOOK__;
	if (existingHook) {
		cachedHook = existingHook;
		return existingHook;
	}
	const newHook = createHook();
	window.__ASSISTANT_UI_DEVTOOLS_HOOK__ = newHook;
	cachedHook = newHook;
	return newHook;
};
var DevToolsHooks = class DevToolsHooks {
	static subscribe(listener) {
		const hook = getHook();
		hook.listeners.add(listener);
		return () => {
			hook.listeners.delete(listener);
		};
	}
	static clearEventLogs(apiId) {
		const entry = getHook().apis.get(apiId);
		if (!entry) return;
		entry.logs = [];
		DevToolsHooks.notifyListeners(apiId);
	}
	static getApis() {
		return getHook().apis;
	}
	static notifyListeners(apiId) {
		getHook().listeners.forEach((listener) => listener(apiId));
	}
};
var DevToolsProviderApi = class DevToolsProviderApi {
	static MAX_EVENT_LOGS_PER_API = 200;
	static register(aui) {
		const hook = getHook();
		for (const entry of hook.apis.values()) if (entry.api === aui) return () => {};
		const apiId = hook.nextId++;
		const entry = {
			api: aui,
			logs: []
		};
		const eventUnsubscribe = aui.on?.("*", (e) => {
			const entry = hook.apis.get(apiId);
			if (!entry) return;
			entry.logs.push({
				time: /* @__PURE__ */ new Date(),
				event: e.event,
				data: e.payload
			});
			if (entry.logs.length > DevToolsProviderApi.MAX_EVENT_LOGS_PER_API) entry.logs = entry.logs.slice(-DevToolsProviderApi.MAX_EVENT_LOGS_PER_API);
			DevToolsProviderApi.notifyListeners(apiId);
		});
		const stateUnsubscribe = aui.subscribe?.(() => {
			DevToolsProviderApi.notifyListeners(apiId);
		});
		hook.apis.set(apiId, entry);
		DevToolsProviderApi.notifyListeners(apiId);
		return () => {
			const hook = getHook();
			if (!hook.apis.get(apiId)) return;
			eventUnsubscribe?.();
			stateUnsubscribe?.();
			hook.apis.delete(apiId);
			DevToolsProviderApi.notifyListeners(apiId);
		};
	}
	static notifyListeners(apiId) {
		getHook().listeners.forEach((listener) => listener(apiId));
	}
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/context/stores/ThreadViewport.js
var createSizeRegistry = (onChange) => {
	const entries = /* @__PURE__ */ new Map();
	const recalculate = () => {
		let total = 0;
		for (const height of entries.values()) total += height;
		onChange(total);
	};
	return { register: () => {
		const id = Symbol();
		entries.set(id, 0);
		return {
			setHeight: (height) => {
				if (entries.get(id) !== height) {
					entries.set(id, height);
					recalculate();
				}
			},
			unregister: () => {
				entries.delete(id);
				recalculate();
			}
		};
	} };
};
var makeThreadViewportStore = (options = {}) => {
	const scrollToBottomListeners = /* @__PURE__ */ new Set();
	const viewportRegistry = createSizeRegistry((total) => {
		store.setState({ height: {
			...store.getState().height,
			viewport: total
		} });
	});
	const insetRegistry = createSizeRegistry((total) => {
		store.setState({ height: {
			...store.getState().height,
			inset: total
		} });
	});
	const registerElementSlot = (key, element) => {
		store.setState({ element: {
			...store.getState().element,
			[key]: element
		} });
		return () => {
			if (store.getState().element[key] !== element) return;
			store.setState({ element: {
				...store.getState().element,
				[key]: null
			} });
		};
	};
	const store = create(() => ({
		isAtBottom: true,
		scrollToBottom: ({ behavior = "auto" } = {}) => {
			for (const listener of scrollToBottomListeners) listener({ behavior });
		},
		onScrollToBottom: (callback) => {
			scrollToBottomListeners.add(callback);
			return () => {
				scrollToBottomListeners.delete(callback);
			};
		},
		turnAnchor: options.turnAnchor ?? "bottom",
		topAnchorMessageClamp: {
			tallerThan: options.topAnchorMessageClamp?.tallerThan ?? "10em",
			visibleHeight: options.topAnchorMessageClamp?.visibleHeight ?? "6em"
		},
		height: {
			viewport: 0,
			inset: 0
		},
		element: {
			viewport: null,
			anchor: null,
			target: null
		},
		targetConfig: null,
		topAnchorTurn: null,
		registerViewport: viewportRegistry.register,
		registerContentInset: insetRegistry.register,
		registerViewportElement: (element) => registerElementSlot("viewport", element),
		registerAnchorElement: (element) => registerElementSlot("anchor", element),
		registerAnchorTargetElement: (element, config) => {
			store.setState({
				element: {
					...store.getState().element,
					target: element
				},
				targetConfig: element && config ? config : null
			});
			return () => {
				if (store.getState().element.target !== element) return;
				store.setState({
					element: {
						...store.getState().element,
						target: null
					},
					targetConfig: null
				});
			};
		},
		setTopAnchorTurn: (topAnchorTurn) => {
			store.setState({ topAnchorTurn });
		}
	}));
	return store;
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/context/ReadonlyStore.js
var writableStore = (store) => {
	return store;
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/context/providers/ThreadViewportProvider.js
var useThreadViewportStoreValue = (options) => {
	const $ = c(11);
	let t0;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t0 = { optional: true };
		$[0] = t0;
	} else t0 = $[0];
	const outerViewport = useThreadViewportStore(t0);
	let t1;
	if ($[1] !== options) {
		t1 = () => makeThreadViewportStore(options);
		$[1] = options;
		$[2] = t1;
	} else t1 = $[2];
	const [store] = useState(t1);
	let t2;
	let t3;
	if ($[3] !== outerViewport || $[4] !== store) {
		t2 = () => outerViewport?.getState().onScrollToBottom(() => {
			store.getState().scrollToBottom();
		});
		t3 = [outerViewport, store];
		$[3] = outerViewport;
		$[4] = store;
		$[5] = t2;
		$[6] = t3;
	} else {
		t2 = $[5];
		t3 = $[6];
	}
	useEffect(t2, t3);
	let t4;
	let t5;
	if ($[7] !== outerViewport || $[8] !== store) {
		t4 = () => {
			if (!outerViewport) return;
			return store.subscribe((state) => {
				if (outerViewport.getState().isAtBottom !== state.isAtBottom) writableStore(outerViewport).setState({ isAtBottom: state.isAtBottom });
			});
		};
		t5 = [store, outerViewport];
		$[7] = outerViewport;
		$[8] = store;
		$[9] = t4;
		$[10] = t5;
	} else {
		t4 = $[9];
		t5 = $[10];
	}
	useEffect(t4, t5);
	return store;
};
var ThreadPrimitiveViewportProvider = (t0) => {
	const $ = c(7);
	const { children, options: t1 } = t0;
	let t2;
	if ($[0] !== t1) {
		t2 = t1 === void 0 ? {} : t1;
		$[0] = t1;
		$[1] = t2;
	} else t2 = $[1];
	const useThreadViewport = useThreadViewportStoreValue(t2);
	let t3;
	if ($[2] !== useThreadViewport) {
		t3 = () => ({ useThreadViewport });
		$[2] = useThreadViewport;
		$[3] = t3;
	} else t3 = $[3];
	const [context] = useState(t3);
	let t4;
	if ($[4] !== children || $[5] !== context) {
		t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadViewportContext.Provider, {
			value: context,
			children
		});
		$[4] = children;
		$[5] = context;
		$[6] = t4;
	} else t4 = $[6];
	return t4;
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/AssistantRuntimeProvider.js
var DevToolsRegistration = () => {
	const $ = c(3);
	const aui = useAui();
	let t0;
	let t1;
	if ($[0] !== aui) {
		t0 = () => {
			if (typeof process === "undefined" || false) return;
			return DevToolsProviderApi.register(aui);
		};
		t1 = [aui];
		$[0] = aui;
		$[1] = t0;
		$[2] = t1;
	} else {
		t0 = $[1];
		t1 = $[2];
	}
	useEffect(t0, t1);
	return null;
};
var AssistantRuntimeProviderImpl = (t0) => {
	const $ = c(7);
	const { children, aui, runtime } = t0;
	const t1 = aui ?? null;
	let t2;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DevToolsRegistration, {});
		$[0] = t2;
	} else t2 = $[0];
	let t3;
	if ($[1] !== children) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadPrimitiveViewportProvider, { children });
		$[1] = children;
		$[2] = t3;
	} else t3 = $[2];
	let t4;
	if ($[3] !== runtime || $[4] !== t1 || $[5] !== t3) {
		t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AssistantProviderBase, {
			runtime,
			aui: t1,
			children: [t2, t3]
		});
		$[3] = runtime;
		$[4] = t1;
		$[5] = t3;
		$[6] = t4;
	} else t4 = $[6];
	return t4;
};
var AssistantRuntimeProvider = (0, react_shim_exports.memo)(AssistantRuntimeProviderImpl);
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/clients/no-op-composer-client.js
var useNoOpComposerClient = (t0) => {
	const $ = c(7);
	const { type } = t0;
	let t1;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = [];
		$[0] = t1;
	} else t1 = $[0];
	let t2;
	if ($[1] === Symbol.for("react.memo_cache_sentinel")) {
		t2 = {};
		$[1] = t2;
	} else t2 = $[1];
	let t3;
	if ($[2] === Symbol.for("react.memo_cache_sentinel")) {
		t3 = [];
		$[2] = t3;
	} else t3 = $[2];
	let t4;
	if ($[3] !== type) {
		t4 = {
			isEditing: false,
			isEmpty: true,
			text: "",
			attachmentAccept: "*",
			attachments: t1,
			role: "user",
			runConfig: t2,
			canCancel: false,
			canSend: false,
			type,
			dictation: void 0,
			quote: void 0,
			queue: t3
		};
		$[3] = type;
		$[4] = t4;
	} else t4 = $[4];
	const state = t4;
	let t5;
	if ($[5] !== state) {
		t5 = {
			getState: () => state,
			setText: _temp$43,
			setRole: _temp2$14,
			setRunConfig: _temp3$7,
			addAttachment: _temp4$6,
			clearAttachments: _temp5$4,
			attachment: _temp6$4,
			reset: _temp7$4,
			send: _temp8$4,
			cancel: _temp9$4,
			startDictation: _temp0$4,
			stopDictation: _temp1$4,
			beginEdit: _temp10$2,
			setQuote: _temp11$2,
			queueItem: _temp12$1
		};
		$[5] = state;
		$[6] = t5;
	} else t5 = $[6];
	return t5;
};
var NoOpComposerClient = resource(useNoOpComposerClient);
function _temp$43() {
	throw new Error("Not supported");
}
function _temp2$14() {
	throw new Error("Not supported");
}
function _temp3$7() {
	throw new Error("Not supported");
}
function _temp4$6() {
	throw new Error("Not supported");
}
function _temp5$4() {
	throw new Error("Not supported");
}
function _temp6$4() {
	throw new Error("Not supported");
}
function _temp7$4() {
	throw new Error("Not supported");
}
function _temp8$4() {
	throw new Error("Not supported");
}
function _temp9$4() {
	throw new Error("Not supported");
}
function _temp0$4() {
	throw new Error("Not supported");
}
function _temp1$4() {
	throw new Error("Not supported");
}
function _temp10$2() {
	throw new Error("Not supported");
}
function _temp11$2() {
	throw new Error("Not supported");
}
function _temp12$1() {
	throw new Error("Not supported");
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/clients/thread-message-client.js
var useThreadMessagePartClient = (t0) => {
	const $ = c(5);
	const { part } = t0;
	let t1;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = { type: "complete" };
		$[0] = t1;
	} else t1 = $[0];
	let t2;
	if ($[1] !== part) {
		t2 = {
			...part,
			status: t1
		};
		$[1] = part;
		$[2] = t2;
	} else t2 = $[2];
	const state = t2;
	let t3;
	if ($[3] !== state) {
		t3 = {
			getState: () => state,
			addToolResult: _temp$42,
			resumeToolCall: _temp2$13,
			respondToToolApproval: _temp3$6
		};
		$[3] = state;
		$[4] = t3;
	} else t3 = $[4];
	return t3;
};
var ThreadMessagePartClient = resource(useThreadMessagePartClient);
var useThreadMessageAttachmentClient = ({ attachment }) => {
	return {
		getState: () => attachment,
		remove: () => {
			throw new Error("Not supported");
		}
	};
};
var ThreadMessageAttachmentClient = resource(useThreadMessageAttachmentClient);
var useThreadMessageClient = (t0) => {
	const $ = c(35);
	const { message, index, isLast: t1, branchNumber: t2, branchCount: t3 } = t0;
	const isLast = t1 === void 0 ? true : t1;
	const branchNumber = t2 === void 0 ? 1 : t2;
	const branchCount = t3 === void 0 ? 1 : t3;
	const [isCopiedState, setIsCopied] = useState(false);
	const [isHoveringState, setIsHovering] = useState(false);
	let t4;
	if ($[0] !== message.content) {
		t4 = message.content.map(_temp4$5);
		$[0] = message.content;
		$[1] = t4;
	} else t4 = $[1];
	const parts = useClientLookup(t4);
	let t5;
	if ($[2] !== message.attachments) {
		t5 = message.attachments ?? [];
		$[2] = message.attachments;
		$[3] = t5;
	} else t5 = $[3];
	let t6;
	if ($[4] !== t5) {
		t6 = t5.map(_temp5$3);
		$[4] = t5;
		$[5] = t6;
	} else t6 = $[5];
	const attachments = useClientLookup(t6);
	let t7;
	if ($[6] === Symbol.for("react.memo_cache_sentinel")) {
		t7 = NoOpComposerClient({ type: "edit" });
		$[6] = t7;
	} else t7 = $[6];
	const composer = useResource(t7);
	let t8;
	if ($[7] !== composer) {
		t8 = composer.getState();
		$[7] = composer;
		$[8] = t8;
	} else t8 = $[8];
	const composerState = t8;
	let t9;
	if ($[9] !== branchCount || $[10] !== branchNumber || $[11] !== composerState || $[12] !== index || $[13] !== isCopiedState || $[14] !== isHoveringState || $[15] !== isLast || $[16] !== message || $[17] !== parts.state) {
		t9 = {
			...message,
			parts: parts.state,
			composer: composerState,
			parentId: null,
			index,
			isLast,
			branchNumber,
			branchCount,
			speech: void 0,
			isCopied: isCopiedState,
			isHovering: isHoveringState
		};
		$[9] = branchCount;
		$[10] = branchNumber;
		$[11] = composerState;
		$[12] = index;
		$[13] = isCopiedState;
		$[14] = isHoveringState;
		$[15] = isLast;
		$[16] = message;
		$[17] = parts.state;
		$[18] = t9;
	} else t9 = $[18];
	const state = t9;
	let t10;
	if ($[19] !== state) {
		t10 = () => state;
		$[19] = state;
		$[20] = t10;
	} else t10 = $[20];
	let t11;
	if ($[21] !== composer) {
		t11 = () => composer;
		$[21] = composer;
		$[22] = t11;
	} else t11 = $[22];
	let t12;
	if ($[23] !== parts) {
		t12 = (selector) => {
			if ("index" in selector) return parts.get({ index: selector.index });
			else return parts.get({ key: `toolCallId-${selector.toolCallId}` });
		};
		$[23] = parts;
		$[24] = t12;
	} else t12 = $[24];
	let t13;
	if ($[25] !== attachments) {
		t13 = (selector_0) => {
			if ("id" in selector_0) return attachments.get({ key: selector_0.id });
			else return attachments.get(selector_0);
		};
		$[25] = attachments;
		$[26] = t13;
	} else t13 = $[26];
	let t14;
	if ($[27] !== message) {
		t14 = () => getThreadMessageText(message);
		$[27] = message;
		$[28] = t14;
	} else t14 = $[28];
	let t15;
	if ($[29] !== t10 || $[30] !== t11 || $[31] !== t12 || $[32] !== t13 || $[33] !== t14) {
		t15 = {
			getState: t10,
			composer: t11,
			part: t12,
			attachment: t13,
			delete: _temp6$3,
			reload: _temp7$3,
			speak: _temp8$3,
			stopSpeaking: _temp9$3,
			submitFeedback: _temp0$3,
			switchToBranch: _temp1$3,
			getCopyText: t14,
			setIsCopied,
			setIsHovering
		};
		$[29] = t10;
		$[30] = t11;
		$[31] = t12;
		$[32] = t13;
		$[33] = t14;
		$[34] = t15;
	} else t15 = $[34];
	return t15;
};
var ThreadMessageClient = resource(useThreadMessageClient);
function _temp$42() {
	throw new Error("Not supported");
}
function _temp2$13() {
	throw new Error("Not supported");
}
function _temp3$6() {
	throw new Error("Not supported");
}
function _temp4$5(part, idx) {
	return withKey("toolCallId" in part && part.toolCallId != null ? `toolCallId-${part.toolCallId}` : `index-${idx}`, ThreadMessagePartClient({ part }), [part]);
}
function _temp5$3(attachment) {
	return withKey(attachment.id, ThreadMessageAttachmentClient({ attachment }), [attachment]);
}
function _temp6$3() {
	throw new Error("Not supported in ThreadMessageProvider");
}
function _temp7$3() {
	throw new Error("Not supported in ThreadMessageProvider");
}
function _temp8$3() {
	throw new Error("Not supported in ThreadMessageProvider");
}
function _temp9$3() {
	throw new Error("Not supported in ThreadMessageProvider");
}
function _temp0$3() {
	throw new Error("Not supported in ThreadMessageProvider");
}
function _temp1$3() {
	throw new Error("Not supported in ThreadMessageProvider");
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/context/providers/MessageProvider.js
var MessageProvider = (t0) => {
	const $ = c(9);
	let children;
	let t1;
	let t2;
	if ($[0] !== t0) {
		const { children: t3, ...props } = t0;
		children = t3;
		t2 = useAui;
		t1 = ThreadMessageClient(props);
		$[0] = t0;
		$[1] = children;
		$[2] = t1;
		$[3] = t2;
	} else {
		children = $[1];
		t1 = $[2];
		t2 = $[3];
	}
	let t3;
	if ($[4] !== t1) {
		t3 = { message: t1 };
		$[4] = t1;
		$[5] = t3;
	} else t3 = $[5];
	const aui = t2(t3);
	let t4;
	if ($[6] !== aui || $[7] !== children) {
		t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui,
			children
		});
		$[6] = aui;
		$[7] = children;
		$[8] = t4;
	} else t4 = $[8];
	return t4;
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/context/react/utils/ensureBinding.js
var debugVerifyPrototype = (runtime, prototype) => {
	const unboundMethods = Object.getOwnPropertyNames(prototype).filter((methodStr) => {
		const descriptor = Object.getOwnPropertyDescriptor(prototype, methodStr);
		const isMethod = descriptor && typeof descriptor.value === "function";
		if (!isMethod) return false;
		const methodName = methodStr;
		return isMethod && !methodName.startsWith("_") && methodName !== "constructor" && prototype[methodName] === runtime[methodName];
	});
	if (unboundMethods.length > 0) throw new Error(`The following methods are not bound: ${JSON.stringify(unboundMethods)}`);
	const prototypePrototype = Object.getPrototypeOf(prototype);
	if (prototypePrototype && prototypePrototype !== Object.prototype) debugVerifyPrototype(runtime, prototypePrototype);
};
var ensureBinding = (r) => {
	const runtime = r;
	if (runtime.__isBound) return;
	runtime.__internal_bindMethods?.();
	runtime.__isBound = true;
	debugVerifyPrototype(runtime, Object.getPrototypeOf(runtime));
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/context/react/utils/useRuntimeState.js
function useRuntimeStateInternal(runtime, t0) {
	const $ = c(4);
	const selector = t0 === void 0 ? identity : t0;
	ensureBinding(runtime);
	let t1;
	let t2;
	if ($[0] !== runtime || $[1] !== selector) {
		t1 = () => selector(runtime.getState());
		t2 = () => selector(runtime.getState());
		$[0] = runtime;
		$[1] = selector;
		$[2] = t1;
		$[3] = t2;
	} else {
		t1 = $[2];
		t2 = $[3];
	}
	const slice = useSyncExternalStore(runtime.subscribe, t1, t2);
	useDebugValue(slice);
	return slice;
}
var identity = (arg) => arg;
//#endregion
//#region node_modules/@assistant-ui/react/dist/context/react/utils/createStateHookForRuntime.js
function createStateHookForRuntime(useRuntime) {
	function useStoreHook(param) {
		let optional = false;
		let selector;
		if (typeof param === "function") selector = param;
		else if (param) {
			optional = !!param.optional;
			selector = param.selector;
		}
		const store = useRuntime({ optional });
		if (!store) return null;
		return useRuntimeStateInternal(store, selector);
	}
	return useStoreHook;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/hooks/AssistantContext.js
function useAssistantRuntime(options) {
	const $ = c(2);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = aui.threads().__internal_getAssistantRuntime?.() ?? null;
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const runtime = t0;
	if (!runtime && !options?.optional) throw new Error("AssistantRuntime is not available");
	return runtime;
}
var useThreadListRuntime = (opt) => {
	return useAssistantRuntime(opt)?.threads ?? null;
};
/**
* @deprecated Use {@link useAuiState}: `useAuiState((s) => s.threads)`. See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*/
var useThreadList = createStateHookForRuntime(useThreadListRuntime);
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/hooks/AttachmentContext.js
function useAttachmentRuntime(options) {
	const $ = c(2);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => aui.attachment.source ? aui.attachment().__internal_getRuntime?.() ?? null : null;
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const runtime = useAuiState(t0);
	if (!runtime && !options?.optional) throw new Error("AttachmentRuntime is not available");
	return runtime;
}
function useThreadComposerAttachmentRuntime(options) {
	const attachmentRuntime = useAttachmentRuntime(options);
	if (!attachmentRuntime) return null;
	if (attachmentRuntime.source !== "thread-composer") throw new Error("This component must be used within a thread's ComposerPrimitive.Attachments component.");
	return attachmentRuntime;
}
function useEditComposerAttachmentRuntime(options) {
	const attachmentRuntime = useAttachmentRuntime(options);
	if (!attachmentRuntime) return null;
	if (attachmentRuntime.source !== "edit-composer") throw new Error("This component must be used within a message's ComposerPrimitive.Attachments component.");
	return attachmentRuntime;
}
function useMessageAttachmentRuntime(options) {
	const attachmentRuntime = useAttachmentRuntime(options);
	if (!attachmentRuntime) return null;
	if (attachmentRuntime.source !== "message") throw new Error("This component must be used within a MessagePrimitive.Attachments component.");
	return attachmentRuntime;
}
/**
* @deprecated Use {@link useAuiState}: `useAuiState((s) => s.attachment)`. See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*/
var useAttachment = createStateHookForRuntime(useAttachmentRuntime);
var useThreadComposerAttachment = createStateHookForRuntime(useThreadComposerAttachmentRuntime);
var useEditComposerAttachment = createStateHookForRuntime(useEditComposerAttachmentRuntime);
var useMessageAttachment = createStateHookForRuntime(useMessageAttachmentRuntime);
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/hooks/ComposerContext.js
function useComposerRuntime(options) {
	const $ = c(2);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => aui.composer.source ? aui.composer().__internal_getRuntime?.() ?? null : null;
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const runtime = useAuiState(t0);
	if (!runtime && !options?.optional) throw new Error("ComposerRuntime is not available");
	return runtime;
}
/**
* @deprecated Use {@link useAuiState}: `useAuiState((s) => s.composer)`. See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*
* Hook to access the current composer state.
*
* This hook provides reactive access to the composer's state, including text content,
* attachments, editing status, and send/cancel capabilities.
*
* @param selector Optional selector function to pick specific state properties
* @returns The selected composer state or the entire composer state if no selector provided
*
* @example
* ```tsx
* // Before:
* function ComposerStatus() {
*   const text = useComposer((state) => state.text);
*   const canSend = useComposer((state) => state.canSend);
*   const attachmentCount = useComposer((state) => state.attachments.length);
*   return (
*     <div>
*       Text: {text.length} chars,
*       Attachments: {attachmentCount},
*       Can send: {canSend}
*     </div>
*   );
* }
*
* // After:
* function ComposerStatus() {
*   const text = useAuiState((s) => s.composer.text);
*   const canSend = useAuiState((s) => s.composer.canSend);
*   const attachmentCount = useAuiState((s) => s.composer.attachments.length);
*   return (
*     <div>
*       Text: {text.length} chars,
*       Attachments: {attachmentCount},
*       Can send: {canSend}
*     </div>
*   );
* }
* ```
*/
var useComposer = createStateHookForRuntime(useComposerRuntime);
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/hooks/MessageContext.js
function useMessageRuntime(options) {
	const $ = c(2);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => aui.message.source ? aui.message().__internal_getRuntime?.() ?? null : null;
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const runtime = useAuiState(t0);
	if (!runtime && !options?.optional) throw new Error("MessageRuntime is not available");
	return runtime;
}
/**
* @deprecated Use {@link useAuiState}: `useAuiState((s) => s.message)`. See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*
* Hook to access the current message state.
*
* This hook provides reactive access to the message's state, including content,
* role, status, and other message-level properties.
*
* @param selector Optional selector function to pick specific state properties
* @returns The selected message state or the entire message state if no selector provided
*
* @example
* ```tsx
* // Before:
* function MessageContent() {
*   const role = useMessage((state) => state.role);
*   const content = useMessage((state) => state.content);
*   const isLoading = useMessage((state) => state.status.type === "running");
*   return (
*     <div className={`message-${role}`}>
*       {isLoading ? "Loading..." : content.map(part => part.text).join("")}
*     </div>
*   );
* }
*
* // After:
* function MessageContent() {
*   const role = useAuiState((s) => s.message.role);
*   const content = useAuiState((s) => s.message.content);
*   const isLoading = useAuiState((s) => s.message.status.type === "running");
*   return (
*     <div className={`message-${role}`}>
*       {isLoading ? "Loading..." : content.map(part => part.text).join("")}
*     </div>
*   );
* }
* ```
*/
var useMessage = createStateHookForRuntime(useMessageRuntime);
var useEditComposerRuntime = (opt) => {
	return useMessageRuntime(opt)?.composer ?? null;
};
/**
* @deprecated Use {@link useAuiState}: `useAuiState((s) => s.message.composer)`. See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*/
var useEditComposer = createStateHookForRuntime(useEditComposerRuntime);
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/hooks/MessagePartContext.js
function useMessagePartRuntime(options) {
	const $ = c(2);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => aui.part.source ? aui.part().__internal_getRuntime?.() ?? null : null;
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const runtime = useAuiState(t0);
	if (!runtime && !options?.optional) throw new Error("MessagePartRuntime is not available");
	return runtime;
}
/**
* @deprecated Use {@link useAuiState}: `useAuiState((s) => s.part)`. See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*/
var useMessagePart = createStateHookForRuntime(useMessagePartRuntime);
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/hooks/ThreadContext.js
function useThreadRuntime(options) {
	const $ = c(2);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => aui.thread.source ? aui.thread().__internal_getRuntime?.() ?? null : null;
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const runtime = useAuiState(t0);
	if (!runtime && !options?.optional) throw new Error("ThreadRuntime is not available");
	return runtime;
}
/**
* @deprecated Use {@link useAuiState}: `useAuiState((s) => s.thread)`. See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*
* Hook to access the current thread state.
*
* This hook provides reactive access to the thread's state, including messages,
* running status, capabilities, and other thread-level properties.
*
* @param selector Optional selector function to pick specific state properties
* @returns The selected thread state or the entire thread state if no selector provided
*
* @example
* ```tsx
* // Before:
* function ThreadStatus() {
*   const isRunning = useThread((state) => state.isRunning);
*   const messageCount = useThread((state) => state.messages.length);
*   return <div>Running: {isRunning}, Messages: {messageCount}</div>;
* }
*
* // After:
* function ThreadStatus() {
*   const isRunning = useAuiState((s) => s.thread.isRunning);
*   const messageCount = useAuiState((s) => s.thread.messages.length);
*   return <div>Running: {isRunning}, Messages: {messageCount}</div>;
* }
* ```
*/
var useThread = createStateHookForRuntime(useThreadRuntime);
var useThreadComposerRuntime = (opt) => {
	return useThreadRuntime(opt)?.composer ?? null;
};
/**
* @deprecated Use {@link useAuiState}: `useAuiState((s) => s.thread.composer)`. See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*/
var useThreadComposer = createStateHookForRuntime(useThreadComposerRuntime);
function useThreadModelContext(options) {
	const $ = c(5);
	let t0;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t0 = {};
		$[0] = t0;
	} else t0 = $[0];
	const [, rerender] = useState(t0);
	const runtime = useThreadRuntime(options);
	let t1;
	if ($[1] !== rerender) {
		t1 = () => rerender({});
		$[1] = rerender;
		$[2] = t1;
	} else t1 = $[2];
	useAuiEvent("thread.modelContextUpdate", t1);
	if (!runtime) return null;
	let t2;
	if ($[3] !== runtime) {
		t2 = runtime?.getModelContext();
		$[3] = runtime;
		$[4] = t2;
	} else t2 = $[4];
	return t2;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/legacy-runtime/hooks/ThreadListItemContext.js
function useThreadListItemRuntime(options) {
	const $ = c(2);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => aui.threadListItem.source ? aui.threadListItem().__internal_getRuntime?.() ?? null : null;
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const runtime = useAuiState(t0);
	if (!runtime && !options?.optional) throw new Error("ThreadListItemRuntime is not available");
	return runtime;
}
/**
* @deprecated Use {@link useAuiState}: `useAuiState((s) => s.threadListItem)`. See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*/
var useThreadListItem = createStateHookForRuntime(useThreadListItemRuntime);
//#endregion
//#region node_modules/@assistant-ui/react/dist/model-context/makeAssistantVisible.js
var click = tool({
	parameters: {
		type: "object",
		properties: { clickId: { type: "string" } },
		required: ["clickId"]
	},
	execute: async ({ clickId }) => {
		const escapedClickId = CSS.escape(clickId);
		const el = document.querySelector(`[data-click-id='${escapedClickId}']`);
		if (el instanceof HTMLElement) {
			el.click();
			await new Promise((resolve) => setTimeout(resolve, 2e3));
			return {};
		} else return "Element not found";
	}
});
var edit = tool({
	parameters: {
		type: "object",
		properties: {
			editId: { type: "string" },
			value: { type: "string" }
		},
		required: ["editId", "value"]
	},
	execute: async ({ editId, value }) => {
		const escapedEditId = CSS.escape(editId);
		const el = document.querySelector(`[data-edit-id='${escapedEditId}']`);
		if (el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement) {
			el.value = value;
			el.dispatchEvent(new Event("input", { bubbles: true }));
			el.dispatchEvent(new Event("change", { bubbles: true }));
			await new Promise((resolve) => setTimeout(resolve, 2e3));
			return {};
		} else return "Element not found";
	}
});
var ReadableContext = createContext(false);
var makeAssistantVisible = (Component, config) => {
	const ReadableComponent = (0, react_shim_exports.forwardRef)((props, outerRef) => {
		const $ = c(13);
		const isNestedReadable = useContext(ReadableContext);
		const clickId = (0, react_shim_exports.useId)();
		const componentRef = useRef(null);
		const aui = useAui();
		let t0;
		if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
			t0 = config ?? {};
			$[0] = t0;
		} else t0 = $[0];
		const { clickable, editable } = t0;
		let t1;
		let t2;
		if ($[1] !== aui || $[2] !== isNestedReadable) {
			t1 = () => aui.modelContext().register({ getModelContext: () => ({
				tools: {
					...clickable ? { click } : {},
					...editable ? { edit } : {}
				},
				system: !isNestedReadable ? componentRef.current?.outerHTML : void 0
			}) });
			t2 = [
				isNestedReadable,
				aui,
				clickable,
				editable
			];
			$[1] = aui;
			$[2] = isNestedReadable;
			$[3] = t1;
			$[4] = t2;
		} else {
			t1 = $[3];
			t2 = $[4];
		}
		useEffect(t1, t2);
		const ref = useComposedRefs(componentRef, outerRef);
		const t3 = props;
		let t4;
		let t5;
		if ($[5] !== clickId) {
			t4 = config?.clickable ? { "data-click-id": clickId } : {};
			t5 = config?.editable ? { "data-edit-id": clickId } : {};
			$[5] = clickId;
			$[6] = t4;
			$[7] = t5;
		} else {
			t4 = $[6];
			t5 = $[7];
		}
		let t6;
		if ($[8] !== ref || $[9] !== t3 || $[10] !== t4 || $[11] !== t5) {
			t6 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ReadableContext.Provider, {
				value: true,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Component, {
					...t3,
					...t4,
					...t5,
					ref
				})
			});
			$[8] = ref;
			$[9] = t3;
			$[10] = t4;
			$[11] = t5;
			$[12] = t6;
		} else t6 = $[12];
		return t6;
	});
	ReadableComponent.displayName = Component.displayName;
	return ReadableComponent;
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/model-context/frame/useAssistantFrameHost.js
/**
* React hook that manages the lifecycle of an AssistantFrameHost and its binding to the current AssistantRuntime.
*
* Usage example:
* ```typescript
* function MyComponent() {
*   const iframeRef = useRef<HTMLIFrameElement>(null);
*
*   useAssistantFrameHost({
*     iframeRef,
*     targetOrigin: "https://trusted-domain.com", // optional
*   });
*
*   return <iframe ref={iframeRef} src="..." />;
* }
* ```
*/
var useAssistantFrameHost = (t0) => {
	const $ = c(5);
	const { iframeRef, targetOrigin: t1, register } = t0;
	const targetOrigin = t1 === void 0 ? "*" : t1;
	let t2;
	let t3;
	if ($[0] !== iframeRef || $[1] !== register || $[2] !== targetOrigin) {
		t2 = () => {
			const iframeWindow = iframeRef.current?.contentWindow;
			if (!iframeWindow) return;
			const frameHost = new AssistantFrameHost(iframeWindow, targetOrigin);
			const unsubscribe = register(frameHost);
			return () => {
				frameHost.dispose();
				unsubscribe();
			};
		};
		t3 = [
			iframeRef,
			targetOrigin,
			register
		];
		$[0] = iframeRef;
		$[1] = register;
		$[2] = targetOrigin;
		$[3] = t2;
		$[4] = t3;
	} else {
		t2 = $[3];
		t3 = $[4];
	}
	useEffect(t2, t3);
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/_virtual/_rolldown/runtime.js
var __defProp = Object.defineProperty;
var __exportAll = (all, no_symbols) => {
	let target = {};
	for (var name in all) __defProp(target, name, {
		get: all[name],
		enumerable: true
	});
	if (!no_symbols) __defProp(target, Symbol.toStringTag, { value: "Module" });
	return target;
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/utils/Primitive.js
/**
* Thin wrapper around `@radix-ui/react-primitive` that adds `render` prop support.
*
* When `render` is provided, it is converted to the equivalent `asChild` pattern:
*   render={<Comp props />} + children  →  asChild + <Comp props>{children}</Comp>
*
* All prop merging, ref composition, and event handler chaining remain handled
* by Radix's battle-tested Slot implementation — we add zero custom logic for that.
*/
var NODES = [
	"a",
	"button",
	"div",
	"form",
	"h2",
	"h3",
	"img",
	"input",
	"label",
	"li",
	"nav",
	"ol",
	"p",
	"select",
	"span",
	"svg",
	"ul"
];
function withRenderProp(Component) {
	const Wrapped = (0, react_shim_exports.forwardRef)((t0, ref) => {
		const $ = c(17);
		let asChild;
		let children;
		let render;
		let rest;
		if ($[0] !== t0) {
			({render, asChild, children, ...rest} = t0);
			$[0] = t0;
			$[1] = asChild;
			$[2] = children;
			$[3] = render;
			$[4] = rest;
		} else {
			asChild = $[1];
			children = $[2];
			render = $[3];
			rest = $[4];
		}
		const Comp = Component;
		if (render && (0, react_shim_exports.isValidElement)(render)) {
			const renderChildren = children !== void 0 ? children : render.props.children;
			const t1 = rest;
			let t2;
			if ($[5] !== render || $[6] !== renderChildren) {
				t2 = (0, react_shim_exports.cloneElement)(render, void 0, renderChildren);
				$[5] = render;
				$[6] = renderChildren;
				$[7] = t2;
			} else t2 = $[7];
			let t3;
			if ($[8] !== ref || $[9] !== t1 || $[10] !== t2) {
				t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Comp, {
					...t1,
					asChild: true,
					ref,
					children: t2
				});
				$[8] = ref;
				$[9] = t1;
				$[10] = t2;
				$[11] = t3;
			} else t3 = $[11];
			return t3;
		}
		const t1 = rest;
		let t2;
		if ($[12] !== asChild || $[13] !== children || $[14] !== ref || $[15] !== t1) {
			t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Comp, {
				...t1,
				asChild,
				ref,
				children
			});
			$[12] = asChild;
			$[13] = children;
			$[14] = ref;
			$[15] = t1;
			$[16] = t2;
		} else t2 = $[16];
		return t2;
	});
	Wrapped.displayName = typeof Component === "string" ? Component : Component.displayName ?? Component.name ?? "Component";
	return Wrapped;
}
function createPrimitive(node) {
	const RadixComp = Primitive$1[node];
	const Component = withRenderProp(RadixComp);
	Component.displayName = `Primitive.${node}`;
	return Component;
}
var Primitive = NODES.reduce((acc, node) => {
	acc[node] = createPrimitive(node);
	return acc;
}, {});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBar/useActionBarFloatStatus.js
var useActionBarFloatStatus = (t0) => {
	const $ = c(5);
	const { hideWhenRunning, autohide, autohideFloat, forceVisible } = t0;
	let t1;
	if ($[0] !== autohide || $[1] !== autohideFloat || $[2] !== forceVisible || $[3] !== hideWhenRunning) {
		t1 = (s) => {
			if (hideWhenRunning && s.thread.isRunning) return "hidden";
			const autohideEnabled = autohide === "always" || autohide === "not-last" && !s.message.isLast;
			const isVisibleByInteraction = forceVisible || s.message.isHovering;
			if (!autohideEnabled) return "normal";
			if (!isVisibleByInteraction) return "hidden";
			if (autohideFloat === "always" || autohideFloat === "single-branch" && s.message.branchCount <= 1) return "floating";
			return "normal";
		};
		$[0] = autohide;
		$[1] = autohideFloat;
		$[2] = forceVisible;
		$[3] = hideWhenRunning;
		$[4] = t1;
	} else t1 = $[4];
	return useAuiState(t1);
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBar/ActionBarInteractionContext.js
var ActionBarInteractionContext = createContext(null);
var useActionBarInteractionContext = () => {
	return useContext(ActionBarInteractionContext);
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBar/ActionBarRoot.js
/**
* The root container for action bar components.
*
* This component provides intelligent visibility and floating behavior for action bars,
* automatically hiding and showing based on message state, hover status, and configuration.
* It supports floating mode for better UX when space is limited.
*
* @example
* ```tsx
* <ActionBarPrimitive.Root
*   hideWhenRunning={true}
*   autohide="not-last"
*   autohideFloat="single-branch"
* >
*   <ActionBarPrimitive.Copy />
*   <ActionBarPrimitive.Edit />
*   <ActionBarPrimitive.Reload />
* </ActionBarPrimitive.Root>
* ```
*/
var ActionBarPrimitiveRoot = (0, react_shim_exports.forwardRef)((t0, ref) => {
	const $ = c(18);
	let autohide;
	let autohideFloat;
	let hideWhenRunning;
	let rest;
	if ($[0] !== t0) {
		({hideWhenRunning, autohide, autohideFloat, ...rest} = t0);
		$[0] = t0;
		$[1] = autohide;
		$[2] = autohideFloat;
		$[3] = hideWhenRunning;
		$[4] = rest;
	} else {
		autohide = $[1];
		autohideFloat = $[2];
		hideWhenRunning = $[3];
		rest = $[4];
	}
	const [interactionCount, setInteractionCount] = useState(0);
	let t1;
	if ($[5] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = () => {
			let released = false;
			setInteractionCount(_temp$41);
			return () => {
				if (released) return;
				released = true;
				setInteractionCount(_temp2$12);
			};
		};
		$[5] = t1;
	} else t1 = $[5];
	const acquireInteractionLock = t1;
	let t2;
	if ($[6] === Symbol.for("react.memo_cache_sentinel")) {
		t2 = { acquireInteractionLock };
		$[6] = t2;
	} else t2 = $[6];
	const interactionContext = t2;
	const t3 = interactionCount > 0;
	let t4;
	if ($[7] !== autohide || $[8] !== autohideFloat || $[9] !== hideWhenRunning || $[10] !== t3) {
		t4 = {
			hideWhenRunning,
			autohide,
			autohideFloat,
			forceVisible: t3
		};
		$[7] = autohide;
		$[8] = autohideFloat;
		$[9] = hideWhenRunning;
		$[10] = t3;
		$[11] = t4;
	} else t4 = $[11];
	const hideAndfloatStatus = useActionBarFloatStatus(t4);
	if (hideAndfloatStatus === "hidden") return null;
	let t5;
	if ($[12] !== hideAndfloatStatus) {
		t5 = hideAndfloatStatus === "floating" ? { "data-floating": "true" } : null;
		$[12] = hideAndfloatStatus;
		$[13] = t5;
	} else t5 = $[13];
	let t6;
	if ($[14] !== ref || $[15] !== rest || $[16] !== t5) {
		t6 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ActionBarInteractionContext.Provider, {
			value: interactionContext,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
				...t5,
				...rest,
				ref
			})
		});
		$[14] = ref;
		$[15] = rest;
		$[16] = t5;
		$[17] = t6;
	} else t6 = $[17];
	return t6;
});
ActionBarPrimitiveRoot.displayName = "ActionBarPrimitive.Root";
function _temp$41(count) {
	return count + 1;
}
function _temp2$12(count_0) {
	return Math.max(0, count_0 - 1);
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBar/ActionBarCopy.js
/**
* Hook that provides copy functionality for action bar buttons.
*
* This hook returns a callback function that copies message content to the clipboard,
* or null if copying is not available. It handles both regular message content and
* composer text when in editing mode.
*
* @param options Configuration options
* @param options.copiedDuration Duration in milliseconds to show the copied state
* @returns A copy callback function, or null if copying is disabled
*
* @example
* ```tsx
* function CustomCopyButton() {
*   const copy = useActionBarPrimitiveCopy({ copiedDuration: 2000 });
*
*   return (
*     <button onClick={copy} disabled={!copy}>
*       {copy ? "Copy" : "Cannot Copy"}
*     </button>
*   );
* }
* ```
*/
var useActionBarPrimitiveCopy = (t0) => {
	const $ = c(4);
	let t1;
	if ($[0] !== t0) {
		t1 = t0 === void 0 ? {} : t0;
		$[0] = t0;
		$[1] = t1;
	} else t1 = $[1];
	const { copiedDuration: t2 } = t1;
	const copiedDuration = t2 === void 0 ? 3e3 : t2;
	let t3;
	if ($[2] !== copiedDuration) {
		t3 = {
			copiedDuration,
			copyToClipboard: _temp$40
		};
		$[2] = copiedDuration;
		$[3] = t3;
	} else t3 = $[3];
	const { copy, disabled } = useActionBarCopy(t3);
	if (disabled) return null;
	return copy;
};
/**
* A button component that copies message content to the clipboard.
*
* This component automatically handles copying message text to the clipboard
* and provides visual feedback through the data-copied attribute. It's disabled
* when there's no copyable content available.
*
* @example
* ```tsx
* <ActionBarPrimitive.Copy copiedDuration={2000}>
*   Copy Message
* </ActionBarPrimitive.Copy>
* ```
*/
var ActionBarPrimitiveCopy = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(20);
	let copiedDuration;
	let disabled;
	let onClick;
	let props;
	if ($[0] !== t0) {
		({copiedDuration, onClick, disabled, ...props} = t0);
		$[0] = t0;
		$[1] = copiedDuration;
		$[2] = disabled;
		$[3] = onClick;
		$[4] = props;
	} else {
		copiedDuration = $[1];
		disabled = $[2];
		onClick = $[3];
		props = $[4];
	}
	const isCopied = useAuiState(_temp2$11);
	let t1;
	if ($[5] !== copiedDuration) {
		t1 = { copiedDuration };
		$[5] = copiedDuration;
		$[6] = t1;
	} else t1 = $[6];
	const callback = useActionBarPrimitiveCopy(t1);
	let t2;
	if ($[7] !== isCopied) {
		t2 = isCopied ? { "data-copied": "true" } : {};
		$[7] = isCopied;
		$[8] = t2;
	} else t2 = $[8];
	const t3 = disabled || !callback;
	let t4;
	if ($[9] !== callback) {
		t4 = () => {
			callback?.();
		};
		$[9] = callback;
		$[10] = t4;
	} else t4 = $[10];
	let t5;
	if ($[11] !== onClick || $[12] !== t4) {
		t5 = composeEventHandlers(onClick, t4);
		$[11] = onClick;
		$[12] = t4;
		$[13] = t5;
	} else t5 = $[13];
	let t6;
	if ($[14] !== forwardedRef || $[15] !== props || $[16] !== t2 || $[17] !== t3 || $[18] !== t5) {
		t6 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.button, {
			type: "button",
			...t2,
			...props,
			ref: forwardedRef,
			disabled: t3,
			onClick: t5
		});
		$[14] = forwardedRef;
		$[15] = props;
		$[16] = t2;
		$[17] = t3;
		$[18] = t5;
		$[19] = t6;
	} else t6 = $[19];
	return t6;
});
ActionBarPrimitiveCopy.displayName = "ActionBarPrimitive.Copy";
function _temp$40(text) {
	if (typeof navigator === "undefined" || !navigator.clipboard) return Promise.reject(/* @__PURE__ */ new Error("Clipboard API is unavailable"));
	return navigator.clipboard.writeText(text);
}
function _temp2$11(s) {
	return s.message.isCopied;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/utils/createActionButton.js
var createActionButton = (displayName, useActionButton, forwardProps = []) => {
	const ActionButton = (0, react_shim_exports.forwardRef)((props, forwardedRef) => {
		const $ = c(6);
		const forwardedProps = {};
		const primitiveProps = {};
		Object.keys(props).forEach((key) => {
			if (forwardProps.includes(key)) forwardedProps[key] = props[key];
			else primitiveProps[key] = props[key];
		});
		const callback = useActionButton(forwardedProps) ?? void 0;
		const t0 = Primitive;
		const t1 = "button";
		const t2 = primitiveProps.disabled || !callback;
		const t3 = composeEventHandlers(primitiveProps.onClick, callback);
		let t4;
		if ($[0] !== forwardedRef || $[1] !== primitiveProps || $[2] !== t0.button || $[3] !== t2 || $[4] !== t3) {
			t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(t0.button, {
				...primitiveProps,
				type: t1,
				ref: forwardedRef,
				disabled: t2,
				onClick: t3
			});
			$[0] = forwardedRef;
			$[1] = primitiveProps;
			$[2] = t0.button;
			$[3] = t2;
			$[4] = t3;
			$[5] = t4;
		} else t4 = $[5];
		return t4;
	});
	ActionButton.displayName = displayName;
	return ActionButton;
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBar/ActionBarReload.js
/**
* Hook that provides reload functionality for action bar buttons.
*
* This hook returns a callback function that reloads/regenerates the current assistant message,
* or null if reloading is not available (e.g., thread is running, disabled, or message is not from assistant).
*
* @returns A reload callback function, or null if reloading is disabled
*
* @example
* ```tsx
* function CustomReloadButton() {
*   const reload = useActionBarReload();
*
*   return (
*     <button onClick={reload} disabled={!reload}>
*       {reload ? "Reload Message" : "Cannot Reload"}
*     </button>
*   );
* }
* ```
*/
var useActionBarReload$1 = () => {
	const { disabled, reload } = useActionBarReload();
	if (disabled) return null;
	return reload;
};
/**
* A button component that reloads/regenerates the current assistant message.
*
* This component automatically handles reloading the current assistant message
* and is disabled when reloading is not available (e.g., thread is running,
* disabled, or message is not from assistant).
*
* @example
* ```tsx
* <ActionBarPrimitive.Reload>
*   Reload Message
* </ActionBarPrimitive.Reload>
* ```
*/
var ActionBarPrimitiveReload = createActionButton("ActionBarPrimitive.Reload", useActionBarReload$1);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBar/ActionBarEdit.js
/**
* Hook that provides edit functionality for action bar buttons.
*
* This hook returns a callback function that starts editing the current message,
* or null if editing is not available (e.g., already in editing mode).
*
* @returns An edit callback function, or null if editing is disabled
*
* @example
* ```tsx
* function CustomEditButton() {
*   const edit = useActionBarEdit();
*
*   return (
*     <button onClick={edit} disabled={!edit}>
*       {edit ? "Edit Message" : "Cannot Edit"}
*     </button>
*   );
* }
* ```
*/
var useActionBarEdit$1 = () => {
	const { disabled, edit } = useActionBarEdit();
	if (disabled) return null;
	return edit;
};
/**
* A button component that starts editing the current message.
*
* This component automatically handles starting the edit mode for the current message
* and is disabled when editing is not available (e.g., already in editing mode).
*
* @example
* ```tsx
* <ActionBarPrimitive.Edit>
*   Edit Message
* </ActionBarPrimitive.Edit>
* ```
*/
var ActionBarPrimitiveEdit = createActionButton("ActionBarPrimitive.Edit", useActionBarEdit$1);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBar/ActionBarSpeak.js
var useActionBarSpeak$1 = () => {
	const { disabled, speak } = useActionBarSpeak();
	if (disabled) return null;
	return speak;
};
var ActionBarPrimitiveSpeak = createActionButton("ActionBarPrimitive.Speak", useActionBarSpeak$1);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBar/ActionBarStopSpeaking.js
var useActionBarStopSpeaking$1 = () => {
	const { disabled, stopSpeaking } = useActionBarStopSpeaking();
	if (disabled) return null;
	return stopSpeaking;
};
var ActionBarPrimitiveStopSpeaking = (0, react_shim_exports.forwardRef)((props, ref) => {
	const $ = c(12);
	const callback = useActionBarStopSpeaking$1();
	let t0;
	if ($[0] !== callback) {
		t0 = (e) => {
			if (callback) {
				e.preventDefault();
				callback();
			}
		};
		$[0] = callback;
		$[1] = t0;
	} else t0 = $[1];
	useEscapeKeydown(t0);
	const t1 = !callback;
	let t2;
	if ($[2] !== callback) {
		t2 = () => {
			callback?.();
		};
		$[2] = callback;
		$[3] = t2;
	} else t2 = $[3];
	let t3;
	if ($[4] !== props.onClick || $[5] !== t2) {
		t3 = composeEventHandlers(props.onClick, t2);
		$[4] = props.onClick;
		$[5] = t2;
		$[6] = t3;
	} else t3 = $[6];
	let t4;
	if ($[7] !== props || $[8] !== ref || $[9] !== t1 || $[10] !== t3) {
		t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.button, {
			type: "button",
			disabled: t1,
			...props,
			ref,
			onClick: t3
		});
		$[7] = props;
		$[8] = ref;
		$[9] = t1;
		$[10] = t3;
		$[11] = t4;
	} else t4 = $[11];
	return t4;
});
ActionBarPrimitiveStopSpeaking.displayName = "ActionBarPrimitive.StopSpeaking";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBar/ActionBarFeedbackPositive.js
var useActionBarFeedbackPositive$1 = () => {
	const { submit } = useActionBarFeedbackPositive();
	return submit;
};
var ActionBarPrimitiveFeedbackPositive = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(17);
	let disabled;
	let onClick;
	let props;
	if ($[0] !== t0) {
		({onClick, disabled, ...props} = t0);
		$[0] = t0;
		$[1] = disabled;
		$[2] = onClick;
		$[3] = props;
	} else {
		disabled = $[1];
		onClick = $[2];
		props = $[3];
	}
	const isSubmitted = useAuiState(_temp$39);
	const callback = useActionBarFeedbackPositive$1();
	let t1;
	if ($[4] !== isSubmitted) {
		t1 = isSubmitted ? { "data-submitted": "true" } : {};
		$[4] = isSubmitted;
		$[5] = t1;
	} else t1 = $[5];
	const t2 = disabled || !callback;
	let t3;
	if ($[6] !== callback) {
		t3 = () => {
			callback?.();
		};
		$[6] = callback;
		$[7] = t3;
	} else t3 = $[7];
	let t4;
	if ($[8] !== onClick || $[9] !== t3) {
		t4 = composeEventHandlers(onClick, t3);
		$[8] = onClick;
		$[9] = t3;
		$[10] = t4;
	} else t4 = $[10];
	let t5;
	if ($[11] !== forwardedRef || $[12] !== props || $[13] !== t1 || $[14] !== t2 || $[15] !== t4) {
		t5 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.button, {
			type: "button",
			...t1,
			...props,
			ref: forwardedRef,
			disabled: t2,
			onClick: t4
		});
		$[11] = forwardedRef;
		$[12] = props;
		$[13] = t1;
		$[14] = t2;
		$[15] = t4;
		$[16] = t5;
	} else t5 = $[16];
	return t5;
});
ActionBarPrimitiveFeedbackPositive.displayName = "ActionBarPrimitive.FeedbackPositive";
function _temp$39(s) {
	return s.message.metadata.submittedFeedback?.type === "positive";
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBar/ActionBarFeedbackNegative.js
var useActionBarFeedbackNegative$1 = () => {
	const { submit } = useActionBarFeedbackNegative();
	return submit;
};
var ActionBarPrimitiveFeedbackNegative = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(17);
	let disabled;
	let onClick;
	let props;
	if ($[0] !== t0) {
		({onClick, disabled, ...props} = t0);
		$[0] = t0;
		$[1] = disabled;
		$[2] = onClick;
		$[3] = props;
	} else {
		disabled = $[1];
		onClick = $[2];
		props = $[3];
	}
	const isSubmitted = useAuiState(_temp$38);
	const callback = useActionBarFeedbackNegative$1();
	let t1;
	if ($[4] !== isSubmitted) {
		t1 = isSubmitted ? { "data-submitted": "true" } : {};
		$[4] = isSubmitted;
		$[5] = t1;
	} else t1 = $[5];
	const t2 = disabled || !callback;
	let t3;
	if ($[6] !== callback) {
		t3 = () => {
			callback?.();
		};
		$[6] = callback;
		$[7] = t3;
	} else t3 = $[7];
	let t4;
	if ($[8] !== onClick || $[9] !== t3) {
		t4 = composeEventHandlers(onClick, t3);
		$[8] = onClick;
		$[9] = t3;
		$[10] = t4;
	} else t4 = $[10];
	let t5;
	if ($[11] !== forwardedRef || $[12] !== props || $[13] !== t1 || $[14] !== t2 || $[15] !== t4) {
		t5 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.button, {
			type: "button",
			...t1,
			...props,
			ref: forwardedRef,
			disabled: t2,
			onClick: t4
		});
		$[11] = forwardedRef;
		$[12] = props;
		$[13] = t1;
		$[14] = t2;
		$[15] = t4;
		$[16] = t5;
	} else t5 = $[16];
	return t5;
});
ActionBarPrimitiveFeedbackNegative.displayName = "ActionBarPrimitive.FeedbackNegative";
function _temp$38(s) {
	return s.message.metadata.submittedFeedback?.type === "negative";
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBar/ActionBarExportMarkdown.js
var useActionBarExportMarkdown = (t0) => {
	const $ = c(6);
	let t1;
	if ($[0] !== t0) {
		t1 = t0 === void 0 ? {} : t0;
		$[0] = t0;
		$[1] = t1;
	} else t1 = $[1];
	const { filename, onExport } = t1;
	const aui = useAui();
	const hasExportableContent = useAuiState(_temp2$10);
	let t2;
	if ($[2] !== aui || $[3] !== filename || $[4] !== onExport) {
		t2 = async () => {
			const content = aui.message().getCopyText();
			if (!content) return;
			if (onExport) {
				await onExport(content);
				return;
			}
			const blob = new Blob([content], { type: "text/markdown" });
			const url = URL.createObjectURL(blob);
			const a = document.createElement("a");
			a.href = url;
			a.download = filename ?? `message-${Date.now()}.md`;
			a.click();
			URL.revokeObjectURL(url);
		};
		$[2] = aui;
		$[3] = filename;
		$[4] = onExport;
		$[5] = t2;
	} else t2 = $[5];
	const callback = t2;
	if (!hasExportableContent) return null;
	return callback;
};
var ActionBarPrimitiveExportMarkdown = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(19);
	let disabled;
	let filename;
	let onClick;
	let onExport;
	let props;
	if ($[0] !== t0) {
		({filename, onExport, onClick, disabled, ...props} = t0);
		$[0] = t0;
		$[1] = disabled;
		$[2] = filename;
		$[3] = onClick;
		$[4] = onExport;
		$[5] = props;
	} else {
		disabled = $[1];
		filename = $[2];
		onClick = $[3];
		onExport = $[4];
		props = $[5];
	}
	let t1;
	if ($[6] !== filename || $[7] !== onExport) {
		t1 = {
			filename,
			onExport
		};
		$[6] = filename;
		$[7] = onExport;
		$[8] = t1;
	} else t1 = $[8];
	const callback = useActionBarExportMarkdown(t1);
	const t2 = disabled || !callback;
	let t3;
	if ($[9] !== callback) {
		t3 = () => {
			callback?.();
		};
		$[9] = callback;
		$[10] = t3;
	} else t3 = $[10];
	let t4;
	if ($[11] !== onClick || $[12] !== t3) {
		t4 = composeEventHandlers(onClick, t3);
		$[11] = onClick;
		$[12] = t3;
		$[13] = t4;
	} else t4 = $[13];
	let t5;
	if ($[14] !== forwardedRef || $[15] !== props || $[16] !== t2 || $[17] !== t4) {
		t5 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.button, {
			type: "button",
			...props,
			ref: forwardedRef,
			disabled: t2,
			onClick: t4
		});
		$[14] = forwardedRef;
		$[15] = props;
		$[16] = t2;
		$[17] = t4;
		$[18] = t5;
	} else t5 = $[18];
	return t5;
});
ActionBarPrimitiveExportMarkdown.displayName = "ActionBarPrimitive.ExportMarkdown";
function _temp$37(c) {
	return c.type === "text" && c.text.length > 0;
}
function _temp2$10(s) {
	return (s.message.role !== "assistant" || s.message.status?.type !== "running") && s.message.parts.some(_temp$37);
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBar.js
var actionBar_exports = /* @__PURE__ */ __exportAll({
	Copy: () => ActionBarPrimitiveCopy,
	Edit: () => ActionBarPrimitiveEdit,
	ExportMarkdown: () => ActionBarPrimitiveExportMarkdown,
	FeedbackNegative: () => ActionBarPrimitiveFeedbackNegative,
	FeedbackPositive: () => ActionBarPrimitiveFeedbackPositive,
	Reload: () => ActionBarPrimitiveReload,
	Root: () => ActionBarPrimitiveRoot,
	Speak: () => ActionBarPrimitiveSpeak,
	StopSpeaking: () => ActionBarPrimitiveStopSpeaking
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBarMore/scope.js
var useDropdownMenuScope$1 = createDropdownMenuScope();
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBarMore/ActionBarMoreRoot.js
var ActionBarMorePrimitiveRoot = (t0) => {
	const $ = c(25);
	let __scopeActionBarMore;
	let onOpenChange;
	let open;
	let rest;
	if ($[0] !== t0) {
		({__scopeActionBarMore, open, onOpenChange, ...rest} = t0);
		$[0] = t0;
		$[1] = __scopeActionBarMore;
		$[2] = onOpenChange;
		$[3] = open;
		$[4] = rest;
	} else {
		__scopeActionBarMore = $[1];
		onOpenChange = $[2];
		open = $[3];
		rest = $[4];
	}
	const scope = useDropdownMenuScope$1(__scopeActionBarMore);
	const actionBarInteraction = useActionBarInteractionContext();
	const releaseInteractionLockRef = useRef(null);
	const isControlled = open !== void 0;
	let t1;
	if ($[5] !== actionBarInteraction) {
		t1 = (nextOpen) => {
			if (nextOpen) {
				if (releaseInteractionLockRef.current) return;
				releaseInteractionLockRef.current = actionBarInteraction?.acquireInteractionLock() ?? null;
				return;
			}
			releaseInteractionLockRef.current?.();
			releaseInteractionLockRef.current = null;
		};
		$[5] = actionBarInteraction;
		$[6] = t1;
	} else t1 = $[6];
	const setInteractionOpen = t1;
	let t2;
	if ($[7] !== isControlled || $[8] !== onOpenChange || $[9] !== setInteractionOpen) {
		t2 = (nextOpen_0) => {
			if (!isControlled) setInteractionOpen(nextOpen_0);
			onOpenChange?.(nextOpen_0);
		};
		$[7] = isControlled;
		$[8] = onOpenChange;
		$[9] = setInteractionOpen;
		$[10] = t2;
	} else t2 = $[10];
	const handleOpenChange = t2;
	let t3;
	let t4;
	if ($[11] !== isControlled || $[12] !== open || $[13] !== setInteractionOpen) {
		t3 = () => {
			if (!isControlled) return;
			setInteractionOpen(Boolean(open));
		};
		t4 = [
			isControlled,
			open,
			setInteractionOpen
		];
		$[11] = isControlled;
		$[12] = open;
		$[13] = setInteractionOpen;
		$[14] = t3;
		$[15] = t4;
	} else {
		t3 = $[14];
		t4 = $[15];
	}
	useEffect(t3, t4);
	let t5;
	let t6;
	if ($[16] === Symbol.for("react.memo_cache_sentinel")) {
		t5 = () => () => {
			releaseInteractionLockRef.current?.();
			releaseInteractionLockRef.current = null;
		};
		t6 = [];
		$[16] = t5;
		$[17] = t6;
	} else {
		t5 = $[16];
		t6 = $[17];
	}
	useEffect(t5, t6);
	let t7;
	if ($[18] !== open) {
		t7 = open !== void 0 ? { open } : null;
		$[18] = open;
		$[19] = t7;
	} else t7 = $[19];
	let t8;
	if ($[20] !== handleOpenChange || $[21] !== rest || $[22] !== scope || $[23] !== t7) {
		t8 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Root2, {
			...scope,
			...rest,
			...t7,
			onOpenChange: handleOpenChange
		});
		$[20] = handleOpenChange;
		$[21] = rest;
		$[22] = scope;
		$[23] = t7;
		$[24] = t8;
	} else t8 = $[24];
	return t8;
};
ActionBarMorePrimitiveRoot.displayName = "ActionBarMorePrimitive.Root";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/dropdownMenuRenderPrimitives.js
var DropdownMenuRenderTrigger = withRenderProp(Trigger);
var DropdownMenuRenderContent = withRenderProp(Content2);
var DropdownMenuRenderItem = withRenderProp(Item2);
var DropdownMenuRenderSeparator = withRenderProp(Separator2);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBarMore/ActionBarMoreTrigger.js
var ActionBarMorePrimitiveTrigger = (0, react_shim_exports.forwardRef)((t0, ref) => {
	const $ = c(7);
	let __scopeActionBarMore;
	let rest;
	if ($[0] !== t0) {
		({__scopeActionBarMore, ...rest} = t0);
		$[0] = t0;
		$[1] = __scopeActionBarMore;
		$[2] = rest;
	} else {
		__scopeActionBarMore = $[1];
		rest = $[2];
	}
	const scope = useDropdownMenuScope$1(__scopeActionBarMore);
	let t1;
	if ($[3] !== ref || $[4] !== rest || $[5] !== scope) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DropdownMenuRenderTrigger, {
			...scope,
			...rest,
			ref
		});
		$[3] = ref;
		$[4] = rest;
		$[5] = scope;
		$[6] = t1;
	} else t1 = $[6];
	return t1;
});
ActionBarMorePrimitiveTrigger.displayName = "ActionBarMorePrimitive.Trigger";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBarMore/ActionBarMoreContent.js
var ActionBarMorePrimitiveContent = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(14);
	let __scopeActionBarMore;
	let portalProps;
	let props;
	let t1;
	if ($[0] !== t0) {
		({__scopeActionBarMore, portalProps, sideOffset: t1, ...props} = t0);
		$[0] = t0;
		$[1] = __scopeActionBarMore;
		$[2] = portalProps;
		$[3] = props;
		$[4] = t1;
	} else {
		__scopeActionBarMore = $[1];
		portalProps = $[2];
		props = $[3];
		t1 = $[4];
	}
	const sideOffset = t1 === void 0 ? 4 : t1;
	const scope = useDropdownMenuScope$1(__scopeActionBarMore);
	let t2;
	if ($[5] !== forwardedRef || $[6] !== props || $[7] !== scope || $[8] !== sideOffset) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DropdownMenuRenderContent, {
			...scope,
			...props,
			ref: forwardedRef,
			sideOffset
		});
		$[5] = forwardedRef;
		$[6] = props;
		$[7] = scope;
		$[8] = sideOffset;
		$[9] = t2;
	} else t2 = $[9];
	let t3;
	if ($[10] !== portalProps || $[11] !== scope || $[12] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Portal2, {
			...scope,
			...portalProps,
			children: t2
		});
		$[10] = portalProps;
		$[11] = scope;
		$[12] = t2;
		$[13] = t3;
	} else t3 = $[13];
	return t3;
});
ActionBarMorePrimitiveContent.displayName = "ActionBarMorePrimitive.Content";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBarMore/ActionBarMoreItem.js
var ActionBarMorePrimitiveItem = (0, react_shim_exports.forwardRef)((t0, ref) => {
	const $ = c(7);
	let __scopeActionBarMore;
	let rest;
	if ($[0] !== t0) {
		({__scopeActionBarMore, ...rest} = t0);
		$[0] = t0;
		$[1] = __scopeActionBarMore;
		$[2] = rest;
	} else {
		__scopeActionBarMore = $[1];
		rest = $[2];
	}
	const scope = useDropdownMenuScope$1(__scopeActionBarMore);
	let t1;
	if ($[3] !== ref || $[4] !== rest || $[5] !== scope) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DropdownMenuRenderItem, {
			...scope,
			...rest,
			ref
		});
		$[3] = ref;
		$[4] = rest;
		$[5] = scope;
		$[6] = t1;
	} else t1 = $[6];
	return t1;
});
ActionBarMorePrimitiveItem.displayName = "ActionBarMorePrimitive.Item";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBarMore/ActionBarMoreSeparator.js
var ActionBarMorePrimitiveSeparator = (0, react_shim_exports.forwardRef)((t0, ref) => {
	const $ = c(7);
	let __scopeActionBarMore;
	let rest;
	if ($[0] !== t0) {
		({__scopeActionBarMore, ...rest} = t0);
		$[0] = t0;
		$[1] = __scopeActionBarMore;
		$[2] = rest;
	} else {
		__scopeActionBarMore = $[1];
		rest = $[2];
	}
	const scope = useDropdownMenuScope$1(__scopeActionBarMore);
	let t1;
	if ($[3] !== ref || $[4] !== rest || $[5] !== scope) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DropdownMenuRenderSeparator, {
			...scope,
			...rest,
			ref
		});
		$[3] = ref;
		$[4] = rest;
		$[5] = scope;
		$[6] = t1;
	} else t1 = $[6];
	return t1;
});
ActionBarMorePrimitiveSeparator.displayName = "ActionBarMorePrimitive.Separator";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/actionBarMore.js
var actionBarMore_exports = /* @__PURE__ */ __exportAll({
	Content: () => ActionBarMorePrimitiveContent,
	Item: () => ActionBarMorePrimitiveItem,
	Root: () => ActionBarMorePrimitiveRoot,
	Separator: () => ActionBarMorePrimitiveSeparator,
	Trigger: () => ActionBarMorePrimitiveTrigger
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/assistantModal/scope.js
var usePopoverScope = createPopoverScope();
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/assistantModal/AssistantModalRoot.js
var useAssistantModalOpenState = (t0) => {
	const $ = c(5);
	const { defaultOpen: t1, unstable_openOnRunStart: t2 } = t0;
	const defaultOpen = t1 === void 0 ? false : t1;
	const unstable_openOnRunStart = t2 === void 0 ? true : t2;
	const state = useState(defaultOpen);
	const [, setOpen] = state;
	const aui = useAui();
	let t3;
	let t4;
	if ($[0] !== aui || $[1] !== setOpen || $[2] !== unstable_openOnRunStart) {
		t3 = () => {
			if (!unstable_openOnRunStart) return;
			return aui.on("thread.runStart", () => {
				setOpen(true);
			});
		};
		t4 = [
			unstable_openOnRunStart,
			aui,
			setOpen
		];
		$[0] = aui;
		$[1] = setOpen;
		$[2] = unstable_openOnRunStart;
		$[3] = t3;
		$[4] = t4;
	} else {
		t3 = $[3];
		t4 = $[4];
	}
	useEffect(t3, t4);
	return state;
};
var AssistantModalPrimitiveRoot = (t0) => {
	const $ = c(18);
	let __scopeAssistantModal;
	let defaultOpen;
	let onOpenChange;
	let open;
	let rest;
	let unstable_openOnRunStart;
	if ($[0] !== t0) {
		({__scopeAssistantModal, defaultOpen, unstable_openOnRunStart, open, onOpenChange, ...rest} = t0);
		$[0] = t0;
		$[1] = __scopeAssistantModal;
		$[2] = defaultOpen;
		$[3] = onOpenChange;
		$[4] = open;
		$[5] = rest;
		$[6] = unstable_openOnRunStart;
	} else {
		__scopeAssistantModal = $[1];
		defaultOpen = $[2];
		onOpenChange = $[3];
		open = $[4];
		rest = $[5];
		unstable_openOnRunStart = $[6];
	}
	const scope = usePopoverScope(__scopeAssistantModal);
	let t1;
	if ($[7] !== defaultOpen || $[8] !== unstable_openOnRunStart) {
		t1 = {
			defaultOpen,
			unstable_openOnRunStart
		};
		$[7] = defaultOpen;
		$[8] = unstable_openOnRunStart;
		$[9] = t1;
	} else t1 = $[9];
	const [modalOpen, setOpen] = useAssistantModalOpenState(t1);
	let t2;
	if ($[10] !== onOpenChange || $[11] !== setOpen) {
		t2 = (open_0) => {
			onOpenChange?.(open_0);
			setOpen(open_0);
		};
		$[10] = onOpenChange;
		$[11] = setOpen;
		$[12] = t2;
	} else t2 = $[12];
	const openChangeHandler = t2;
	const t3 = open === void 0 ? modalOpen : open;
	let t4;
	if ($[13] !== openChangeHandler || $[14] !== rest || $[15] !== scope || $[16] !== t3) {
		t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Root2$1, {
			...scope,
			open: t3,
			onOpenChange: openChangeHandler,
			...rest
		});
		$[13] = openChangeHandler;
		$[14] = rest;
		$[15] = scope;
		$[16] = t3;
		$[17] = t4;
	} else t4 = $[17];
	return t4;
};
AssistantModalPrimitiveRoot.displayName = "AssistantModalPrimitive.Root";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/assistantModal/AssistantModalTrigger.js
var AssistantModalPrimitiveTrigger = (0, react_shim_exports.forwardRef)((t0, ref) => {
	const $ = c(7);
	let __scopeAssistantModal;
	let rest;
	if ($[0] !== t0) {
		({__scopeAssistantModal, ...rest} = t0);
		$[0] = t0;
		$[1] = __scopeAssistantModal;
		$[2] = rest;
	} else {
		__scopeAssistantModal = $[1];
		rest = $[2];
	}
	const scope = usePopoverScope(__scopeAssistantModal);
	let t1;
	if ($[3] !== ref || $[4] !== rest || $[5] !== scope) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Trigger$1, {
			...scope,
			...rest,
			ref
		});
		$[3] = ref;
		$[4] = rest;
		$[5] = scope;
		$[6] = t1;
	} else t1 = $[6];
	return t1;
});
AssistantModalPrimitiveTrigger.displayName = "AssistantModalPrimitive.Trigger";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/assistantModal/AssistantModalContent.js
var AssistantModalPrimitiveContent = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(22);
	let __scopeAssistantModal;
	let align;
	let onInteractOutside;
	let portalProps;
	let props;
	let side;
	let t1;
	if ($[0] !== t0) {
		({__scopeAssistantModal, side, align, onInteractOutside, dissmissOnInteractOutside: t1, portalProps, ...props} = t0);
		$[0] = t0;
		$[1] = __scopeAssistantModal;
		$[2] = align;
		$[3] = onInteractOutside;
		$[4] = portalProps;
		$[5] = props;
		$[6] = side;
		$[7] = t1;
	} else {
		__scopeAssistantModal = $[1];
		align = $[2];
		onInteractOutside = $[3];
		portalProps = $[4];
		props = $[5];
		side = $[6];
		t1 = $[7];
	}
	const dissmissOnInteractOutside = t1 === void 0 ? false : t1;
	const scope = usePopoverScope(__scopeAssistantModal);
	const t2 = side ?? "top";
	const t3 = align ?? "end";
	const t4 = dissmissOnInteractOutside ? void 0 : _temp$36;
	let t5;
	if ($[8] !== onInteractOutside || $[9] !== t4) {
		t5 = composeEventHandlers(onInteractOutside, t4);
		$[8] = onInteractOutside;
		$[9] = t4;
		$[10] = t5;
	} else t5 = $[10];
	let t6;
	if ($[11] !== forwardedRef || $[12] !== props || $[13] !== scope || $[14] !== t2 || $[15] !== t3 || $[16] !== t5) {
		t6 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Content2$1, {
			...scope,
			...props,
			ref: forwardedRef,
			side: t2,
			align: t3,
			onInteractOutside: t5
		});
		$[11] = forwardedRef;
		$[12] = props;
		$[13] = scope;
		$[14] = t2;
		$[15] = t3;
		$[16] = t5;
		$[17] = t6;
	} else t6 = $[17];
	let t7;
	if ($[18] !== portalProps || $[19] !== scope || $[20] !== t6) {
		t7 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Portal, {
			...scope,
			...portalProps,
			children: t6
		});
		$[18] = portalProps;
		$[19] = scope;
		$[20] = t6;
		$[21] = t7;
	} else t7 = $[21];
	return t7;
});
AssistantModalPrimitiveContent.displayName = "AssistantModalPrimitive.Content";
function _temp$36(e) {
	return e.preventDefault();
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/assistantModal/AssistantModalAnchor.js
var AssistantModalPrimitiveAnchor = (0, react_shim_exports.forwardRef)((t0, ref) => {
	const $ = c(7);
	let __scopeAssistantModal;
	let rest;
	if ($[0] !== t0) {
		({__scopeAssistantModal, ...rest} = t0);
		$[0] = t0;
		$[1] = __scopeAssistantModal;
		$[2] = rest;
	} else {
		__scopeAssistantModal = $[1];
		rest = $[2];
	}
	const scope = usePopoverScope(__scopeAssistantModal);
	let t1;
	if ($[3] !== ref || $[4] !== rest || $[5] !== scope) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Anchor2, {
			...scope,
			...rest,
			ref
		});
		$[3] = ref;
		$[4] = rest;
		$[5] = scope;
		$[6] = t1;
	} else t1 = $[6];
	return t1;
});
AssistantModalPrimitiveAnchor.displayName = "AssistantModalPrimitive.Anchor";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/assistantModal.js
var assistantModal_exports = /* @__PURE__ */ __exportAll({
	Anchor: () => AssistantModalPrimitiveAnchor,
	Content: () => AssistantModalPrimitiveContent,
	Root: () => AssistantModalPrimitiveRoot,
	Trigger: () => AssistantModalPrimitiveTrigger
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/attachment/AttachmentRoot.js
/**
* The root container component for an attachment.
*
* This component provides the foundational wrapper for attachment-related components
* and content. It serves as the context provider for attachment state and actions.
*
* @example
* ```tsx
* <AttachmentPrimitive.Root>
*   <AttachmentPrimitive.Name />
*   <AttachmentPrimitive.Remove />
* </AttachmentPrimitive.Root>
* ```
*/
var AttachmentPrimitiveRoot = (0, react_shim_exports.forwardRef)((props, ref) => {
	const $ = c(3);
	let t0;
	if ($[0] !== props || $[1] !== ref) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			...props,
			ref
		});
		$[0] = props;
		$[1] = ref;
		$[2] = t0;
	} else t0 = $[2];
	return t0;
});
AttachmentPrimitiveRoot.displayName = "AttachmentPrimitive.Root";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/attachment/AttachmentThumb.js
var AttachmentPrimitiveThumb = (0, react_shim_exports.forwardRef)((props, ref) => {
	const $ = c(4);
	const ext = useAuiState(_temp$35);
	let t0;
	if ($[0] !== ext || $[1] !== props || $[2] !== ref) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Primitive.div, {
			...props,
			ref,
			children: [".", ext]
		});
		$[0] = ext;
		$[1] = props;
		$[2] = ref;
		$[3] = t0;
	} else t0 = $[3];
	return t0;
});
AttachmentPrimitiveThumb.displayName = "AttachmentPrimitive.unstable_Thumb";
function _temp$35(s) {
	const parts = s.attachment.name.split(".");
	return parts.length > 1 ? parts.pop() : "";
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/attachment/AttachmentName.js
var AttachmentPrimitiveName = () => {
	const $ = c(2);
	const name = useAuiState(_temp$34);
	let t0;
	if ($[0] !== name) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: name });
		$[0] = name;
		$[1] = t0;
	} else t0 = $[1];
	return t0;
};
AttachmentPrimitiveName.displayName = "AttachmentPrimitive.Name";
function _temp$34(s) {
	return s.attachment.name;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/attachment/AttachmentRemove.js
var useAttachmentRemove = () => {
	const $ = c(2);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.attachment().remove();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	return t0;
};
var AttachmentPrimitiveRemove = createActionButton("AttachmentPrimitive.Remove", useAttachmentRemove);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/attachment.js
var attachment_exports = /* @__PURE__ */ __exportAll({
	Name: () => AttachmentPrimitiveName,
	Remove: () => AttachmentPrimitiveRemove,
	Root: () => AttachmentPrimitiveRoot,
	unstable_Thumb: () => AttachmentPrimitiveThumb
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/branchPicker/BranchPickerNext.js
var useBranchPickerNext$1 = () => {
	const { disabled, next } = useBranchPickerNext();
	if (disabled) return null;
	return next;
};
/**
* A button component that navigates to the next branch in the message tree.
*
* This component automatically handles switching to the next available branch
* and is disabled when there are no more branches to navigate to.
*
* @example
* ```tsx
* <BranchPickerPrimitive.Next>
*   Next →
* </BranchPickerPrimitive.Next>
* ```
*/
var BranchPickerPrimitiveNext = createActionButton("BranchPickerPrimitive.Next", useBranchPickerNext$1);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/branchPicker/BranchPickerPrevious.js
var useBranchPickerPrevious$1 = () => {
	const { disabled, previous } = useBranchPickerPrevious();
	if (disabled) return null;
	return previous;
};
/**
* A button component that navigates to the previous branch in the message tree.
*
* This component automatically handles switching to the previous available branch
* and is disabled when there are no previous branches to navigate to.
*
* @example
* ```tsx
* <BranchPickerPrimitive.Previous>
*   ← Previous
* </BranchPickerPrimitive.Previous>
* ```
*/
var BranchPickerPrimitivePrevious = createActionButton("BranchPickerPrimitive.Previous", useBranchPickerPrevious$1);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/branchPicker/BranchPickerCount.js
var useBranchPickerCount = () => {
	return useAuiState(_temp$33);
};
/**
* A component that displays the total number of branches for the current message.
*
* This component renders the branch count as plain text, useful for showing
* users how many alternative responses are available.
*
* @example
* ```tsx
* <div>
*   Branch <BranchPickerPrimitive.Count /> of {totalBranches}
* </div>
* ```
*/
var BranchPickerPrimitiveCount = () => {
	const $ = c(2);
	const branchCount = useBranchPickerCount();
	let t0;
	if ($[0] !== branchCount) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: branchCount });
		$[0] = branchCount;
		$[1] = t0;
	} else t0 = $[1];
	return t0;
};
BranchPickerPrimitiveCount.displayName = "BranchPickerPrimitive.Count";
function _temp$33(s) {
	return s.message.branchCount;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/branchPicker/BranchPickerNumber.js
var useBranchPickerNumber = () => {
	return useAuiState(_temp$32);
};
var BranchPickerPrimitiveNumber = () => {
	const $ = c(2);
	const branchNumber = useBranchPickerNumber();
	let t0;
	if ($[0] !== branchNumber) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: branchNumber });
		$[0] = branchNumber;
		$[1] = t0;
	} else t0 = $[1];
	return t0;
};
BranchPickerPrimitiveNumber.displayName = "BranchPickerPrimitive.Number";
function _temp$32(s) {
	return s.message.branchNumber;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/message/MessageIf.js
var useMessageIf = (props) => {
	const $ = c(12);
	let t0;
	if ($[0] !== props.assistant || $[1] !== props.copied || $[2] !== props.hasAttachments || $[3] !== props.hasBranches || $[4] !== props.hasContent || $[5] !== props.last || $[6] !== props.lastOrHover || $[7] !== props.speaking || $[8] !== props.submittedFeedback || $[9] !== props.system || $[10] !== props.user) {
		t0 = (s) => {
			const { role, attachments, parts, branchCount, isLast, speech, isCopied, isHovering } = s.message;
			if (props.hasBranches === true && branchCount < 2) return false;
			if (props.user && role !== "user") return false;
			if (props.assistant && role !== "assistant") return false;
			if (props.system && role !== "system") return false;
			if (props.lastOrHover === true && !isHovering && !isLast) return false;
			if (props.last !== void 0 && props.last !== isLast) return false;
			if (props.copied === true && !isCopied) return false;
			if (props.copied === false && isCopied) return false;
			if (props.speaking === true && speech == null) return false;
			if (props.speaking === false && speech != null) return false;
			if (props.hasAttachments === true && (role !== "user" || !attachments?.length)) return false;
			if (props.hasAttachments === false && role === "user" && attachments?.length) return false;
			if (props.hasContent === true && parts.length === 0) return false;
			if (props.hasContent === false && parts.length > 0) return false;
			if (props.submittedFeedback !== void 0 && (s.message.metadata.submittedFeedback?.type ?? null) !== props.submittedFeedback) return false;
			return true;
		};
		$[0] = props.assistant;
		$[1] = props.copied;
		$[2] = props.hasAttachments;
		$[3] = props.hasBranches;
		$[4] = props.hasContent;
		$[5] = props.last;
		$[6] = props.lastOrHover;
		$[7] = props.speaking;
		$[8] = props.submittedFeedback;
		$[9] = props.system;
		$[10] = props.user;
		$[11] = t0;
	} else t0 = $[11];
	return useAuiState(t0);
};
/**
* @deprecated Use `<AuiIf condition={(s) => s.message...} />` instead.
*/
var MessagePrimitiveIf = (t0) => {
	const $ = c(3);
	let children;
	let query;
	if ($[0] !== t0) {
		({children, ...query} = t0);
		$[0] = t0;
		$[1] = children;
		$[2] = query;
	} else {
		children = $[1];
		query = $[2];
	}
	return useMessageIf(query) ? children : null;
};
MessagePrimitiveIf.displayName = "MessagePrimitive.If";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/branchPicker/BranchPickerRoot.js
/**
* The root container for branch picker components.
*
* This component provides a container for branch navigation controls,
* with optional conditional rendering based on the number of available branches.
* It integrates with the message branching system to allow users to navigate
* between different response variations.
*
* @example
* ```tsx
* <BranchPickerPrimitive.Root hideWhenSingleBranch={true}>
*   <BranchPickerPrimitive.Previous />
*   <BranchPickerPrimitive.Count />
*   <BranchPickerPrimitive.Next />
* </BranchPickerPrimitive.Root>
* ```
*/
var BranchPickerPrimitiveRoot = (0, react_shim_exports.forwardRef)((t0, ref) => {
	const $ = c(9);
	let hideWhenSingleBranch;
	let rest;
	if ($[0] !== t0) {
		({hideWhenSingleBranch, ...rest} = t0);
		$[0] = t0;
		$[1] = hideWhenSingleBranch;
		$[2] = rest;
	} else {
		hideWhenSingleBranch = $[1];
		rest = $[2];
	}
	const t1 = hideWhenSingleBranch ? true : void 0;
	let t2;
	if ($[3] !== ref || $[4] !== rest) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			...rest,
			ref
		});
		$[3] = ref;
		$[4] = rest;
		$[5] = t2;
	} else t2 = $[5];
	let t3;
	if ($[6] !== t1 || $[7] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitiveIf, {
			hasBranches: t1,
			children: t2
		});
		$[6] = t1;
		$[7] = t2;
		$[8] = t3;
	} else t3 = $[8];
	return t3;
});
BranchPickerPrimitiveRoot.displayName = "BranchPickerPrimitive.Root";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/branchPicker.js
var branchPicker_exports = /* @__PURE__ */ __exportAll({
	Count: () => BranchPickerPrimitiveCount,
	Next: () => BranchPickerPrimitiveNext,
	Number: () => BranchPickerPrimitiveNumber,
	Previous: () => BranchPickerPrimitivePrevious,
	Root: () => BranchPickerPrimitiveRoot
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/chainOfThought/ChainOfThoughtRoot.js
/**
* The root container for chain of thought components.
*
* This component provides a wrapper for chain of thought content,
* including reasoning and tool-call parts that can be collapsed in an accordion.
*
* @example
* ```tsx
* <ChainOfThoughtPrimitive.Root>
*   <ChainOfThoughtPrimitive.AccordionTrigger>
*     Toggle reasoning
*   </ChainOfThoughtPrimitive.AccordionTrigger>
*   <ChainOfThoughtPrimitive.Parts />
* </ChainOfThoughtPrimitive.Root>
* ```
*/
var ChainOfThoughtPrimitiveRoot = (0, react_shim_exports.forwardRef)((props, ref) => {
	const $ = c(3);
	let t0;
	if ($[0] !== props || $[1] !== ref) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			...props,
			ref
		});
		$[0] = props;
		$[1] = ref;
		$[2] = t0;
	} else t0 = $[2];
	return t0;
});
ChainOfThoughtPrimitiveRoot.displayName = "ChainOfThoughtPrimitive.Root";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/chainOfThought/ChainOfThoughtAccordionTrigger.js
var useChainOfThoughtAccordionTrigger = () => {
	const $ = c(3);
	const aui = useAui();
	const collapsed = useAuiState(_temp$31);
	let t0;
	if ($[0] !== aui || $[1] !== collapsed) {
		t0 = () => {
			aui.chainOfThought().setCollapsed(!collapsed);
		};
		$[0] = aui;
		$[1] = collapsed;
		$[2] = t0;
	} else t0 = $[2];
	return t0;
};
/**
* A button component that toggles the collapsed state of the chain of thought accordion.
*
* This component automatically handles the toggle functionality, expanding or collapsing
* the chain of thought parts when clicked.
*
* @example
* ```tsx
* <ChainOfThoughtPrimitive.AccordionTrigger>
*   Toggle Reasoning
* </ChainOfThoughtPrimitive.AccordionTrigger>
* ```
*/
var ChainOfThoughtPrimitiveAccordionTrigger = createActionButton("ChainOfThoughtPrimitive.AccordionTrigger", useChainOfThoughtAccordionTrigger);
function _temp$31(s) {
	return s.chainOfThought.collapsed;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/chainOfThought.js
var chainOfThought_exports = /* @__PURE__ */ __exportAll({
	AccordionTrigger: () => ChainOfThoughtPrimitiveAccordionTrigger,
	Parts: () => ChainOfThoughtPrimitiveParts,
	Root: () => ChainOfThoughtPrimitiveRoot
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/ComposerInputPluginContext.js
var ComposerInputPluginRegistryContext = createContext(null);
var useComposerInputPluginRegistryOptional = () => {
	return useContext(ComposerInputPluginRegistryContext);
};
var ComposerInputPluginProvider = (t0) => {
	const $ = c(8);
	const { children } = t0;
	let t1;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = /* @__PURE__ */ new Map();
		$[0] = t1;
	} else t1 = $[0];
	const pluginsRef = useRef(t1);
	let t2;
	if ($[1] === Symbol.for("react.memo_cache_sentinel")) {
		t2 = [];
		$[1] = t2;
	} else t2 = $[1];
	const snapshotRef = useRef(t2);
	let t3;
	if ($[2] === Symbol.for("react.memo_cache_sentinel")) {
		t3 = () => {
			const entries = Array.from(pluginsRef.current.entries());
			entries.sort(_temp$30);
			snapshotRef.current = entries.map(_temp2$9);
		};
		$[2] = t3;
	} else t3 = $[2];
	const refreshSnapshot = t3;
	let t4;
	if ($[3] === Symbol.for("react.memo_cache_sentinel")) {
		t4 = (plugin_0, opts) => {
			const priority = opts?.priority ?? 0;
			pluginsRef.current.set(plugin_0, priority);
			refreshSnapshot();
			return () => {
				pluginsRef.current.delete(plugin_0);
				refreshSnapshot();
			};
		};
		$[3] = t4;
	} else t4 = $[3];
	const register = t4;
	let t5;
	if ($[4] === Symbol.for("react.memo_cache_sentinel")) {
		t5 = () => snapshotRef.current;
		$[4] = t5;
	} else t5 = $[4];
	const getPlugins = t5;
	let t6;
	if ($[5] === Symbol.for("react.memo_cache_sentinel")) {
		t6 = {
			register,
			getPlugins
		};
		$[5] = t6;
	} else t6 = $[5];
	const registry = t6;
	let t7;
	if ($[6] !== children) {
		t7 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ComposerInputPluginRegistryContext.Provider, {
			value: registry,
			children
		});
		$[6] = children;
		$[7] = t7;
	} else t7 = $[7];
	return t7;
};
function _temp$30(a, b) {
	return b[1] - a[1];
}
function _temp2$9(t0) {
	const [plugin] = t0;
	return plugin;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/TriggerPopoverRootContext.js
var TriggerPopoverRootContext = createContext(null);
var TriggerPopoverAriaPublishContext = createContext(null);
var useTriggerPopoverRootContext = () => {
	const ctx = useContext(TriggerPopoverRootContext);
	if (!ctx) throw new Error("useTriggerPopoverRootContext must be used within ComposerPrimitive.TriggerPopoverRoot");
	return ctx;
};
var useTriggerPopoverRootContextOptional = () => {
	return useContext(TriggerPopoverRootContext);
};
/**
* Internal hook used by `TriggerPopover` children to publish their open and
* highlight state. Not exported from the trigger module.
*/
var useTriggerPopoverAriaPublish = () => {
	const ctx = useContext(TriggerPopoverAriaPublishContext);
	if (!ctx) throw new Error("useTriggerPopoverAriaPublish must be used within ComposerPrimitive.TriggerPopoverRoot");
	return ctx;
};
/**
* Live map of registered triggers, re-rendering on change. Prefer
* `subscribeLifecycle` for incremental add/remove handling.
*/
var useTriggerPopoverTriggers = () => {
	const ctx = useTriggerPopoverRootContext();
	return useSyncExternalStore(ctx.subscribe, ctx.getTriggers, ctx.getTriggers);
};
var EMPTY_TRIGGERS = /* @__PURE__ */ new Map();
var noopSubscribe = () => () => {};
var getEmptyTriggers = () => EMPTY_TRIGGERS;
/** Like `useTriggerPopoverTriggers` but returns an empty map outside a root. */
var useTriggerPopoverTriggersOptional = () => {
	const ctx = useTriggerPopoverRootContextOptional();
	return useSyncExternalStore(ctx ? ctx.subscribe : noopSubscribe, ctx ? ctx.getTriggers : getEmptyTriggers, ctx ? ctx.getTriggers : getEmptyTriggers);
};
var getNullAria = () => null;
/**
* Returns the ARIA descriptor of the currently open trigger popover, or
* `null` if none is open or the consumer is rendered outside a
* `TriggerPopoverRoot`.
*/
var useTriggerPopoverActiveAriaOptional = () => {
	const ctx = useTriggerPopoverRootContextOptional();
	return useSyncExternalStore(ctx ? ctx.subscribeAria : noopSubscribe, ctx ? ctx.getActiveAria : getNullAria, ctx ? ctx.getActiveAria : getNullAria);
};
/**
* Local helper for the simple "notify-all listeners" subscribable pattern.
* Used twice in this file (trigger registry, active ARIA); kept inline to
* avoid pulling a single-use abstraction into the wider tree.
*/
function useSimpleSubscribable() {
	const $ = c(4);
	let t0;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t0 = /* @__PURE__ */ new Set();
		$[0] = t0;
	} else t0 = $[0];
	const listenersRef = useRef(t0);
	let t1;
	if ($[1] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = () => {
			for (const listener of listenersRef.current) listener();
		};
		$[1] = t1;
	} else t1 = $[1];
	const notify = t1;
	let t2;
	if ($[2] === Symbol.for("react.memo_cache_sentinel")) {
		t2 = (listener_0) => {
			listenersRef.current.add(listener_0);
			return () => {
				listenersRef.current.delete(listener_0);
			};
		};
		$[2] = t2;
	} else t2 = $[2];
	const subscribe = t2;
	let t3;
	if ($[3] === Symbol.for("react.memo_cache_sentinel")) {
		t3 = {
			notify,
			subscribe
		};
		$[3] = t3;
	} else t3 = $[3];
	return t3;
}
var TriggerPopoverRootInner = (t0) => {
	const $ = c(21);
	const { children } = t0;
	let t1;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = /* @__PURE__ */ new Map();
		$[0] = t1;
	} else t1 = $[0];
	const triggersRef = useRef(t1);
	let t2;
	if ($[1] === Symbol.for("react.memo_cache_sentinel")) {
		t2 = /* @__PURE__ */ new Set();
		$[1] = t2;
	} else t2 = $[1];
	const lifecycleListenersRef = useRef(t2);
	const { notify, subscribe } = useSimpleSubscribable();
	let t3;
	if ($[2] !== notify) {
		t3 = (trigger) => {
			const { char } = trigger;
			if (triggersRef.current.has(char)) {
				console.warn(`[assistant-ui] Duplicate TriggerPopover for char "${char}". Ignoring the second registration.`);
				return _temp$29;
			}
			for (const existing of triggersRef.current.values()) if (char.startsWith(existing.char) || existing.char.startsWith(char)) console.warn(`[assistant-ui] Trigger prefix collision between "${existing.char}" and "${char}". One char is a prefix of the other; only one will match reliably.`);
			const next = new Map(triggersRef.current);
			next.set(char, trigger);
			triggersRef.current = next;
			notify();
			for (const l of lifecycleListenersRef.current) l.added(trigger);
			return () => {
				const after = new Map(triggersRef.current);
				after.delete(char);
				triggersRef.current = after;
				notify();
				for (const l_0 of lifecycleListenersRef.current) l_0.removed(char);
			};
		};
		$[2] = notify;
		$[3] = t3;
	} else t3 = $[3];
	const register = t3;
	let t4;
	if ($[4] === Symbol.for("react.memo_cache_sentinel")) {
		t4 = () => triggersRef.current;
		$[4] = t4;
	} else t4 = $[4];
	const getTriggers = t4;
	let t5;
	if ($[5] === Symbol.for("react.memo_cache_sentinel")) {
		t5 = (listener) => {
			lifecycleListenersRef.current.add(listener);
			return () => {
				lifecycleListenersRef.current.delete(listener);
			};
		};
		$[5] = t5;
	} else t5 = $[5];
	const subscribeLifecycle = t5;
	const activeAriaRef = useRef(null);
	const activeAriaCharRef = useRef(null);
	const { notify: notifyAria, subscribe: subscribeAria } = useSimpleSubscribable();
	let t6;
	if ($[6] !== notifyAria) {
		t6 = (char_0, aria) => {
			if (aria === null) {
				if (activeAriaCharRef.current !== char_0) return;
				activeAriaRef.current = null;
				activeAriaCharRef.current = null;
				notifyAria();
				return;
			}
			const prev = activeAriaRef.current;
			if (activeAriaCharRef.current === char_0 && prev !== null && prev.popoverId === aria.popoverId && prev.highlightedItemId === aria.highlightedItemId) return;
			activeAriaRef.current = aria;
			activeAriaCharRef.current = char_0;
			notifyAria();
		};
		$[6] = notifyAria;
		$[7] = t6;
	} else t6 = $[7];
	const setActiveAria = t6;
	let t7;
	if ($[8] === Symbol.for("react.memo_cache_sentinel")) {
		t7 = () => activeAriaRef.current;
		$[8] = t7;
	} else t7 = $[8];
	const getActiveAria = t7;
	let t8;
	if ($[9] !== register || $[10] !== subscribe || $[11] !== subscribeAria) {
		t8 = {
			register,
			getTriggers,
			subscribe,
			subscribeLifecycle,
			getActiveAria,
			subscribeAria
		};
		$[9] = register;
		$[10] = subscribe;
		$[11] = subscribeAria;
		$[12] = t8;
	} else t8 = $[12];
	const value = t8;
	let t9;
	if ($[13] !== setActiveAria) {
		t9 = { setActiveAria };
		$[13] = setActiveAria;
		$[14] = t9;
	} else t9 = $[14];
	const ariaPublishValue = t9;
	let t10;
	if ($[15] !== ariaPublishValue || $[16] !== children) {
		t10 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TriggerPopoverAriaPublishContext.Provider, {
			value: ariaPublishValue,
			children
		});
		$[15] = ariaPublishValue;
		$[16] = children;
		$[17] = t10;
	} else t10 = $[17];
	let t11;
	if ($[18] !== t10 || $[19] !== value) {
		t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TriggerPopoverRootContext.Provider, {
			value,
			children: t10
		});
		$[18] = t10;
		$[19] = value;
		$[20] = t11;
	} else t11 = $[20];
	return t11;
};
/**
* Provider that groups one or more `TriggerPopover` declarations. Each trigger
* is identified by its `char` (unique within the root). Behavior is contributed
* by a child `TriggerPopover.Directive` or `TriggerPopover.Action`.
*
* @example
* ```tsx
* <ComposerPrimitive.Unstable_TriggerPopoverRoot>
*   <ComposerPrimitive.Unstable_TriggerPopover char="@" adapter={mentionAdapter}>
*     <ComposerPrimitive.Unstable_TriggerPopover.Directive formatter={formatter} />
*     ...
*   </ComposerPrimitive.Unstable_TriggerPopover>
*
*   <ComposerPrimitive.Unstable_TriggerPopover char="/" adapter={slashAdapter}>
*     <ComposerPrimitive.Unstable_TriggerPopover.Action onExecute={handler} />
*     ...
*   </ComposerPrimitive.Unstable_TriggerPopover>
*
*   <ComposerPrimitive.Root>
*     <ComposerPrimitive.Input />
*   </ComposerPrimitive.Root>
* </ComposerPrimitive.Unstable_TriggerPopoverRoot>
* ```
*/
var ComposerPrimitiveTriggerPopoverRoot = (t0) => {
	const $ = c(4);
	const { children } = t0;
	if (useComposerInputPluginRegistryOptional()) {
		let t1;
		if ($[0] !== children) {
			t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TriggerPopoverRootInner, { children });
			$[0] = children;
			$[1] = t1;
		} else t1 = $[1];
		return t1;
	}
	let t1;
	if ($[2] !== children) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ComposerInputPluginProvider, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TriggerPopoverRootInner, { children }) });
		$[2] = children;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
};
ComposerPrimitiveTriggerPopoverRoot.displayName = "ComposerPrimitive.TriggerPopoverRoot";
function _temp$29() {}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/detectTrigger.js
var WHITESPACE_RE = /\s/u;
/**
* Detect a trigger character in text relative to the cursor position.
*
* @internal Exported for testing and for trigger resources.
*/
function detectTrigger(text, triggerChar, cursorPosition) {
	const textUpToCursor = text.slice(0, cursorPosition);
	for (let i = textUpToCursor.length - 1; i >= 0; i--) {
		const char = textUpToCursor[i];
		if (WHITESPACE_RE.test(char)) return null;
		if (textUpToCursor.startsWith(triggerChar, i)) {
			if (i > 0 && !WHITESPACE_RE.test(textUpToCursor[i - 1])) continue;
			return {
				query: textUpToCursor.slice(i + triggerChar.length),
				offset: i
			};
		}
	}
	return null;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/triggerDetectionResource.js
/** Tracks cursor position and derives the active trigger + query from composer text. */
var useTriggerDetectionResource = (t0) => {
	const $ = c(7);
	const { text, triggerChar } = t0;
	const [cursorPosition, setCursorPosition] = useState(text.length);
	const pos = Math.min(cursorPosition, text.length);
	let t1;
	if ($[0] !== pos || $[1] !== text || $[2] !== triggerChar) {
		t1 = detectTrigger(text, triggerChar, pos);
		$[0] = pos;
		$[1] = text;
		$[2] = triggerChar;
		$[3] = t1;
	} else t1 = $[3];
	const trigger = t1;
	const query = trigger?.query ?? "";
	let t2;
	if ($[4] !== query || $[5] !== trigger) {
		t2 = {
			trigger,
			query,
			setCursorPosition
		};
		$[4] = query;
		$[5] = trigger;
		$[6] = t2;
	} else t2 = $[6];
	return t2;
};
var TriggerDetectionResource = resource(useTriggerDetectionResource);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/triggerKeyboardResource.js
/** Relies on `Unstable_TriggerCategory` never carrying a `type` field. */
function isTriggerItem(x) {
	return "type" in x;
}
/**
* Owns keyboard-driven highlight state for the popover. Delegates selection,
* category drill-in, back, and close to the callbacks supplied by the parent.
*/
var useTriggerKeyboardResource = (t0) => {
	const $ = c(25);
	const { navigableList, isSearchMode, activeCategoryId, query, popoverId, open, selectItem, selectCategory, goBack, close } = t0;
	const [highlightedIndex, setHighlightedIndex] = useState(0);
	let t1;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = () => {
			setHighlightedIndex(0);
		};
		$[0] = t1;
	} else t1 = $[0];
	let t2;
	if ($[1] !== navigableList) {
		t2 = [navigableList];
		$[1] = navigableList;
		$[2] = t2;
	} else t2 = $[2];
	useEffect(t1, t2);
	let t3;
	if ($[3] === Symbol.for("react.memo_cache_sentinel")) {
		t3 = () => {
			setHighlightedIndex(0);
		};
		$[3] = t3;
	} else t3 = $[3];
	let t4;
	if ($[4] !== activeCategoryId || $[5] !== isSearchMode) {
		t4 = [isSearchMode, activeCategoryId];
		$[4] = activeCategoryId;
		$[5] = isSearchMode;
		$[6] = t4;
	} else t4 = $[6];
	useEffect(t3, t4);
	let t5;
	if ($[7] !== highlightedIndex || $[8] !== navigableList.length) {
		t5 = (index) => {
			if (index < 0 || index >= navigableList.length) return;
			if (index === highlightedIndex) return;
			setHighlightedIndex(index);
		};
		$[7] = highlightedIndex;
		$[8] = navigableList.length;
		$[9] = t5;
	} else t5 = $[9];
	const highlightIndex = useEffectEvent$1(t5);
	let t6;
	if ($[10] !== activeCategoryId || $[11] !== close || $[12] !== goBack || $[13] !== highlightedIndex || $[14] !== navigableList || $[15] !== open || $[16] !== query || $[17] !== selectCategory || $[18] !== selectItem) {
		t6 = (e) => {
			if (!open) return false;
			switch (e.key) {
				case "ArrowDown":
					e.preventDefault();
					setHighlightedIndex((prev_0) => {
						const len_0 = navigableList.length;
						if (len_0 === 0) return 0;
						return prev_0 < len_0 - 1 ? prev_0 + 1 : 0;
					});
					return true;
				case "ArrowUp":
					e.preventDefault();
					setHighlightedIndex((prev) => {
						const len = navigableList.length;
						if (len === 0) return 0;
						return prev > 0 ? prev - 1 : len - 1;
					});
					return true;
				case "Enter":
				case "Tab": {
					if (e.shiftKey) return false;
					e.preventDefault();
					const item = navigableList[highlightedIndex];
					if (!item) return true;
					if (isTriggerItem(item)) selectItem(item);
					else selectCategory(item.id);
					return true;
				}
				case "Escape":
					e.preventDefault();
					close();
					return true;
				case "Backspace":
					if (activeCategoryId && query === "") {
						e.preventDefault();
						goBack();
						return true;
					}
					return false;
				default: return false;
			}
		};
		$[10] = activeCategoryId;
		$[11] = close;
		$[12] = goBack;
		$[13] = highlightedIndex;
		$[14] = navigableList;
		$[15] = open;
		$[16] = query;
		$[17] = selectCategory;
		$[18] = selectItem;
		$[19] = t6;
	} else t6 = $[19];
	const handleKeyDown = useEffectEvent$1(t6);
	const highlightedEntry = navigableList[highlightedIndex];
	const highlightedItemId = open && highlightedEntry ? `${popoverId}-option-${highlightedEntry.id}` : void 0;
	let t7;
	if ($[20] !== handleKeyDown || $[21] !== highlightIndex || $[22] !== highlightedIndex || $[23] !== highlightedItemId) {
		t7 = {
			highlightedIndex,
			highlightedItemId,
			highlightIndex,
			handleKeyDown
		};
		$[20] = handleKeyDown;
		$[21] = highlightIndex;
		$[22] = highlightedIndex;
		$[23] = highlightedItemId;
		$[24] = t7;
	} else t7 = $[24];
	return t7;
};
var TriggerKeyboardResource = resource(useTriggerKeyboardResource);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/triggerNavigationResource.js
function matchesQuery$2(item, lower) {
	return item.id.toLowerCase().includes(lower) || item.label.toLowerCase().includes(lower) || (item.description?.toLowerCase().includes(lower) ?? false);
}
/**
* Computes categories, items, search results, and navigation state from the
* adapter + current query. Pure derivation — no side effects on the composer.
*/
var useTriggerNavigationResource = (t0) => {
	const $ = c(38);
	const { adapter, query, open } = t0;
	const [activeCategoryId, setActiveCategoryId] = useState(null);
	let t1;
	let t2;
	if ($[0] !== open) {
		t1 = () => {
			if (!open) setActiveCategoryId(null);
		};
		t2 = [open];
		$[0] = open;
		$[1] = t1;
		$[2] = t2;
	} else {
		t1 = $[1];
		t2 = $[2];
	}
	useEffect(t1, t2);
	let t3;
	bb0: {
		if (!open || !adapter) {
			let t4;
			if ($[3] === Symbol.for("react.memo_cache_sentinel")) {
				t4 = [];
				$[3] = t4;
			} else t4 = $[3];
			t3 = t4;
			break bb0;
		}
		let t4;
		if ($[4] !== adapter) {
			t4 = adapter.categories();
			$[4] = adapter;
			$[5] = t4;
		} else t4 = $[5];
		t3 = t4;
	}
	const categories = t3;
	const effectiveActiveCategoryId = open ? activeCategoryId : null;
	let t4;
	bb1: {
		if (!effectiveActiveCategoryId || !adapter) {
			let t5;
			if ($[6] === Symbol.for("react.memo_cache_sentinel")) {
				t5 = [];
				$[6] = t5;
			} else t5 = $[6];
			t4 = t5;
			break bb1;
		}
		let t5;
		if ($[7] !== adapter || $[8] !== effectiveActiveCategoryId) {
			t5 = adapter.categoryItems(effectiveActiveCategoryId);
			$[7] = adapter;
			$[8] = effectiveActiveCategoryId;
			$[9] = t5;
		} else t5 = $[9];
		t4 = t5;
	}
	const allItems = t4;
	let t5;
	bb2: {
		if (!open || !adapter || effectiveActiveCategoryId) {
			t5 = null;
			break bb2;
		}
		if (!query && categories.length > 0) {
			t5 = null;
			break bb2;
		}
		if (adapter.search) {
			let t6;
			if ($[10] !== adapter || $[11] !== query) {
				t6 = adapter.search(query);
				$[10] = adapter;
				$[11] = query;
				$[12] = t6;
			} else t6 = $[12];
			t5 = t6;
			break bb2;
		}
		let all;
		if ($[13] !== adapter || $[14] !== categories || $[15] !== query) {
			all = [];
			const lower = query.toLowerCase();
			for (const cat of categories) for (const item of adapter.categoryItems(cat.id)) if (matchesQuery$2(item, lower)) all.push(item);
			$[13] = adapter;
			$[14] = categories;
			$[15] = query;
			$[16] = all;
		} else all = $[16];
		t5 = all;
	}
	const searchResults = t5;
	const isSearchMode = searchResults !== null;
	let t6;
	bb3: {
		if (isSearchMode) {
			let t7;
			if ($[17] === Symbol.for("react.memo_cache_sentinel")) {
				t7 = [];
				$[17] = t7;
			} else t7 = $[17];
			t6 = t7;
			break bb3;
		}
		if (!query) {
			t6 = categories;
			break bb3;
		}
		let t7;
		if ($[18] !== categories || $[19] !== query) {
			const lower_0 = query.toLowerCase();
			t7 = categories.filter((cat_0) => cat_0.label.toLowerCase().includes(lower_0));
			$[18] = categories;
			$[19] = query;
			$[20] = t7;
		} else t7 = $[20];
		t6 = t7;
	}
	const filteredCategories = t6;
	let t7;
	bb4: {
		if (isSearchMode) {
			let t8;
			if ($[21] !== searchResults) {
				t8 = searchResults ?? [];
				$[21] = searchResults;
				$[22] = t8;
			} else t8 = $[22];
			t7 = t8;
			break bb4;
		}
		if (!query) {
			t7 = allItems;
			break bb4;
		}
		let t8;
		if ($[23] !== allItems || $[24] !== query) {
			const lower_1 = query.toLowerCase();
			t8 = allItems.filter((item_0) => matchesQuery$2(item_0, lower_1));
			$[23] = allItems;
			$[24] = query;
			$[25] = t8;
		} else t8 = $[25];
		t7 = t8;
	}
	const filteredItems = t7;
	let t8;
	bb5: {
		if (isSearchMode) {
			let t9;
			if ($[26] !== searchResults) {
				t9 = searchResults ?? [];
				$[26] = searchResults;
				$[27] = t9;
			} else t9 = $[27];
			t8 = t9;
			break bb5;
		}
		if (effectiveActiveCategoryId) {
			t8 = filteredItems;
			break bb5;
		}
		t8 = filteredCategories;
	}
	const navigableList = t8;
	let t9;
	if ($[28] === Symbol.for("react.memo_cache_sentinel")) {
		t9 = (categoryId) => {
			setActiveCategoryId(categoryId);
		};
		$[28] = t9;
	} else t9 = $[28];
	const selectCategory = useEffectEvent$1(t9);
	let t10;
	if ($[29] === Symbol.for("react.memo_cache_sentinel")) {
		t10 = () => {
			setActiveCategoryId(null);
		};
		$[29] = t10;
	} else t10 = $[29];
	const goBack = useEffectEvent$1(t10);
	let t11;
	if ($[30] !== effectiveActiveCategoryId || $[31] !== filteredCategories || $[32] !== filteredItems || $[33] !== goBack || $[34] !== isSearchMode || $[35] !== navigableList || $[36] !== selectCategory) {
		t11 = {
			categories: filteredCategories,
			items: filteredItems,
			isSearchMode,
			activeCategoryId: effectiveActiveCategoryId,
			navigableList,
			selectCategory,
			goBack
		};
		$[30] = effectiveActiveCategoryId;
		$[31] = filteredCategories;
		$[32] = filteredItems;
		$[33] = goBack;
		$[34] = isSearchMode;
		$[35] = navigableList;
		$[36] = selectCategory;
		$[37] = t11;
	} else t11 = $[37];
	return t11;
};
var TriggerNavigationResource = resource(useTriggerNavigationResource);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/triggerSelectionResource.js
/** Owns composer text mutation + behavior dispatch on item selection. */
var useTriggerSelectionResource = (t0) => {
	const $ = c(15);
	const { behavior, trigger, aui, triggerChar, setCursorPosition, onSelected } = t0;
	const selectItemOverrideRef = useRef(null);
	let t1;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = (fn) => {
			selectItemOverrideRef.current = fn;
			return () => {
				if (selectItemOverrideRef.current === fn) selectItemOverrideRef.current = null;
			};
		};
		$[0] = t1;
	} else t1 = $[0];
	const registerSelectItemOverride = useEffectEvent$1(t1);
	let t2;
	if ($[1] !== aui || $[2] !== behavior || $[3] !== onSelected || $[4] !== trigger || $[5] !== triggerChar) {
		t2 = (item) => {
			if (!trigger || !behavior) return;
			if (selectItemOverrideRef.current?.(item)) {
				onSelected();
				return;
			}
			const currentText = aui.composer().getState().text;
			const before = currentText.slice(0, trigger.offset);
			const after = currentText.slice(trigger.offset + triggerChar.length + trigger.query.length);
			const insertDirective = () => {
				const directive = behavior.formatter.serialize(item);
				aui.composer().setText(before + directive + (after.startsWith(" ") ? after : ` ${after}`));
			};
			if (behavior.kind === "directive") {
				insertDirective();
				behavior.onInserted?.(item);
			} else {
				if (behavior.removeOnExecute) aui.composer().setText(before + (after.startsWith(" ") ? after.slice(1) : after));
				else insertDirective();
				behavior.onExecute(item);
			}
			onSelected();
		};
		$[1] = aui;
		$[2] = behavior;
		$[3] = onSelected;
		$[4] = trigger;
		$[5] = triggerChar;
		$[6] = t2;
	} else t2 = $[6];
	const selectItem = useEffectEvent$1(t2);
	let t3;
	if ($[7] !== onSelected || $[8] !== setCursorPosition || $[9] !== trigger) {
		t3 = () => {
			onSelected();
			if (trigger) setCursorPosition(trigger.offset);
		};
		$[7] = onSelected;
		$[8] = setCursorPosition;
		$[9] = trigger;
		$[10] = t3;
	} else t3 = $[10];
	const close = useEffectEvent$1(t3);
	let t4;
	if ($[11] !== close || $[12] !== registerSelectItemOverride || $[13] !== selectItem) {
		t4 = {
			selectItem,
			close,
			registerSelectItemOverride
		};
		$[11] = close;
		$[12] = registerSelectItemOverride;
		$[13] = selectItem;
		$[14] = t4;
	} else t4 = $[14];
	return t4;
};
var TriggerSelectionResource = resource(useTriggerSelectionResource);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/TriggerPopoverResource.js
/** Composes detection, navigation, keyboard, and selection sub-resources. */
var useTriggerPopoverResource = (t0) => {
	const $ = c(46);
	const { adapter, text, triggerChar, behavior, aui, popoverId, isLoading } = t0;
	let t1;
	if ($[0] !== text || $[1] !== triggerChar) {
		t1 = TriggerDetectionResource({
			text,
			triggerChar
		});
		$[0] = text;
		$[1] = triggerChar;
		$[2] = t1;
	} else t1 = $[2];
	const detection = useResource(t1);
	const open = detection.trigger !== null && adapter !== void 0 && behavior !== void 0;
	let t2;
	if ($[3] !== adapter || $[4] !== detection.query || $[5] !== open) {
		t2 = TriggerNavigationResource({
			adapter,
			query: detection.query,
			open
		});
		$[3] = adapter;
		$[4] = detection.query;
		$[5] = open;
		$[6] = t2;
	} else t2 = $[6];
	const navigation = useResource(t2);
	let t3;
	if ($[7] !== navigation) {
		t3 = () => {
			navigation.goBack();
		};
		$[7] = navigation;
		$[8] = t3;
	} else t3 = $[8];
	const onSelected = useEffectEvent$1(t3);
	let t4;
	if ($[9] !== aui || $[10] !== behavior || $[11] !== detection.setCursorPosition || $[12] !== detection.trigger || $[13] !== onSelected || $[14] !== triggerChar) {
		t4 = TriggerSelectionResource({
			behavior,
			trigger: detection.trigger,
			aui,
			triggerChar,
			setCursorPosition: detection.setCursorPosition,
			onSelected
		});
		$[9] = aui;
		$[10] = behavior;
		$[11] = detection.setCursorPosition;
		$[12] = detection.trigger;
		$[13] = onSelected;
		$[14] = triggerChar;
		$[15] = t4;
	} else t4 = $[15];
	const selection = useResource(t4);
	let t5;
	if ($[16] !== detection.query || $[17] !== navigation.activeCategoryId || $[18] !== navigation.goBack || $[19] !== navigation.isSearchMode || $[20] !== navigation.navigableList || $[21] !== navigation.selectCategory || $[22] !== open || $[23] !== popoverId || $[24] !== selection.close || $[25] !== selection.selectItem) {
		t5 = TriggerKeyboardResource({
			navigableList: navigation.navigableList,
			isSearchMode: navigation.isSearchMode,
			activeCategoryId: navigation.activeCategoryId,
			query: detection.query,
			popoverId,
			open,
			selectItem: selection.selectItem,
			selectCategory: navigation.selectCategory,
			goBack: navigation.goBack,
			close: selection.close
		});
		$[16] = detection.query;
		$[17] = navigation.activeCategoryId;
		$[18] = navigation.goBack;
		$[19] = navigation.isSearchMode;
		$[20] = navigation.navigableList;
		$[21] = navigation.selectCategory;
		$[22] = open;
		$[23] = popoverId;
		$[24] = selection.close;
		$[25] = selection.selectItem;
		$[26] = t5;
	} else t5 = $[26];
	const keyboard = useResource(t5);
	let t6;
	if ($[27] !== detection.query || $[28] !== detection.setCursorPosition || $[29] !== isLoading || $[30] !== keyboard.handleKeyDown || $[31] !== keyboard.highlightIndex || $[32] !== keyboard.highlightedIndex || $[33] !== keyboard.highlightedItemId || $[34] !== navigation.activeCategoryId || $[35] !== navigation.categories || $[36] !== navigation.goBack || $[37] !== navigation.isSearchMode || $[38] !== navigation.items || $[39] !== navigation.selectCategory || $[40] !== open || $[41] !== popoverId || $[42] !== selection.close || $[43] !== selection.registerSelectItemOverride || $[44] !== selection.selectItem) {
		t6 = {
			open,
			query: detection.query,
			activeCategoryId: navigation.activeCategoryId,
			categories: navigation.categories,
			items: navigation.items,
			highlightedIndex: keyboard.highlightedIndex,
			isSearchMode: navigation.isSearchMode,
			isLoading,
			popoverId,
			highlightedItemId: keyboard.highlightedItemId,
			selectCategory: navigation.selectCategory,
			goBack: navigation.goBack,
			selectItem: selection.selectItem,
			close: selection.close,
			highlightIndex: keyboard.highlightIndex,
			handleKeyDown: keyboard.handleKeyDown,
			setCursorPosition: detection.setCursorPosition,
			registerSelectItemOverride: selection.registerSelectItemOverride
		};
		$[27] = detection.query;
		$[28] = detection.setCursorPosition;
		$[29] = isLoading;
		$[30] = keyboard.handleKeyDown;
		$[31] = keyboard.highlightIndex;
		$[32] = keyboard.highlightedIndex;
		$[33] = keyboard.highlightedItemId;
		$[34] = navigation.activeCategoryId;
		$[35] = navigation.categories;
		$[36] = navigation.goBack;
		$[37] = navigation.isSearchMode;
		$[38] = navigation.items;
		$[39] = navigation.selectCategory;
		$[40] = open;
		$[41] = popoverId;
		$[42] = selection.close;
		$[43] = selection.registerSelectItemOverride;
		$[44] = selection.selectItem;
		$[45] = t6;
	} else t6 = $[45];
	return t6;
};
var TriggerPopoverResource = resource(useTriggerPopoverResource);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/TriggerPopover.js
var TriggerPopoverScopeContext = createContext(null);
var useTriggerPopoverScopeContext = () => {
	const ctx = useContext(TriggerPopoverScopeContext);
	if (!ctx) throw new Error("useTriggerPopoverScopeContext must be used within ComposerPrimitive.TriggerPopover");
	return ctx;
};
var useTriggerPopoverScopeContextOptional = () => {
	return useContext(TriggerPopoverScopeContext);
};
var TriggerBehaviorRegistrationContext = createContext(null);
/** Obtain the registration handle from the parent `<TriggerPopover>`. */
var useTriggerBehaviorRegistration = () => {
	const ctx = useContext(TriggerBehaviorRegistrationContext);
	if (!ctx) throw new Error("TriggerPopover.Directive / TriggerPopover.Action must be rendered inside ComposerPrimitive.TriggerPopover");
	return ctx;
};
/**
* Declares a trigger and renders its popover container. The popover only
* renders its DOM (and children) when the trigger character is active in the
* composer input and a behavior sub-primitive has been registered.
*
* A behavior is contributed by rendering exactly one of
* `<TriggerPopover.Directive>` or `<TriggerPopover.Action>` as a child. Without
* a behavior the trigger stays closed.
*
* Must be placed inside `ComposerPrimitive.Unstable_TriggerPopoverRoot`.
*
* @example
* ```tsx
* <ComposerPrimitive.Unstable_TriggerPopover
*   char="@"
*   adapter={mentionAdapter}
* >
*   <ComposerPrimitive.Unstable_TriggerPopover.Directive formatter={formatter} />
*   <ComposerPrimitive.Unstable_TriggerPopoverCategories>
*     {(cats) => cats.map(...)}
*   </ComposerPrimitive.Unstable_TriggerPopoverCategories>
*   <ComposerPrimitive.Unstable_TriggerPopoverItems>
*     {(items) => items.map(...)}
*   </ComposerPrimitive.Unstable_TriggerPopoverItems>
* </ComposerPrimitive.Unstable_TriggerPopover>
* ```
*/
var ComposerPrimitiveTriggerPopover$1 = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(61);
	let adapter;
	let ariaLabel;
	let char;
	let children;
	let props;
	let t1;
	if ($[0] !== t0) {
		({char, adapter, isLoading: t1, "aria-label": ariaLabel, children, ...props} = t0);
		$[0] = t0;
		$[1] = adapter;
		$[2] = ariaLabel;
		$[3] = char;
		$[4] = children;
		$[5] = props;
		$[6] = t1;
	} else {
		adapter = $[1];
		ariaLabel = $[2];
		char = $[3];
		children = $[4];
		props = $[5];
		t1 = $[6];
	}
	const isLoading = t1 === void 0 ? false : t1;
	const aui = useAui();
	const text = useAuiState(_temp$28);
	const popoverId = (0, react_shim_exports.useId)();
	const behaviorRef = useRef(null);
	const [behavior, setBehavior] = useState(null);
	const registrationCountRef = useRef(0);
	let t2;
	if ($[7] !== char) {
		t2 = (next) => {
			registrationCountRef.current = registrationCountRef.current + 1;
			if (registrationCountRef.current > 1) console.warn(`[assistant-ui] TriggerPopover "${char}" received more than one behavior child. Exactly one <TriggerPopover.Directive> or <TriggerPopover.Action> is allowed per TriggerPopover; the last registration wins.`);
			behaviorRef.current = next;
			setBehavior(next);
			return () => {
				registrationCountRef.current = Math.max(0, registrationCountRef.current - 1);
				if (behaviorRef.current === next) {
					behaviorRef.current = null;
					setBehavior(null);
				}
			};
		};
		$[7] = char;
		$[8] = t2;
	} else t2 = $[8];
	const register = t2;
	let t3;
	if ($[9] !== register) {
		t3 = { register };
		$[9] = register;
		$[10] = t3;
	} else t3 = $[10];
	const registration = t3;
	const t4 = behavior ?? void 0;
	let t5;
	if ($[11] !== adapter || $[12] !== aui || $[13] !== char || $[14] !== isLoading || $[15] !== popoverId || $[16] !== t4 || $[17] !== text) {
		t5 = TriggerPopoverResource({
			adapter,
			text,
			triggerChar: char,
			behavior: t4,
			aui,
			popoverId,
			isLoading
		});
		$[11] = adapter;
		$[12] = aui;
		$[13] = char;
		$[14] = isLoading;
		$[15] = popoverId;
		$[16] = t4;
		$[17] = text;
		$[18] = t5;
	} else t5 = $[18];
	const resource = useResource(t5);
	let t6;
	if ($[19] !== resource) {
		t6 = () => resource;
		$[19] = resource;
		$[20] = t6;
	} else t6 = $[20];
	const getResource = useEffectEvent$1(t6);
	const root = useTriggerPopoverRootContext();
	let t7;
	if ($[21] !== behavior || $[22] !== char || $[23] !== getResource || $[24] !== root) {
		t7 = () => root.register({
			char,
			...behavior ? { behavior } : {},
			resource: getResource()
		});
		$[21] = behavior;
		$[22] = char;
		$[23] = getResource;
		$[24] = root;
		$[25] = t7;
	} else t7 = $[25];
	let t8;
	if ($[26] !== behavior || $[27] !== char || $[28] !== root) {
		t8 = [
			root,
			char,
			behavior
		];
		$[26] = behavior;
		$[27] = char;
		$[28] = root;
		$[29] = t8;
	} else t8 = $[29];
	useEffect(t7, t8);
	const pluginRegistry = useComposerInputPluginRegistryOptional();
	let t9;
	if ($[30] !== getResource || $[31] !== pluginRegistry) {
		t9 = () => {
			if (!pluginRegistry) return;
			return pluginRegistry.register(getResource());
		};
		$[30] = getResource;
		$[31] = pluginRegistry;
		$[32] = t9;
	} else t9 = $[32];
	let t10;
	if ($[33] !== pluginRegistry) {
		t10 = [pluginRegistry];
		$[33] = pluginRegistry;
		$[34] = t10;
	} else t10 = $[34];
	useEffect(t9, t10);
	const open = behavior !== null && resource.open;
	const aria = useTriggerPopoverAriaPublish();
	let t11;
	let t12;
	if ($[35] !== aria || $[36] !== char || $[37] !== open) {
		t11 = () => {
			if (!open) return;
			return () => {
				aria.setActiveAria(char, null);
			};
		};
		t12 = [
			aria,
			char,
			open
		];
		$[35] = aria;
		$[36] = char;
		$[37] = open;
		$[38] = t11;
		$[39] = t12;
	} else {
		t11 = $[38];
		t12 = $[39];
	}
	useEffect(t11, t12);
	let t13;
	let t14;
	if ($[40] !== aria || $[41] !== char || $[42] !== open || $[43] !== popoverId || $[44] !== resource.highlightedItemId) {
		t13 = () => {
			if (!open) return;
			aria.setActiveAria(char, {
				popoverId,
				highlightedItemId: resource.highlightedItemId
			});
		};
		t14 = [
			aria,
			char,
			popoverId,
			open,
			resource.highlightedItemId
		];
		$[40] = aria;
		$[41] = char;
		$[42] = open;
		$[43] = popoverId;
		$[44] = resource.highlightedItemId;
		$[45] = t13;
		$[46] = t14;
	} else {
		t13 = $[45];
		t14 = $[46];
	}
	useEffect(t13, t14);
	let t15;
	if ($[47] !== ariaLabel || $[48] !== children || $[49] !== forwardedRef || $[50] !== open || $[51] !== popoverId || $[52] !== props || $[53] !== resource.highlightedItemId) {
		t15 = open ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			role: "listbox",
			id: popoverId,
			"aria-label": ariaLabel ?? "Suggestions",
			"aria-activedescendant": resource.highlightedItemId,
			"data-state": "open",
			...props,
			ref: forwardedRef,
			children
		}) : children;
		$[47] = ariaLabel;
		$[48] = children;
		$[49] = forwardedRef;
		$[50] = open;
		$[51] = popoverId;
		$[52] = props;
		$[53] = resource.highlightedItemId;
		$[54] = t15;
	} else t15 = $[54];
	let t16;
	if ($[55] !== resource || $[56] !== t15) {
		t16 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TriggerPopoverScopeContext.Provider, {
			value: resource,
			children: t15
		});
		$[55] = resource;
		$[56] = t15;
		$[57] = t16;
	} else t16 = $[57];
	let t17;
	if ($[58] !== registration || $[59] !== t16) {
		t17 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TriggerBehaviorRegistrationContext.Provider, {
			value: registration,
			children: t16
		});
		$[58] = registration;
		$[59] = t16;
		$[60] = t17;
	} else t17 = $[60];
	return t17;
});
ComposerPrimitiveTriggerPopover$1.displayName = "ComposerPrimitive.TriggerPopover";
function _temp$28(s) {
	return s.composer.text;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/ComposerSend.js
var useComposerSend = () => {
	const $ = c(2);
	const { disabled, send } = useComposerSend$1();
	let t0;
	if ($[0] !== send) {
		t0 = () => send();
		$[0] = send;
		$[1] = t0;
	} else t0 = $[1];
	const callback = t0;
	if (disabled) return null;
	return callback;
};
/**
* A button component that sends the current message in the composer.
*
* This component automatically handles the send functionality and is disabled
* when sending is not available (e.g., when the thread is running, the composer
* is empty, or not in editing mode).
*
* @example
* ```tsx
* <ComposerPrimitive.Send>
*   Send Message
* </ComposerPrimitive.Send>
* ```
*/
var ComposerPrimitiveSend = createActionButton("ComposerPrimitive.Send", useComposerSend);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/ComposerRoot.js
/**
* The root form container for message composition.
*
* This component provides a form wrapper that handles message submission when the form
* is submitted (e.g., via Enter key or submit button). It automatically prevents the
* default form submission and triggers the composer's send functionality.
*
* @example
* ```tsx
* <ComposerPrimitive.Root>
*   <ComposerPrimitive.Input placeholder="Type your message..." />
*   <ComposerPrimitive.Send>Send</ComposerPrimitive.Send>
* </ComposerPrimitive.Root>
* ```
*/
var ComposerPrimitiveRoot = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(12);
	let onSubmit;
	let rest;
	if ($[0] !== t0) {
		({onSubmit, ...rest} = t0);
		$[0] = t0;
		$[1] = onSubmit;
		$[2] = rest;
	} else {
		onSubmit = $[1];
		rest = $[2];
	}
	const send = useComposerSend();
	let t1;
	if ($[3] !== send) {
		t1 = (e) => {
			e.preventDefault();
			if (!send) return;
			send();
		};
		$[3] = send;
		$[4] = t1;
	} else t1 = $[4];
	const handleSubmit = t1;
	let t2;
	if ($[5] !== handleSubmit || $[6] !== onSubmit) {
		t2 = composeEventHandlers(onSubmit, handleSubmit);
		$[5] = handleSubmit;
		$[6] = onSubmit;
		$[7] = t2;
	} else t2 = $[7];
	let t3;
	if ($[8] !== forwardedRef || $[9] !== rest || $[10] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.form, {
			...rest,
			ref: forwardedRef,
			onSubmit: t2
		});
		$[8] = forwardedRef;
		$[9] = rest;
		$[10] = t2;
		$[11] = t3;
	} else t3 = $[11];
	return t3;
});
ComposerPrimitiveRoot.displayName = "ComposerPrimitive.Root";
//#endregion
//#region node_modules/@assistant-ui/react/dist/utils/hooks/useOnScrollToBottom.js
var useOnScrollToBottom = (callback) => {
	const $ = c(4);
	const callbackRef = useCallbackRef(callback);
	const onScrollToBottom = useThreadViewport(_temp$27);
	let t0;
	let t1;
	if ($[0] !== callbackRef || $[1] !== onScrollToBottom) {
		t0 = () => onScrollToBottom(callbackRef);
		t1 = [onScrollToBottom, callbackRef];
		$[0] = callbackRef;
		$[1] = onScrollToBottom;
		$[2] = t0;
		$[3] = t1;
	} else {
		t0 = $[2];
		t1 = $[3];
	}
	useEffect(t0, t1);
};
function _temp$27(vp) {
	return vp.onScrollToBottom;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/utils/hooks/useMediaQuery.js
var getServerSnapshot = () => false;
var noopUnsubscribe = () => {};
var useMediaQuery = (query) => {
	const $ = c(4);
	let t0;
	if ($[0] !== query) {
		t0 = (callback) => {
			if (typeof window === "undefined" || query === null) return noopUnsubscribe;
			const mql = window.matchMedia(query);
			mql.addEventListener("change", callback);
			return () => mql.removeEventListener("change", callback);
		};
		$[0] = query;
		$[1] = t0;
	} else t0 = $[1];
	const subscribe = t0;
	let t1;
	if ($[2] !== query) {
		t1 = () => {
			if (typeof window === "undefined" || query === null) return false;
			return window.matchMedia(query).matches;
		};
		$[2] = query;
		$[3] = t1;
	} else t1 = $[3];
	return useSyncExternalStore(subscribe, t1, getServerSnapshot);
};
//#endregion
//#region node_modules/@babel/runtime/helpers/esm/extends.js
function _extends() {
	return _extends = Object.assign ? Object.assign.bind() : function(n) {
		for (var e = 1; e < arguments.length; e++) {
			var t = arguments[e];
			for (var r in t) ({}).hasOwnProperty.call(t, r) && (n[r] = t[r]);
		}
		return n;
	}, _extends.apply(null, arguments);
}
//#endregion
//#region node_modules/@babel/runtime/helpers/esm/objectWithoutPropertiesLoose.js
function _objectWithoutPropertiesLoose(r, e) {
	if (null == r) return {};
	var t = {};
	for (var n in r) if ({}.hasOwnProperty.call(r, n)) {
		if (-1 !== e.indexOf(n)) continue;
		t[n] = r[n];
	}
	return t;
}
//#endregion
//#region node_modules/use-isomorphic-layout-effect/dist/use-isomorphic-layout-effect.browser.esm.js
var index$1 = import_react.useLayoutEffect;
//#endregion
//#region node_modules/use-latest/dist/use-latest.esm.js
var useLatest = function useLatest(value) {
	var ref = import_react.useRef(value);
	index$1(function() {
		ref.current = value;
	});
	return ref;
};
//#endregion
//#region node_modules/use-composed-ref/dist/use-composed-ref.esm.js
var updateRef = function updateRef(ref, value) {
	if (typeof ref === "function") {
		ref(value);
		return;
	}
	ref.current = value;
};
var useComposedRef = function useComposedRef(libRef, userRef) {
	var prevUserRef = import_react.useRef();
	return import_react.useCallback(function(instance) {
		libRef.current = instance;
		if (prevUserRef.current) updateRef(prevUserRef.current, null);
		prevUserRef.current = userRef;
		if (!userRef) return;
		updateRef(userRef, instance);
	}, [userRef]);
};
//#endregion
//#region node_modules/react-textarea-autosize/dist/react-textarea-autosize.browser.development.esm.js
var HIDDEN_TEXTAREA_STYLE = {
	"min-height": "0",
	"max-height": "none",
	height: "0",
	visibility: "hidden",
	overflow: "hidden",
	position: "absolute",
	"z-index": "-1000",
	top: "0",
	right: "0",
	display: "block"
};
var forceHiddenStyles$1 = function forceHiddenStyles(node) {
	Object.keys(HIDDEN_TEXTAREA_STYLE).forEach(function(key) {
		node.style.setProperty(key, HIDDEN_TEXTAREA_STYLE[key], "important");
	});
};
var hiddenTextarea = null;
var getHeight = function getHeight(node, sizingData) {
	var height = node.scrollHeight;
	if (sizingData.sizingStyle.boxSizing === "border-box") return height + sizingData.borderSize;
	return height - sizingData.paddingSize;
};
function calculateNodeHeight(sizingData, value, minRows, maxRows) {
	if (minRows === void 0) minRows = 1;
	if (maxRows === void 0) maxRows = Infinity;
	if (!hiddenTextarea) {
		hiddenTextarea = document.createElement("textarea");
		hiddenTextarea.setAttribute("tabindex", "-1");
		hiddenTextarea.setAttribute("aria-hidden", "true");
		forceHiddenStyles$1(hiddenTextarea);
	}
	if (hiddenTextarea.parentNode === null) document.body.appendChild(hiddenTextarea);
	var paddingSize = sizingData.paddingSize, borderSize = sizingData.borderSize, sizingStyle = sizingData.sizingStyle;
	var boxSizing = sizingStyle.boxSizing;
	Object.keys(sizingStyle).forEach(function(_key) {
		var key = _key;
		hiddenTextarea.style[key] = sizingStyle[key];
	});
	forceHiddenStyles$1(hiddenTextarea);
	hiddenTextarea.value = value;
	var height = getHeight(hiddenTextarea, sizingData);
	hiddenTextarea.value = value;
	height = getHeight(hiddenTextarea, sizingData);
	hiddenTextarea.value = "x";
	var rowHeight = hiddenTextarea.scrollHeight - paddingSize;
	var minHeight = rowHeight * minRows;
	if (boxSizing === "border-box") minHeight = minHeight + paddingSize + borderSize;
	height = Math.max(minHeight, height);
	var maxHeight = rowHeight * maxRows;
	if (boxSizing === "border-box") maxHeight = maxHeight + paddingSize + borderSize;
	height = Math.min(maxHeight, height);
	return [height, rowHeight];
}
var noop = function noop() {};
var pick = function pick(props, obj) {
	return props.reduce(function(acc, prop) {
		acc[prop] = obj[prop];
		return acc;
	}, {});
};
var SIZING_STYLE = [
	"borderBottomWidth",
	"borderLeftWidth",
	"borderRightWidth",
	"borderTopWidth",
	"boxSizing",
	"fontFamily",
	"fontSize",
	"fontStyle",
	"fontWeight",
	"letterSpacing",
	"lineHeight",
	"paddingBottom",
	"paddingLeft",
	"paddingRight",
	"paddingTop",
	"tabSize",
	"textIndent",
	"textRendering",
	"textTransform",
	"width",
	"wordBreak",
	"wordSpacing",
	"scrollbarGutter"
];
var isIE = !!document.documentElement.currentStyle;
var getSizingData$1 = function getSizingData(node) {
	var style = window.getComputedStyle(node);
	if (style === null) return null;
	var sizingStyle = pick(SIZING_STYLE, style);
	var boxSizing = sizingStyle.boxSizing;
	if (boxSizing === "") return null;
	if (isIE && boxSizing === "border-box") sizingStyle.width = parseFloat(sizingStyle.width) + parseFloat(sizingStyle.borderRightWidth) + parseFloat(sizingStyle.borderLeftWidth) + parseFloat(sizingStyle.paddingRight) + parseFloat(sizingStyle.paddingLeft) + "px";
	return {
		sizingStyle,
		paddingSize: parseFloat(sizingStyle.paddingBottom) + parseFloat(sizingStyle.paddingTop),
		borderSize: parseFloat(sizingStyle.borderBottomWidth) + parseFloat(sizingStyle.borderTopWidth)
	};
};
function useListener(target, type, listener) {
	var latestListener = useLatest(listener);
	import_react.useLayoutEffect(function() {
		var handler = function handler(ev) {
			return latestListener.current(ev);
		};
		if (!target) return;
		target.addEventListener(type, handler);
		return function() {
			return target.removeEventListener(type, handler);
		};
	}, []);
}
var useFormResetListener = function useFormResetListener(libRef, listener) {
	useListener(document.body, "reset", function(ev) {
		if (libRef.current.form === ev.target) listener(ev);
	});
};
var useWindowResizeListener = function useWindowResizeListener(listener) {
	useListener(window, "resize", listener);
};
var useFontsLoadedListener = function useFontsLoadedListener(listener) {
	useListener(document.fonts, "loadingdone", listener);
};
var _excluded = [
	"cacheMeasurements",
	"maxRows",
	"minRows",
	"onChange",
	"onHeightChange"
];
var index = /* #__PURE__ */ import_react.forwardRef(function TextareaAutosize(_ref, userRef) {
	var cacheMeasurements = _ref.cacheMeasurements, maxRows = _ref.maxRows, minRows = _ref.minRows, _ref$onChange = _ref.onChange, onChange = _ref$onChange === void 0 ? noop : _ref$onChange, _ref$onHeightChange = _ref.onHeightChange, onHeightChange = _ref$onHeightChange === void 0 ? noop : _ref$onHeightChange, props = _objectWithoutPropertiesLoose(_ref, _excluded);
	if (props.style) {
		if ("maxHeight" in props.style) throw new Error("Using `style.maxHeight` for <TextareaAutosize/> is not supported. Please use `maxRows`.");
		if ("minHeight" in props.style) throw new Error("Using `style.minHeight` for <TextareaAutosize/> is not supported. Please use `minRows`.");
	}
	var isControlled = props.value !== void 0;
	var libRef = import_react.useRef(null);
	var ref = useComposedRef(libRef, userRef);
	var heightRef = import_react.useRef(0);
	var measurementsCacheRef = import_react.useRef();
	var resizeTextarea = function resizeTextarea() {
		var node = libRef.current;
		var nodeSizingData = cacheMeasurements && measurementsCacheRef.current ? measurementsCacheRef.current : getSizingData$1(node);
		if (!nodeSizingData) return;
		measurementsCacheRef.current = nodeSizingData;
		var _calculateNodeHeight = calculateNodeHeight(nodeSizingData, node.value || node.placeholder || "x", minRows, maxRows), height = _calculateNodeHeight[0], rowHeight = _calculateNodeHeight[1];
		if (heightRef.current !== height) {
			heightRef.current = height;
			node.style.setProperty("height", height + "px", "important");
			onHeightChange(height, { rowHeight });
		}
	};
	var handleChange = function handleChange(event) {
		if (!isControlled) resizeTextarea();
		onChange(event);
	};
	import_react.useLayoutEffect(resizeTextarea);
	useFormResetListener(libRef, function() {
		if (!isControlled) {
			var currentValue = libRef.current.value;
			requestAnimationFrame(function() {
				var node = libRef.current;
				if (node && currentValue !== node.value) resizeTextarea();
			});
		}
	});
	useWindowResizeListener(resizeTextarea);
	useFontsLoadedListener(resizeTextarea);
	return /*#__PURE__*/ import_react.createElement("textarea", _extends({}, props, {
		onChange: handleChange,
		ref
	}));
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/ComposerInput.js
var TOUCH_PRIMARY_QUERY = "(pointer: coarse) and (not (any-pointer: fine))";
/**
* A text input component for composing messages.
*
* This component provides a rich text input experience with automatic resizing,
* keyboard shortcuts, file paste support, and intelligent focus management.
* It integrates with the composer context to manage message state and submission.
*
* When rendered inside `Unstable_TriggerPopoverRoot` and a popover is open, the
* underlying `<textarea>` automatically receives `aria-controls`,
* `aria-expanded`, `aria-haspopup`, and `aria-activedescendant` for the
* combobox relationship. These computed attributes override user-provided
* values for those four ARIA props while the popover is open.
*
* @example
* ```tsx
* // Ctrl/Cmd+Enter to submit (plain Enter inserts newline)
* <ComposerPrimitive.Input
*   placeholder="Type your message..."
*   submitMode="ctrlEnter"
* />
*
* // Insert a newline on Enter on touch-primary devices.
* <ComposerPrimitive.Input
*   placeholder="Type your message..."
*   unstable_insertNewlineOnTouchEnter
* />
*
* // Old API (deprecated, still supported)
* <ComposerPrimitive.Input
*   placeholder="Type your message..."
*   submitOnEnter={true}
* />
* ```
*/
var ComposerPrimitiveInput = (0, react_shim_exports.forwardRef)(({ autoFocus = false, asChild, render, disabled: disabledProp, onChange, onKeyDown, onPaste, onSelect, submitOnEnter, submitMode, cancelOnEscape = true, unstable_focusOnRunStart = true, unstable_focusOnScrollToBottom = true, unstable_focusOnThreadSwitched = true, unstable_insertNewlineOnTouchEnter = false, addAttachmentOnPaste = true, ...rest }, forwardedRef) => {
	const aui = useAui();
	const pluginRegistry = useComposerInputPluginRegistryOptional();
	const activeAria = useTriggerPopoverActiveAriaOptional();
	const declaredSubmitMode = submitMode ?? (submitOnEnter === false ? "none" : "enter");
	const isTouchPrimary = useMediaQuery(unstable_insertNewlineOnTouchEnter ? TOUCH_PRIMARY_QUERY : null);
	const effectiveSubmitMode = unstable_insertNewlineOnTouchEnter && isTouchPrimary && declaredSubmitMode === "enter" ? "none" : declaredSubmitMode;
	const value = useAuiState((s) => {
		if (!s.composer.isEditing) return "";
		return s.composer.text;
	});
	const isDisabled = useAuiState((s_0) => s_0.thread.isDisabled || s_0.composer.dictation?.inputDisabled) || disabledProp;
	const textareaRef = useRef(null);
	const ref = useComposedRefs(forwardedRef, textareaRef);
	const compositionRef = useRef(false);
	useEscapeKeydown((e) => {
		if (!textareaRef.current?.contains(e.target)) return;
		if (pluginRegistry) {
			for (const plugin of pluginRegistry.getPlugins()) if (plugin.handleKeyDown(e)) return;
		}
		if (!cancelOnEscape) return;
		const composer = aui.composer();
		if (composer.getState().canCancel) {
			composer.cancel();
			e.preventDefault();
		}
	});
	const handleKeyPress = (e_0) => {
		if (isDisabled) return;
		if (e_0.nativeEvent.isComposing) return;
		if (pluginRegistry) {
			for (const plugin_0 of pluginRegistry.getPlugins()) if (plugin_0.handleKeyDown(e_0)) return;
		}
		if (e_0.key === "Enter") {
			const threadState = aui.thread().getState();
			const hasQueue = threadState.capabilities.queue;
			if (e_0.shiftKey && (e_0.ctrlKey || e_0.metaKey) && hasQueue && declaredSubmitMode !== "none" && aui.composer().getState().canSend) {
				e_0.preventDefault();
				aui.composer().send({ steer: true });
				return;
			}
			if (e_0.shiftKey) return;
			if (threadState.isRunning && !hasQueue) return;
			let shouldSubmit = false;
			if (effectiveSubmitMode === "ctrlEnter") shouldSubmit = e_0.ctrlKey || e_0.metaKey;
			else if (effectiveSubmitMode === "enter") shouldSubmit = true;
			if (shouldSubmit) {
				e_0.preventDefault();
				textareaRef.current?.closest("form")?.requestSubmit();
			}
		}
	};
	const handlePaste = async (e_1) => {
		if (!addAttachmentOnPaste) return;
		const threadCapabilities = aui.thread().getState().capabilities;
		const files = Array.from(e_1.clipboardData?.files || []);
		if (threadCapabilities.attachments && files.length > 0) try {
			e_1.preventDefault();
			await Promise.all(files.map((file) => aui.composer().addAttachment(file)));
		} catch (error) {
			console.error("Error adding attachment:", error);
		}
	};
	const autoFocusEnabled = autoFocus && !isDisabled;
	const focus = useCallback(() => {
		const textarea = textareaRef.current;
		if (!textarea || !autoFocusEnabled) return;
		textarea.focus({ preventScroll: true });
		textarea.setSelectionRange(textarea.value.length, textarea.value.length);
	}, [autoFocusEnabled]);
	useEffect(() => focus(), [focus]);
	useOnScrollToBottom(() => {
		if (aui.composer().getState().type === "thread" && unstable_focusOnScrollToBottom) focus();
	});
	useEffect(() => {
		if (aui.composer().getState().type !== "thread" || !unstable_focusOnRunStart) return void 0;
		return aui.on("thread.runStart", focus);
	}, [
		unstable_focusOnRunStart,
		focus,
		aui
	]);
	useEffect(() => {
		if (aui.composer().getState().type !== "thread" || !unstable_focusOnThreadSwitched) return void 0;
		return aui.on("threadListItem.switchedTo", focus);
	}, [
		unstable_focusOnThreadSwitched,
		focus,
		aui
	]);
	const ariaComboboxProps = activeAria ? {
		"aria-controls": activeAria.popoverId,
		"aria-expanded": true,
		"aria-haspopup": "listbox",
		"aria-activedescendant": activeAria.highlightedItemId
	} : {};
	const inputProps = {
		name: "input",
		value,
		...rest,
		...ariaComboboxProps,
		ref,
		disabled: isDisabled,
		onChange: composeEventHandlers(onChange, (e_2) => {
			if (!aui.composer().getState().isEditing) return;
			const nativeIsComposing = e_2.nativeEvent.isComposing === true;
			if (compositionRef.current && !nativeIsComposing) compositionRef.current = false;
			const isComposing = nativeIsComposing || compositionRef.current;
			flushTapSync(() => {
				aui.composer().setText(e_2.target.value);
			});
			if (isComposing) return;
			const pos = e_2.target.selectionStart ?? e_2.target.value.length;
			if (pluginRegistry) for (const plugin_1 of pluginRegistry.getPlugins()) plugin_1.setCursorPosition(pos);
		}),
		onKeyDown: composeEventHandlers(onKeyDown, handleKeyPress),
		onCompositionStart: composeEventHandlers(rest.onCompositionStart, () => {
			compositionRef.current = true;
		}),
		onCompositionEnd: composeEventHandlers(rest.onCompositionEnd, (e_3) => {
			compositionRef.current = false;
			if (!aui.composer().getState().isEditing) return;
			const target = e_3.target;
			flushTapSync(() => {
				aui.composer().setText(target.value);
			});
			const pos_0 = target.selectionStart ?? target.value.length;
			if (pluginRegistry) for (const plugin_2 of pluginRegistry.getPlugins()) plugin_2.setCursorPosition(pos_0);
		}),
		onSelect: composeEventHandlers(onSelect, (e_4) => {
			if (compositionRef.current) return;
			const target_0 = e_4.target;
			const pos_1 = target_0.selectionStart ?? target_0.value.length;
			if (pluginRegistry) for (const plugin_3 of pluginRegistry.getPlugins()) plugin_3.setCursorPosition(pos_1);
		}),
		onPaste: composeEventHandlers(onPaste, handlePaste)
	};
	if (render && (0, react_shim_exports.isValidElement)(render)) {
		const renderChildren = rest.children !== void 0 ? rest.children : render.props.children;
		return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Slot, {
			...inputProps,
			children: (0, react_shim_exports.cloneElement)(render, void 0, renderChildren)
		});
	}
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(asChild ? Slot : index, { ...inputProps });
});
ComposerPrimitiveInput.displayName = "ComposerPrimitive.Input";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/ComposerCancel.js
var useComposerCancel$1 = () => {
	const { disabled, cancel } = useComposerCancel();
	if (disabled) return null;
	return cancel;
};
/**
* A button component that cancels the current message composition.
*
* This component automatically handles the cancel functionality and is disabled
* when canceling is not available.
*
* @example
* ```tsx
* <ComposerPrimitive.Cancel>
*   Cancel
* </ComposerPrimitive.Cancel>
* ```
*/
var ComposerPrimitiveCancel = createActionButton("ComposerPrimitive.Cancel", useComposerCancel$1);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/ComposerAddAttachment.js
var useComposerAddAttachment$1 = (t0) => {
	const $ = c(6);
	let t1;
	if ($[0] !== t0) {
		t1 = t0 === void 0 ? {} : t0;
		$[0] = t0;
		$[1] = t1;
	} else t1 = $[1];
	const { multiple: t2 } = t1;
	const multiple = t2 === void 0 ? true : t2;
	const { disabled, addAttachment } = useComposerAddAttachment();
	const aui = useAui();
	let t3;
	if ($[2] !== addAttachment || $[3] !== aui || $[4] !== multiple) {
		t3 = () => {
			const input = document.createElement("input");
			input.type = "file";
			input.multiple = multiple;
			input.hidden = true;
			const attachmentAccept = aui.composer().getState().attachmentAccept;
			if (attachmentAccept !== "*") input.accept = attachmentAccept;
			document.body.appendChild(input);
			input.onchange = (e) => {
				const fileList = e.target.files;
				if (!fileList) return;
				for (const file of fileList) addAttachment(file);
				document.body.removeChild(input);
			};
			input.oncancel = () => {
				if (!input.files || input.files.length === 0) document.body.removeChild(input);
			};
			input.click();
		};
		$[2] = addAttachment;
		$[3] = aui;
		$[4] = multiple;
		$[5] = t3;
	} else t3 = $[5];
	const callback = t3;
	if (disabled) return null;
	return callback;
};
var ComposerPrimitiveAddAttachment = createActionButton("ComposerPrimitive.AddAttachment", useComposerAddAttachment$1, ["multiple"]);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/ComposerAttachmentDropzone.js
var ComposerPrimitiveAttachmentDropzone = (0, react_shim_exports.forwardRef)((t0, ref) => {
	const $ = c(30);
	const { disabled, asChild: t1, render, children, ...rest } = t0;
	const asChild = t1 === void 0 ? false : t1;
	const [isDragging, setIsDragging] = useState(false);
	const aui = useAui();
	let t2;
	if ($[0] !== disabled) {
		t2 = (e) => {
			if (disabled) return;
			e.preventDefault();
			setIsDragging(true);
		};
		$[0] = disabled;
		$[1] = t2;
	} else t2 = $[1];
	const handleDragEnterCapture = t2;
	let t3;
	if ($[2] !== disabled || $[3] !== isDragging) {
		t3 = (e_0) => {
			if (disabled) return;
			e_0.preventDefault();
			if (!isDragging) setIsDragging(true);
		};
		$[2] = disabled;
		$[3] = isDragging;
		$[4] = t3;
	} else t3 = $[4];
	const handleDragOverCapture = t3;
	let t4;
	if ($[5] !== disabled) {
		t4 = (e_1) => {
			if (disabled) return;
			e_1.preventDefault();
			const next = e_1.relatedTarget;
			if (next && e_1.currentTarget.contains(next)) return;
			setIsDragging(false);
		};
		$[5] = disabled;
		$[6] = t4;
	} else t4 = $[6];
	const handleDragLeaveCapture = t4;
	let t5;
	if ($[7] !== aui || $[8] !== disabled) {
		t5 = async (e_2) => {
			if (disabled) return;
			e_2.preventDefault();
			setIsDragging(false);
			const files = Array.from(e_2.dataTransfer.files);
			await Promise.all(files.map(async (file) => {
				try {
					await aui.composer().addAttachment(file);
				} catch (t6) {
					console.error("Failed to add attachment:", t6);
				}
			}));
		};
		$[7] = aui;
		$[8] = disabled;
		$[9] = t5;
	} else t5 = $[9];
	const handleDrop = t5;
	let t6;
	if ($[10] !== isDragging) {
		t6 = isDragging ? { "data-dragging": "true" } : null;
		$[10] = isDragging;
		$[11] = t6;
	} else t6 = $[11];
	const t7 = composeEventHandlers(rest.onDragEnterCapture, handleDragEnterCapture);
	const t8 = composeEventHandlers(rest.onDragOverCapture, handleDragOverCapture);
	const t9 = composeEventHandlers(rest.onDragLeaveCapture, handleDragLeaveCapture);
	const t10 = composeEventHandlers(rest.onDropCapture, handleDrop);
	let t11;
	if ($[12] !== ref || $[13] !== rest || $[14] !== t10 || $[15] !== t6 || $[16] !== t7 || $[17] !== t8 || $[18] !== t9) {
		t11 = {
			...t6,
			...rest,
			onDragEnterCapture: t7,
			onDragOverCapture: t8,
			onDragLeaveCapture: t9,
			onDropCapture: t10,
			ref
		};
		$[12] = ref;
		$[13] = rest;
		$[14] = t10;
		$[15] = t6;
		$[16] = t7;
		$[17] = t8;
		$[18] = t9;
		$[19] = t11;
	} else t11 = $[19];
	const mergedProps = t11;
	if (render && (0, react_shim_exports.isValidElement)(render)) {
		const t12 = children !== void 0 ? children : render.props.children;
		let t13;
		if ($[20] !== render || $[21] !== t12) {
			t13 = (0, react_shim_exports.cloneElement)(render, void 0, t12);
			$[20] = render;
			$[21] = t12;
			$[22] = t13;
		} else t13 = $[22];
		let t14;
		if ($[23] !== mergedProps || $[24] !== t13) {
			t14 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Slot, {
				...mergedProps,
				children: t13
			});
			$[23] = mergedProps;
			$[24] = t13;
			$[25] = t14;
		} else t14 = $[25];
		return t14;
	}
	const Comp = asChild ? Slot : "div";
	let t12;
	if ($[26] !== Comp || $[27] !== children || $[28] !== mergedProps) {
		t12 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Comp, {
			...mergedProps,
			children
		});
		$[26] = Comp;
		$[27] = children;
		$[28] = mergedProps;
		$[29] = t12;
	} else t12 = $[29];
	return t12;
});
ComposerPrimitiveAttachmentDropzone.displayName = "ComposerPrimitive.AttachmentDropzone";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/ComposerDictate.js
var useComposerDictate$1 = () => {
	const { disabled, startDictation } = useComposerDictate();
	if (disabled) return null;
	return startDictation;
};
/**
* A button that starts dictation to convert voice to text.
*
* Requires a DictationAdapter to be configured in the runtime.
*
* @example
* ```tsx
* <ComposerPrimitive.Dictate>
*   <MicIcon />
* </ComposerPrimitive.Dictate>
* ```
*/
var ComposerPrimitiveDictate = createActionButton("ComposerPrimitive.Dictate", useComposerDictate$1);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/ComposerStopDictation.js
var useComposerStopDictation = () => {
	const $ = c(2);
	const aui = useAui();
	const isDictating = useAuiState(_temp$26);
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.composer().stopDictation();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const callback = t0;
	if (!isDictating) return null;
	return callback;
};
/**
* A button that stops the current dictation session.
*
* Only rendered when dictation is active.
*
* @example
* ```tsx
* <ComposerPrimitive.StopDictation>
*   <StopIcon />
* </ComposerPrimitive.StopDictation>
* ```
*/
var ComposerPrimitiveStopDictation = createActionButton("ComposerPrimitive.StopDictation", useComposerStopDictation);
function _temp$26(s) {
	return s.composer.dictation != null;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/ComposerDictationTranscript.js
/**
* Renders the current interim (partial) transcript while dictation is active.
*
* This component displays real-time feedback of what the user is saying before
* the transcription is finalized and committed to the composer input.
*
* @example
* ```tsx
* <ComposerPrimitive.If dictation>
*   <div className="dictation-preview">
*     <ComposerPrimitive.DictationTranscript />
*   </div>
* </ComposerPrimitive.If>
* ```
*/
var ComposerPrimitiveDictationTranscript = (0, react_shim_exports.forwardRef)((t0, forwardRef) => {
	const $ = c(7);
	let children;
	let props;
	if ($[0] !== t0) {
		({children, ...props} = t0);
		$[0] = t0;
		$[1] = children;
		$[2] = props;
	} else {
		children = $[1];
		props = $[2];
	}
	const transcript = useAuiState(_temp$25);
	if (!transcript) return null;
	const t1 = children ?? transcript;
	let t2;
	if ($[3] !== forwardRef || $[4] !== props || $[5] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.span, {
			...props,
			ref: forwardRef,
			children: t1
		});
		$[3] = forwardRef;
		$[4] = props;
		$[5] = t1;
		$[6] = t2;
	} else t2 = $[6];
	return t2;
});
ComposerPrimitiveDictationTranscript.displayName = "ComposerPrimitive.DictationTranscript";
function _temp$25(s) {
	return s.composer.dictation?.transcript;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/ComposerQuote.js
/**
* Renders a container for the quoted text preview in the composer.
* Only renders when a quote is set.
*
* @example
* ```tsx
* <ComposerPrimitive.Quote>
*   <ComposerPrimitive.QuoteText />
*   <ComposerPrimitive.QuoteDismiss>×</ComposerPrimitive.QuoteDismiss>
* </ComposerPrimitive.Quote>
* ```
*/
var ComposerPrimitiveQuote = (0, react_shim_exports.forwardRef)((props, forwardedRef) => {
	const $ = c(3);
	if (!useAuiState(_temp$24)) return null;
	let t0;
	if ($[0] !== forwardedRef || $[1] !== props) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			...props,
			ref: forwardedRef
		});
		$[0] = forwardedRef;
		$[1] = props;
		$[2] = t0;
	} else t0 = $[2];
	return t0;
});
ComposerPrimitiveQuote.displayName = "ComposerPrimitive.Quote";
/**
* Renders the quoted text content.
*
* @example
* ```tsx
* <ComposerPrimitive.QuoteText />
* ```
*/
var ComposerPrimitiveQuoteText = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(7);
	let children;
	let props;
	if ($[0] !== t0) {
		({children, ...props} = t0);
		$[0] = t0;
		$[1] = children;
		$[2] = props;
	} else {
		children = $[1];
		props = $[2];
	}
	const text = useAuiState(_temp2$8);
	if (!text) return null;
	const t1 = children ?? text;
	let t2;
	if ($[3] !== forwardedRef || $[4] !== props || $[5] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.span, {
			...props,
			ref: forwardedRef,
			children: t1
		});
		$[3] = forwardedRef;
		$[4] = props;
		$[5] = t1;
		$[6] = t2;
	} else t2 = $[6];
	return t2;
});
ComposerPrimitiveQuoteText.displayName = "ComposerPrimitive.QuoteText";
/**
* A button that clears the current quote from the composer.
*
* @example
* ```tsx
* <ComposerPrimitive.QuoteDismiss>×</ComposerPrimitive.QuoteDismiss>
* ```
*/
var ComposerPrimitiveQuoteDismiss = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(12);
	let onClick;
	let props;
	if ($[0] !== t0) {
		({onClick, ...props} = t0);
		$[0] = t0;
		$[1] = onClick;
		$[2] = props;
	} else {
		onClick = $[1];
		props = $[2];
	}
	const aui = useAui();
	let t1;
	if ($[3] !== aui) {
		t1 = () => {
			aui.composer().setQuote(void 0);
		};
		$[3] = aui;
		$[4] = t1;
	} else t1 = $[4];
	const handleDismiss = t1;
	let t2;
	if ($[5] !== handleDismiss || $[6] !== onClick) {
		t2 = composeEventHandlers(onClick, handleDismiss);
		$[5] = handleDismiss;
		$[6] = onClick;
		$[7] = t2;
	} else t2 = $[7];
	let t3;
	if ($[8] !== forwardedRef || $[9] !== props || $[10] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.button, {
			type: "button",
			...props,
			ref: forwardedRef,
			onClick: t2
		});
		$[8] = forwardedRef;
		$[9] = props;
		$[10] = t2;
		$[11] = t3;
	} else t3 = $[11];
	return t3;
});
ComposerPrimitiveQuoteDismiss.displayName = "ComposerPrimitive.QuoteDismiss";
function _temp$24(s) {
	return s.composer.quote;
}
function _temp2$8(s) {
	return s.composer.quote?.text;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/TriggerPopoverCategories.js
/**
* Renders the top-level category list via a render function.
* Only renders when no category is active and search mode is off.
*/
var ComposerPrimitiveTriggerPopoverCategories = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(12);
	let ariaLabel;
	let children;
	let props;
	if ($[0] !== t0) {
		({children, "aria-label": ariaLabel, ...props} = t0);
		$[0] = t0;
		$[1] = ariaLabel;
		$[2] = children;
		$[3] = props;
	} else {
		ariaLabel = $[1];
		children = $[2];
		props = $[3];
	}
	const { categories, activeCategoryId, isSearchMode, open } = useTriggerPopoverScopeContext();
	if (!open || activeCategoryId || isSearchMode) return null;
	const t1 = ariaLabel ?? "Categories";
	let t2;
	if ($[4] !== categories || $[5] !== children) {
		t2 = children(categories);
		$[4] = categories;
		$[5] = children;
		$[6] = t2;
	} else t2 = $[6];
	let t3;
	if ($[7] !== forwardedRef || $[8] !== props || $[9] !== t1 || $[10] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			role: "group",
			"aria-label": t1,
			...props,
			ref: forwardedRef,
			children: t2
		});
		$[7] = forwardedRef;
		$[8] = props;
		$[9] = t1;
		$[10] = t2;
		$[11] = t3;
	} else t3 = $[11];
	return t3;
});
ComposerPrimitiveTriggerPopoverCategories.displayName = "ComposerPrimitive.TriggerPopoverCategories";
/**
* A button that selects a category and triggers drill-down navigation.
* Automatically receives `data-highlighted` when keyboard-navigated.
*/
var ComposerPrimitiveTriggerPopoverCategoryItem = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(30);
	let categoryId;
	let onClick;
	let onMouseMove;
	let props;
	if ($[0] !== t0) {
		({categoryId, onClick, onMouseMove, ...props} = t0);
		$[0] = t0;
		$[1] = categoryId;
		$[2] = onClick;
		$[3] = onMouseMove;
		$[4] = props;
	} else {
		categoryId = $[1];
		onClick = $[2];
		onMouseMove = $[3];
		props = $[4];
	}
	const { selectCategory, highlightIndex, categories, highlightedIndex, activeCategoryId, isSearchMode, popoverId } = useTriggerPopoverScopeContext();
	let t1;
	if ($[5] !== categoryId || $[6] !== selectCategory) {
		t1 = () => {
			selectCategory(categoryId);
		};
		$[5] = categoryId;
		$[6] = selectCategory;
		$[7] = t1;
	} else t1 = $[7];
	const handleClick = t1;
	let t2;
	if ($[8] !== categories || $[9] !== categoryId) {
		let t3;
		if ($[11] !== categoryId) {
			t3 = (c) => c.id === categoryId;
			$[11] = categoryId;
			$[12] = t3;
		} else t3 = $[12];
		t2 = categories.findIndex(t3);
		$[8] = categories;
		$[9] = categoryId;
		$[10] = t2;
	} else t2 = $[10];
	const categoryIndex = t2;
	const isHighlighted = !activeCategoryId && !isSearchMode && categoryIndex === highlightedIndex;
	let t3;
	if ($[13] !== categoryIndex || $[14] !== highlightIndex) {
		t3 = () => {
			highlightIndex(categoryIndex);
		};
		$[13] = categoryIndex;
		$[14] = highlightIndex;
		$[15] = t3;
	} else t3 = $[15];
	const handleMouseMove = t3;
	const t4 = `${popoverId}-option-${categoryId}`;
	const t5 = isHighlighted ? "" : void 0;
	let t6;
	if ($[16] !== handleClick || $[17] !== onClick) {
		t6 = composeEventHandlers(onClick, handleClick);
		$[16] = handleClick;
		$[17] = onClick;
		$[18] = t6;
	} else t6 = $[18];
	let t7;
	if ($[19] !== handleMouseMove || $[20] !== onMouseMove) {
		t7 = composeEventHandlers(onMouseMove, handleMouseMove);
		$[19] = handleMouseMove;
		$[20] = onMouseMove;
		$[21] = t7;
	} else t7 = $[21];
	let t8;
	if ($[22] !== forwardedRef || $[23] !== isHighlighted || $[24] !== props || $[25] !== t4 || $[26] !== t5 || $[27] !== t6 || $[28] !== t7) {
		t8 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.button, {
			type: "button",
			role: "option",
			id: t4,
			"aria-selected": isHighlighted,
			"data-highlighted": t5,
			...props,
			ref: forwardedRef,
			onClick: t6,
			onMouseMove: t7
		});
		$[22] = forwardedRef;
		$[23] = isHighlighted;
		$[24] = props;
		$[25] = t4;
		$[26] = t5;
		$[27] = t6;
		$[28] = t7;
		$[29] = t8;
	} else t8 = $[29];
	return t8;
});
ComposerPrimitiveTriggerPopoverCategoryItem.displayName = "ComposerPrimitive.TriggerPopoverCategoryItem";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/TriggerPopoverItems.js
/**
* Renders the list of items within a category or search results via a render function.
* Only renders when a category is active or search mode is on.
*/
var ComposerPrimitiveTriggerPopoverItems = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(12);
	let ariaLabel;
	let children;
	let props;
	if ($[0] !== t0) {
		({children, "aria-label": ariaLabel, ...props} = t0);
		$[0] = t0;
		$[1] = ariaLabel;
		$[2] = children;
		$[3] = props;
	} else {
		ariaLabel = $[1];
		children = $[2];
		props = $[3];
	}
	const { items, activeCategoryId, isSearchMode, open } = useTriggerPopoverScopeContext();
	if (!open || !activeCategoryId && !isSearchMode) return null;
	const t1 = ariaLabel ?? "Items";
	let t2;
	if ($[4] !== children || $[5] !== items) {
		t2 = children(items);
		$[4] = children;
		$[5] = items;
		$[6] = t2;
	} else t2 = $[6];
	let t3;
	if ($[7] !== forwardedRef || $[8] !== props || $[9] !== t1 || $[10] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			role: "group",
			"aria-label": t1,
			...props,
			ref: forwardedRef,
			children: t2
		});
		$[7] = forwardedRef;
		$[8] = props;
		$[9] = t1;
		$[10] = t2;
		$[11] = t3;
	} else t3 = $[11];
	return t3;
});
ComposerPrimitiveTriggerPopoverItems.displayName = "ComposerPrimitive.TriggerPopoverItems";
/**
* A button that selects a trigger item.
* Automatically receives `data-highlighted` when keyboard-navigated.
*/
var ComposerPrimitiveTriggerPopoverItem = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(30);
	let indexProp;
	let item;
	let onClick;
	let onMouseMove;
	let props;
	if ($[0] !== t0) {
		({item, index: indexProp, onClick, onMouseMove, ...props} = t0);
		$[0] = t0;
		$[1] = indexProp;
		$[2] = item;
		$[3] = onClick;
		$[4] = onMouseMove;
		$[5] = props;
	} else {
		indexProp = $[1];
		item = $[2];
		onClick = $[3];
		onMouseMove = $[4];
		props = $[5];
	}
	const { selectItem, highlightIndex, items, highlightedIndex, activeCategoryId, isSearchMode, popoverId } = useTriggerPopoverScopeContext();
	let t1;
	if ($[6] !== item || $[7] !== selectItem) {
		t1 = () => {
			selectItem(item);
		};
		$[6] = item;
		$[7] = selectItem;
		$[8] = t1;
	} else t1 = $[8];
	const handleClick = t1;
	let t2;
	if ($[9] !== indexProp || $[10] !== item.id || $[11] !== items) {
		t2 = indexProp ?? items.findIndex((i) => i.id === item.id);
		$[9] = indexProp;
		$[10] = item.id;
		$[11] = items;
		$[12] = t2;
	} else t2 = $[12];
	const itemIndex = t2;
	const isHighlighted = (isSearchMode || activeCategoryId !== null) && itemIndex === highlightedIndex;
	let t3;
	if ($[13] !== highlightIndex || $[14] !== itemIndex) {
		t3 = () => {
			highlightIndex(itemIndex);
		};
		$[13] = highlightIndex;
		$[14] = itemIndex;
		$[15] = t3;
	} else t3 = $[15];
	const handleMouseMove = t3;
	const t4 = `${popoverId}-option-${item.id}`;
	const t5 = isHighlighted ? "" : void 0;
	let t6;
	if ($[16] !== handleClick || $[17] !== onClick) {
		t6 = composeEventHandlers(onClick, handleClick);
		$[16] = handleClick;
		$[17] = onClick;
		$[18] = t6;
	} else t6 = $[18];
	let t7;
	if ($[19] !== handleMouseMove || $[20] !== onMouseMove) {
		t7 = composeEventHandlers(onMouseMove, handleMouseMove);
		$[19] = handleMouseMove;
		$[20] = onMouseMove;
		$[21] = t7;
	} else t7 = $[21];
	let t8;
	if ($[22] !== forwardedRef || $[23] !== isHighlighted || $[24] !== props || $[25] !== t4 || $[26] !== t5 || $[27] !== t6 || $[28] !== t7) {
		t8 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.button, {
			type: "button",
			role: "option",
			id: t4,
			"aria-selected": isHighlighted,
			"data-highlighted": t5,
			...props,
			ref: forwardedRef,
			onClick: t6,
			onMouseMove: t7
		});
		$[22] = forwardedRef;
		$[23] = isHighlighted;
		$[24] = props;
		$[25] = t4;
		$[26] = t5;
		$[27] = t6;
		$[28] = t7;
		$[29] = t8;
	} else t8 = $[29];
	return t8;
});
ComposerPrimitiveTriggerPopoverItem.displayName = "ComposerPrimitive.TriggerPopoverItem";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/TriggerPopoverBack.js
/**
* A button that navigates back from category items to the category list.
* Only renders when a category is active (drill-down view).
*/
var ComposerPrimitiveTriggerPopoverBack = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(10);
	let onClick;
	let props;
	if ($[0] !== t0) {
		({onClick, ...props} = t0);
		$[0] = t0;
		$[1] = onClick;
		$[2] = props;
	} else {
		onClick = $[1];
		props = $[2];
	}
	const { activeCategoryId, isSearchMode, goBack, open } = useTriggerPopoverScopeContext();
	if (!open || !activeCategoryId || isSearchMode) return null;
	let t1;
	if ($[3] !== goBack || $[4] !== onClick) {
		t1 = composeEventHandlers(onClick, goBack);
		$[3] = goBack;
		$[4] = onClick;
		$[5] = t1;
	} else t1 = $[5];
	let t2;
	if ($[6] !== forwardedRef || $[7] !== props || $[8] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.button, {
			type: "button",
			...props,
			ref: forwardedRef,
			onClick: t1
		});
		$[6] = forwardedRef;
		$[7] = props;
		$[8] = t1;
		$[9] = t2;
	} else t2 = $[9];
	return t2;
});
ComposerPrimitiveTriggerPopoverBack.displayName = "ComposerPrimitive.TriggerPopoverBack";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/TriggerPopoverAction.js
/**
* Configures a `<TriggerPopover>` to fire a handler when an item is selected,
* optionally leaving a directive chip behind as an audit trail. Render exactly
* one behavior sub-primitive per `<TriggerPopover>`.
*
* Exposed as `ComposerPrimitive.Unstable_TriggerPopover.Action`.
*
* @example
* ```tsx
* <ComposerPrimitive.Unstable_TriggerPopover char="/" adapter={slashAdapter}>
*   <ComposerPrimitive.Unstable_TriggerPopover.Action
*     onExecute={(item) => commandHandlers[item.id]?.()}
*     removeOnExecute={false}
*   />
* </ComposerPrimitive.Unstable_TriggerPopover>
* ```
*/
var ComposerPrimitiveTriggerPopoverAction = ({ formatter, onExecute, removeOnExecute }) => {
	const { register } = useTriggerBehaviorRegistration();
	const onExecuteRef = useRef(onExecute);
	onExecuteRef.current = onExecute;
	useEffect(() => {
		return register({
			kind: "action",
			formatter: formatter ?? unstable_defaultDirectiveFormatter,
			onExecute: (item) => onExecuteRef.current(item),
			...removeOnExecute !== void 0 ? { removeOnExecute } : {}
		});
	}, [
		register,
		formatter,
		removeOnExecute
	]);
	return null;
};
ComposerPrimitiveTriggerPopoverAction.displayName = "ComposerPrimitive.TriggerPopoverAction";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/TriggerPopoverDirective.js
/**
* Configures a `<TriggerPopover>` to insert a directive chip when an item is
* selected. Render exactly one behavior sub-primitive per `<TriggerPopover>`.
*
* Exposed as `ComposerPrimitive.Unstable_TriggerPopover.Directive`.
*
* @example
* ```tsx
* <ComposerPrimitive.Unstable_TriggerPopover char="@" adapter={mentionAdapter}>
*   <ComposerPrimitive.Unstable_TriggerPopover.Directive
*     formatter={unstable_defaultDirectiveFormatter}
*     onInserted={(item) => track("mention", item.id)}
*   />
* </ComposerPrimitive.Unstable_TriggerPopover>
* ```
*/
var ComposerPrimitiveTriggerPopoverDirective = ({ formatter, onInserted }) => {
	const { register } = useTriggerBehaviorRegistration();
	const onInsertedRef = useRef(onInserted);
	onInsertedRef.current = onInserted;
	useEffect(() => {
		return register({
			kind: "directive",
			formatter: formatter ?? unstable_defaultDirectiveFormatter,
			onInserted: (item) => onInsertedRef.current?.(item)
		});
	}, [register, formatter]);
	return null;
};
ComposerPrimitiveTriggerPopoverDirective.displayName = "ComposerPrimitive.TriggerPopoverDirective";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer/trigger/index.js
var ComposerPrimitiveTriggerPopover = Object.assign(ComposerPrimitiveTriggerPopover$1, {
	Directive: ComposerPrimitiveTriggerPopoverDirective,
	Action: ComposerPrimitiveTriggerPopoverAction
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/composer.js
var composer_exports = /* @__PURE__ */ __exportAll({
	AddAttachment: () => ComposerPrimitiveAddAttachment,
	AttachmentByIndex: () => ComposerPrimitiveAttachmentByIndex,
	AttachmentDropzone: () => ComposerPrimitiveAttachmentDropzone,
	Attachments: () => ComposerPrimitiveAttachments,
	Cancel: () => ComposerPrimitiveCancel,
	Dictate: () => ComposerPrimitiveDictate,
	DictationTranscript: () => ComposerPrimitiveDictationTranscript,
	If: () => ComposerPrimitiveIf,
	Input: () => ComposerPrimitiveInput,
	Queue: () => ComposerPrimitiveQueue,
	Quote: () => ComposerPrimitiveQuote,
	QuoteDismiss: () => ComposerPrimitiveQuoteDismiss,
	QuoteText: () => ComposerPrimitiveQuoteText,
	Root: () => ComposerPrimitiveRoot,
	Send: () => ComposerPrimitiveSend,
	StopDictation: () => ComposerPrimitiveStopDictation,
	Unstable_TriggerPopover: () => ComposerPrimitiveTriggerPopover,
	Unstable_TriggerPopoverBack: () => ComposerPrimitiveTriggerPopoverBack,
	Unstable_TriggerPopoverCategories: () => ComposerPrimitiveTriggerPopoverCategories,
	Unstable_TriggerPopoverCategoryItem: () => ComposerPrimitiveTriggerPopoverCategoryItem,
	Unstable_TriggerPopoverItem: () => ComposerPrimitiveTriggerPopoverItem,
	Unstable_TriggerPopoverItems: () => ComposerPrimitiveTriggerPopoverItems,
	Unstable_TriggerPopoverRoot: () => ComposerPrimitiveTriggerPopoverRoot,
	unstable_useTriggerPopoverRootContext: () => useTriggerPopoverRootContext,
	unstable_useTriggerPopoverRootContextOptional: () => useTriggerPopoverRootContextOptional,
	unstable_useTriggerPopoverScopeContext: () => useTriggerPopoverScopeContext,
	unstable_useTriggerPopoverScopeContextOptional: () => useTriggerPopoverScopeContextOptional,
	unstable_useTriggerPopoverTriggers: () => useTriggerPopoverTriggers,
	unstable_useTriggerPopoverTriggersOptional: () => useTriggerPopoverTriggersOptional
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/queueItem/QueueItemText.js
/**
* Renders the prompt text of a queue item.
*
* @example
* ```tsx
* <QueueItemPrimitive.Text />
* ```
*/
var QueueItemPrimitiveText = (0, react_shim_exports.forwardRef)((props, ref) => {
	const $ = c(4);
	const prompt = useAuiState(_temp$23);
	const t0 = props.children ?? prompt;
	let t1;
	if ($[0] !== props || $[1] !== ref || $[2] !== t0) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.span, {
			...props,
			ref,
			children: t0
		});
		$[0] = props;
		$[1] = ref;
		$[2] = t0;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
});
QueueItemPrimitiveText.displayName = "QueueItemPrimitive.Text";
function _temp$23(s) {
	return s.queueItem.prompt;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/queueItem/QueueItemSteer.js
var useQueueItemSteer = () => {
	const $ = c(2);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.queueItem().steer();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	return t0;
};
/**
* A button that steers the current run to process this queue item immediately.
*
* @example
* ```tsx
* <QueueItemPrimitive.Steer>Run Now</QueueItemPrimitive.Steer>
* ```
*/
var QueueItemPrimitiveSteer = createActionButton("QueueItemPrimitive.Steer", useQueueItemSteer);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/queueItem/QueueItemRemove.js
var useQueueItemRemove = () => {
	const $ = c(2);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => {
			aui.queueItem().remove();
		};
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	return t0;
};
/**
* A button that removes this item from the queue.
*
* @example
* ```tsx
* <QueueItemPrimitive.Remove>×</QueueItemPrimitive.Remove>
* ```
*/
var QueueItemPrimitiveRemove = createActionButton("QueueItemPrimitive.Remove", useQueueItemRemove);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/queueItem.js
var queueItem_exports = /* @__PURE__ */ __exportAll({
	Remove: () => QueueItemPrimitiveRemove,
	Steer: () => QueueItemPrimitiveSteer,
	Text: () => QueueItemPrimitiveText
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/messagePart/useMessagePartText.js
/**
* @deprecated Use {@link useAuiState} to select and narrow `s.part`.
* Return `null` for optional rendering, or throw inside the selector to
* preserve the old hook's strict behavior.
*
* @example
* ```tsx
* const text = useAuiState((s) => {
*   if (s.part.type !== "text" && s.part.type !== "reasoning") return null;
*   return s.part;
* });
* ```
*
* See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*/
var useMessagePartText = () => {
	return useAuiState(_temp$22);
};
function _temp$22(s) {
	if (s.part.type !== "text" && s.part.type !== "reasoning") throw new Error("MessagePartText can only be used inside text or reasoning message parts.");
	return s.part;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/utils/smooth/SmoothContext.js
var SmoothContext = createContext(null);
var makeSmoothContext = (initialState) => {
	return { useSmoothStatus: create(() => initialState) };
};
var SmoothContextProvider = (t0) => {
	const $ = c(6);
	const { children } = t0;
	let t1;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = { optional: true };
		$[0] = t1;
	} else t1 = $[0];
	const outer = useSmoothContext(t1);
	const aui = useAui();
	let t2;
	if ($[1] !== aui) {
		t2 = () => makeSmoothContext(aui.part().getState().status);
		$[1] = aui;
		$[2] = t2;
	} else t2 = $[2];
	const [context] = useState(t2);
	if (outer) return children;
	let t3;
	if ($[3] !== children || $[4] !== context) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SmoothContext.Provider, {
			value: context,
			children
		});
		$[3] = children;
		$[4] = context;
		$[5] = t3;
	} else t3 = $[5];
	return t3;
};
var withSmoothContextProvider = (Component) => {
	const Wrapped = (0, react_shim_exports.forwardRef)((props, ref) => {
		const $ = c(3);
		const t0 = props;
		let t1;
		if ($[0] !== ref || $[1] !== t0) {
			t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SmoothContextProvider, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Component, {
				...t0,
				ref
			}) });
			$[0] = ref;
			$[1] = t0;
			$[2] = t1;
		} else t1 = $[2];
		return t1;
	});
	Wrapped.displayName = Component.displayName;
	return Wrapped;
};
function useSmoothContext(options) {
	const context = useContext(SmoothContext);
	if (!options?.optional && !context) throw new Error("This component must be used within a SmoothContextProvider.");
	return context;
}
var { useSmoothStatus, useSmoothStatusStore } = createContextStoreHook(useSmoothContext, "useSmoothStatus");
//#endregion
//#region node_modules/@assistant-ui/react/dist/utils/smooth/useSmooth.js
var DEFAULT_DRAIN_MS = 250;
var DEFAULT_MAX_CHAR_INTERVAL_MS = 5;
var TextStreamAnimator = class {
	currentText;
	setText;
	animationFrameId = null;
	lastUpdateTime = Date.now();
	lastCommitTime = 0;
	targetText = "";
	drainMs = DEFAULT_DRAIN_MS;
	maxCharIntervalMs = DEFAULT_MAX_CHAR_INTERVAL_MS;
	maxCharsPerFrame = Infinity;
	minCommitMs = 0;
	constructor(currentText, setText) {
		this.currentText = currentText;
		this.setText = setText;
	}
	start() {
		if (this.animationFrameId !== null) return;
		this.lastUpdateTime = Date.now();
		this.animate();
	}
	stop() {
		if (this.animationFrameId !== null) {
			cancelAnimationFrame(this.animationFrameId);
			this.animationFrameId = null;
		}
	}
	animate = () => {
		const currentTime = Date.now();
		let timeToConsume = currentTime - this.lastUpdateTime;
		const remainingChars = this.targetText.length - this.currentText.length;
		const baseTimePerChar = Math.min(this.maxCharIntervalMs, this.drainMs / remainingChars);
		const frameLimit = Math.min(remainingChars, this.maxCharsPerFrame);
		let charsToAdd = 0;
		while (timeToConsume >= baseTimePerChar && charsToAdd < frameLimit) {
			charsToAdd++;
			timeToConsume -= baseTimePerChar;
		}
		if (charsToAdd === frameLimit && frameLimit === this.maxCharsPerFrame) timeToConsume = 0;
		if (charsToAdd !== remainingChars) this.animationFrameId = requestAnimationFrame(this.animate);
		else this.animationFrameId = null;
		if (charsToAdd === 0) return;
		this.currentText = this.targetText.slice(0, this.currentText.length + charsToAdd);
		this.lastUpdateTime = currentTime - timeToConsume;
		if (charsToAdd === remainingChars || currentTime - this.lastCommitTime >= this.minCommitMs) {
			this.lastCommitTime = currentTime;
			this.setText(this.currentText);
		}
	};
};
var SMOOTH_STATUS = Object.freeze({ type: "running" });
var positiveOr = (value, fallback) => value !== void 0 && value > 0 ? value : fallback;
/**
* Animates streamed message part text with a typewriter-style reveal.
*
* Takes the current part state and a `smooth` argument: `false` disables,
* `true` uses the default rate, and a {@link SmoothOptions} object tunes
* the reveal. Returns the part state with `text` replaced by the revealed
* prefix and `status` reporting `running` until the reveal catches up.
*
* @example
* ```tsx
* const { text, status } = useSmooth(useMessagePartText(), {
*   drainMs: 500,
*   maxCharsPerFrame: 30,
* });
* ```
*/
var useSmooth = (state, smooth = false) => {
	const { text } = state;
	const options = typeof smooth === "object" && smooth !== null ? smooth : void 0;
	const enabled = smooth !== false && smooth !== null;
	const drainMs = positiveOr(options?.drainMs, DEFAULT_DRAIN_MS);
	const maxCharIntervalMs = positiveOr(options?.maxCharIntervalMs, DEFAULT_MAX_CHAR_INTERVAL_MS);
	const maxCharsPerFrame = positiveOr(options?.maxCharsPerFrame, Infinity);
	const minCommitMs = positiveOr(options?.minCommitMs, 0);
	const [displayedText, setDisplayedText] = useState(state.status.type === "running" ? "" : text);
	const aui = useAui();
	const part = useAuiState(() => aui.part());
	const [prevPart, setPrevPart] = useState(part);
	if (part !== prevPart || !text.startsWith(displayedText)) {
		setPrevPart(part);
		setDisplayedText(state.status.type === "running" ? "" : text);
	}
	const smoothStatusStore = useSmoothStatusStore({ optional: true });
	const setText = useCallbackRef((text_0) => {
		setDisplayedText(text_0);
		if (smoothStatusStore) {
			const target = displayedText !== text_0 || state.status.type === "running" ? SMOOTH_STATUS : state.status;
			writableStore(smoothStatusStore).setState(target, true);
		}
	});
	useEffect(() => {
		if (smoothStatusStore) {
			const target_0 = enabled && (displayedText !== text || state.status.type === "running") ? SMOOTH_STATUS : state.status;
			writableStore(smoothStatusStore).setState(target_0, true);
		}
	}, [
		smoothStatusStore,
		enabled,
		text,
		displayedText,
		state.status
	]);
	const [animatorRef] = useState(new TextStreamAnimator(displayedText, setText));
	useEffect(() => {
		animatorRef.drainMs = drainMs;
		animatorRef.maxCharIntervalMs = maxCharIntervalMs;
		animatorRef.maxCharsPerFrame = maxCharsPerFrame;
		animatorRef.minCommitMs = minCommitMs;
	}, [
		animatorRef,
		drainMs,
		maxCharIntervalMs,
		maxCharsPerFrame,
		minCommitMs
	]);
	const animatorPartRef = useRef(part);
	useEffect(() => {
		if (!enabled) {
			animatorRef.stop();
			return;
		}
		const partChanged = animatorPartRef.current !== part;
		animatorPartRef.current = part;
		if (partChanged || !text.startsWith(animatorRef.targetText)) {
			if (state.status.type === "running") {
				animatorRef.currentText = "";
				animatorRef.targetText = text;
				animatorRef.lastCommitTime = 0;
				animatorRef.start();
			} else {
				animatorRef.currentText = text;
				animatorRef.targetText = text;
				animatorRef.stop();
			}
			return;
		}
		animatorRef.targetText = text;
		animatorRef.start();
	}, [
		animatorRef,
		enabled,
		text,
		state.status.type,
		part
	]);
	useEffect(() => {
		return () => {
			animatorRef.stop();
		};
	}, [animatorRef]);
	return useMemo(() => enabled ? {
		...state,
		text: displayedText,
		status: text === displayedText ? state.status : SMOOTH_STATUS
	} : state, [
		enabled,
		displayedText,
		state,
		text
	]);
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/messagePart/useMessagePartImage.js
/**
* @deprecated Use {@link useAuiState} to select and narrow `s.part`.
* Return `null` for optional rendering, or throw inside the selector to
* preserve the old hook's strict behavior.
*
* @example
* ```tsx
* const image = useAuiState((s) => {
*   if (s.part.type !== "image") return null;
*   return s.part;
* });
* ```
*
* See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*/
var useMessagePartImage = () => {
	return useAuiState(_temp$21);
};
function _temp$21(s) {
	if (s.part.type !== "image") throw new Error("MessagePartImage can only be used inside image message parts.");
	return s.part;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/messagePart/MessagePartText.js
/**
* Renders the text content of a message part with optional smooth streaming.
*
* This component displays text content from the current message part context,
* with support for smooth streaming animation that shows text appearing
* character by character as it's generated.
*
* @example
* ```tsx
* <MessagePartPrimitive.Text
*   smooth={true}
*   component="p"
*   className="message-text"
* />
* ```
*/
var MessagePartPrimitiveText = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(10);
	let rest;
	let t1;
	let t2;
	if ($[0] !== t0) {
		({smooth: t1, component: t2, ...rest} = t0);
		$[0] = t0;
		$[1] = rest;
		$[2] = t1;
		$[3] = t2;
	} else {
		rest = $[1];
		t1 = $[2];
		t2 = $[3];
	}
	const smooth = t1 === void 0 ? true : t1;
	const Component = t2 === void 0 ? "span" : t2;
	const { text, status } = useSmooth(useMessagePartText(), smooth);
	let t3;
	if ($[4] !== Component || $[5] !== forwardedRef || $[6] !== rest || $[7] !== status.type || $[8] !== text) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Component, {
			"data-status": status.type,
			...rest,
			ref: forwardedRef,
			children: text
		});
		$[4] = Component;
		$[5] = forwardedRef;
		$[6] = rest;
		$[7] = status.type;
		$[8] = text;
		$[9] = t3;
	} else t3 = $[9];
	return t3;
});
MessagePartPrimitiveText.displayName = "MessagePartPrimitive.Text";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/messagePart/MessagePartImage.js
/**
* Renders an image from the current message part context.
*
* This component displays image content from the current message part,
* automatically setting the src attribute from the message part's image data.
*
* @example
* ```tsx
* <MessagePartPrimitive.Image
*   alt="Generated image"
*   className="message-image"
*   style={{ maxWidth: '100%' }}
* />
* ```
*/
var MessagePartPrimitiveImage = (0, react_shim_exports.forwardRef)((props, forwardedRef) => {
	const $ = c(4);
	const { image } = useMessagePartImage();
	let t0;
	if ($[0] !== forwardedRef || $[1] !== image || $[2] !== props) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.img, {
			src: image,
			...props,
			ref: forwardedRef
		});
		$[0] = forwardedRef;
		$[1] = image;
		$[2] = props;
		$[3] = t0;
	} else t0 = $[3];
	return t0;
});
MessagePartPrimitiveImage.displayName = "MessagePartPrimitive.Image";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/messagePart.js
var messagePart_exports = /* @__PURE__ */ __exportAll({
	Image: () => MessagePartPrimitiveImage,
	InProgress: () => MessagePartPrimitiveInProgress,
	Messages: () => PartPrimitiveMessages,
	Text: () => MessagePartPrimitiveText
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/error/ErrorRoot.js
var ErrorPrimitiveRoot = (0, react_shim_exports.forwardRef)((props, forwardRef) => {
	const $ = c(3);
	let t0;
	if ($[0] !== forwardRef || $[1] !== props) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			role: "alert",
			...props,
			ref: forwardRef
		});
		$[0] = forwardRef;
		$[1] = props;
		$[2] = t0;
	} else t0 = $[2];
	return t0;
});
ErrorPrimitiveRoot.displayName = "ErrorPrimitive.Root";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/error/ErrorMessage.js
var ErrorPrimitiveMessage = (0, react_shim_exports.forwardRef)((t0, forwardRef) => {
	const $ = c(7);
	let children;
	let props;
	if ($[0] !== t0) {
		({children, ...props} = t0);
		$[0] = t0;
		$[1] = children;
		$[2] = props;
	} else {
		children = $[1];
		props = $[2];
	}
	const error = useMessageError();
	if (error === void 0) return null;
	const t1 = children ?? String(error);
	let t2;
	if ($[3] !== forwardRef || $[4] !== props || $[5] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.span, {
			...props,
			ref: forwardRef,
			children: t1
		});
		$[3] = forwardRef;
		$[4] = props;
		$[5] = t1;
		$[6] = t2;
	} else t2 = $[6];
	return t2;
});
ErrorPrimitiveMessage.displayName = "ErrorPrimitive.Message";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/error.js
var error_exports = /* @__PURE__ */ __exportAll({
	Message: () => ErrorPrimitiveMessage,
	Root: () => ErrorPrimitiveRoot
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/utils/hooks/useManagedRef.js
var useManagedRef = (callback) => {
	const $ = c(2);
	const cleanupRef = useRef(void 0);
	let t0;
	if ($[0] !== callback) {
		t0 = (el) => {
			if (cleanupRef.current) {
				cleanupRef.current();
				cleanupRef.current = void 0;
			}
			if (el) cleanupRef.current = callback(el);
		};
		$[0] = callback;
		$[1] = t0;
	} else t0 = $[1];
	return t0;
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/topAnchor/topAnchorUtils.js
/**
* Convert a supported CSS length string (`px`, `em`, `rem`) into pixels,
* resolving font-relative units against the supplied element's computed style.
* Unsupported or malformed values disable the tall-message clamp.
*
* Part of the top-anchor package's public input contract: consumers may pass
* clamp configuration as supported CSS-length strings, and this function is the
* single place that converts them into the pixel values the package operates on.
*/
var parseCssLength = (value, element) => {
	const match = value.trim().match(/^(\d+(?:\.\d+)?|\.\d+)(em|px|rem)$/);
	if (!match) return Number.POSITIVE_INFINITY;
	const num = Number(match[1]);
	const unit = match[2];
	if (unit === "px") return num;
	if (unit === "em") return num * (parseFloat(getComputedStyle(element).fontSize) || 16);
	if (unit === "rem") return num * (parseFloat(getComputedStyle(document.documentElement).fontSize) || 16);
	return Number.POSITIVE_INFINITY;
};
var getAnchorId = (anchor) => anchor.dataset.messageId;
var createReserveElement = () => {
	const reserve = document.createElement("div");
	reserve.dataset.auiTopAnchorReserve = "";
	reserve.style.height = "0px";
	reserve.style.flexShrink = "0";
	reserve.style.pointerEvents = "none";
	reserve.setAttribute("aria-hidden", "true");
	return reserve;
};
var setReserveHeight = (reserve, height) => {
	const nextHeight = `${height}px`;
	if (reserve.style.height !== nextHeight) {
		reserve.style.height = nextHeight;
		return true;
	}
	return false;
};
var snapScrollTop = (top) => {
	const pixelRatio = window.devicePixelRatio || 1;
	return Math.round(top * pixelRatio) / pixelRatio;
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/message/MessageRoot.js
var useIsHoveringRef = () => {
	const $ = c(4);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = () => aui.message();
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const message = useAuiState(t0);
	let t1;
	if ($[2] !== message) {
		t1 = (el) => {
			const handleMouseEnter = () => {
				message.setIsHovering(true);
			};
			const handleMouseLeave = () => {
				message.setIsHovering(false);
			};
			el.addEventListener("mouseenter", handleMouseEnter);
			el.addEventListener("mouseleave", handleMouseLeave);
			if (el.matches(":hover")) queueMicrotask(() => message.setIsHovering(true));
			return () => {
				el.removeEventListener("mouseenter", handleMouseEnter);
				el.removeEventListener("mouseleave", handleMouseLeave);
				message.setIsHovering(false);
			};
		};
		$[2] = message;
		$[3] = t1;
	} else t1 = $[3];
	return useManagedRef(t1);
};
var useIsTopAnchorUser = () => {
	const $ = c(2);
	const activeAnchorId = useThreadViewport(_temp$20);
	let t0;
	if ($[0] !== activeAnchorId) {
		t0 = (s_0) => s_0.message.role === "user" && s_0.message.index > 0 && s_0.message.index === s_0.thread.messages.length - 2 && s_0.thread.messages.at(-1)?.role === "assistant" && (s_0.message.id === activeAnchorId || s_0.thread.isRunning);
		$[0] = activeAnchorId;
		$[1] = t0;
	} else t0 = $[1];
	return useAuiState(t0);
};
var useIsTopAnchorTarget = () => {
	const $ = c(2);
	const activeTargetId = useThreadViewport(_temp2$7);
	let t0;
	if ($[0] !== activeTargetId) {
		t0 = (s_0) => s_0.message.isLast && s_0.message.role === "assistant" && s_0.message.index >= 1 && s_0.thread.messages.at(s_0.message.index - 1)?.role === "user" && (s_0.message.id === activeTargetId || s_0.thread.isRunning);
		$[0] = activeTargetId;
		$[1] = t0;
	} else t0 = $[1];
	return useAuiState(t0);
};
var useTopAnchorUserRef = (active, threadViewportStore) => {
	const $ = c(3);
	let t0;
	if ($[0] !== active || $[1] !== threadViewportStore) {
		t0 = (el) => {
			if (!active) return;
			return threadViewportStore.getState().registerAnchorElement(el);
		};
		$[0] = active;
		$[1] = threadViewportStore;
		$[2] = t0;
	} else t0 = $[2];
	return useManagedRef(t0);
};
var useTopAnchorTargetRef = (t0) => {
	const $ = c(3);
	const { active, threadViewportStore } = t0;
	let t1;
	if ($[0] !== active || $[1] !== threadViewportStore) {
		t1 = (el) => {
			if (!active) return;
			const state = threadViewportStore.getState();
			const clamp = state.topAnchorMessageClamp;
			return state.registerAnchorTargetElement(el, {
				tallerThan: parseCssLength(clamp.tallerThan, el),
				visibleHeight: parseCssLength(clamp.visibleHeight, el)
			});
		};
		$[0] = active;
		$[1] = threadViewportStore;
		$[2] = t1;
	} else t1 = $[2];
	return useManagedRef(t1);
};
var MessagePrimitiveRootDefault = (t0) => {
	const $ = c(7);
	let forwardedRef;
	let props;
	if ($[0] !== t0) {
		({forwardedRef, ...props} = t0);
		$[0] = t0;
		$[1] = forwardedRef;
		$[2] = props;
	} else {
		forwardedRef = $[1];
		props = $[2];
	}
	const isHoveringRef = useIsHoveringRef();
	const ref = useComposedRefs(forwardedRef, isHoveringRef);
	const messageId = useAuiState(_temp3$5);
	let t1;
	if ($[3] !== messageId || $[4] !== props || $[5] !== ref) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			...props,
			ref,
			"data-message-id": messageId
		});
		$[3] = messageId;
		$[4] = props;
		$[5] = ref;
		$[6] = t1;
	} else t1 = $[6];
	return t1;
};
var MessagePrimitiveRootTopAnchor = (t0) => {
	const $ = c(13);
	let forwardedRef;
	let props;
	let threadViewportStore;
	if ($[0] !== t0) {
		({forwardedRef, threadViewportStore, ...props} = t0);
		$[0] = t0;
		$[1] = forwardedRef;
		$[2] = props;
		$[3] = threadViewportStore;
	} else {
		forwardedRef = $[1];
		props = $[2];
		threadViewportStore = $[3];
	}
	const isHoveringRef = useIsHoveringRef();
	const isTopAnchorUser = useIsTopAnchorUser();
	const isTopAnchorTarget = useIsTopAnchorTarget();
	const topAnchorUserRef = useTopAnchorUserRef(isTopAnchorUser, threadViewportStore);
	let t1;
	if ($[4] !== isTopAnchorTarget || $[5] !== threadViewportStore) {
		t1 = {
			active: isTopAnchorTarget,
			threadViewportStore
		};
		$[4] = isTopAnchorTarget;
		$[5] = threadViewportStore;
		$[6] = t1;
	} else t1 = $[6];
	const topAnchorTargetRef = useTopAnchorTargetRef(t1);
	const ref = useComposedRefs(forwardedRef, isHoveringRef, topAnchorUserRef, topAnchorTargetRef);
	const messageId = useAuiState(_temp4$4);
	const t2 = isTopAnchorUser ? "" : void 0;
	const t3 = isTopAnchorTarget ? "" : void 0;
	let t4;
	if ($[7] !== messageId || $[8] !== props || $[9] !== ref || $[10] !== t2 || $[11] !== t3) {
		t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			...props,
			ref,
			"data-message-id": messageId,
			"data-aui-top-anchor-user": t2,
			"data-aui-top-anchor-target": t3
		});
		$[7] = messageId;
		$[8] = props;
		$[9] = ref;
		$[10] = t2;
		$[11] = t3;
		$[12] = t4;
	} else t4 = $[12];
	return t4;
};
/**
* The root container component for a message.
*
* This component provides the foundational wrapper for message content and handles
* hover state management for the message. It automatically tracks when the user
* is hovering over the message, which can be used by child components like action bars.
*
* When `turnAnchor="top"` is set on the viewport, this component automatically
* registers itself as the top-anchor user message (when it's the previous user
* message) or as the top-anchor target (when it's the streaming assistant
* response). No additional component is required.
*
* @example
* ```tsx
* <MessagePrimitive.Root>
*   <MessagePrimitive.Content />
*   <ActionBarPrimitive.Root>
*     <ActionBarPrimitive.Copy />
*     <ActionBarPrimitive.Edit />
*   </ActionBarPrimitive.Root>
* </MessagePrimitive.Root>
* ```
*/
var MessagePrimitiveRoot = (0, react_shim_exports.forwardRef)((props, forwardedRef) => {
	const $ = c(7);
	const threadViewportStore = useThreadViewportStore();
	if (threadViewportStore.getState().turnAnchor === "top") {
		let t0;
		if ($[0] !== forwardedRef || $[1] !== props || $[2] !== threadViewportStore) {
			t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitiveRootTopAnchor, {
				...props,
				forwardedRef,
				threadViewportStore
			});
			$[0] = forwardedRef;
			$[1] = props;
			$[2] = threadViewportStore;
			$[3] = t0;
		} else t0 = $[3];
		return t0;
	}
	let t0;
	if ($[4] !== forwardedRef || $[5] !== props) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitiveRootDefault, {
			...props,
			forwardedRef
		});
		$[4] = forwardedRef;
		$[5] = props;
		$[6] = t0;
	} else t0 = $[6];
	return t0;
});
MessagePrimitiveRoot.displayName = "MessagePrimitive.Root";
function _temp$20(s) {
	return s.topAnchorTurn?.anchorId;
}
function _temp2$7(s) {
	return s.topAnchorTurn?.targetId;
}
function _temp3$5(s) {
	return s.message.id;
}
function _temp4$4(s) {
	return s.message.id;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/message/MessageParts.js
var webDefaultComponents = {
	...defaultComponents$1,
	Text: () => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
		style: { whiteSpace: "pre-line" },
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePartPrimitiveText, {}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePartPrimitiveInProgress, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
			style: { fontFamily: "revert" },
			children: " ●"
		}) })]
	}),
	Image: () => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePartPrimitiveImage, {})
};
/**
* Renders the parts of a message with web-specific default components.
*/
var MessagePrimitiveParts = (props) => {
	const $ = c(10);
	if ("children" in props) {
		let t0;
		if ($[0] !== props.children) {
			t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitiveParts$1, { children: props.children });
			$[0] = props.children;
			$[1] = t0;
		} else t0 = $[1];
		return t0;
	}
	let components;
	let rest;
	if ($[2] !== props) {
		({components, ...rest} = props);
		$[2] = props;
		$[3] = components;
		$[4] = rest;
	} else {
		components = $[3];
		rest = $[4];
	}
	let t0;
	if ($[5] !== components) {
		t0 = components ? {
			Text: components.Text ?? webDefaultComponents.Text,
			Image: components.Image ?? webDefaultComponents.Image,
			Reasoning: components.Reasoning ?? defaultComponents$1.Reasoning,
			Source: components.Source ?? defaultComponents$1.Source,
			File: components.File ?? defaultComponents$1.File,
			Unstable_Audio: components.Unstable_Audio ?? defaultComponents$1.Unstable_Audio,
			..."ChainOfThought" in components ? { ChainOfThought: components.ChainOfThought } : {
				tools: components.tools,
				data: components.data,
				ToolGroup: components.ToolGroup ?? defaultComponents$1.ToolGroup,
				ReasoningGroup: components.ReasoningGroup ?? defaultComponents$1.ReasoningGroup
			},
			Empty: components.Empty,
			Quote: components.Quote,
			generativeUI: components.generativeUI
		} : webDefaultComponents;
		$[5] = components;
		$[6] = t0;
	} else t0 = $[6];
	const t1 = t0;
	let t2;
	if ($[7] !== rest || $[8] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitiveParts$1, {
			components: t1,
			...rest
		});
		$[7] = rest;
		$[8] = t1;
		$[9] = t2;
	} else t2 = $[9];
	return t2;
};
MessagePrimitiveParts.displayName = "MessagePrimitive.Parts";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/message/MessageError.js
var MessagePrimitiveError = (t0) => {
	const { children } = t0;
	return useMessageError() !== void 0 ? children : null;
};
MessagePrimitiveError.displayName = "MessagePrimitive.Error";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/message/MessagePartsGrouped.js
/**
* Groups message parts by their parent ID.
* Parts without a parent ID appear in their chronological position as individual groups.
* Parts with the same parent ID are grouped together at the position of their first occurrence.
*/
var groupMessagePartsByParentId = (parts) => {
	const groupMap = /* @__PURE__ */ new Map();
	for (let i = 0; i < parts.length; i++) {
		const groupId = parts[i]?.parentId ?? `__ungrouped_${i}`;
		const indices = groupMap.get(groupId) ?? [];
		indices.push(i);
		groupMap.set(groupId, indices);
	}
	const groups = [];
	for (const [groupId, indices] of groupMap) {
		const groupKey = groupId.startsWith("__ungrouped_") ? void 0 : groupId;
		groups.push({
			groupKey,
			indices
		});
	}
	return groups;
};
var useMessagePartsGrouped = (groupingFunction) => {
	const $ = c(4);
	const parts = useAuiState(_temp$19);
	let t0;
	bb0: {
		if (parts.length === 0) {
			let t1;
			if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
				t1 = [];
				$[0] = t1;
			} else t1 = $[0];
			t0 = t1;
			break bb0;
		}
		let t1;
		if ($[1] !== groupingFunction || $[2] !== parts) {
			t1 = groupingFunction(parts);
			$[1] = groupingFunction;
			$[2] = parts;
			$[3] = t1;
		} else t1 = $[3];
		t0 = t1;
	}
	return t0;
};
var ToolUIDisplay = (t0) => {
	const $ = c(9);
	let Fallback;
	let props;
	if ($[0] !== t0) {
		({Fallback, ...props} = t0);
		$[0] = t0;
		$[1] = Fallback;
		$[2] = props;
	} else {
		Fallback = $[1];
		props = $[2];
	}
	let t1;
	if ($[3] !== Fallback || $[4] !== props.toolName) {
		t1 = (s) => {
			const Render = s.tools.tools[props.toolName] ?? Fallback;
			if (Array.isArray(Render)) return Render[0] ?? Fallback;
			return Render;
		};
		$[3] = Fallback;
		$[4] = props.toolName;
		$[5] = t1;
	} else t1 = $[5];
	const Render_0 = useAuiState(t1);
	if (!Render_0) return null;
	let t2;
	if ($[6] !== Render_0 || $[7] !== props) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Render_0, { ...props });
		$[6] = Render_0;
		$[7] = props;
		$[8] = t2;
	} else t2 = $[8];
	return t2;
};
var DataUIDisplay = (t0) => {
	const $ = c(9);
	let Fallback;
	let props;
	if ($[0] !== t0) {
		({Fallback, ...props} = t0);
		$[0] = t0;
		$[1] = Fallback;
		$[2] = props;
	} else {
		Fallback = $[1];
		props = $[2];
	}
	let t1;
	if ($[3] !== Fallback || $[4] !== props.name) {
		t1 = (s) => {
			const Render = s.dataRenderers.renderers[props.name] ?? Fallback;
			if (Array.isArray(Render)) return Render[0] ?? Fallback;
			return Render;
		};
		$[3] = Fallback;
		$[4] = props.name;
		$[5] = t1;
	} else t1 = $[5];
	const Render_0 = useAuiState(t1);
	if (!Render_0) return null;
	let t2;
	if ($[6] !== Render_0 || $[7] !== props) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Render_0, { ...props });
		$[6] = Render_0;
		$[7] = props;
		$[8] = t2;
	} else t2 = $[8];
	return t2;
};
var defaultComponents = {
	Text: () => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
		style: { whiteSpace: "pre-line" },
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePartPrimitiveText, {}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePartPrimitiveInProgress, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
			style: { fontFamily: "revert" },
			children: " ●"
		}) })]
	}),
	Reasoning: () => null,
	Source: () => null,
	Image: () => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePartPrimitiveImage, {}),
	File: () => null,
	Unstable_Audio: () => null,
	Group: ({ children }) => children
};
var MessagePartComponent = (t0) => {
	const $ = c(43);
	const { components: t1 } = t0;
	let t2;
	if ($[0] !== t1) {
		t2 = t1 === void 0 ? {} : t1;
		$[0] = t1;
		$[1] = t2;
	} else t2 = $[1];
	const { Text: t3, Reasoning: t4, Image: t5, Source: t6, File: t7, Unstable_Audio: t8, tools: t9, data } = t2;
	const Text = t3 === void 0 ? defaultComponents.Text : t3;
	const Reasoning = t4 === void 0 ? defaultComponents.Reasoning : t4;
	const Image = t5 === void 0 ? defaultComponents.Image : t5;
	const Source = t6 === void 0 ? defaultComponents.Source : t6;
	const File = t7 === void 0 ? defaultComponents.File : t7;
	const Audio = t8 === void 0 ? defaultComponents.Unstable_Audio : t8;
	let t10;
	if ($[2] !== t9) {
		t10 = t9 === void 0 ? {} : t9;
		$[2] = t9;
		$[3] = t10;
	} else t10 = $[3];
	const tools = t10;
	const aui = useAui();
	const part = useAuiState(_temp2$6);
	const type = part.type;
	if (type === "tool-call") {
		let t11;
		if ($[4] !== aui) {
			t11 = aui.part();
			$[4] = aui;
			$[5] = t11;
		} else t11 = $[5];
		const addResult = t11.addToolResult;
		let t12;
		if ($[6] !== aui) {
			t12 = aui.part();
			$[6] = aui;
			$[7] = t12;
		} else t12 = $[7];
		const resume = t12.resumeToolCall;
		let t13;
		if ($[8] !== aui) {
			t13 = aui.part();
			$[8] = aui;
			$[9] = t13;
		} else t13 = $[9];
		const respondToApproval = t13.respondToToolApproval;
		if ("Override" in tools) {
			let t14;
			if ($[10] !== addResult || $[11] !== part || $[12] !== respondToApproval || $[13] !== resume || $[14] !== tools.Override) {
				t14 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(tools.Override, {
					...part,
					addResult,
					resume,
					respondToApproval
				});
				$[10] = addResult;
				$[11] = part;
				$[12] = respondToApproval;
				$[13] = resume;
				$[14] = tools.Override;
				$[15] = t14;
			} else t14 = $[15];
			return t14;
		}
		const Tool = tools.by_name?.[part.toolName] ?? tools.Fallback;
		let t14;
		if ($[16] !== Tool || $[17] !== addResult || $[18] !== part || $[19] !== respondToApproval || $[20] !== resume) {
			t14 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ToolUIDisplay, {
				...part,
				Fallback: Tool,
				addResult,
				resume,
				respondToApproval
			});
			$[16] = Tool;
			$[17] = addResult;
			$[18] = part;
			$[19] = respondToApproval;
			$[20] = resume;
			$[21] = t14;
		} else t14 = $[21];
		return t14;
	}
	if (part.status?.type === "requires-action") throw new Error("Encountered unexpected requires-action status");
	switch (type) {
		case "text": {
			let t11;
			if ($[22] !== Text || $[23] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Text, { ...part });
				$[22] = Text;
				$[23] = part;
				$[24] = t11;
			} else t11 = $[24];
			return t11;
		}
		case "reasoning": {
			let t11;
			if ($[25] !== Reasoning || $[26] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Reasoning, { ...part });
				$[25] = Reasoning;
				$[26] = part;
				$[27] = t11;
			} else t11 = $[27];
			return t11;
		}
		case "source": {
			let t11;
			if ($[28] !== Source || $[29] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Source, { ...part });
				$[28] = Source;
				$[29] = part;
				$[30] = t11;
			} else t11 = $[30];
			return t11;
		}
		case "image": {
			let t11;
			if ($[31] !== Image || $[32] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Image, { ...part });
				$[31] = Image;
				$[32] = part;
				$[33] = t11;
			} else t11 = $[33];
			return t11;
		}
		case "file": {
			let t11;
			if ($[34] !== File || $[35] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(File, { ...part });
				$[34] = File;
				$[35] = part;
				$[36] = t11;
			} else t11 = $[36];
			return t11;
		}
		case "audio": {
			let t11;
			if ($[37] !== Audio || $[38] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Audio, { ...part });
				$[37] = Audio;
				$[38] = part;
				$[39] = t11;
			} else t11 = $[39];
			return t11;
		}
		case "data": {
			const Data = data?.by_name?.[part.name] ?? data?.Fallback;
			let t11;
			if ($[40] !== Data || $[41] !== part) {
				t11 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DataUIDisplay, {
					...part,
					Fallback: Data
				});
				$[40] = Data;
				$[41] = part;
				$[42] = t11;
			} else t11 = $[42];
			return t11;
		}
		default:
			console.warn(`Unknown message part type: ${type}`);
			return null;
	}
};
var MessagePartImpl = (t0) => {
	const $ = c(5);
	const { partIndex, components } = t0;
	let t1;
	if ($[0] !== components) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePartComponent, { components });
		$[0] = components;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== partIndex || $[3] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(PartByIndexProvider, {
			index: partIndex,
			children: t1
		});
		$[2] = partIndex;
		$[3] = t1;
		$[4] = t2;
	} else t2 = $[4];
	return t2;
};
var MessagePart = (0, react_shim_exports.memo)(MessagePartImpl, (prev, next) => prev.partIndex === next.partIndex && prev.components?.Text === next.components?.Text && prev.components?.Reasoning === next.components?.Reasoning && prev.components?.Source === next.components?.Source && prev.components?.Image === next.components?.Image && prev.components?.File === next.components?.File && prev.components?.Unstable_Audio === next.components?.Unstable_Audio && prev.components?.tools === next.components?.tools && prev.components?.data === next.components?.data && prev.components?.Group === next.components?.Group);
var EmptyPartFallback = (t0) => {
	const $ = c(6);
	const { status, component: Component } = t0;
	const t1 = status.type === "running";
	let t2;
	if ($[0] !== Component || $[1] !== status) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Component, {
			type: "text",
			text: "",
			status
		});
		$[0] = Component;
		$[1] = status;
		$[2] = t2;
	} else t2 = $[2];
	let t3;
	if ($[3] !== t1 || $[4] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(TextMessagePartProvider, {
			text: "",
			isRunning: t1,
			children: t2
		});
		$[3] = t1;
		$[4] = t2;
		$[5] = t3;
	} else t3 = $[5];
	return t3;
};
var COMPLETE_STATUS = Object.freeze({ type: "complete" });
var EmptyPartsImpl = (t0) => {
	const $ = c(6);
	const { components } = t0;
	const status = useAuiState(_temp3$4);
	if (components?.Empty) {
		let t1;
		if ($[0] !== components.Empty || $[1] !== status) {
			t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(components.Empty, { status });
			$[0] = components.Empty;
			$[1] = status;
			$[2] = t1;
		} else t1 = $[2];
		return t1;
	}
	const t1 = components?.Text ?? defaultComponents.Text;
	let t2;
	if ($[3] !== status || $[4] !== t1) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(EmptyPartFallback, {
			status,
			component: t1
		});
		$[3] = status;
		$[4] = t1;
		$[5] = t2;
	} else t2 = $[5];
	return t2;
};
var EmptyParts = (0, react_shim_exports.memo)(EmptyPartsImpl, (prev, next) => prev.components?.Empty === next.components?.Empty && prev.components?.Text === next.components?.Text);
/**
* Renders the parts of a message grouped by a custom grouping function.
*
* This component allows you to group message parts based on any criteria you define.
* The grouping function receives all message parts and returns an array of groups,
* where each group has a key and an array of part indices.
*
* @deprecated Prefer `<MessagePrimitive.GroupedParts>` for adjacent
* grouping — it dispatches all rendering through one `switch (part.type)`
* and supports nested group paths. Keep this primitive only for
* non-adjacent clustering (e.g., gathering parts with the same parent-id
* across the message).
*
* @example
* ```tsx
* // Group by parent ID (default behavior)
* <MessagePrimitive.Unstable_PartsGrouped
*   components={{
*     Text: ({ text }) => <p className="message-text">{text}</p>,
*     Image: ({ image }) => <img src={image} alt="Message image" />,
*     Group: ({ groupKey, indices, children }) => {
*       if (!groupKey) return <>{children}</>;
*       return (
*         <div className="parent-group border rounded p-4">
*           <h4>Parent ID: {groupKey}</h4>
*           {children}
*         </div>
*       );
*     }
*   }}
* />
* ```
*/
var MessagePrimitiveUnstable_PartsGrouped = (t0) => {
	const $ = c(9);
	const { groupingFunction, components } = t0;
	const contentLength = useAuiState(_temp4$3);
	const messageGroups = useMessagePartsGrouped(groupingFunction);
	let t1;
	bb0: {
		if (contentLength === 0) {
			let t2;
			if ($[0] !== components) {
				t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(EmptyParts, { components });
				$[0] = components;
				$[1] = t2;
			} else t2 = $[1];
			t1 = t2;
			break bb0;
		}
		let t2;
		if ($[2] !== components || $[3] !== messageGroups) {
			let t3;
			if ($[5] !== components) {
				t3 = (group, groupIndex) => {
					return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(components?.Group ?? defaultComponents.Group, {
						groupKey: group.groupKey,
						indices: group.indices,
						children: group.indices.map((partIndex) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePart, {
							partIndex,
							components
						}, partIndex))
					}, `group-${groupIndex}-${group.groupKey ?? "ungrouped"}`);
				};
				$[5] = components;
				$[6] = t3;
			} else t3 = $[6];
			t2 = messageGroups.map(t3);
			$[2] = components;
			$[3] = messageGroups;
			$[4] = t2;
		} else t2 = $[4];
		t1 = t2;
	}
	const partsElements = t1;
	let t2;
	if ($[7] !== partsElements) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: partsElements });
		$[7] = partsElements;
		$[8] = t2;
	} else t2 = $[8];
	return t2;
};
MessagePrimitiveUnstable_PartsGrouped.displayName = "MessagePrimitive.Unstable_PartsGrouped";
/**
* Renders the parts of a message grouped by their parent ID.
* This is a convenience wrapper around Unstable_PartsGrouped with parent ID grouping.
*
* @deprecated Use MessagePrimitive.Unstable_PartsGrouped instead for more flexibility
*/
var MessagePrimitiveUnstable_PartsGroupedByParentId = (t0) => {
	const $ = c(6);
	let components;
	let props;
	if ($[0] !== t0) {
		({components, ...props} = t0);
		$[0] = t0;
		$[1] = components;
		$[2] = props;
	} else {
		components = $[1];
		props = $[2];
	}
	let t1;
	if ($[3] !== components || $[4] !== props) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessagePrimitiveUnstable_PartsGrouped, {
			...props,
			components,
			groupingFunction: groupMessagePartsByParentId
		});
		$[3] = components;
		$[4] = props;
		$[5] = t1;
	} else t1 = $[5];
	return t1;
};
MessagePrimitiveUnstable_PartsGroupedByParentId.displayName = "MessagePrimitive.Unstable_PartsGroupedByParentId";
function _temp$19(s) {
	return s.message.parts;
}
function _temp2$6(s) {
	return s.part;
}
function _temp3$4(s) {
	return s.message.status ?? COMPLETE_STATUS;
}
function _temp4$3(s) {
	return s.message.parts.length;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/message.js
var message_exports = /* @__PURE__ */ __exportAll({
	AttachmentByIndex: () => MessagePrimitiveAttachmentByIndex,
	Attachments: () => MessagePrimitiveAttachments,
	Content: () => MessagePrimitiveParts,
	Error: () => MessagePrimitiveError,
	GenerativeUI: () => MessagePrimitiveGenerativeUI,
	GroupedParts: () => MessagePrimitiveGroupedParts,
	If: () => MessagePrimitiveIf,
	PartByIndex: () => MessagePrimitivePartByIndex,
	Parts: () => MessagePrimitiveParts,
	Quote: () => MessagePrimitiveQuote,
	Root: () => MessagePrimitiveRoot,
	Unstable_PartsGrouped: () => MessagePrimitiveUnstable_PartsGrouped,
	Unstable_PartsGroupedByParentId: () => MessagePrimitiveUnstable_PartsGroupedByParentId
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/utils/hooks/useOnResizeContent.js
var useOnResizeContent = (callback) => {
	const $ = c(2);
	const callbackRef = useCallbackRef(callback);
	let t0;
	if ($[0] !== callbackRef) {
		t0 = (el) => {
			const resizeObserver = new ResizeObserver(() => {
				callbackRef();
			});
			const mutationObserver = new MutationObserver((mutations) => {
				if (mutations.some(_temp$18)) callbackRef();
			});
			resizeObserver.observe(el);
			mutationObserver.observe(el, {
				childList: true,
				subtree: true,
				attributes: true,
				characterData: true
			});
			return () => {
				resizeObserver.disconnect();
				mutationObserver.disconnect();
			};
		};
		$[0] = callbackRef;
		$[1] = t0;
	} else t0 = $[1];
	return useManagedRef(t0);
};
function _temp$18(m) {
	return m.type !== "attributes" || m.attributeName !== "style";
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/useThreadViewportAutoScroll.js
var useThreadViewportAutoScroll = ({ autoScroll, scrollToBottomOnRunStart = true, scrollToBottomOnInitialize = true, scrollToBottomOnThreadSwitch = true }) => {
	const divRef = useRef(null);
	const hasMessages = useAuiState((s) => s.thread.messages.length > 0);
	const initializeScrollRequestedRef = useRef(false);
	const scheduledFrameRef = useRef(null);
	const threadViewportStore = useThreadViewportStore();
	if (autoScroll === void 0) autoScroll = threadViewportStore.getState().turnAnchor !== "top";
	const lastScrollTop = useRef(0);
	const lastScrollHeight = useRef(0);
	const lastObservedScrollHeight = useRef(0);
	const lastObservedClientHeight = useRef(0);
	const scrollingToBottomBehaviorRef = useRef(null);
	const scrollToBottom = useCallback((behavior) => {
		const div = divRef.current;
		if (!div) return;
		scrollingToBottomBehaviorRef.current = behavior;
		div.scrollTo({
			top: div.scrollHeight,
			behavior
		});
	}, []);
	const scheduleScrollToBottom = useCallback((behavior_0) => {
		scrollingToBottomBehaviorRef.current = behavior_0;
		if (scheduledFrameRef.current !== null) cancelAnimationFrame(scheduledFrameRef.current);
		scheduledFrameRef.current = requestAnimationFrame(() => {
			scheduledFrameRef.current = null;
			scrollToBottom(behavior_0);
		});
	}, [scrollToBottom]);
	useLayoutEffect$1(() => () => {
		if (scheduledFrameRef.current !== null) cancelAnimationFrame(scheduledFrameRef.current);
	}, []);
	const hasActiveTopAnchor = useCallback(() => {
		const state = threadViewportStore.getState();
		return state.turnAnchor === "top" && state.element.viewport === divRef.current && state.element.anchor !== null;
	}, [threadViewportStore]);
	const handleScroll = () => {
		const div_0 = divRef.current;
		if (!div_0) return;
		const isAtBottom = threadViewportStore.getState().isAtBottom;
		const newIsAtBottom = Math.abs(div_0.scrollHeight - div_0.scrollTop - div_0.clientHeight) <= 1 || div_0.scrollHeight <= div_0.clientHeight;
		if (!newIsAtBottom && lastScrollTop.current < div_0.scrollTop) {} else {
			if (newIsAtBottom) {
				if (div_0.scrollHeight > div_0.clientHeight + 1) scrollingToBottomBehaviorRef.current = null;
			} else if (lastScrollTop.current > div_0.scrollTop && lastScrollHeight.current === div_0.scrollHeight) scrollingToBottomBehaviorRef.current = null;
			if ((newIsAtBottom || scrollingToBottomBehaviorRef.current === null) && newIsAtBottom !== isAtBottom) writableStore(threadViewportStore).setState({ isAtBottom: newIsAtBottom });
		}
		lastScrollTop.current = div_0.scrollTop;
		lastScrollHeight.current = div_0.scrollHeight;
	};
	const resizeRef = useOnResizeContent(() => {
		const div_1 = divRef.current;
		if (!div_1) return;
		const { scrollHeight, clientHeight } = div_1;
		if (scrollHeight === lastObservedScrollHeight.current && clientHeight === lastObservedClientHeight.current) return;
		lastObservedScrollHeight.current = scrollHeight;
		lastObservedClientHeight.current = clientHeight;
		const scrollBehavior = scrollingToBottomBehaviorRef.current;
		if (scrollBehavior && hasActiveTopAnchor()) scrollingToBottomBehaviorRef.current = null;
		else if (scrollBehavior) scrollToBottom(scrollBehavior);
		else if (autoScroll && threadViewportStore.getState().isAtBottom) scrollToBottom("instant");
		handleScroll();
	});
	const scrollRef = useManagedRef((el) => {
		const cancelPendingScrollToBottom = () => {
			scrollingToBottomBehaviorRef.current = null;
		};
		el.addEventListener("scroll", handleScroll);
		el.addEventListener("pointerdown", cancelPendingScrollToBottom);
		return () => {
			el.removeEventListener("scroll", handleScroll);
			el.removeEventListener("pointerdown", cancelPendingScrollToBottom);
		};
	});
	useLayoutEffect$1(() => {
		if (!scrollToBottomOnInitialize) return;
		if (!hasMessages) {
			initializeScrollRequestedRef.current = false;
			return;
		}
		if (initializeScrollRequestedRef.current) return;
		initializeScrollRequestedRef.current = true;
		if (scrollingToBottomBehaviorRef.current !== null) return;
		scheduleScrollToBottom("instant");
	}, [
		hasMessages,
		scheduleScrollToBottom,
		scrollToBottomOnInitialize
	]);
	useOnScrollToBottom(({ behavior: behavior_1 }) => {
		scrollToBottom(behavior_1);
	});
	useAuiEvent("thread.runStart", () => {
		if (!scrollToBottomOnRunStart) return;
		if (threadViewportStore.getState().turnAnchor === "top") return;
		scheduleScrollToBottom("auto");
	});
	useAuiEvent("threadListItem.switchedTo", () => {
		if (!scrollToBottomOnThreadSwitch) return;
		scheduleScrollToBottom("instant");
	});
	return useComposedRefs(resizeRef, scrollRef, divRef);
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/ThreadRoot.js
/**
* The root container component for a thread.
*
* This component serves as the foundational wrapper for all thread-related components.
* It provides the basic structure and context needed for thread functionality.
*
* @example
* ```tsx
* <ThreadPrimitive.Root>
*   <ThreadPrimitive.Viewport>
*     <ThreadPrimitive.Messages>
*       {() => <MyMessage />}
*     </ThreadPrimitive.Messages>
*   </ThreadPrimitive.Viewport>
* </ThreadPrimitive.Root>
* ```
*/
var ThreadPrimitiveRoot = (0, react_shim_exports.forwardRef)((props, ref) => {
	const $ = c(3);
	let t0;
	if ($[0] !== props || $[1] !== ref) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			...props,
			ref
		});
		$[0] = props;
		$[1] = ref;
		$[2] = t0;
	} else t0 = $[2];
	return t0;
});
ThreadPrimitiveRoot.displayName = "ThreadPrimitive.Root";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/ThreadEmpty.js
/**
* @deprecated Use `<AuiIf condition={(s) => s.thread.isEmpty} />` instead.
*/
var ThreadPrimitiveEmpty = (t0) => {
	const { children } = t0;
	return useAuiState(_temp$17) ? children : null;
};
ThreadPrimitiveEmpty.displayName = "ThreadPrimitive.Empty";
function _temp$17(s) {
	return s.thread.isEmpty;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/ThreadIf.js
var useThreadIf = (props) => {
	const $ = c(4);
	let t0;
	if ($[0] !== props.disabled || $[1] !== props.empty || $[2] !== props.running) {
		t0 = (s) => {
			if (props.empty === true && !s.thread.isEmpty) return false;
			if (props.empty === false && s.thread.isEmpty) return false;
			if (props.running === true && !s.thread.isRunning) return false;
			if (props.running === false && s.thread.isRunning) return false;
			if (props.disabled === true && !s.thread.isDisabled) return false;
			if (props.disabled === false && s.thread.isDisabled) return false;
			return true;
		};
		$[0] = props.disabled;
		$[1] = props.empty;
		$[2] = props.running;
		$[3] = t0;
	} else t0 = $[3];
	return useAuiState(t0);
};
/**
* @deprecated Use `<AuiIf condition={(s) => s.thread...} />` instead.
*/
var ThreadPrimitiveIf = (t0) => {
	const $ = c(3);
	let children;
	let query;
	if ($[0] !== t0) {
		({children, ...query} = t0);
		$[0] = t0;
		$[1] = children;
		$[2] = query;
	} else {
		children = $[1];
		query = $[2];
	}
	return useThreadIf(query) ? children : null;
};
ThreadPrimitiveIf.displayName = "ThreadPrimitive.If";
//#endregion
//#region node_modules/@assistant-ui/react/dist/utils/hooks/useSizeHandle.js
/**
* Hook that creates a ref for tracking element size via a SizeHandle.
* Automatically sets up ResizeObserver and reports height changes.
*
* @param register - Function that returns a SizeHandle (e.g., registerContentInset)
* @param getHeight - Optional function to compute height (defaults to el.offsetHeight)
* @returns A ref callback to attach to the element
*/
var useSizeHandle = (register, getHeight) => {
	const $ = c(3);
	let t0;
	if ($[0] !== getHeight || $[1] !== register) {
		t0 = (el) => {
			if (!register) return;
			const sizeHandle = register();
			const updateHeight = () => {
				const height = getHeight ? getHeight(el) : el.offsetHeight;
				sizeHandle.setHeight(height);
			};
			const ro = new ResizeObserver(updateHeight);
			ro.observe(el);
			updateHeight();
			return () => {
				ro.disconnect();
				sizeHandle.unregister();
			};
		};
		$[0] = getHeight;
		$[1] = register;
		$[2] = t0;
	} else t0 = $[2];
	return useManagedRef(t0);
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/topAnchor/computeTopAnchorSlack.js
var getDocumentOffsetTop = (element) => {
	let top = 0;
	let current = element;
	while (current) {
		top += current.offsetTop;
		current = current.offsetParent;
	}
	return top;
};
var getLayoutOffsetTop = (element, ancestor) => {
	let top = 0;
	let current = element;
	while (current && current !== ancestor) {
		top += current.offsetTop;
		current = current.offsetParent;
	}
	if (current === ancestor) return top;
	return getDocumentOffsetTop(element) - getDocumentOffsetTop(ancestor);
};
/**
* Compute the scroll position that pins the anchor (last user message) to the
* top of the viewport. For tall user messages the anchor is intentionally
* over-scrolled so only `visibleHeight` of it remains visible, leaving room
* for the assistant message below.
*
* Depends only on the anchor's offset within the scroll content; never reads
* `viewport.scrollHeight` (which is volatile while the assistant message
* streams in).
*/
var computeTopAnchorTargetScrollTop = ({ viewport, anchor, tallerThan, visibleHeight }) => {
	const anchorTop = getLayoutOffsetTop(anchor, viewport);
	const anchorHeight = anchor.offsetHeight;
	return anchorTop + Math.max(0, anchorHeight - (anchorHeight <= tallerThan ? anchorHeight : visibleHeight));
};
var computeTopAnchorSlack = ({ scrollHeight, ...targetOptions }) => {
	const { viewport } = targetOptions;
	const targetScrollHeight = computeTopAnchorTargetScrollTop(targetOptions) + viewport.clientHeight;
	return Math.max(0, targetScrollHeight - scrollHeight);
};
var computeTopAnchorReserve = ({ viewport, reserve, ...targetOptions }) => {
	return computeTopAnchorSlack({
		viewport,
		...targetOptions,
		scrollHeight: viewport.scrollHeight - reserve.offsetHeight
	});
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/topAnchor/createReserveObservers.js
var createReserveObservers = (onChange) => {
	const resizeObserver = new ResizeObserver(onChange);
	const mutationObserver = new MutationObserver(onChange);
	let observedViewport = null;
	let observedAnchor = null;
	let observedTarget = null;
	const disconnect = () => {
		resizeObserver.disconnect();
		mutationObserver.disconnect();
		observedViewport = null;
		observedAnchor = null;
		observedTarget = null;
	};
	return {
		target: (viewport, anchor, target) => {
			if (observedViewport === viewport && observedAnchor === anchor && observedTarget === target) return;
			disconnect();
			resizeObserver.observe(viewport);
			resizeObserver.observe(anchor);
			resizeObserver.observe(target);
			mutationObserver.observe(target, {
				childList: true,
				subtree: true,
				characterData: true
			});
			observedViewport = viewport;
			observedAnchor = anchor;
			observedTarget = target;
		},
		disconnect
	};
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/topAnchor/mountTopAnchorReserve.js
var createFrameScheduler = (fn) => {
	let frame = null;
	return {
		schedule: () => {
			if (frame !== null) return;
			frame = requestAnimationFrame(() => {
				frame = null;
				fn();
			});
		},
		cancel: () => {
			if (frame !== null) {
				cancelAnimationFrame(frame);
				frame = null;
			}
		}
	};
};
var mountTopAnchorReserve = (store) => {
	let reserve = null;
	let lastScrolledAnchorId;
	function apply() {
		const state = store.getState();
		const { viewport, anchor, target } = state.element;
		const clamp = state.targetConfig;
		if (state.turnAnchor !== "top" || !viewport || !anchor || !target || !clamp) {
			observers.disconnect();
			if (reserve) {
				setReserveHeight(reserve, 0);
				reserve.remove();
			}
			return;
		}
		reserve ??= createReserveElement();
		if (reserve.parentElement !== target.parentElement || reserve.previousElementSibling !== target) target.after(reserve);
		observers.target(viewport, anchor, target);
		if (setReserveHeight(reserve, computeTopAnchorReserve({
			viewport,
			anchor,
			reserve,
			...clamp
		}))) {
			scheduler.schedule();
			return;
		}
		const anchorId = getAnchorId(anchor);
		if (anchorId !== void 0 && lastScrolledAnchorId === anchorId) return;
		const targetScrollTop = snapScrollTop(computeTopAnchorTargetScrollTop({
			viewport,
			anchor,
			...clamp
		}));
		if (Math.abs(viewport.scrollTop - targetScrollTop) > 1) viewport.scrollTo({
			top: targetScrollTop,
			behavior: "smooth"
		});
		if (anchorId !== void 0) lastScrolledAnchorId = anchorId;
	}
	const scheduler = createFrameScheduler(apply);
	const observers = createReserveObservers(scheduler.schedule);
	scheduler.schedule();
	const unsubscribe = store.subscribe(scheduler.schedule);
	return () => {
		scheduler.cancel();
		unsubscribe();
		observers.disconnect();
		reserve?.remove();
	};
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/topAnchor/useTopAnchorReserve.js
/**
* Mounts the top-turn-anchor reserve element against the active
* `ThreadViewport` store. Call this from inside the scrollable viewport so
* the reserve `<div>` is appended next to the streaming assistant message.
*/
var useTopAnchorReserve = (enabled) => {
	const $ = c(4);
	const threadViewportStore = useThreadViewportStore();
	let t0;
	let t1;
	if ($[0] !== enabled || $[1] !== threadViewportStore) {
		t0 = () => {
			if (!enabled) return;
			return mountTopAnchorReserve(threadViewportStore);
		};
		t1 = [enabled, threadViewportStore];
		$[0] = enabled;
		$[1] = threadViewportStore;
		$[2] = t0;
		$[3] = t1;
	} else {
		t0 = $[2];
		t1 = $[3];
	}
	useLayoutEffect$1(t0, t1);
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/topAnchor/topAnchorTurn.js
var getActiveTopAnchorTurn = ({ isRunning, messages }) => {
	if (!isRunning) return null;
	const target = messages.at(-1);
	const anchor = messages.at(-2);
	if (anchor?.role !== "user" || target?.role !== "assistant") return null;
	return {
		anchorId: anchor.id,
		targetId: target.id
	};
};
var getActiveTopAnchorAnchorId = (options) => getActiveTopAnchorTurn(options)?.anchorId;
var getActiveTopAnchorTargetId = (options) => getActiveTopAnchorTurn(options)?.targetId;
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/ThreadViewport.js
var useViewportSizeRef = () => {
	return useSizeHandle(useThreadViewport(_temp$16), _temp2$5);
};
var useViewportElementRef = () => {
	return useManagedRef(useThreadViewport(_temp3$3));
};
var useTopAnchorTurn = (enabled) => {
	const $ = c(13);
	const threadViewportStore = useThreadViewportStore();
	let t0;
	if ($[0] !== enabled) {
		t0 = (s) => {
			if (!enabled) return;
			return getActiveTopAnchorAnchorId(s.thread);
		};
		$[0] = enabled;
		$[1] = t0;
	} else t0 = $[1];
	const activeAnchorId = useAuiState(t0);
	let t1;
	if ($[2] !== enabled) {
		t1 = (s_0) => {
			if (!enabled) return;
			return getActiveTopAnchorTargetId(s_0.thread);
		};
		$[2] = enabled;
		$[3] = t1;
	} else t1 = $[3];
	const activeTargetId = useAuiState(t1);
	let t2;
	bb0: {
		if (!activeAnchorId || !activeTargetId) {
			t2 = null;
			break bb0;
		}
		let t3;
		if ($[4] !== activeAnchorId || $[5] !== activeTargetId) {
			t3 = {
				anchorId: activeAnchorId,
				targetId: activeTargetId
			};
			$[4] = activeAnchorId;
			$[5] = activeTargetId;
			$[6] = t3;
		} else t3 = $[6];
		t2 = t3;
	}
	const activeTurn = t2;
	let t3;
	let t4;
	if ($[7] !== activeTurn || $[8] !== threadViewportStore) {
		t3 = () => {
			if (!activeTurn) return;
			const state = threadViewportStore.getState();
			const current = state.topAnchorTurn;
			if (current?.anchorId === activeTurn.anchorId && current.targetId === activeTurn.targetId) return;
			state.setTopAnchorTurn(activeTurn);
		};
		t4 = [activeTurn, threadViewportStore];
		$[7] = activeTurn;
		$[8] = threadViewportStore;
		$[9] = t3;
		$[10] = t4;
	} else {
		t3 = $[9];
		t4 = $[10];
	}
	useLayoutEffect$1(t3, t4);
	let t5;
	if ($[11] !== threadViewportStore) {
		t5 = () => {
			threadViewportStore.getState().setTopAnchorTurn(null);
		};
		$[11] = threadViewportStore;
		$[12] = t5;
	} else t5 = $[12];
	const clearTopAnchorTurn = t5;
	useAuiEvent("thread.initialize", clearTopAnchorTurn);
	useAuiEvent("threadListItem.switchedTo", clearTopAnchorTurn);
};
var ThreadPrimitiveViewportScrollable = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(18);
	let autoScroll;
	let children;
	let rest;
	let scrollToBottomOnInitialize;
	let scrollToBottomOnRunStart;
	let scrollToBottomOnThreadSwitch;
	if ($[0] !== t0) {
		({autoScroll, scrollToBottomOnRunStart, scrollToBottomOnInitialize, scrollToBottomOnThreadSwitch, children, ...rest} = t0);
		$[0] = t0;
		$[1] = autoScroll;
		$[2] = children;
		$[3] = rest;
		$[4] = scrollToBottomOnInitialize;
		$[5] = scrollToBottomOnRunStart;
		$[6] = scrollToBottomOnThreadSwitch;
	} else {
		autoScroll = $[1];
		children = $[2];
		rest = $[3];
		scrollToBottomOnInitialize = $[4];
		scrollToBottomOnRunStart = $[5];
		scrollToBottomOnThreadSwitch = $[6];
	}
	let t1;
	if ($[7] !== autoScroll || $[8] !== scrollToBottomOnInitialize || $[9] !== scrollToBottomOnRunStart || $[10] !== scrollToBottomOnThreadSwitch) {
		t1 = {
			autoScroll,
			scrollToBottomOnRunStart,
			scrollToBottomOnInitialize,
			scrollToBottomOnThreadSwitch
		};
		$[7] = autoScroll;
		$[8] = scrollToBottomOnInitialize;
		$[9] = scrollToBottomOnRunStart;
		$[10] = scrollToBottomOnThreadSwitch;
		$[11] = t1;
	} else t1 = $[11];
	const autoScrollRef = useThreadViewportAutoScroll(t1);
	const viewportSizeRef = useViewportSizeRef();
	const viewportElementRef = useViewportElementRef();
	const threadViewportStore = useThreadViewportStore();
	let t2;
	if ($[12] !== threadViewportStore) {
		t2 = threadViewportStore.getState();
		$[12] = threadViewportStore;
		$[13] = t2;
	} else t2 = $[13];
	const topAnchorEnabled = t2.turnAnchor === "top";
	useTopAnchorTurn(topAnchorEnabled);
	useTopAnchorReserve(topAnchorEnabled);
	const ref = useComposedRefs(forwardedRef, autoScrollRef, viewportSizeRef, viewportElementRef);
	let t3;
	if ($[14] !== children || $[15] !== ref || $[16] !== rest) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			...rest,
			ref,
			children
		});
		$[14] = children;
		$[15] = ref;
		$[16] = rest;
		$[17] = t3;
	} else t3 = $[17];
	return t3;
});
ThreadPrimitiveViewportScrollable.displayName = "ThreadPrimitive.ViewportScrollable";
/**
* A scrollable viewport container for thread messages.
*
* This component provides a scrollable area for displaying thread messages with
* automatic scrolling capabilities. It manages the viewport state and provides
* context for child components to access viewport-related functionality.
*
* @example
* ```tsx
* <ThreadPrimitive.Viewport turnAnchor="top">
*   <ThreadPrimitive.Messages>
*     {() => <MyMessage />}
*   </ThreadPrimitive.Messages>
* </ThreadPrimitive.Viewport>
* ```
*/
var ThreadPrimitiveViewport = (0, react_shim_exports.forwardRef)((t0, ref) => {
	const $ = c(13);
	let props;
	let topAnchorMessageClamp;
	let turnAnchor;
	if ($[0] !== t0) {
		({turnAnchor, topAnchorMessageClamp, ...props} = t0);
		$[0] = t0;
		$[1] = props;
		$[2] = topAnchorMessageClamp;
		$[3] = turnAnchor;
	} else {
		props = $[1];
		topAnchorMessageClamp = $[2];
		turnAnchor = $[3];
	}
	let t1;
	if ($[4] !== topAnchorMessageClamp || $[5] !== turnAnchor) {
		t1 = {
			turnAnchor,
			topAnchorMessageClamp
		};
		$[4] = topAnchorMessageClamp;
		$[5] = turnAnchor;
		$[6] = t1;
	} else t1 = $[6];
	let t2;
	if ($[7] !== props || $[8] !== ref) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadPrimitiveViewportScrollable, {
			...props,
			ref
		});
		$[7] = props;
		$[8] = ref;
		$[9] = t2;
	} else t2 = $[9];
	let t3;
	if ($[10] !== t1 || $[11] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadPrimitiveViewportProvider, {
			options: t1,
			children: t2
		});
		$[10] = t1;
		$[11] = t2;
		$[12] = t3;
	} else t3 = $[12];
	return t3;
});
ThreadPrimitiveViewport.displayName = "ThreadPrimitive.Viewport";
function _temp$16(s) {
	return s.registerViewport;
}
function _temp2$5(el) {
	return el.clientHeight;
}
function _temp3$3(s) {
	return s.registerViewportElement;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/ThreadViewportFooter.js
/**
* A footer container that measures its height for scroll calculations.
*
* This component measures its height and provides it to the viewport context
* so the auto-scroll system can account for any sticky footer overlapping the
* message list.
*
* Multiple ViewportFooter components can be used - their heights are summed.
*
* Typically used with `className="sticky bottom-0"` to keep the footer
* visible at the bottom of the viewport while scrolling.
*
* @example
* ```tsx
* <ThreadPrimitive.Viewport>
*   <ThreadPrimitive.Messages>
*     {() => <MyMessage />}
*   </ThreadPrimitive.Messages>
*   <ThreadPrimitive.ViewportFooter className="sticky bottom-0">
*     <Composer />
*   </ThreadPrimitive.ViewportFooter>
* </ThreadPrimitive.Viewport>
* ```
*/
var ThreadPrimitiveViewportFooter = (0, react_shim_exports.forwardRef)((props, forwardedRef) => {
	const $ = c(3);
	const ref = useComposedRefs(forwardedRef, useSizeHandle(useThreadViewport(_temp$15), _temp2$4));
	let t0;
	if ($[0] !== props || $[1] !== ref) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			...props,
			ref
		});
		$[0] = props;
		$[1] = ref;
		$[2] = t0;
	} else t0 = $[2];
	return t0;
});
ThreadPrimitiveViewportFooter.displayName = "ThreadPrimitive.ViewportFooter";
function _temp$15(s) {
	return s.registerContentInset;
}
function _temp2$4(el) {
	const marginTop = parseFloat(getComputedStyle(el).marginTop) || 0;
	return el.offsetHeight + marginTop;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/ThreadScrollToBottom.js
var useThreadScrollToBottom = (t0) => {
	const $ = c(5);
	let t1;
	if ($[0] !== t0) {
		t1 = t0 === void 0 ? {} : t0;
		$[0] = t0;
		$[1] = t1;
	} else t1 = $[1];
	const { behavior } = t1;
	const isAtBottom = useThreadViewport(_temp$14);
	const threadViewportStore = useThreadViewportStore();
	let t2;
	if ($[2] !== behavior || $[3] !== threadViewportStore) {
		t2 = () => {
			threadViewportStore.getState().scrollToBottom({ behavior });
		};
		$[2] = behavior;
		$[3] = threadViewportStore;
		$[4] = t2;
	} else t2 = $[4];
	const handleScrollToBottom = t2;
	if (isAtBottom) return null;
	return handleScrollToBottom;
};
var ThreadPrimitiveScrollToBottom = createActionButton("ThreadPrimitive.ScrollToBottom", useThreadScrollToBottom, ["behavior"]);
function _temp$14(s) {
	return s.isAtBottom;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread/ThreadSuggestion.js
var useThreadSuggestion = (t0) => {
	const $ = c(4);
	const { prompt, send, clearComposer, autoSend } = t0;
	const resolvedSend = send ?? autoSend ?? false;
	let t1;
	if ($[0] !== clearComposer || $[1] !== prompt || $[2] !== resolvedSend) {
		t1 = {
			prompt,
			send: resolvedSend,
			clearComposer
		};
		$[0] = clearComposer;
		$[1] = prompt;
		$[2] = resolvedSend;
		$[3] = t1;
	} else t1 = $[3];
	const { disabled, trigger } = useSuggestionTrigger$1(t1);
	if (disabled) return null;
	return trigger;
};
var ThreadPrimitiveSuggestion = createActionButton("ThreadPrimitive.Suggestion", useThreadSuggestion, [
	"prompt",
	"send",
	"clearComposer",
	"autoSend",
	"method"
]);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/thread.js
var thread_exports = /* @__PURE__ */ __exportAll({
	Empty: () => ThreadPrimitiveEmpty,
	If: () => ThreadPrimitiveIf,
	MessageByIndex: () => ThreadPrimitiveMessageByIndex,
	Messages: () => ThreadPrimitiveMessages,
	Root: () => ThreadPrimitiveRoot,
	ScrollToBottom: () => ThreadPrimitiveScrollToBottom,
	Suggestion: () => ThreadPrimitiveSuggestion,
	SuggestionByIndex: () => ThreadPrimitiveSuggestionByIndex,
	Suggestions: () => ThreadPrimitiveSuggestions,
	Viewport: () => ThreadPrimitiveViewport,
	ViewportFooter: () => ThreadPrimitiveViewportFooter,
	ViewportProvider: () => ThreadPrimitiveViewportProvider
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/suggestion/SuggestionTitle.js
/**
* Renders the title of the suggestion.
*
* @example
* ```tsx
* <SuggestionPrimitive.Title />
* ```
*/
var SuggestionPrimitiveTitle = (0, react_shim_exports.forwardRef)((props, ref) => {
	const $ = c(4);
	const title = useAuiState(_temp$13);
	const t0 = props.children ?? title;
	let t1;
	if ($[0] !== props || $[1] !== ref || $[2] !== t0) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.span, {
			...props,
			ref,
			children: t0
		});
		$[0] = props;
		$[1] = ref;
		$[2] = t0;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
});
SuggestionPrimitiveTitle.displayName = "SuggestionPrimitive.Title";
function _temp$13(s) {
	return s.suggestion.title;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/suggestion/SuggestionDescription.js
/**
* Renders the description/label of the suggestion.
*
* @example
* ```tsx
* <SuggestionPrimitive.Description />
* ```
*/
var SuggestionPrimitiveDescription = (0, react_shim_exports.forwardRef)((props, ref) => {
	const $ = c(4);
	const label = useAuiState(_temp$12);
	const t0 = props.children ?? label;
	let t1;
	if ($[0] !== props || $[1] !== ref || $[2] !== t0) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.span, {
			...props,
			ref,
			children: t0
		});
		$[0] = props;
		$[1] = ref;
		$[2] = t0;
		$[3] = t1;
	} else t1 = $[3];
	return t1;
});
SuggestionPrimitiveDescription.displayName = "SuggestionPrimitive.Description";
function _temp$12(s) {
	return s.suggestion.label;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/suggestion/SuggestionTrigger.js
var useSuggestionTrigger = (t0) => {
	const $ = c(5);
	const { send, clearComposer: t1 } = t0;
	const clearComposer = t1 === void 0 ? true : t1;
	const aui = useAui();
	const disabled = useAuiState(_temp$11);
	const prompt = useAuiState(_temp2$3);
	const resolvedSend = send ?? false;
	let t2;
	if ($[0] !== aui || $[1] !== clearComposer || $[2] !== prompt || $[3] !== resolvedSend) {
		t2 = () => {
			const isRunning = aui.thread().getState().isRunning;
			if (resolvedSend && !isRunning) {
				aui.thread().append({
					content: [{
						type: "text",
						text: prompt
					}],
					runConfig: aui.composer().getState().runConfig
				});
				if (clearComposer) aui.composer().setText("");
			} else if (clearComposer) aui.composer().setText(prompt);
			else {
				const currentText = aui.composer().getState().text;
				aui.composer().setText(currentText.trim() ? `${currentText} ${prompt}` : prompt);
			}
		};
		$[0] = aui;
		$[1] = clearComposer;
		$[2] = prompt;
		$[3] = resolvedSend;
		$[4] = t2;
	} else t2 = $[4];
	const callback = t2;
	if (disabled) return null;
	return callback;
};
/**
* A button that triggers the suggestion action (send or insert into composer).
*
* @example
* ```tsx
* <SuggestionPrimitive.Trigger send>
*   Click me
* </SuggestionPrimitive.Trigger>
* ```
*/
var SuggestionPrimitiveTrigger = createActionButton("SuggestionPrimitive.Trigger", useSuggestionTrigger, ["send", "clearComposer"]);
function _temp$11(s) {
	return s.thread.isDisabled;
}
function _temp2$3(s_0) {
	return s_0.suggestion.prompt;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/suggestion.js
var suggestion_exports = /* @__PURE__ */ __exportAll({
	Description: () => SuggestionPrimitiveDescription,
	Title: () => SuggestionPrimitiveTitle,
	Trigger: () => SuggestionPrimitiveTrigger
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadList/ThreadListNew.js
var ThreadListPrimitiveNew = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(15);
	let disabled;
	let onClick;
	let props;
	if ($[0] !== t0) {
		({onClick, disabled, ...props} = t0);
		$[0] = t0;
		$[1] = disabled;
		$[2] = onClick;
		$[3] = props;
	} else {
		disabled = $[1];
		onClick = $[2];
		props = $[3];
	}
	const isMain = useAuiState(_temp$10);
	const { switchToNewThread } = useThreadListNew();
	let t1;
	if ($[4] !== isMain) {
		t1 = isMain ? {
			"data-active": "true",
			"aria-current": "true"
		} : null;
		$[4] = isMain;
		$[5] = t1;
	} else t1 = $[5];
	let t2;
	if ($[6] !== onClick || $[7] !== switchToNewThread) {
		t2 = composeEventHandlers(onClick, switchToNewThread);
		$[6] = onClick;
		$[7] = switchToNewThread;
		$[8] = t2;
	} else t2 = $[8];
	let t3;
	if ($[9] !== disabled || $[10] !== forwardedRef || $[11] !== props || $[12] !== t1 || $[13] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.button, {
			type: "button",
			...t1,
			...props,
			ref: forwardedRef,
			disabled,
			onClick: t2
		});
		$[9] = disabled;
		$[10] = forwardedRef;
		$[11] = props;
		$[12] = t1;
		$[13] = t2;
		$[14] = t3;
	} else t3 = $[14];
	return t3;
});
ThreadListPrimitiveNew.displayName = "ThreadListPrimitive.New";
function _temp$10(s) {
	return s.threads.newThreadId === s.threads.mainThreadId;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadList/ThreadListLoadMore.js
var useThreadListLoadMore$1 = () => {
	const { loadMore, disabled } = useThreadListLoadMore();
	if (disabled) return null;
	return loadMore;
};
var ThreadListPrimitiveLoadMore = createActionButton("ThreadListPrimitive.LoadMore", useThreadListLoadMore$1);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadList/ThreadListRoot.js
var ThreadListPrimitiveRoot = (0, react_shim_exports.forwardRef)((props, ref) => {
	const $ = c(3);
	let t0;
	if ($[0] !== props || $[1] !== ref) {
		t0 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			...props,
			ref
		});
		$[0] = props;
		$[1] = ref;
		$[2] = t0;
	} else t0 = $[2];
	return t0;
});
ThreadListPrimitiveRoot.displayName = "ThreadListPrimitive.Root";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadList.js
var threadList_exports = /* @__PURE__ */ __exportAll({
	ItemByIndex: () => ThreadListPrimitiveItemByIndex,
	Items: () => ThreadListPrimitiveItems,
	LoadMore: () => ThreadListPrimitiveLoadMore,
	New: () => ThreadListPrimitiveNew,
	Root: () => ThreadListPrimitiveRoot
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItem/ThreadListItemRoot.js
var ThreadListItemPrimitiveRoot = (0, react_shim_exports.forwardRef)((props, ref) => {
	const $ = c(6);
	const isMain = useAuiState(_temp$9);
	let t0;
	if ($[0] !== isMain) {
		t0 = isMain ? {
			"data-active": "true",
			"aria-current": "true"
		} : null;
		$[0] = isMain;
		$[1] = t0;
	} else t0 = $[1];
	let t1;
	if ($[2] !== props || $[3] !== ref || $[4] !== t0) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			...t0,
			...props,
			ref
		});
		$[2] = props;
		$[3] = ref;
		$[4] = t0;
		$[5] = t1;
	} else t1 = $[5];
	return t1;
});
ThreadListItemPrimitiveRoot.displayName = "ThreadListItemPrimitive.Root";
function _temp$9(s) {
	return s.threads.mainThreadId === s.threadListItem.id;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItem/ThreadListItemArchive.js
var useThreadListItemArchive$1 = () => {
	const { archive } = useThreadListItemArchive();
	return archive;
};
var ThreadListItemPrimitiveArchive = createActionButton("ThreadListItemPrimitive.Archive", useThreadListItemArchive$1);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItem/ThreadListItemUnarchive.js
var useThreadListItemUnarchive$1 = () => {
	const { unarchive } = useThreadListItemUnarchive();
	return unarchive;
};
var ThreadListItemPrimitiveUnarchive = createActionButton("ThreadListItemPrimitive.Unarchive", useThreadListItemUnarchive$1);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItem/ThreadListItemDelete.js
var useThreadListItemDelete$1 = () => {
	const { delete: deleteThread } = useThreadListItemDelete();
	return deleteThread;
};
var ThreadListItemPrimitiveDelete = createActionButton("ThreadListItemPrimitive.Delete", useThreadListItemDelete$1);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItem/ThreadListItemTrigger.js
var useThreadListItemTrigger$1 = () => {
	const { switchTo } = useThreadListItemTrigger();
	return switchTo;
};
var ThreadListItemPrimitiveTrigger = createActionButton("ThreadListItemPrimitive.Trigger", useThreadListItemTrigger$1);
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItem.js
var threadListItem_exports = /* @__PURE__ */ __exportAll({
	Archive: () => ThreadListItemPrimitiveArchive,
	Delete: () => ThreadListItemPrimitiveDelete,
	Root: () => ThreadListItemPrimitiveRoot,
	Title: () => ThreadListItemPrimitiveTitle,
	Trigger: () => ThreadListItemPrimitiveTrigger,
	Unarchive: () => ThreadListItemPrimitiveUnarchive
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItemMore/scope.js
var useDropdownMenuScope = createDropdownMenuScope();
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItemMore/ThreadListItemMoreRoot.js
var ThreadListItemMorePrimitiveRoot = (t0) => {
	const $ = c(6);
	let __scopeThreadListItemMore;
	let rest;
	if ($[0] !== t0) {
		({__scopeThreadListItemMore, ...rest} = t0);
		$[0] = t0;
		$[1] = __scopeThreadListItemMore;
		$[2] = rest;
	} else {
		__scopeThreadListItemMore = $[1];
		rest = $[2];
	}
	const scope = useDropdownMenuScope(__scopeThreadListItemMore);
	let t1;
	if ($[3] !== rest || $[4] !== scope) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Root2, {
			...scope,
			...rest
		});
		$[3] = rest;
		$[4] = scope;
		$[5] = t1;
	} else t1 = $[5];
	return t1;
};
ThreadListItemMorePrimitiveRoot.displayName = "ThreadListItemMorePrimitive.Root";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItemMore/ThreadListItemMoreTrigger.js
var ThreadListItemMorePrimitiveTrigger = (0, react_shim_exports.forwardRef)((t0, ref) => {
	const $ = c(7);
	let __scopeThreadListItemMore;
	let rest;
	if ($[0] !== t0) {
		({__scopeThreadListItemMore, ...rest} = t0);
		$[0] = t0;
		$[1] = __scopeThreadListItemMore;
		$[2] = rest;
	} else {
		__scopeThreadListItemMore = $[1];
		rest = $[2];
	}
	const scope = useDropdownMenuScope(__scopeThreadListItemMore);
	let t1;
	if ($[3] !== ref || $[4] !== rest || $[5] !== scope) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DropdownMenuRenderTrigger, {
			...scope,
			...rest,
			ref
		});
		$[3] = ref;
		$[4] = rest;
		$[5] = scope;
		$[6] = t1;
	} else t1 = $[6];
	return t1;
});
ThreadListItemMorePrimitiveTrigger.displayName = "ThreadListItemMorePrimitive.Trigger";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItemMore/ThreadListItemMoreContent.js
var ThreadListItemMorePrimitiveContent = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(14);
	let __scopeThreadListItemMore;
	let portalProps;
	let props;
	let t1;
	if ($[0] !== t0) {
		({__scopeThreadListItemMore, portalProps, sideOffset: t1, ...props} = t0);
		$[0] = t0;
		$[1] = __scopeThreadListItemMore;
		$[2] = portalProps;
		$[3] = props;
		$[4] = t1;
	} else {
		__scopeThreadListItemMore = $[1];
		portalProps = $[2];
		props = $[3];
		t1 = $[4];
	}
	const sideOffset = t1 === void 0 ? 4 : t1;
	const scope = useDropdownMenuScope(__scopeThreadListItemMore);
	let t2;
	if ($[5] !== forwardedRef || $[6] !== props || $[7] !== scope || $[8] !== sideOffset) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DropdownMenuRenderContent, {
			...scope,
			...props,
			ref: forwardedRef,
			sideOffset
		});
		$[5] = forwardedRef;
		$[6] = props;
		$[7] = scope;
		$[8] = sideOffset;
		$[9] = t2;
	} else t2 = $[9];
	let t3;
	if ($[10] !== portalProps || $[11] !== scope || $[12] !== t2) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Portal2, {
			...scope,
			...portalProps,
			children: t2
		});
		$[10] = portalProps;
		$[11] = scope;
		$[12] = t2;
		$[13] = t3;
	} else t3 = $[13];
	return t3;
});
ThreadListItemMorePrimitiveContent.displayName = "ThreadListItemMorePrimitive.Content";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItemMore/ThreadListItemMoreItem.js
var ThreadListItemMorePrimitiveItem = (0, react_shim_exports.forwardRef)((t0, ref) => {
	const $ = c(7);
	let __scopeThreadListItemMore;
	let rest;
	if ($[0] !== t0) {
		({__scopeThreadListItemMore, ...rest} = t0);
		$[0] = t0;
		$[1] = __scopeThreadListItemMore;
		$[2] = rest;
	} else {
		__scopeThreadListItemMore = $[1];
		rest = $[2];
	}
	const scope = useDropdownMenuScope(__scopeThreadListItemMore);
	let t1;
	if ($[3] !== ref || $[4] !== rest || $[5] !== scope) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DropdownMenuRenderItem, {
			...scope,
			...rest,
			ref
		});
		$[3] = ref;
		$[4] = rest;
		$[5] = scope;
		$[6] = t1;
	} else t1 = $[6];
	return t1;
});
ThreadListItemMorePrimitiveItem.displayName = "ThreadListItemMorePrimitive.Item";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItemMore/ThreadListItemMoreSeparator.js
var ThreadListItemMorePrimitiveSeparator = (0, react_shim_exports.forwardRef)((t0, ref) => {
	const $ = c(7);
	let __scopeThreadListItemMore;
	let rest;
	if ($[0] !== t0) {
		({__scopeThreadListItemMore, ...rest} = t0);
		$[0] = t0;
		$[1] = __scopeThreadListItemMore;
		$[2] = rest;
	} else {
		__scopeThreadListItemMore = $[1];
		rest = $[2];
	}
	const scope = useDropdownMenuScope(__scopeThreadListItemMore);
	let t1;
	if ($[3] !== ref || $[4] !== rest || $[5] !== scope) {
		t1 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DropdownMenuRenderSeparator, {
			...scope,
			...rest,
			ref
		});
		$[3] = ref;
		$[4] = rest;
		$[5] = scope;
		$[6] = t1;
	} else t1 = $[6];
	return t1;
});
ThreadListItemMorePrimitiveSeparator.displayName = "ThreadListItemMorePrimitive.Separator";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/threadListItemMore.js
var threadListItemMore_exports = /* @__PURE__ */ __exportAll({
	Content: () => ThreadListItemMorePrimitiveContent,
	Item: () => ThreadListItemMorePrimitiveItem,
	Root: () => ThreadListItemMorePrimitiveRoot,
	Separator: () => ThreadListItemMorePrimitiveSeparator,
	Trigger: () => ThreadListItemMorePrimitiveTrigger
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/utils/getSelectionMessageId.js
var findMessageId = (node) => {
	let el = node instanceof HTMLElement ? node : node?.parentElement ?? null;
	while (el) {
		const id = el.getAttribute("data-message-id");
		if (id) return id;
		el = el.parentElement;
	}
	return null;
};
var getSelectionMessageId = (selection) => {
	const { anchorNode, focusNode } = selection;
	if (!anchorNode || !focusNode) return null;
	const anchorId = findMessageId(anchorNode);
	const focusId = findMessageId(focusNode);
	if (!anchorId || anchorId !== focusId) return null;
	return anchorId;
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/selectionToolbar/SelectionToolbarRoot.js
var import_react_dom = /* @__PURE__ */ __toESM(require_react_dom(), 1);
var SelectionToolbarContext = createContext(null);
var useSelectionToolbarInfo = () => {
	return useContext(SelectionToolbarContext);
};
/**
* A floating toolbar that appears when text is selected within a message.
*
* Listens for mouse and keyboard selection events, validates that the
* selection is within a single message, and renders a positioned portal
* near the selection. Prevents mousedown from clearing the selection.
*
* @example
* ```tsx
* <SelectionToolbarPrimitive.Root>
*   <SelectionToolbarPrimitive.Quote>Quote</SelectionToolbarPrimitive.Quote>
* </SelectionToolbarPrimitive.Root>
* ```
*/
var SelectionToolbarPrimitiveRoot = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(20);
	let onMouseDown;
	let props;
	let style;
	if ($[0] !== t0) {
		({onMouseDown, style, ...props} = t0);
		$[0] = t0;
		$[1] = onMouseDown;
		$[2] = props;
		$[3] = style;
	} else {
		onMouseDown = $[1];
		props = $[2];
		style = $[3];
	}
	const [info, setInfo] = useState(null);
	let t1;
	let t2;
	if ($[4] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = () => {
			const checkSelection = () => {
				requestAnimationFrame(() => {
					const sel = window.getSelection();
					if (!sel || sel.isCollapsed) {
						setInfo(null);
						return;
					}
					const text = sel.toString().trim();
					if (!text) {
						setInfo(null);
						return;
					}
					const messageId = getSelectionMessageId(sel);
					if (!messageId) {
						setInfo(null);
						return;
					}
					setInfo({
						text,
						messageId,
						rect: sel.getRangeAt(0).getBoundingClientRect()
					});
				});
			};
			const handleSelectionCollapse = () => {
				const sel_0 = window.getSelection();
				if (!sel_0 || sel_0.isCollapsed) setInfo(null);
			};
			const handleScroll = () => {
				setInfo(null);
			};
			document.addEventListener("mouseup", checkSelection);
			document.addEventListener("keyup", checkSelection);
			document.addEventListener("selectionchange", handleSelectionCollapse);
			document.addEventListener("scroll", handleScroll, true);
			return () => {
				document.removeEventListener("mouseup", checkSelection);
				document.removeEventListener("keyup", checkSelection);
				document.removeEventListener("selectionchange", handleSelectionCollapse);
				document.removeEventListener("scroll", handleScroll, true);
			};
		};
		t2 = [];
		$[4] = t1;
		$[5] = t2;
	} else {
		t1 = $[4];
		t2 = $[5];
	}
	useEffect(t1, t2);
	if (!info) return null;
	const t3 = `${info.rect.top - 8}px`;
	const t4 = `${info.rect.left + info.rect.width / 2}px`;
	let t5;
	if ($[6] !== style || $[7] !== t3 || $[8] !== t4) {
		t5 = {
			position: "fixed",
			top: t3,
			left: t4,
			transform: "translate(-50%, -100%)",
			zIndex: 50,
			...style
		};
		$[6] = style;
		$[7] = t3;
		$[8] = t4;
		$[9] = t5;
	} else t5 = $[9];
	const positionStyle = t5;
	let t6;
	if ($[10] !== onMouseDown) {
		t6 = (e) => {
			e.preventDefault();
			onMouseDown?.(e);
		};
		$[10] = onMouseDown;
		$[11] = t6;
	} else t6 = $[11];
	let t7;
	if ($[12] !== forwardedRef || $[13] !== positionStyle || $[14] !== props || $[15] !== t6) {
		t7 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.div, {
			...props,
			ref: forwardedRef,
			style: positionStyle,
			onMouseDown: t6
		});
		$[12] = forwardedRef;
		$[13] = positionStyle;
		$[14] = props;
		$[15] = t6;
		$[16] = t7;
	} else t7 = $[16];
	let t8;
	if ($[17] !== info || $[18] !== t7) {
		t8 = (0, import_react_dom.createPortal)(/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectionToolbarContext.Provider, {
			value: info,
			children: t7
		}), document.body);
		$[17] = info;
		$[18] = t7;
		$[19] = t8;
	} else t8 = $[19];
	return t8;
});
SelectionToolbarPrimitiveRoot.displayName = "SelectionToolbarPrimitive.Root";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/selectionToolbar/SelectionToolbarQuote.js
/**
* A button that quotes the currently selected text.
*
* Must be placed inside `SelectionToolbarPrimitive.Root`. Reads the
* selection info from context (captured by the Root), sets it as a
* quote in the thread composer, and clears the selection.
*
* @example
* ```tsx
* <SelectionToolbarPrimitive.Quote>
*   <QuoteIcon /> Quote
* </SelectionToolbarPrimitive.Quote>
* ```
*/
var SelectionToolbarPrimitiveQuote = (0, react_shim_exports.forwardRef)((t0, forwardedRef) => {
	const $ = c(15);
	let disabled;
	let onClick;
	let props;
	if ($[0] !== t0) {
		({onClick, disabled, ...props} = t0);
		$[0] = t0;
		$[1] = disabled;
		$[2] = onClick;
		$[3] = props;
	} else {
		disabled = $[1];
		onClick = $[2];
		props = $[3];
	}
	const aui = useAui();
	const info = useSelectionToolbarInfo();
	let t1;
	if ($[4] !== aui || $[5] !== info) {
		t1 = () => {
			if (!info) return;
			aui.thread().composer().setQuote({
				text: info.text,
				messageId: info.messageId
			});
			window.getSelection()?.removeAllRanges();
		};
		$[4] = aui;
		$[5] = info;
		$[6] = t1;
	} else t1 = $[6];
	const handleClick = t1;
	const t2 = disabled || !info;
	let t3;
	if ($[7] !== handleClick || $[8] !== onClick) {
		t3 = composeEventHandlers(onClick, handleClick);
		$[7] = handleClick;
		$[8] = onClick;
		$[9] = t3;
	} else t3 = $[9];
	let t4;
	if ($[10] !== forwardedRef || $[11] !== props || $[12] !== t2 || $[13] !== t3) {
		t4 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Primitive.button, {
			type: "button",
			...props,
			ref: forwardedRef,
			disabled: t2,
			onClick: t3
		});
		$[10] = forwardedRef;
		$[11] = props;
		$[12] = t2;
		$[13] = t3;
		$[14] = t4;
	} else t4 = $[14];
	return t4;
});
SelectionToolbarPrimitiveQuote.displayName = "SelectionToolbarPrimitive.Quote";
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/selectionToolbar.js
var selectionToolbar_exports = /* @__PURE__ */ __exportAll({
	Quote: () => SelectionToolbarPrimitiveQuote,
	Root: () => SelectionToolbarPrimitiveRoot
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/messagePart/useMessagePartReasoning.js
/**
* @deprecated Use {@link useAuiState} to select and narrow `s.part`.
* Return `null` for optional rendering, or throw inside the selector to
* preserve the old hook's strict behavior.
*
* @example
* ```tsx
* const reasoning = useAuiState((s) => {
*   if (s.part.type !== "reasoning") return null;
*   return s.part;
* });
* ```
*
* See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*/
var useMessagePartReasoning = () => {
	return useAuiState(_temp$8);
};
function _temp$8(s) {
	if (s.part.type !== "reasoning") throw new Error("MessagePartReasoning can only be used inside reasoning message parts.");
	return s.part;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/messagePart/useMessagePartSource.js
/**
* @deprecated Use {@link useAuiState} to select and narrow `s.part`.
* Return `null` for optional rendering, or throw inside the selector to
* preserve the old hook's strict behavior.
*
* @example
* ```tsx
* const source = useAuiState((s) => {
*   if (s.part.type !== "source") return null;
*   return s.part;
* });
* ```
*
* See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*/
var useMessagePartSource = () => {
	return useAuiState(_temp$7);
};
function _temp$7(s) {
	if (s.part.type !== "source") throw new Error("MessagePartSource can only be used inside source message parts.");
	return s.part;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/messagePart/useMessagePartFile.js
/**
* @deprecated Use {@link useAuiState} to select and narrow `s.part`.
* Return `null` for optional rendering, or throw inside the selector to
* preserve the old hook's strict behavior.
*
* @example
* ```tsx
* const file = useAuiState((s) => {
*   if (s.part.type !== "file") return null;
*   return s.part;
* });
* ```
*
* See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*/
var useMessagePartFile = () => {
	return useAuiState(_temp$6);
};
function _temp$6(s) {
	if (s.part.type !== "file") throw new Error("MessagePartFile can only be used inside file message parts.");
	return s.part;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/messagePart/useMessagePartData.js
/**
* @deprecated Use {@link useAuiState} to select and narrow `s.part`.
* Return `null` for optional rendering, or throw inside the selector to
* preserve the old hook's strict behavior.
*
* @example
* ```tsx
* const part = useAuiState((s) =>
*   s.part.type === "data" && (!name || s.part.name === name)
*     ? s.part
*     : null,
* );
* ```
*
* See the {@link https://assistant-ui.com/docs/migrations/v0-12 migration guide}.
*/
var useMessagePartData = (name) => {
	const part = useAuiState(_temp$5);
	if (!part) return null;
	if (name && part.name !== name) return null;
	return part;
};
function _temp$5(s) {
	if (s.part.type !== "data") return null;
	return s.part;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/primitives/reasoning/useScrollLock.js
/**
* Locks scroll position during collapsible/height animations and hides scrollbar.
*
* This utility prevents page jumps when content height changes during animations,
* providing a smooth user experience. It finds the nearest scrollable ancestor and
* temporarily locks its scroll position while the animation completes.
*
* - Prevents forced reflows: no layout reads, mutations scoped to scrollable parent only
* - Reactive: only intercepts scroll events when browser actually adjusts
* - Cleans up automatically after animation duration
*
* @param animatedElementRef - Ref to the animated element
* @param animationDuration - Lock duration in milliseconds
* @returns Function to activate the scroll lock
*
* @example
* ```tsx
* const collapsibleRef = useRef<HTMLDivElement>(null);
* const lockScroll = useScrollLock(collapsibleRef, 200);
*
* const handleCollapse = () => {
*   lockScroll(); // Lock scroll before collapsing
*   setIsOpen(false);
* };
* ```
*/
var useScrollLock = (animatedElementRef, animationDuration) => {
	const $ = c(5);
	const scrollContainerRef = useRef(null);
	const cleanupRef = useRef(null);
	let t0;
	let t1;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t0 = () => () => {
			cleanupRef.current?.();
		};
		t1 = [];
		$[0] = t0;
		$[1] = t1;
	} else {
		t0 = $[0];
		t1 = $[1];
	}
	useEffect(t0, t1);
	let t2;
	if ($[2] !== animatedElementRef || $[3] !== animationDuration) {
		t2 = () => {
			cleanupRef.current?.();
			(function findScrollableAncestor() {
				if (scrollContainerRef.current || !animatedElementRef.current) return;
				let el = animatedElementRef.current;
				while (el) {
					const { overflowY } = getComputedStyle(el);
					if (overflowY === "scroll" || overflowY === "auto") {
						scrollContainerRef.current = el;
						break;
					}
					el = el.parentElement;
				}
			})();
			const scrollContainer = scrollContainerRef.current;
			if (!scrollContainer) return;
			const scrollPosition = scrollContainer.scrollTop;
			const scrollbarWidth = scrollContainer.style.scrollbarWidth;
			const computed = getComputedStyle(scrollContainer);
			const paddingSide = computed.direction === "rtl" ? "paddingLeft" : "paddingRight";
			const previousPadding = scrollContainer.style[paddingSide];
			const scrollbarSize = scrollContainer.offsetWidth - scrollContainer.clientWidth - parseFloat(computed.borderLeftWidth) - parseFloat(computed.borderRightWidth);
			scrollContainer.style.scrollbarWidth = "none";
			if (scrollbarSize > 0) scrollContainer.style[paddingSide] = `${parseFloat(computed[paddingSide]) + scrollbarSize}px`;
			const restoreStyles = () => {
				scrollContainer.style.scrollbarWidth = scrollbarWidth;
				scrollContainer.style[paddingSide] = previousPadding;
			};
			const resetPosition = () => scrollContainer.scrollTop = scrollPosition;
			scrollContainer.addEventListener("scroll", resetPosition);
			const timeoutId = setTimeout(() => {
				scrollContainer.removeEventListener("scroll", resetPosition);
				restoreStyles();
				cleanupRef.current = null;
			}, animationDuration);
			cleanupRef.current = () => {
				clearTimeout(timeoutId);
				scrollContainer.removeEventListener("scroll", resetPosition);
				restoreStyles();
			};
		};
		$[2] = animatedElementRef;
		$[3] = animationDuration;
		$[4] = t2;
	} else t2 = $[4];
	return t2;
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/hooks/useMessageQuote.js
/**
* Hook that returns the quote info for the current message, if any.
*
* Reads from `message.metadata.custom.quote`.
*
* @example
* ```tsx
* function QuoteBlock() {
*   const quote = useMessageQuote();
*   if (!quote) return null;
*   return <blockquote>{quote.text}</blockquote>;
* }
* ```
*/
var useMessageQuote = () => {
	return useAuiState(getMessageQuote);
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/hooks/useMessageTiming.js
/**
* Hook that returns timing information for the current assistant message.
*
* Reads from `message.metadata.timing`.
*
* @example
* ```tsx
* function MessageStats() {
*   const timing = useMessageTiming();
*   if (!timing) return null;
*   return <span>{timing.tokensPerSecond?.toFixed(1)} tok/s</span>;
* }
* ```
*/
var useMessageTiming = () => {
	return useAuiState(_temp$4);
};
function _temp$4(s) {
	return s.message.role === "assistant" ? s.message.metadata?.timing : void 0;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/hooks/useToolCallElapsed.js
/**
* Hook that returns the elapsed wall-clock time of the current tool call in
* milliseconds, ticking once per second while the call runs.
*
* Reads `part.timing`. Returns `undefined` when the part is not a tool call,
* carries no timing, ended without a recorded completion (the duration is
* unknown), or when no message part scope is available (so kit components
* stay renderable standalone, e.g. in docs previews).
*
* @example
* ```tsx
* function ToolDuration() {
*   const elapsedMs = useToolCallElapsed();
*   if (elapsedMs === undefined) return null;
*   return <span>{(elapsedMs / 1000).toFixed(1)}s</span>;
* }
* ```
*/
var useToolCallElapsed = () => {
	const $ = c(7);
	const hasPart = useAui().part.source !== null;
	let t0;
	if ($[0] !== hasPart) {
		t0 = (s) => hasPart && s.part.type === "tool-call" ? s.part.timing : void 0;
		$[0] = hasPart;
		$[1] = t0;
	} else t0 = $[1];
	const timing = useAuiState(t0);
	let t1;
	if ($[2] !== hasPart) {
		t1 = (s_0) => hasPart && s_0.part.type === "tool-call" && s_0.part.status.type === "running";
		$[2] = hasPart;
		$[3] = t1;
	} else t1 = $[3];
	const partRunning = useAuiState(t1);
	const running = timing !== void 0 && timing.completedAt === void 0 && partRunning;
	const [now, setNow] = useState(_temp$3);
	let t2;
	let t3;
	if ($[4] !== running) {
		t2 = () => {
			if (!running) return;
			setNow(Date.now());
			const id = setInterval(() => setNow(Date.now()), 1e3);
			return () => clearInterval(id);
		};
		t3 = [running];
		$[4] = running;
		$[5] = t2;
		$[6] = t3;
	} else {
		t2 = $[5];
		t3 = $[6];
	}
	useEffect(t2, t3);
	if (timing === void 0) return;
	if (timing.completedAt !== void 0) return Math.max(0, timing.completedAt - timing.startedAt);
	if (!running) return;
	return Math.max(0, now - timing.startedAt);
};
function _temp$3() {
	return Date.now();
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/unstable/useMessageStallDetection.js
/**
* @deprecated Under active development and might change without notice.
*
* Detects mid-run output stalls on the current message: while the message is
* running, watches a fingerprint of its content (part count plus text,
* argument, and result sizes) and reports a stall once the fingerprint stops
* changing for `thresholdMs`. Useful for re-surfacing a "still working"
* indicator during tool think-time or provider stalls, after the first
* tokens have already streamed.
*
* Must be used inside a message scope.
*/
function unstable_useMessageStallDetection(options) {
	const thresholdMs = options?.thresholdMs ?? 2e3;
	const fingerprint = useAuiState((s) => {
		if (s.message.status?.type !== "running") return void 0;
		let size = 0;
		for (const part of s.message.content) if (part.type === "text" || part.type === "reasoning") size += part.text.length;
		else if (part.type === "tool-call") size += part.argsText.length + (part.result !== void 0 ? 1 : 0);
		return `${s.message.content.length}:${size}`;
	});
	const running = fingerprint !== void 0;
	const lastActivityRef = useRef(Date.now());
	const [stalled, setStalled] = useState(false);
	const [, setTick] = useState(0);
	useEffect(() => {
		if (!running) return void 0;
		lastActivityRef.current = Date.now();
	}, [running, fingerprint]);
	useEffect(() => {
		if (!running) {
			setStalled(false);
			return;
		}
		const sinceActivity = Date.now() - lastActivityRef.current;
		if (sinceActivity >= thresholdMs) {
			setStalled(true);
			return;
		}
		setStalled(false);
		const id = setTimeout(() => setStalled(true), thresholdMs - sinceActivity);
		return () => clearTimeout(id);
	}, [
		running,
		fingerprint,
		thresholdMs
	]);
	useEffect(() => {
		if (!stalled) return void 0;
		const id = setInterval(() => setTick((t) => t + 1), 1e3);
		return () => clearInterval(id);
	}, [stalled]);
	if (!stalled) return {
		stalled: false,
		stalledForMs: 0
	};
	return {
		stalled: true,
		stalledForMs: Math.max(0, Date.now() - lastActivityRef.current)
	};
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/client/SingleThreadList.js
var RESOLVED_PROMISE$1 = Promise.resolve();
var THREAD_ID = "default";
var useSingleThreadListItem = () => {
	const $ = c(2);
	const [custom, setCustom] = useState();
	let t0;
	if ($[0] !== custom) {
		t0 = {
			getState: () => ({
				id: THREAD_ID,
				remoteId: void 0,
				externalId: void 0,
				title: void 0,
				status: "regular",
				custom
			}),
			switchTo: _temp$2,
			rename: _temp2$2,
			updateCustom: setCustom,
			archive: _temp3$2,
			unarchive: _temp4$2,
			delete: _temp5$2,
			generateTitle: _temp6$2,
			initialize: _temp7$2,
			detach: _temp8$2
		};
		$[0] = custom;
		$[1] = t0;
	} else t0 = $[1];
	return t0;
};
var SingleThreadListItem = resource(useSingleThreadListItem);
/**
* A minimal threads scope that wraps a single thread.
* Automatically provided by ExternalThread when no threads scope exists.
* Mounts the provided thread resource element.
*/
var useSingleThreadList = (t0) => {
	const $ = c(18);
	const { thread } = t0;
	let t1;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = SingleThreadListItem();
		$[0] = t1;
	} else t1 = $[0];
	const itemClient = useClientResource(t1);
	const threadClient = useClientResource(thread);
	let t2;
	let t3;
	if ($[1] === Symbol.for("react.memo_cache_sentinel")) {
		t2 = [THREAD_ID];
		t3 = [];
		$[1] = t2;
		$[2] = t3;
	} else {
		t2 = $[1];
		t3 = $[2];
	}
	let t4;
	if ($[3] !== itemClient.state) {
		t4 = [itemClient.state];
		$[3] = itemClient.state;
		$[4] = t4;
	} else t4 = $[4];
	let t5;
	if ($[5] !== t4 || $[6] !== threadClient.state) {
		t5 = {
			mainThreadId: THREAD_ID,
			newThreadId: null,
			isLoading: false,
			isLoadingMore: false,
			hasMore: false,
			threadIds: t2,
			archivedThreadIds: t3,
			threadItems: t4,
			main: threadClient.state
		};
		$[5] = t4;
		$[6] = threadClient.state;
		$[7] = t5;
	} else t5 = $[7];
	const state = t5;
	let t6;
	if ($[8] !== state) {
		t6 = () => state;
		$[8] = state;
		$[9] = t6;
	} else t6 = $[9];
	let t7;
	if ($[10] !== itemClient.methods) {
		t7 = (selector) => {
			if (selector !== "main" && !(typeof selector === "object" && "id" in selector && selector.id === THREAD_ID) && !(typeof selector === "object" && "index" in selector && selector.index === 0)) throw new Error(`SingleThreadList: unknown item selector ${JSON.stringify(selector)}`);
			return itemClient.methods;
		};
		$[10] = itemClient.methods;
		$[11] = t7;
	} else t7 = $[11];
	let t8;
	if ($[12] !== threadClient.methods) {
		t8 = (selector_0) => {
			if (selector_0 !== "main" && selector_0 !== THREAD_ID) throw new Error(`SingleThreadList: unknown thread selector ${JSON.stringify(selector_0)}`);
			return threadClient.methods;
		};
		$[12] = threadClient.methods;
		$[13] = t8;
	} else t8 = $[13];
	let t9;
	if ($[14] !== t6 || $[15] !== t7 || $[16] !== t8) {
		t9 = {
			getState: t6,
			switchToThread: _temp9$2,
			switchToNewThread: _temp0$2,
			getLoadThreadsPromise: _temp1$2,
			reload: _temp10$1,
			loadMore: _temp11$1,
			item: t7,
			thread: t8
		};
		$[14] = t6;
		$[15] = t7;
		$[16] = t8;
		$[17] = t9;
	} else t9 = $[17];
	return t9;
};
var SingleThreadList = resource(useSingleThreadList);
function _temp$2() {}
function _temp2$2() {}
function _temp3$2() {}
function _temp4$2() {}
function _temp5$2() {}
function _temp6$2() {}
async function _temp7$2() {
	return {
		remoteId: THREAD_ID,
		externalId: void 0
	};
}
function _temp8$2() {}
function _temp9$2() {
	throw new Error("SingleThreadList does not support switchToThread");
}
function _temp0$2() {
	throw new Error("SingleThreadList does not support switchToNewThread");
}
function _temp1$2() {
	return RESOLVED_PROMISE$1;
}
function _temp10$1() {
	return RESOLVED_PROMISE$1;
}
function _temp11$1() {
	return RESOLVED_PROMISE$1;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/client/ExternalThread.js
var EMPTY_QUEUE_ITEMS = [];
var EMPTY_BRANCH_IDS = [];
var useMessageClient = (t0) => {
	const $ = c(62);
	const { message, index, onEdit, onReload, queue, branches, onRespondToToolApproval } = t0;
	const [isCopied, setIsCopied] = useState(false);
	const [isHovering, setIsHovering] = useState(false);
	const [isEditing, setIsEditing] = useState(false);
	let t1;
	if ($[0] !== message.content || $[1] !== onRespondToToolApproval) {
		let t2;
		if ($[3] !== onRespondToToolApproval) {
			t2 = (part, idx) => withKey(idx, PartResource({
				part,
				onRespondToToolApproval
			}));
			$[3] = onRespondToToolApproval;
			$[4] = t2;
		} else t2 = $[4];
		t1 = message.content.map(t2);
		$[0] = message.content;
		$[1] = onRespondToToolApproval;
		$[2] = t1;
	} else t1 = $[2];
	const partClients = useClientLookup(t1);
	let t2;
	if ($[5] !== message.attachments) {
		t2 = message.attachments ?? [];
		$[5] = message.attachments;
		$[6] = t2;
	} else t2 = $[6];
	let t3;
	if ($[7] !== t2) {
		t3 = t2.map(_temp2$1);
		$[7] = t2;
		$[8] = t3;
	} else t3 = $[8];
	const attachmentClients = useClientLookup(t3);
	let t4;
	if ($[9] === Symbol.for("react.memo_cache_sentinel")) {
		t4 = () => {
			setIsEditing(true);
		};
		$[9] = t4;
	} else t4 = $[9];
	const handleBeginEdit = t4;
	let t5;
	if ($[10] === Symbol.for("react.memo_cache_sentinel")) {
		t5 = () => {
			setIsEditing(false);
		};
		$[10] = t5;
	} else t5 = $[10];
	const handleCancelEdit = t5;
	let t6;
	if ($[11] !== message.id || $[12] !== onEdit || $[13] !== queue) {
		t6 = (msg) => {
			queue?.clear("edit");
			onEdit?.({
				...msg,
				parentId: message.id,
				sourceId: message.id
			});
			setIsEditing(false);
		};
		$[11] = message.id;
		$[12] = onEdit;
		$[13] = queue;
		$[14] = t6;
	} else t6 = $[14];
	const handleSendEdit = t6;
	let t7;
	if ($[15] !== handleSendEdit || $[16] !== isEditing || $[17] !== message || $[18] !== queue) {
		t7 = ComposerClientResource({
			type: "edit",
			isEditing,
			canCancel: true,
			onCancel: handleCancelEdit,
			onBeginEdit: handleBeginEdit,
			onSend: handleSendEdit,
			message,
			queue
		});
		$[15] = handleSendEdit;
		$[16] = isEditing;
		$[17] = message;
		$[18] = queue;
		$[19] = t7;
	} else t7 = $[19];
	const composerClient = useClientResource(t7);
	let branchIds;
	let t8;
	if ($[20] !== branches || $[21] !== message.id) {
		branchIds = branches?.getBranches(message.id) ?? EMPTY_BRANCH_IDS;
		t8 = branchIds.indexOf(message.id);
		$[20] = branches;
		$[21] = message.id;
		$[22] = branchIds;
		$[23] = t8;
	} else {
		branchIds = $[22];
		t8 = $[23];
	}
	const branchIndex = t8;
	const branchNumber = branchIndex === -1 ? 1 : branchIndex + 1;
	const branchCount = branchIndex === -1 ? 1 : branchIds.length;
	let t9;
	if ($[24] !== message.attachments) {
		t9 = message.attachments ?? [];
		$[24] = message.attachments;
		$[25] = t9;
	} else t9 = $[25];
	let t10;
	if ($[26] !== branchCount || $[27] !== branchNumber || $[28] !== composerClient.state || $[29] !== index || $[30] !== isCopied || $[31] !== isHovering || $[32] !== message || $[33] !== partClients.state || $[34] !== t9) {
		t10 = {
			...message,
			attachments: t9,
			parentId: null,
			isLast: false,
			branchNumber,
			branchCount,
			speech: void 0,
			parts: partClients.state,
			isCopied,
			isHovering,
			index,
			composer: composerClient.state
		};
		$[26] = branchCount;
		$[27] = branchNumber;
		$[28] = composerClient.state;
		$[29] = index;
		$[30] = isCopied;
		$[31] = isHovering;
		$[32] = message;
		$[33] = partClients.state;
		$[34] = t9;
		$[35] = t10;
	} else t10 = $[35];
	const state = t10;
	let t11;
	if ($[36] !== state) {
		t11 = () => state;
		$[36] = state;
		$[37] = t11;
	} else t11 = $[37];
	let t12;
	if ($[38] !== composerClient.methods) {
		t12 = () => composerClient.methods;
		$[38] = composerClient.methods;
		$[39] = t12;
	} else t12 = $[39];
	let t13;
	if ($[40] !== onReload) {
		t13 = () => {
			onReload?.();
		};
		$[40] = onReload;
		$[41] = t13;
	} else t13 = $[41];
	let t14;
	if ($[42] !== branchIds || $[43] !== branchIndex || $[44] !== branches || $[45] !== message.id) {
		t14 = (t15) => {
			const { position, branchId } = t15;
			if (!branches) return;
			const target = branchId ?? (branchIndex === -1 ? void 0 : position === "previous" ? branchIds[branchIndex - 1] : position === "next" ? branchIds[branchIndex + 1] : void 0);
			if (target !== void 0 && target !== message.id) branches.switchToBranch(target);
		};
		$[42] = branchIds;
		$[43] = branchIndex;
		$[44] = branches;
		$[45] = message.id;
		$[46] = t14;
	} else t14 = $[46];
	let t15;
	if ($[47] !== message) {
		t15 = () => getThreadMessageText(message);
		$[47] = message;
		$[48] = t15;
	} else t15 = $[48];
	let t16;
	if ($[49] !== partClients || $[50] !== state) {
		t16 = (selector) => {
			if ("index" in selector) return partClients.get(selector);
			const partIndex = state.parts.findIndex((p) => p.type === "tool-call" && p.toolCallId === selector.toolCallId);
			return partClients.get({ index: partIndex });
		};
		$[49] = partClients;
		$[50] = state;
		$[51] = t16;
	} else t16 = $[51];
	let t17;
	if ($[52] !== attachmentClients) {
		t17 = (selector_0) => {
			if ("id" in selector_0) return attachmentClients.get({ key: selector_0.id });
			return attachmentClients.get(selector_0);
		};
		$[52] = attachmentClients;
		$[53] = t17;
	} else t17 = $[53];
	let t18;
	if ($[54] !== t11 || $[55] !== t12 || $[56] !== t13 || $[57] !== t14 || $[58] !== t15 || $[59] !== t16 || $[60] !== t17) {
		t18 = {
			getState: t11,
			composer: t12,
			delete: _temp3$1,
			reload: t13,
			speak: _temp4$1,
			stopSpeaking: _temp5$1,
			submitFeedback: _temp6$1,
			switchToBranch: t14,
			getCopyText: t15,
			part: t16,
			attachment: t17,
			setIsCopied,
			setIsHovering
		};
		$[54] = t11;
		$[55] = t12;
		$[56] = t13;
		$[57] = t14;
		$[58] = t15;
		$[59] = t16;
		$[60] = t17;
		$[61] = t18;
	} else t18 = $[61];
	return t18;
};
var MessageClient = resource(useMessageClient);
var usePartResource = (t0) => {
	const $ = c(11);
	const { part, onRespondToToolApproval } = t0;
	let t1;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = { type: "complete" };
		$[0] = t1;
	} else t1 = $[0];
	let t2;
	if ($[1] !== part) {
		t2 = {
			...part,
			status: t1
		};
		$[1] = part;
		$[2] = t2;
	} else t2 = $[2];
	const state = t2;
	let t3;
	if ($[3] !== state) {
		t3 = () => state;
		$[3] = state;
		$[4] = t3;
	} else t3 = $[4];
	let t4;
	if ($[5] !== onRespondToToolApproval || $[6] !== part) {
		t4 = (response) => {
			if (!onRespondToToolApproval) throw new Error("Runtime does not support tool approvals.");
			if (part.type !== "tool-call") throw new Error("Tried to respond to tool approval on non-tool message part");
			if (!part.approval || part.approval.approved !== void 0 || part.approval.resolution !== void 0) throw new Error("Tool call has no pending approval");
			onRespondToToolApproval(resolveToolApprovalResponse(part.approval, response));
		};
		$[5] = onRespondToToolApproval;
		$[6] = part;
		$[7] = t4;
	} else t4 = $[7];
	let t5;
	if ($[8] !== t3 || $[9] !== t4) {
		t5 = {
			getState: t3,
			addToolResult: _temp7$1,
			resumeToolCall: _temp8$1,
			respondToToolApproval: t4
		};
		$[8] = t3;
		$[9] = t4;
		$[10] = t5;
	} else t5 = $[10];
	return t5;
};
var PartResource = resource(usePartResource);
var useAttachmentResource = ({ attachment, onRemove }) => {
	return {
		getState: () => attachment,
		remove: async () => {
			onRemove?.();
		}
	};
};
var AttachmentResource = resource(useAttachmentResource);
var useQueueItemClient = ({ item, onSteer, onRemove }) => {
	return {
		getState: () => item,
		steer: onSteer,
		remove: onRemove
	};
};
var QueueItemClient = resource(useQueueItemClient);
var useComposerClientResource = (t0) => {
	const $ = c(60);
	const { type, isEditing, canCancel, isSendDisabled: t1, onCancel, onBeginEdit, onSend, message, queue } = t0;
	const isSendDisabled = t1 === void 0 ? false : t1;
	const [text, setText] = useState("");
	const [role, setRole] = useState("user");
	let t2;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t2 = {};
		$[0] = t2;
	} else t2 = $[0];
	const [runConfig, setRunConfig] = useState(t2);
	let t3;
	if ($[1] === Symbol.for("react.memo_cache_sentinel")) {
		t3 = [];
		$[1] = t3;
	} else t3 = $[1];
	const [attachments, setAttachments] = useState(t3);
	const [quote, setQuote] = useState(void 0);
	let t4;
	if ($[2] !== message) {
		t4 = () => {
			if (message) {
				setText(message.content.filter(_temp9$1).map(_temp0$1).join("\n\n"));
				setRole(message.role);
				setAttachments(message.attachments ?? []);
			}
		};
		$[2] = message;
		$[3] = t4;
	} else t4 = $[3];
	const updateFromMessage = useEffectEvent$1(t4);
	let t5;
	if ($[4] !== isEditing || $[5] !== updateFromMessage) {
		t5 = () => {
			if (isEditing) updateFromMessage();
		};
		$[4] = isEditing;
		$[5] = updateFromMessage;
		$[6] = t5;
	} else t5 = $[6];
	let t6;
	if ($[7] !== isEditing) {
		t6 = [isEditing];
		$[7] = isEditing;
		$[8] = t6;
	} else t6 = $[8];
	useEffect(t5, t6);
	let t7;
	if ($[9] !== attachments) {
		t7 = attachments.map((attachment, idx) => withKey(attachment.id, AttachmentResource({
			attachment,
			onRemove: () => {
				setAttachments(attachments.filter((_, i) => i !== idx));
			}
		})));
		$[9] = attachments;
		$[10] = t7;
	} else t7 = $[10];
	const attachmentClients = useClientLookup(t7);
	const queueItems = queue?.items ?? EMPTY_QUEUE_ITEMS;
	let t8;
	if ($[11] !== queue || $[12] !== queueItems) {
		let t9;
		if ($[14] !== queue) {
			t9 = (item) => withKey(item.id, QueueItemClient({
				item,
				onSteer: () => queue?.steer(item.id),
				onRemove: () => queue?.remove(item.id)
			}));
			$[14] = queue;
			$[15] = t9;
		} else t9 = $[15];
		t8 = queueItems.map(t9);
		$[11] = queue;
		$[12] = queueItems;
		$[13] = t8;
	} else t8 = $[13];
	const queueItemClients = useClientLookup(t8);
	let t9;
	if ($[16] !== attachments.length || $[17] !== text) {
		t9 = !text.trim() && !attachments.length;
		$[16] = attachments.length;
		$[17] = text;
		$[18] = t9;
	} else t9 = $[18];
	const isEmpty = t9;
	const t10 = isEditing && !isEmpty && !isSendDisabled;
	let t11;
	if ($[19] !== attachmentClients.state || $[20] !== canCancel || $[21] !== isEditing || $[22] !== isEmpty || $[23] !== queueItems || $[24] !== quote || $[25] !== role || $[26] !== runConfig || $[27] !== t10 || $[28] !== text || $[29] !== type) {
		t11 = {
			text,
			role,
			attachments: attachmentClients.state,
			runConfig,
			isEditing,
			canCancel,
			canSend: t10,
			attachmentAccept: "*",
			isEmpty,
			type,
			dictation: void 0,
			quote,
			queue: queueItems
		};
		$[19] = attachmentClients.state;
		$[20] = canCancel;
		$[21] = isEditing;
		$[22] = isEmpty;
		$[23] = queueItems;
		$[24] = quote;
		$[25] = role;
		$[26] = runConfig;
		$[27] = t10;
		$[28] = text;
		$[29] = type;
		$[30] = t11;
	} else t11 = $[30];
	const state = t11;
	let t12;
	if ($[31] !== state) {
		t12 = () => state;
		$[31] = state;
		$[32] = t12;
	} else t12 = $[32];
	let t13;
	if ($[33] !== attachments) {
		t13 = async (fileOrAttachment) => {
			if (fileOrAttachment instanceof File) {
				const newAttachment = {
					id: Math.random().toString(36).substring(7),
					type: "file",
					name: fileOrAttachment.name,
					contentType: fileOrAttachment.type,
					file: fileOrAttachment,
					status: { type: "complete" },
					content: []
				};
				setAttachments([...attachments, newAttachment]);
			} else {
				const newAttachment_0 = {
					id: fileOrAttachment.id ?? Math.random().toString(36).substring(7),
					type: fileOrAttachment.type ?? "document",
					name: fileOrAttachment.name,
					contentType: fileOrAttachment.contentType,
					content: fileOrAttachment.content,
					status: { type: "complete" }
				};
				setAttachments([...attachments, newAttachment_0]);
			}
		};
		$[33] = attachments;
		$[34] = t13;
	} else t13 = $[34];
	let t14;
	if ($[35] === Symbol.for("react.memo_cache_sentinel")) {
		t14 = async () => {
			setAttachments([]);
		};
		$[35] = t14;
	} else t14 = $[35];
	let t15;
	if ($[36] !== attachmentClients) {
		t15 = (selector) => {
			if ("id" in selector) return attachmentClients.get({ key: selector.id });
			return attachmentClients.get(selector);
		};
		$[36] = attachmentClients;
		$[37] = t15;
	} else t15 = $[37];
	let t16;
	if ($[38] === Symbol.for("react.memo_cache_sentinel")) {
		t16 = async () => {
			setText("");
			setRole("user");
			setRunConfig({});
			setAttachments([]);
			setQuote(void 0);
		};
		$[38] = t16;
	} else t16 = $[38];
	let t17;
	if ($[39] !== attachments || $[40] !== onSend || $[41] !== queue || $[42] !== quote || $[43] !== role || $[44] !== runConfig || $[45] !== state || $[46] !== text) {
		t17 = (opts) => {
			if (!state.canSend) return;
			const currentQuote = quote;
			const composedMessage = {
				role,
				content: text ? [{
					type: "text",
					text
				}] : [],
				attachments,
				createdAt: /* @__PURE__ */ new Date(),
				parentId: null,
				sourceId: null,
				runConfig,
				startRun: opts?.startRun,
				metadata: { custom: { ...currentQuote ? { quote: currentQuote } : {} } }
			};
			if (queue) queue.enqueue(composedMessage, { steer: opts?.steer ?? false });
			else onSend?.(composedMessage);
			setText("");
			setAttachments([]);
			setQuote(void 0);
		};
		$[39] = attachments;
		$[40] = onSend;
		$[41] = queue;
		$[42] = quote;
		$[43] = role;
		$[44] = runConfig;
		$[45] = state;
		$[46] = text;
		$[47] = t17;
	} else t17 = $[47];
	let t18;
	if ($[48] !== onBeginEdit) {
		t18 = () => {
			onBeginEdit?.();
		};
		$[48] = onBeginEdit;
		$[49] = t18;
	} else t18 = $[49];
	let t19;
	if ($[50] !== queueItemClients) {
		t19 = (selector_0) => queueItemClients.get(selector_0);
		$[50] = queueItemClients;
		$[51] = t19;
	} else t19 = $[51];
	let t20;
	if ($[52] !== onCancel || $[53] !== t12 || $[54] !== t13 || $[55] !== t15 || $[56] !== t17 || $[57] !== t18 || $[58] !== t19) {
		t20 = {
			getState: t12,
			setText,
			setRole,
			setRunConfig,
			addAttachment: t13,
			clearAttachments: t14,
			attachment: t15,
			reset: t16,
			send: t17,
			cancel: onCancel,
			beginEdit: t18,
			startDictation: _temp1$1,
			stopDictation: _temp10,
			setQuote,
			queueItem: t19
		};
		$[52] = onCancel;
		$[53] = t12;
		$[54] = t13;
		$[55] = t15;
		$[56] = t17;
		$[57] = t18;
		$[58] = t19;
		$[59] = t20;
	} else t20 = $[59];
	return t20;
};
var ComposerClientResource = resource(useComposerClientResource);
var useExternalThread = (t0) => {
	const $ = c(61);
	const { messages, isRunning: t1, isSendDisabled: t2, onNew, onEdit, onReload, onStartRun, onCancel, queue, branches, onRespondToToolApproval } = t0;
	const isRunning = t1 === void 0 ? false : t1;
	const isSendDisabled = t2 === void 0 ? false : t2;
	let t3;
	if ($[0] !== messages || $[1] !== onReload || $[2] !== queue) {
		t3 = (messageId) => {
			const messageIndex = messages.findIndex((m) => m.id === messageId);
			if (messageIndex === -1) return;
			const parentId = messageIndex > 0 ? messages[messageIndex - 1].id : null;
			queue?.clear("reload");
			onReload?.(parentId);
		};
		$[0] = messages;
		$[1] = onReload;
		$[2] = queue;
		$[3] = t3;
	} else t3 = $[3];
	const handleReload = t3;
	let t4;
	if ($[4] !== branches || $[5] !== handleReload || $[6] !== messages || $[7] !== onEdit || $[8] !== onRespondToToolApproval || $[9] !== queue) {
		let t5;
		if ($[11] !== branches || $[12] !== handleReload || $[13] !== onEdit || $[14] !== onRespondToToolApproval || $[15] !== queue) {
			t5 = (msg, index) => {
				const props = {
					message: msg,
					index,
					onReload: () => handleReload(msg.id),
					queue,
					branches,
					onRespondToToolApproval
				};
				if (onEdit) props.onEdit = onEdit;
				return withKey(msg.id, MessageClient(props));
			};
			$[11] = branches;
			$[12] = handleReload;
			$[13] = onEdit;
			$[14] = onRespondToToolApproval;
			$[15] = queue;
			$[16] = t5;
		} else t5 = $[16];
		t4 = messages.map(t5);
		$[4] = branches;
		$[5] = handleReload;
		$[6] = messages;
		$[7] = onEdit;
		$[8] = onRespondToToolApproval;
		$[9] = queue;
		$[10] = t4;
	} else t4 = $[10];
	const messageClients = useClientLookup(t4);
	let t5;
	if ($[17] !== onCancel || $[18] !== queue) {
		t5 = () => {
			queue?.clear("cancel-run");
			onCancel?.();
		};
		$[17] = onCancel;
		$[18] = queue;
		$[19] = t5;
	} else t5 = $[19];
	const handleCancelRun = t5;
	let t6;
	if ($[20] !== onNew) {
		t6 = (message) => {
			onNew?.(message);
		};
		$[20] = onNew;
		$[21] = t6;
	} else t6 = $[21];
	const handleSendNew = t6;
	let t7;
	if ($[22] !== handleCancelRun || $[23] !== handleSendNew || $[24] !== isRunning || $[25] !== isSendDisabled || $[26] !== queue) {
		t7 = ComposerClientResource({
			type: "thread",
			isEditing: true,
			canCancel: isRunning,
			isSendDisabled,
			onCancel: handleCancelRun,
			onSend: handleSendNew,
			queue
		});
		$[22] = handleCancelRun;
		$[23] = handleSendNew;
		$[24] = isRunning;
		$[25] = isSendDisabled;
		$[26] = queue;
		$[27] = t7;
	} else t7 = $[27];
	const composerClient = useClientResource(t7);
	const hasQueue = !!queue;
	const hasBranches = !!branches;
	let t8;
	if ($[28] !== messageClients.state) {
		t8 = messageClients.state.map(_temp11);
		$[28] = messageClients.state;
		$[29] = t8;
	} else t8 = $[29];
	const messageStates = t8;
	const t9 = messages.length === 0;
	let t10;
	if ($[30] !== hasBranches || $[31] !== hasQueue || $[32] !== isRunning) {
		t10 = {
			edit: false,
			delete: false,
			reload: false,
			cancel: isRunning,
			speech: false,
			attachments: false,
			feedback: false,
			voice: false,
			switchToBranch: hasBranches,
			switchBranchDuringRun: false,
			unstable_copy: false,
			dictation: false,
			queue: hasQueue
		};
		$[30] = hasBranches;
		$[31] = hasQueue;
		$[32] = isRunning;
		$[33] = t10;
	} else t10 = $[33];
	let t11;
	let t12;
	if ($[34] === Symbol.for("react.memo_cache_sentinel")) {
		t11 = {};
		t12 = [];
		$[34] = t11;
		$[35] = t12;
	} else {
		t11 = $[34];
		t12 = $[35];
	}
	let t13;
	if ($[36] !== composerClient.state || $[37] !== isRunning || $[38] !== messageStates || $[39] !== t10 || $[40] !== t9) {
		t13 = {
			isEmpty: t9,
			isDisabled: false,
			isLoading: false,
			isRunning,
			capabilities: t10,
			messages: messageStates,
			state: t11,
			suggestions: t12,
			extras: void 0,
			speech: void 0,
			voice: void 0,
			composer: composerClient.state
		};
		$[36] = composerClient.state;
		$[37] = isRunning;
		$[38] = messageStates;
		$[39] = t10;
		$[40] = t9;
		$[41] = t13;
	} else t13 = $[41];
	const state = t13;
	let t14;
	if ($[42] !== state) {
		t14 = () => state;
		$[42] = state;
		$[43] = t14;
	} else t14 = $[43];
	let t15;
	if ($[44] !== composerClient.methods) {
		t15 = () => composerClient.methods;
		$[44] = composerClient.methods;
		$[45] = t15;
	} else t15 = $[45];
	let t16;
	if ($[46] !== messages || $[47] !== onNew || $[48] !== queue) {
		t16 = (message_0) => {
			const appendMessage = typeof message_0 === "string" ? {
				createdAt: /* @__PURE__ */ new Date(),
				parentId: messages.at(-1)?.id ?? null,
				sourceId: null,
				runConfig: {},
				role: "user",
				content: [{
					type: "text",
					text: message_0
				}],
				attachments: [],
				metadata: { custom: {} }
			} : {
				createdAt: message_0.createdAt ?? /* @__PURE__ */ new Date(),
				parentId: message_0.parentId ?? messages.at(-1)?.id ?? null,
				sourceId: message_0.sourceId ?? null,
				role: message_0.role ?? "user",
				content: message_0.content,
				attachments: message_0.attachments ?? [],
				metadata: message_0.metadata ?? { custom: {} },
				runConfig: message_0.runConfig ?? {},
				startRun: message_0.startRun
			};
			if (queue) queue.enqueue(appendMessage, { steer: false });
			else onNew?.(appendMessage);
		};
		$[46] = messages;
		$[47] = onNew;
		$[48] = queue;
		$[49] = t16;
	} else t16 = $[49];
	let t17;
	if ($[50] !== onStartRun) {
		t17 = () => {
			onStartRun?.();
		};
		$[50] = onStartRun;
		$[51] = t17;
	} else t17 = $[51];
	let t18;
	if ($[52] !== messageClients) {
		t18 = (selector) => {
			if ("id" in selector) return messageClients.get({ key: selector.id });
			return messageClients.get(selector);
		};
		$[52] = messageClients;
		$[53] = t18;
	} else t18 = $[53];
	let t19;
	if ($[54] !== handleCancelRun || $[55] !== t14 || $[56] !== t15 || $[57] !== t16 || $[58] !== t17 || $[59] !== t18) {
		t19 = {
			getState: t14,
			composer: t15,
			append: t16,
			deleteMessage: _temp12,
			startRun: t17,
			resumeRun: _temp13,
			cancelRun: handleCancelRun,
			getModelContext: _temp14,
			export: _temp15,
			import: _temp16,
			reset: _temp17,
			message: t18,
			stopSpeaking: _temp18,
			connectVoice: _temp19,
			disconnectVoice: _temp20,
			getVoiceVolume: _temp21,
			subscribeVoiceVolume: _temp23,
			muteVoice: _temp24,
			unmuteVoice: _temp25
		};
		$[54] = handleCancelRun;
		$[55] = t14;
		$[56] = t15;
		$[57] = t16;
		$[58] = t17;
		$[59] = t18;
		$[60] = t19;
	} else t19 = $[60];
	return t19;
};
var ExternalThread = resource(useExternalThread);
attachTransformScopes(useExternalThread, (scopes, parent) => {
	if (!scopes.threads && parent.threads.source === null) {
		const threadElement = scopes.thread;
		scopes.threads = SingleThreadList({ thread: threadElement });
		scopes.thread = Derived({
			source: "threads",
			query: { type: "main" },
			get: (aui) => aui.threads().thread("main")
		});
	}
	if (!scopes.threadListItem && parent.threadListItem.source === null) scopes.threadListItem = Derived({
		source: "threads",
		query: { type: "main" },
		get: (aui) => aui.threads().item("main")
	});
	scopes.composer ??= Derived({
		source: "thread",
		query: {},
		get: (aui) => aui.thread().composer()
	});
	if (!scopes.modelContext && parent.modelContext.source === null) scopes.modelContext = ModelContext();
	if (!scopes.tools && parent.tools.source === null) scopes.tools = Tools({});
	if (!scopes.dataRenderers && parent.dataRenderers.source === null) scopes.dataRenderers = DataRenderers();
	if (!scopes.suggestions && parent.suggestions.source === null) scopes.suggestions = Suggestions();
});
function _temp$1() {}
function _temp2$1(attachment) {
	return withKey(attachment.id, AttachmentResource({
		attachment,
		onRemove: _temp$1
	}));
}
function _temp3$1() {}
function _temp4$1() {}
function _temp5$1() {}
function _temp6$1() {}
function _temp7$1() {}
function _temp8$1() {}
function _temp9$1(part) {
	return part.type === "text";
}
function _temp0$1(part_0) {
	return "text" in part_0 ? part_0.text : "";
}
function _temp1$1() {}
function _temp10() {}
function _temp11(s, idx, arr) {
	return {
		...s,
		isLast: idx === arr.length - 1
	};
}
function _temp12() {}
function _temp13() {}
function _temp14() {
	return {
		tools: {},
		config: {}
	};
}
function _temp15() {
	return { messages: [] };
}
function _temp16() {}
function _temp17() {}
function _temp18() {}
function _temp19() {}
function _temp20() {}
function _temp21() {
	return 0;
}
function _temp22() {}
function _temp23() {
	return _temp22;
}
function _temp24() {}
function _temp25() {}
//#endregion
//#region node_modules/@assistant-ui/react/dist/client/InMemoryThreadList.js
var RESOLVED_PROMISE = Promise.resolve();
var useThreadListItemClient = (props) => {
	const $ = c(17);
	const { data, onSwitchTo, onUpdateCustom, onArchive, onUnarchive, onDelete } = props;
	let t0;
	if ($[0] !== data.custom || $[1] !== data.id || $[2] !== data.status || $[3] !== data.title) {
		t0 = {
			id: data.id,
			remoteId: void 0,
			externalId: void 0,
			title: data.title,
			status: data.status,
			custom: data.custom
		};
		$[0] = data.custom;
		$[1] = data.id;
		$[2] = data.status;
		$[3] = data.title;
		$[4] = t0;
	} else t0 = $[4];
	const state = t0;
	let t1;
	if ($[5] !== state) {
		t1 = () => state;
		$[5] = state;
		$[6] = t1;
	} else t1 = $[6];
	let t2;
	if ($[7] !== data.id) {
		t2 = async () => ({
			remoteId: data.id,
			externalId: void 0
		});
		$[7] = data.id;
		$[8] = t2;
	} else t2 = $[8];
	let t3;
	if ($[9] !== onArchive || $[10] !== onDelete || $[11] !== onSwitchTo || $[12] !== onUnarchive || $[13] !== onUpdateCustom || $[14] !== t1 || $[15] !== t2) {
		t3 = {
			getState: t1,
			switchTo: onSwitchTo,
			rename: _temp,
			updateCustom: onUpdateCustom,
			archive: onArchive,
			unarchive: onUnarchive,
			delete: onDelete,
			generateTitle: _temp2,
			initialize: t2,
			detach: _temp3
		};
		$[9] = onArchive;
		$[10] = onDelete;
		$[11] = onSwitchTo;
		$[12] = onUnarchive;
		$[13] = onUpdateCustom;
		$[14] = t1;
		$[15] = t2;
		$[16] = t3;
	} else t3 = $[16];
	return t3;
};
var ThreadListItemClient = resource(useThreadListItemClient);
var useInMemoryThreadList = (props) => {
	const $ = c(53);
	const { thread: threadFactory, onSwitchToThread, onSwitchToNewThread } = props;
	const [mainThreadId, setMainThreadId] = useState("main");
	const [threads, setThreads] = useState(_temp4);
	let t0;
	if ($[0] !== onSwitchToThread) {
		t0 = (threadId) => {
			setMainThreadId(threadId);
			onSwitchToThread?.(threadId);
		};
		$[0] = onSwitchToThread;
		$[1] = t0;
	} else t0 = $[1];
	const handleSwitchToThread = t0;
	let t1;
	if ($[2] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = (threadId_0) => {
			setThreads((prev) => prev.map((t) => t.id === threadId_0 ? {
				...t,
				status: "archived"
			} : t));
		};
		$[2] = t1;
	} else t1 = $[2];
	const handleArchive = t1;
	let t2;
	if ($[3] === Symbol.for("react.memo_cache_sentinel")) {
		t2 = (threadId_1) => {
			setThreads((prev_0) => prev_0.map((t_0) => t_0.id === threadId_1 ? {
				...t_0,
				status: "regular"
			} : t_0));
		};
		$[3] = t2;
	} else t2 = $[3];
	const handleUnarchive = t2;
	let t3;
	if ($[4] === Symbol.for("react.memo_cache_sentinel")) {
		t3 = (threadId_2, custom) => {
			setThreads((prev_1) => prev_1.map((t_1) => t_1.id === threadId_2 ? {
				...t_1,
				custom
			} : t_1));
		};
		$[4] = t3;
	} else t3 = $[4];
	const handleUpdateCustom = t3;
	let t4;
	if ($[5] !== mainThreadId || $[6] !== threads) {
		t4 = (threadId_3) => {
			setThreads((prev_2) => prev_2.filter((t_2) => t_2.id !== threadId_3));
			if (mainThreadId === threadId_3) setMainThreadId(threads.filter((t_3) => t_3.id !== threadId_3)[0]?.id || "main");
		};
		$[5] = mainThreadId;
		$[6] = threads;
		$[7] = t4;
	} else t4 = $[7];
	const handleDelete = t4;
	let t5;
	if ($[8] !== onSwitchToNewThread) {
		t5 = () => {
			const newId = `thread-${Date.now()}`;
			setThreads((prev_3) => [...prev_3, {
				id: newId,
				title: "New Thread",
				status: "regular"
			}]);
			setMainThreadId(newId);
			onSwitchToNewThread?.();
		};
		$[8] = onSwitchToNewThread;
		$[9] = t5;
	} else t5 = $[9];
	const handleSwitchToNewThread = t5;
	let t6;
	if ($[10] !== handleDelete || $[11] !== handleSwitchToThread || $[12] !== threads) {
		let t7;
		if ($[14] !== handleDelete || $[15] !== handleSwitchToThread) {
			t7 = (t_4) => withKey(t_4.id, ThreadListItemClient({
				data: t_4,
				onSwitchTo: () => handleSwitchToThread(t_4.id),
				onUpdateCustom: (custom_0) => handleUpdateCustom(t_4.id, custom_0),
				onArchive: () => handleArchive(t_4.id),
				onUnarchive: () => handleUnarchive(t_4.id),
				onDelete: () => handleDelete(t_4.id)
			}));
			$[14] = handleDelete;
			$[15] = handleSwitchToThread;
			$[16] = t7;
		} else t7 = $[16];
		t6 = threads.map(t7);
		$[10] = handleDelete;
		$[11] = handleSwitchToThread;
		$[12] = threads;
		$[13] = t6;
	} else t6 = $[13];
	const threadListItems = useClientLookup(t6);
	let t7;
	if ($[17] !== mainThreadId || $[18] !== threadFactory) {
		t7 = threadFactory(mainThreadId);
		$[17] = mainThreadId;
		$[18] = threadFactory;
		$[19] = t7;
	} else t7 = $[19];
	const mainThreadClient = useClientResource(t7);
	let t10;
	let t11;
	let t12;
	let t13;
	let t14;
	let t8;
	let t9;
	if ($[20] !== mainThreadId || $[21] !== threads) {
		const regularThreads = threads.filter(_temp5);
		const archivedThreads = threads.filter(_temp6);
		t8 = mainThreadId;
		t9 = null;
		t10 = false;
		t11 = false;
		t12 = false;
		t13 = regularThreads.map(_temp7);
		t14 = archivedThreads.map(_temp8);
		$[20] = mainThreadId;
		$[21] = threads;
		$[22] = t10;
		$[23] = t11;
		$[24] = t12;
		$[25] = t13;
		$[26] = t14;
		$[27] = t8;
		$[28] = t9;
	} else {
		t10 = $[22];
		t11 = $[23];
		t12 = $[24];
		t13 = $[25];
		t14 = $[26];
		t8 = $[27];
		t9 = $[28];
	}
	let t15;
	if ($[29] !== mainThreadClient.state || $[30] !== t10 || $[31] !== t11 || $[32] !== t12 || $[33] !== t13 || $[34] !== t14 || $[35] !== t8 || $[36] !== t9 || $[37] !== threadListItems.state) {
		t15 = {
			mainThreadId: t8,
			newThreadId: t9,
			isLoading: t10,
			isLoadingMore: t11,
			hasMore: t12,
			threadIds: t13,
			archivedThreadIds: t14,
			threadItems: threadListItems.state,
			main: mainThreadClient.state
		};
		$[29] = mainThreadClient.state;
		$[30] = t10;
		$[31] = t11;
		$[32] = t12;
		$[33] = t13;
		$[34] = t14;
		$[35] = t8;
		$[36] = t9;
		$[37] = threadListItems.state;
		$[38] = t15;
	} else t15 = $[38];
	const state = t15;
	let t16;
	if ($[39] !== state) {
		t16 = () => state;
		$[39] = state;
		$[40] = t16;
	} else t16 = $[40];
	let t17;
	if ($[41] !== mainThreadId || $[42] !== threadListItems || $[43] !== threads) {
		t17 = (selector) => {
			if (selector === "main") {
				const index = threads.findIndex((t_9) => t_9.id === mainThreadId);
				return threadListItems.get({ index: index === -1 ? 0 : index });
			}
			if ("id" in selector) {
				const index_0 = threads.findIndex((t_10) => t_10.id === selector.id);
				return threadListItems.get({ index: index_0 });
			}
			return threadListItems.get(selector);
		};
		$[41] = mainThreadId;
		$[42] = threadListItems;
		$[43] = threads;
		$[44] = t17;
	} else t17 = $[44];
	let t18;
	if ($[45] !== mainThreadClient.methods) {
		t18 = () => mainThreadClient.methods;
		$[45] = mainThreadClient.methods;
		$[46] = t18;
	} else t18 = $[46];
	let t19;
	if ($[47] !== handleSwitchToNewThread || $[48] !== handleSwitchToThread || $[49] !== t16 || $[50] !== t17 || $[51] !== t18) {
		t19 = {
			getState: t16,
			switchToThread: handleSwitchToThread,
			switchToNewThread: handleSwitchToNewThread,
			getLoadThreadsPromise: _temp9,
			reload: _temp0,
			loadMore: _temp1,
			item: t17,
			thread: t18
		};
		$[47] = handleSwitchToNewThread;
		$[48] = handleSwitchToThread;
		$[49] = t16;
		$[50] = t17;
		$[51] = t18;
		$[52] = t19;
	} else t19 = $[52];
	return t19;
};
var InMemoryThreadList = resource(useInMemoryThreadList);
attachTransformScopes(useInMemoryThreadList, (scopes, parent) => {
	scopes.thread ??= Derived({
		source: "threads",
		query: { type: "main" },
		get: (aui) => aui.threads().thread("main")
	});
	scopes.threadListItem ??= Derived({
		source: "threads",
		query: { type: "main" },
		get: (aui) => aui.threads().item("main")
	});
	scopes.composer ??= Derived({
		source: "thread",
		query: {},
		get: (aui) => aui.threads().thread("main").composer()
	});
	if (!scopes.modelContext && parent.modelContext.source === null) scopes.modelContext = ModelContext();
	if (!scopes.tools && parent.tools.source === null) scopes.tools = Tools({});
	if (!scopes.dataRenderers && parent.dataRenderers.source === null) scopes.dataRenderers = DataRenderers();
	if (!scopes.suggestions && parent.suggestions.source === null) scopes.suggestions = Suggestions();
});
function _temp() {}
function _temp2() {}
function _temp3() {}
function _temp4() {
	return [{
		id: "main",
		title: "Main Thread",
		status: "regular"
	}];
}
function _temp5(t_5) {
	return t_5.status === "regular";
}
function _temp6(t_6) {
	return t_6.status === "archived";
}
function _temp7(t_7) {
	return t_7.id;
}
function _temp8(t_8) {
	return t_8.id;
}
function _temp9() {
	return RESOLVED_PROMISE;
}
function _temp0() {
	return RESOLVED_PROMISE;
}
function _temp1() {
	return RESOLVED_PROMISE;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/internal.js
var internal_exports = /* @__PURE__ */ __exportAll({
	AssistantRuntimeImpl: () => AssistantRuntimeImpl,
	BaseAssistantRuntimeCore: () => BaseAssistantRuntimeCore,
	CompositeContextProvider: () => CompositeContextProvider,
	DefaultThreadComposerRuntimeCore: () => DefaultThreadComposerRuntimeCore,
	MessageRepository: () => MessageRepository,
	ThreadRuntimeImpl: () => ThreadRuntimeImpl,
	getAutoStatus: () => getAutoStatus,
	splitLocalRuntimeOptions: () => splitLocalRuntimeOptions,
	useComposerInputPluginRegistryOptional: () => useComposerInputPluginRegistryOptional,
	useSmooth: () => useSmooth,
	useSmoothStatus: () => useSmoothStatus,
	withSmoothContextProvider: () => withSmoothContextProvider
});
//#endregion
//#region node_modules/@assistant-ui/react/dist/unstable/useMentionAdapter.js
/**
* @deprecated Under active development and might change without notice.
*
* Creates a spreadable `{ adapter, directive }` bundle for `@` mentions.
* Supports tools registered in model context, explicit items, or both —
* flat or categorized.
*
* @example
* ```tsx
* const mention = unstable_useMentionAdapter();
* <ComposerTriggerPopover char="@" {...mention} />
* ```
*/
function unstable_useMentionAdapter(options) {
	const aui = useAui();
	const items = options?.items;
	const categories = options?.categories;
	const includeTools = options?.includeModelContextTools ?? (!items && !categories);
	const toolsConfig = typeof includeTools === "object" ? includeTools : void 0;
	const wantsTools = includeTools !== false;
	const formatter = options?.formatter;
	const onInserted = options?.onInserted;
	return {
		adapter: useMemo(() => {
			const getModelContextTools = () => {
				if (!wantsTools) return [];
				const tools = aui.thread().getModelContext().tools;
				if (!tools) return [];
				const formatLabel = toolsConfig?.formatLabel;
				const defaultIcon = toolsConfig?.icon;
				return Object.entries(tools).map(([name, tool]) => toTriggerItem({
					id: name,
					type: "tool",
					label: formatLabel ? formatLabel(name) : name,
					description: tool.description ?? void 0,
					icon: defaultIcon
				}));
			};
			if (categories && categories.length > 0) {
				const groups = categories.map((cat) => ({
					id: cat.id,
					label: cat.label,
					items: cat.items.map(toTriggerItem)
				}));
				let toolCategory = null;
				if (wantsTools) {
					const toolItems = getModelContextTools();
					if (toolItems.length > 0) toolCategory = {
						id: toolsConfig?.category?.id ?? "tools",
						label: toolsConfig?.category?.label ?? "Tools",
						items: toolItems
					};
				}
				const allGroups = toolCategory ? [...groups, toolCategory] : groups;
				return {
					categories: () => allGroups.map(({ id, label }) => ({
						id,
						label
					})),
					categoryItems: (id) => allGroups.find((g) => g.id === id)?.items ?? [],
					search: (query) => {
						const lower = query.toLowerCase();
						return allGroups.flatMap((g) => g.items).filter((item) => matchesQuery$1(item, lower));
					}
				};
			}
			const flatItems = (items ?? []).map(toTriggerItem);
			const getFlatPool = () => {
				if (!wantsTools) return flatItems;
				const toolItems = getModelContextTools();
				const seen = new Set(flatItems.map((i) => i.id));
				return [...flatItems, ...toolItems.filter((t) => !seen.has(t.id))];
			};
			return {
				categories: () => [],
				categoryItems: () => [],
				search: (query) => {
					const lower = query.toLowerCase();
					return getFlatPool().filter((item) => matchesQuery$1(item, lower));
				}
			};
		}, [
			aui,
			items,
			categories,
			wantsTools,
			toolsConfig
		]),
		directive: useMemo(() => ({
			formatter: formatter ?? unstable_defaultDirectiveFormatter,
			...onInserted ? { onInserted } : {}
		}), [formatter, onInserted]),
		...options?.iconMap ? { iconMap: options.iconMap } : {},
		...options?.fallbackIcon ? { fallbackIcon: options.fallbackIcon } : {}
	};
}
function toTriggerItem(m) {
	const metadata = m.icon !== void 0 ? {
		...m.metadata ?? {},
		icon: m.icon
	} : m.metadata;
	return {
		id: m.id,
		type: m.type,
		label: m.label,
		...m.description !== void 0 ? { description: m.description } : {},
		...metadata !== void 0 ? { metadata } : {}
	};
}
function matchesQuery$1(item, lower) {
	if (!lower) return true;
	if (item.id.toLowerCase().includes(lower)) return true;
	if (item.label.toLowerCase().includes(lower)) return true;
	if (item.description?.toLowerCase().includes(lower)) return true;
	return false;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/unstable/useSlashCommandAdapter.js
/**
* @deprecated Under active development and may change without notice.
*
* Bundles slash command definitions (with inline `execute` callbacks) into
* `{adapter, action}` that plug directly into `ComposerTriggerPopover`.
* `execute` stays in the hook closure and is never attached to the returned
* `TriggerItem`, keeping items serializable.
*
* @example
* ```tsx
* const slash = unstable_useSlashCommandAdapter({
*   commands: [
*     { id: "summarize", execute: () => runSummarize(), icon: "FileText" },
*     { id: "translate", execute: () => runTranslate(), icon: "Languages" },
*   ],
* });
*
* <ComposerTriggerPopover char="/" {...slash} />
* ```
*/
function unstable_useSlashCommandAdapter(options) {
	const { commands, removeOnExecute } = options;
	const commandsRef = useRef(commands);
	commandsRef.current = commands;
	return useMemo(() => {
		return {
			adapter: {
				categories: () => [],
				categoryItems: () => [],
				search: (query) => {
					const lower = query.toLowerCase();
					return commandsRef.current.filter((c) => matchesQuery(c, lower)).map(toItem);
				}
			},
			action: {
				onExecute: (item) => {
					commandsRef.current.find((c) => c.id === item.id)?.execute();
				},
				...removeOnExecute !== void 0 ? { removeOnExecute } : {}
			},
			...options.iconMap ? { iconMap: options.iconMap } : {},
			...options.fallbackIcon ? { fallbackIcon: options.fallbackIcon } : {}
		};
	}, [
		removeOnExecute,
		options.iconMap,
		options.fallbackIcon
	]);
}
function toItem(cmd) {
	return {
		id: cmd.id,
		type: "command",
		label: cmd.label ?? `/${cmd.id}`,
		...cmd.description !== void 0 ? { description: cmd.description } : {},
		...cmd.icon !== void 0 ? { metadata: { icon: cmd.icon } } : {}
	};
}
function matchesQuery(cmd, lower) {
	if (!lower) return true;
	if (cmd.id.toLowerCase().includes(lower)) return true;
	if (cmd.label?.toLowerCase().includes(lower)) return true;
	if (cmd.description?.toLowerCase().includes(lower)) return true;
	return false;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/unstable/useLiveCompletionAdapter.js
/** Sentinel that no real query (including the empty string) equals, so the first query always fetches. */
var NO_QUERY = "\0";
/**
* @deprecated Under active development and may change without notice.
*
* Bridges an async completion source (a server search, a gateway RPC) into the
* synchronous `Unstable_TriggerAdapter` that `ComposerTriggerPopover` consumes.
* `search(query)` returns the last fetched items synchronously and schedules a
* debounced fetch when the query changes; when results arrive the returned
* `adapter` identity changes, which re-runs the popover's lookup so the fresh
* items render. This is a search-only adapter (`categories` are empty).
*
* `isLoading` is `true` while a fetch is in flight. Pass it to the popover's
* `isLoading` prop to render a loading state.
*
* @example
* ```tsx
* const mentions = unstable_useLiveCompletionAdapter({
*   fetcher: (query) => searchUsers(query),
* });
*
* <ComposerTriggerPopover
*   char="@"
*   adapter={mentions.adapter}
*   isLoading={mentions.isLoading}
*   directive={{ onInserted }}
* />
* ```
*/
function unstable_useLiveCompletionAdapter(options) {
	const { fetcher, debounceMs = 60, enabled = true } = options;
	const [state, setState] = useState({
		query: NO_QUERY,
		items: []
	});
	const [isLoading, setIsLoading] = useState(false);
	const fetcherRef = useRef(fetcher);
	fetcherRef.current = fetcher;
	const timerRef = useRef(null);
	const tokenRef = useRef(0);
	const pendingQueryRef = useRef(null);
	const cancelTimer = useCallback(() => {
		if (timerRef.current !== null) {
			clearTimeout(timerRef.current);
			timerRef.current = null;
		}
	}, []);
	const scheduleFetch = useCallback((query) => {
		if (!enabled) return;
		if (pendingQueryRef.current === query) return;
		pendingQueryRef.current = query;
		cancelTimer();
		const token = ++tokenRef.current;
		setIsLoading(true);
		timerRef.current = setTimeout(() => {
			timerRef.current = null;
			fetcherRef.current(query).then((items) => {
				if (token !== tokenRef.current) return;
				setState({
					query,
					items
				});
				setIsLoading(false);
			}, () => {
				if (token !== tokenRef.current) return;
				setState({
					query,
					items: []
				});
				setIsLoading(false);
			});
		}, debounceMs);
	}, [
		enabled,
		debounceMs,
		cancelTimer
	]);
	const invalidatePending = useCallback(() => {
		cancelTimer();
		pendingQueryRef.current = null;
		tokenRef.current += 1;
		setIsLoading(false);
	}, [cancelTimer]);
	useEffect(() => {
		if (enabled) return;
		invalidatePending();
		setState((s) => s.query === NO_QUERY ? s : {
			query: NO_QUERY,
			items: []
		});
	}, [enabled, invalidatePending]);
	useEffect(() => cancelTimer, [cancelTimer]);
	return {
		adapter: useMemo(() => ({
			categories: () => [],
			categoryItems: () => [],
			search: (query) => {
				if (query !== state.query) queueMicrotask(() => scheduleFetch(query));
				else if (pendingQueryRef.current !== null && pendingQueryRef.current !== query) queueMicrotask(invalidatePending);
				return state.items;
			}
		}), [
			state,
			scheduleFetch,
			invalidatePending
		]),
		isLoading
	};
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/unstable/useComposerInputHistory.js
var deriveHistory = (messages) => {
	const entries = [];
	for (let i = messages.length - 1; i >= 0; i--) {
		const message = messages[i];
		if (message.role !== "user") continue;
		const text = getThreadMessageText(message).trim();
		if (!text) continue;
		if (entries[entries.length - 1] === text) continue;
		entries.push(text);
	}
	return entries;
};
var isOnFirstLine = (value, caret) => !value.slice(0, caret).includes("\n");
var isOnLastLine = (value, caret) => !value.slice(caret).includes("\n");
/**
* @deprecated Under active development and might change without notice.
*
* Terminal-style input history for the thread composer: ArrowUp on an
* empty draft recalls previously sent user messages (newest first),
* ArrowDown steps back toward the newest and finally restores the draft
* that was being typed when browsing started.
*
* Recall only triggers when the caret is on the first/last line with no
* selection, so multi-line editing keeps native arrow behavior. The
* handler yields to an open mention/slash popover, to IME composition,
* to modifier keys, and to consumer handlers that already called
* `preventDefault`. It is inert on edit composers.
*
* @example
* ```tsx
* const history = unstable_useComposerInputHistory();
* <ComposerPrimitive.Input {...history} />
* ```
*/
function unstable_useComposerInputHistory() {
	const aui = useAui();
	const popoverCtx = useTriggerPopoverRootContextOptional();
	const browseRef = useRef(null);
	useEffect(() => {
		if (aui.composer().getState().type !== "thread") return void 0;
		return aui.on("threadListItem.switchedTo", () => {
			browseRef.current = null;
		});
	}, [aui]);
	const onKeyDown = useCallback((e) => {
		if (e.defaultPrevented) return;
		if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
		if (e.nativeEvent.isComposing) return;
		if (e.shiftKey || e.ctrlKey || e.metaKey || e.altKey) return;
		if (popoverCtx && popoverCtx.getActiveAria() !== null) return;
		if (aui.composer().getState().type !== "thread") return;
		const textarea = e.currentTarget;
		const { selectionStart, selectionEnd, value } = textarea;
		if (selectionStart !== selectionEnd) return;
		if (browseRef.current && value !== browseRef.current.lastRecalledText) browseRef.current = null;
		const browse = browseRef.current;
		const commitText = (text) => {
			flushTapSync(() => aui.composer().setText(text));
			requestAnimationFrame(() => {
				textarea.setSelectionRange(text.length, text.length);
			});
			e.preventDefault();
		};
		const recall = (history, cursor, draftSnapshot) => {
			const entry = history[cursor];
			if (entry === void 0) {
				e.preventDefault();
				return;
			}
			browseRef.current = {
				cursor,
				draftSnapshot,
				lastRecalledText: entry
			};
			commitText(entry);
		};
		if (e.key === "ArrowUp") {
			if (!isOnFirstLine(value, selectionStart)) return;
			if (!browse) {
				if (value.trim() !== "") return;
				const history = deriveHistory(aui.thread().getState().messages);
				if (history.length === 0) return;
				recall(history, 0, value);
				return;
			}
			const history = deriveHistory(aui.thread().getState().messages);
			const next = browse.cursor + 1;
			if (next >= history.length) {
				e.preventDefault();
				return;
			}
			recall(history, next, browse.draftSnapshot);
			return;
		}
		if (!browse) return;
		if (!isOnLastLine(value, selectionEnd)) return;
		const next = browse.cursor - 1;
		if (next < 0) {
			browseRef.current = null;
			commitText(browse.draftSnapshot);
			return;
		}
		recall(deriveHistory(aui.thread().getState().messages), next, browse.draftSnapshot);
	}, [aui, popoverCtx]);
	return useMemo(() => ({ onKeyDown }), [onKeyDown]);
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/mcp-apps/utils.js
/**
* Returns MCP app metadata for a tool-call part that points at a `ui://`
* resource.
*
* Returns `undefined` when the part has no MCP app metadata or the metadata
* does not reference an assistant-ui MCP app resource.
*/
function getMcpAppFromToolPart(part) {
	const app = part.mcp?.app;
	if (!app) return void 0;
	if (!isMcpAppUri(app.resourceUri)) return void 0;
	return app;
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/utils/json/is-json.js
function isRecord(value) {
	return value != null && typeof value === "object" && !Array.isArray(value);
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/mcp-apps/bridge.js
var VALID_DISPLAY_MODES = [
	"inline",
	"fullscreen",
	"pip"
];
var DEFAULT_HOST_INFO = {
	name: "assistant-ui",
	version: "0.1"
};
var METHOD_ALIASES = {
	"ui/notifications/initialized": "notifications/initialized",
	"ui/notifications/size-changed": "notifications/size_changed",
	"ui/request-display-mode": "requestDisplayMode",
	"ui/open-link": "openLink",
	"ui/update-model-context": "updateModelContext",
	"ui/message": "sendMessage",
	"notifications/message": "notifications/log"
};
var normalizeMethod = (method) => METHOD_ALIASES[method] ?? method;
var JSONRPC_ERROR = {
	parseError: -32700,
	invalidRequest: -32600,
	methodNotFound: -32601,
	invalidParams: -32602,
	internalError: -32603
};
function isJsonRpcMessage(value) {
	if (!value || typeof value !== "object") return false;
	const v = value;
	return v.jsonrpc === "2.0" && typeof v.method === "string";
}
function isRequest(msg) {
	return "id" in msg;
}
function isNotification(msg) {
	return !("id" in msg);
}
function createMcpAppBridge(opts) {
	const { frame, handlers = {}, hostInfo = DEFAULT_HOST_INFO, hostContext = {} } = opts;
	const post = (msg) => {
		frame.sendMessage(msg);
	};
	const respond = (id, payload) => {
		post({
			jsonrpc: "2.0",
			id,
			...payload
		});
	};
	const errorResponse = (id, code, message, data) => {
		respond(id, { error: {
			code,
			message,
			...data !== void 0 ? { data } : {}
		} });
	};
	const handleRequest = async (req) => {
		try {
			const params = req.params;
			switch (normalizeMethod(req.method)) {
				case "ui/initialize": {
					const requestedProtocolVersion = isRecord(params) && typeof params.protocolVersion === "string" ? params.protocolVersion : "0.1";
					respond(req.id, { result: {
						protocolVersion: requestedProtocolVersion,
						host: hostInfo,
						hostInfo,
						hostContext,
						capabilities: {
							tools: handlers.callTool ? {} : void 0,
							resources: handlers.readResource || handlers.listResources ? {} : void 0,
							ui: {
								sendMessage: !!handlers.sendMessage,
								openLink: !!handlers.openLink,
								requestDisplayMode: !!handlers.requestDisplayMode,
								updateModelContext: !!handlers.updateModelContext
							}
						},
						hostCapabilities: {
							...handlers.openLink ? { openLinks: {} } : {},
							...handlers.callTool ? { serverTools: {} } : {},
							...handlers.readResource || handlers.listResources ? { serverResources: {} } : {},
							...handlers.updateModelContext ? { updateModelContext: { text: {} } } : {},
							...handlers.sendMessage ? { message: { text: {} } } : {},
							...handlers.onLog ? { logging: {} } : {}
						}
					} });
					return;
				}
				case "tools/call": {
					if (!handlers.callTool) {
						errorResponse(req.id, JSONRPC_ERROR.methodNotFound, "tools/call is not supported by this host");
						return;
					}
					const callParams = params ?? {};
					if (typeof callParams.name !== "string") {
						errorResponse(req.id, JSONRPC_ERROR.invalidParams, "tools/call requires a string 'name'");
						return;
					}
					if (handlers.allowedTools && !handlers.allowedTools.includes(callParams.name)) {
						errorResponse(req.id, JSONRPC_ERROR.invalidParams, `tool '${callParams.name}' is not allowed for this app`);
						return;
					}
					let callArgs;
					if (callParams.arguments !== void 0) {
						if (callParams.arguments === null || typeof callParams.arguments !== "object" || Array.isArray(callParams.arguments)) {
							errorResponse(req.id, JSONRPC_ERROR.invalidParams, "tools/call 'arguments' must be an object");
							return;
						}
						callArgs = callParams.arguments;
					}
					const result = await handlers.callTool({
						name: callParams.name,
						...callArgs !== void 0 ? { arguments: callArgs } : {}
					});
					respond(req.id, { result });
					return;
				}
				case "resources/read": {
					if (!handlers.readResource) {
						errorResponse(req.id, JSONRPC_ERROR.methodNotFound, "resources/read is not supported by this host");
						return;
					}
					const readParams = params ?? {};
					if (typeof readParams.uri !== "string") {
						errorResponse(req.id, JSONRPC_ERROR.invalidParams, "resources/read requires a string 'uri'");
						return;
					}
					respond(req.id, { result: await handlers.readResource({ uri: readParams.uri }) });
					return;
				}
				case "resources/list":
					if (!handlers.listResources) {
						errorResponse(req.id, JSONRPC_ERROR.methodNotFound, "resources/list is not supported by this host");
						return;
					}
					respond(req.id, { result: await handlers.listResources(params) ?? null });
					return;
				case "openLink": {
					if (!handlers.openLink) {
						errorResponse(req.id, JSONRPC_ERROR.methodNotFound, "openLink is not supported by this host");
						return;
					}
					const linkParams = params ?? {};
					if (typeof linkParams.url !== "string") {
						errorResponse(req.id, JSONRPC_ERROR.invalidParams, "openLink requires a string 'url'");
						return;
					}
					let linkProtocol;
					try {
						linkProtocol = new URL(linkParams.url).protocol;
					} catch {
						errorResponse(req.id, JSONRPC_ERROR.invalidParams, "openLink requires a valid URL");
						return;
					}
					if (linkProtocol !== "https:" && linkProtocol !== "http:") {
						errorResponse(req.id, JSONRPC_ERROR.invalidParams, "openLink only accepts http(s) URLs");
						return;
					}
					respond(req.id, { result: await handlers.openLink({ url: linkParams.url }) });
					return;
				}
				case "sendMessage":
					if (!handlers.sendMessage) {
						errorResponse(req.id, JSONRPC_ERROR.methodNotFound, "sendMessage is not supported by this host");
						return;
					}
					respond(req.id, { result: await handlers.sendMessage(params) ?? null });
					return;
				case "updateModelContext":
					if (!handlers.updateModelContext) {
						errorResponse(req.id, JSONRPC_ERROR.methodNotFound, "updateModelContext is not supported by this host");
						return;
					}
					respond(req.id, { result: await handlers.updateModelContext(params) ?? null });
					return;
				case "requestDisplayMode": {
					if (!handlers.requestDisplayMode) {
						errorResponse(req.id, JSONRPC_ERROR.methodNotFound, "requestDisplayMode is not supported by this host");
						return;
					}
					const modeParams = params ?? {};
					if (typeof modeParams.mode !== "string" || !VALID_DISPLAY_MODES.includes(modeParams.mode)) {
						errorResponse(req.id, JSONRPC_ERROR.invalidParams, "requestDisplayMode requires a valid 'mode'");
						return;
					}
					respond(req.id, { result: await handlers.requestDisplayMode({ mode: modeParams.mode }) });
					return;
				}
				default: errorResponse(req.id, JSONRPC_ERROR.methodNotFound, `Unknown method: ${req.method}`);
			}
		} catch (err) {
			const error = err instanceof Error ? err : new Error(String(err));
			handlers.onError?.(error);
			errorResponse(req.id, JSONRPC_ERROR.internalError, error.message);
		}
	};
	const handleNotification = (note) => {
		switch (normalizeMethod(note.method)) {
			case "notifications/initialized":
				handlers.onInitialized?.();
				return;
			case "notifications/size_changed": {
				const p = note.params ?? {};
				handlers.onSizeChange?.({
					...typeof p.width === "number" ? { width: p.width } : {},
					...typeof p.height === "number" ? { height: p.height } : {}
				});
				return;
			}
			case "notifications/log":
				handlers.onLog?.(note.params);
				return;
			case "notifications/request_teardown":
				handlers.onRequestTeardown?.(note.params);
				return;
			case "notifications/error": {
				const p = note.params ?? {};
				handlers.onError?.(new Error(typeof p.message === "string" ? p.message : "Widget error"));
				return;
			}
			default: return;
		}
	};
	const onMessage = (event) => {
		if (!isJsonRpcMessage(event.data)) return;
		const msg = event.data;
		if (isRequest(msg)) handleRequest(msg);
		else if (isNotification(msg)) handleNotification(msg);
	};
	return {
		onMessage,
		dispose: () => {},
		notifyToolInput: (input) => {
			post({
				jsonrpc: "2.0",
				method: "notifications/tools/call/input",
				params: { input }
			});
			post({
				jsonrpc: "2.0",
				method: "ui/notifications/tool-input",
				params: isRecord(input) ? { arguments: input } : {}
			});
		},
		notifyToolResult: (result) => {
			post({
				jsonrpc: "2.0",
				method: "notifications/tools/call/result",
				params: { result }
			});
			post({
				jsonrpc: "2.0",
				method: "ui/notifications/tool-result",
				params: isRecord(result) ? result : { content: [{
					type: "text",
					text: String(result)
				}] }
			});
		},
		notifyHostContextChanged: (ctx) => {
			post({
				jsonrpc: "2.0",
				method: "notifications/host_context/changed",
				params: ctx
			});
			post({
				jsonrpc: "2.0",
				method: "ui/notifications/host-context-changed",
				params: ctx
			});
		}
	};
}
//#endregion
//#region node_modules/safe-content-frame/dist/index.js
var SCF_HOST = "scf.auiusercontent.com";
var PRODUCT_HASH = "h184756";
async function sha256(data) {
	return crypto.subtle.digest("SHA-256", data);
}
async function computeOriginHash(product, salt, origin) {
	const enc = new TextEncoder();
	const sep = enc.encode("$@#|");
	const parts = [
		enc.encode(product),
		sep,
		new Uint8Array(salt),
		sep,
		enc.encode(origin)
	];
	const combined = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
	let offset = 0;
	for (const p of parts) {
		combined.set(p, offset);
		offset += p.length;
	}
	return new Uint8Array(await sha256(combined.buffer)).reduce((acc, b) => BigInt(256) * acc + BigInt(b), BigInt(0)).toString(36).padStart(50, "0").slice(0, 50);
}
function randomSalt() {
	const arr = new Uint8Array(10);
	crypto.getRandomValues(arr);
	return arr.buffer;
}
async function contentSalt(content, pathname) {
	const enc = new TextEncoder();
	const sep = enc.encode("$@#|");
	const combined = new Uint8Array(content.length + sep.length + pathname.length);
	combined.set(content, 0);
	combined.set(sep, content.length);
	combined.set(enc.encode(pathname), content.length + sep.length);
	return sha256(combined.buffer);
}
var SafeContentFrame = class {
	product;
	options;
	constructor(product, options = {}) {
		this.product = product;
		this.options = options;
	}
	async renderHtml(html, container, opts) {
		return this.render(new TextEncoder().encode(html), "text/html; charset=utf-8", container, opts);
	}
	async renderRaw(content, mimeType, container) {
		const data = typeof content === "string" ? new TextEncoder().encode(content) : content;
		return this.render(data, mimeType, container);
	}
	async renderPdf(content, container) {
		return this.render(content, "application/pdf", container);
	}
	async render(content, mimeType, container, opts) {
		const origin = window.location.origin;
		const salt = this.options.salt ? new TextEncoder().encode(this.options.salt).buffer : this.options.enableBrowserCaching ? await contentSalt(content, location.pathname) : randomSalt();
		const shimUrl = `https://${await computeOriginHash(this.product, salt, origin)}-${PRODUCT_HASH}.${SCF_HOST}/${this.product}/shim.html?origin=${encodeURIComponent(origin)}${this.options.enableBrowserCaching ? "&cache=1" : ""}`;
		const iframeOrigin = new URL(shimUrl).origin;
		const iframe = document.createElement("iframe");
		iframe.setAttribute("sandbox", this.getSandbox());
		iframe.style.cssText = "border:none;width:100%;height:100%";
		if (this.options.useShadowDom) {
			const host = document.createElement("div");
			host.attachShadow({ mode: "closed" }).appendChild(iframe);
			container.appendChild(host);
		} else container.appendChild(iframe);
		return new Promise((resolve, reject) => {
			const channel = new MessageChannel();
			let onLoaded;
			const loaded = new Promise((r) => {
				onLoaded = r;
			});
			channel.port1.onmessage = (e) => {
				if (e.data?.type === "msg") onLoaded();
				else if (e.data?.type === "error") reject(new Error(e.data.message));
			};
			let loadHandled = false;
			iframe.onload = () => {
				if (loadHandled) return;
				loadHandled = true;
				iframe.contentWindow?.postMessage({
					body: content.buffer.slice(content.byteOffset, content.byteOffset + content.byteLength),
					mimeType,
					salt,
					unsafeDocumentWrite: opts?.unsafeDocumentWrite
				}, iframeOrigin, [channel.port2]);
				resolve({
					iframe,
					origin: iframeOrigin,
					sendMessage: (data, transfer) => iframe.contentWindow?.postMessage(data, iframeOrigin, transfer),
					fullyLoadedPromiseWithTimeout: (ms) => Promise.race([loaded, new Promise((_, rej) => setTimeout(() => rej(/* @__PURE__ */ new Error("Timeout")), ms))]),
					dispose: () => iframe.remove()
				});
			};
			iframe.onerror = () => reject(/* @__PURE__ */ new Error("Failed to load iframe"));
			iframe.src = shimUrl;
		});
	}
	getSandbox() {
		const s = new Set(this.options.sandbox || []);
		s.add("allow-same-origin");
		s.add("allow-scripts");
		return [...s].join(" ");
	}
};
//#endregion
//#region node_modules/@assistant-ui/react/dist/sandbox-host/SandboxHost.js
var DEFAULT_PRODUCT$1 = "assistant-ui-sandbox";
var DEFAULT_MAX_HEIGHT$1 = 800;
function isSandboxFrameMessage(event, frame) {
	return event.source === frame.iframe.contentWindow && event.origin === frame.origin;
}
function SandboxHost({ content, contentKey, sandbox, maxHeight = DEFAULT_MAX_HEIGHT$1, createBridge, onError, containerProps }) {
	const containerRef = useRef(null);
	const [contentHeight, setContentHeight] = useState(void 0);
	const liveRef = useRef(null);
	liveRef.current = {
		content,
		sandbox,
		createBridge,
		onError
	};
	useEffect(() => {
		const container = containerRef.current;
		if (!container) return;
		let cancelled = false;
		let frame = null;
		let bridge = null;
		let onMessage = null;
		const { content: liveContent, sandbox: sb } = liveRef.current;
		const scf = new SafeContentFrame(sb?.product ?? DEFAULT_PRODUCT$1, {
			...sb?.sandbox !== void 0 && { sandbox: sb.sandbox },
			...sb?.useShadowDom !== void 0 && { useShadowDom: sb.useShadowDom },
			...sb?.enableBrowserCaching !== void 0 && { enableBrowserCaching: sb.enableBrowserCaching },
			...sb?.salt !== void 0 && { salt: sb.salt }
		});
		const renderOpts = sb?.unsafeDocumentWrite !== void 0 ? { unsafeDocumentWrite: sb.unsafeDocumentWrite } : void 0;
		scf.renderHtml(liveContent.html, container, renderOpts).then((rendered) => {
			if (cancelled) {
				rendered.dispose();
				return;
			}
			frame = rendered;
			bridge = liveRef.current.createBridge({
				iframe: rendered.iframe,
				origin: rendered.origin,
				sendMessage: rendered.sendMessage
			}, { setHeight: (height) => {
				if (typeof height === "number" && Number.isFinite(height) && height > 0) setContentHeight(height);
			} });
			onMessage = (event) => {
				if (!isSandboxFrameMessage(event, rendered)) return;
				bridge?.onMessage(event);
			};
			window.addEventListener("message", onMessage);
		}).catch((err) => {
			liveRef.current.onError?.(err instanceof Error ? err : new Error(String(err)));
		});
		return () => {
			cancelled = true;
			if (onMessage) {
				window.removeEventListener("message", onMessage);
				onMessage = null;
			}
			bridge?.dispose();
			bridge = null;
			frame?.dispose();
			frame = null;
			setContentHeight(void 0);
		};
	}, [contentKey]);
	const resolvedHeight = contentHeight != null ? Math.min(contentHeight, maxHeight) : void 0;
	const mergedStyle = resolvedHeight != null ? {
		...sandbox?.style,
		height: resolvedHeight
	} : sandbox?.style;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		...containerProps,
		ref: containerRef,
		className: sandbox?.className,
		style: mergedStyle
	});
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/mcp-apps/app-frame.js
var DEFAULT_PRODUCT = "assistant-ui-mcp-app";
var INIT_TIMEOUT_MS = 5e3;
var DEFAULT_MAX_HEIGHT = 800;
function useBridgeNotify(value, bridgeRef, widgetReadyRef, pendingRef, lastSentRef, notify) {
	const $ = c(9);
	let t0;
	if ($[0] !== bridgeRef || $[1] !== lastSentRef || $[2] !== notify || $[3] !== pendingRef || $[4] !== value || $[5] !== widgetReadyRef) {
		t0 = () => {
			if (!bridgeRef.current) return;
			if (value === void 0) return;
			if (lastSentRef.current === value) return;
			if (!widgetReadyRef.current) {
				pendingRef.current = value;
				return;
			}
			notify(bridgeRef.current, value);
			lastSentRef.current = value;
		};
		$[0] = bridgeRef;
		$[1] = lastSentRef;
		$[2] = notify;
		$[3] = pendingRef;
		$[4] = value;
		$[5] = widgetReadyRef;
		$[6] = t0;
	} else t0 = $[6];
	let t1;
	if ($[7] !== value) {
		t1 = [value];
		$[7] = value;
		$[8] = t1;
	} else t1 = $[8];
	useEffect(t0, t1);
}
function buildLiveHandlers(initial, liveRef) {
	const live = () => liveRef.current.handlers;
	const has = (key) => initial?.[key] !== void 0;
	const out = {};
	if (has("allowedTools")) Object.defineProperty(out, "allowedTools", {
		get: () => live()?.allowedTools,
		enumerable: true,
		configurable: true
	});
	const liveCall = (key) => ((p) => {
		const fn = live()?.[key];
		if (!fn) throw new Error(`${key} handler is no longer available`);
		return fn(p);
	});
	if (has("callTool")) out.callTool = liveCall("callTool");
	if (has("readResource")) out.readResource = liveCall("readResource");
	if (has("listResources")) out.listResources = liveCall("listResources");
	if (has("openLink")) out.openLink = liveCall("openLink");
	if (has("sendMessage")) out.sendMessage = liveCall("sendMessage");
	if (has("updateModelContext")) out.updateModelContext = liveCall("updateModelContext");
	if (has("requestDisplayMode")) out.requestDisplayMode = liveCall("requestDisplayMode");
	out.onSizeChange = (p) => live()?.onSizeChange?.(p);
	out.onInitialized = () => live()?.onInitialized?.();
	out.onRequestTeardown = (p) => live()?.onRequestTeardown?.(p);
	out.onLog = (p) => live()?.onLog?.(p);
	out.onError = (e) => live()?.onError?.(e);
	return out;
}
function McpAppFrame({ app, resource, input, output, sandbox, handlers, hostInfo, hostContext, maxHeight = DEFAULT_MAX_HEIGHT }) {
	const bridgeRef = useRef(null);
	const lastSentInputRef = useRef(void 0);
	const lastSentOutputRef = useRef(void 0);
	const lastSentHostContextRef = useRef(void 0);
	const widgetReadyRef = useRef(false);
	const pendingInputRef = useRef(void 0);
	const pendingOutputRef = useRef(void 0);
	const pendingHostContextRef = useRef(void 0);
	const liveRef = useRef(null);
	liveRef.current = {
		handlers,
		hostInfo,
		hostContext,
		input,
		output
	};
	const createBridge = (frame, host) => {
		const current = liveRef.current;
		let initTimeoutId = null;
		const flushPending = () => {
			if (widgetReadyRef.current) return;
			widgetReadyRef.current = true;
			const b = bridgeRef.current;
			if (!b) return;
			if (pendingInputRef.current !== void 0) {
				b.notifyToolInput(pendingInputRef.current);
				lastSentInputRef.current = pendingInputRef.current;
				pendingInputRef.current = void 0;
			}
			if (pendingOutputRef.current !== void 0) {
				b.notifyToolResult(pendingOutputRef.current);
				lastSentOutputRef.current = pendingOutputRef.current;
				pendingOutputRef.current = void 0;
			}
			if (pendingHostContextRef.current !== void 0) {
				b.notifyHostContextChanged(pendingHostContextRef.current);
				lastSentHostContextRef.current = pendingHostContextRef.current;
				pendingHostContextRef.current = void 0;
			}
		};
		const liveHandlers = buildLiveHandlers(current.handlers, liveRef);
		const liveOnInitialized = liveHandlers.onInitialized;
		const wrappedHandlers = {
			...liveHandlers,
			onInitialized: () => {
				if (initTimeoutId !== null) {
					clearTimeout(initTimeoutId);
					initTimeoutId = null;
				}
				flushPending();
				liveOnInitialized?.();
			},
			onSizeChange: (p) => {
				if (p.height != null) host.setHeight(p.height);
				liveHandlers.onSizeChange?.(p);
			}
		};
		initTimeoutId = setTimeout(() => {
			initTimeoutId = null;
			flushPending();
		}, INIT_TIMEOUT_MS);
		const bridge = createMcpAppBridge({
			frame,
			handlers: wrappedHandlers,
			hostInfo: current.hostInfo,
			hostContext: current.hostContext
		});
		bridgeRef.current = bridge;
		if (current.input !== void 0) pendingInputRef.current = current.input;
		if (current.output !== void 0) pendingOutputRef.current = current.output;
		return {
			onMessage: bridge.onMessage,
			dispose: () => {
				if (initTimeoutId !== null) {
					clearTimeout(initTimeoutId);
					initTimeoutId = null;
				}
				bridge.dispose();
				bridgeRef.current = null;
				lastSentInputRef.current = void 0;
				lastSentOutputRef.current = void 0;
				lastSentHostContextRef.current = void 0;
				widgetReadyRef.current = false;
				pendingInputRef.current = void 0;
				pendingOutputRef.current = void 0;
				pendingHostContextRef.current = void 0;
			}
		};
	};
	useBridgeNotify(input, bridgeRef, widgetReadyRef, pendingInputRef, lastSentInputRef, (b_0, v) => b_0.notifyToolInput(v));
	useBridgeNotify(output, bridgeRef, widgetReadyRef, pendingOutputRef, lastSentOutputRef, (b_1, v_0) => b_1.notifyToolResult(v_0));
	useBridgeNotify(hostContext, bridgeRef, widgetReadyRef, pendingHostContextRef, lastSentHostContextRef, (b_2, v_1) => b_2.notifyHostContextChanged(v_1));
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SandboxHost, {
		content: { html: resource.html },
		contentKey: resource.uri,
		sandbox: {
			...sandbox,
			product: sandbox?.product ?? DEFAULT_PRODUCT
		},
		maxHeight,
		createBridge,
		onError: (err) => liveRef.current.handlers?.onError?.(err),
		containerProps: {
			"data-mcp-app-resource": app.resourceUri,
			"data-mcp-app-prefers-border": resource.meta?.prefersBorder ? "" : void 0
		}
	});
}
//#endregion
//#region node_modules/@assistant-ui/react/dist/mcp-apps/McpAppRenderer.js
function getInput(part) {
	if (part.status.type === "running" && (part.argsText === "" || part.argsText === "{}")) return;
	return part.args;
}
var defaultOpenLink = ({ url }) => {
	window.open(url, "_blank", "noopener,noreferrer");
};
function extractSendMessageText(params) {
	if (typeof params === "string") return params;
	if (!params || typeof params !== "object") return void 0;
	const obj = params;
	if (typeof obj["prompt"] === "string") return obj["prompt"];
	if (typeof obj["text"] === "string") return obj["text"];
	if (typeof obj["message"] === "string") return obj["message"];
}
function InlineRenderer({ part, internalsRef, optionsRef }) {
	const opts = optionsRef.current;
	const aui = useAui();
	const app = getMcpAppFromToolPart(part);
	const cachedAppRef = useRef(void 0);
	if (app != null && cachedAppRef.current?.resourceUri !== app.resourceUri) cachedAppRef.current = app;
	const appForRender = app ?? cachedAppRef.current;
	const [loadedResource, setLoadedResource] = useState();
	const resourceUri = appForRender?.resourceUri;
	useEffect(() => {
		if (appForRender == null || resourceUri == null) return;
		let cancelled = false;
		const targetUri = resourceUri;
		internalsRef.current.host.loadResource({ uri: targetUri }).then((res) => {
			if (!cancelled) setLoadedResource({
				resourceUri: targetUri,
				resource: res
			});
		}).catch((error) => {
			if (!cancelled) setLoadedResource({
				resourceUri: targetUri,
				error: error instanceof Error ? error : new Error(String(error))
			});
		});
		return () => {
			cancelled = true;
		};
	}, [resourceUri]);
	const bridgeHandlers = useMemo(() => ({
		openLink: defaultOpenLink,
		sendMessage: (params) => {
			const text = extractSendMessageText(params);
			if (!text) return {
				ok: false,
				reason: "unrecognised params shape"
			};
			aui.thread().append({ content: [{
				type: "text",
				text
			}] });
			return { ok: true };
		},
		callTool: (params_0) => internalsRef.current.host.callTool(params_0),
		readResource: (params_1) => internalsRef.current.host.readResource(params_1),
		listResources: (params_2) => internalsRef.current.host.listResources(params_2)
	}), [aui, internalsRef]);
	const loadedResourceForApp = loadedResource?.resourceUri === appForRender?.resourceUri ? loadedResource : void 0;
	const appResource = loadedResourceForApp?.resource;
	const error_0 = loadedResourceForApp?.error;
	const fallback = opts.fallback ?? null;
	if (appForRender == null) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: fallback });
	if (error_0 != null) {
		const errorFallback = opts.errorFallback;
		if (errorFallback === void 0) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: fallback });
		if (typeof errorFallback === "function") return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: errorFallback(error_0) });
		return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: errorFallback });
	}
	if (appResource == null) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children: opts.loadingFallback ?? fallback });
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(McpAppFrame, {
		app: appForRender,
		resource: appResource,
		input: getInput(part),
		output: part.result,
		sandbox: opts.sandbox,
		handlers: bridgeHandlers,
		hostInfo: opts.hostInfo,
		hostContext: opts.hostContext,
		maxHeight: opts.maxHeight
	});
}
/**
* Creates a tool-call renderer for MCP Apps embedded in assistant messages.
*
* Compose this into the `Tools` resource through its `mcpApp` option. When a
* tool-call part carries `mcp.app` metadata for a `ui://` resource, the
* renderer loads that resource from the configured host and displays it in a
* sandboxed frame.
*/
var useMcpAppRenderer = (options) => {
	const host = useResource(options.host);
	const optionsRef = useRef(options);
	optionsRef.current = options;
	const internalsRef = useRef({ host });
	internalsRef.current = { host };
	return { render: useMemo(() => {
		const Render = (props) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(InlineRenderer, {
			part: props,
			internalsRef,
			optionsRef
		});
		Render.displayName = "McpAppRenderer";
		return Render;
	}, []) };
};
var McpAppRenderer = resource(useMcpAppRenderer);
//#endregion
//#region node_modules/@assistant-ui/react/dist/mcp-apps/McpAppsRemoteHost.js
async function postToHost(options, method, params) {
	const doFetch = options.fetch ?? fetch;
	const extraHeaders = typeof options.headers === "function" ? await options.headers() : options.headers ?? {};
	const res = await doFetch(options.url, {
		method: "POST",
		headers: {
			"content-type": "application/json",
			...extraHeaders
		},
		body: JSON.stringify({
			method,
			params
		})
	});
	if (!res.ok) throw new Error(`MCP App host request failed: ${res.status}`);
	return res.json();
}
/**
* Creates the default HTTP host for MCP App widgets.
*
* The host POSTs widget requests to the configured route as `{ method,
* params }`, using the method names expected by the assistant-ui MCP Apps
* guide.
*/
var useMcpAppsRemoteHost = (options) => {
	const optionsRef = useRef(options);
	optionsRef.current = options;
	return useMemo(() => ({
		loadResource: (params) => postToHost(optionsRef.current, "mcp-apps/read-resource", params),
		callTool: (params_0) => postToHost(optionsRef.current, "tools/call", params_0),
		readResource: (params_1) => postToHost(optionsRef.current, "resources/read", params_1),
		listResources: (params_2) => postToHost(optionsRef.current, "resources/list", params_2)
	}), []);
};
var McpAppsRemoteHost = resource(useMcpAppsRemoteHost);
//#endregion
export { useThreadComposer as $, providerTool as $t, messagePart_exports as A, useVoiceControls as At, useTriggerPopoverTriggers as B, ThreadListItemByIndexProvider as Bt, threadListItem_exports as C, useThreadViewport as Ct, useThreadViewportAutoScroll as D, useAssistantTransportState as Dt, thread_exports as E, useAssistantTransportSendCommand as Et, composer_exports as F, GenerativeUIRenderError as Ft, assistantModal_exports as G, MessageByIndexProvider as Gt, chainOfThought_exports as H, ChainOfThoughtClient as Ht, useTriggerPopoverScopeContext as I, createMessageConverter as It, useAssistantFrameHost as J, Interactables as Jt, actionBarMore_exports as K, ComposerAttachmentByIndexProvider as Kt, useTriggerPopoverScopeContextOptional as L, useExternalStoreSharedOptions as Lt, useSmooth as M, useVoiceVolume as Mt, useMessagePartText as N, groupPartByType as Nt, message_exports as O, useCloudThreadListRuntime as Ot, queueItem_exports as P, GenerativeUIRender as Pt, useThread as Q, defineMcpToolkit as Qt, useTriggerPopoverRootContext as R, ReadonlyThreadProvider as Rt, threadListItemMore_exports as S, DevToolsProviderApi as St, suggestion_exports as T, useAssistantTransportRuntime as Tt, branchPicker_exports as U, TextMessagePartProvider as Ut, useTriggerPopoverTriggersOptional as V, ChainOfThoughtByIndicesProvider as Vt, attachment_exports as W, PartByIndexProvider as Wt, useThreadListItem as X, useInteractableState as Xt, makeAssistantVisible as Y, useToolArgsStatus as Yt, useThreadListItemRuntime as Z, useAssistantInteractable as Zt, useMessagePartData as _, Tools as _n, useAssistantRuntime as _t, unstable_useLiveCompletionAdapter as a, stubTool as an, useMessage as at, useMessagePartReasoning as b, ModelContext as bn, AssistantRuntimeProvider as bt, internal_exports as c, useAssistantContext as cn, useComposerRuntime as ct, SingleThreadList as d, useAssistantDataUI as dn, useEditComposerAttachment as dt, hitl as en, useThreadModelContext as et, unstable_useMessageStallDetection as f, makeAssistantToolUI as fn, useEditComposerAttachmentRuntime as ft, useScrollLock as g, Suggestions as gn, useThreadComposerAttachmentRuntime as gt, useMessageQuote as h, useAssistantTool as hn, useThreadComposerAttachment as ht, unstable_useComposerInputHistory as i, externalTool as in, useEditComposer as it, useMessagePartImage as j, useVoiceState as jt, error_exports as k, useLocalRuntime as kt, InMemoryThreadList as l, useAssistantInstructions as ln, useAttachment as lt, useMessageTiming as m, makeAssistantTool as mn, useMessageAttachmentRuntime as mt, McpAppRenderer as n, humanTool as nn, useMessagePart as nt, unstable_useSlashCommandAdapter as o, defineToolkit as on, useMessageRuntime as ot, useToolCallElapsed as p, useAssistantToolUI as pn, useMessageAttachment as pt, actionBar_exports as q, MessageAttachmentByIndexProvider as qt, getMcpAppFromToolPart as r, useAuiToolOverrides as rn, useMessagePartRuntime as rt, unstable_useMentionAdapter as s, useInlineRender as sn, useComposer as st, McpAppsRemoteHost as t, hitlTool as tn, useThreadRuntime as tt, ExternalThread as u, makeAssistantDataUI as un, useAttachmentRuntime as ut, useMessagePartFile as v, useAuiEvent as vn, useThreadList as vt, threadList_exports as w, useThreadViewportStore as wt, selectionToolbar_exports as x, DataRenderers as xn, DevToolsHooks as xt, useMessagePartSource as y, AuiIf as yn, MessageProvider as yt, useTriggerPopoverRootContextOptional as z, SuggestionByIndexProvider as zt };

//# sourceMappingURL=dist-BUXQrrOy.js.map