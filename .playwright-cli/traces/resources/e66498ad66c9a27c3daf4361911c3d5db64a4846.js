import { i as __toESM, n as __exportAll, r as __reExport } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { t as require_jsx_runtime } from "/node_modules/.vite/deps/react_jsx-runtime.js?v=1c84469f";
import { A as AssistantMetaTransformStream, C as parsePartialJsonObject, D as customAlphabet, T as createAssistantStreamController, a as toJSONSchema, c as toolResultStream, d as ToolResponse, f as AssistantMessageStream, g as PlainTextDecoder, j as AssistantStream } from "/node_modules/.vite/deps/dist-B7AFgo39.js?v=0cbe1635";
//#region node_modules/@assistant-ui/tap/dist/core/helpers/execution-context.js
var currentResourceFiber = null;
function withResourceFiber(fiber, fn) {
	fiber.currentIndex = 0;
	fiber.wipContextDeps = null;
	fiber.wipCommitCallbacks = [];
	const previousContext = currentResourceFiber;
	currentResourceFiber = fiber;
	try {
		fn();
		fiber.isFirstRender = false;
		if (fiber.cells.length !== fiber.currentIndex) throw new Error(`Rendered ${fiber.currentIndex} hooks but expected ${fiber.cells.length}. Hooks must be called in the exact same order in every render.`);
	} finally {
		currentResourceFiber = previousContext;
	}
}
function getCurrentResourceFiber() {
	if (!currentResourceFiber) throw new Error("No resource fiber available");
	return currentResourceFiber;
}
function peekResourceFiber() {
	return currentResourceFiber;
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/core/context.js
var defaultContextValue = Symbol("tap.Context.defaultValue");
var asTap = (context) => context;
var currentContext = /* @__PURE__ */ new Map();
var changedContexts = /* @__PURE__ */ new Set();
var cloneCurrentTapContext = () => new Map(currentContext);
var withTapContextRoot = (context, fn) => {
	const previousContext = currentContext;
	currentContext = context;
	try {
		return fn();
	} finally {
		currentContext = previousContext;
	}
};
var attachDefaultValueToContext = (context, defaultValue) => {
	context[defaultContextValue] = defaultValue;
};
var isTapContext = (context) => typeof context === "object" && context !== null && defaultContextValue in context;
var isReactContext = (context) => typeof context === "object" && context !== null && "$$typeof" in context && context.$$typeof === Symbol.for("react.context");
var isReadableTapContext = (context) => isTapContext(context) || isReactContext(context);
var assertTapContext = (context) => {
	if (isTapContext(context)) return;
	if (isReactContext(context)) {
		attachDefaultValueToContext(context, context._currentValue ?? context._currentValue2);
		return;
	}
	throw new Error("A tap resource's `use()` only accepts a tap context.");
};
var useContextProvider = (context, value, fn) => {
	if (typeof context !== "object" || context === null) throw new Error("useContextProvider only accepts a React context.");
	assertTapContext(context);
	const key = context;
	const currentFiber = getCurrentResourceFiber();
	const committedValueRef = useRef(void 0);
	const didChange = committedValueRef.current === void 0 || !Object.is(committedValueRef.current.value, value);
	useEffect(() => {
		committedValueRef.current = { value };
	}, [value]);
	const previousValue = currentContext.get(key);
	const hadPreviousValue = previousValue !== void 0 || currentContext.has(key);
	currentContext.set(key, {
		value,
		source: currentFiber
	});
	try {
		return withChangedContext(key, didChange, fn);
	} finally {
		if (hadPreviousValue) currentContext.set(key, previousValue);
		else currentContext.delete(key);
	}
};
var withChangedContext = (context, didChange, fn) => {
	const restoreChangedContext = changedContexts.has(context);
	if (didChange) changedContexts.add(context);
	else changedContexts.delete(context);
	try {
		return fn();
	} finally {
		if (restoreChangedContext) changedContexts.add(context);
		else changedContexts.delete(context);
	}
};
var useTapContext = (context) => {
	assertTapContext(context);
	const key = context;
	const contextValue = getCurrentContextValue(key, context);
	const currentFiber = getCurrentResourceFiber();
	(currentFiber.wipContextDeps ??= /* @__PURE__ */ new Map()).set(key, contextValue.source);
	return contextValue.value;
};
var getCurrentContextValue = (key, context) => currentContext.get(key) ?? {
	value: asTap(context)[defaultContextValue],
	source: null
};
var mergeContextDeps = (targetFiber, sourceFiber, target, source) => {
	if (!source) return target;
	let next = target;
	for (const [context, providerFiber] of source) {
		if (providerFiber === sourceFiber || providerFiber === targetFiber) continue;
		(next ??= /* @__PURE__ */ new Map()).set(context, providerFiber);
	}
	return next;
};
var bubbleContextDeps = (fiber, contextDeps = fiber.wipContextDeps) => {
	const currentFiber = peekResourceFiber();
	if (!currentFiber || !contextDeps) return;
	currentFiber.wipContextDeps = mergeContextDeps(currentFiber, fiber, currentFiber.wipContextDeps, contextDeps);
};
var hasChangedContexts = () => changedContexts.size > 0;
var hasContextDepsChanged = (fiber) => {
	if (!fiber.contextDeps || !hasChangedContexts()) return false;
	for (const context of changedContexts.keys()) if (fiber.contextDeps.has(context)) return true;
	return false;
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/core/helpers/commit.js
var COMMIT_PRIORITIES = [
	0,
	1,
	2,
	3
];
function commitAllCallbacks(callbacks) {
	const errors = [];
	for (const priority of COMMIT_PRIORITIES) {
		const lane = callbacks[priority];
		if (lane === void 0) continue;
		for (let i = 0; i < lane.length; i++) try {
			lane[i]();
		} catch (error) {
			errors.push(error);
		}
	}
	if (errors.length > 0) if (errors.length === 1) throw errors[0];
	else {
		for (const error of errors) console.error(error);
		throw new AggregateError(errors, "Errors during commit");
	}
}
function cleanupAllEffects(executionContext) {
	const errors = [];
	for (const cell of executionContext.cells) if (cell?.type === "effect") {
		cell.deps = null;
		if (cell.cleanup) try {
			cell.cleanup?.();
		} catch (e) {
			errors.push(e);
		} finally {
			cell.cleanup = void 0;
		}
	}
	if (errors.length > 0) if (errors.length === 1) throw errors[0];
	else {
		for (const error of errors) console.error(error);
		throw new AggregateError(errors, "Errors during cleanup");
	}
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/core/helpers/env.js
var isDevelopment = typeof process !== "undefined" && true;
//#endregion
//#region node_modules/@assistant-ui/tap/dist/core/helpers/root.js
var createResourceFiberRoot = (dispatchUpdate) => {
	return {
		version: 0,
		committedVersion: 0,
		context: cloneCurrentTapContext(),
		dispatchUpdate,
		changelog: [],
		rollbackCallbacks: []
	};
};
var commitRoot = (root) => {
	root.committedVersion = root.version;
	root.changelog.length = 0;
	root.rollbackCallbacks.length = 0;
};
var setRootVersion = (root, version) => {
	const rollback = root.version > version;
	root.version = version;
	if (rollback) {
		for (let i = 0; i < root.rollbackCallbacks.length; i++) root.rollbackCallbacks[i]();
		root.rollbackCallbacks.length = 0;
		if (version === root.committedVersion) root.changelog.length = 0;
		else {
			if (root.committedVersion > version) throw new Error("Version is less than committed version");
			while (root.committedVersion + root.changelog.length > version) root.changelog.pop();
			for (let i = 0; i < root.changelog.length; i++) applyChangelogRecord(root.changelog[i]);
			commitRoot(root);
		}
	}
};
var applyChangelogRecord = (record) => {
	markReducerDirty(record.fiber, record.cell);
	if (!record.queued) {
		record.queued = true;
		(record.cell.queue ??= []).push(record);
	}
};
var addCommit = (fiber, priority, callback) => {
	const callbacks = fiber.wipCommitCallbacks;
	(callbacks[priority] ??= []).push(callback);
};
var addRollback = (root, callback) => {
	root.rollbackCallbacks.push(callback);
};
var markReducerDirty = (fiber, cell) => {
	if (cell.isDirty) return;
	cell.isDirty = true;
	fiber.markDirty?.();
	addRollback(fiber.root, () => {
		if (cell.queue !== null) {
			for (const record of cell.queue) record.queued = false;
			cell.queue = null;
		}
		cell.workInProgress = cell.current;
		cell.isDirty = false;
	});
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-hooks/utils/hookErrors.js
var throwRenderedMoreHooks = () => {
	throw new Error("Rendered more hooks than during the previous render. Hooks must be called in the exact same order in every render.");
};
var throwHookOrderChanged = () => {
	throw new Error("Hook order changed between renders");
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-hooks/useReducer.js
var dispatchOnFiber = (fiber, record, eagerReducer) => {
	if (fiber.isNeverMounted) throw new Error("Resource updated before mount");
	let evaluated = false;
	let hasWork = true;
	fiber.root.dispatchUpdate(() => {
		if (evaluated) return hasWork;
		evaluated = true;
		if (eagerReducer && fiber.root.changelog.length === 0 && !record.cell.isDirty && !record.hasEagerState) {
			record.eagerState = eagerReducer(record.cell.workInProgress, record.action);
			record.hasEagerState = true;
			hasWork = !Object.is(record.cell.current, record.eagerState);
		}
		return hasWork;
	}, () => {
		evaluated = true;
		hasWork = true;
		applyChangelogRecord(record);
		fiber.root.changelog.push(record);
		return true;
	});
};
var createReducerCell = (fiber, reducer, initialArg, initFn, eagerBailout) => {
	const initialState = initFn ? initFn(initialArg) : initialArg;
	if (isDevelopment && fiber.devStrictMode && initFn) initFn(initialArg);
	const cell = {
		type: "reducer",
		workInProgress: initialState,
		current: initialState,
		isDirty: false,
		queue: null,
		renderQueue: null,
		reducer,
		dispatch: (action) => {
			const currentFiber = peekResourceFiber();
			if (currentFiber !== null) {
				if (currentFiber !== fiber) throw new Error("Cannot update a resource while rendering a different resource.");
				(fiber.renderPendingCells ??= /* @__PURE__ */ new Set()).add(cell);
				(cell.renderQueue ??= []).push(action);
			} else dispatchOnFiber(fiber, {
				fiber,
				cell,
				action,
				hasEagerState: false,
				eagerState: void 0,
				queued: false
			}, eagerBailout ? reducer : void 0);
		}
	};
	return cell;
};
function useReducerImpl(reducer, initialArg, initFn, eagerBailout) {
	const fiber = getCurrentResourceFiber();
	const index = fiber.currentIndex++;
	const existing = fiber.cells[index];
	const cell = (() => {
		if (existing !== void 0) return existing.type === "reducer" ? existing : throwHookOrderChanged();
		if (!fiber.isFirstRender && index >= fiber.cells.length) throwRenderedMoreHooks();
		const cell = createReducerCell(fiber, reducer, initialArg, initFn, eagerBailout);
		fiber.cells[index] = cell;
		return cell;
	})();
	const queue = cell.queue;
	if (queue !== null) {
		const sameReducer = reducer === cell.reducer;
		for (let i = 0; i < queue.length; i++) {
			const item = queue[i];
			if (!item.hasEagerState || !sameReducer) {
				item.eagerState = reducer(cell.workInProgress, item.action);
				item.hasEagerState = true;
				if (isDevelopment && fiber.devStrictMode) item.eagerState = reducer(cell.workInProgress, item.action);
			} else if (isDevelopment && fiber.devStrictMode) reducer(cell.workInProgress, item.action);
			item.queued = false;
			cell.workInProgress = item.eagerState;
		}
		cell.queue = null;
	}
	cell.reducer = reducer;
	if (cell.renderQueue !== null) {
		let derived = cell.workInProgress;
		for (const action of cell.renderQueue) derived = reducer(derived, action);
		cell.renderQueue = null;
		fiber.renderPendingCells?.delete(cell);
		if (!Object.is(derived, cell.workInProgress)) {
			markReducerDirty(fiber, cell);
			cell.workInProgress = derived;
		}
	}
	if (cell.isDirty) addCommit(fiber, 0, () => {
		cell.current = cell.workInProgress;
		cell.isDirty = false;
	});
	return [cell.workInProgress, cell.dispatch];
}
function useReducer$1(reducer, initialArg, init) {
	return useReducerImpl(reducer, initialArg, init, false);
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-hooks/useState.js
var stateReducer = (state, action) => typeof action === "function" ? action(state) : action;
var stateInit = (initial) => initial === void 0 ? void 0 : typeof initial === "function" ? initial() : initial;
function useState$1(initial) {
	return useReducerImpl(stateReducer, initial, stateInit, true);
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/hooks/utils/depsShallowEqual.js
var depsShallowEqual = (a, b) => {
	if (isDevelopment && a.length !== b.length) console.error(`The final argument passed to a hook changed size between renders. The order and size of this array must remain constant.

Previous: [${a.join(", ")}]\nIncoming: [${b.join(", ")}]`);
	for (let i = 0; i < a.length && i < b.length; i++) if (!Object.is(a[i], b[i])) return false;
	return true;
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-hooks/useMemo.js
var addMemoCommit = (fiber, cell) => {
	addCommit(fiber, 0, () => {
		cell.current = cell.wip;
		cell.currentDeps = cell.wipDeps;
		cell.isDirty = false;
	});
};
var useMemo$1 = (fn, deps) => {
	const fiber = getCurrentResourceFiber();
	const index = fiber.currentIndex++;
	let cell = fiber.cells[index];
	if (cell === void 0) {
		if (!fiber.isFirstRender && index >= fiber.cells.length) throwRenderedMoreHooks();
		const value = fn();
		if (isDevelopment && fiber.devStrictMode) fn();
		cell = {
			type: "memo",
			current: value,
			currentDeps: deps,
			wip: value,
			wipDeps: deps,
			isDirty: false
		};
		fiber.cells[index] = cell;
		return value;
	}
	if (cell.type !== "memo") throwHookOrderChanged();
	const memoCell = cell;
	if (depsShallowEqual(memoCell.wipDeps, deps)) {
		if (memoCell.isDirty) addMemoCommit(fiber, memoCell);
		return memoCell.wip;
	}
	const value = fn();
	if (isDevelopment && fiber.devStrictMode) fn();
	memoCell.wip = value;
	memoCell.wipDeps = deps;
	if (!memoCell.isDirty) {
		memoCell.isDirty = true;
		addRollback(fiber.root, () => {
			memoCell.wip = memoCell.current;
			memoCell.wipDeps = memoCell.currentDeps;
			memoCell.isDirty = false;
		});
	}
	addMemoCommit(fiber, memoCell);
	return value;
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-hooks/useRef.js
function useRef$2(initialValue) {
	return useMemo$1(() => ({ current: initialValue }), []);
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-hooks/useCallback.js
var useCallback$2 = (fn, deps) => {
	return useMemo$1(() => fn, deps);
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-hooks/useEffect.js
var newEffect = () => ({
	type: "effect",
	cleanup: void 0,
	deps: null
});
function useEffect$1(effect, deps) {
	const fiber = getCurrentResourceFiber();
	const index = fiber.currentIndex++;
	const existing = fiber.cells[index];
	const cell = existing === void 0 ? newEffect() : existing.type === "effect" ? existing : throwHookOrderChanged();
	if (existing === void 0) {
		if (!fiber.isFirstRender && index >= fiber.cells.length) throwRenderedMoreHooks();
		fiber.cells[index] = cell;
	}
	if (deps && cell.deps && depsShallowEqual(cell.deps, deps)) return;
	if (cell.deps !== null && !!deps !== !!cell.deps) throw new Error("useEffect called with and without dependencies across re-renders");
	addCommit(fiber, 2, () => {
		try {
			cell.cleanup?.();
		} finally {
			cell.cleanup = void 0;
		}
	});
	addCommit(fiber, 3, () => {
		try {
			const cleanup = effect();
			if (cleanup !== void 0 && typeof cleanup !== "function") throw new Error(`An effect function must either return a cleanup function or nothing. Received: ${typeof cleanup}`);
			cell.cleanup = cleanup;
		} finally {
			cell.deps = deps;
		}
	});
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-hooks/useEffectEvent.js
/**
* Creates a stable function reference that always calls the most recent version of the callback.
* Similar to React's useEffectEvent hook.
*
* @param callback - The callback function to wrap
* @returns A stable function reference that always calls the latest callback
*
* @example
* ```typescript
* const handleClick = useEffectEvent((value: string) => {
*   console.log(value);
* });
* // handleClick reference is stable, but always calls the latest version
* ```
*/
function useEffectEvent$1(callback) {
	const fiber = getCurrentResourceFiber();
	const callbackRef = useRef$2(callback);
	if (callbackRef.current !== callback) addCommit(fiber, 1, () => {
		callbackRef.current = callback;
	});
	return useCallback$2(((...args) => {
		if (isDevelopment && peekResourceFiber()) throw new Error("useEffectEvent cannot be called during render");
		return callbackRef.current(...args);
	}), []);
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-hooks/use.js
/**
* Reads a context from inside a resource render, the tap equivalent of React's
* `use(Context)` / `useContext(Context)`. Accepts React contexts.
*/
var use$1 = (usable) => {
	if (!isReadableTapContext(usable)) throw new Error("A tap resource's `use()` only accepts a tap context.");
	return useTapContext(usable);
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-hooks/useSyncExternalStore.js
var useSyncExternalStore$1 = (subscribe, getSnapshot, getServerSnapshot = getSnapshot) => {
	const isFirstRender = useRef$2(true);
	const value = isFirstRender.current ? getServerSnapshot() : getSnapshot();
	isFirstRender.current = false;
	const [, forceUpdate] = useState$1(0);
	const onStoreChange = useEffectEvent$1(() => {
		if (!Object.is(value, getSnapshot())) forceUpdate((c) => c + 1);
	});
	useEffect$1(() => {
		onStoreChange();
		return subscribe(onStoreChange);
	}, [subscribe]);
	return value;
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-hooks/useDebugValue.js
var useDebugValue$1 = (_value, _format) => {};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-shim/useReactEffectEvent.js
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var ReactRuntime$3 = import_react.default;
function useReactEffectEventShim(callback) {
	const callbackRef = (0, import_react.useRef)(callback);
	(0, import_react.useInsertionEffect)(() => {
		callbackRef.current = callback;
	});
	return (0, import_react.useCallback)(((...args) => callbackRef.current(...args)), []);
}
var useReactEffectEvent = ReactRuntime$3.useEffectEvent ?? useReactEffectEventShim;
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-shim/index.js
var react_shim_exports = /* @__PURE__ */ __exportAll({
	createContext: () => createContext,
	default: () => import_react.default,
	use: () => use,
	useCallback: () => useCallback,
	useContext: () => useContext,
	useDebugValue: () => useDebugValue,
	useEffect: () => useEffect,
	useEffectEvent: () => useEffectEvent,
	useLayoutEffect: () => useLayoutEffect,
	useMemo: () => useMemo,
	useReducer: () => useReducer,
	useRef: () => useRef,
	useState: () => useState,
	useSyncExternalStore: () => useSyncExternalStore
});
__reExport(react_shim_exports, /* @__PURE__ */ __toESM(require_react()));
var inTap = () => peekResourceFiber() !== null;
var ReactRuntime$2 = import_react.default;
var useState = (initialState) => inTap() ? useState$1(initialState) : ReactRuntime$2.useState(initialState);
var useReducer = (reducer, initialArg, init) => inTap() ? useReducer$1(reducer, initialArg, init) : ReactRuntime$2.useReducer(reducer, initialArg, init);
var useRef = (initialValue) => inTap() ? useRef$2(initialValue) : ReactRuntime$2.useRef(initialValue);
var useMemo = (factory, deps) => inTap() ? useMemo$1(factory, deps) : ReactRuntime$2.useMemo(factory, deps);
var useCallback = (callback, deps) => inTap() ? useCallback$2(callback, deps) : ReactRuntime$2.useCallback(callback, deps);
var useEffect = (effect, deps) => inTap() ? useEffect$1(effect, deps) : ReactRuntime$2.useEffect(effect, deps);
var useLayoutEffect = (effect, deps) => inTap() ? useEffect$1(effect, deps) : ReactRuntime$2.useLayoutEffect(effect, deps);
var useEffectEvent = (callback) => inTap() ? useEffectEvent$1(callback) : useReactEffectEvent(callback);
var useSyncExternalStore = (subscribe, getSnapshot, getServerSnapshot) => inTap() ? useSyncExternalStore$1(subscribe, getSnapshot, getServerSnapshot) : ReactRuntime$2.useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
var useDebugValue = (value, format) => inTap() ? void 0 : ReactRuntime$2.useDebugValue(value, format);
var createContext = (defaultValue) => {
	const context = ReactRuntime$2.createContext(defaultValue);
	attachDefaultValueToContext(context, defaultValue);
	return context;
};
var use = (usable) => inTap() && isReadableTapContext(usable) ? use$1(usable) : ReactRuntime$2.use(usable);
var useContext = (context) => inTap() && isReadableTapContext(context) ? use$1(context) : ReactRuntime$2.useContext(context);
//#endregion
//#region node_modules/@assistant-ui/tap/dist/react-shim/compiler-runtime.js
var ReactRuntime$1 = import_react.default;
var MEMO_CACHE_SENTINEL = Symbol.for("react.memo_cache_sentinel");
var createMemoCache = (size) => new Array(size).fill(MEMO_CACHE_SENTINEL);
var cPolyfill = (size) => ReactRuntime$1.useMemo(() => {
	const $ = createMemoCache(size);
	$[MEMO_CACHE_SENTINEL] = true;
	return $;
}, []);
var c = (size) => {
	const fiber = peekResourceFiber();
	if (fiber === null) return (ReactRuntime$1.__COMPILER_RUNTIME?.c ?? cPolyfill)(size);
	const memoCache = fiber.memoCache;
	let data = memoCache.workInProgress;
	if (data === null) {
		const current = memoCache.current;
		data = current === null ? [] : current.map((array) => array.slice());
		memoCache.workInProgress = data;
	}
	const index = memoCache.index++;
	let cache = data[index];
	if (cache === void 0) {
		cache = createMemoCache(size);
		data[index] = cache;
	} else if (isDevelopment && cache.length !== size) console.error(`Expected a constant size argument for each invocation of c(). The previous cache was allocated with size ${cache.length} but size ${size} was requested.`);
	return cache;
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/core/resource.js
function resource(hook) {
	return (...args) => ({
		hook,
		args
	});
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/core/withKey.js
function withKey(key, element, deps) {
	return deps ? {
		...element,
		key,
		deps
	} : {
		...element,
		key
	};
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/core/scheduler.js
var MAX_FLUSH_LIMIT = 50;
var flushState = {
	schedulers: /* @__PURE__ */ new Set([]),
	isScheduled: false
};
var UpdateScheduler = class {
	_task;
	_isDirty = false;
	constructor(_task) {
		this._task = _task;
	}
	get isDirty() {
		return this._isDirty;
	}
	markDirty() {
		this._isDirty = true;
		flushState.schedulers.add(this);
		scheduleFlush();
	}
	runTask() {
		this._isDirty = false;
		this._task();
	}
};
var scheduleFlush = () => {
	if (flushState.isScheduled) return;
	flushState.isScheduled = true;
	scheduleMacrotask();
};
var flushScheduled = () => {
	try {
		const errors = [];
		let flushDepth = 0;
		for (const scheduler of flushState.schedulers) {
			flushState.schedulers.delete(scheduler);
			if (!scheduler.isDirty) continue;
			flushDepth++;
			if (flushDepth > MAX_FLUSH_LIMIT) throw new Error("Maximum update depth exceeded. This can happen when a resource repeatedly calls setState inside useEffect.");
			try {
				scheduler.runTask();
			} catch (error) {
				errors.push(error);
			}
		}
		if (errors.length > 0) if (errors.length === 1) throw errors[0];
		else {
			for (const error of errors) console.error(error);
			throw new AggregateError(errors, "Errors occurred during flushSync");
		}
	} finally {
		flushState.schedulers.clear();
		flushState.isScheduled = false;
	}
};
var scheduleMacrotask = (() => {
	if (typeof MessageChannel !== "undefined") {
		const channel = new MessageChannel();
		channel.port1.onmessage = flushScheduled;
		return () => channel.port2.postMessage(null);
	}
	return () => setTimeout(flushScheduled, 0);
})();
var flushTapSync = (callback) => {
	const prev = flushState;
	flushState = {
		schedulers: /* @__PURE__ */ new Set([]),
		isScheduled: true
	};
	try {
		const value = callback();
		flushScheduled();
		return value;
	} finally {
		flushState = prev;
	}
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/core/react-dispatcher.js
var tapDispatcher = {
	useState: useState$1,
	useReducer: useReducer$1,
	useRef: useRef$2,
	useMemo: useMemo$1,
	useCallback: useCallback$2,
	useEffect: useEffect$1,
	useLayoutEffect: useEffect$1,
	useInsertionEffect: useEffect$1,
	useEffectEvent: useEffectEvent$1,
	useContext: use$1,
	use: use$1,
	useSyncExternalStore: useSyncExternalStore$1,
	useDebugValue: useDebugValue$1
};
var ReactRuntime = import_react.default;
var internals = ReactRuntime.__CLIENT_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE ?? ReactRuntime.__SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED;
var slot = internals == null ? null : "H" in internals ? {
	get current() {
		return internals.H;
	},
	set current(d) {
		internals.H = d;
	}
} : "ReactCurrentDispatcher" in internals ? {
	get current() {
		return internals.ReactCurrentDispatcher.current;
	},
	set current(d) {
		internals.ReactCurrentDispatcher.current = d;
	}
} : null;
/**
* Runs a resource body with tap's React dispatcher installed, so real React
* hooks called inside it (`import { useState } from "react"`) route to tap, then
* restores the previous dispatcher. If React's internal dispatcher slot can't be
* found (an unsupported React version), the body runs unchanged and `react`
* hooks inside it keep throwing React's "invalid hook call".
*/
function withReactDispatcher(render) {
	if (!slot) return render();
	const previous = slot.current;
	slot.current = tapDispatcher;
	try {
		return render();
	} finally {
		slot.current = previous;
	}
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/core/ResourceFiber.js
function createResourceFiber(hook, root, markDirty = void 0, strictMode) {
	return {
		hook,
		root,
		markDirty,
		devStrictMode: strictMode,
		cells: [],
		contextDeps: null,
		wipContextDeps: null,
		commitCallbacks: null,
		wipCommitCallbacks: null,
		memoCache: {
			current: null,
			workInProgress: null,
			index: 0
		},
		renderPendingCells: null,
		currentIndex: 0,
		isFirstRender: true,
		isMounted: false,
		isNeverMounted: true
	};
}
function unmountResourceFiber(fiber) {
	if (!fiber.isMounted) throw new Error("Tried to unmount a fiber that is already unmounted");
	fiber.isMounted = false;
	cleanupAllEffects(fiber);
}
function renderResourceFiber(fiber, args) {
	fiber.memoCache.workInProgress = null;
	if (fiber.renderPendingCells !== null) {
		for (const cell of fiber.renderPendingCells) cell.renderQueue = null;
		fiber.renderPendingCells.clear();
	}
	let passes = 0;
	let value;
	do {
		if (++passes > 25) throw new Error("Too many re-renders. tap limits the number of renders to prevent an infinite loop.");
		fiber.memoCache.index = 0;
		withResourceFiber(fiber, () => {
			value = withReactDispatcher(() => fiber.hook(...args));
		});
	} while ((fiber.renderPendingCells?.size ?? 0) > 0);
	bubbleContextDeps(fiber);
	return value;
}
function commitResourceFiber(fiber) {
	const commitCallbacks = fiber.wipCommitCallbacks ?? fiber.commitCallbacks ?? [];
	fiber.wipCommitCallbacks = null;
	fiber.commitCallbacks = commitCallbacks;
	fiber.isMounted = true;
	fiber.contextDeps = fiber.wipContextDeps;
	commitRoot(fiber.root);
	if (fiber.memoCache.workInProgress !== null) {
		fiber.memoCache.current = fiber.memoCache.workInProgress;
		fiber.memoCache.workInProgress = null;
	}
	if (isDevelopment && fiber.isNeverMounted && fiber.devStrictMode === "root") {
		fiber.isNeverMounted = false;
		commitAllCallbacks(commitCallbacks);
		cleanupAllEffects(fiber);
	}
	fiber.isNeverMounted = false;
	commitAllCallbacks(commitCallbacks);
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/hooks/utils/useDevStrictMode.js
var getTapDevMode = () => {
	const currentResourceFiber = getCurrentResourceFiber();
	if (currentResourceFiber.devStrictMode) return currentResourceFiber.isFirstRender ? "child" : "root";
	return null;
};
var child = () => "child";
var notDevMode = () => null;
var useDevStrictModeReact = () => {
	if (!isDevelopment) return notDevMode;
	const count = useRef(0);
	useState(() => count.current++);
	if (count.current !== 2) return notDevMode;
	return child;
};
var useDevStrictMode = () => {
	return peekResourceFiber() ? getTapDevMode : useDevStrictModeReact();
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/hooks/useTapRoot.js
var useHostRoot = (render) => render();
var useTapRoot = (render) => {
	const scheduler = useMemo(() => new UpdateScheduler(() => handleUpdate()), []);
	const queue = useMemo(() => [], []);
	const getDevStrictMode = useDevStrictMode();
	const fiber = useMemo(() => {
		const root = createResourceFiberRoot((evaluate, apply) => {
			if (!scheduler.isDirty) {
				if (!evaluate()) return;
				apply();
			}
			setRootVersion(root, root.committedVersion + root.changelog.length);
			queue.push(apply);
			scheduler.markDirty();
		});
		return createResourceFiber(useHostRoot, root, void 0, getDevStrictMode());
	}, [
		queue,
		scheduler,
		getDevStrictMode
	]);
	const context = cloneCurrentTapContext();
	const drainedCount = fiber.root.version - fiber.root.committedVersion;
	const render2 = withTapContextRoot(context, () => {
		return renderResourceFiber(fiber, [render]);
	});
	const isMountedRef = useRef(false);
	const committedArgsRef = useRef([render]);
	const valueRef = useRef(render2);
	const subscribers = useMemo(() => /* @__PURE__ */ new Set(), []);
	const publish = (output) => {
		if (scheduler.isDirty || valueRef.current === output) return;
		valueRef.current = output;
		subscribers.forEach((listener) => listener());
	};
	const handleUpdate = useEffectEvent(() => {
		setRootVersion(fiber.root, fiber.root.committedVersion);
		queue.forEach((callback) => {
			if (isDevelopment && fiber.devStrictMode) callback();
			callback();
		});
		setRootVersion(fiber.root, fiber.root.committedVersion + fiber.root.changelog.length);
		if (isDevelopment && fiber.devStrictMode) withTapContextRoot(fiber.root.context, () => {
			return renderResourceFiber(fiber, committedArgsRef.current);
		});
		const render = withTapContextRoot(fiber.root.context, () => {
			return renderResourceFiber(fiber, committedArgsRef.current);
		});
		if (scheduler.isDirty) throw new Error("Scheduler is dirty, this should never happen");
		commitRoot(fiber.root);
		queue.length = 0;
		if (isMountedRef.current) commitResourceFiber(fiber);
		publish(render);
	});
	useEffect(() => {
		isMountedRef.current = true;
		return () => {
			isMountedRef.current = false;
			unmountResourceFiber(fiber);
		};
	}, [fiber]);
	useEffect(() => {
		committedArgsRef.current = [render];
		commitRoot(fiber.root);
		queue.splice(0, drainedCount);
		fiber.root.context = context;
		commitResourceFiber(fiber);
		publish(render2);
	});
	return useMemo(() => ({
		getValue: () => valueRef.current,
		subscribe: (listener) => {
			subscribers.add(listener);
			return () => subscribers.delete(listener);
		}
	}), [subscribers]);
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/hooks/utils/useResourceFiberHostUtils.js
var useResourceFiberHostUtilsTap = () => {
	const versionRef = useRef(0);
	const version = versionRef.current;
	const parent = getCurrentResourceFiber();
	return {
		version,
		markDirty: useMemo(() => () => {
			versionRef.current++;
			parent?.markDirty?.();
		}, [parent]),
		root: parent.root
	};
};
var useResourceFiberHostUtilsReact = () => {
	const root = useMemo(() => {
		return createResourceFiberRoot((evaluateUpdate, applyUpdate) => {
			let eagerBail = false;
			evaluate((version) => {
				eagerBail = !evaluateUpdate();
				return eagerBail ? version : version + 1;
			});
			if (!eagerBail) apply(applyUpdate);
		});
	}, []);
	const [version, apply] = useReducer((v, applyUpdate) => {
		setRootVersion(root, v);
		return v + (applyUpdate() ? 1 : 0);
	}, 0);
	const [, evaluate] = useState(0);
	setRootVersion(root, version);
	return {
		root,
		version,
		markDirty: void 0
	};
};
var useResourceFiberHost = () => {
	const getDevMode = useDevStrictMode();
	const { root, version, markDirty } = peekResourceFiber() ? useResourceFiberHostUtilsTap() : useResourceFiberHostUtilsReact();
	return {
		version,
		createFiber: useCallback((hook, _key, onDirty) => {
			return createResourceFiber(hook, root, onDirty ? () => {
				onDirty();
				markDirty?.();
			} : markDirty, getDevMode());
		}, [])
	};
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/hooks/utils/useRenderMemo.js
var useRenderMemo = (callback, deps, disableMemo) => {
	const stateRef = useRef(null);
	const state = stateRef.current ?? (stateRef.current = {
		wipDeps: null,
		wip: null,
		currentDeps: null,
		current: null
	});
	state.wipDeps = state.currentDeps;
	state.wip = state.current;
	useEffect(() => {
		state.currentDeps = state.wipDeps;
		state.current = state.wip;
	});
	if (!disableMemo && state.currentDeps && depsShallowEqual(state.currentDeps, deps)) return state.current;
	state.wipDeps = deps;
	state.wip = callback();
	return state.wip;
};
//#endregion
//#region node_modules/@assistant-ui/tap/dist/hooks/useResource.js
function useResource(element) {
	const { version, createFiber } = useResourceFiberHost();
	const fiber = useMemo(() => {
		return createFiber(element.hook, element.key);
	}, [
		element.hook,
		element.key,
		createFiber
	]);
	const result = useRenderMemo(() => ({ value: renderResourceFiber(fiber, element.args) }), [
		fiber,
		version,
		element.args
	], hasContextDepsChanged(fiber));
	useEffect(() => () => unmountResourceFiber(fiber), [fiber]);
	useEffect(() => {
		commitResourceFiber(fiber);
	}, [fiber, result]);
	return result.value;
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/hooks/useResources.js
var markChildDirty = (fibers, key) => {
	const state = fibers.get(key);
	if (state) state.isDirty = true;
};
var canReuse = (state, deps) => !state.isDirty && !hasContextDepsChanged(state.fiber) && deps !== void 0 && state.committedDeps !== void 0 && depsShallowEqual(state.committedDeps, deps);
var hasAnyChildContextDepsChanged = (fibers) => {
	if (!hasChangedContexts()) return false;
	for (const { fiber } of fibers.values()) if (hasContextDepsChanged(fiber)) return true;
	return false;
};
function useResources(elements) {
	const fibers = useMemo(() => /* @__PURE__ */ new Map(), []);
	const { version, createFiber } = useResourceFiberHost();
	const hasAnyContextDepsChanged = hasAnyChildContextDepsChanged(fibers);
	const val = useRenderMemo(() => {
		const seenKeys = /* @__PURE__ */ new Set();
		const values = [];
		let newCount = 0;
		for (let i = 0; i < elements.length; i++) {
			const element = elements[i];
			const elementKey = element.key;
			if (elementKey === void 0) throw new Error(`useResources did not provide a key for array at index ${i}`);
			if (seenKeys.has(elementKey)) throw new Error(`Duplicate key ${elementKey} in useResources`);
			seenKeys.add(elementKey);
			let state = fibers.get(elementKey);
			if (!state) {
				const fiber = createFiber(element.hook, element.key, () => markChildDirty(fibers, elementKey));
				state = {
					fiber,
					next: {
						value: renderResourceFiber(fiber, element.args),
						deps: element.deps
					},
					isDirty: false,
					committedDeps: void 0,
					committedValue: void 0
				};
				newCount++;
				fibers.set(elementKey, state);
			} else if (state.fiber.hook !== element.hook) {
				const fiber = createFiber(element.hook, element.key, () => markChildDirty(fibers, elementKey));
				const value = renderResourceFiber(fiber, element.args);
				state.next = {
					value,
					deps: element.deps,
					remount: fiber
				};
			} else if (canReuse(state, element.deps)) {
				if (state.fiber.contextDeps) bubbleContextDeps(state.fiber, state.fiber.contextDeps);
				state.next = "skip";
			} else {
				const value = renderResourceFiber(state.fiber, element.args);
				state.next = {
					value,
					deps: element.deps
				};
			}
			values.push(typeof state.next === "object" ? state.next.value : state.committedValue);
		}
		if (fibers.size > values.length - newCount) {
			for (const key of fibers.keys()) if (!seenKeys.has(key)) fibers.get(key).next = "delete";
		}
		return values;
	}, [
		elements,
		fibers,
		createFiber,
		version
	], hasAnyContextDepsChanged);
	useEffect(() => {
		return () => {
			for (const key of fibers.keys()) {
				const fiber = fibers.get(key).fiber;
				unmountResourceFiber(fiber);
			}
		};
	}, [fibers]);
	useEffect(() => {
		for (const [key, state] of fibers.entries()) {
			const next = state.next;
			if (next === "delete") {
				if (state.fiber.isMounted) unmountResourceFiber(state.fiber);
				fibers.delete(key);
			} else if (next === "skip") {} else {
				if (next.remount) {
					unmountResourceFiber(state.fiber);
					state.fiber = next.remount;
				}
				commitResourceFiber(state.fiber);
				state.committedDeps = next.deps;
				state.committedValue = next.value;
				state.isDirty = false;
			}
		}
	}, [val, fibers]);
	return val;
}
//#endregion
//#region node_modules/@assistant-ui/tap/dist/hooks/useTapHost.js
var useHostRender = (render) => render();
var useTapHost = (callback) => {
	const { createFiber } = useResourceFiberHost();
	const fiber = useMemo(() => createFiber(useHostRender, void 0), [createFiber]);
	const render = renderResourceFiber(fiber, [callback]);
	useEffect(() => {
		return () => {
			unmountResourceFiber(fiber);
		};
	}, [fiber]);
	let renderCommitted = false;
	const effects = () => {
		if (renderCommitted && fiber.isMounted) return;
		renderCommitted = true;
		commitResourceFiber(fiber);
	};
	useEffect(effects);
	return {
		value: render,
		effects
	};
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/model-context/types.js
var import_jsx_runtime = require_jsx_runtime();
var mergeModelContexts = (configSet) => {
	const configs = Array.from(configSet).map((c) => c.getModelContext()).sort((a, b) => (b.priority ?? 0) - (a.priority ?? 0));
	const toolPriorities = {};
	return configs.reduce((acc, config) => {
		const priority = config.priority ?? 0;
		if (config.system) if (acc.system) acc.system += `\n\n${config.system}`;
		else acc.system = config.system;
		if (config.tools) for (const [name, tool] of Object.entries(config.tools)) {
			const existing = acc.tools?.[name];
			if (existing && existing !== tool) {
				const existingPriority = toolPriorities[name];
				if (existingPriority === priority) throw new Error(`You tried to define a tool with the name ${name}, but it already exists.`);
				const higherPriorityTool = existingPriority > priority ? existing : tool;
				const lowerPriorityTool = existingPriority > priority ? tool : existing;
				acc.tools[name] = {
					...lowerPriorityTool,
					...higherPriorityTool
				};
				toolPriorities[name] = Math.max(existingPriority, priority);
				continue;
			}
			if (!acc.tools) acc.tools = {};
			acc.tools[name] = tool;
			toolPriorities[name] ??= priority;
		}
		if (config.config) acc.config = {
			...acc.config,
			...config.config
		};
		if (config.callSettings) acc.callSettings = {
			...acc.callSettings,
			...config.callSettings
		};
		if (config.unstable_composerMetadata) acc.unstable_composerMetadata = {
			...acc.unstable_composerMetadata,
			...config.unstable_composerMetadata
		};
		return acc;
	}, {});
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/utils/composite-context-provider.js
var CompositeContextProvider = class {
	_providers = /* @__PURE__ */ new Set();
	getModelContext() {
		return mergeModelContexts(this._providers);
	}
	registerModelContextProvider(provider) {
		this._providers.add(provider);
		const unsubscribe = provider.subscribe?.(() => {
			this.notifySubscribers();
		});
		this.notifySubscribers();
		return () => {
			this._providers.delete(provider);
			unsubscribe?.();
			this.notifySubscribers();
		};
	}
	_subscribers = /* @__PURE__ */ new Set();
	notifySubscribers() {
		for (const callback of this._subscribers) callback();
	}
	subscribe(callback) {
		this._subscribers.add(callback);
		return () => {
			this._subscribers.delete(callback);
		};
	}
};
//#endregion
//#region node_modules/@assistant-ui/store/dist/utils/tap-client-stack-context.js
/**
* Symbol used to get the client index from a ClientProxy.
*/
var SYMBOL_CLIENT_INDEX = Symbol("assistant-ui.store.clientIndex");
/**
* Get the index of a client (its position in the client stack when created).
*/
var getClientIndex = (client) => {
	return client[SYMBOL_CLIENT_INDEX];
};
var ClientStackContext = createContext([]);
/**
* Get the current client stack inside a tap resource.
*/
var useClientStack = () => {
	return use(ClientStackContext);
};
/**
* Execute a callback with a client pushed onto the stack.
* The stack is duplicated, not mutated.
*/
var useClientStackProvider = (client, callback) => {
	const $ = c(3);
	const currentStack = useClientStack();
	let t0;
	if ($[0] !== client || $[1] !== currentStack) {
		t0 = [...currentStack, client];
		$[0] = client;
		$[1] = currentStack;
		$[2] = t0;
	} else t0 = $[2];
	return useContextProvider(ClientStackContext, t0, callback);
};
//#endregion
//#region node_modules/@assistant-ui/store/dist/utils/BaseProxyHandler.js
var INTROSPECTION_PROPS = /* @__PURE__ */ new Set([
	"$$typeof",
	"nodeType",
	"then"
]);
/**
* Handles common proxy introspection properties.
* Returns the appropriate value for toStringTag, toJSON, and props that should return undefined.
* Returns `false` if the prop should be handled by the subclass.
*/
var handleIntrospectionProp = (prop, name) => {
	if (prop === Symbol.toStringTag) return name;
	if (typeof prop === "symbol") return void 0;
	if (prop === "toJSON") return () => name;
	if (INTROSPECTION_PROPS.has(prop)) return void 0;
	return false;
};
var BaseProxyHandler = class {
	getOwnPropertyDescriptor(_, prop) {
		const value = this.get(_, prop);
		if (value === void 0) return void 0;
		return {
			value,
			writable: false,
			enumerable: true,
			configurable: false
		};
	}
	set() {
		return false;
	}
	setPrototypeOf() {
		return false;
	}
	defineProperty() {
		return false;
	}
	deleteProperty() {
		return false;
	}
	preventExtensions() {
		return false;
	}
};
//#endregion
//#region node_modules/@assistant-ui/store/dist/useClientResource.js
/**
* Symbol used internally to get state from ClientProxy.
* This allows getState() to be optional in the user-facing client.
*/
var SYMBOL_GET_OUTPUT = Symbol("assistant-ui.store.getValue");
var getClientState = (client) => {
	const output = client[SYMBOL_GET_OUTPUT];
	if (!output) throw new Error("Client scope contains a non-client resource. Ensure your Derived get() returns a client created with useClientResource(), not a plain resource.");
	return output.getState?.();
};
var fieldAccessFns = /* @__PURE__ */ new Map();
function getOrCreateProxyFn(prop) {
	let template = fieldAccessFns.get(prop);
	if (!template) {
		template = function(...args) {
			if (!this || typeof this !== "object") throw new Error(`Method "${String(prop)}" called without proper context. This may indicate the function was called incorrectly.`);
			const output = this[SYMBOL_GET_OUTPUT];
			if (!output) throw new Error(`Method "${String(prop)}" called on invalid client proxy. Ensure you are calling this method on a valid client instance.`);
			const method = output[prop];
			if (!method) throw new Error(`Method "${String(prop)}" is not implemented.`);
			if (typeof method !== "function") throw new Error(`"${String(prop)}" is not a function.`);
			return method(...args);
		};
		fieldAccessFns.set(prop, template);
	}
	return template;
}
var ClientProxyHandler = class extends BaseProxyHandler {
	outputRef;
	index;
	boundFns;
	cachedReceiver;
	constructor(outputRef, index) {
		super();
		this.outputRef = outputRef;
		this.index = index;
	}
	get(_, prop, receiver) {
		if (prop === SYMBOL_GET_OUTPUT) return this.outputRef.current;
		if (prop === SYMBOL_CLIENT_INDEX) return this.index;
		const introspection = handleIntrospectionProp(prop, "ClientProxy");
		if (introspection !== false) return introspection;
		const value = this.outputRef.current[prop];
		if (typeof value === "function") {
			if (this.cachedReceiver !== receiver) {
				this.boundFns = /* @__PURE__ */ new Map();
				this.cachedReceiver = receiver;
			}
			let bound = this.boundFns.get(prop);
			if (!bound) {
				bound = getOrCreateProxyFn(prop).bind(receiver);
				this.boundFns.set(prop, bound);
			}
			return bound;
		}
		return value;
	}
	ownKeys() {
		return Object.keys(this.outputRef.current);
	}
	has(_, prop) {
		if (prop === SYMBOL_GET_OUTPUT) return true;
		if (prop === SYMBOL_CLIENT_INDEX) return true;
		return prop in this.outputRef.current;
	}
};
var useClientResource = (element) => {
	const valueRef = useRef(null);
	const index = useClientStack().length;
	const methods = useMemo(() => new Proxy({}, new ClientProxyHandler(valueRef, index)), [index]);
	const value = useClientStackProvider(methods, function WithClientStack() {
		return useResource(element);
	});
	if (!valueRef.current) valueRef.current = value;
	useEffect(() => {
		valueRef.current = value;
	});
	return {
		methods,
		state: value.getState?.(),
		key: element.key
	};
};
var ClientResource = resource(useClientResource);
//#endregion
//#region node_modules/@assistant-ui/store/dist/utils/proxied-assistant-state.js
var PROXIED_ASSISTANT_STATE_SYMBOL = Symbol("assistant-ui.store.proxiedAssistantState");
var isIgnoredKey = (key) => {
	return key === "on" || key === "subscribe" || typeof key === "symbol";
};
/**
* Proxied state that lazily accesses scope states
*/
var createProxiedAssistantState = (client) => {
	class ProxiedAssistantStateProxyHandler extends BaseProxyHandler {
		get(_, prop) {
			const introspection = handleIntrospectionProp(prop, "AssistantState");
			if (introspection !== false) return introspection;
			const scope = prop;
			if (isIgnoredKey(scope)) return void 0;
			return getClientState(client[scope]());
		}
		ownKeys() {
			return Object.keys(client).filter((key) => !isIgnoredKey(key));
		}
		has(_, prop) {
			return !isIgnoredKey(prop) && prop in client;
		}
	}
	return new Proxy({}, new ProxiedAssistantStateProxyHandler());
};
var getProxiedAssistantState = (client) => {
	return client[PROXIED_ASSISTANT_STATE_SYMBOL];
};
//#endregion
//#region node_modules/@assistant-ui/store/dist/utils/react-assistant-context.js
var NO_OP_SUBSCRIBE = () => () => {};
var createErrorClientField = (message) => {
	const fn = (() => {
		throw new Error(message);
	});
	fn.source = null;
	fn.query = null;
	return fn;
};
var DefaultAssistantClientProxyHandler = class extends BaseProxyHandler {
	get(_, prop) {
		if (prop === "subscribe") return NO_OP_SUBSCRIBE;
		if (prop === "on") return NO_OP_SUBSCRIBE;
		if (prop === PROXIED_ASSISTANT_STATE_SYMBOL) return DefaultAssistantClientProxiedAssistantState;
		const introspection = handleIntrospectionProp(prop, "DefaultAssistantClient");
		if (introspection !== false) return introspection;
		return createErrorClientField("You are using a component or hook that requires an AuiProvider. Wrap your component in an <AuiProvider> component.");
	}
	ownKeys() {
		return [
			"subscribe",
			"on",
			PROXIED_ASSISTANT_STATE_SYMBOL
		];
	}
	has(_, prop) {
		return prop === "subscribe" || prop === "on" || prop === PROXIED_ASSISTANT_STATE_SYMBOL;
	}
};
/** Default context value - throws "wrap in AuiProvider" error */
var DefaultAssistantClient = new Proxy({}, new DefaultAssistantClientProxyHandler());
var DefaultAssistantClientProxiedAssistantState = createProxiedAssistantState(DefaultAssistantClient);
/** Root prototype for created clients - throws "scope not defined" error */
var createRootAssistantClient = () => new Proxy({}, { get(_, prop) {
	const introspection = handleIntrospectionProp(prop, "AssistantClient");
	if (introspection !== false) return introspection;
	return createErrorClientField(`The current scope does not have a "${String(prop)}" property.`);
} });
/**
* React Context for the AssistantClient
*/
var AssistantContext = createContext(DefaultAssistantClient);
/**
* Carries the tap host's effects callback on the client so AuiProvider can
* mount the host's commit ahead of its children's effects.
*/
var AUI_USE_EFFECTS_SYMBOL = Symbol("assistant-ui.store.useEffects");
var NOOP_EFFECT = () => {};
var getTapEffects = (client) => {
	return client[AUI_USE_EFFECTS_SYMBOL] ?? NOOP_EFFECT;
};
var UseTapEffects = () => {
	"use no memo";
	useEffect(getTapEffects(useAssistantContextValue()));
	return null;
};
var useAssistantContextValue = () => {
	return useContext(AssistantContext);
};
/**
* Supplies an `AssistantClient` to the React tree.
*
* Place near the root of any subtree that uses {@link useAui} or the
* primitives built on it. Components rendered outside an `AuiProvider`
* receive a default client whose scope accessors throw on use, so
* missing-provider mistakes surface at the point of use.
*
* When mounting a runtime built with one of the runtime hooks, use
* {@link AssistantRuntimeProvider} — it installs an `AuiProvider`
* internally — rather than wiring `AuiProvider` yourself.
*
* @example
* ```tsx
* function ScopedAssistant({ children, scopes }) {
*   const aui = useAui(scopes);
*
*   return <AuiProvider value={aui}>{children}</AuiProvider>;
* }
* ```
*/
var AuiProvider = ({ value, children }) => {
	"use no memo";
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AssistantContext.Provider, {
		value,
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(UseTapEffects, {}), children]
	});
};
//#endregion
//#region node_modules/@assistant-ui/store/dist/Derived.js
/**
* Creates a derived client field that references a client from a parent scope.
* The get callback always calls the most recent version (useEffectEvent pattern).
*
* IMPORTANT: The `get` callback must return a client that was created via
* `useClientResource` (or `useClientLookup`/`useClientList` which use it internally).
* This is required for event scoping to work correctly.
*
* @example
* ```typescript
* const aui = useAui({
*   message: Derived({
*     source: "thread",
*     query: { index: 0 },
*     get: (aui) => aui.thread().message({ index: 0 }),
*   }),
* });
* ```
*/
var useDerived = (_config) => {
	return null;
};
var Derived = resource(useDerived);
//#endregion
//#region node_modules/@assistant-ui/store/dist/attachTransformScopes.js
var TRANSFORM_SCOPES = Symbol("assistant-ui.transform-scopes");
function attachTransformScopes(hook, transform) {
	const h = hook;
	if (h[TRANSFORM_SCOPES]) throw new Error("transformScopes is already attached to this resource");
	h[TRANSFORM_SCOPES] = transform;
}
function getTransformScopes(hook) {
	return hook[TRANSFORM_SCOPES];
}
//#endregion
//#region node_modules/@assistant-ui/store/dist/types/events.js
var normalizeEventSelector = (selector) => {
	if (typeof selector === "string") return {
		scope: selector.split(".")[0],
		event: selector
	};
	return {
		scope: selector.scope,
		event: selector.event
	};
};
//#endregion
//#region node_modules/@assistant-ui/store/dist/utils/tap-assistant-context.js
var AssistantTapContext = createContext(null);
var useAssistantTapContextProvider = (value, fn) => {
	return useContextProvider(AssistantTapContext, value, fn);
};
var useAssistantTapContext = () => {
	const ctx = use(AssistantTapContext);
	if (!ctx) throw new Error("AssistantTapContext is not available");
	return ctx;
};
var useAssistantClientRef = () => {
	return useAssistantTapContext().clientRef;
};
var useAssistantEmit = () => {
	const $ = c(3);
	const { emit } = useAssistantTapContext();
	const clientStack = useClientStack();
	let t0;
	if ($[0] !== clientStack || $[1] !== emit) {
		t0 = (event, payload) => {
			emit(event, payload, clientStack);
		};
		$[0] = clientStack;
		$[1] = emit;
		$[2] = t0;
	} else t0 = $[2];
	return useEffectEvent(t0);
};
//#endregion
//#region node_modules/@assistant-ui/store/dist/utils/splitClients.js
/**
* Splits a clients object into root clients and derived clients,
* applying transformScopes from root client elements.
*/
function splitClients(clients, baseClient) {
	const scopes = { ...clients };
	const visited = /* @__PURE__ */ new Set();
	let changed = true;
	while (changed) {
		changed = false;
		for (const clientElement of Object.values(scopes)) {
			if (clientElement.hook === useDerived) continue;
			if (visited.has(clientElement.hook)) continue;
			visited.add(clientElement.hook);
			const transform = getTransformScopes(clientElement.hook);
			if (transform) {
				transform(scopes, baseClient);
				changed = true;
				break;
			}
		}
	}
	const rootClients = {};
	const derivedClients = {};
	for (const [key, clientElement] of Object.entries(scopes)) if (clientElement.hook === useDerived) derivedClients[key] = clientElement;
	else rootClients[key] = clientElement;
	return {
		rootClients,
		derivedClients
	};
}
var useShallowMemoObject = (object) => {
	return useMemo(() => object, [...Object.entries(object).flat()]);
};
var useSplitClients = (clients, baseClient) => {
	const $ = c(6);
	let t0;
	if ($[0] !== baseClient || $[1] !== clients) {
		t0 = splitClients(clients, baseClient);
		$[0] = baseClient;
		$[1] = clients;
		$[2] = t0;
	} else t0 = $[2];
	const { rootClients, derivedClients } = t0;
	const t1 = useShallowMemoObject(rootClients);
	const t2 = useShallowMemoObject(derivedClients);
	let t3;
	if ($[3] !== t1 || $[4] !== t2) {
		t3 = {
			rootClients: t1,
			derivedClients: t2
		};
		$[3] = t1;
		$[4] = t2;
		$[5] = t3;
	} else t3 = $[5];
	return t3;
};
//#endregion
//#region node_modules/@assistant-ui/store/dist/utils/NotificationManager.js
var useNotificationManager = () => {
	const $ = c(3);
	let t0;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t0 = /* @__PURE__ */ new Map();
		$[0] = t0;
	} else t0 = $[0];
	const listeners = t0;
	let t1;
	if ($[1] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = /* @__PURE__ */ new Set();
		$[1] = t1;
	} else t1 = $[1];
	const wildcardListeners = t1;
	let t2;
	if ($[2] === Symbol.for("react.memo_cache_sentinel")) {
		const subscribers = /* @__PURE__ */ new Set();
		t2 = {
			on(event, callback) {
				const cb = callback;
				if (event === "*") {
					wildcardListeners.add(cb);
					return () => wildcardListeners.delete(cb);
				}
				let set = listeners.get(event);
				if (!set) {
					set = /* @__PURE__ */ new Set();
					listeners.set(event, set);
				}
				set.add(cb);
				return () => {
					set.delete(cb);
					if (set.size === 0) listeners.delete(event);
				};
			},
			emit(event_0, payload, clientStack) {
				const eventListeners = listeners.get(event_0);
				if (!eventListeners && wildcardListeners.size === 0) return;
				queueMicrotask(() => {
					const errors = [];
					if (eventListeners) for (const cb_0 of eventListeners) try {
						cb_0(payload, clientStack);
					} catch (t3) {
						const e = t3;
						errors.push(e);
					}
					if (wildcardListeners.size > 0) {
						const wrapped = {
							event: event_0,
							payload
						};
						for (const cb_1 of wildcardListeners) try {
							cb_1(wrapped, clientStack);
						} catch (t4) {
							const e_0 = t4;
							errors.push(e_0);
						}
					}
					if (errors.length > 0) if (errors.length === 1) throw errors[0];
					else {
						for (const error of errors) console.error(error);
						throw new AggregateError(errors, "Errors occurred during event emission");
					}
				});
			},
			subscribe(callback_0) {
				subscribers.add(callback_0);
				return () => subscribers.delete(callback_0);
			},
			notifySubscribers() {
				for (const cb_2 of subscribers) try {
					cb_2();
				} catch (t5) {
					console.error("NotificationManager: subscriber callback error", t5);
				}
			}
		};
		$[2] = t2;
	} else t2 = $[2];
	return t2;
};
var NotificationManager = resource(useNotificationManager);
//#endregion
//#region node_modules/@assistant-ui/store/dist/useAui.js
var useShallowMemoArray = (array) => {
	return useMemo(() => array, array);
};
var useRootClientResource = ({ element, emit, clientRef }) => {
	const { methods, state } = useAssistantTapContextProvider({
		clientRef,
		emit
	}, function WithTapContext() {
		return useClientResource(element);
	});
	return useMemo(() => ({
		state,
		methods
	}), [methods, state]);
};
var useRootClientAccessorResource = ({ element, notifications, clientRef, name }) => {
	const store = useTapRoot(function RootClient() {
		return useRootClientResource({
			element,
			emit: notifications.emit,
			clientRef
		});
	});
	useEffect(() => {
		return store.subscribe(notifications.notifySubscribers);
	}, [store, notifications]);
	return useMemo(() => {
		const clientFunction = () => store.getValue().methods;
		Object.defineProperties(clientFunction, {
			source: {
				value: "root",
				writable: false
			},
			query: {
				value: {},
				writable: false
			},
			name: {
				value: name,
				configurable: true
			}
		});
		return clientFunction;
	}, [store, name]);
};
var RootClientAccessorResource = resource(useRootClientAccessorResource);
var useNoOpRootClientsAccessorsResource = () => {
	const $ = c(2);
	let t0;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t0 = [];
		$[0] = t0;
	} else t0 = $[0];
	let t1;
	if ($[1] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = {
			clients: t0,
			subscribe: void 0,
			on: void 0
		};
		$[1] = t1;
	} else t1 = $[1];
	return t1;
};
var NoOpRootClientsAccessorsResource = resource(useNoOpRootClientsAccessorsResource);
var useRootClientsAccessors = (t0) => {
	const $ = c(14);
	const { clients: inputClients, clientRef } = t0;
	let t1;
	if ($[0] === Symbol.for("react.memo_cache_sentinel")) {
		t1 = NotificationManager();
		$[0] = t1;
	} else t1 = $[0];
	const notifications = useResource(t1);
	let t2;
	if ($[1] !== clientRef.parent || $[2] !== notifications.notifySubscribers) {
		t2 = () => clientRef.parent.subscribe(notifications.notifySubscribers);
		$[1] = clientRef.parent;
		$[2] = notifications.notifySubscribers;
		$[3] = t2;
	} else t2 = $[3];
	let t3;
	if ($[4] !== clientRef || $[5] !== notifications) {
		t3 = [clientRef, notifications];
		$[4] = clientRef;
		$[5] = notifications;
		$[6] = t3;
	} else t3 = $[6];
	useEffect(t2, t3);
	let t4;
	if ($[7] !== clientRef || $[8] !== inputClients || $[9] !== notifications) {
		t4 = Object.keys(inputClients).map((key) => withKey(key, RootClientAccessorResource({
			element: inputClients[key],
			notifications,
			clientRef,
			name: key
		})));
		$[7] = clientRef;
		$[8] = inputClients;
		$[9] = notifications;
		$[10] = t4;
	} else t4 = $[10];
	const results = useShallowMemoArray(useResources(t4));
	let t5;
	if ($[11] !== notifications || $[12] !== results) {
		t5 = {
			notifications,
			results
		};
		$[11] = notifications;
		$[12] = results;
		$[13] = t5;
	} else t5 = $[13];
	return t5;
};
var useRootClientsAccessorsResource = (props) => {
	const { clientRef } = props;
	const { notifications, results } = useRootClientsAccessors(props);
	return useMemo(() => {
		return {
			clients: results,
			subscribe: notifications.subscribe,
			on: function(selector, callback) {
				if (!this) throw new Error("const { on } = useAui() is not supported. Use aui.on() instead.");
				const { scope, event } = normalizeEventSelector(selector);
				if (scope !== "*") {
					if (this[scope].source === null) throw new Error(`Scope "${scope}" is not available. Use { scope: "*", event: "${event}" } to listen globally.`);
				}
				const localUnsub = notifications.on(event, (payload, clientStack) => {
					if (scope === "*") {
						callback(payload);
						return;
					}
					const scopeClient = this[scope]();
					if (scopeClient === clientStack[getClientIndex(scopeClient)]) callback(payload);
				});
				if (scope !== "*" && clientRef.parent[scope].source === null) return localUnsub;
				const parentUnsub = clientRef.parent.on(selector, callback);
				return () => {
					localUnsub();
					parentUnsub();
				};
			}
		};
	}, [
		results,
		notifications,
		clientRef
	]);
};
var RootClientsAccessorsResource = resource(useRootClientsAccessorsResource);
var useDerivedClientAccessorResource = ({ element, clientRef, name }) => {
	const propsRef = useRef(element.args[0]);
	propsRef.current = element.args[0];
	return useMemo(() => {
		const clientFunction = () => propsRef.current.get(clientRef.current);
		Object.defineProperties(clientFunction, {
			source: { value: propsRef.current.source },
			query: { value: propsRef.current.query },
			name: {
				value: name,
				configurable: true
			}
		});
		return clientFunction;
	}, [clientRef, name]);
};
var DerivedClientAccessorResource = resource(useDerivedClientAccessorResource);
var serializeMeta = (name, meta) => {
	let queryKey;
	try {
		const sorted = {};
		for (const k of Object.keys(meta.query).sort()) sorted[k] = meta.query[k];
		queryKey = JSON.stringify(sorted);
	} catch {
		queryKey = String(meta.query);
	}
	return `${name}::${meta.source}::${queryKey}`;
};
var useDerivedClientsAccessorsResource = (t0) => {
	const $ = c(3);
	const { clients, clientRef } = t0;
	let t1;
	if ($[0] !== clientRef || $[1] !== clients) {
		t1 = Object.keys(clients).map((key) => {
			const name = key;
			const element = clients[name];
			return withKey(serializeMeta(name, element.args[0]), DerivedClientAccessorResource({
				element,
				clientRef,
				name
			}));
		});
		$[0] = clientRef;
		$[1] = clients;
		$[2] = t1;
	} else t1 = $[2];
	return useShallowMemoArray(useResources(t1));
};
/**
* Resource that creates an extended AssistantClient.
*/
var useRootFields = (t0) => {
	const $ = c(3);
	const { rootClients, clientRef } = t0;
	let t1;
	if ($[0] !== clientRef || $[1] !== rootClients) {
		t1 = Object.keys(rootClients).length > 0 ? RootClientsAccessorsResource({
			clients: rootClients,
			clientRef
		}) : NoOpRootClientsAccessorsResource();
		$[0] = clientRef;
		$[1] = rootClients;
		$[2] = t1;
	} else t1 = $[2];
	return useResource(t1);
};
var useAssistantClient = ({ parent, clients }) => {
	const { rootClients, derivedClients } = useSplitClients(clients, parent);
	const clientRef = useRef({
		parent,
		current: null
	}).current;
	useEffect(() => {
		clientRef.current = client;
	});
	const rootFields = useRootFields({
		rootClients,
		clientRef
	});
	const derivedFields = useDerivedClientsAccessorsResource({
		clients: derivedClients,
		clientRef
	});
	const client = useMemo(() => {
		const proto = parent === DefaultAssistantClient ? createRootAssistantClient() : parent;
		const client_0 = Object.create(proto);
		Object.assign(client_0, {
			subscribe: rootFields.subscribe ?? parent.subscribe,
			on: rootFields.on ?? parent.on,
			[PROXIED_ASSISTANT_STATE_SYMBOL]: createProxiedAssistantState(client_0)
		});
		for (const field of rootFields.clients) client_0[field.name] = field;
		for (const field_0 of derivedFields) client_0[field_0.name] = field_0;
		return client_0;
	}, [
		parent,
		rootFields,
		derivedFields
	]);
	if (clientRef.current === null) clientRef.current = client;
	return client;
};
var useHostedAssistantClient = (props) => {
	const { value: client, effects } = useTapHost(function AssistantClientHost() {
		return useAssistantClient(props);
	});
	client[AUI_USE_EFFECTS_SYMBOL] = effects;
	return client;
};
/** @deprecated This API is highly experimental and may be changed in a minor release */
function useAui(clients, { parent } = { parent: useAssistantContextValue() }) {
	if (clients) return useHostedAssistantClient({
		parent: parent ?? DefaultAssistantClient,
		clients
	});
	if (parent === null) throw new Error("received null parent, this usage is not allowed");
	return parent;
}
//#endregion
//#region node_modules/@assistant-ui/store/dist/useAuiState.js
/**
* Subscribes to a slice of {@link AssistantState} and re-renders the
* component whenever that slice changes.
*
* The `selector` is called on every store update; its return value is
* compared by `Object.is`, and the component re-renders only when the
* selected slice changes. Returning the entire state object is not
* supported and throws at runtime — select a specific field instead, or
* compose multiple `useAuiState` calls. Returning a new object or array
* literal, including spreading `s.thread` into a new object, causes a
* re-render on every store update; either select primitives or return a
* memoized reference.
*
* @param selector - Pure function that derives a value from the current
*   assistant state. Should be cheap and referentially stable for equal
*   inputs (plain field reads, primitives, or memoized values).
* @returns The currently selected slice.
*
* @example
* ```tsx
* // Disable a button while a run is in flight.
* const isRunning = useAuiState((s) => s.thread.isRunning);
* ```
*
* @example
* ```tsx
* // Prefer multiple selectors over an inline object literal, which would
* // create a new reference on every render.
* const text = useAuiState((s) => s.composer.text);
* const canSend = useAuiState((s) => s.composer.canSend);
* ```
*/
var useAuiState = (selector) => {
	const $ = c(6);
	const aui = useAui();
	let t0;
	if ($[0] !== aui) {
		t0 = getProxiedAssistantState(aui);
		$[0] = aui;
		$[1] = t0;
	} else t0 = $[1];
	const proxiedState = t0;
	let t1;
	let t2;
	if ($[2] !== proxiedState || $[3] !== selector) {
		t1 = () => selector(proxiedState);
		t2 = () => selector(proxiedState);
		$[2] = proxiedState;
		$[3] = selector;
		$[4] = t1;
		$[5] = t2;
	} else {
		t1 = $[4];
		t2 = $[5];
	}
	const slice = useSyncExternalStore(aui.subscribe, t1, t2);
	if (slice === proxiedState) throw new Error("You tried to return the entire AssistantState. This is not supported due to technical limitations.");
	useDebugValue(slice);
	return slice;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/runtime-clients/useSubscribable.js
var useSubscribable = (subscribable) => {
	return useSyncExternalStore(subscribable.subscribe, subscribable.getState);
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/runtime-clients/thread-list-item-runtime-client.js
var useThreadListItemClient = (t0) => {
	const $ = c(20);
	const { runtime } = t0;
	const state = useSubscribable(runtime);
	const emit = useAssistantEmit();
	let t1;
	let t2;
	if ($[0] !== emit || $[1] !== runtime) {
		t1 = () => {
			const unsubscribers = [];
			for (const event of ["switchedTo", "switchedAway"]) {
				const unsubscribe = runtime.unstable_on(event, () => {
					emit(`threadListItem.${event}`, { threadId: runtime.getState().id });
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
	if ($[4] !== state) {
		t3 = () => state;
		$[4] = state;
		$[5] = t3;
	} else t3 = $[5];
	let t4;
	if ($[6] !== runtime) {
		t4 = () => runtime;
		$[6] = runtime;
		$[7] = t4;
	} else t4 = $[7];
	let t5;
	if ($[8] !== runtime.archive || $[9] !== runtime.delete || $[10] !== runtime.detach || $[11] !== runtime.generateTitle || $[12] !== runtime.initialize || $[13] !== runtime.rename || $[14] !== runtime.switchTo || $[15] !== runtime.unarchive || $[16] !== runtime.updateCustom || $[17] !== t3 || $[18] !== t4) {
		t5 = {
			getState: t3,
			switchTo: runtime.switchTo,
			rename: runtime.rename,
			updateCustom: runtime.updateCustom,
			archive: runtime.archive,
			unarchive: runtime.unarchive,
			delete: runtime.delete,
			generateTitle: runtime.generateTitle,
			initialize: runtime.initialize,
			detach: runtime.detach,
			__internal_getRuntime: t4
		};
		$[8] = runtime.archive;
		$[9] = runtime.delete;
		$[10] = runtime.detach;
		$[11] = runtime.generateTitle;
		$[12] = runtime.initialize;
		$[13] = runtime.rename;
		$[14] = runtime.switchTo;
		$[15] = runtime.unarchive;
		$[16] = runtime.updateCustom;
		$[17] = t3;
		$[18] = t4;
		$[19] = t5;
	} else t5 = $[19];
	return t5;
};
var ThreadListItemClient = resource(useThreadListItemClient);
//#endregion
//#region node_modules/zustand/esm/vanilla.mjs
var createStoreImpl = (createState) => {
	let state;
	const listeners = /* @__PURE__ */ new Set();
	const setState = (partial, replace) => {
		const nextState = typeof partial === "function" ? partial(state) : partial;
		if (!Object.is(nextState, state)) {
			const previousState = state;
			state = (replace != null ? replace : typeof nextState !== "object" || nextState === null) ? nextState : Object.assign({}, state, nextState);
			listeners.forEach((listener) => listener(state, previousState));
		}
	};
	const getState = () => state;
	const getInitialState = () => initialState;
	const subscribe = (listener) => {
		listeners.add(listener);
		return () => listeners.delete(listener);
	};
	const api = {
		setState,
		getState,
		getInitialState,
		subscribe
	};
	const initialState = state = createState(setState, getState, api);
	return api;
};
var createStore = ((createState) => createState ? createStoreImpl(createState) : createStoreImpl);
//#endregion
//#region node_modules/zustand/esm/react.mjs
var identity = (arg) => arg;
function useStore(api, selector = identity) {
	const slice = import_react.useSyncExternalStore(api.subscribe, import_react.useCallback(() => selector(api.getState()), [api, selector]), import_react.useCallback(() => selector(api.getInitialState()), [api, selector]));
	import_react.useDebugValue(slice);
	return slice;
}
var createImpl = (createState) => {
	const api = createStore(createState);
	const useBoundStore = (selector) => useStore(api, selector);
	Object.assign(useBoundStore, api);
	return useBoundStore;
};
var create = ((createState) => createState ? createImpl(createState) : createImpl);
//#endregion
//#region node_modules/@assistant-ui/core/dist/utils/json/is-json.js
function isRecord(value) {
	return value != null && typeof value === "object" && !Array.isArray(value);
}
function isJSONValue(value, currentDepth = 0) {
	if (currentDepth > 100) return false;
	if (value === null || typeof value === "string" || typeof value === "boolean") return true;
	if (typeof value === "number") return !Number.isNaN(value) && Number.isFinite(value);
	if (Array.isArray(value)) return value.every((item) => isJSONValue(item, currentDepth + 1));
	if (isRecord(value)) return Object.entries(value).every(([key, val]) => typeof key === "string" && isJSONValue(val, currentDepth + 1));
	return false;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/utils/json/is-json-equal.js
var MAX_JSON_DEPTH = 100;
var isJSONValueEqualAtDepth = (a, b, currentDepth) => {
	if (a === b) return true;
	if (currentDepth > MAX_JSON_DEPTH) return false;
	if (a == null || b == null) return false;
	if (Array.isArray(a)) {
		if (!Array.isArray(b) || a.length !== b.length) return false;
		return a.every((item, index) => isJSONValueEqualAtDepth(item, b[index], currentDepth + 1));
	}
	if (Array.isArray(b)) return false;
	if (!isRecord(a) || !isRecord(b)) return false;
	const aKeys = Object.keys(a);
	const bKeys = Object.keys(b);
	if (aKeys.length !== bKeys.length) return false;
	return aKeys.every((key) => Object.hasOwn(b, key) && isJSONValueEqualAtDepth(a[key], b[key], currentDepth + 1));
};
var isJSONValueEqual = (a, b) => {
	if (!isJSONValue(a) || !isJSONValue(b)) return false;
	return isJSONValueEqualAtDepth(a, b, 0);
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/model-context/interactable-composer-metadata.js
/**
* Reads the interactable snapshots stamped on a message's
* `metadata.custom.interactables`, or `undefined` if none. This is the read
* half of the snapshot channel — integrations use it to surface interactable
* state to the model (see `unstable_injectInteractableContext` in
* `@assistant-ui/react-ai-sdk` for the AI SDK implementation).
*
* @deprecated Unstable / Experimental (not actually removed).
*/
function unstable_getInteractableSnapshots(message) {
	const metadata = message.metadata;
	if (!metadata || typeof metadata !== "object") return void 0;
	const custom = metadata.custom;
	if (!custom || typeof custom !== "object") return void 0;
	const items = custom.interactables;
	return Array.isArray(items) ? items : void 0;
}
/** The model-facing tool name for an interactable `name`. One tool per name. */
function interactableToolName(name) {
	return `update_${name.replace(/[^a-zA-Z0-9_-]/g, "_")}`;
}
var getArrayItemId = (item) => {
	if (!isRecord(item)) return void 0;
	const id = item.id;
	return typeof id === "string" || typeof id === "number" ? id : void 0;
};
function applyArrayUpdate(prev, update, mintId) {
	let next = Array.isArray(update.set) ? [...update.set] : [...prev];
	if (update.clear === true) next = [];
	if (Array.isArray(update.remove) && update.remove.length > 0) {
		const ids = new Set(update.remove);
		next = next.filter((item) => {
			const id = getArrayItemId(item);
			return id !== void 0 ? !ids.has(id) : !ids.has(item);
		});
	}
	const patches = update.update;
	if (Array.isArray(patches) && patches.length > 0) next = next.map((item) => {
		const id = getArrayItemId(item);
		if (id === void 0 || !isRecord(item)) return item;
		const patch = patches.find((candidate) => isRecord(candidate) && candidate.id === id);
		return patch ? {
			...item,
			...patch
		} : item;
	});
	if (Array.isArray(update.add) && update.add.length > 0) {
		const added = mintId ? update.add.map((item) => {
			if (!isRecord(item) || item.id !== void 0) return item;
			const id = mintId();
			return id === void 0 ? item : {
				...item,
				id
			};
		}) : update.add;
		next = [...next, ...added];
	}
	return next;
}
/**
* The merge `update_*` tools apply: top-level keys replace, rest preserved.
* Array fields also accept operation objects (`add`, `update`, `remove`,
* `clear`, `set`) so collection edits do not need a companion manage_* tool.
*/
function shallowMergeInteractableState(prev, partial, options) {
	if (!isRecord(prev) || !isRecord(partial)) return partial;
	const baseline = isRecord(options?.arrayBaseline) ? options.arrayBaseline : prev;
	const next = { ...prev };
	for (const [key, value] of Object.entries(partial)) {
		const baseValue = baseline[key];
		if (Array.isArray(baseValue) && isRecord(value)) next[key] = applyArrayUpdate(baseValue, value, options?.idFactory && (options.idKeyedFields === void 0 || options.idKeyedFields.has(key)) ? () => options.idFactory?.(key) : void 0);
		else next[key] = value;
	}
	return next;
}
/**
* The top-level fields of `next` that differ from `known`, for stamping a
* partial snapshot. Returns `undefined` when a partial stamp has no benefit:
* the change is not expressible as a shallow merge (non-object states, or a
* top-level key was removed), or every field changed anyway — the caller
* falls back to a full snapshot.
*/
function shallowDiffInteractableState(known, next) {
	if (!isRecord(known) || !isRecord(next)) return void 0;
	for (const key of Object.keys(known)) if (!(key in next)) return void 0;
	const diff = {};
	for (const [key, value] of Object.entries(next)) if (!(key in known) || !isJSONValueEqual(known[key], value)) diff[key] = value;
	const changed = Object.keys(diff).length;
	if (changed === 0 || changed === Object.keys(next).length) return void 0;
	return diff;
}
var asToolCallPart = (part) => {
	if (!part || typeof part !== "object") return void 0;
	const p = part;
	return p.type === "tool-call" ? p : void 0;
};
/** Whether an accepted `update_*` call addressed instance `id`. */
var updateCallTargets = (p, id) => {
	if (!p.args || typeof p.args !== "object") return false;
	const result = isRecord(p.result) ? p.result : void 0;
	if (result?.success === false) return false;
	if (typeof result?.id === "string") return result.id === id;
	const argsId = p.args.id;
	return argsId === id || argsId === void 0;
};
var createAddedItemIdFactory = (result) => {
	const value = isRecord(result) ? result.addedItemIds : void 0;
	if (!isRecord(value)) return void 0;
	const idsByField = /* @__PURE__ */ new Map();
	for (const [field, ids] of Object.entries(value)) {
		if (!Array.isArray(ids)) continue;
		const stringIds = ids.filter((item) => typeof item === "string");
		if (stringIds.length > 0) idsByField.set(field, stringIds);
	}
	if (idsByField.size === 0) return void 0;
	return (field) => idsByField.get(field)?.shift();
};
var versionsCache = /* @__PURE__ */ new WeakMap();
/**
* Every version of interactable `id` recorded in the thread, oldest first,
* folded chronologically:
*
* - the tool call whose `toolCallId` equals `id` seeds the baseline with its
*   args (`origin: "create"`) — the `id: toolCallId` convention for
*   tool-created interactables,
* - a snapshot stamped on a user message is a `"user-edit"` version (a full
*   snapshot replaces the state; a partial one shallow-merges),
* - each accepted `update_*` call shallow-merges an `"update"` version.
*
* The last entry is the state the model knows. Partial snapshots and update
* calls with no baseline to merge into are skipped.
*
* @deprecated Unstable / Experimental (not actually removed).
*/
function unstable_getInteractableVersions(messages, id, name) {
	let byName = versionsCache.get(messages);
	if (!byName) {
		byName = /* @__PURE__ */ new Map();
		versionsCache.set(messages, byName);
	}
	let byId = byName.get(name);
	if (!byId) {
		byId = /* @__PURE__ */ new Map();
		byName.set(name, byId);
	}
	const cached = byId.get(id);
	if (cached) return cached;
	const toolName = interactableToolName(name);
	const versions = [];
	const current = () => versions[versions.length - 1];
	for (const msg of messages) {
		if (msg.role === "user") {
			const entry = unstable_getInteractableSnapshots(msg)?.find((it) => it.id === id);
			if (!entry) continue;
			if (entry.partial) {
				const prev = current();
				if (prev) versions.push({
					state: shallowMergeInteractableState(prev.state, entry.state),
					origin: "user-edit"
				});
			} else versions.push({
				state: entry.state,
				origin: "user-edit"
			});
			continue;
		}
		if (msg.role !== "assistant") continue;
		for (const part of msg.content ?? []) {
			const p = asToolCallPart(part);
			if (!p) continue;
			if (p.toolCallId === id && p.toolName === name) {
				if (p.args && typeof p.args === "object") versions.push({
					state: p.args,
					origin: "create",
					toolCallId: id
				});
			} else if (p.toolName === toolName && updateCallTargets(p, id)) {
				const prev = current();
				if (prev) {
					const { id: _id, ...partial } = p.args;
					const idFactory = createAddedItemIdFactory(p.result);
					versions.push({
						state: idFactory ? shallowMergeInteractableState(prev.state, partial, { idFactory }) : shallowMergeInteractableState(prev.state, partial),
						origin: "update",
						toolCallId: p.toolCallId
					});
				}
			}
		}
	}
	byId.set(id, versions);
	return versions;
}
/**
* The state the model knows for interactable `id` — its latest recorded
* version, or `undefined` when no baseline exists yet.
*/
function findModelKnownState(messages, id, name) {
	const versions = unstable_getInteractableVersions(messages, id, name);
	const last = versions[versions.length - 1];
	return last ? { state: last.state } : void 0;
}
/**
* Snapshot gate. Stamps an interactable only when the model doesn't already
* know its state (no baseline yet, or the live state differs from the folded
* thread record). A change that fits a shallow merge is stamped as a partial
* snapshot carrying just the changed fields; otherwise the full state is
* stamped. Other metadata keys pass through untouched.
*/
function gateInteractableComposerMetadata(meta, messages) {
	if (!meta) return void 0;
	const { interactables, ...rest } = meta;
	const gated = { ...rest };
	if (Array.isArray(interactables)) {
		const pending = [];
		for (const it of interactables) {
			if (!isJSONValue(it.state)) console.warn(`[Interactables] state for "${it.name}" (${it.id}) is not JSON-equatable (an undefined, NaN, Infinity, function, or symbol value?). It will be re-snapshotted on every send, recreating per-message growth. Use plain JSON values.`);
			const known = findModelKnownState(messages, it.id, it.name);
			if (!known) {
				pending.push({
					id: it.id,
					name: it.name,
					state: it.state
				});
				continue;
			}
			if (isJSONValueEqual(it.state, known.state)) continue;
			const diff = shallowDiffInteractableState(known.state, it.state);
			pending.push(diff ? {
				id: it.id,
				name: it.name,
				state: diff,
				partial: true
			} : {
				id: it.id,
				name: it.name,
				state: it.state
			});
		}
		if (pending.length) gated.interactables = pending;
	}
	return Object.keys(gated).length ? gated : void 0;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/utils/id.js
/**
* @deprecated This API is experimental and may change without notice.
*/
var generateId = customAlphabet("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz", 7);
var errorPrefix = "__error__";
var generateErrorMessageId = () => `${errorPrefix}${generateId()}`;
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/providers/ThreadListItemRuntimeProvider.js
var ThreadListItemRuntimeProvider = (t0) => {
	const $ = c(7);
	const { runtime, children } = t0;
	let t1;
	if ($[0] !== runtime) {
		t1 = ThreadListItemClient({ runtime });
		$[0] = runtime;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	if ($[2] !== t1) {
		t2 = { threadListItem: t1 };
		$[2] = t1;
		$[3] = t2;
	} else t2 = $[3];
	const aui = useAui(t2);
	let t3;
	if ($[4] !== aui || $[5] !== children) {
		t3 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AuiProvider, {
			value: aui,
			children
		});
		$[4] = aui;
		$[5] = children;
		$[6] = t3;
	} else t3 = $[6];
	return t3;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/utils/external-store-message.js
var symbolInnerMessage = Symbol("innerMessage");
var symbolInnerMessages = Symbol("innerMessages");
var EMPTY_ARRAY$3 = [];
/**
* Attach the original external store message(s) to a ThreadMessage or message part.
* This is a no-op if the target already has a bound message.
* Use `getExternalStoreMessages` to retrieve the bound messages later.
*
* @deprecated This API is experimental and may change without notice.
*/
var bindExternalStoreMessage = (target, message) => {
	if (symbolInnerMessage in target) return;
	target[symbolInnerMessage] = message;
};
var getExternalStoreMessages = (input) => {
	const container = "messages" in input ? input.messages : input;
	const value = container[symbolInnerMessages] || container[symbolInnerMessage];
	if (!value) return EMPTY_ARRAY$3;
	if (Array.isArray(value)) return value;
	container[symbolInnerMessages] = [value];
	return container[symbolInnerMessages];
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/subscribable/subscribable.js
var SKIP_UPDATE = Symbol("skip-update");
function shallowEqual$1(objA, objB) {
	if (objA === void 0 && objB === void 0) return true;
	if (objA === void 0) return false;
	if (objB === void 0) return false;
	for (const key of Object.keys(objA)) {
		const valueA = objA[key];
		const valueB = objB[key];
		if (!Object.is(valueA, valueB)) return false;
	}
	return true;
}
var BaseSubscribable = class {
	_subscribers = /* @__PURE__ */ new Set();
	subscribe(callback) {
		this._subscribers.add(callback);
		return () => this._subscribers.delete(callback);
	}
	waitForUpdate() {
		return new Promise((resolve) => {
			const unsubscribe = this.subscribe(() => {
				unsubscribe();
				resolve();
			});
		});
	}
	_notifySubscribers() {
		const errors = [];
		for (const callback of this._subscribers) try {
			callback();
		} catch (error) {
			errors.push(error);
		}
		if (errors.length > 0) if (errors.length === 1) throw errors[0];
		else {
			for (const error of errors) console.error(error);
			throw new AggregateError(errors);
		}
	}
};
var BaseSubject = class {
	_subscriptions = /* @__PURE__ */ new Set();
	_connection;
	get isConnected() {
		return !!this._connection;
	}
	notifySubscribers(payload) {
		for (const callback of this._subscriptions) callback(payload);
	}
	_updateConnection() {
		if (this._subscriptions.size > 0) {
			if (this._connection) return;
			this._connection = this._connect();
		} else {
			this._connection?.();
			this._connection = void 0;
		}
	}
	subscribe(callback) {
		this._subscriptions.add(callback);
		this._updateConnection();
		return () => {
			this._subscriptions.delete(callback);
			this._updateConnection();
		};
	}
};
var ShallowMemoizeSubject = class extends BaseSubject {
	binding;
	get path() {
		return this.binding.path;
	}
	constructor(binding) {
		super();
		this.binding = binding;
		const state = binding.getState();
		if (state === SKIP_UPDATE) throw new Error("Entry not available in the store");
		this._previousState = state;
	}
	_previousState;
	getState = () => {
		if (!this.isConnected) this._syncState();
		return this._previousState;
	};
	_syncState() {
		const state = this.binding.getState();
		if (state === SKIP_UPDATE) return false;
		if (shallowEqual$1(state, this._previousState)) return false;
		this._previousState = state;
		return true;
	}
	_connect() {
		const callback = () => {
			if (this._syncState()) this.notifySubscribers();
		};
		return this.binding.subscribe(callback);
	}
};
var LazyMemoizeSubject = class extends BaseSubject {
	binding;
	get path() {
		return this.binding.path;
	}
	constructor(binding) {
		super();
		this.binding = binding;
	}
	_previousStateDirty = true;
	_previousState;
	getState = () => {
		if (!this.isConnected || this._previousStateDirty) {
			const newState = this.binding.getState();
			if (newState !== SKIP_UPDATE) this._previousState = newState;
			this._previousStateDirty = false;
		}
		if (this._previousState === void 0) throw new Error("Entry not available in the store");
		return this._previousState;
	};
	_connect() {
		const callback = () => {
			this._previousStateDirty = true;
			this.notifySubscribers();
		};
		return this.binding.subscribe(callback);
	}
};
var NestedSubscriptionSubject = class extends BaseSubject {
	binding;
	get path() {
		return this.binding.path;
	}
	constructor(binding) {
		super();
		this.binding = binding;
	}
	getState() {
		return this.binding.getState();
	}
	outerSubscribe(callback) {
		return this.binding.subscribe(callback);
	}
	_connect() {
		const callback = () => {
			this.notifySubscribers();
		};
		let lastState = this.binding.getState();
		let innerUnsubscribe = lastState?.subscribe(callback);
		const onRuntimeUpdate = () => {
			const newState = this.binding.getState();
			if (newState === lastState) return;
			lastState = newState;
			innerUnsubscribe?.();
			innerUnsubscribe = newState?.subscribe(callback);
			callback();
		};
		const outerUnsubscribe = this.outerSubscribe(onRuntimeUpdate);
		return () => {
			outerUnsubscribe?.();
			innerUnsubscribe?.();
		};
	}
};
var EventSubscriptionSubject = class extends BaseSubject {
	config;
	constructor(config) {
		super();
		this.config = config;
	}
	getState() {
		return this.config.binding.getState();
	}
	outerSubscribe(callback) {
		return this.config.binding.subscribe(callback);
	}
	_connect() {
		const callback = (payload) => {
			this.notifySubscribers(payload);
		};
		let lastState = this.config.binding.getState();
		let innerUnsubscribe = lastState?.unstable_on(this.config.event, callback);
		const onRuntimeUpdate = () => {
			const newState = this.config.binding.getState();
			if (newState === lastState) return;
			lastState = newState;
			innerUnsubscribe?.();
			innerUnsubscribe = newState?.unstable_on(this.config.event, callback);
		};
		const outerUnsubscribe = this.outerSubscribe(onRuntimeUpdate);
		return () => {
			outerUnsubscribe?.();
			innerUnsubscribe?.();
		};
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/api/attachment-runtime.js
var AttachmentRuntimeImpl = class {
	_core;
	get path() {
		return this._core.path;
	}
	constructor(_core) {
		this._core = _core;
		this.__internal_bindMethods();
	}
	__internal_bindMethods() {
		this.getState = this.getState.bind(this);
		this.remove = this.remove.bind(this);
		this.subscribe = this.subscribe.bind(this);
	}
	getState() {
		return this._core.getState();
	}
	subscribe(callback) {
		return this._core.subscribe(callback);
	}
};
var ComposerAttachmentRuntime = class extends AttachmentRuntimeImpl {
	_composerApi;
	constructor(core, _composerApi) {
		super(core);
		this._composerApi = _composerApi;
	}
	remove() {
		const core = this._composerApi.getState();
		if (!core) throw new Error("Composer is not available");
		return core.removeAttachment(this.getState().id);
	}
};
var ThreadComposerAttachmentRuntimeImpl = class extends ComposerAttachmentRuntime {
	get source() {
		return "thread-composer";
	}
};
var EditComposerAttachmentRuntimeImpl = class extends ComposerAttachmentRuntime {
	get source() {
		return "edit-composer";
	}
};
var MessageAttachmentRuntimeImpl = class extends AttachmentRuntimeImpl {
	get source() {
		return "message";
	}
	remove() {
		throw new Error("Message attachments cannot be removed");
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/api/composer-runtime.js
var EMPTY_ARRAY$2 = Object.freeze([]);
var EMPTY_OBJECT = Object.freeze({});
var getThreadComposerState = (runtime) => {
	return Object.freeze({
		type: "thread",
		isEditing: runtime?.isEditing ?? false,
		canCancel: runtime?.canCancel ?? false,
		canSend: runtime?.canSend ?? false,
		isEmpty: runtime?.isEmpty ?? true,
		attachments: runtime?.attachments ?? EMPTY_ARRAY$2,
		text: runtime?.text ?? "",
		role: runtime?.role ?? "user",
		runConfig: runtime?.runConfig ?? EMPTY_OBJECT,
		attachmentAccept: runtime?.attachmentAccept ?? "",
		dictation: runtime?.dictation,
		quote: runtime?.quote,
		queue: runtime?.queue ?? EMPTY_ARRAY$2,
		value: runtime?.text ?? ""
	});
};
var getEditComposerState = (runtime) => {
	return Object.freeze({
		type: "edit",
		isEditing: runtime?.isEditing ?? false,
		canCancel: runtime?.canCancel ?? false,
		canSend: runtime?.canSend ?? false,
		isEmpty: runtime?.isEmpty ?? true,
		text: runtime?.text ?? "",
		role: runtime?.role ?? "user",
		attachments: runtime?.attachments ?? EMPTY_ARRAY$2,
		runConfig: runtime?.runConfig ?? EMPTY_OBJECT,
		attachmentAccept: runtime?.attachmentAccept ?? "",
		dictation: runtime?.dictation,
		quote: runtime?.quote,
		queue: runtime?.queue ?? EMPTY_ARRAY$2,
		parentId: runtime?.parentId ?? null,
		sourceId: runtime?.sourceId ?? null,
		value: runtime?.text ?? ""
	});
};
var ComposerRuntimeImpl = class {
	_core;
	get path() {
		return this._core.path;
	}
	constructor(_core) {
		this._core = _core;
	}
	__internal_bindMethods() {
		this.setText = this.setText.bind(this);
		this.setRunConfig = this.setRunConfig.bind(this);
		this.getState = this.getState.bind(this);
		this.subscribe = this.subscribe.bind(this);
		this.addAttachment = this.addAttachment.bind(this);
		this.reset = this.reset.bind(this);
		this.clearAttachments = this.clearAttachments.bind(this);
		this.send = this.send.bind(this);
		this.cancel = this.cancel.bind(this);
		this.steerQueueItem = this.steerQueueItem.bind(this);
		this.removeQueueItem = this.removeQueueItem.bind(this);
		this.setRole = this.setRole.bind(this);
		this.getAttachmentByIndex = this.getAttachmentByIndex.bind(this);
		this.startDictation = this.startDictation.bind(this);
		this.stopDictation = this.stopDictation.bind(this);
		this.setQuote = this.setQuote.bind(this);
		this.unstable_on = this.unstable_on.bind(this);
	}
	setText(text) {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		core.setText(text);
	}
	setRunConfig(runConfig) {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		core.setRunConfig(runConfig);
	}
	addAttachment(fileOrAttachment) {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		return core.addAttachment(fileOrAttachment);
	}
	reset() {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		return core.reset();
	}
	clearAttachments() {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		return core.clearAttachments();
	}
	send(options) {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		core.send(options);
	}
	cancel() {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		core.cancel();
	}
	steerQueueItem(queueItemId) {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		core.steerQueueItem(queueItemId);
	}
	removeQueueItem(queueItemId) {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		core.removeQueueItem(queueItemId);
	}
	setRole(role) {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		core.setRole(role);
	}
	startDictation() {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		core.startDictation();
	}
	stopDictation() {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		core.stopDictation();
	}
	setQuote(quote) {
		const core = this._core.getState();
		if (!core) throw new Error("Composer is not available");
		core.setQuote(quote);
	}
	subscribe(callback) {
		return this._core.subscribe(callback);
	}
	_eventSubscriptionSubjects = /* @__PURE__ */ new Map();
	unstable_on(event, callback) {
		let subject = this._eventSubscriptionSubjects.get(event);
		if (!subject) {
			subject = new EventSubscriptionSubject({
				event,
				binding: this._core
			});
			this._eventSubscriptionSubjects.set(event, subject);
		}
		return subject.subscribe(callback);
	}
};
var ThreadComposerRuntimeImpl = class extends ComposerRuntimeImpl {
	get path() {
		return this._core.path;
	}
	get type() {
		return "thread";
	}
	_getState;
	constructor(core) {
		const stateBinding = new LazyMemoizeSubject({
			path: core.path,
			getState: () => getThreadComposerState(core.getState()),
			subscribe: (callback) => core.subscribe(callback)
		});
		super({
			path: core.path,
			getState: () => core.getState(),
			subscribe: (callback) => stateBinding.subscribe(callback)
		});
		this._getState = stateBinding.getState.bind(stateBinding);
		this.__internal_bindMethods();
	}
	getState() {
		return this._getState();
	}
	getAttachmentByIndex(idx) {
		return new ThreadComposerAttachmentRuntimeImpl(new ShallowMemoizeSubject({
			path: {
				...this.path,
				attachmentSource: "thread-composer",
				attachmentSelector: {
					type: "index",
					index: idx
				},
				ref: `${this.path.ref}.attachments[${idx}]`
			},
			getState: () => {
				const attachment = this.getState().attachments[idx];
				if (!attachment) return SKIP_UPDATE;
				return {
					...attachment,
					source: "thread-composer"
				};
			},
			subscribe: (callback) => this._core.subscribe(callback)
		}), this._core);
	}
};
var EditComposerRuntimeImpl = class extends ComposerRuntimeImpl {
	_beginEdit;
	get path() {
		return this._core.path;
	}
	get type() {
		return "edit";
	}
	_getState;
	constructor(core, _beginEdit) {
		const stateBinding = new LazyMemoizeSubject({
			path: core.path,
			getState: () => getEditComposerState(core.getState()),
			subscribe: (callback) => core.subscribe(callback)
		});
		super({
			path: core.path,
			getState: () => core.getState(),
			subscribe: (callback) => stateBinding.subscribe(callback)
		});
		this._beginEdit = _beginEdit;
		this._getState = stateBinding.getState.bind(stateBinding);
		this.__internal_bindMethods();
	}
	__internal_bindMethods() {
		super.__internal_bindMethods();
		this.beginEdit = this.beginEdit.bind(this);
	}
	getState() {
		return this._getState();
	}
	beginEdit() {
		this._beginEdit();
	}
	getAttachmentByIndex(idx) {
		return new EditComposerAttachmentRuntimeImpl(new ShallowMemoizeSubject({
			path: {
				...this.path,
				attachmentSource: "edit-composer",
				attachmentSelector: {
					type: "index",
					index: idx
				},
				ref: `${this.path.ref}.attachments[${idx}]`
			},
			getState: () => {
				const attachment = this.getState().attachments[idx];
				if (!attachment) return SKIP_UPDATE;
				return {
					...attachment,
					source: "edit-composer"
				};
			},
			subscribe: (callback) => this._core.subscribe(callback)
		}), this._core);
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/utils/text.js
var getThreadMessageText = (message) => {
	return message.content.filter((part) => part.type === "text").map((part) => part.text).join("\n\n");
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/utils/resolveToolApprovalResponse.js
var APPROVED_BY_KIND = {
	"allow-once": true,
	"allow-always": true,
	"reject-once": false,
	"reject-always": false
};
/**
* Resolves a renderer-facing approval response (boolean or optionId form)
* against the approval's option list into the runtime-facing decision shape.
*/
var resolveToolApprovalResponse = (approval, response) => {
	let approved;
	let optionId;
	if ("optionId" in response) {
		const option = approval.options?.find((o) => o.id === response.optionId);
		if (!option) throw new Error(`Tool approval has no option with id "${response.optionId}"`);
		if ("approved" in response) approved = response.approved;
		else {
			if (!Object.hasOwn(APPROVED_BY_KIND, option.kind)) throw new Error(`Tool approval option "${option.id}" has a custom kind "${option.kind}"; respond with an explicit approved value instead`);
			approved = APPROVED_BY_KIND[option.kind];
		}
		optionId = option.id;
	} else approved = response.approved;
	return {
		approvalId: approval.id,
		approved,
		...optionId !== void 0 && { optionId },
		...response.reason != null && { reason: response.reason }
	};
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/api/message-part-runtime.js
var MessagePartRuntimeImpl = class {
	contentBinding;
	messageApi;
	threadApi;
	get path() {
		return this.contentBinding.path;
	}
	constructor(contentBinding, messageApi, threadApi) {
		this.contentBinding = contentBinding;
		this.messageApi = messageApi;
		this.threadApi = threadApi;
		this.__internal_bindMethods();
	}
	__internal_bindMethods() {
		this.addToolResult = this.addToolResult.bind(this);
		this.resumeToolCall = this.resumeToolCall.bind(this);
		this.respondToToolApproval = this.respondToToolApproval.bind(this);
		this.getState = this.getState.bind(this);
		this.subscribe = this.subscribe.bind(this);
	}
	getState() {
		return this.contentBinding.getState();
	}
	addToolResult(result) {
		const state = this.contentBinding.getState();
		if (!state) throw new Error("Message part is not available");
		if (state.type !== "tool-call") throw new Error("Tried to add tool result to non-tool message part");
		if (!this.messageApi) throw new Error("Message API is not available. This is likely a bug in assistant-ui.");
		if (!this.threadApi) throw new Error("Thread API is not available");
		const message = this.messageApi.getState();
		if (!message) throw new Error("Message is not available");
		const toolName = state.toolName;
		const toolCallId = state.toolCallId;
		const response = ToolResponse.toResponse(result);
		this.threadApi.getState().addToolResult({
			messageId: message.id,
			toolName,
			toolCallId,
			result: response.result,
			artifact: response.artifact,
			isError: response.isError
		});
	}
	resumeToolCall(payload) {
		const state = this.contentBinding.getState();
		if (!state) throw new Error("Message part is not available");
		if (state.type !== "tool-call") throw new Error("Tried to resume tool call on non-tool message part");
		if (!this.threadApi) throw new Error("Thread API is not available");
		const toolCallId = state.toolCallId;
		this.threadApi.getState().resumeToolCall({
			toolCallId,
			payload
		});
	}
	respondToToolApproval(response) {
		const state = this.contentBinding.getState();
		if (!state) throw new Error("Message part is not available");
		if (state.type !== "tool-call") throw new Error("Tried to respond to tool approval on non-tool message part");
		if (!state.approval || state.approval.approved !== void 0 || state.approval.resolution !== void 0) throw new Error("Tool call has no pending approval");
		if (!this.threadApi) throw new Error("Thread API is not available");
		this.threadApi.getState().respondToToolApproval(resolveToolApprovalResponse(state.approval, response));
	}
	subscribe(callback) {
		return this.contentBinding.subscribe(callback);
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/api/message-runtime.js
var COMPLETE_STATUS = Object.freeze({ type: "complete" });
var toMessagePartStatus = (message, partIndex, part) => {
	if (message.role !== "assistant") return COMPLETE_STATUS;
	if (part.type === "tool-call") if (!part.result) return message.status;
	else return COMPLETE_STATUS;
	const isLastPart = partIndex === Math.max(0, message.content.length - 1);
	if (message.status.type === "requires-action") return COMPLETE_STATUS;
	return isLastPart ? message.status : COMPLETE_STATUS;
};
var getMessagePartState = (message, partIndex) => {
	const part = message.content[partIndex];
	if (!part) return SKIP_UPDATE;
	const status = toMessagePartStatus(message, partIndex, part);
	return Object.freeze({
		...part,
		[symbolInnerMessage]: part[symbolInnerMessage],
		status
	});
};
var MessageRuntimeImpl = class {
	_core;
	_threadBinding;
	get path() {
		return this._core.path;
	}
	constructor(_core, _threadBinding) {
		this._core = _core;
		this._threadBinding = _threadBinding;
		this.composer = new EditComposerRuntimeImpl(new NestedSubscriptionSubject({
			path: {
				...this.path,
				ref: `${this.path.ref}${this.path.ref}.composer`,
				composerSource: "edit"
			},
			getState: this._getEditComposerRuntimeCore,
			subscribe: (callback) => this._threadBinding.subscribe(callback)
		}), () => this._threadBinding.getState().beginEdit(this._core.getState().id));
		this.__internal_bindMethods();
	}
	__internal_bindMethods() {
		this.reload = this.reload.bind(this);
		this.delete = this.delete.bind(this);
		this.getState = this.getState.bind(this);
		this.subscribe = this.subscribe.bind(this);
		this.getMessagePartByIndex = this.getMessagePartByIndex.bind(this);
		this.getMessagePartByToolCallId = this.getMessagePartByToolCallId.bind(this);
		this.getAttachmentByIndex = this.getAttachmentByIndex.bind(this);
		this.unstable_getCopyText = this.unstable_getCopyText.bind(this);
		this.speak = this.speak.bind(this);
		this.stopSpeaking = this.stopSpeaking.bind(this);
		this.submitFeedback = this.submitFeedback.bind(this);
		this.switchToBranch = this.switchToBranch.bind(this);
	}
	composer;
	_getEditComposerRuntimeCore = () => {
		return this._threadBinding.getState().getEditComposer(this._core.getState().id);
	};
	getState() {
		return this._core.getState();
	}
	delete() {
		const state = this._core.getState();
		return this._threadBinding.getState().deleteMessage(state.id);
	}
	reload(reloadConfig = {}) {
		const editComposerRuntimeCore = this._getEditComposerRuntimeCore();
		const composerRuntimeCore = editComposerRuntimeCore ?? this._threadBinding.getState().composer;
		const composer = editComposerRuntimeCore ?? composerRuntimeCore;
		const { runConfig = composer.runConfig } = reloadConfig;
		const state = this._core.getState();
		if (state.role !== "assistant") throw new Error("Can only reload assistant messages");
		this._threadBinding.getState().startRun({
			parentId: state.parentId,
			sourceId: state.id,
			runConfig
		});
	}
	speak() {
		const state = this._core.getState();
		return this._threadBinding.getState().speak(state.id);
	}
	stopSpeaking() {
		const state = this._core.getState();
		if (this._threadBinding.getState().speech?.messageId === state.id) this._threadBinding.getState().stopSpeaking();
		else throw new Error("Message is not being spoken");
	}
	submitFeedback({ type }) {
		const state = this._core.getState();
		this._threadBinding.getState().submitFeedback({
			messageId: state.id,
			type
		});
	}
	switchToBranch({ position, branchId }) {
		const state = this._core.getState();
		if (branchId && position) throw new Error("May not specify both branchId and position");
		else if (!branchId && !position) throw new Error("Must specify either branchId or position");
		const branches = this._threadBinding.getState().getBranches(state.id);
		let targetBranch = branchId;
		if (position === "previous") targetBranch = branches[state.branchNumber - 2];
		else if (position === "next") targetBranch = branches[state.branchNumber];
		if (!targetBranch) throw new Error("Branch not found");
		this._threadBinding.getState().switchToBranch(targetBranch);
	}
	unstable_getCopyText() {
		return getThreadMessageText(this.getState());
	}
	subscribe(callback) {
		return this._core.subscribe(callback);
	}
	getMessagePartByIndex(idx) {
		if (idx < 0) throw new Error("Message part index must be >= 0");
		return new MessagePartRuntimeImpl(new ShallowMemoizeSubject({
			path: {
				...this.path,
				ref: `${this.path.ref}${this.path.ref}.content[${idx}]`,
				messagePartSelector: {
					type: "index",
					index: idx
				}
			},
			getState: () => {
				return getMessagePartState(this.getState(), idx);
			},
			subscribe: (callback) => this._core.subscribe(callback)
		}), this._core, this._threadBinding);
	}
	getMessagePartByToolCallId(toolCallId) {
		return new MessagePartRuntimeImpl(new ShallowMemoizeSubject({
			path: {
				...this.path,
				ref: this.path.ref + `${this.path.ref}.content[toolCallId=${JSON.stringify(toolCallId)}]`,
				messagePartSelector: {
					type: "toolCallId",
					toolCallId
				}
			},
			getState: () => {
				const state = this._core.getState();
				const idx = state.content.findIndex((part) => part.type === "tool-call" && part.toolCallId === toolCallId);
				if (idx === -1) return SKIP_UPDATE;
				return getMessagePartState(state, idx);
			},
			subscribe: (callback) => this._core.subscribe(callback)
		}), this._core, this._threadBinding);
	}
	getAttachmentByIndex(idx) {
		return new MessageAttachmentRuntimeImpl(new ShallowMemoizeSubject({
			path: {
				...this.path,
				ref: `${this.path.ref}${this.path.ref}.attachments[${idx}]`,
				attachmentSource: "message",
				attachmentSelector: {
					type: "index",
					index: idx
				}
			},
			getState: () => {
				const attachment = this.getState().attachments?.[idx];
				if (!attachment) return SKIP_UPDATE;
				return {
					...attachment,
					source: "message"
				};
			},
			subscribe: (callback) => this._core.subscribe(callback)
		}));
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/api/thread-runtime.js
var toResumeRunConfig = (message) => {
	return {
		parentId: message.parentId ?? null,
		sourceId: message.sourceId ?? null,
		runConfig: message.runConfig ?? {},
		...message.stream ? { stream: message.stream } : {}
	};
};
var toStartRunConfig = (message) => {
	return {
		parentId: message.parentId ?? null,
		sourceId: message.sourceId ?? null,
		runConfig: message.runConfig ?? {}
	};
};
var toAppendMessage = (messages, message) => {
	if (typeof message === "string") return {
		createdAt: /* @__PURE__ */ new Date(),
		parentId: messages.at(-1)?.id ?? null,
		sourceId: null,
		runConfig: {},
		role: "user",
		content: [{
			type: "text",
			text: message
		}],
		attachments: [],
		metadata: { custom: {} }
	};
	return {
		createdAt: message.createdAt ?? /* @__PURE__ */ new Date(),
		parentId: message.parentId ?? messages.at(-1)?.id ?? null,
		sourceId: message.sourceId ?? null,
		role: message.role ?? "user",
		content: message.content,
		attachments: message.attachments ?? [],
		metadata: message.metadata ?? { custom: {} },
		runConfig: message.runConfig ?? {},
		startRun: message.startRun
	};
};
var getThreadState = (runtime, threadListItemState) => {
	const lastMessage = runtime.messages.at(-1);
	return Object.freeze({
		threadId: threadListItemState.id,
		metadata: threadListItemState,
		capabilities: runtime.capabilities,
		isDisabled: runtime.isDisabled,
		isLoading: runtime.isLoading,
		isRunning: runtime.isRunning ?? (lastMessage?.role !== "assistant" ? false : lastMessage.status.type === "running"),
		messages: runtime.messages,
		state: runtime.state,
		suggestions: runtime.suggestions,
		extras: runtime.extras,
		speech: runtime.speech,
		voice: runtime.voice
	});
};
var ThreadRuntimeImpl = class {
	get path() {
		return this._threadBinding.path;
	}
	get __internal_threadBinding() {
		return this._threadBinding;
	}
	_threadBinding;
	constructor(threadBinding, threadListItemBinding) {
		const stateBinding = new ShallowMemoizeSubject({
			path: threadBinding.path,
			getState: () => getThreadState(threadBinding.getState(), threadListItemBinding.getState()),
			subscribe: (callback) => {
				const sub1 = threadBinding.subscribe(callback);
				const sub2 = threadListItemBinding.subscribe(callback);
				return () => {
					sub1();
					sub2();
				};
			}
		});
		this._threadBinding = {
			path: threadBinding.path,
			getState: () => threadBinding.getState(),
			getStateState: () => stateBinding.getState(),
			outerSubscribe: (callback) => threadBinding.outerSubscribe(callback),
			subscribe: (callback) => threadBinding.subscribe(callback)
		};
		this.composer = new ThreadComposerRuntimeImpl(new NestedSubscriptionSubject({
			path: {
				...this.path,
				ref: `${this.path.ref}.composer`,
				composerSource: "thread"
			},
			getState: () => this._threadBinding.getState().composer,
			subscribe: (callback) => this._threadBinding.subscribe(callback)
		}));
		this.__internal_bindMethods();
	}
	__internal_bindMethods() {
		this.append = this.append.bind(this);
		this.deleteMessage = this.deleteMessage.bind(this);
		this.resumeRun = this.resumeRun.bind(this);
		this.importExternalState = this.importExternalState.bind(this);
		this.exportExternalState = this.exportExternalState.bind(this);
		this.startRun = this.startRun.bind(this);
		this.cancelRun = this.cancelRun.bind(this);
		this.stopSpeaking = this.stopSpeaking.bind(this);
		this.connectVoice = this.connectVoice.bind(this);
		this.disconnectVoice = this.disconnectVoice.bind(this);
		this.muteVoice = this.muteVoice.bind(this);
		this.unmuteVoice = this.unmuteVoice.bind(this);
		this.getVoiceVolume = this.getVoiceVolume.bind(this);
		this.subscribeVoiceVolume = this.subscribeVoiceVolume.bind(this);
		this.export = this.export.bind(this);
		this.import = this.import.bind(this);
		this.reset = this.reset.bind(this);
		this.getMessageByIndex = this.getMessageByIndex.bind(this);
		this.getMessageById = this.getMessageById.bind(this);
		this.subscribe = this.subscribe.bind(this);
		this.unstable_on = this.unstable_on.bind(this);
		this.getModelContext = this.getModelContext.bind(this);
		this.getState = this.getState.bind(this);
	}
	composer;
	getState() {
		return this._threadBinding.getStateState();
	}
	append(message) {
		this._threadBinding.getState().append(toAppendMessage(this._threadBinding.getState().messages, message));
	}
	deleteMessage(messageId) {
		return this._threadBinding.getState().deleteMessage(messageId);
	}
	subscribe(callback) {
		return this._threadBinding.subscribe(callback);
	}
	getModelContext() {
		return this._threadBinding.getState().getModelContext();
	}
	startRun(config) {
		return this._threadBinding.getState().startRun(toStartRunConfig(config));
	}
	resumeRun(config) {
		return this._threadBinding.getState().resumeRun(toResumeRunConfig(config));
	}
	exportExternalState() {
		return this._threadBinding.getState().exportExternalState();
	}
	importExternalState(state) {
		this._threadBinding.getState().importExternalState(state);
	}
	cancelRun() {
		this._threadBinding.getState().cancelRun();
	}
	stopSpeaking() {
		return this._threadBinding.getState().stopSpeaking();
	}
	connectVoice() {
		this._threadBinding.getState().connectVoice();
	}
	disconnectVoice() {
		this._threadBinding.getState().disconnectVoice();
	}
	getVoiceVolume() {
		return this._threadBinding.getState().getVoiceVolume();
	}
	subscribeVoiceVolume(callback) {
		return this._threadBinding.getState().subscribeVoiceVolume(callback);
	}
	muteVoice() {
		this._threadBinding.getState().muteVoice();
	}
	unmuteVoice() {
		this._threadBinding.getState().unmuteVoice();
	}
	export() {
		return this._threadBinding.getState().export();
	}
	import(data) {
		this._threadBinding.getState().import(data);
	}
	reset(initialMessages) {
		this._threadBinding.getState().reset(initialMessages);
	}
	getMessageByIndex(idx) {
		if (idx < 0) throw new Error("Message index must be >= 0");
		return this._getMessageRuntime({
			...this.path,
			ref: `${this.path.ref}.messages[${idx}]`,
			messageSelector: {
				type: "index",
				index: idx
			}
		}, () => {
			const messages = this._threadBinding.getState().messages;
			const message = messages[idx];
			if (!message) return void 0;
			return {
				message,
				parentId: messages[idx - 1]?.id ?? null,
				index: idx
			};
		});
	}
	getMessageById(messageId) {
		return this._getMessageRuntime({
			...this.path,
			ref: `${this.path.ref}.messages[messageId=${JSON.stringify(messageId)}]`,
			messageSelector: {
				type: "messageId",
				messageId
			}
		}, () => this._threadBinding.getState().getMessageById(messageId));
	}
	_getMessageRuntime(path, callback) {
		return new MessageRuntimeImpl(new ShallowMemoizeSubject({
			path,
			getState: () => {
				const { message, parentId, index } = callback() ?? {};
				const { messages, speech: speechState } = this._threadBinding.getState();
				if (!message || parentId === void 0 || index === void 0) return SKIP_UPDATE;
				const branches = this._threadBinding.getState().getBranches(message.id);
				return {
					...message,
					[symbolInnerMessage]: message[symbolInnerMessage],
					index,
					isLast: messages.at(-1)?.id === message.id,
					parentId,
					branchNumber: branches.indexOf(message.id) + 1,
					branchCount: branches.length,
					speech: speechState?.messageId === message.id ? speechState : void 0
				};
			},
			subscribe: (callback) => this._threadBinding.subscribe(callback)
		}), this._threadBinding);
	}
	_eventSubscriptionSubjects = /* @__PURE__ */ new Map();
	unstable_on(event, callback) {
		let subject = this._eventSubscriptionSubjects.get(event);
		if (!subject) {
			subject = new EventSubscriptionSubject({
				event,
				binding: this._threadBinding
			});
			this._eventSubscriptionSubjects.set(event, subject);
		}
		return subject.subscribe(callback);
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/RuntimeAdapterProvider.js
var RuntimeAdaptersContext = createContext(null);
var RuntimeAdapterProvider = (t0) => {
	const $ = c(6);
	const { adapters, children } = t0;
	const context = useContext(RuntimeAdaptersContext);
	let t1;
	if ($[0] !== adapters || $[1] !== context) {
		t1 = {
			...context,
			...adapters
		};
		$[0] = adapters;
		$[1] = context;
		$[2] = t1;
	} else t1 = $[2];
	const value = t1;
	let t2;
	if ($[3] !== children || $[4] !== value) {
		t2 = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RuntimeAdaptersContext.Provider, {
			value,
			children
		});
		$[3] = children;
		$[4] = value;
		$[5] = t2;
	} else t2 = $[5];
	return t2;
};
var useRuntimeAdapters = () => {
	return useContext(RuntimeAdaptersContext);
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/api/thread-list-item-runtime.js
var ThreadListItemRuntimeImpl = class {
	_core;
	_threadListBinding;
	get path() {
		return this._core.path;
	}
	constructor(_core, _threadListBinding) {
		this._core = _core;
		this._threadListBinding = _threadListBinding;
		this.__internal_bindMethods();
	}
	__internal_bindMethods() {
		this.switchTo = this.switchTo.bind(this);
		this.rename = this.rename.bind(this);
		this.updateCustom = this.updateCustom.bind(this);
		this.archive = this.archive.bind(this);
		this.unarchive = this.unarchive.bind(this);
		this.delete = this.delete.bind(this);
		this.initialize = this.initialize.bind(this);
		this.generateTitle = this.generateTitle.bind(this);
		this.subscribe = this.subscribe.bind(this);
		this.unstable_on = this.unstable_on.bind(this);
		this.getState = this.getState.bind(this);
		this.detach = this.detach.bind(this);
	}
	getState() {
		return this._core.getState();
	}
	switchTo(options) {
		const state = this._core.getState();
		return this._threadListBinding.switchToThread(state.id, options);
	}
	rename(newTitle) {
		const state = this._core.getState();
		return this._threadListBinding.rename(state.id, newTitle);
	}
	updateCustom(custom) {
		const state = this._core.getState();
		if (!this._threadListBinding.updateCustom) throw new Error("Thread list runtime does not support updating custom metadata");
		return this._threadListBinding.updateCustom(state.id, custom);
	}
	archive() {
		const state = this._core.getState();
		return this._threadListBinding.archive(state.id);
	}
	unarchive() {
		const state = this._core.getState();
		return this._threadListBinding.unarchive(state.id);
	}
	delete() {
		const state = this._core.getState();
		return this._threadListBinding.delete(state.id);
	}
	initialize() {
		const state = this._core.getState();
		return this._threadListBinding.initialize(state.id);
	}
	generateTitle() {
		const state = this._core.getState();
		return this._threadListBinding.generateTitle(state.id);
	}
	unstable_on(event, callback) {
		let prevIsMain = this._core.getState().isMain;
		let prevThreadId = this._core.getState().id;
		return this.subscribe(() => {
			const currentState = this._core.getState();
			const newIsMain = currentState.isMain;
			const newThreadId = currentState.id;
			if (prevIsMain === newIsMain && prevThreadId === newThreadId) return;
			prevIsMain = newIsMain;
			prevThreadId = newThreadId;
			if (event === "switchedTo" && !newIsMain) return;
			if (event === "switchedAway" && newIsMain) return;
			callback({});
		});
	}
	subscribe(callback) {
		return this._core.subscribe(callback);
	}
	detach() {
		const state = this._core.getState();
		this._threadListBinding.detach(state.id);
	}
	__internal_getRuntime() {
		return this;
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/api/thread-list-runtime.js
var RESOLVED_PROMISE$1 = Promise.resolve();
var getThreadListState = (threadList) => {
	return {
		mainThreadId: threadList.mainThreadId,
		newThreadId: threadList.newThreadId,
		threadIds: threadList.threadIds,
		archivedThreadIds: threadList.archivedThreadIds,
		isLoading: threadList.isLoading,
		isLoadingMore: threadList.isLoadingMore ?? false,
		hasMore: threadList.hasMore ?? false,
		threadItems: threadList.threadItems
	};
};
var getThreadListItemState = (threadList, threadId) => {
	if (threadId === void 0) return SKIP_UPDATE;
	const threadData = threadList.getItemById(threadId);
	if (!threadData) return SKIP_UPDATE;
	return {
		id: threadData.id,
		remoteId: threadData.remoteId,
		externalId: threadData.externalId,
		title: threadData.title,
		status: threadData.status,
		lastMessageAt: threadData.lastMessageAt,
		custom: threadData.custom,
		isMain: threadData.id === threadList.mainThreadId
	};
};
var ThreadListRuntimeImpl = class {
	_core;
	_runtimeFactory;
	_getState;
	constructor(_core, _runtimeFactory = ThreadRuntimeImpl) {
		this._core = _core;
		this._runtimeFactory = _runtimeFactory;
		const stateBinding = new LazyMemoizeSubject({
			path: {},
			getState: () => getThreadListState(_core),
			subscribe: (callback) => _core.subscribe(callback)
		});
		this._getState = stateBinding.getState.bind(stateBinding);
		this._mainThreadListItemRuntime = new ThreadListItemRuntimeImpl(new ShallowMemoizeSubject({
			path: {
				ref: `threadItems[main]`,
				threadSelector: { type: "main" }
			},
			getState: () => {
				return getThreadListItemState(this._core, this._core.mainThreadId);
			},
			subscribe: (callback) => this._core.subscribe(callback)
		}), this._core);
		this.main = new _runtimeFactory(new NestedSubscriptionSubject({
			path: {
				ref: "threads.main",
				threadSelector: { type: "main" }
			},
			getState: () => _core.getMainThreadRuntimeCore(),
			subscribe: (callback) => _core.subscribe(callback)
		}), this._mainThreadListItemRuntime);
		this.__internal_bindMethods();
	}
	__internal_bindMethods() {
		this.switchToThread = this.switchToThread.bind(this);
		this.switchToNewThread = this.switchToNewThread.bind(this);
		this.getLoadThreadsPromise = this.getLoadThreadsPromise.bind(this);
		this.reload = this.reload.bind(this);
		this.loadMore = this.loadMore.bind(this);
		this.getState = this.getState.bind(this);
		this.subscribe = this.subscribe.bind(this);
		this.getById = this.getById.bind(this);
		this.getItemById = this.getItemById.bind(this);
		this.getItemByIndex = this.getItemByIndex.bind(this);
		this.getArchivedItemByIndex = this.getArchivedItemByIndex.bind(this);
	}
	switchToThread(threadId, options) {
		return this._core.switchToThread(threadId, options);
	}
	switchToNewThread() {
		return this._core.switchToNewThread();
	}
	getLoadThreadsPromise() {
		return this._core.getLoadThreadsPromise();
	}
	reload() {
		return this._core.reload?.() ?? RESOLVED_PROMISE$1;
	}
	loadMore() {
		return this._core.loadMore?.() ?? RESOLVED_PROMISE$1;
	}
	getState() {
		return this._getState();
	}
	subscribe(callback) {
		return this._core.subscribe(callback);
	}
	_mainThreadListItemRuntime;
	main;
	get mainItem() {
		return this._mainThreadListItemRuntime;
	}
	getById(threadId) {
		return new this._runtimeFactory(new NestedSubscriptionSubject({
			path: {
				ref: `threads[threadId=${JSON.stringify(threadId)}]`,
				threadSelector: {
					type: "threadId",
					threadId
				}
			},
			getState: () => this._core.getThreadRuntimeCore(threadId),
			subscribe: (callback) => this._core.subscribe(callback)
		}), this.mainItem);
	}
	getItemByIndex(idx) {
		return new ThreadListItemRuntimeImpl(new ShallowMemoizeSubject({
			path: {
				ref: `threadItems[${idx}]`,
				threadSelector: {
					type: "index",
					index: idx
				}
			},
			getState: () => {
				return getThreadListItemState(this._core, this._core.threadIds[idx]);
			},
			subscribe: (callback) => this._core.subscribe(callback)
		}), this._core);
	}
	getArchivedItemByIndex(idx) {
		return new ThreadListItemRuntimeImpl(new ShallowMemoizeSubject({
			path: {
				ref: `archivedThreadItems[${idx}]`,
				threadSelector: {
					type: "archiveIndex",
					index: idx
				}
			},
			getState: () => {
				return getThreadListItemState(this._core, this._core.archivedThreadIds[idx]);
			},
			subscribe: (callback) => this._core.subscribe(callback)
		}), this._core);
	}
	getItemById(threadId) {
		return new ThreadListItemRuntimeImpl(new ShallowMemoizeSubject({
			path: {
				ref: `threadItems[threadId=${threadId}]`,
				threadSelector: {
					type: "threadId",
					threadId
				}
			},
			getState: () => {
				return getThreadListItemState(this._core, threadId);
			},
			subscribe: (callback) => this._core.subscribe(callback)
		}), this._core);
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/api/assistant-runtime.js
var AssistantRuntimeImpl = class {
	_core;
	threads;
	_thread;
	constructor(_core) {
		this._core = _core;
		this.threads = new ThreadListRuntimeImpl(_core.threads);
		this._thread = this.threads.main;
		this.__internal_bindMethods();
	}
	__internal_bindMethods() {
		this.registerModelContextProvider = this.registerModelContextProvider.bind(this);
	}
	get thread() {
		return this._thread;
	}
	registerModelContextProvider(provider) {
		return this._core.registerModelContextProvider(provider);
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/base/base-assistant-runtime-core.js
var BaseAssistantRuntimeCore = class {
	_contextProvider = new CompositeContextProvider();
	registerModelContextProvider(provider) {
		return this._contextProvider.registerModelContextProvider(provider);
	}
	getModelContextProvider() {
		return this._contextProvider;
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/external-store/external-store-thread-list-runtime-core.js
var EMPTY_ARRAY$1 = Object.freeze([]);
var DEFAULT_THREAD_ID = "DEFAULT_THREAD_ID";
var DEFAULT_THREADS = Object.freeze([DEFAULT_THREAD_ID]);
var DEFAULT_THREAD = Object.freeze({
	id: DEFAULT_THREAD_ID,
	remoteId: void 0,
	externalId: void 0,
	status: "regular"
});
var RESOLVED_PROMISE = Promise.resolve();
var DEFAULT_THREAD_DATA = Object.freeze({ [DEFAULT_THREAD_ID]: DEFAULT_THREAD });
var ExternalStoreThreadListRuntimeCore = class {
	threadFactory;
	_mainThreadId = DEFAULT_THREAD_ID;
	_threads = DEFAULT_THREADS;
	_archivedThreads = EMPTY_ARRAY$1;
	_threadData = DEFAULT_THREAD_DATA;
	adapter = {};
	get isLoading() {
		return this.adapter.isLoading ?? false;
	}
	get newThreadId() {}
	get threadIds() {
		return this._threads;
	}
	get archivedThreadIds() {
		return this._archivedThreads;
	}
	get threadItems() {
		return this._threadData;
	}
	getLoadThreadsPromise() {
		return RESOLVED_PROMISE;
	}
	_mainThread;
	get mainThreadId() {
		return this._mainThreadId;
	}
	constructor(adapter = {}, threadFactory) {
		this.threadFactory = threadFactory;
		this.__internal_setAdapter(adapter, true);
	}
	getMainThreadRuntimeCore() {
		return this._mainThread;
	}
	getThreadRuntimeCore() {
		throw new Error("Method not implemented.");
	}
	getItemById(threadId) {
		return this._threadData[threadId];
	}
	__internal_setAdapter(adapter, initialLoad = false) {
		const previousAdapter = this.adapter;
		this.adapter = adapter;
		const newThreadId = adapter.threadId ?? DEFAULT_THREAD_ID;
		const newThreads = adapter.threads ?? EMPTY_ARRAY$1;
		const newArchivedThreads = adapter.archivedThreads ?? EMPTY_ARRAY$1;
		const previousThreadId = previousAdapter.threadId ?? DEFAULT_THREAD_ID;
		const previousThreads = previousAdapter.threads ?? EMPTY_ARRAY$1;
		const previousArchivedThreads = previousAdapter.archivedThreads ?? EMPTY_ARRAY$1;
		if (!initialLoad && previousThreadId === newThreadId && previousThreads === newThreads && previousArchivedThreads === newArchivedThreads) return;
		if (previousThreads !== newThreads || previousArchivedThreads !== newArchivedThreads || previousThreadId !== newThreadId) this._threadData = {
			...DEFAULT_THREAD_DATA,
			...Object.fromEntries(adapter.threads?.map((t) => [t.id, {
				...t,
				remoteId: t.remoteId,
				externalId: t.externalId,
				status: "regular"
			}]) ?? []),
			...Object.fromEntries(adapter.archivedThreads?.map((t) => [t.id, {
				...t,
				remoteId: t.remoteId,
				externalId: t.externalId,
				status: "archived"
			}]) ?? [])
		};
		if (previousThreads !== newThreads) this._threads = this.adapter.threads?.map((t) => t.id) ?? EMPTY_ARRAY$1;
		if (previousArchivedThreads !== newArchivedThreads) this._archivedThreads = this.adapter.archivedThreads?.map((t) => t.id) ?? EMPTY_ARRAY$1;
		if (initialLoad || previousThreadId !== newThreadId) {
			this._mainThreadId = newThreadId;
			this._mainThread = this.threadFactory();
		}
		if (!this._threadData[this._mainThreadId]) this._threadData = {
			...this._threadData,
			[this._mainThreadId]: {
				id: this._mainThreadId,
				remoteId: void 0,
				externalId: void 0,
				status: "regular"
			}
		};
		this._notifySubscribers();
	}
	async switchToThread(threadId, _options) {
		if (this._mainThreadId === threadId) return;
		const onSwitchToThread = this.adapter.onSwitchToThread;
		if (!onSwitchToThread) throw new Error("External store adapter does not support switching to thread");
		await onSwitchToThread(threadId);
	}
	async switchToNewThread() {
		const onSwitchToNewThread = this.adapter.onSwitchToNewThread;
		if (!onSwitchToNewThread) throw new Error("External store adapter does not support switching to new thread");
		await onSwitchToNewThread();
	}
	async rename(threadId, newTitle) {
		const onRename = this.adapter.onRename;
		if (!onRename) throw new Error("External store adapter does not support renaming");
		await onRename(threadId, newTitle);
	}
	async updateCustom(threadId, custom) {
		const onUpdateCustom = this.adapter.onUpdateCustom;
		if (!onUpdateCustom) throw new Error("External store adapter does not support updating custom metadata");
		await onUpdateCustom(threadId, custom);
	}
	async detach() {}
	async archive(threadId) {
		const onArchive = this.adapter.onArchive;
		if (!onArchive) throw new Error("External store adapter does not support archiving");
		await onArchive(threadId);
	}
	async unarchive(threadId) {
		const onUnarchive = this.adapter.onUnarchive;
		if (!onUnarchive) throw new Error("External store adapter does not support unarchiving");
		await onUnarchive(threadId);
	}
	async delete(threadId) {
		const onDelete = this.adapter.onDelete;
		if (!onDelete) throw new Error("External store adapter does not support deleting");
		await onDelete(threadId);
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
	_subscriptions = /* @__PURE__ */ new Set();
	subscribe(callback) {
		this._subscriptions.add(callback);
		return () => this._subscriptions.delete(callback);
	}
	_notifySubscribers() {
		for (const callback of this._subscriptions) callback();
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/utils/thread-message-like.js
var convertDataPrefixedPart = (type, data) => {
	if (!type.startsWith("data-")) return void 0;
	return {
		type: "data",
		name: type.substring(5),
		data
	};
};
/**
* @deprecated This API is experimental and may change without notice.
*/
var fromThreadMessageLike = (like, fallbackId, fallbackStatus) => {
	const { role, id, createdAt, attachments, status, metadata } = like;
	const common = {
		id: id ?? fallbackId,
		createdAt: createdAt ?? /* @__PURE__ */ new Date()
	};
	const content = typeof like.content === "string" ? [{
		type: "text",
		text: like.content
	}] : like.content;
	const sanitizeImageContent = ({ image, ...rest }) => {
		if (typeof image !== "string") return null;
		if (image.match(/^data:image\/(png|jpeg|jpg|gif|webp|svg\+xml);base64,(.*)$/)) return {
			...rest,
			image
		};
		if (/^(https:\/\/|blob:)/.test(image)) return {
			...rest,
			image
		};
		console.warn(`Invalid image data format detected`);
		return null;
	};
	if (role !== "user" && attachments?.length) throw new Error("attachments are only supported for user messages");
	if (role !== "assistant" && status) throw new Error("status is only supported for assistant messages");
	if (role !== "assistant" && metadata?.steps) throw new Error("metadata.steps is only supported for assistant messages");
	switch (role) {
		case "assistant": return {
			...common,
			role,
			content: content.map((part) => {
				const type = part.type;
				switch (type) {
					case "text":
					case "reasoning":
						if (!part.text?.trim()) return null;
						return part;
					case "file":
					case "source": return part;
					case "image": return sanitizeImageContent(part);
					case "data": return part;
					case "generative-ui": return part;
					case "tool-call": {
						const { parentId, messages, ...basePart } = part;
						const commonProps = {
							...basePart,
							toolCallId: part.toolCallId ?? `tool-${generateId()}`,
							...parentId !== void 0 && { parentId },
							...messages !== void 0 && { messages }
						};
						if (part.args) return {
							...commonProps,
							args: part.args,
							argsText: part.argsText ?? JSON.stringify(part.args)
						};
						return {
							...commonProps,
							args: parsePartialJsonObject(part.argsText ?? "") ?? {},
							argsText: part.argsText ?? ""
						};
					}
					default: {
						const converted = convertDataPrefixedPart(type, part.data);
						if (converted) return converted;
						throw new Error(`Unsupported assistant message part type: ${type}`);
					}
				}
			}).filter((c) => !!c),
			status: status ?? fallbackStatus,
			metadata: {
				unstable_state: metadata?.unstable_state ?? null,
				unstable_annotations: metadata?.unstable_annotations ?? [],
				unstable_data: metadata?.unstable_data ?? [],
				custom: metadata?.custom ?? {},
				steps: metadata?.steps ?? [],
				...metadata?.timing && { timing: metadata.timing },
				...metadata?.submittedFeedback && { submittedFeedback: metadata.submittedFeedback },
				...metadata?.isOptimistic && { isOptimistic: true }
			}
		};
		case "user": return {
			...common,
			role,
			content: content.map((part) => {
				const type = part.type;
				switch (type) {
					case "text":
					case "image":
					case "audio":
					case "file":
					case "data": return part;
					default: {
						const converted = convertDataPrefixedPart(type, part.data);
						if (converted) return converted;
						throw new Error(`Unsupported user message part type: ${type}`);
					}
				}
			}),
			attachments: (attachments ?? []).map((att) => ({
				...att,
				content: att.content.map((part) => {
					return convertDataPrefixedPart(part.type, part.data) ?? part;
				})
			})),
			metadata: { custom: metadata?.custom ?? {} }
		};
		case "system":
			if (content.length !== 1 || content[0].type !== "text") throw new Error("System messages must have exactly one text message part.");
			return {
				...common,
				role,
				content,
				metadata: { custom: metadata?.custom ?? {} }
			};
		default: throw new Error(`Unknown message role: ${role}`);
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/utils/auto-status.js
var symbolAutoStatus = Symbol("autoStatus");
var AUTO_STATUS_RUNNING = Object.freeze(Object.assign({ type: "running" }, { [symbolAutoStatus]: true }));
var AUTO_STATUS_COMPLETE = Object.freeze(Object.assign({
	type: "complete",
	reason: "unknown"
}, { [symbolAutoStatus]: true }));
var AUTO_STATUS_PENDING = Object.freeze(Object.assign({
	type: "requires-action",
	reason: "tool-calls"
}, { [symbolAutoStatus]: true }));
var AUTO_STATUS_INTERRUPT = Object.freeze(Object.assign({
	type: "requires-action",
	reason: "interrupt"
}, { [symbolAutoStatus]: true }));
var isAutoStatus = (status) => status[symbolAutoStatus] === true;
var getAutoStatus = (isLast, isRunning, hasInterruptedToolCalls, hasPendingToolCalls, error) => {
	if (isLast && error) return Object.assign({
		type: "incomplete",
		reason: "error",
		error
	}, { [symbolAutoStatus]: true });
	return isLast && isRunning ? AUTO_STATUS_RUNNING : hasInterruptedToolCalls ? AUTO_STATUS_INTERRUPT : hasPendingToolCalls ? AUTO_STATUS_PENDING : AUTO_STATUS_COMPLETE;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/utils/message-repository.js
var ExportedMessageRepository = {
	fromArray: (messages) => {
		const conv = messages.map((m) => fromThreadMessageLike(m, generateId(), getAutoStatus(false, false, false, false, void 0)));
		return { messages: conv.map((m, idx) => ({
			parentId: idx > 0 ? conv[idx - 1].id : null,
			message: m
		})) };
	},
	fromBranchableArray: (items, options) => {
		const fallbackStatus = getAutoStatus(false, false, false, false, void 0);
		return {
			...options?.headId !== void 0 ? { headId: options.headId } : void 0,
			messages: items.map(({ message, parentId }) => {
				if (!message.id) throw new Error("ExportedMessageRepository.fromBranchableArray: Each message must have an 'id' field set.");
				return {
					parentId,
					message: fromThreadMessageLike(message, message.id, fallbackStatus)
				};
			})
		};
	}
};
var findHead = (message) => {
	if (message.next) return findHead(message.next);
	if ("current" in message) return message;
	return null;
};
var CachedValue = class {
	func;
	_value = null;
	constructor(func) {
		this.func = func;
	}
	get value() {
		if (this._value === null) this._value = this.func();
		return this._value;
	}
	dirty() {
		this._value = null;
	}
};
var MessageRepository = class {
	messages = /* @__PURE__ */ new Map();
	head = null;
	root = {
		children: [],
		next: null
	};
	updateLevels(message, newLevel) {
		message.level = newLevel;
		for (const childId of message.children) {
			const childMessage = this.messages.get(childId);
			if (childMessage) this.updateLevels(childMessage, newLevel + 1);
		}
	}
	performOp(newParent, child, operation) {
		const parentOrRoot = child.prev ?? this.root;
		const newParentOrRoot = newParent ?? this.root;
		if (operation === "relink" && parentOrRoot === newParentOrRoot) return;
		if (operation !== "link") {
			parentOrRoot.children = parentOrRoot.children.filter((m) => m !== child.current.id);
			if (parentOrRoot.next === child) {
				const fallbackId = parentOrRoot.children.at(-1);
				const fallback = fallbackId ? this.messages.get(fallbackId) : null;
				if (fallback === void 0) throw new Error("MessageRepository(performOp/cut): Fallback sibling message not found. This is likely an internal bug in assistant-ui.");
				parentOrRoot.next = fallback;
			}
		}
		if (operation !== "cut") {
			for (let current = newParent; current; current = current.prev) if (current.current.id === child.current.id) throw new Error("MessageRepository(performOp/link): A message with the same id already exists in the parent tree. This error occurs if the same message id is found multiple times. This is likely an internal bug in assistant-ui.");
			newParentOrRoot.children = [...newParentOrRoot.children, child.current.id];
			if (findHead(child) === this.head || newParentOrRoot.next === null) newParentOrRoot.next = child;
			child.prev = newParent;
			const newLevel = newParent ? newParent.level + 1 : 0;
			this.updateLevels(child, newLevel);
		}
	}
	_messages = new CachedValue(() => {
		const messages = new Array((this.head?.level ?? -1) + 1);
		for (let current = this.head; current; current = current.prev) messages[current.level] = current.current;
		return messages;
	});
	get headId() {
		return this.head?.current.id ?? null;
	}
	get canonicalHeadId() {
		let head = this.head;
		while (head?.current.metadata?.isOptimistic) head = head.prev;
		return head?.current.id ?? null;
	}
	getMessages(headId) {
		if (headId === void 0 || headId === this.head?.current.id) return this._messages.value;
		const headMessage = this.messages.get(headId);
		if (!headMessage) throw new Error("MessageRepository(getMessages): Head message not found. This is likely an internal bug in assistant-ui.");
		const messages = new Array(headMessage.level + 1);
		for (let current = headMessage; current; current = current.prev) messages[current.level] = current.current;
		return messages;
	}
	addOrUpdateMessage(parentId, message) {
		const existingItem = this.messages.get(message.id);
		const prev = parentId ? this.messages.get(parentId) : null;
		if (prev === void 0) throw new Error("MessageRepository(addOrUpdateMessage): Parent message not found. This is likely an internal bug in assistant-ui.");
		if (existingItem) {
			existingItem.current = message;
			this.performOp(prev, existingItem, "relink");
			this._messages.dirty();
			return;
		}
		const newItem = {
			prev,
			current: message,
			next: null,
			children: [],
			level: prev ? prev.level + 1 : 0
		};
		this.messages.set(message.id, newItem);
		this.performOp(prev, newItem, "link");
		if (this.head === prev) this.head = newItem;
		this._messages.dirty();
	}
	getMessage(messageId) {
		const message = this.messages.get(messageId);
		if (!message) throw new Error("MessageRepository(updateMessage): Message not found. This is likely an internal bug in assistant-ui.");
		return {
			parentId: message.prev?.current.id ?? null,
			message: message.current,
			index: message.level
		};
	}
	deleteMessage(messageId, replacementId) {
		const message = this.messages.get(messageId);
		if (!message) throw new Error("MessageRepository(deleteMessage): Message not found. This is likely an internal bug in assistant-ui.");
		const replacement = replacementId === void 0 ? message.prev : replacementId === null ? null : this.messages.get(replacementId);
		if (replacement === void 0) throw new Error("MessageRepository(deleteMessage): Replacement not found. This is likely an internal bug in assistant-ui.");
		for (const child of message.children) {
			const childMessage = this.messages.get(child);
			if (!childMessage) throw new Error("MessageRepository(deleteMessage): Child message not found. This is likely an internal bug in assistant-ui.");
			this.performOp(replacement, childMessage, "relink");
		}
		this.performOp(null, message, "cut");
		this.messages.delete(messageId);
		if (this.head === message) this.head = findHead(replacement ?? this.root);
		this._messages.dirty();
	}
	getBranches(messageId) {
		const message = this.messages.get(messageId);
		if (!message) throw new Error("MessageRepository(getBranches): Message not found. This is likely an internal bug in assistant-ui.");
		const { children } = message.prev ?? this.root;
		return children;
	}
	/**
	* Evicts optimistic messages (`metadata.isOptimistic`) the head just moved
	* away from. Since eviction runs on every head move, the only optimistic
	* messages in the repository live on the branch the head previously pointed
	* at — so we walk just that branch rather than the whole repository. Keeps a
	* client→server id swap from leaving a phantom sibling, and drops off-branch
	* placeholders.
	*/
	evictOffBranchOptimisticMessages(previousHead, currentHead) {
		if (!previousHead) return;
		const onHeadBranch = /* @__PURE__ */ new Set();
		for (let current = currentHead; current; current = current.prev) onHeadBranch.add(current.current.id);
		const stale = [];
		for (let current = previousHead; current; current = current.prev) {
			if (onHeadBranch.has(current.current.id)) break;
			if (current.current.metadata?.isOptimistic) stale.push(current.current.id);
		}
		for (const id of stale) if (this.messages.has(id)) this.deleteMessage(id);
	}
	switchToBranch(messageId) {
		const message = this.messages.get(messageId);
		if (!message) throw new Error("MessageRepository(switchToBranch): Branch not found. This is likely an internal bug in assistant-ui.");
		const previousHead = this.head;
		const prevOrRoot = message.prev ?? this.root;
		prevOrRoot.next = message;
		this.head = findHead(message);
		this.evictOffBranchOptimisticMessages(previousHead, this.head);
		this._messages.dirty();
	}
	resetHead(messageId) {
		if (messageId === null) {
			this.clear();
			return;
		}
		const message = this.messages.get(messageId);
		if (!message) throw new Error("MessageRepository(resetHead): Branch not found. This is likely an internal bug in assistant-ui.");
		const previousHead = this.head;
		if (message.children.length > 0) {
			const deleteDescendants = (msg) => {
				for (const childId of msg.children) {
					const childMessage = this.messages.get(childId);
					if (childMessage) {
						deleteDescendants(childMessage);
						this.messages.delete(childId);
					}
				}
			};
			deleteDescendants(message);
			message.children = [];
			message.next = null;
		}
		this.head = message;
		for (let current = message; current; current = current.prev) if (current.prev) current.prev.next = current;
		else this.root.next = current;
		this.evictOffBranchOptimisticMessages(previousHead, this.head);
		this._messages.dirty();
	}
	clear() {
		this.messages.clear();
		this.head = null;
		this.root = {
			children: [],
			next: null
		};
		this._messages.dirty();
	}
	export() {
		const exportItems = [];
		for (const [, message] of this.messages) {
			if (message.current.metadata?.isOptimistic) continue;
			exportItems.push({
				message: message.current,
				parentId: message.prev?.current.id ?? null
			});
		}
		return {
			headId: this.canonicalHeadId,
			messages: exportItems
		};
	}
	import({ headId, messages }) {
		for (const { message, parentId } of messages) this.addOrUpdateMessage(parentId, message);
		this.resetHead(headId ?? messages.at(-1)?.message.id ?? null);
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/store/scopes/queue-item.js
var EMPTY_QUEUE_ITEMS = Object.freeze([]);
//#endregion
//#region node_modules/@assistant-ui/core/dist/adapters/attachment.js
var SimpleImageAttachmentAdapter = class {
	accept = "image/*";
	async add(state) {
		return {
			id: state.file.name,
			type: "image",
			name: state.file.name,
			contentType: state.file.type,
			file: state.file,
			status: {
				type: "requires-action",
				reason: "composer-send"
			}
		};
	}
	async send(attachment) {
		return {
			...attachment,
			status: { type: "complete" },
			content: [{
				type: "image",
				image: await getFileDataURL(attachment.file)
			}]
		};
	}
	async remove() {}
};
var bytesToBase64 = (bytes) => globalThis.Buffer.from(bytes).toString("base64");
var getFileDataURL = async (file) => {
	if (typeof FileReader === "undefined") {
		const buffer = await file.arrayBuffer();
		return `data:${file.type};base64,${bytesToBase64(new Uint8Array(buffer))}`;
	}
	return new Promise((resolve, reject) => {
		const reader = new FileReader();
		reader.onload = () => resolve(reader.result);
		reader.onerror = (error) => reject(error);
		reader.readAsDataURL(file);
	});
};
var SimpleTextAttachmentAdapter = class {
	accept = "text/plain,text/html,text/markdown,text/csv,text/xml,text/json,text/css";
	async add(state) {
		return {
			id: state.file.name,
			type: "document",
			name: state.file.name,
			contentType: state.file.type,
			file: state.file,
			status: {
				type: "requires-action",
				reason: "composer-send"
			}
		};
	}
	async send(attachment) {
		return {
			...attachment,
			status: { type: "complete" },
			content: [{
				type: "text",
				text: `<attachment name=${attachment.name}>\n${await getFileText(attachment.file)}\n</attachment>`
			}]
		};
	}
	async remove() {}
};
var getFileText = async (file) => {
	if (typeof FileReader === "undefined") return file.text();
	return new Promise((resolve, reject) => {
		const reader = new FileReader();
		reader.onload = () => resolve(reader.result);
		reader.onerror = (error) => reject(error);
		reader.readAsText(file);
	});
};
function fileMatchesAccept(file, acceptString) {
	if (acceptString === "*") return true;
	const allowedTypes = acceptString.split(",").map((type) => type.trim().toLowerCase());
	const fileExtension = `.${file.name.split(".").pop().toLowerCase()}`;
	const fileMimeType = file.type.toLowerCase();
	for (const type of allowedTypes) {
		if (type.startsWith(".") && type === fileExtension) return true;
		if (type.includes("/") && type === fileMimeType) return true;
		if (type.endsWith("/*")) {
			const generalType = type.split("/")[0];
			if (fileMimeType.startsWith(`${generalType}/`)) return true;
		}
	}
	return false;
}
function attachmentsEqual(a, b) {
	if (a.length !== b.length) return false;
	return a.every((att, i) => att.id === b[i].id);
}
function partToCompleteAttachment(part) {
	const id = generateId();
	if (part.type === "image") return {
		id,
		type: "image",
		name: part.filename ?? "image",
		content: [part],
		status: { type: "complete" }
	};
	if (part.type === "file") return {
		id,
		type: "document",
		name: part.filename ?? "document",
		contentType: part.mimeType,
		content: [part],
		status: { type: "complete" }
	};
	if (part.type === "audio") return {
		id,
		type: "audio",
		name: `audio.${part.audio.format}`,
		contentType: `audio/${part.audio.format}`,
		content: [part],
		status: { type: "complete" }
	};
	return {
		id,
		type: "data",
		name: part.name,
		content: [part],
		status: { type: "complete" }
	};
}
function liftNonTextParts(content) {
	const result = [];
	for (const part of content) if (part.type !== "text") result.push(partToCompleteAttachment(part));
	return result;
}
var CompositeAttachmentAdapter = class {
	_adapters;
	accept;
	constructor(adapters) {
		this._adapters = adapters;
		const wildcardIdx = adapters.findIndex((a) => a.accept === "*");
		if (wildcardIdx !== -1) {
			if (wildcardIdx !== adapters.length - 1) throw new Error("A wildcard adapter (handling all files) can only be specified as the last adapter.");
			this.accept = "*";
		} else this.accept = adapters.map((a) => a.accept).join(",");
	}
	add(state) {
		for (const adapter of this._adapters) if (fileMatchesAccept(state.file, adapter.accept)) return adapter.add(state);
		throw new Error("No matching adapter found for file");
	}
	async send(attachment) {
		const adapters = this._adapters.slice();
		for (const adapter of adapters) if (fileMatchesAccept(attachment.file, adapter.accept)) return adapter.send(attachment);
		throw new Error("No matching adapter found for attachment");
	}
	async remove(attachment) {
		const adapters = this._adapters.slice();
		for (const adapter of adapters) if (fileMatchesAccept({
			name: attachment.name,
			type: attachment.contentType ?? ""
		}, adapter.accept)) return adapter.remove(attachment);
		throw new Error("No matching adapter found for attachment");
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/base/base-composer-runtime-core.js
var isAttachmentComplete = (a) => a.status.type === "complete";
var BaseComposerRuntimeCore = class extends BaseSubscribable {
	isEditing = true;
	enrichWithComposerMetadata(message, composerMetadata) {
		if (!composerMetadata) return message;
		return {
			...message,
			metadata: {
				...message.metadata,
				custom: {
					...message.metadata?.custom,
					...composerMetadata
				}
			}
		};
	}
	get attachmentAccept() {
		return this.getAttachmentAdapter()?.accept ?? "*";
	}
	_attachments = [];
	get attachments() {
		return this._attachments;
	}
	setAttachments(value) {
		this._attachments = value;
		this._notifySubscribers();
	}
	get isEmpty() {
		return !this.text.trim() && !this.attachments.length;
	}
	_text = "";
	get text() {
		return this._text;
	}
	_role = "user";
	get role() {
		return this._role;
	}
	_runConfig = {};
	get runConfig() {
		return this._runConfig;
	}
	_quote = void 0;
	get quote() {
		return this._quote;
	}
	setQuote(quote) {
		if (this._quote === quote) return;
		this._quote = quote;
		this._notifySubscribers();
	}
	setText(value) {
		if (this._text === value) return;
		this._text = value;
		if (this._dictation) {
			this._dictationBaseText = value;
			this._currentInterimText = "";
			const { status, inputDisabled } = this._dictation;
			this._dictation = inputDisabled ? {
				status,
				inputDisabled
			} : { status };
		}
		this._notifySubscribers();
	}
	setRole(role) {
		if (this._role === role) return;
		this._role = role;
		this._notifySubscribers();
	}
	setRunConfig(runConfig) {
		if (this._runConfig === runConfig) return;
		this._runConfig = runConfig;
		this._notifySubscribers();
	}
	_emptyTextAndAttachments() {
		this._attachments = [];
		this._text = "";
		this._notifySubscribers();
	}
	async _onClearAttachments() {
		const adapter = this.getAttachmentAdapter();
		if (adapter) {
			const pending = this._attachments.filter((a) => !isAttachmentComplete(a));
			await Promise.all(pending.map((a) => adapter.remove(a)));
		}
	}
	async reset() {
		if (this._attachments.length === 0 && this._text === "" && this._role === "user" && Object.keys(this._runConfig).length === 0 && this._quote === void 0) return;
		this._role = "user";
		this._runConfig = {};
		this._quote = void 0;
		const task = this._onClearAttachments();
		this._emptyTextAndAttachments();
		await task;
	}
	async clearAttachments() {
		const task = this._onClearAttachments();
		this.setAttachments([]);
		await task;
	}
	async send(options) {
		if (!this.canSend) return;
		if (this._dictationSession) {
			this._dictationSession.cancel();
			this._cleanupDictation();
		}
		const adapter = this.getAttachmentAdapter();
		const attachments = this.attachments.length > 0 ? Promise.all(this.attachments.map(async (a) => {
			if (isAttachmentComplete(a)) return a;
			if (!adapter) throw new Error("Attachments are not supported");
			return await adapter.send(a);
		})) : [];
		const text = this.text;
		const quote = this._quote;
		this._quote = void 0;
		this._emptyTextAndAttachments();
		const message = {
			createdAt: /* @__PURE__ */ new Date(),
			role: this.role,
			content: text ? [{
				type: "text",
				text
			}] : [],
			attachments: await attachments,
			runConfig: this.runConfig,
			metadata: { custom: { ...quote ? { quote } : {} } }
		};
		this.handleSend(message, options);
		this._notifyEventSubscribers("send", {});
	}
	cancel() {
		this.handleCancel();
	}
	get queue() {
		return EMPTY_QUEUE_ITEMS;
	}
	steerQueueItem(_queueItemId) {}
	removeQueueItem(_queueItemId) {}
	async addAttachment(fileOrAttachment) {
		if (!(fileOrAttachment instanceof File)) {
			const adapter = this.getAttachmentAdapter();
			if (adapter && !fileMatchesAccept({
				name: fileOrAttachment.name,
				type: fileOrAttachment.contentType ?? ""
			}, adapter.accept)) {
				const message = `File type ${fileOrAttachment.contentType || "unknown"} is not accepted. Accepted types: ${adapter.accept}`;
				const err = new Error(message);
				this._safeEmitAttachmentAddError("not-accepted", message, void 0, err);
				throw err;
			}
			const a = {
				id: fileOrAttachment.id ?? generateId(),
				type: fileOrAttachment.type ?? "document",
				name: fileOrAttachment.name,
				contentType: fileOrAttachment.contentType,
				content: fileOrAttachment.content,
				status: { type: "complete" }
			};
			this._attachments = [...this._attachments, a];
			this._notifySubscribers();
			this._notifyEventSubscribers("attachmentAdd", {});
			return;
		}
		const upsertAttachment = (a) => {
			const idx = this._attachments.findIndex((attachment) => attachment.id === a.id);
			if (idx !== -1) this._attachments = [
				...this._attachments.slice(0, idx),
				a,
				...this._attachments.slice(idx + 1)
			];
			else this._attachments = [...this._attachments, a];
			this._notifySubscribers();
		};
		const adapter = this.getAttachmentAdapter();
		if (!adapter) {
			const message = "Attachments are not supported";
			const err = /* @__PURE__ */ new Error(message);
			this._safeEmitAttachmentAddError("no-adapter", message, void 0, err);
			throw err;
		}
		if (!fileMatchesAccept({
			name: fileOrAttachment.name,
			type: fileOrAttachment.type
		}, adapter.accept)) {
			const message = `File type ${fileOrAttachment.type || "unknown"} is not accepted. Accepted types: ${adapter.accept}`;
			const err = new Error(message);
			this._safeEmitAttachmentAddError("not-accepted", message, void 0, err);
			throw err;
		}
		let lastAttachment;
		try {
			const promiseOrGenerator = adapter.add({ file: fileOrAttachment });
			if (Symbol.asyncIterator in promiseOrGenerator) for await (const r of promiseOrGenerator) {
				lastAttachment = r;
				upsertAttachment(r);
			}
			else {
				lastAttachment = await promiseOrGenerator;
				upsertAttachment(lastAttachment);
			}
		} catch (e) {
			if (lastAttachment) upsertAttachment({
				...lastAttachment,
				status: {
					type: "incomplete",
					reason: "error"
				}
			});
			this._safeEmitAttachmentAddError("adapter-error", e instanceof Error ? e.message : String(e), lastAttachment?.id, e instanceof Error ? e : void 0);
			throw e;
		}
		if (lastAttachment?.status.type === "incomplete" && lastAttachment.status.reason === "error") this._safeEmitAttachmentAddError("adapter-error", "Attachment upload did not complete successfully.", lastAttachment?.id);
		else this._notifyEventSubscribers("attachmentAdd", {});
	}
	_safeEmitAttachmentAddError(reason, message, attachmentId, error) {
		try {
			this._notifyEventSubscribers("attachmentAddError", {
				reason,
				message,
				...attachmentId !== void 0 && { attachmentId },
				...error !== void 0 && { error }
			});
		} catch (subscriberError) {
			console.error("[assistant-ui] attachmentAddError subscriber threw:", subscriberError);
		}
	}
	async removeAttachment(attachmentId) {
		const index = this._attachments.findIndex((a) => a.id === attachmentId);
		if (index === -1) throw new Error("Attachment not found");
		const attachment = this._attachments[index];
		if (!isAttachmentComplete(attachment)) {
			const adapter = this.getAttachmentAdapter();
			if (!adapter) throw new Error("Attachments are not supported");
			await adapter.remove(attachment);
		}
		this._attachments = this._attachments.filter((a) => a.id !== attachmentId);
		this._notifySubscribers();
	}
	_dictation;
	_dictationSession;
	_dictationUnsubscribes = [];
	_dictationBaseText = "";
	_currentInterimText = "";
	_dictationSessionIdCounter = 0;
	_activeDictationSessionId;
	_isCleaningDictation = false;
	get dictation() {
		return this._dictation;
	}
	_isActiveSession(sessionId, session) {
		return this._activeDictationSessionId === sessionId && this._dictationSession === session;
	}
	startDictation() {
		const adapter = this.getDictationAdapter();
		if (!adapter) throw new Error("Dictation adapter not configured");
		if (this._dictationSession) {
			for (const unsub of this._dictationUnsubscribes) unsub();
			this._dictationUnsubscribes = [];
			this._dictationSession.stop().catch(() => {});
			this._dictationSession = void 0;
		}
		const inputDisabled = adapter.disableInputDuringDictation ?? false;
		this._dictationBaseText = this._text;
		this._currentInterimText = "";
		const session = adapter.listen();
		this._dictationSession = session;
		const sessionId = ++this._dictationSessionIdCounter;
		this._activeDictationSessionId = sessionId;
		this._dictation = {
			status: session.status,
			inputDisabled
		};
		this._notifySubscribers();
		const unsubSpeech = session.onSpeech((result) => {
			if (!this._isActiveSession(sessionId, session)) return;
			const isFinal = result.isFinal !== false;
			const separator = this._dictationBaseText && !this._dictationBaseText.endsWith(" ") && result.transcript ? " " : "";
			if (isFinal) {
				this._dictationBaseText = this._dictationBaseText + separator + result.transcript;
				this._currentInterimText = "";
				this._text = this._dictationBaseText;
				if (this._dictation) {
					const { transcript: _, ...rest } = this._dictation;
					this._dictation = rest;
				}
				this._notifySubscribers();
			} else {
				this._currentInterimText = separator + result.transcript;
				this._text = this._dictationBaseText + this._currentInterimText;
				if (this._dictation) this._dictation = {
					...this._dictation,
					transcript: result.transcript
				};
				this._notifySubscribers();
			}
		});
		this._dictationUnsubscribes.push(unsubSpeech);
		const unsubStart = session.onSpeechStart(() => {
			if (!this._isActiveSession(sessionId, session)) return;
			this._dictation = {
				status: { type: "running" },
				inputDisabled,
				...this._dictation?.transcript && { transcript: this._dictation.transcript }
			};
			this._notifySubscribers();
		});
		this._dictationUnsubscribes.push(unsubStart);
		const unsubEnd = session.onSpeechEnd(() => {
			this._cleanupDictation({ sessionId });
		});
		this._dictationUnsubscribes.push(unsubEnd);
		const statusInterval = setInterval(() => {
			if (!this._isActiveSession(sessionId, session)) return;
			if (session.status.type === "ended") this._cleanupDictation({ sessionId });
		}, 100);
		this._dictationUnsubscribes.push(() => clearInterval(statusInterval));
	}
	stopDictation() {
		if (!this._dictationSession) return;
		const session = this._dictationSession;
		const sessionId = this._activeDictationSessionId;
		session.stop().finally(() => {
			this._cleanupDictation({ sessionId });
		});
	}
	_cleanupDictation(options) {
		if (options?.sessionId !== void 0 && options.sessionId !== this._activeDictationSessionId || this._isCleaningDictation) return;
		this._isCleaningDictation = true;
		try {
			for (const unsub of this._dictationUnsubscribes) unsub();
			this._dictationUnsubscribes = [];
			this._dictationSession = void 0;
			this._activeDictationSessionId = void 0;
			this._dictation = void 0;
			this._dictationBaseText = "";
			this._currentInterimText = "";
			this._notifySubscribers();
		} finally {
			this._isCleaningDictation = false;
		}
	}
	_eventSubscribers = /* @__PURE__ */ new Map();
	_notifyEventSubscribers(event, payload) {
		const subscribers = this._eventSubscribers.get(event);
		if (!subscribers) return;
		for (const callback of subscribers) callback(payload);
	}
	unstable_on(event, callback) {
		const wrapped = callback;
		let subscribers = this._eventSubscribers.get(event);
		if (!subscribers) {
			subscribers = /* @__PURE__ */ new Set();
			this._eventSubscribers.set(event, subscribers);
		}
		subscribers.add(wrapped);
		return () => {
			this._eventSubscribers.get(event)?.delete(wrapped);
		};
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/base/default-thread-composer-runtime-core.js
var DefaultThreadComposerRuntimeCore = class extends BaseComposerRuntimeCore {
	runtime;
	_canCancel = false;
	get canCancel() {
		return this._canCancel;
	}
	get canSend() {
		return !this.isEmpty && !this.runtime.isSendDisabled;
	}
	get queue() {
		return this.runtime.getQueueItems?.() ?? EMPTY_QUEUE_ITEMS;
	}
	steerQueueItem(queueItemId) {
		this.runtime.steerQueueItem?.(queueItemId);
	}
	removeQueueItem(queueItemId) {
		this.runtime.removeQueueItem?.(queueItemId);
	}
	getAttachmentAdapter() {
		return this.runtime.adapters?.attachments;
	}
	getDictationAdapter() {
		return this.runtime.adapters?.dictation;
	}
	constructor(runtime) {
		super();
		this.runtime = runtime;
		this.connect();
	}
	connect() {
		let lastIsSendDisabled = this.runtime.isSendDisabled;
		let lastQueue = this.queue;
		return this.runtime.subscribe(() => {
			let changed = false;
			if (this.canCancel !== this.runtime.capabilities.cancel) {
				this._canCancel = this.runtime.capabilities.cancel;
				changed = true;
			}
			if (lastIsSendDisabled !== this.runtime.isSendDisabled) {
				lastIsSendDisabled = this.runtime.isSendDisabled;
				changed = true;
			}
			if (lastQueue !== this.queue) {
				lastQueue = this.queue;
				changed = true;
			}
			if (changed) this._notifySubscribers();
		});
	}
	async handleSend(message, options) {
		const composerMetadata = gateInteractableComposerMetadata(this.runtime.getModelContext().unstable_composerMetadata, this.runtime.messages);
		const enriched = this.enrichWithComposerMetadata(message, composerMetadata);
		this.runtime.append({
			...enriched,
			parentId: this.runtime.messages.at(-1)?.id ?? null,
			sourceId: null,
			startRun: options?.startRun,
			steer: options?.steer
		});
	}
	async handleCancel() {
		this.runtime.cancelRun();
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/base/default-edit-composer-runtime-core.js
var DefaultEditComposerRuntimeCore = class extends BaseComposerRuntimeCore {
	runtime;
	endEditCallback;
	get canCancel() {
		return true;
	}
	get canSend() {
		return !this.isEmpty;
	}
	getAttachmentAdapter() {
		return this.runtime.adapters?.attachments;
	}
	getDictationAdapter() {
		return this.runtime.adapters?.dictation;
	}
	_previousText;
	_previousAttachments;
	_nonTextPassthrough;
	_parentId;
	_sourceId;
	constructor(runtime, endEditCallback, { parentId, message }) {
		super();
		this.runtime = runtime;
		this.endEditCallback = endEditCallback;
		this._parentId = parentId;
		this._sourceId = message.id;
		this._previousText = getThreadMessageText(message);
		this.setText(this._previousText);
		this.setRole(message.role);
		if (message.role === "user") {
			this._previousAttachments = [...message.attachments ?? [], ...liftNonTextParts(message.content)];
			this._nonTextPassthrough = [];
		} else {
			this._previousAttachments = message.attachments ?? [];
			this._nonTextPassthrough = message.content.filter((p) => p.type !== "text");
		}
		this.setAttachments(this._previousAttachments);
		this.setRunConfig({ ...runtime.composer.runConfig });
	}
	get parentId() {
		return this._parentId;
	}
	get sourceId() {
		return this._sourceId;
	}
	async handleSend(message, options) {
		const text = getThreadMessageText(message);
		const attachmentsChanged = !attachmentsEqual(message.attachments ?? [], this._previousAttachments);
		if (text !== this._previousText || attachmentsChanged || options?.startRun) {
			const content = this._nonTextPassthrough.length > 0 ? [...message.content, ...this._nonTextPassthrough] : message.content;
			const messages = this.runtime.messages;
			const parentIndex = this._parentId === null ? -1 : messages.findIndex((m) => m.id === this._parentId);
			const composerMetadata = gateInteractableComposerMetadata(this.runtime.getModelContext().unstable_composerMetadata, messages.slice(0, parentIndex + 1));
			const enriched = this.enrichWithComposerMetadata(message, composerMetadata);
			this.runtime.append({
				...enriched,
				content,
				parentId: this._parentId,
				sourceId: this._sourceId,
				startRun: options?.startRun
			});
		}
		this.handleCancel();
	}
	handleCancel() {
		this.endEditCallback();
		this._notifySubscribers();
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/base/base-thread-runtime-core.js
var BaseThreadRuntimeCore = class {
	_contextProvider;
	_subscriptions = /* @__PURE__ */ new Set();
	_isInitialized = false;
	repository = new MessageRepository();
	_voiceMessages = [];
	_voiceGeneration = 0;
	_cachedMergedMessages = null;
	_cachedVoiceGeneration = -1;
	_cachedMergedBase = null;
	_markVoiceMessagesDirty() {
		this._voiceGeneration++;
		this._cachedMergedMessages = null;
	}
	_getBaseMessages() {
		return this.repository.getMessages();
	}
	get messages() {
		if (this._voiceMessages.length === 0) return this._getBaseMessages();
		const base = this._getBaseMessages();
		if (this._cachedVoiceGeneration !== this._voiceGeneration || this._cachedMergedBase !== base) {
			this._cachedMergedMessages = [...base, ...this._voiceMessages];
			this._cachedVoiceGeneration = this._voiceGeneration;
			this._cachedMergedBase = base;
		}
		return this._cachedMergedMessages;
	}
	get state() {
		let mostRecentAssistantMessage;
		for (const message of this.messages) if (message.role === "assistant") mostRecentAssistantMessage = message;
		return mostRecentAssistantMessage?.metadata.unstable_state ?? null;
	}
	composer = new DefaultThreadComposerRuntimeCore(this);
	constructor(_contextProvider) {
		this._contextProvider = _contextProvider;
	}
	getModelContext() {
		return this._contextProvider.getModelContext();
	}
	_editComposers = /* @__PURE__ */ new Map();
	getEditComposer(messageId) {
		return this._editComposers.get(messageId);
	}
	beginEdit(messageId) {
		if (this._editComposers.has(messageId)) throw new Error("Edit already in progress");
		this._editComposers.set(messageId, new DefaultEditComposerRuntimeCore(this, () => this._editComposers.delete(messageId), this.repository.getMessage(messageId)));
		this._notifySubscribers();
	}
	getMessageById(messageId) {
		try {
			return this.repository.getMessage(messageId);
		} catch {
			const baseMessages = this.repository.getMessages();
			const voiceIdx = this._voiceMessages.findIndex((m) => m.id === messageId);
			if (voiceIdx !== -1) return {
				parentId: voiceIdx > 0 ? this._voiceMessages[voiceIdx - 1].id : baseMessages.at(-1)?.id ?? null,
				message: this._voiceMessages[voiceIdx],
				index: baseMessages.length + voiceIdx
			};
			return;
		}
	}
	getBranches(messageId) {
		if (this._voiceMessages.some((m) => m.id === messageId)) return [];
		return this.repository.getBranches(messageId);
	}
	switchToBranch(branchId) {
		this.repository.switchToBranch(branchId);
		this._notifySubscribers();
	}
	_notifySubscribers() {
		for (const callback of this._subscriptions) callback();
	}
	_notifyEventSubscribers(event, payload) {
		const subscribers = this._eventSubscribers.get(event);
		if (!subscribers) return;
		for (const callback of subscribers) callback(payload);
	}
	subscribe(callback) {
		this._subscriptions.add(callback);
		return () => this._subscriptions.delete(callback);
	}
	submitFeedback({ messageId, type }) {
		const adapter = this.adapters?.feedback;
		if (!adapter) throw new Error("Feedback adapter not configured");
		const { message, parentId } = this.repository.getMessage(messageId);
		adapter.submit({
			message,
			type
		});
		if (message.role === "assistant") {
			const updatedMessage = {
				...message,
				metadata: {
					...message.metadata,
					submittedFeedback: { type }
				}
			};
			this.repository.addOrUpdateMessage(parentId, updatedMessage);
		}
		this._notifySubscribers();
	}
	_stopSpeaking;
	speech;
	speak(messageId) {
		const adapter = this.adapters?.speech;
		if (!adapter) throw new Error("Speech adapter not configured");
		const { message } = this.repository.getMessage(messageId);
		this._stopSpeaking?.();
		const utterance = adapter.speak(getThreadMessageText(message));
		const unsub = utterance.subscribe(() => {
			if (utterance.status.type === "ended") {
				this._stopSpeaking = void 0;
				this.speech = void 0;
			} else this.speech = {
				messageId,
				status: utterance.status
			};
			this._notifySubscribers();
		});
		this.speech = {
			messageId,
			status: utterance.status
		};
		this._notifySubscribers();
		this._stopSpeaking = () => {
			utterance.cancel();
			unsub();
			this.speech = void 0;
			this._stopSpeaking = void 0;
		};
	}
	stopSpeaking() {
		if (!this._stopSpeaking) throw new Error("No message is being spoken");
		this._stopSpeaking();
		this._notifySubscribers();
	}
	_voiceSession;
	_voiceUnsubs = [];
	voice;
	_voiceVolume = 0;
	_voiceVolumeSubscribers = /* @__PURE__ */ new Set();
	getVoiceVolume = () => this._voiceVolume;
	subscribeVoiceVolume = (callback) => {
		this._voiceVolumeSubscribers.add(callback);
		return () => this._voiceVolumeSubscribers.delete(callback);
	};
	connectVoice() {
		const adapter = this.adapters?.voice;
		if (!adapter) throw new Error("Voice adapter not configured");
		this.disconnectVoice();
		const session = adapter.connect({});
		this._voiceSession = session;
		const unsubs = [];
		let currentMode = "listening";
		this.voice = {
			status: session.status,
			isMuted: session.isMuted,
			mode: currentMode
		};
		this._voiceVolume = 0;
		this._notifySubscribers();
		unsubs.push(session.onStatusChange((status) => {
			if (status.type === "ended") {
				this._finishVoiceAssistantMessage();
				this._voiceSession = void 0;
				this.voice = void 0;
			} else this.voice = {
				status,
				isMuted: session.isMuted,
				mode: currentMode
			};
			this._notifySubscribers();
		}));
		unsubs.push(session.onModeChange((mode) => {
			currentMode = mode;
			if (this.voice) {
				this.voice = {
					...this.voice,
					mode
				};
				this._notifySubscribers();
			}
		}));
		unsubs.push(session.onVolumeChange((volume) => {
			this._voiceVolume = volume;
			for (const cb of this._voiceVolumeSubscribers) cb();
		}));
		unsubs.push(session.onTranscript((transcript) => {
			this._handleVoiceTranscript(transcript);
		}));
		this._voiceUnsubs = unsubs;
	}
	_currentAssistantMsg = null;
	_handleVoiceTranscript(transcript) {
		this.ensureInitialized();
		if (transcript.role === "user") {
			this._finishVoiceAssistantMessage();
			this._currentAssistantMsg = null;
			if (transcript.isFinal) {
				this._voiceMessages.push({
					id: generateId(),
					role: "user",
					content: [{
						type: "text",
						text: transcript.text
					}],
					metadata: { custom: {} },
					createdAt: /* @__PURE__ */ new Date(),
					status: {
						type: "complete",
						reason: "unknown"
					},
					attachments: []
				});
				this._markVoiceMessagesDirty();
				this._notifySubscribers();
			}
		} else {
			if (!this._currentAssistantMsg) {
				this._currentAssistantMsg = {
					id: generateId(),
					role: "assistant",
					content: [{
						type: "text",
						text: transcript.text
					}],
					metadata: {
						unstable_state: this.state,
						unstable_annotations: [],
						unstable_data: [],
						steps: [],
						custom: {}
					},
					status: { type: "running" },
					createdAt: /* @__PURE__ */ new Date()
				};
				this._voiceMessages.push(this._currentAssistantMsg);
			} else {
				const idx = this._voiceMessages.indexOf(this._currentAssistantMsg);
				if (idx === -1) return;
				const updated = {
					...this._currentAssistantMsg,
					content: [{
						type: "text",
						text: transcript.text
					}],
					...transcript.isFinal ? { status: {
						type: "complete",
						reason: "stop"
					} } : {}
				};
				this._voiceMessages[idx] = updated;
				this._currentAssistantMsg = updated;
			}
			if (transcript.isFinal) this._currentAssistantMsg = null;
			this._markVoiceMessagesDirty();
			this._notifySubscribers();
		}
	}
	_finishVoiceAssistantMessage() {
		const last = this._voiceMessages.at(-1);
		if (last?.role === "assistant" && last.status.type === "running") {
			const idx = this._voiceMessages.length - 1;
			this._voiceMessages[idx] = {
				...last,
				status: {
					type: "complete",
					reason: "stop"
				}
			};
			this._markVoiceMessagesDirty();
			this._notifySubscribers();
		}
	}
	disconnectVoice() {
		this._finishVoiceAssistantMessage();
		this._currentAssistantMsg = null;
		for (const unsub of this._voiceUnsubs) unsub();
		this._voiceUnsubs = [];
		this._voiceSession?.disconnect();
		this._voiceSession = void 0;
		this.voice = void 0;
		this._voiceVolume = 0;
		for (const cb of this._voiceVolumeSubscribers) cb();
		this._voiceMessages = [];
		this._markVoiceMessagesDirty();
		this._notifySubscribers();
	}
	muteVoice() {
		if (!this._voiceSession) throw new Error("No active voice session");
		this._voiceSession.mute();
		this.voice = {
			...this.voice,
			isMuted: true
		};
		this._notifySubscribers();
	}
	unmuteVoice() {
		if (!this._voiceSession) throw new Error("No active voice session");
		this._voiceSession.unmute();
		this.voice = {
			...this.voice,
			isMuted: false
		};
		this._notifySubscribers();
	}
	ensureInitialized() {
		if (!this._isInitialized) {
			this._isInitialized = true;
			this._notifyEventSubscribers("initialize", {});
		}
	}
	export() {
		return this.repository.export();
	}
	import(data) {
		this.ensureInitialized();
		this.repository.clear();
		this.repository.import(data);
		this._notifySubscribers();
	}
	reset(initialMessages) {
		this.import(ExportedMessageRepository.fromArray(initialMessages ?? []));
	}
	_eventSubscribers = /* @__PURE__ */ new Map();
	unstable_on(event, callback) {
		const wrapped = callback;
		if (event === "modelContextUpdate") return this._contextProvider.subscribe?.(() => wrapped({})) ?? (() => {});
		let subscribers = this._eventSubscribers.get(event);
		if (!subscribers) {
			subscribers = /* @__PURE__ */ new Set();
			this._eventSubscribers.set(event, subscribers);
		}
		subscribers.add(wrapped);
		if (event === "initialize" && this._isInitialized) queueMicrotask(() => {
			if (subscribers.has(wrapped)) wrapped({});
		});
		return () => {
			this._eventSubscribers.get(event)?.delete(wrapped);
		};
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/external-store/thread-message-converter.js
var ThreadMessageConverter = class {
	cache = /* @__PURE__ */ new WeakMap();
	convertMessages(messages, converter) {
		return messages.map((m, idx) => {
			const newMessage = converter(this.cache.get(m), m, idx);
			this.cache.set(m, newMessage);
			return newMessage;
		});
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/tool-invocations/ToolInvocationTracker.js
var isArgsTextComplete = (argsText) => {
	try {
		JSON.parse(argsText);
		return true;
	} catch {
		return false;
	}
};
var parseArgsText = (argsText) => {
	try {
		return JSON.parse(argsText);
	} catch {
		return;
	}
};
var isEquivalentCompleteArgsText = (previous, next) => {
	const previousValue = parseArgsText(previous);
	const nextValue = parseArgsText(next);
	if (previousValue === void 0 || nextValue === void 0) return false;
	return isJSONValueEqual(previousValue, nextValue);
};
/**
* Plain-class port of the former `useToolInvocations` React hook. Owns the
* assistant-stream pipeline that drives client-side `streamCall` / `execute`
* for tool-call parts surfaced by a thread runtime, plus the per-tool-call
* status map that consumers render against.
*
* **Contract**: `streamCall` (and `execute`) fires exactly once per logical
* `toolCallId`. Args mutations after first completion, result replacement,
* and result clearing are *not* surfaced through additional `streamCall`
* invocations — by design — so hosts cannot observe spurious re-fires of
* side effects. The follow-up `reader.events()` API will expose those
* post-completion transitions to consumers that opt in.
*
* State-transition safety: every public method that observes runtime state
* (`setState`, `reset`, `abort`, `resume`) wraps its work in try/catch and
* logs to `console.error` rather than throwing. The tracker is built into
* the hot message-processing path, so a malformed snapshot must never crash
* the host runtime. See ./EDGE_CASES.md for the known non-trivial state
* transitions and what each does today.
*/
var ToolInvocationTracker = class {
	_getTools;
	_callbacks;
	_entries = /* @__PURE__ */ new Map();
	/**
	* Tool call ids whose `execute` should be short-circuited in the wrapper.
	* Populated when an entry is created with a result already attached
	* (history reload, mid-run resume, etc.) — `execute` is suppressed so
	* client-side side effects don't double-run. Membership outlives the
	* entry: `reset()` deliberately does *not* clear this so post-abort
	* cancellation `result` chunks for pre-resolved entries can still be
	* recognized and dropped. Growth is bounded by the number of pre-resolved
	* tool calls observed in the session.
	*/
	_skipExecuteStreamIds = /* @__PURE__ */ new Set();
	_humanInput = /* @__PURE__ */ new Map();
	/** In-flight `execute` invocations keyed by tool call id. */
	_executing = /* @__PURE__ */ new Set();
	_settledResolvers = [];
	_statuses = /* @__PURE__ */ new Map();
	_ac = new AbortController();
	_pendingRestore = true;
	/** Cached last snapshot, used to skip processing on identical re-renders. */
	_lastSnapshot = null;
	_isRunning = false;
	_controller;
	/**
	* Set when the assistant-stream pipeline has died (errored out via
	* `.pipeTo(...).catch(...)`). The next `setState` re-initializes the
	* pipeline and demotes all active entries to restored so they survive
	* across the restart without re-firing `streamCall` (preserves the
	* "exactly once" contract). Capped at a single auto-restart per session
	* — repeated failures keep the tracker dead with a more visible error.
	*/
	_pipelineDead = false;
	_pipelineRestartUsed = false;
	constructor(getTools, callbacks) {
		this._getTools = getTools;
		this._callbacks = callbacks;
		this._initPipeline();
	}
	/**
	* Build the assistant-stream pipeline. Called once from the constructor
	* and at most once again if `_pipelineDead` is set (see F.4 in
	* EDGE_CASES.md).
	*/
	_initPipeline() {
		const [stream, controller] = createAssistantStreamController();
		this._controller = controller;
		const transform = toolResultStream(() => this._getWrappedTools(), () => this._ac.signal, (toolCallId, payload) => this._onHumanInput(toolCallId, payload), {
			onExecutionStart: (id) => this._onExecutionStart(id),
			onExecutionEnd: (id) => this._onExecutionEnd(id)
		});
		stream.pipeThrough(transform).pipeThrough(new AssistantMetaTransformStream()).pipeTo(new WritableStream({ write: (chunk) => {
			try {
				if (chunk.type !== "result") return;
				this._handleResultChunk(chunk);
			} catch (err) {
				console.error("[ToolInvocationTracker] result chunk handling failed", err);
			}
		} })).catch((err) => {
			console.error("[ToolInvocationTracker] stream pipeline failed; will attempt single restart on next setState", err);
			this._pipelineDead = true;
		});
	}
	/**
	* Feed the next observed snapshot into the tracker. Called from the host
	* runtime whenever its message list / running state changes.
	*/
	setState(snapshot) {
		try {
			if (this._pipelineDead) {
				if (this._pipelineRestartUsed) return;
				this._pipelineRestartUsed = true;
				this._pipelineDead = false;
				this._demoteEntriesToRestored();
				this._executing.clear();
				this._ac = new AbortController();
				this._initPipeline();
			}
			if (this._lastSnapshot && this._lastSnapshot.messages === snapshot.messages && this._lastSnapshot.isRunning === snapshot.isRunning && this._lastSnapshot.isLoading === snapshot.isLoading) return;
			if (snapshot.isLoading === true) this._pendingRestore = true;
			const previousIsRunning = this._isRunning;
			this._isRunning = snapshot.isRunning;
			try {
				this._processMessages(snapshot.messages);
			} catch (err) {
				this._isRunning = previousIsRunning;
				throw err;
			}
			this._lastSnapshot = snapshot;
			this._pendingRestore = false;
		} catch (err) {
			console.error("[ToolInvocationTracker] setState failed; snapshot dropped", err);
		}
	}
	/**
	* Reset the tracker so the next observed snapshot is treated as historical.
	* Clears entries and aborts any in-flight executions. Used by callers like
	* `importExternalState` to mark a freshly loaded state as restored.
	*/
	reset() {
		try {
			this._pendingRestore = true;
			this._entries.clear();
			this._lastSnapshot = null;
			this.abort().finally(() => {
				this._executing.clear();
			});
		} catch (err) {
			console.error("[ToolInvocationTracker] reset failed", err);
		}
	}
	/**
	* Abort any in-flight `execute()` invocations. Resolves once all of them
	* have settled (or immediately if none are running).
	*/
	abort() {
		try {
			this._humanInput.forEach(({ reject }) => {
				try {
					reject(/* @__PURE__ */ new Error("Tool execution aborted"));
				} catch {}
			});
			this._humanInput.clear();
			this._ac.abort();
			this._ac = new AbortController();
			if (this._executing.size === 0) return Promise.resolve();
			return new Promise((resolve) => {
				this._settledResolvers.push(resolve);
			});
		} catch (err) {
			console.error("[ToolInvocationTracker] abort failed", err);
			return Promise.resolve();
		}
	}
	/**
	* Resolve a pending human-input request for the given tool call. Returns
	* `true` if a pending request was resumed, `false` if the tracker has no
	* outstanding request for that id (the caller should fall back to its own
	* dispatch path).
	*/
	resume(toolCallId, payload) {
		try {
			const handlers = this._humanInput.get(toolCallId);
			if (!handlers) return false;
			this._humanInput.delete(toolCallId);
			this._setStatus(toolCallId, { type: "executing" });
			handlers.resolve(payload);
			return true;
		} catch (err) {
			console.error("[ToolInvocationTracker] resume failed", err);
			return false;
		}
	}
	/**
	* Returns the current tool execution status map. The returned `Map` is
	* the tracker's internal store — do not mutate it. Treat the reference
	* as a snapshot that may be replaced wholesale on the next status
	* transition.
	*/
	getStatuses() {
		return this._statuses;
	}
	_getWrappedTools() {
		const tools = this._getTools();
		if (!tools) return void 0;
		return Object.fromEntries(Object.entries(tools).map(([name, tool]) => {
			const execute = tool.execute;
			if (execute === void 0) return [name, tool];
			return [name, {
				...tool,
				execute: (...[args, context]) => {
					if (this._skipExecuteStreamIds.has(context.toolCallId)) return new Promise(() => {});
					return execute(args, context);
				}
			}];
		}));
	}
	_onHumanInput(toolCallId, payload) {
		return new Promise((resolve, reject) => {
			const previous = this._humanInput.get(toolCallId);
			if (previous) try {
				previous.reject(/* @__PURE__ */ new Error("Human input request was superseded by a new request"));
			} catch {}
			this._humanInput.set(toolCallId, {
				resolve,
				reject
			});
			this._setStatus(toolCallId, {
				type: "interrupt",
				payload: {
					type: "human",
					payload
				}
			});
		});
	}
	_onExecutionStart(toolCallId) {
		if (this._skipExecuteStreamIds.has(toolCallId)) return;
		this._executing.add(toolCallId);
		this._setStatus(toolCallId, { type: "executing" });
	}
	_onExecutionEnd(toolCallId) {
		if (!this._executing.delete(toolCallId)) return;
		this._deleteStatus(toolCallId);
		if (this._executing.size === 0) this._settledResolvers.splice(0).forEach((resolve) => {
			try {
				resolve();
			} catch {}
		});
	}
	_handleResultChunk(chunk) {
		const toolCallId = chunk.meta.toolCallId;
		const entry = this._entries.get(toolCallId);
		if (!entry && this._skipExecuteStreamIds.has(toolCallId)) return;
		if (entry?.hasResult) return;
		this._invokeOnResult({
			type: "add-tool-result",
			toolCallId,
			toolName: chunk.meta.toolName,
			result: chunk.result,
			isError: chunk.isError,
			...chunk.artifact !== void 0 && { artifact: chunk.artifact },
			...chunk.modelContent !== void 0 && { modelContent: chunk.modelContent }
		});
	}
	_invokeOnResult(command) {
		try {
			this._callbacks.onResult(command);
		} catch (err) {
			console.error("[ToolInvocationTracker] onResult callback threw; result dropped", err);
		}
	}
	_invokeOnStatusesChange() {
		try {
			this._callbacks.onStatusesChange(this._statuses);
		} catch (err) {
			console.error("[ToolInvocationTracker] onStatusesChange callback threw; status change not propagated", err);
		}
	}
	_setStatus(toolCallId, status) {
		const next = new Map(this._statuses);
		next.set(toolCallId, status);
		this._statuses = next;
		this._invokeOnStatusesChange();
	}
	_deleteStatus(toolCallId) {
		if (!this._statuses.has(toolCallId)) return;
		const next = new Map(this._statuses);
		next.delete(toolCallId);
		this._statuses = next;
		this._invokeOnStatusesChange();
	}
	_hasExecutableTool(toolName) {
		const tool = this._getTools()?.[toolName];
		return tool?.execute !== void 0 || tool?.streamCall !== void 0;
	}
	_shouldCloseArgsStream({ toolName, argsText, hasResult }) {
		if (hasResult) return true;
		if (!this._hasExecutableTool(toolName)) return !this._isRunning && isArgsTextComplete(argsText);
		return isArgsTextComplete(argsText);
	}
	_startActiveEntry(toolCallId, toolName, skipExecute) {
		const toolCallController = this._controller.addToolCallPart({
			toolName,
			toolCallId
		});
		if (skipExecute) this._skipExecuteStreamIds.add(toolCallId);
		const entry = {
			toolName,
			controller: toolCallController,
			argsText: "",
			hasResult: false,
			argsComplete: false
		};
		this._entries.set(toolCallId, entry);
		return entry;
	}
	/**
	* Demote every active entry back to the restored phase. Used by the
	* pipeline-restart path so that, after a fresh pipeline is built, the
	* next observed snapshot does not re-fire `streamCall` for tool calls
	* that already fired pre-death. Args / hasResult tracking is preserved
	* so signature comparisons still work.
	*/
	_demoteEntriesToRestored() {
		for (const [toolCallId, entry] of this._entries) {
			if (!entry.controller) continue;
			this._entries.set(toolCallId, {
				toolName: entry.toolName,
				argsText: entry.argsText,
				hasResult: entry.hasResult
			});
		}
	}
	_processArgsText(entry, content) {
		if (!entry.controller) return;
		const hasResult = content.result !== void 0;
		if (content.argsText !== entry.argsText) {
			let shouldWriteArgsText = true;
			if (entry.argsComplete) if (isEquivalentCompleteArgsText(entry.argsText, content.argsText)) {
				entry.argsText = content.argsText;
				shouldWriteArgsText = false;
			} else {
				console.warn("[ToolInvocationTracker] argsText changed after first completion; not re-firing streamCall (see EDGE_CASES.md A.4)", {
					previous: entry.argsText,
					next: content.argsText,
					toolCallId: content.toolCallId
				});
				shouldWriteArgsText = false;
			}
			else if (!content.argsText.startsWith(entry.argsText)) if (isArgsTextComplete(entry.argsText) && isArgsTextComplete(content.argsText) && isEquivalentCompleteArgsText(entry.argsText, content.argsText)) {
				const shouldClose = this._shouldCloseArgsStream({
					toolName: content.toolName,
					argsText: content.argsText,
					hasResult
				});
				if (shouldClose) entry.controller.argsText.close();
				entry.argsText = content.argsText;
				entry.argsComplete = shouldClose;
				shouldWriteArgsText = false;
			} else {
				console.warn("[ToolInvocationTracker] argsText regressed mid-stream; not restarting (see EDGE_CASES.md A.2)", {
					previous: entry.argsText,
					next: content.argsText,
					toolCallId: content.toolCallId
				});
				shouldWriteArgsText = false;
			}
			if (shouldWriteArgsText && entry.controller) {
				const delta = content.argsText.slice(entry.argsText.length);
				entry.controller.argsText.append(delta);
				const shouldClose = this._shouldCloseArgsStream({
					toolName: content.toolName,
					argsText: content.argsText,
					hasResult
				});
				if (shouldClose) entry.controller.argsText.close();
				entry.argsText = content.argsText;
				entry.argsComplete = shouldClose;
			}
		}
		if (!entry.argsComplete && entry.controller) {
			if (this._shouldCloseArgsStream({
				toolName: content.toolName,
				argsText: content.argsText,
				hasResult
			})) {
				entry.controller.argsText.close();
				entry.argsText = content.argsText;
				entry.argsComplete = true;
			}
		}
	}
	_processMessages(messages) {
		const isRestore = this._pendingRestore;
		for (const message of messages) {
			if (!message || !Array.isArray(message.content)) continue;
			for (const content of message.content) {
				if (!content || content.type !== "tool-call") continue;
				const existing = this._entries.get(content.toolCallId);
				if (isRestore) {
					if (!existing?.controller) this._entries.set(content.toolCallId, {
						toolName: content.toolName,
						argsText: content.argsText,
						hasResult: content.result !== void 0
					});
					if (content.messages) this._processMessages(content.messages);
					continue;
				}
				let entry = existing;
				if (entry && !entry.controller) {
					if (!(content.argsText !== entry.argsText || content.result !== void 0 !== entry.hasResult)) {
						if (content.messages) this._processMessages(content.messages);
						continue;
					}
					this._entries.delete(content.toolCallId);
					entry = void 0;
				}
				if (!entry) entry = this._startActiveEntry(content.toolCallId, content.toolName, content.result !== void 0);
				this._processArgsText(entry, content);
				if (content.result !== void 0 && !entry.hasResult) {
					const { controller: activeController } = entry;
					if (!activeController) continue;
					entry.hasResult = true;
					entry.argsComplete = true;
					activeController.setResponse(new ToolResponse({
						result: content.result,
						artifact: content.artifact,
						isError: content.isError,
						...content.modelContent !== void 0 ? { modelContent: content.modelContent } : {}
					}));
					activeController.close();
				}
				if (content.messages) this._processMessages(content.messages);
			}
		}
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/external-store/external-store-thread-runtime-core.js
var EMPTY_ARRAY = Object.freeze([]);
var shallowEqual = (a, b) => {
	const aKeys = Object.keys(a);
	if (aKeys.length !== Object.keys(b).length) return false;
	for (const key of aKeys) if (a[key] !== b[key]) return false;
	return true;
};
var hasUpcomingMessage = (isRunning, messages) => {
	return isRunning && messages[messages.length - 1]?.role !== "assistant";
};
var ExternalStoreThreadRuntimeCore = class extends BaseThreadRuntimeCore {
	_capabilities = {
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
	get capabilities() {
		return this._capabilities;
	}
	_messages;
	isDisabled;
	isSendDisabled;
	get isLoading() {
		return this._store.isLoading ?? false;
	}
	get isRunning() {
		return this._store.isRunning;
	}
	_getBaseMessages() {
		return this._messages;
	}
	get state() {
		return this._store.state ?? super.state;
	}
	get adapters() {
		return this._store.adapters;
	}
	suggestions = [];
	extras = void 0;
	_converter = new ThreadMessageConverter();
	_store;
	/**
	* Client-side tool-invocations pipeline. Constructed lazily on first
	* snapshot — only when `adapter.unstable_enableToolInvocations === true`.
	*/
	_toolInvocations = null;
	beginEdit(messageId) {
		if (!this._store.onEdit) throw new Error("Runtime does not support editing.");
		super.beginEdit(messageId);
	}
	constructor(contextProvider, store) {
		super(contextProvider);
		this.__internal_setAdapter(store);
	}
	__internal_setAdapter(store) {
		if (this._store === store) return;
		const isRunning = store.isRunning ?? false;
		this.isDisabled = store.isDisabled ?? false;
		this.isSendDisabled = store.isSendDisabled ?? false;
		const oldStore = this._store;
		this._store = store;
		if (this.extras !== store.extras) this.extras = store.extras;
		const newSuggestions = store.suggestions ?? EMPTY_ARRAY;
		if (!shallowEqual(this.suggestions, newSuggestions)) this.suggestions = newSuggestions;
		const newCapabilities = {
			switchToBranch: this._store.setMessages !== void 0,
			switchBranchDuringRun: false,
			edit: this._store.onEdit !== void 0,
			delete: this._store.onDelete !== void 0 || this._store.setMessages !== void 0,
			reload: this._store.onReload !== void 0,
			cancel: this._store.onCancel !== void 0,
			speech: this._store.adapters?.speech !== void 0,
			dictation: this._store.adapters?.dictation !== void 0,
			voice: this._store.adapters?.voice !== void 0,
			unstable_copy: this._store.unstable_capabilities?.copy !== false,
			attachments: !!this._store.adapters?.attachments,
			feedback: !!this._store.adapters?.feedback,
			queue: this._store.queue !== void 0
		};
		if (!shallowEqual(this._capabilities, newCapabilities)) this._capabilities = newCapabilities;
		let messages;
		if (store.messageRepository) {
			if (oldStore && oldStore.isRunning === store.isRunning && oldStore.messageRepository === store.messageRepository) {
				this._notifySubscribers();
				return;
			}
			const incoming = store.messageRepository.messages;
			const headId = store.messageRepository.headId ?? incoming.at(-1)?.message.id ?? null;
			if (oldStore && oldStore.messageRepository === store.messageRepository) {
				this.repository.resetHead(headId);
				messages = this.repository.getMessages();
			} else {
				const incomingIds = new Set(incoming.map(({ message }) => message.id));
				for (const { message, parentId } of incoming) this.repository.addOrUpdateMessage(parentId, message);
				for (const { message } of this.repository.export().messages) if (!incomingIds.has(message.id)) this.repository.deleteMessage(message.id);
				this.repository.resetHead(headId);
				messages = this.repository.getMessages();
			}
		} else if (store.messages) {
			if (oldStore) {
				if (oldStore.convertMessage !== store.convertMessage) this._converter = new ThreadMessageConverter();
				else if (oldStore.isRunning === store.isRunning && oldStore.messages === store.messages) {
					this._notifySubscribers();
					return;
				}
			}
			messages = !store.convertMessage ? store.messages : this._converter.convertMessages(store.messages, (cache, m, idx) => {
				if (!store.convertMessage) return m;
				const autoStatus = getAutoStatus(idx === (store.messages?.length ?? 0) - 1, isRunning, false, false, void 0);
				if (cache && (cache.role !== "assistant" || !isAutoStatus(cache.status) || cache.status === autoStatus)) return cache;
				const newMessage = fromThreadMessageLike(store.convertMessage(m, idx), idx.toString(), autoStatus);
				bindExternalStoreMessage(newMessage, m);
				return newMessage;
			});
			for (let i = 0; i < messages.length; i++) {
				const message = messages[i];
				const parent = messages[i - 1];
				this.repository.addOrUpdateMessage(parent?.id ?? null, message);
			}
		} else throw new Error("ExternalStoreAdapter must provide either 'messages' or 'messageRepository'");
		if (messages.length > 0) this.ensureInitialized();
		if ((oldStore?.isRunning ?? false) !== (store.isRunning ?? false)) if (store.isRunning) this._notifyEventSubscribers("runStart", {});
		else this._notifyEventSubscribers("runEnd", {});
		let optimisticId = null;
		if (hasUpcomingMessage(isRunning, messages)) {
			optimisticId = generateId();
			this.repository.addOrUpdateMessage(messages.at(-1)?.id ?? null, fromThreadMessageLike({
				role: "assistant",
				content: [],
				metadata: { isOptimistic: true }
			}, optimisticId, { type: "running" }));
		}
		this.repository.resetHead(optimisticId ?? messages.at(-1)?.id ?? null);
		this._messages = this.repository.getMessages();
		this._driveToolInvocations();
		this._notifySubscribers();
	}
	/**
	* Feed the current message snapshot into the tool-invocations tracker.
	* Opt-in via `adapter.unstable_enableToolInvocations: true`. The tracker
	* itself is fail-silent — see ToolInvocationTracker for the
	* state-transition contract.
	*/
	_driveToolInvocations() {
		if (!this._store.unstable_enableToolInvocations) {
			if (this._toolInvocations) {
				this._toolInvocations.reset();
				this._toolInvocations = null;
				this._store.setToolStatuses?.({});
			}
			return;
		}
		if (!this._toolInvocations) this._toolInvocations = new ToolInvocationTracker(() => this.getModelContext().tools, {
			onResult: (command) => {
				try {
					const messageId = this._findMessageIdForToolCall(command.toolCallId);
					if (messageId === void 0) return;
					this._store.onAddToolResult?.({
						messageId,
						toolCallId: command.toolCallId,
						toolName: command.toolName,
						result: command.result,
						isError: command.isError,
						...command.artifact !== void 0 && { artifact: command.artifact },
						...command.modelContent !== void 0 && { modelContent: command.modelContent }
					});
				} catch (err) {
					console.error("[ExternalStoreThreadRuntimeCore] onAddToolResult dispatch failed", err);
				}
			},
			onStatusesChange: (statuses) => {
				this._store.setToolStatuses?.(Object.fromEntries(statuses));
			}
		});
		this._toolInvocations.setState({
			messages: this._messages,
			isRunning: this._store.isRunning ?? false,
			...this._store.isLoading !== void 0 && { isLoading: this._store.isLoading }
		});
	}
	/**
	* Lookup table from `toolCallId` to the owning assistant message's `id`,
	* rebuilt lazily when `_messages` changes (see `_messagesForToolCallIndex`).
	*/
	_toolCallToMessageId = /* @__PURE__ */ new Map();
	_messagesForToolCallIndex = null;
	/**
	* Look up the assistant message that owns a tool-call part. Lazily builds
	* (and caches) a `toolCallId → messageId` map keyed off the current
	* `_messages` reference, so onResult dispatches stay O(1) instead of
	* walking the full thread on every result.
	*/
	_findMessageIdForToolCall(toolCallId) {
		if (this._messagesForToolCallIndex !== this._messages) {
			this._toolCallToMessageId.clear();
			const visit = (messages) => {
				for (const message of messages) {
					if (!Array.isArray(message.content)) continue;
					for (const part of message.content) {
						if (!part || part.type !== "tool-call") continue;
						this._toolCallToMessageId.set(part.toolCallId, message.id);
						if (part.messages) visit(part.messages);
					}
				}
			};
			visit(this._messages);
			this._messagesForToolCallIndex = this._messages;
		}
		return this._toolCallToMessageId.get(toolCallId);
	}
	switchToBranch(branchId) {
		if (!this._store.setMessages) throw new Error("Runtime does not support switching branches.");
		if (this._store.isRunning) return;
		const onBranchChange = this._store.unstable_onBranchChange;
		const previousHeadId = onBranchChange ? this.repository.canonicalHeadId : null;
		this.repository.switchToBranch(branchId);
		this.updateMessages(this.repository.getMessages());
		if (onBranchChange) this._notifyBranchChange(previousHeadId, onBranchChange);
	}
	/**
	* Emit `unstable_onBranchChange` for an explicit branch switch. Reads the
	* canonical head from the repository (which skips optimistic/transient
	* messages) and de-dupes switches that leave the canonical head unchanged.
	* Comparing against the head observed just before the switch — rather than the
	* last emitted head — keeps a switch firing after an adapter resync moved the
	* head elsewhere in the meantime.
	*/
	_notifyBranchChange(previousHeadId, onBranchChange) {
		const headId = this.repository.canonicalHeadId;
		if (headId === previousHeadId) return;
		onBranchChange({
			headId,
			visibleMessageIds: this.repository.getMessages().map((m) => m.id)
		});
	}
	async append(message) {
		const isEdit = message.parentId !== (this.messages.at(-1)?.id ?? null);
		if (!isEdit && this._store.queue) {
			this._store.queue.enqueue(message, { steer: message.steer ?? false });
			return;
		}
		if (message.startRun ?? message.role === "user") await this._toolInvocations?.abort();
		if (isEdit) {
			if (!this._store.onEdit) throw new Error("Runtime does not support editing messages.");
			this._store.queue?.clear("edit");
			await this._store.onEdit(message);
		} else await this._store.onNew(message);
	}
	async deleteMessage(messageId) {
		if (this._store.onDelete) {
			await this._store.onDelete(messageId);
			return;
		}
		if (!this._store.setMessages) throw new Error("Runtime does not support deleting messages.");
		if (this._store.isRunning) await this._toolInvocations?.abort();
		const messages = this.repository.getMessages();
		if (messages.findIndex((m) => m.id === messageId) === -1) throw new Error("Message not found.");
		this.updateMessages(messages.filter((message) => message.id !== messageId));
	}
	getQueueItems() {
		return this._store?.queue?.items ?? EMPTY_QUEUE_ITEMS;
	}
	steerQueueItem(queueItemId) {
		this._store?.queue?.steer(queueItemId);
	}
	removeQueueItem(queueItemId) {
		this._store?.queue?.remove(queueItemId);
	}
	async startRun(config) {
		if (!this._store.onReload) throw new Error("Runtime does not support reloading messages.");
		this._store.queue?.clear("reload");
		await this._toolInvocations?.abort();
		await this._store.onReload(config.parentId, config);
	}
	async resumeRun(config) {
		if (!this._store.onResume) throw new Error("Runtime does not support resuming runs.");
		await this._store.onResume(config);
	}
	exportExternalState() {
		if (!this._store.onExportExternalState) throw new Error("Runtime does not support exporting external states.");
		return this._store.onExportExternalState();
	}
	importExternalState(state) {
		if (!this._store.onLoadExternalState) throw new Error("Runtime does not support importing external states.");
		if (this._toolInvocations) {
			this._toolInvocations.reset();
			this._store.setToolStatuses?.({});
		}
		this._store.onLoadExternalState(state);
	}
	cancelRun() {
		if (!this._store.onCancel) throw new Error("Runtime does not support cancelling runs.");
		this._store.queue?.clear("cancel-run");
		this._toolInvocations?.abort();
		this._store.onCancel();
		const head = this.repository.getMessages().at(-1);
		if (head && head.metadata.isOptimistic && head.content.length === 0) this.repository.deleteMessage(head.id);
		let messages = this.repository.getMessages();
		const previousMessage = messages[messages.length - 1];
		if (previousMessage?.role === "user" && previousMessage.id === messages.at(-1)?.id) {
			this.repository.deleteMessage(previousMessage.id);
			if (!this.composer.text.trim()) this.composer.setText(getThreadMessageText(previousMessage));
			messages = this.repository.getMessages();
		} else this._notifySubscribers();
		setTimeout(() => {
			this.updateMessages(messages);
		}, 0);
	}
	addToolResult(options) {
		if (!this._store.onAddToolResult) throw new Error("Runtime does not support tool results.");
		this._store.onAddToolResult?.(options);
	}
	resumeToolCall(options) {
		if (this._toolInvocations?.resume(options.toolCallId, options.payload) ?? false) return;
		if (this._store.onResumeToolCall) {
			this._store.onResumeToolCall(options);
			return;
		}
		throw new Error(`Tool call ${options.toolCallId} is not waiting for resume.`);
	}
	respondToToolApproval(options) {
		if (!this._store.onRespondToToolApproval) throw new Error("Runtime does not support tool approvals.");
		this._store.onRespondToToolApproval(options);
	}
	reset(initialMessages) {
		const repo = new MessageRepository();
		repo.import(ExportedMessageRepository.fromArray(initialMessages ?? []));
		this.updateMessages(repo.getMessages());
	}
	import(data) {
		super.import(data);
		if (this._store.onImport) this._store.onImport(this.repository.getMessages());
	}
	updateMessages = (messages) => {
		if (this._store.convertMessage !== void 0) this._store.setMessages?.(messages.flatMap(getExternalStoreMessages));
		else this._store.setMessages?.(messages);
	};
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/external-store/external-store-runtime-core.js
var getThreadListAdapter = (store) => {
	return store.adapters?.threadList ?? {};
};
var ExternalStoreRuntimeCore = class extends BaseAssistantRuntimeCore {
	threads;
	constructor(adapter) {
		super();
		this.threads = new ExternalStoreThreadListRuntimeCore(getThreadListAdapter(adapter), () => new ExternalStoreThreadRuntimeCore(this._contextProvider, adapter));
	}
	setAdapter(adapter) {
		this.threads.__internal_setAdapter(getThreadListAdapter(adapter));
		this.threads.getMainThreadRuntimeCore().__internal_setAdapter(adapter);
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/useExternalStoreRuntime.js
var useExternalStoreRuntime = (store) => {
	const $ = c(11);
	let t0;
	if ($[0] !== store) {
		t0 = () => new ExternalStoreRuntimeCore(store);
		$[0] = store;
		$[1] = t0;
	} else t0 = $[1];
	const [runtime] = useState(t0);
	let t1;
	if ($[2] !== runtime || $[3] !== store) {
		t1 = () => {
			runtime.setAdapter(store);
		};
		$[2] = runtime;
		$[3] = store;
		$[4] = t1;
	} else t1 = $[4];
	useEffect(t1);
	const { modelContext } = useRuntimeAdapters() ?? {};
	let t2;
	let t3;
	if ($[5] !== modelContext || $[6] !== runtime) {
		t2 = () => {
			if (!modelContext) return;
			return runtime.registerModelContextProvider(modelContext);
		};
		t3 = [modelContext, runtime];
		$[5] = modelContext;
		$[6] = runtime;
		$[7] = t2;
		$[8] = t3;
	} else {
		t2 = $[7];
		t3 = $[8];
	}
	useEffect(t2, t3);
	let t4;
	if ($[9] !== runtime) {
		t4 = new AssistantRuntimeImpl(runtime);
		$[9] = runtime;
		$[10] = t4;
	} else t4 = $[10];
	return t4;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/external-message-converter.js
var isPendingToolCall = (c) => c.type === "tool-call" && c.result === void 0;
var isInterruptedToolCall = (c) => {
	if (c.type !== "tool-call" || c.result !== void 0) return false;
	return c.interrupt != null || c.approval != null && c.approval.approved === void 0 && c.approval.resolution === void 0;
};
var mergeInnerMessages = (existing, incoming) => ({ [symbolInnerMessage]: [...existing[symbolInnerMessage] ?? [], ...incoming[symbolInnerMessage] ?? []] });
var joinExternalMessages = (messages) => {
	const assistantMessage = {
		role: "assistant",
		content: []
	};
	for (const output of messages) if (output.role === "tool") {
		const toolCallIdx = assistantMessage.content.findIndex((c) => c.type === "tool-call" && c.toolCallId === output.toolCallId);
		if (toolCallIdx !== -1) {
			const toolCall = assistantMessage.content[toolCallIdx];
			if (output.toolName !== void 0) {
				if (toolCall.toolName !== output.toolName) throw new Error(`Tool call name ${output.toolCallId} ${output.toolName} does not match existing tool call ${toolCall.toolName}`);
			}
			assistantMessage.content[toolCallIdx] = {
				...toolCall,
				[symbolInnerMessage]: [...toolCall[symbolInnerMessage] ?? [], output],
				result: output.result,
				artifact: output.artifact,
				isError: output.isError,
				messages: output.messages
			};
		}
	} else {
		const role = output.role;
		const content = (typeof output.content === "string" ? [{
			type: "text",
			text: output.content
		}] : output.content).map((c) => ({
			...c,
			[symbolInnerMessage]: [output]
		}));
		switch (role) {
			case "system":
			case "user": return {
				...output,
				content
			};
			case "assistant":
				if (assistantMessage.content.length === 0) {
					assistantMessage.id = output.id;
					assistantMessage.createdAt ??= output.createdAt;
					assistantMessage.status ??= output.status;
					if (output.attachments) assistantMessage.attachments = [...assistantMessage.attachments ?? [], ...output.attachments];
					if (output.metadata) {
						assistantMessage.metadata ??= {};
						if (output.metadata.unstable_state) assistantMessage.metadata.unstable_state = output.metadata.unstable_state;
						if (output.metadata.unstable_annotations) assistantMessage.metadata.unstable_annotations = [...assistantMessage.metadata.unstable_annotations ?? [], ...output.metadata.unstable_annotations];
						if (output.metadata.unstable_data) assistantMessage.metadata.unstable_data = [...assistantMessage.metadata.unstable_data ?? [], ...output.metadata.unstable_data];
						if (output.metadata.steps) assistantMessage.metadata.steps = [...assistantMessage.metadata.steps ?? [], ...output.metadata.steps];
						if (output.metadata.custom) assistantMessage.metadata.custom = {
							...assistantMessage.metadata.custom ?? {},
							...output.metadata.custom
						};
						if (output.metadata.timing) assistantMessage.metadata.timing = output.metadata.timing;
						if (output.metadata.submittedFeedback) assistantMessage.metadata.submittedFeedback = output.metadata.submittedFeedback;
						if (output.metadata.isOptimistic) assistantMessage.metadata.isOptimistic = true;
					}
				}
				for (const part of content) {
					if (part.type === "tool-call") {
						const existingIdx = assistantMessage.content.findIndex((c) => c.type === "tool-call" && c.toolCallId === part.toolCallId);
						if (existingIdx !== -1) {
							const existing = assistantMessage.content[existingIdx];
							assistantMessage.content[existingIdx] = {
								...existing,
								...part,
								...mergeInnerMessages(existing, part)
							};
							continue;
						}
					}
					if (part.type === "reasoning" && "parentId" in part && part.parentId) {
						const existingIdx = assistantMessage.content.findIndex((c) => c.type === "reasoning" && "parentId" in c && c.parentId === part.parentId);
						if (existingIdx !== -1) {
							const existing = assistantMessage.content[existingIdx];
							assistantMessage.content[existingIdx] = {
								...existing,
								text: `${existing.text}\n\n${part.text}`,
								...mergeInnerMessages(existing, part)
							};
							continue;
						}
					}
					assistantMessage.content.push(part);
				}
				break;
			default: throw new Error(`Unknown message role: ${role}`);
		}
	}
	return assistantMessage;
};
var chunkExternalMessages = (callbackResults, joinStrategy) => {
	const results = [];
	let isAssistant = false;
	let pendingNone = false;
	let inputs = [];
	let outputs = [];
	const flush = () => {
		if (outputs.length) results.push({
			inputs,
			outputs
		});
		inputs = [];
		outputs = [];
		isAssistant = false;
		pendingNone = false;
	};
	for (const callbackResult of callbackResults) for (const output of callbackResult.outputs) {
		if (pendingNone && output.role !== "tool" || !isAssistant || output.role === "user" || output.role === "system") flush();
		isAssistant = output.role === "assistant" || output.role === "tool";
		if (inputs.at(-1) !== callbackResult.input) inputs.push(callbackResult.input);
		outputs.push(output);
		if (output.role === "assistant" && (output.convertConfig?.joinStrategy === "none" || joinStrategy === "none")) pendingNone = true;
	}
	flush();
	return results;
};
function createErrorAssistantMessage(error) {
	const msg = {
		id: generateErrorMessageId(),
		role: "assistant",
		content: [],
		status: {
			type: "incomplete",
			reason: "error",
			error
		},
		createdAt: /* @__PURE__ */ new Date(),
		metadata: {
			unstable_state: null,
			unstable_annotations: [],
			unstable_data: [],
			custom: {},
			steps: []
		}
	};
	bindExternalStoreMessage(msg, []);
	return msg;
}
var convertExternalMessages = (messages, callback, isRunning, metadata) => {
	const callbackResults = [];
	for (const message of messages) {
		const output = callback(message, metadata);
		const result = {
			input: message,
			outputs: Array.isArray(output) ? output : [output]
		};
		callbackResults.push(result);
	}
	const chunks = chunkExternalMessages(callbackResults);
	const result = chunks.map((message, idx) => {
		const isLast = idx === chunks.length - 1;
		const joined = joinExternalMessages(message.outputs);
		const autoStatus = getAutoStatus(isLast, isRunning, typeof joined.content === "object" && joined.content.some(isInterruptedToolCall), typeof joined.content === "object" && joined.content.some(isPendingToolCall), isLast ? metadata.error : void 0);
		const newMessage = fromThreadMessageLike(joined, idx.toString(), autoStatus);
		bindExternalStoreMessage(newMessage, message.inputs);
		return newMessage;
	});
	if (metadata.error) {
		const lastMessage = result.at(-1);
		if (!lastMessage || lastMessage.role !== "assistant") result.push(createErrorAssistantMessage(metadata.error));
	}
	return result;
};
var useExternalMessageConverter = (t0) => {
	const $ = c(15);
	const { callback, messages, isRunning, joinStrategy, metadata } = t0;
	let t1;
	if ($[0] !== metadata) {
		t1 = metadata ?? {};
		$[0] = metadata;
		$[1] = t1;
	} else t1 = $[1];
	let t2;
	let t3;
	let t4;
	if ($[2] === Symbol.for("react.memo_cache_sentinel")) {
		t2 = /* @__PURE__ */ new WeakMap();
		t3 = /* @__PURE__ */ new WeakMap();
		t4 = new ThreadMessageConverter();
		$[2] = t2;
		$[3] = t3;
		$[4] = t4;
	} else {
		t2 = $[2];
		t3 = $[3];
		t4 = $[4];
	}
	let t5;
	if ($[5] !== callback || $[6] !== t1) {
		t5 = {
			metadata: t1,
			callback,
			callbackCache: t2,
			chunkCache: t3,
			converterCache: t4
		};
		$[5] = callback;
		$[6] = t1;
		$[7] = t5;
	} else t5 = $[7];
	const state = t5;
	let threadMessages;
	if ($[8] !== isRunning || $[9] !== joinStrategy || $[10] !== messages || $[11] !== state) {
		const callbackResults = [];
		for (const message of messages) {
			let result = state.callbackCache.get(message);
			if (!result) {
				const output = state.callback(message, state.metadata);
				result = {
					input: message,
					outputs: Array.isArray(output) ? output : [output]
				};
				state.callbackCache.set(message, result);
			}
			callbackResults.push(result);
		}
		let t6;
		if ($[13] !== state.chunkCache) {
			t6 = (m) => {
				const key = m.outputs[0];
				if (!key) return m;
				const cached = state.chunkCache.get(key);
				if (cached && shallowArrayEqual(cached.outputs, m.outputs)) return cached;
				state.chunkCache.set(key, m);
				return m;
			};
			$[13] = state.chunkCache;
			$[14] = t6;
		} else t6 = $[14];
		const chunks = chunkExternalMessages(callbackResults, joinStrategy).map(t6);
		threadMessages = state.converterCache.convertMessages(chunks, (cache, message_0, idx) => {
			const isLast = idx === chunks.length - 1;
			const joined = joinExternalMessages(message_0.outputs);
			const autoStatus = getAutoStatus(isLast, isRunning, typeof joined.content === "object" && joined.content.some(isInterruptedToolCall), typeof joined.content === "object" && joined.content.some(isPendingToolCall), isLast ? state.metadata.error : void 0);
			if (cache && (cache.role !== "assistant" || !isAutoStatus(cache.status) || cache.status === autoStatus)) {
				if (shallowArrayEqual(getExternalStoreMessages(cache), message_0.inputs)) return cache;
			}
			const newMessage = fromThreadMessageLike(joined, idx.toString(), autoStatus);
			bindExternalStoreMessage(newMessage, message_0.inputs);
			return newMessage;
		});
		bindExternalStoreMessage(threadMessages, messages);
		if (state.metadata.error) {
			const lastMessage = threadMessages.at(-1);
			if (!lastMessage || lastMessage.role !== "assistant") threadMessages.push(createErrorAssistantMessage(state.metadata.error));
		}
		$[8] = isRunning;
		$[9] = joinStrategy;
		$[10] = messages;
		$[11] = state;
		$[12] = threadMessages;
	} else threadMessages = $[12];
	return threadMessages;
};
var shallowArrayEqual = (a, b) => {
	if (a.length !== b.length) return false;
	for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false;
	return true;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/utils/streaming-timing.js
var defaultEstimateTokens = (textLength) => Math.ceil(textLength / 4);
/**
* Apply one content growth delta to `state`, recording the first-token time
* on the first growth and bumping the chunk count. Returns `state` unchanged
* when `len` has not grown.
*/
var applyGrowth = (state, len, now) => {
	if (len <= state.lastContentLength) return state;
	return {
		...state,
		firstTokenTime: state.firstTokenTime ?? now() - state.startTime,
		lastContentLength: len,
		totalChunks: state.totalChunks + 1
	};
};
/**
* Advance the client-side streaming timing tracker by one update.
*
* Pure: given the previous state and the current `(messages, isRunning)`
* snapshot, returns the next state plus any `MessageTiming` finalized this
* update (empty when streaming is still in flight). The caller owns the
* state (e.g. a ref) and merges finalized timings into its store.
*
* At finalize the text length is recomputed from the final messages, and any
* final growth delta that landed in the same update as the
* `isRunning -> false` transition is reconciled, so the token estimate and
* `totalChunks` count the same content (the per-adapter hooks this replaces
* reuse a stale growth delta and miss that last chunk).
*/
var stepStreamingTiming = (state, messages, isRunning, accessors, options, now = Date.now) => {
	const lastId = accessors.getAssistantMessageId(messages);
	const estimateTokens = options?.estimateTokens ?? defaultEstimateTokens;
	if (isRunning && lastId !== void 0) {
		let next;
		if (state === null || state.messageId !== lastId) next = {
			messageId: lastId,
			startTime: now(),
			lastContentLength: 0,
			totalChunks: 0
		};
		else next = state;
		return {
			state: applyGrowth(next, accessors.getTextLength(messages, next.messageId), now),
			timings: {}
		};
	}
	if (!isRunning && state !== null) {
		const nowMs = now();
		const reconciled = applyGrowth(state, accessors.getTextLength(messages, state.messageId), () => nowMs);
		const totalStreamTime = nowMs - reconciled.startTime;
		const tokenCount = estimateTokens(reconciled.lastContentLength);
		const toolCallCount = accessors.getToolCallCount(messages, reconciled.messageId);
		const timing = {
			streamStartTime: reconciled.startTime,
			totalStreamTime,
			totalChunks: reconciled.totalChunks,
			toolCallCount,
			...reconciled.firstTokenTime !== void 0 && { firstTokenTime: reconciled.firstTokenTime },
			...tokenCount > 0 && { tokenCount },
			...totalStreamTime > 0 && tokenCount > 0 && { tokensPerSecond: tokenCount / (totalStreamTime / 1e3) }
		};
		return {
			state: null,
			timings: { [reconciled.messageId]: timing }
		};
	}
	return {
		state,
		timings: {}
	};
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/RemoteThreadListHookInstanceManager.js
var ProviderRenderDetector = (t0) => {
	const $ = c(3);
	const { detectorRef } = t0;
	let t1;
	let t2;
	if ($[0] !== detectorRef) {
		t1 = () => {
			detectorRef.current = true;
		};
		t2 = [detectorRef];
		$[0] = detectorRef;
		$[1] = t1;
		$[2] = t2;
	} else {
		t1 = $[1];
		t2 = $[2];
	}
	useLayoutEffect(t1, t2);
	return null;
};
var RemoteThreadListHookInstanceManager = class extends BaseSubscribable {
	useRuntimeHook;
	instances = /* @__PURE__ */ new Map();
	useAliveThreadsKeysChanged = create(() => ({}));
	parent;
	constructor(runtimeHook, parent) {
		super();
		this.parent = parent;
		this.useRuntimeHook = create(() => ({ useRuntime: runtimeHook }));
	}
	startThreadRuntime(threadId) {
		if (!this.instances.has(threadId)) {
			this.instances.set(threadId, {});
			this.useAliveThreadsKeysChanged.setState({}, true);
		}
		return new Promise((resolve, reject) => {
			const callback = () => {
				const instance = this.instances.get(threadId);
				if (!instance) {
					dispose();
					reject(/* @__PURE__ */ new Error("Thread was deleted before runtime was started"));
				} else if (!instance.runtime) return;
				else {
					dispose();
					resolve(instance.runtime);
				}
			};
			const dispose = this.subscribe(callback);
			callback();
		});
	}
	getThreadRuntimeCore(threadId) {
		const instance = this.instances.get(threadId);
		if (!instance) return void 0;
		return instance.runtime;
	}
	stopThreadRuntime(threadId) {
		this.instances.delete(threadId);
		this.useAliveThreadsKeysChanged.setState({}, true);
	}
	setRuntimeHook(newRuntimeHook) {
		if (this.useRuntimeHook.getState().useRuntime !== newRuntimeHook) this.useRuntimeHook.setState({ useRuntime: newRuntimeHook }, true);
	}
	_RuntimeBinder = ({ threadId, children }) => {
		const { useRuntime } = this.useRuntimeHook();
		const runtime = useRuntime();
		const threadBinding = runtime.thread.__internal_threadBinding;
		const updateRuntime = useCallback(() => {
			const aliveThread = this.instances.get(threadId);
			if (!aliveThread) throw new Error("Thread not found. This is a bug in assistant-ui.");
			aliveThread.runtime = threadBinding.getState();
			this._notifySubscribers();
		}, [threadId, threadBinding]);
		const isMounted = useRef(false);
		if (!isMounted.current) updateRuntime();
		useEffect(() => {
			isMounted.current = true;
			updateRuntime();
			return threadBinding.outerSubscribe(updateRuntime);
		}, [threadBinding, updateRuntime]);
		const aui = useAui();
		const initPromiseRef = useRef(void 0);
		const hasInitializedRef = useRef(false);
		useEffect(() => {
			const runtimeCore = threadBinding.getState();
			const setGetInitializePromise = runtimeCore.__internal_setGetInitializePromise;
			if (typeof setGetInitializePromise === "function") setGetInitializePromise.call(runtimeCore, () => initPromiseRef.current);
		}, [threadBinding]);
		useEffect(() => {
			hasInitializedRef.current = false;
			return runtime.threads.main.unstable_on("initialize", () => {
				if (hasInitializedRef.current) return;
				if (aui.threadListItem().getState().status !== "new") return;
				hasInitializedRef.current = true;
				initPromiseRef.current = aui.threadListItem().initialize();
				const dispose = runtime.thread.unstable_on("runEnd", () => {
					dispose();
					aui.threadListItem().generateTitle();
				});
			});
		}, [runtime, aui]);
		return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_jsx_runtime.Fragment, { children });
	};
	_OuterActiveThreadProvider = (0, react_shim_exports.memo)(({ threadId, provider: Provider }) => {
		const runtime = useMemo(() => new ThreadListRuntimeImpl(this.parent).getItemById(threadId), [threadId]);
		const detectorRef = useRef(false);
		useEffect(() => {
			if (Provider !== react_shim_exports.Fragment) {
				const id = setTimeout(() => {
					if (!detectorRef.current) console.warn("RemoteThreadListAdapter.unstable_Provider did not render its `children` synchronously. Render `children` on first commit; deferring them behind a loading state, Suspense boundary, or `useEffect` gate strands the runtime binder and leaves the thread without context.");
				}, 100);
				return () => clearTimeout(id);
			}
		}, [Provider]);
		return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ThreadListItemRuntimeProvider, {
			runtime,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Provider, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(this._RuntimeBinder, {
				threadId,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ProviderRenderDetector, { detectorRef })
			}) })
		});
	});
	__internal_RenderThreadRuntimes = ({ provider }) => {
		this.useAliveThreadsKeysChanged();
		return Array.from(this.instances.keys()).map((threadId) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(this._OuterActiveThreadProvider, {
			threadId,
			provider
		}, threadId));
	};
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/remote-thread-list/optimistic-state.js
var pipeTransforms = (initialState, extraParam, transforms) => {
	return transforms.reduce((state, transform) => {
		return transform?.(state, extraParam) ?? state;
	}, initialState);
};
var OptimisticState = class extends BaseSubscribable {
	_pendingTransforms = [];
	/**
	* `optimistic` callbacks from transforms that have already resolved.
	* Re-applied after every `then` callback so that a wholesale state
	* replacement (e.g. list()) cannot erase earlier completed effects
	* (e.g. delete). Cleared when no pending transforms remain.
	*
	* Correctness requirement: `optimistic` callbacks must be idempotent.
	*/
	_completedOptimistics = [];
	_baseValue;
	_cachedValue;
	constructor(initialState) {
		super();
		this._baseValue = initialState;
		this._cachedValue = initialState;
	}
	_updateState() {
		this._cachedValue = this._pendingTransforms.reduce((state, transform) => {
			return pipeTransforms(state, transform.task, [transform.loading, transform.optimistic]);
		}, this._baseValue);
		this._notifySubscribers();
	}
	get baseValue() {
		return this._baseValue;
	}
	get value() {
		return this._cachedValue;
	}
	update(state) {
		this._baseValue = state;
		this._updateState();
	}
	async optimisticUpdate(transform) {
		const task = transform.execute();
		const pendingTransform = {
			...transform,
			task
		};
		try {
			this._pendingTransforms.push(pendingTransform);
			this._updateState();
			const result = await task;
			this._baseValue = pipeTransforms(this._baseValue, result, [transform.optimistic, transform.then]);
			for (const fn of this._completedOptimistics) this._baseValue = fn(this._baseValue);
			if (transform.optimistic) this._completedOptimistics.push(transform.optimistic);
			return result;
		} finally {
			const index = this._pendingTransforms.indexOf(pendingTransform);
			if (index > -1) this._pendingTransforms.splice(index, 1);
			if (this._pendingTransforms.length === 0) this._completedOptimistics.length = 0;
			this._updateState();
		}
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/remote-thread-list/empty-thread-core.js
var EMPTY_THREAD_ERROR = /* @__PURE__ */ new Error("This is the empty thread, a placeholder for the main thread. You cannot perform any actions on this thread instance. This error is probably because you tried to call a thread method in your render function. Call the method inside a `useEffect` hook instead.");
var EMPTY_THREAD_CORE = {
	getMessageById() {},
	getBranches() {
		return [];
	},
	switchToBranch() {
		throw EMPTY_THREAD_ERROR;
	},
	append() {
		throw EMPTY_THREAD_ERROR;
	},
	deleteMessage() {
		throw EMPTY_THREAD_ERROR;
	},
	startRun() {
		throw EMPTY_THREAD_ERROR;
	},
	resumeRun() {
		throw EMPTY_THREAD_ERROR;
	},
	cancelRun() {
		throw EMPTY_THREAD_ERROR;
	},
	addToolResult() {
		throw EMPTY_THREAD_ERROR;
	},
	resumeToolCall() {
		throw EMPTY_THREAD_ERROR;
	},
	respondToToolApproval() {
		throw EMPTY_THREAD_ERROR;
	},
	speak() {
		throw EMPTY_THREAD_ERROR;
	},
	stopSpeaking() {
		throw EMPTY_THREAD_ERROR;
	},
	connectVoice() {
		throw EMPTY_THREAD_ERROR;
	},
	disconnectVoice() {
		throw EMPTY_THREAD_ERROR;
	},
	getVoiceVolume: () => 0,
	subscribeVoiceVolume: () => () => {},
	muteVoice() {
		throw EMPTY_THREAD_ERROR;
	},
	unmuteVoice() {
		throw EMPTY_THREAD_ERROR;
	},
	submitFeedback() {
		throw EMPTY_THREAD_ERROR;
	},
	getModelContext() {
		return {};
	},
	exportExternalState() {
		throw EMPTY_THREAD_ERROR;
	},
	importExternalState() {
		throw EMPTY_THREAD_ERROR;
	},
	composer: {
		attachments: [],
		attachmentAccept: "*",
		async addAttachment() {
			throw EMPTY_THREAD_ERROR;
		},
		async removeAttachment() {
			throw EMPTY_THREAD_ERROR;
		},
		isEditing: true,
		canCancel: false,
		canSend: false,
		isEmpty: true,
		text: "",
		setText() {
			throw EMPTY_THREAD_ERROR;
		},
		role: "user",
		setRole() {
			throw EMPTY_THREAD_ERROR;
		},
		runConfig: {},
		setRunConfig() {
			throw EMPTY_THREAD_ERROR;
		},
		async reset() {},
		async clearAttachments() {},
		send() {
			throw EMPTY_THREAD_ERROR;
		},
		cancel() {},
		queue: [],
		steerQueueItem() {},
		removeQueueItem() {},
		dictation: void 0,
		startDictation() {
			throw EMPTY_THREAD_ERROR;
		},
		stopDictation() {},
		quote: void 0,
		setQuote() {
			throw EMPTY_THREAD_ERROR;
		},
		subscribe() {
			return () => {};
		},
		unstable_on() {
			return () => {};
		}
	},
	getEditComposer() {},
	beginEdit() {
		throw EMPTY_THREAD_ERROR;
	},
	speech: void 0,
	voice: void 0,
	capabilities: {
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
	},
	isDisabled: false,
	isSendDisabled: false,
	isLoading: true,
	messages: [],
	state: null,
	suggestions: [],
	extras: void 0,
	subscribe() {
		return () => {};
	},
	import() {
		throw EMPTY_THREAD_ERROR;
	},
	export() {
		return { messages: [] };
	},
	reset() {
		throw EMPTY_THREAD_ERROR;
	},
	unstable_on() {
		return () => {};
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/remote-thread-list/remote-thread-state.js
function createThreadMappingId(id) {
	return id;
}
var normalizeCursor = (c) => c || void 0;
var classifyThreads = (threads, acc) => {
	for (const thread of threads) {
		if (acc.threadIdMap[thread.remoteId] !== void 0) continue;
		switch (thread.status) {
			case "regular":
				acc.threadIds.push(thread.remoteId);
				break;
			case "archived":
				acc.archivedThreadIds.push(thread.remoteId);
				break;
			default: {
				const _exhaustiveCheck = thread.status;
				throw new Error(`Unsupported state: ${_exhaustiveCheck}`);
			}
		}
		const mappingId = createThreadMappingId(thread.remoteId);
		acc.threadIdMap[thread.remoteId] = mappingId;
		acc.threadData[mappingId] = {
			id: thread.remoteId,
			remoteId: thread.remoteId,
			externalId: thread.externalId,
			status: thread.status,
			title: thread.title,
			lastMessageAt: thread.lastMessageAt,
			custom: thread.custom,
			initializeTask: Promise.resolve({
				remoteId: thread.remoteId,
				externalId: thread.externalId
			})
		};
	}
	return acc;
};
var getThreadData = (state, threadIdOrRemoteId) => {
	const idx = state.threadIdMap[threadIdOrRemoteId];
	if (idx === void 0) return void 0;
	return state.threadData[idx];
};
var updateStatusReducer = (state, threadIdOrRemoteId, newStatus) => {
	const data = getThreadData(state, threadIdOrRemoteId);
	if (!data) return state;
	const { id, remoteId, status: lastStatus } = data;
	if (lastStatus === newStatus) return state;
	const newState = { ...state };
	switch (lastStatus) {
		case "new":
			newState.newThreadId = void 0;
			break;
		case "regular":
			newState.threadIds = newState.threadIds.filter((t) => t !== id);
			break;
		case "archived":
			newState.archivedThreadIds = newState.archivedThreadIds.filter((t) => t !== id);
			break;
		default: throw new Error(`Unsupported state: ${lastStatus}`);
	}
	switch (newStatus) {
		case "regular":
			newState.threadIds = [id, ...newState.threadIds];
			break;
		case "archived":
			newState.archivedThreadIds = [id, ...newState.archivedThreadIds];
			break;
		case "deleted":
			newState.threadData = Object.fromEntries(Object.entries(newState.threadData).filter(([key]) => key !== id));
			newState.threadIdMap = Object.fromEntries(Object.entries(newState.threadIdMap).filter(([key]) => key !== id && key !== remoteId));
			break;
		default: throw new Error(`Unsupported state: ${newStatus}`);
	}
	if (newStatus !== "deleted") newState.threadData = {
		...newState.threadData,
		[id]: {
			...data,
			status: newStatus
		}
	};
	return newState;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/RemoteThreadListThreadListRuntimeCore.js
var RemoteThreadListThreadListRuntimeCore = class extends BaseSubscribable {
	_options;
	_hookManager;
	_loadThreadsPromise;
	_loadMorePromise;
	_loadGeneration = 0;
	_mainThreadId;
	_state = new OptimisticState({
		isLoading: true,
		isLoadingMore: false,
		cursor: void 0,
		newThreadId: void 0,
		threadIds: [],
		archivedThreadIds: [],
		threadIdMap: {},
		threadData: {}
	});
	get threadItems() {
		return this._state.value.threadData;
	}
	getLoadThreadsPromise() {
		if (!this._loadThreadsPromise) {
			const generation = this._loadGeneration;
			this._loadThreadsPromise = this._state.optimisticUpdate({
				execute: () => this._options.adapter.list(),
				loading: (state) => {
					return {
						...state,
						isLoading: true
					};
				},
				then: (state, l) => {
					if (generation !== this._loadGeneration) return state;
					const fresh = classifyThreads(l.threads, {
						threadIds: [],
						archivedThreadIds: [],
						threadIdMap: {},
						threadData: {}
					});
					return {
						...state,
						isLoading: false,
						cursor: normalizeCursor(l.nextCursor),
						threadIds: fresh.threadIds,
						archivedThreadIds: fresh.archivedThreadIds,
						threadIdMap: {
							...state.threadIdMap,
							...fresh.threadIdMap
						},
						threadData: {
							...state.threadData,
							...fresh.threadData
						}
					};
				}
			}).catch((error) => {
				if (generation !== this._loadGeneration) return;
				console.error("[assistant-ui] thread list load failed:", error);
				this._loadThreadsPromise = void 0;
				this._state.update({
					...this._state.baseValue,
					isLoading: false
				});
			}).then(() => {});
		}
		return this._loadThreadsPromise;
	}
	loadMore() {
		if (this._loadMorePromise) return this._loadMorePromise;
		const initialState = this._state.value;
		if (initialState.cursor === void 0 || initialState.isLoading) return Promise.resolve();
		const generation = this._loadGeneration;
		const adapter = this._options.adapter;
		const cursor = initialState.cursor;
		const dedup = this._state.optimisticUpdate({
			execute: () => adapter.list({ after: cursor }),
			loading: (state) => ({
				...state,
				isLoadingMore: true
			}),
			then: (state, l) => {
				if (generation !== this._loadGeneration) return state;
				if (adapter !== this._options.adapter) return state;
				const appended = classifyThreads(l.threads, {
					threadIds: [...state.threadIds],
					archivedThreadIds: [...state.archivedThreadIds],
					threadIdMap: { ...state.threadIdMap },
					threadData: { ...state.threadData }
				});
				return {
					...state,
					isLoadingMore: false,
					cursor: normalizeCursor(l.nextCursor),
					threadIds: appended.threadIds,
					archivedThreadIds: appended.archivedThreadIds,
					threadIdMap: appended.threadIdMap,
					threadData: appended.threadData
				};
			}
		}).catch((error) => {
			console.error("[assistant-ui] thread list loadMore failed:", error);
		}).then(() => {
			if (this._loadMorePromise === dedup) this._loadMorePromise = void 0;
		});
		this._loadMorePromise = dedup;
		return dedup;
	}
	contextProvider;
	constructor(options, contextProvider) {
		super();
		this.contextProvider = contextProvider;
		this._state.subscribe(() => {
			this._notifySubscribers();
			this._notifyThreadIdChange();
		});
		this._hookManager = new RemoteThreadListHookInstanceManager(options.runtimeHook, this);
		this.useProvider = create(() => ({ Provider: options.adapter.unstable_Provider ?? react_shim_exports.Fragment }));
		this.__internal_setOptions(options);
		this.switchToNewThread();
	}
	_initialThreadLoaded = false;
	useProvider;
	__internal_setOptions(options) {
		if (this._options === options) return;
		const adapterChanged = this._options !== void 0 && this._options.adapter !== options.adapter;
		this._options = options;
		const Provider = options.adapter.unstable_Provider ?? react_shim_exports.Fragment;
		if (Provider !== this.useProvider.getState().Provider) this.useProvider.setState({ Provider }, true);
		this._hookManager.setRuntimeHook(options.runtimeHook);
		if (adapterChanged) {
			this._loadGeneration++;
			this._loadThreadsPromise = void 0;
			this._loadMorePromise = void 0;
			this._state.update({
				...this._state.baseValue,
				cursor: void 0
			});
		}
	}
	__internal_load() {
		this.getLoadThreadsPromise();
		const startThreadId = this._options.threadId ?? this._options.initialThreadId;
		if (!this._initialThreadLoaded && startThreadId) {
			this._initialThreadLoaded = true;
			this.switchToThread(startThreadId).catch(() => {});
		}
	}
	reload() {
		this._loadGeneration++;
		this._loadThreadsPromise = void 0;
		this._loadMorePromise = void 0;
		this._state.update({
			...this._state.baseValue,
			cursor: void 0
		});
		return this.getLoadThreadsPromise();
	}
	get isLoading() {
		return this._state.value.isLoading;
	}
	get isLoadingMore() {
		return this._state.value.isLoadingMore;
	}
	get hasMore() {
		return this._state.value.cursor !== void 0;
	}
	get threadIds() {
		return this._state.value.threadIds;
	}
	get archivedThreadIds() {
		return this._state.value.archivedThreadIds;
	}
	get newThreadId() {
		return this._state.value.newThreadId;
	}
	get mainThreadId() {
		return this._mainThreadId;
	}
	get _mainThreadRemoteId() {
		if (this._mainThreadId === void 0) return void 0;
		return getThreadData(this._state.value, this._mainThreadId)?.remoteId;
	}
	_lastNotifiedThreadId = void 0;
	_notifyThreadIdChange() {
		const threadId = this._mainThreadRemoteId;
		if (this._lastNotifiedThreadId === threadId) return;
		this._lastNotifiedThreadId = threadId;
		this._options.onThreadIdChange?.(threadId);
	}
	getMainThreadRuntimeCore() {
		const result = this._hookManager.getThreadRuntimeCore(this._mainThreadId);
		if (!result) return EMPTY_THREAD_CORE;
		return result;
	}
	getThreadRuntimeCore(threadIdOrRemoteId) {
		const data = this.getItemById(threadIdOrRemoteId);
		if (!data) throw new Error("Thread not found");
		const result = this._hookManager.getThreadRuntimeCore(data.id);
		if (!result) throw new Error("Thread not found");
		return result;
	}
	getItemById(threadIdOrRemoteId) {
		return getThreadData(this._state.value, threadIdOrRemoteId);
	}
	async switchToThread(threadIdOrRemoteId, options) {
		let data = this.getItemById(threadIdOrRemoteId);
		if (!data) {
			const remoteMetadata = await this._options.adapter.fetch(threadIdOrRemoteId);
			const state = this._state.value;
			const mappingId = createThreadMappingId(remoteMetadata.remoteId);
			const newThreadData = {
				...state.threadData,
				[mappingId]: {
					id: mappingId,
					initializeTask: Promise.resolve({
						remoteId: remoteMetadata.remoteId,
						externalId: remoteMetadata.externalId
					}),
					remoteId: remoteMetadata.remoteId,
					externalId: remoteMetadata.externalId,
					status: remoteMetadata.status,
					title: remoteMetadata.title,
					lastMessageAt: remoteMetadata.lastMessageAt,
					custom: remoteMetadata.custom
				}
			};
			const newThreadIdMap = {
				...state.threadIdMap,
				[remoteMetadata.remoteId]: mappingId
			};
			const threadIdsWithoutRemote = state.threadIds.filter((id) => id !== remoteMetadata.remoteId);
			const archivedThreadIdsWithoutRemote = state.archivedThreadIds.filter((id) => id !== remoteMetadata.remoteId);
			const newThreadIds = remoteMetadata.status === "regular" ? [...threadIdsWithoutRemote, remoteMetadata.remoteId] : threadIdsWithoutRemote;
			const newArchivedThreadIds = remoteMetadata.status === "archived" ? [...archivedThreadIdsWithoutRemote, remoteMetadata.remoteId] : archivedThreadIdsWithoutRemote;
			this._state.update({
				...state,
				threadIds: newThreadIds,
				archivedThreadIds: newArchivedThreadIds,
				threadIdMap: newThreadIdMap,
				threadData: newThreadData
			});
			data = this.getItemById(threadIdOrRemoteId);
		}
		if (!data) throw new Error("Thread not found");
		if (this._mainThreadId === data.id) return;
		const task = this._hookManager.startThreadRuntime(data.id);
		if (this.mainThreadId !== void 0) await task;
		else task.then(() => this._notifySubscribers());
		if (data.status === "archived" && options?.unarchive !== false) await this.unarchive(data.id);
		this._mainThreadId = data.id;
		this._notifySubscribers();
		this._notifyThreadIdChange();
	}
	async switchToNewThread() {
		while (this._state.baseValue.newThreadId !== void 0 && this._state.value.newThreadId === void 0) await this._state.waitForUpdate();
		const state = this._state.value;
		let id = this._state.value.newThreadId;
		if (id === void 0) {
			do
				id = `__LOCALID_${generateId()}`;
			while (state.threadIdMap[id]);
			const mappingId = createThreadMappingId(id);
			this._state.update({
				...state,
				newThreadId: id,
				threadIdMap: {
					...state.threadIdMap,
					[id]: mappingId
				},
				threadData: {
					...state.threadData,
					[mappingId]: {
						status: "new",
						id,
						remoteId: void 0,
						externalId: void 0,
						title: void 0,
						custom: void 0
					}
				}
			});
		}
		return this.switchToThread(id);
	}
	initialize = async (threadId) => {
		if (this._state.value.newThreadId !== threadId) {
			const data = this.getItemById(threadId);
			if (!data) throw new Error("Thread not found");
			if (data.status === "new") throw new Error("Unexpected new state");
			return data.initializeTask;
		}
		return this._state.optimisticUpdate({
			execute: () => {
				return this._options.adapter.initialize(threadId);
			},
			optimistic: (state) => {
				return updateStatusReducer(state, threadId, "regular");
			},
			loading: (state, task) => {
				const mappingId = createThreadMappingId(threadId);
				return {
					...state,
					threadData: {
						...state.threadData,
						[mappingId]: {
							...state.threadData[mappingId],
							initializeTask: task
						}
					}
				};
			},
			then: (state, { remoteId, externalId }) => {
				const data = getThreadData(state, threadId);
				if (!data) return state;
				const mappingId = createThreadMappingId(threadId);
				return {
					...state,
					threadIdMap: {
						...state.threadIdMap,
						[remoteId]: mappingId
					},
					threadData: {
						...state.threadData,
						[mappingId]: {
							...data,
							initializeTask: Promise.resolve({
								remoteId,
								externalId
							}),
							remoteId,
							externalId
						}
					}
				};
			}
		});
	};
	generateTitle = async (threadId) => {
		const data = this.getItemById(threadId);
		if (!data) throw new Error("Thread not found");
		if (data.status === "new") throw new Error("Thread is not yet initialized");
		const { remoteId } = await data.initializeTask;
		const runtimeCore = this._hookManager.getThreadRuntimeCore(data.id);
		if (!runtimeCore) return;
		const messages = runtimeCore.messages;
		const stream = await this._options.adapter.generateTitle(remoteId, messages);
		const messageStream = AssistantMessageStream.fromAssistantStream(stream);
		for await (const result of messageStream) {
			const newTitle = result.parts.filter((c) => c.type === "text")[0]?.text;
			const state = this._state.baseValue;
			const currentData = getThreadData(state, data.id);
			if (!currentData) continue;
			this._state.update({
				...state,
				threadData: {
					...state.threadData,
					[currentData.id]: {
						...currentData,
						title: newTitle
					}
				}
			});
		}
	};
	rename(threadIdOrRemoteId, newTitle) {
		const data = this.getItemById(threadIdOrRemoteId);
		if (!data) throw new Error("Thread not found");
		if (data.status === "new") throw new Error("Thread is not yet initialized");
		return this._state.optimisticUpdate({
			execute: async () => {
				const { remoteId } = await data.initializeTask;
				return this._options.adapter.rename(remoteId, newTitle);
			},
			optimistic: (state) => {
				const data = getThreadData(state, threadIdOrRemoteId);
				if (!data) return state;
				return {
					...state,
					threadData: {
						...state.threadData,
						[data.id]: {
							...data,
							title: newTitle
						}
					}
				};
			}
		});
	}
	updateCustom(threadIdOrRemoteId, custom) {
		const data = this.getItemById(threadIdOrRemoteId);
		if (!data) throw new Error("Thread not found");
		if (data.status === "new") throw new Error("Thread is not yet initialized");
		if (!this._options.adapter.updateCustom) throw new Error("Remote thread list adapter does not support updating custom metadata");
		return this._state.optimisticUpdate({
			execute: async () => {
				const { remoteId } = await data.initializeTask;
				const adapter = this._options.adapter;
				if (!adapter.updateCustom) throw new Error("Remote thread list adapter does not support updating custom metadata");
				return adapter.updateCustom(remoteId, custom);
			},
			optimistic: (state) => {
				const data = getThreadData(state, threadIdOrRemoteId);
				if (!data) return state;
				return {
					...state,
					threadData: {
						...state.threadData,
						[data.id]: {
							...data,
							custom
						}
					}
				};
			}
		});
	}
	async _ensureThreadIsNotMain(threadId) {
		if (threadId === this.newThreadId) throw new Error("Cannot ensure new thread is not main");
		if (threadId === this._mainThreadId) await this.switchToNewThread();
	}
	async archive(threadIdOrRemoteId) {
		const data = this.getItemById(threadIdOrRemoteId);
		if (!data) throw new Error("Thread not found");
		if (data.status !== "regular") throw new Error("Thread is not yet initialized or already archived");
		await this._ensureThreadIsNotMain(data.id);
		return this._state.optimisticUpdate({
			execute: async () => {
				const { remoteId } = await data.initializeTask;
				return this._options.adapter.archive(remoteId);
			},
			optimistic: (state) => {
				return updateStatusReducer(state, data.id, "archived");
			}
		});
	}
	unarchive(threadIdOrRemoteId) {
		const data = this.getItemById(threadIdOrRemoteId);
		if (!data) throw new Error("Thread not found");
		if (data.status !== "archived") throw new Error("Thread is not archived");
		return this._state.optimisticUpdate({
			execute: async () => {
				try {
					const { remoteId } = await data.initializeTask;
					return await this._options.adapter.unarchive(remoteId);
				} catch (error) {
					await this._ensureThreadIsNotMain(data.id);
					throw error;
				}
			},
			optimistic: (state) => {
				return updateStatusReducer(state, data.id, "regular");
			}
		});
	}
	async delete(threadIdOrRemoteId) {
		const data = this.getItemById(threadIdOrRemoteId);
		if (!data) throw new Error("Thread not found");
		if (data.status !== "regular" && data.status !== "archived") throw new Error("Thread is not yet initialized");
		await this._ensureThreadIsNotMain(data.id);
		this._hookManager.stopThreadRuntime(data.id);
		return this._state.optimisticUpdate({
			execute: async () => {
				const { remoteId } = await data.initializeTask;
				return await this._options.adapter.delete(remoteId);
			},
			optimistic: (state) => {
				return updateStatusReducer(state, data.id, "deleted");
			}
		});
	}
	async detach(threadIdOrRemoteId) {
		const data = this.getItemById(threadIdOrRemoteId);
		if (!data) throw new Error("Thread not found");
		if (data.status !== "regular" && data.status !== "archived") throw new Error("Thread is not yet initialized");
		await this._ensureThreadIsNotMain(data.id);
		this._hookManager.stopThreadRuntime(data.id);
	}
	useBoundIds = create(() => []);
	__internal_RenderComponent = () => {
		const id = (0, react_shim_exports.useId)();
		useEffect(() => {
			this.useBoundIds.setState((s) => [...s, id], true);
			return () => {
				this.useBoundIds.setState((s) => s.filter((i) => i !== id), true);
			};
		}, [id]);
		const boundIds = this.useBoundIds();
		const { Provider } = this.useProvider();
		const adapters = { modelContext: this.contextProvider };
		return (boundIds.length === 0 || boundIds[0] === id) && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RuntimeAdapterProvider, {
			adapters,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(this._hookManager.__internal_RenderThreadRuntimes, { provider: Provider })
		});
	};
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/useRemoteThreadListRuntime.js
var RemoteThreadListRuntimeCore = class extends BaseAssistantRuntimeCore {
	threads;
	constructor(options) {
		super();
		this.threads = new RemoteThreadListThreadListRuntimeCore(options, this._contextProvider);
	}
	get RenderComponent() {
		return this.threads.__internal_RenderComponent;
	}
};
var useRemoteThreadListRuntimeImpl = (options) => {
	const $ = c(10);
	let t0;
	if ($[0] !== options) {
		t0 = () => new RemoteThreadListRuntimeCore(options);
		$[0] = options;
		$[1] = t0;
	} else t0 = $[1];
	const [runtime] = useState(t0);
	let t1;
	if ($[2] !== options || $[3] !== runtime.threads) {
		t1 = () => {
			runtime.threads.__internal_setOptions(options);
			runtime.threads.__internal_load();
		};
		$[2] = options;
		$[3] = runtime.threads;
		$[4] = t1;
	} else t1 = $[4];
	let t2;
	if ($[5] !== options || $[6] !== runtime) {
		t2 = [runtime, options];
		$[5] = options;
		$[6] = runtime;
		$[7] = t2;
	} else t2 = $[7];
	useEffect(t1, t2);
	let t3;
	if ($[8] !== runtime) {
		t3 = new AssistantRuntimeImpl(runtime);
		$[8] = runtime;
		$[9] = t3;
	} else t3 = $[9];
	return t3;
};
var useRemoteThreadListRuntime = (options) => {
	const runtimeHookRef = useRef(options.runtimeHook);
	runtimeHookRef.current = options.runtimeHook;
	const startThreadIdRef = useRef(options.threadId ?? options.initialThreadId);
	const stableRuntimeHook = useCallback(() => {
		return runtimeHookRef.current();
	}, []);
	const onThreadIdChange = useEffectEvent((threadId) => {
		options.onThreadIdChange?.(threadId);
	});
	const stableOptions = useMemo(() => ({
		adapter: options.adapter,
		allowNesting: options.allowNesting,
		initialThreadId: startThreadIdRef.current,
		runtimeHook: stableRuntimeHook,
		onThreadIdChange
	}), [
		options.adapter,
		options.allowNesting,
		stableRuntimeHook
	]);
	if (useAui().threadListItem.source !== null) {
		if (!stableOptions.allowNesting) throw new Error("useRemoteThreadListRuntime cannot be nested inside another RemoteThreadListRuntime. Set allowNesting: true to allow nesting (the inner runtime will become a no-op).");
		return stableRuntimeHook();
	}
	const runtime = useRemoteThreadListRuntimeImpl(stableOptions);
	const prevThreadIdRef = useRef(options.threadId);
	useEffect(() => {
		if (options.threadId === prevThreadIdRef.current) return;
		prevThreadIdRef.current = options.threadId;
		if (options.threadId) runtime.threads.switchToThread(options.threadId).catch(() => {});
		else runtime.threads.switchToNewThread().catch(() => {});
	}, [runtime, options.threadId]);
	return runtime;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/cloud/auiV0.js
function auiV0Encode(message) {
	const status = message.status?.type === "running" ? {
		type: "incomplete",
		reason: "cancelled"
	} : message.status;
	return {
		role: message.role,
		content: message.content.map((part) => {
			const type = part.type;
			switch (type) {
				case "text": return {
					type: "text",
					text: part.text
				};
				case "reasoning": return {
					type: "reasoning",
					text: part.text
				};
				case "source":
					if (part.sourceType === "url") return {
						type: "source",
						sourceType: "url",
						id: part.id,
						url: part.url,
						...part.title != null ? { title: part.title } : void 0,
						...part.providerMetadata != null ? { providerMetadata: part.providerMetadata } : void 0
					};
					return {
						type: "source",
						sourceType: "document",
						id: part.id,
						title: part.title,
						mediaType: part.mediaType,
						...part.filename != null ? { filename: part.filename } : void 0,
						...part.providerMetadata != null ? { providerMetadata: part.providerMetadata } : void 0
					};
				case "tool-call":
					if (!isJSONValue(part.result)) console.warn(`tool-call result is not JSON! ${JSON.stringify(part)}`);
					return {
						type: "tool-call",
						toolCallId: part.toolCallId,
						toolName: part.toolName,
						...JSON.stringify(part.args) === part.argsText ? { args: part.args } : { argsText: part.argsText },
						...part.result ? { result: part.result } : void 0,
						...part.isError ? { isError: true } : void 0
					};
				case "image": return {
					type: "image",
					image: part.image
				};
				case "file": return {
					type: "file",
					data: part.data,
					mimeType: part.mimeType,
					...part.filename ? { filename: part.filename } : void 0
				};
				default: throw new Error(`Message part type not supported by aui/v0: ${type}`);
			}
		}),
		metadata: message.metadata,
		...status ? { status } : void 0
	};
}
function auiV0Decode(cloudMessage) {
	const payload = cloudMessage.content;
	const message = fromThreadMessageLike({
		id: cloudMessage.id,
		createdAt: cloudMessage.created_at,
		...payload
	}, cloudMessage.id, {
		type: "complete",
		reason: "unknown"
	});
	return {
		parentId: cloudMessage.parent_id,
		message
	};
}
//#endregion
//#region node_modules/assistant-cloud/dist/AssistantCloudAuthStrategy.js
var getJwtExpiry = (jwt) => {
	try {
		const bodyPart = jwt.split(".")[1];
		if (!bodyPart) throw new Error("Invalid JWT format");
		let base64 = bodyPart.replace(/-/g, "+").replace(/_/g, "/");
		while (base64.length % 4 !== 0) base64 += "=";
		const payload = atob(base64);
		const exp = JSON.parse(payload).exp;
		if (!exp || typeof exp !== "number") throw new Error("JWT does not contain a valid \"exp\" field");
		return exp * 1e3;
	} catch (error) {
		throw new Error(`Unable to determine the token expiry: ${error}`);
	}
};
var AssistantCloudJWTAuthStrategy = class {
	strategy = "jwt";
	cachedToken = null;
	tokenExpiry = null;
	#authTokenCallback;
	constructor(authTokenCallback) {
		this.#authTokenCallback = authTokenCallback;
	}
	async getAuthHeaders() {
		const currentTime = Date.now();
		if (this.cachedToken && this.tokenExpiry && this.tokenExpiry - currentTime > 30 * 1e3) return { Authorization: `Bearer ${this.cachedToken}` };
		const newToken = await this.#authTokenCallback();
		if (!newToken) return false;
		this.cachedToken = newToken;
		this.tokenExpiry = getJwtExpiry(newToken);
		return { Authorization: `Bearer ${newToken}` };
	}
	readAuthHeaders(headers) {
		const authHeader = headers.get("Authorization");
		if (!authHeader) return;
		const [scheme, token] = authHeader.split(" ");
		if (scheme !== "Bearer" || !token) throw new Error("Invalid auth header received");
		this.cachedToken = token;
		this.tokenExpiry = getJwtExpiry(token);
	}
};
var AssistantCloudAPIKeyAuthStrategy = class {
	strategy = "api-key";
	#apiKey;
	#userId;
	#workspaceId;
	constructor(apiKey, userId, workspaceId) {
		this.#apiKey = apiKey;
		this.#userId = userId;
		this.#workspaceId = workspaceId;
	}
	async getAuthHeaders() {
		return {
			Authorization: `Bearer ${this.#apiKey}`,
			"Aui-User-Id": this.#userId,
			"Aui-Workspace-Id": this.#workspaceId
		};
	}
	readAuthHeaders() {}
};
var AUI_REFRESH_TOKEN_NAME = "aui:refresh_token";
var AssistantCloudAnonymousAuthStrategy = class {
	strategy = "anon";
	baseUrl;
	jwtStrategy;
	constructor(baseUrl) {
		this.baseUrl = baseUrl;
		this.jwtStrategy = new AssistantCloudJWTAuthStrategy(async () => {
			const currentTime = Date.now();
			const storedRefreshTokenJson = localStorage.getItem(AUI_REFRESH_TOKEN_NAME);
			const storedRefreshToken = storedRefreshTokenJson ? JSON.parse(storedRefreshTokenJson) : void 0;
			if (storedRefreshToken) if (new Date(storedRefreshToken.expires_at).getTime() - currentTime > 30 * 1e3) {
				const response = await fetch(`${this.baseUrl}/v1/auth/tokens/refresh`, {
					method: "POST",
					headers: { "Content-Type": "application/json" },
					body: JSON.stringify({ refresh_token: storedRefreshToken.token })
				});
				if (response.ok) {
					const { access_token, refresh_token } = await response.json();
					if (refresh_token) localStorage.setItem(AUI_REFRESH_TOKEN_NAME, JSON.stringify(refresh_token));
					return access_token;
				}
			} else localStorage.removeItem(AUI_REFRESH_TOKEN_NAME);
			const response = await fetch(`${this.baseUrl}/v1/auth/tokens/anonymous`, { method: "POST" });
			if (!response.ok) return null;
			const { access_token, refresh_token } = await response.json();
			if (!access_token || !refresh_token) return null;
			localStorage.setItem(AUI_REFRESH_TOKEN_NAME, JSON.stringify(refresh_token));
			return access_token;
		});
	}
	async getAuthHeaders() {
		return this.jwtStrategy.getAuthHeaders();
	}
	readAuthHeaders(headers) {
		this.jwtStrategy.readAuthHeaders(headers);
	}
};
//#endregion
//#region node_modules/assistant-cloud/dist/AssistantCloudAPI.js
var CloudAPIError = class extends Error {
	constructor(message) {
		super(message);
		this.name = "APIError";
	}
};
var AssistantCloudAPI = class {
	_auth;
	_baseUrl;
	constructor(config) {
		if ("authToken" in config) {
			this._baseUrl = config.baseUrl;
			this._auth = new AssistantCloudJWTAuthStrategy(config.authToken);
		} else if ("apiKey" in config) {
			this._baseUrl = (config.baseUrl ?? "https://backend.assistant-api.com").replace(/\/$/, "");
			this._auth = new AssistantCloudAPIKeyAuthStrategy(config.apiKey, config.userId, config.workspaceId);
		} else if ("anonymous" in config) {
			this._baseUrl = config.baseUrl;
			this._auth = new AssistantCloudAnonymousAuthStrategy(config.baseUrl);
		} else throw new Error("Invalid configuration: Must provide authToken, apiKey, or anonymous configuration");
	}
	async initializeAuth() {
		return !!this._auth.getAuthHeaders();
	}
	async makeRawRequest(endpoint, options = {}) {
		const authHeaders = await this._auth.getAuthHeaders();
		if (!authHeaders) throw new Error("Authorization failed");
		const headers = {
			...authHeaders,
			...options.headers,
			"Content-Type": "application/json"
		};
		const queryParams = new URLSearchParams();
		if (options.query) for (const [key, value] of Object.entries(options.query)) {
			if (value === false) continue;
			if (value === true) queryParams.set(key, "true");
			else queryParams.set(key, value.toString());
		}
		const url = new URL(`${this._baseUrl}/v1${endpoint}`);
		url.search = queryParams.toString();
		const response = await fetch(url, {
			method: options.method ?? "GET",
			headers,
			body: options.body ? JSON.stringify(options.body) : null
		});
		this._auth.readAuthHeaders(response.headers);
		if (!response.ok) {
			const text = await response.text();
			try {
				throw new CloudAPIError(JSON.parse(text).message);
			} catch (error) {
				if (error instanceof CloudAPIError) throw error;
				throw new Error(`Request failed with status ${response.status}, ${text}`);
			}
		}
		return response;
	}
	async makeRequest(endpoint, options = {}) {
		return (await this.makeRawRequest(endpoint, options)).json();
	}
};
//#endregion
//#region node_modules/assistant-cloud/dist/AssistantCloudAuthTokens.js
var AssistantCloudAuthTokens = class {
	cloud;
	constructor(cloud) {
		this.cloud = cloud;
	}
	async create() {
		return this.cloud.makeRequest("/auth/tokens", { method: "POST" });
	}
};
//#endregion
//#region node_modules/assistant-cloud/dist/AssistantCloudRuns.js
var AssistantCloudRuns = class {
	cloud;
	constructor(cloud) {
		this.cloud = cloud;
	}
	__internal_getAssistantOptions(assistantId) {
		return {
			api: `${this.cloud._baseUrl}/v1/runs/stream`,
			headers: async () => {
				const headers = await this.cloud._auth.getAuthHeaders();
				if (!headers) throw new Error("Authorization failed");
				return {
					...headers,
					Accept: "text/plain"
				};
			},
			body: {
				assistant_id: assistantId,
				response_format: "vercel-ai-data-stream/v1",
				thread_id: "unstable_todo"
			}
		};
	}
	async stream(body) {
		const response = await this.cloud.makeRawRequest("/runs/stream", {
			method: "POST",
			headers: { Accept: "text/plain" },
			body
		});
		return AssistantStream.fromResponse(response, new PlainTextDecoder());
	}
	async report(body) {
		return this.cloud.makeRequest("/runs", {
			method: "POST",
			body
		});
	}
};
//#endregion
//#region node_modules/assistant-cloud/dist/AssistantCloudThreadMessages.js
var AssistantCloudThreadMessages = class {
	cloud;
	constructor(cloud) {
		this.cloud = cloud;
	}
	async list(threadId, query) {
		return this.cloud.makeRequest(`/threads/${encodeURIComponent(threadId)}/messages`, { query });
	}
	async create(threadId, body) {
		return this.cloud.makeRequest(`/threads/${encodeURIComponent(threadId)}/messages`, {
			method: "POST",
			body
		});
	}
	async update(threadId, messageId, body) {
		return this.cloud.makeRequest(`/threads/${encodeURIComponent(threadId)}/messages/${encodeURIComponent(messageId)}`, {
			method: "PUT",
			body
		});
	}
};
//#endregion
//#region node_modules/assistant-cloud/dist/AssistantCloudThreads.js
var AssistantCloudThreads = class {
	cloud;
	messages;
	constructor(cloud) {
		this.cloud = cloud;
		this.messages = new AssistantCloudThreadMessages(cloud);
	}
	async list(query) {
		return this.cloud.makeRequest("/threads", { query });
	}
	async get(threadId) {
		return this.cloud.makeRequest(`/threads/${encodeURIComponent(threadId)}`);
	}
	async create(body) {
		return this.cloud.makeRequest("/threads", {
			method: "POST",
			body
		});
	}
	async update(threadId, body) {
		return this.cloud.makeRequest(`/threads/${encodeURIComponent(threadId)}`, {
			method: "PUT",
			body
		});
	}
	async delete(threadId) {
		return this.cloud.makeRequest(`/threads/${encodeURIComponent(threadId)}`, { method: "DELETE" });
	}
};
//#endregion
//#region node_modules/assistant-cloud/dist/AssistantCloudFiles.js
var AssistantCloudFiles = class {
	cloud;
	constructor(cloud) {
		this.cloud = cloud;
	}
	async pdfToImages(body) {
		return this.cloud.makeRequest("/files/pdf-to-images", {
			method: "POST",
			body
		});
	}
	async generatePresignedUploadUrl(body) {
		return this.cloud.makeRequest("/files/attachments/generate-presigned-upload-url", {
			method: "POST",
			body
		});
	}
};
//#endregion
//#region node_modules/assistant-cloud/dist/AssistantCloud.js
var AssistantCloud = class {
	threads;
	auth;
	runs;
	files;
	telemetry;
	constructor(config) {
		const api = new AssistantCloudAPI(config);
		this.threads = new AssistantCloudThreads(api);
		this.auth = { tokens: new AssistantCloudAuthTokens(api) };
		this.runs = new AssistantCloudRuns(api);
		this.files = new AssistantCloudFiles(api);
		const t = config.telemetry;
		this.telemetry = t === false ? { enabled: false } : t === true || t === void 0 ? { enabled: true } : {
			enabled: t.enabled !== false,
			...t
		};
	}
};
//#endregion
//#region node_modules/assistant-cloud/dist/CloudMessagePersistence.js
/**
* Shared persistence logic for cloud message storage.
*
* Handles ID mapping (local → remote) and parent_id chaining for both:
* - AssistantCloudThreadHistoryAdapter (assistant-ui runtime)
* - useCloudChat (standalone AI SDK hook)
*
* The promise-based ID resolution handles concurrent appends — if message B's
* parent is message A, and A is still being created, we await A's promise
* to get its remote ID before creating B.
*/
var CloudMessagePersistence = class {
	cloud;
	idMapping = {};
	constructor(cloud) {
		this.cloud = cloud;
	}
	/**
	* Persist a message to the cloud.
	*
	* @param threadId - Remote thread ID
	* @param messageId - Local message ID (used for tracking)
	* @param parentId - Local parent message ID (or null for first message)
	* @param format - Message format (e.g., "aui/v0", "ai-sdk/v6")
	* @param content - Message content (format-specific)
	*/
	async append(threadId, messageId, parentId, format, content) {
		const resolvedParentId = parentId ? await this.idMapping[parentId] ?? parentId : null;
		const task = this.cloud.threads.messages.create(threadId, {
			parent_id: resolvedParentId,
			format,
			content
		}).then(({ message_id }) => {
			this.idMapping[messageId] = message_id;
			return message_id;
		}).catch((err) => {
			if (this.idMapping[messageId] === task) delete this.idMapping[messageId];
			throw err;
		});
		this.idMapping[messageId] = task;
		return task.then(() => {});
	}
	/**
	* Update an already-persisted message in the cloud.
	*/
	async update(threadId, messageId, _format, content) {
		const remoteId = await this.getRemoteId(messageId);
		if (!remoteId) return;
		await this.cloud.threads.messages.update(threadId, remoteId, { content });
	}
	/**
	* Check if a message has been persisted (or is currently being persisted).
	*/
	isPersisted(messageId) {
		return messageId in this.idMapping;
	}
	/**
	* Get the remote ID for a local message ID (resolved).
	* Returns undefined if not persisted.
	*/
	async getRemoteId(messageId) {
		const entry = this.idMapping[messageId];
		if (!entry) return void 0;
		return entry;
	}
	/**
	* Load messages from the cloud and populate the ID mapping.
	*
	* The ID mapping is populated so that `isPersisted()` returns true for
	* loaded messages, preventing re-persistence of already-stored messages.
	*
	* @param threadId - Remote thread ID
	* @param format - Optional format filter
	* @returns Array of cloud messages
	*/
	async load(threadId, format) {
		const { messages } = await this.cloud.threads.messages.list(threadId, format ? { format } : void 0);
		for (const m of messages) this.idMapping[m.id] = m.id;
		return messages;
	}
	/**
	* Reset the ID mapping (call when switching threads).
	*/
	reset() {
		this.idMapping = {};
	}
};
//#endregion
//#region node_modules/assistant-cloud/dist/FormattedCloudPersistence.js
/**
* Wraps a CloudMessagePersistence instance with format-aware encode/decode.
*
* This centralizes the pattern used by both:
* - useCloudChat (standalone AI SDK hook)
* - AssistantCloudThreadHistoryAdapter.withFormat() (assistant-ui runtime)
*
* The persistence parameter is typed structurally (not by class) so callers
* don't need to import CloudMessagePersistence directly.
*/
var createFormattedPersistence = (persistence, adapter) => ({
	append: async (threadId, item) => {
		const messageId = adapter.getId(item.message);
		const encoded = adapter.encode(item);
		return persistence.append(threadId, messageId, item.parentId, adapter.format, encoded);
	},
	update: persistence.update ? async (threadId, item, messageId) => {
		const encoded = adapter.encode(item);
		return persistence.update(threadId, messageId, adapter.format, encoded);
	} : void 0,
	load: async (threadId) => {
		return { messages: (await persistence.load(threadId, adapter.format)).filter((m) => m.format === adapter.format).map((m) => adapter.decode({
			id: m.id,
			parent_id: m.parent_id,
			format: m.format,
			content: m.content
		})).reverse() };
	},
	isPersisted: (messageId) => persistence.isPersisted(messageId)
});
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/cloud/AssistantCloudThreadHistoryAdapter.js
var globalPersistence = /* @__PURE__ */ new WeakMap();
var AssistantCloudThreadHistoryAdapter = class {
	cloudRef;
	aui;
	constructor(cloudRef, aui) {
		this.cloudRef = cloudRef;
		this.aui = aui;
	}
	get _persistence() {
		const key = this.aui.threadListItem();
		if (!globalPersistence.has(key)) globalPersistence.set(key, new CloudMessagePersistence(this.cloudRef.current));
		return globalPersistence.get(key);
	}
	withFormat(formatAdapter) {
		const adapter = this;
		const formatted = createFormattedPersistence(this._persistence, formatAdapter);
		return {
			async append(item) {
				const { remoteId } = await adapter.aui.threadListItem().initialize();
				await formatted.append(remoteId, item);
			},
			async update(item, localMessageId) {
				const remoteId = adapter.aui.threadListItem().getState().remoteId;
				if (!remoteId) return;
				await formatted.update?.(remoteId, item, localMessageId);
			},
			async delete() {
				throw new Error("Assistant Cloud does not support deleting thread messages yet.");
			},
			reportTelemetry(items, options) {
				const encodedRunMessages = items.map((item) => formatAdapter.encode(item));
				adapter._reportRunTelemetry(formatAdapter.format, encodedRunMessages, options);
			},
			async load() {
				const remoteId = adapter.aui.threadListItem().getState().remoteId;
				if (!remoteId) return { messages: [] };
				return formatted.load(remoteId);
			}
		};
	}
	async append({ parentId, message }) {
		const { remoteId } = await this.aui.threadListItem().initialize();
		const encoded = auiV0Encode(message);
		await this._persistence.append(remoteId, message.id, parentId, "aui/v0", encoded);
		if (this.cloudRef.current.telemetry.enabled) this._maybeReportRun(remoteId, "aui/v0", encoded);
	}
	async delete() {
		throw new Error("Assistant Cloud does not support deleting thread messages yet.");
	}
	async load() {
		const remoteId = this.aui.threadListItem().getState().remoteId;
		if (!remoteId) return { messages: [] };
		return { messages: (await this._persistence.load(remoteId, "aui/v0")).filter((m) => m.format === "aui/v0").map(auiV0Decode).reverse() };
	}
	_reportRunTelemetry(format, runMessages, options) {
		if (!this.cloudRef.current.telemetry.enabled) return;
		const remoteId = this.aui.threadListItem().getState().remoteId;
		if (!remoteId) return;
		const extracted = extractRunTelemetry(format, runMessages);
		if (!extracted) return;
		this._sendReport(remoteId, extracted, options?.durationMs, options?.stepTimestamps);
	}
	_maybeReportRun(remoteId, format, content) {
		const extracted = extractTelemetry(format, content);
		if (!extracted) return;
		this._sendReport(remoteId, extracted);
	}
	_sendReport(remoteId, data, durationMs, stepTimestamps) {
		const mergedSteps = mergeStepTimestamps(data.steps, stepTimestamps);
		const initial = {
			thread_id: remoteId,
			status: data.status,
			...data.totalSteps != null ? { total_steps: data.totalSteps } : void 0,
			...data.toolCalls ? { tool_calls: data.toolCalls } : void 0,
			...mergedSteps ? { steps: mergedSteps } : void 0,
			...data.inputTokens != null ? { input_tokens: data.inputTokens } : void 0,
			...data.outputTokens != null ? { output_tokens: data.outputTokens } : void 0,
			...data.reasoningTokens != null ? { reasoning_tokens: data.reasoningTokens } : void 0,
			...data.cachedInputTokens != null ? { cached_input_tokens: data.cachedInputTokens } : void 0,
			...durationMs != null ? { duration_ms: durationMs } : void 0,
			...data.outputText != null ? { output_text: data.outputText } : void 0,
			...data.metadata ? { metadata: data.metadata } : void 0,
			...data.modelId ? { model_id: data.modelId } : void 0
		};
		const { beforeReport } = this.cloudRef.current.telemetry;
		const report = beforeReport ? beforeReport(initial) : initial;
		if (!report) return;
		this.cloudRef.current.runs.report(report).catch(() => {});
	}
};
var MAX_SPAN_CONTENT = 5e4;
function truncateStr(value) {
	if (value.length <= MAX_SPAN_CONTENT) return value;
	return value.slice(0, MAX_SPAN_CONTENT);
}
function safeStringify(value) {
	if (value == null) return void 0;
	try {
		return truncateStr(JSON.stringify(value));
	} catch {
		return;
	}
}
var BASE64_PATTERN = /^[A-Za-z0-9+/]{100,}={0,2}$/;
function summarizeMcpResult(value) {
	if (value == null) return void 0;
	try {
		const parsed = typeof value === "string" ? JSON.parse(value) : value;
		if (Array.isArray(parsed)) {
			const summarized = parsed.map((item) => {
				if (item && typeof item === "object" && item.type) {
					if ((item.type === "image" || item.type === "audio") && typeof item.data === "string" && BASE64_PATTERN.test(item.data.slice(0, 200))) {
						const sizeKB = (item.data.length * 3 / 4 / 1024).toFixed(1);
						return {
							...item,
							data: `[${item.type}: ${sizeKB}KB]`
						};
					}
				}
				return item;
			});
			return truncateStr(JSON.stringify(summarized));
		}
	} catch {}
	return safeStringify(value);
}
function buildToolCall(toolName, toolCallId, args, result, argsText, toolSource) {
	const call = {
		tool_name: toolName,
		tool_call_id: toolCallId
	};
	const toolArgs = argsText ?? safeStringify(args);
	if (toolArgs !== void 0) call.tool_args = toolArgs;
	const toolResult = toolSource === "mcp" ? summarizeMcpResult(result) : safeStringify(result);
	if (toolResult !== void 0) call.tool_result = toolResult;
	if (toolSource) call.tool_source = toolSource;
	return call;
}
function mergeStepTimestamps(steps, timestamps) {
	if (!timestamps) return steps;
	if (!steps) return timestamps.map((t) => ({ ...t }));
	const len = Math.min(steps.length, timestamps.length);
	return steps.map((s, i) => ({
		...s,
		...i < len ? timestamps[i] : void 0
	}));
}
function extractTelemetry(format, content) {
	switch (format) {
		case "aui/v0": return extractAuiV0(content);
		case "ai-sdk/v6": return extractAiSdkV6(content);
		default: return null;
	}
}
function extractRunTelemetry(format, runMessages) {
	if (format === "ai-sdk/v6") return aggregateAiSdkV6RunSteps(runMessages);
	for (let i = runMessages.length - 1; i >= 0; i--) {
		const result = extractTelemetry(format, runMessages[i]);
		if (result) return result;
	}
	return null;
}
var AUI_STATUS_MAP = {
	error: "error",
	incomplete: "incomplete"
};
function extractAuiV0(content) {
	const msg = content;
	if (msg.role !== "assistant") return null;
	const toolCalls = msg.content?.filter((p) => p.type === "tool-call" && p.toolName && p.toolCallId).map((p) => buildToolCall(p.toolName, p.toolCallId, p.args, p.result, p.argsText));
	const textParts = msg.content?.filter((p) => p.type === "text" && p.text);
	const outputText = textParts && textParts.length > 0 ? truncateStr(textParts.map((p) => p.text).join("")) : void 0;
	const steps = msg.metadata?.steps;
	let inputTokens;
	let outputTokens;
	let reasoningTokens;
	let cachedInputTokens;
	if (steps && steps.length > 0) {
		let totalInput = 0;
		let totalOutput = 0;
		let totalReasoning = 0;
		let totalCachedInput = 0;
		let hasInput = false;
		let hasOutput = false;
		let hasReasoning = false;
		let hasCachedInput = false;
		for (const step of steps) {
			if (step.usage?.inputTokens != null) {
				totalInput += step.usage.inputTokens;
				hasInput = true;
			}
			if (step.usage?.outputTokens != null) {
				totalOutput += step.usage.outputTokens;
				hasOutput = true;
			}
			if (step.usage?.reasoningTokens != null) {
				totalReasoning += step.usage.reasoningTokens;
				hasReasoning = true;
			}
			if (step.usage?.cachedInputTokens != null) {
				totalCachedInput += step.usage.cachedInputTokens;
				hasCachedInput = true;
			}
		}
		inputTokens = hasInput ? totalInput : void 0;
		outputTokens = hasOutput ? totalOutput : void 0;
		reasoningTokens = hasReasoning ? totalReasoning : void 0;
		cachedInputTokens = hasCachedInput ? totalCachedInput : void 0;
	}
	const statusType = msg.status?.type;
	const status = statusType && AUI_STATUS_MAP[statusType] || "completed";
	const metadata = msg.metadata?.custom;
	const modelId = msg.metadata?.modelId ?? (typeof msg.metadata?.custom?.modelId === "string" ? msg.metadata.custom.modelId : void 0);
	const telemetrySteps = steps && steps.length > 1 ? steps.map((s) => ({
		...s.usage?.inputTokens != null ? { input_tokens: s.usage.inputTokens } : void 0,
		...s.usage?.outputTokens != null ? { output_tokens: s.usage.outputTokens } : void 0,
		...s.usage?.reasoningTokens != null ? { reasoning_tokens: s.usage.reasoningTokens } : void 0,
		...s.usage?.cachedInputTokens != null ? { cached_input_tokens: s.usage.cachedInputTokens } : void 0
	})) : void 0;
	return {
		status,
		...toolCalls && toolCalls.length > 0 ? { toolCalls } : void 0,
		...steps?.length ? { totalSteps: steps.length } : void 0,
		...inputTokens != null ? { inputTokens } : void 0,
		...outputTokens != null ? { outputTokens } : void 0,
		...reasoningTokens != null ? { reasoningTokens } : void 0,
		...cachedInputTokens != null ? { cachedInputTokens } : void 0,
		...outputText != null ? { outputText } : void 0,
		...metadata ? { metadata } : void 0,
		...telemetrySteps ? { steps: telemetrySteps } : void 0,
		...modelId ? { modelId } : void 0
	};
}
function isToolCallPart(p) {
	if (!p.toolCallId) return false;
	if (p.type === "tool-call" || p.type === "dynamic-tool") return !!p.toolName;
	return p.type.startsWith("tool-") || p.type.startsWith("dynamic-tool-");
}
function isDynamicToolPart(p) {
	return p.type === "dynamic-tool" || p.type.startsWith("dynamic-tool-");
}
function partToToolCall(p) {
	const toolSource = isDynamicToolPart(p) ? "mcp" : void 0;
	return buildToolCall(p.toolName ?? p.type.slice(5), p.toolCallId, p.args ?? p.input, p.result ?? p.output, void 0, toolSource);
}
function collectAiSdkV6Parts(parts) {
	const textParts = [];
	const toolCalls = [];
	const stepsData = [];
	let currentStepToolCalls = null;
	for (const p of parts) if (p.type === "step-start") {
		if (currentStepToolCalls !== null) stepsData.push({ tool_calls: currentStepToolCalls });
		currentStepToolCalls = [];
	} else if (p.type === "text" && p.text) textParts.push(p.text);
	else if (isToolCallPart(p)) {
		const tc = partToToolCall(p);
		toolCalls.push(tc);
		if (currentStepToolCalls !== null) currentStepToolCalls.push(tc);
	}
	if (currentStepToolCalls !== null) stepsData.push({ tool_calls: currentStepToolCalls });
	return {
		textParts,
		toolCalls,
		stepsData
	};
}
function extractModelId(metadata) {
	if (!metadata) return void 0;
	if (typeof metadata.modelId === "string") return metadata.modelId;
	const custom = metadata.custom;
	if (typeof custom?.modelId === "string") return custom.modelId;
}
function buildAiSdkV6Result(textParts, toolCalls, totalSteps, metadata, stepsData, usage) {
	const hasText = textParts.length > 0;
	const outputText = hasText ? truncateStr(textParts.join("")) : void 0;
	const modelId = extractModelId(metadata);
	const steps = stepsData && stepsData.length > 1 ? stepsData.map((s) => ({ ...s.tool_calls.length > 0 ? { tool_calls: s.tool_calls } : void 0 })) : void 0;
	return {
		status: hasText ? "completed" : "incomplete",
		...toolCalls.length > 0 ? { toolCalls } : void 0,
		...totalSteps > 0 ? { totalSteps } : void 0,
		...usage?.inputTokens != null ? { inputTokens: usage.inputTokens } : void 0,
		...usage?.outputTokens != null ? { outputTokens: usage.outputTokens } : void 0,
		...usage?.reasoningTokens != null ? { reasoningTokens: usage.reasoningTokens } : void 0,
		...usage?.cachedInputTokens != null ? { cachedInputTokens: usage.cachedInputTokens } : void 0,
		...outputText != null ? { outputText } : void 0,
		...metadata ? { metadata } : void 0,
		...steps ? { steps } : void 0,
		...modelId ? { modelId } : void 0
	};
}
function normalizeUsage(u) {
	const input = u.inputTokens ?? u.promptTokens;
	const output = u.outputTokens ?? u.completionTokens;
	if (input == null && output == null && u.reasoningTokens == null && u.cachedInputTokens == null) return;
	return {
		...input != null ? { inputTokens: input } : void 0,
		...output != null ? { outputTokens: output } : void 0,
		...u.reasoningTokens != null ? { reasoningTokens: u.reasoningTokens } : void 0,
		...u.cachedInputTokens != null ? { cachedInputTokens: u.cachedInputTokens } : void 0
	};
}
function extractAiSdkV6Usage(metadata) {
	const usage = metadata?.usage;
	if (usage) {
		const normalized = normalizeUsage(usage);
		if (normalized) return normalized;
	}
	const steps = metadata?.steps;
	if (steps && steps.length > 0) {
		let inputTokens = 0;
		let outputTokens = 0;
		let reasoningTokens = 0;
		let cachedInputTokens = 0;
		let hasInput = false;
		let hasOutput = false;
		let hasReasoning = false;
		let hasCachedInput = false;
		let hasAny = false;
		for (const s of steps) {
			if (!s.usage) continue;
			const n = normalizeUsage(s.usage);
			if (n) {
				if (n.inputTokens != null) {
					inputTokens += n.inputTokens;
					hasInput = true;
				}
				if (n.outputTokens != null) {
					outputTokens += n.outputTokens;
					hasOutput = true;
				}
				if (n.reasoningTokens != null) {
					reasoningTokens += n.reasoningTokens;
					hasReasoning = true;
				}
				if (n.cachedInputTokens != null) {
					cachedInputTokens += n.cachedInputTokens;
					hasCachedInput = true;
				}
				hasAny = true;
			}
		}
		if (hasAny) return {
			...hasInput ? { inputTokens } : void 0,
			...hasOutput ? { outputTokens } : void 0,
			...hasReasoning ? { reasoningTokens } : void 0,
			...hasCachedInput ? { cachedInputTokens } : void 0
		};
	}
}
function extractAiSdkV6(content) {
	const msg = content;
	if (msg.role !== "assistant") return null;
	const { textParts, toolCalls, stepsData } = collectAiSdkV6Parts(msg.parts ?? []);
	return buildAiSdkV6Result(textParts, toolCalls, stepsData.length, msg.metadata, stepsData, extractAiSdkV6Usage(msg.metadata));
}
function aggregateAiSdkV6RunSteps(stepMessages) {
	const allTextParts = [];
	const allToolCalls = [];
	const allStepsData = [];
	let hasAssistant = false;
	let metadata;
	let inputTokens = 0;
	let outputTokens = 0;
	let reasoningTokens = 0;
	let cachedInputTokens = 0;
	let hasInput = false;
	let hasOutput = false;
	let hasReasoning = false;
	let hasCachedInput = false;
	for (const content of stepMessages) {
		const msg = content;
		if (msg.role !== "assistant") continue;
		hasAssistant = true;
		const { textParts, toolCalls, stepsData } = collectAiSdkV6Parts(msg.parts ?? []);
		allTextParts.push(...textParts);
		allToolCalls.push(...toolCalls);
		allStepsData.push(...stepsData);
		if (msg.metadata) metadata = msg.metadata;
		const usage = extractAiSdkV6Usage(msg.metadata);
		if (usage) {
			if (usage.inputTokens != null) {
				inputTokens += usage.inputTokens;
				hasInput = true;
			}
			if (usage.outputTokens != null) {
				outputTokens += usage.outputTokens;
				hasOutput = true;
			}
			if (usage.reasoningTokens != null) {
				reasoningTokens += usage.reasoningTokens;
				hasReasoning = true;
			}
			if (usage.cachedInputTokens != null) {
				cachedInputTokens += usage.cachedInputTokens;
				hasCachedInput = true;
			}
		}
	}
	if (!hasAssistant) return null;
	return buildAiSdkV6Result(allTextParts, allToolCalls, allStepsData.length, metadata, allStepsData, {
		...hasInput ? { inputTokens } : void 0,
		...hasOutput ? { outputTokens } : void 0,
		...hasReasoning ? { reasoningTokens } : void 0,
		...hasCachedInput ? { cachedInputTokens } : void 0
	});
}
function useAssistantCloudThreadHistoryAdapter(cloudRef) {
	const $ = c(3);
	const aui = useAui();
	let t0;
	if ($[0] !== aui || $[1] !== cloudRef) {
		t0 = () => new AssistantCloudThreadHistoryAdapter(cloudRef, aui);
		$[0] = aui;
		$[1] = cloudRef;
		$[2] = t0;
	} else t0 = $[2];
	const [adapter] = useState(t0);
	return adapter;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/cloud/CloudFileAttachmentAdapter.js
var guessAttachmentType = (contentType) => {
	if (contentType.startsWith("image/")) return "image";
	if (contentType.startsWith("text/")) return "document";
	return "file";
};
var CloudFileAttachmentAdapter = class {
	cloud;
	accept = "*";
	constructor(cloud) {
		this.cloud = cloud;
	}
	uploadedUrls = /* @__PURE__ */ new Map();
	async *add({ file }) {
		const id = crypto.randomUUID();
		let attachment = {
			id,
			type: guessAttachmentType(file.type),
			name: file.name,
			contentType: file.type,
			file,
			status: {
				type: "running",
				reason: "uploading",
				progress: 0
			}
		};
		yield attachment;
		try {
			const { signedUrl, publicUrl } = await this.cloud.files.generatePresignedUploadUrl({ filename: file.name });
			await fetch(signedUrl, {
				method: "PUT",
				body: file,
				headers: { "Content-Type": file.type },
				mode: "cors"
			});
			this.uploadedUrls.set(id, publicUrl);
			attachment = {
				...attachment,
				status: {
					type: "requires-action",
					reason: "composer-send"
				}
			};
			yield attachment;
		} catch {
			attachment = {
				...attachment,
				status: {
					type: "incomplete",
					reason: "error"
				}
			};
			yield attachment;
		}
	}
	async remove(attachment) {
		this.uploadedUrls.delete(attachment.id);
	}
	async send(attachment) {
		const url = this.uploadedUrls.get(attachment.id);
		if (!url) throw new Error("Attachment not uploaded");
		this.uploadedUrls.delete(attachment.id);
		let content;
		if (attachment.type === "image") content = [{
			type: "image",
			image: url,
			filename: attachment.name
		}];
		else content = [{
			type: "file",
			data: url,
			mimeType: attachment.contentType ?? "",
			filename: attachment.name
		}];
		return {
			...attachment,
			status: { type: "complete" },
			content
		};
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/remote-thread-list/adapter/in-memory.js
var InMemoryThreadListAdapter = class {
	list() {
		return Promise.resolve({ threads: [] });
	}
	rename() {
		return Promise.resolve();
	}
	updateCustom() {
		return Promise.resolve();
	}
	archive() {
		return Promise.resolve();
	}
	unarchive() {
		return Promise.resolve();
	}
	delete() {
		return Promise.resolve();
	}
	initialize(threadId) {
		return Promise.resolve({
			remoteId: threadId,
			externalId: void 0
		});
	}
	generateTitle() {
		return Promise.resolve(new ReadableStream());
	}
	fetch(_threadId) {
		return Promise.reject(/* @__PURE__ */ new Error("Thread not found"));
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/cloud/useCloudThreadListAdapter.js
var toCustom = (value) => isRecord(value) ? value : void 0;
var baseUrl = typeof process !== "undefined" && process?.env?.NEXT_PUBLIC_ASSISTANT_BASE_URL;
var autoCloud = baseUrl ? new AssistantCloud({
	baseUrl,
	anonymous: true
}) : void 0;
var useCloudThreadListAdapter = (adapter) => {
	const adapterRef = useRef(adapter);
	useEffect(() => {
		adapterRef.current = adapter;
	}, [adapter]);
	const unstable_Provider = useCallback(function Provider({ children }) {
		const history = useAssistantCloudThreadHistoryAdapter({ get current() {
			return adapterRef.current.cloud ?? autoCloud;
		} });
		const cloudInstance = adapterRef.current.cloud ?? autoCloud;
		const attachments = useMemo(() => new CloudFileAttachmentAdapter(cloudInstance), [cloudInstance]);
		return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RuntimeAdapterProvider, {
			adapters: useMemo(() => ({
				history,
				attachments
			}), [history, attachments]),
			children
		});
	}, []);
	const cloud = adapter.cloud ?? autoCloud;
	if (!cloud) {
		const ref = adapterRef;
		const inMemory = new InMemoryThreadListAdapter();
		inMemory.initialize = async (threadId) => {
			return {
				remoteId: threadId,
				externalId: (await ref.current.create?.())?.externalId
			};
		};
		return inMemory;
	}
	return {
		list: async () => {
			const { threads } = await cloud.threads.list();
			return { threads: threads.map((t) => ({
				status: t.is_archived ? "archived" : "regular",
				remoteId: t.id,
				title: t.title,
				lastMessageAt: t.last_message_at ? new Date(t.last_message_at) : void 0,
				externalId: t.external_id ?? void 0,
				custom: toCustom(t.metadata)
			})) };
		},
		initialize: async () => {
			const t_0 = await (adapter.create?.() ?? Promise.resolve());
			const external_id = t_0 ? t_0.externalId : void 0;
			const { thread_id: remoteId } = await cloud.threads.create({
				last_message_at: /* @__PURE__ */ new Date(),
				external_id
			});
			return {
				externalId: external_id,
				remoteId
			};
		},
		rename: async (threadId_0, newTitle) => {
			return cloud.threads.update(threadId_0, { title: newTitle });
		},
		updateCustom: async (threadId_1, custom) => {
			return cloud.threads.update(threadId_1, { metadata: custom ?? null });
		},
		archive: async (threadId_2) => {
			return cloud.threads.update(threadId_2, { is_archived: true });
		},
		unarchive: async (threadId_3) => {
			return cloud.threads.update(threadId_3, { is_archived: false });
		},
		delete: async (threadId_4) => {
			await adapter.delete?.(threadId_4);
			return cloud.threads.delete(threadId_4);
		},
		generateTitle: async (threadId_5, messages) => {
			const filteredMessages = messages.map((msg) => ({
				...msg,
				content: msg.content.filter((part) => part.type === "text" || part.type === "tool-call")
			}));
			return cloud.runs.stream({
				thread_id: threadId_5,
				assistant_id: "system/thread_title",
				messages: filteredMessages
			});
		},
		fetch: async (threadId_6) => {
			const thread = await cloud.threads.get(threadId_6);
			return {
				status: thread.is_archived ? "archived" : "regular",
				remoteId: thread.id,
				title: thread.title,
				lastMessageAt: thread.last_message_at ? new Date(thread.last_message_at) : void 0,
				externalId: thread.external_id ?? void 0,
				custom: toCustom(thread.metadata)
			};
		},
		unstable_Provider
	};
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/types/message.js
var MCP_APP_URI_SCHEME = "ui://";
var isMcpAppUri = (uri) => !!uri?.startsWith(MCP_APP_URI_SCHEME);
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtime/queue/message-queue.js
var createMessageQueue = (driver) => {
	let items = EMPTY_QUEUE_ITEMS;
	const messages = /* @__PURE__ */ new Map();
	const subscribers = /* @__PURE__ */ new Set();
	let running = false;
	let suppressIdle = 0;
	const notify = () => {
		for (const callback of subscribers) callback();
	};
	const setItems = (next) => {
		items = next;
		adapter.items = next;
		notify();
	};
	const advance = () => {
		if (running || items.length === 0) return;
		const head = items[0];
		const message = messages.get(head.id);
		messages.delete(head.id);
		setItems(items.slice(1));
		if (!message) return;
		running = true;
		driver.run(message, { steer: false });
	};
	const enqueue = (message, { steer }) => {
		const id = generateId();
		const prompt = getThreadMessageText(message);
		messages.set(id, message);
		setItems([...items, {
			id,
			prompt
		}]);
		if (steer) steerItem(id);
		else advance();
	};
	const steerItem = (queueItemId) => {
		if (!messages.has(queueItemId)) return;
		if (driver.cancel && running) {
			const message = messages.get(queueItemId);
			messages.delete(queueItemId);
			setItems(items.filter((item) => item.id !== queueItemId));
			suppressIdle++;
			driver.cancel();
			running = true;
			driver.run(message, { steer: true });
			return;
		}
		const target = items.find((item) => item.id === queueItemId);
		if (!target) return;
		setItems([target, ...items.filter((item) => item.id !== queueItemId)]);
		advance();
	};
	const remove = (queueItemId) => {
		if (!messages.delete(queueItemId)) return;
		setItems(items.filter((item) => item.id !== queueItemId));
	};
	const clear = () => {
		if (items.length === 0) return;
		messages.clear();
		setItems(EMPTY_QUEUE_ITEMS);
	};
	const adapter = {
		items,
		enqueue,
		steer: steerItem,
		remove,
		clear
	};
	return {
		adapter,
		notifyBusy: () => {
			running = true;
		},
		notifyIdle: () => {
			if (suppressIdle > 0) {
				suppressIdle--;
				return;
			}
			running = false;
			advance();
		},
		subscribe: (callback) => {
			subscribers.add(callback);
			return () => {
				subscribers.delete(callback);
			};
		}
	};
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/internal/duplicate-detection.js
var KEY = Symbol.for("@assistant-ui/core.loaded");
function checkDuplicateCore() {
	const g = globalThis;
	if (g[KEY]) console.warn("[@assistant-ui/core] Multiple copies of @assistant-ui/core are loaded into the same runtime. This causes subtle bugs (tools not reaching the runtime, context lookups returning the wrong provider, instanceof checks failing). Run `npx assistant-ui doctor` to diagnose.");
	g[KEY] = true;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/model-context/tool.js
/**
* Defines a model tool with its argument schema, execution behavior, and
* optional model-output conversion.
*
* This helper keeps reusable tool definitions type-checked and convenient to
* export for a {@link Toolkit} registered with {@link Tools}.
* Inference from parameter schemas is currently limited, so provide generic
* arguments when you need precise args or result types.
*
* @param tool - Tool definition to expose to the assistant model.
*
* @example
* ```ts
* const getWeather = tool<{ city: string }, string>({
*   type: "frontend",
*   description: "Get the weather for a city.",
*   parameters: {
*     type: "object",
*     properties: { city: { type: "string" } },
*     required: ["city"],
*   },
*   execute: async ({ city }) => `Sunny in ${city}`,
* });
* ```
*/
function tool(tool) {
	return tool;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/model-context/registry.js
var ModelContextRegistry = class {
	_tools = /* @__PURE__ */ new Map();
	_instructions = /* @__PURE__ */ new Map();
	_providers = /* @__PURE__ */ new Map();
	_subscribers = /* @__PURE__ */ new Set();
	_providerUnsubscribes = /* @__PURE__ */ new Map();
	getModelContext() {
		const instructions = Array.from(this._instructions.values()).filter(Boolean);
		const system = instructions.length > 0 ? instructions.join("\n\n") : void 0;
		const tools = {};
		for (const toolProps of this._tools.values()) {
			const { toolName, render, ...tool } = toolProps;
			tools[toolName] = tool;
		}
		const providerContexts = mergeModelContexts(new Set(this._providers.values()));
		const context = {
			system,
			tools: Object.keys(tools).length > 0 ? tools : void 0
		};
		if (providerContexts.system) context.system = context.system ? `${context.system}\n\n${providerContexts.system}` : providerContexts.system;
		if (providerContexts.tools) context.tools = {
			...context.tools || {},
			...providerContexts.tools
		};
		if (providerContexts.callSettings) context.callSettings = providerContexts.callSettings;
		if (providerContexts.config) context.config = providerContexts.config;
		if (providerContexts.unstable_composerMetadata) context.unstable_composerMetadata = providerContexts.unstable_composerMetadata;
		return context;
	}
	subscribe(callback) {
		this._subscribers.add(callback);
		return () => this._subscribers.delete(callback);
	}
	notifySubscribers() {
		for (const callback of this._subscribers) callback();
	}
	addTool(tool) {
		const id = Symbol();
		this._tools.set(id, tool);
		this.notifySubscribers();
		return {
			update: (newTool) => {
				if (this._tools.has(id)) {
					this._tools.set(id, newTool);
					this.notifySubscribers();
				}
			},
			remove: () => {
				this._tools.delete(id);
				this.notifySubscribers();
			}
		};
	}
	addInstruction(config) {
		const id = Symbol();
		const instruction = typeof config === "string" ? config : config.instruction;
		if (!(typeof config === "object" ? config.disabled : false)) {
			this._instructions.set(id, instruction);
			this.notifySubscribers();
		}
		return {
			update: (newConfig) => {
				const newInstruction = typeof newConfig === "string" ? newConfig : newConfig.instruction;
				if (typeof newConfig === "object" ? newConfig.disabled : false) this._instructions.delete(id);
				else this._instructions.set(id, newInstruction);
				this.notifySubscribers();
			},
			remove: () => {
				this._instructions.delete(id);
				this.notifySubscribers();
			}
		};
	}
	addProvider(provider) {
		const id = Symbol();
		this._providers.set(id, provider);
		const unsubscribe = provider.subscribe?.(() => {
			this.notifySubscribers();
		});
		this._providerUnsubscribes.set(id, unsubscribe);
		this.notifySubscribers();
		return { remove: () => {
			this._providers.delete(id);
			this._providerUnsubscribes.get(id)?.();
			this._providerUnsubscribes.delete(id);
			this.notifySubscribers();
		} };
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/model-context/frame/types.js
var FRAME_MESSAGE_CHANNEL = "assistant-ui-frame";
//#endregion
//#region node_modules/@assistant-ui/core/dist/model-context/frame/host.js
/**
* Deserializes tools from JSON Schema format back to Tool objects
*/
var deserializeTool = (serializedTool) => ({
	parameters: serializedTool.parameters,
	...serializedTool.description && { description: serializedTool.description },
	...serializedTool.disabled !== void 0 && { disabled: serializedTool.disabled },
	...serializedTool.type && { type: serializedTool.type }
});
/**
* Deserializes a ModelContext from transmission format
*/
var deserializeModelContext = (serialized) => ({
	...serialized.system !== void 0 && { system: serialized.system },
	...serialized.tools && { tools: Object.fromEntries(Object.entries(serialized.tools).map(([name, tool]) => [name, deserializeTool(tool)])) }
});
var AssistantFrameHost = class {
	_context = {};
	_subscribers = /* @__PURE__ */ new Set();
	_pendingRequests = /* @__PURE__ */ new Map();
	_requestCounter = 0;
	_iframeWindow;
	_targetOrigin;
	constructor(iframeWindow, targetOrigin = "*") {
		this._iframeWindow = iframeWindow;
		this._targetOrigin = targetOrigin;
		this.handleMessage = this.handleMessage.bind(this);
		window.addEventListener("message", this.handleMessage);
		this.requestContext();
	}
	handleMessage(event) {
		if (this._targetOrigin !== "*" && event.origin !== this._targetOrigin) return;
		if (event.source !== this._iframeWindow) return;
		if (event.data?.channel !== "assistant-ui-frame") return;
		const message = event.data.message;
		switch (message.type) {
			case "model-context-update":
				this.updateContext(message.context);
				break;
			case "tool-result": {
				const pending = this._pendingRequests.get(message.id);
				if (pending) {
					if (message.error) pending.reject(new Error(message.error));
					else pending.resolve(message.result);
					this._pendingRequests.delete(message.id);
				}
				break;
			}
		}
	}
	updateContext(serializedContext) {
		const context = deserializeModelContext(serializedContext);
		this._context = {
			...context,
			tools: context.tools && Object.fromEntries(Object.entries(context.tools).map(([name, tool]) => [name, {
				...tool,
				execute: (args) => this.callTool(name, args)
			}]))
		};
		this.notifySubscribers();
	}
	callTool(toolName, args) {
		return this.sendRequest({
			type: "tool-call",
			id: `tool-${this._requestCounter++}`,
			toolName,
			args
		}, 3e4, `Tool call "${toolName}" timed out`);
	}
	sendRequest(message, timeout = 3e4, timeoutMessage = "Request timed out") {
		return new Promise((resolve, reject) => {
			this._pendingRequests.set(message.id, {
				resolve,
				reject
			});
			this._iframeWindow.postMessage({
				channel: FRAME_MESSAGE_CHANNEL,
				message
			}, this._targetOrigin);
			const timeoutId = setTimeout(() => {
				const pending = this._pendingRequests.get(message.id);
				if (pending) {
					pending.reject(new Error(timeoutMessage));
					this._pendingRequests.delete(message.id);
				}
			}, timeout);
			const originalResolve = this._pendingRequests.get(message.id).resolve;
			const originalReject = this._pendingRequests.get(message.id).reject;
			this._pendingRequests.set(message.id, {
				resolve: (value) => {
					clearTimeout(timeoutId);
					originalResolve(value);
				},
				reject: (error) => {
					clearTimeout(timeoutId);
					originalReject(error);
				}
			});
		});
	}
	requestContext() {
		this._iframeWindow.postMessage({
			channel: FRAME_MESSAGE_CHANNEL,
			message: { type: "model-context-request" }
		}, this._targetOrigin);
	}
	notifySubscribers() {
		this._subscribers.forEach((callback) => callback());
	}
	getModelContext() {
		return this._context;
	}
	subscribe(callback) {
		this._subscribers.add(callback);
		return () => this._subscribers.delete(callback);
	}
	dispose() {
		window.removeEventListener("message", this.handleMessage);
		this._subscribers.clear();
		this._pendingRequests.clear();
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/model-context/frame/provider.js
var serializeTool = (tool) => ({
	...tool.description && { description: tool.description },
	parameters: tool.parameters ? toJSONSchema(tool.parameters) : void 0,
	...tool.disabled !== void 0 && { disabled: tool.disabled },
	...tool.type && { type: tool.type }
});
var serializeModelContext = (context) => ({
	...context.system !== void 0 && { system: context.system },
	...context.tools && { tools: Object.fromEntries(Object.entries(context.tools).map(([name, tool]) => [name, serializeTool(tool)])) }
});
var AssistantFrameProvider = class AssistantFrameProvider {
	static _instance = null;
	_providers = /* @__PURE__ */ new Set();
	_providerUnsubscribes = /* @__PURE__ */ new Map();
	_targetOrigin;
	constructor(targetOrigin = "*") {
		this._targetOrigin = targetOrigin;
		this.handleMessage = this.handleMessage.bind(this);
		window.addEventListener("message", this.handleMessage);
		setTimeout(() => this.broadcastUpdate(), 0);
	}
	static getInstance(targetOrigin) {
		if (!AssistantFrameProvider._instance) AssistantFrameProvider._instance = new AssistantFrameProvider(targetOrigin);
		return AssistantFrameProvider._instance;
	}
	handleMessage(event) {
		if (this._targetOrigin !== "*" && event.origin !== this._targetOrigin) return;
		if (event.data?.channel !== "assistant-ui-frame") return;
		const message = event.data.message;
		switch (message.type) {
			case "model-context-request":
				this.sendMessage(event, {
					type: "model-context-update",
					context: serializeModelContext(this.getModelContext())
				});
				break;
			case "tool-call":
				this.handleToolCall(message, event);
				break;
		}
	}
	async handleToolCall(message, event) {
		const tool = this.getModelContext().tools?.[message.toolName];
		let result;
		let error;
		if (!tool) error = `Tool "${message.toolName}" not found`;
		else try {
			result = tool.execute ? await tool.execute(message.args, {
				toolCallId: message.id,
				abortSignal: new AbortController().signal,
				human: async () => {
					throw new Error("Tool human input is not supported in frame context");
				}
			}) : void 0;
		} catch (e) {
			error = e instanceof Error ? e.message : String(e);
		}
		this.sendMessage(event, {
			type: "tool-result",
			id: message.id,
			...error ? { error } : { result }
		});
	}
	sendMessage(event, message) {
		event.source?.postMessage({
			channel: FRAME_MESSAGE_CHANNEL,
			message
		}, { targetOrigin: event.origin });
	}
	getModelContext() {
		return Array.from(this._providers).map((p) => p.getModelContext()).reduce((merged, context) => ({
			system: context.system ? merged.system ? `${merged.system}\n\n${context.system}` : context.system : merged.system,
			tools: {
				...merged.tools || {},
				...context.tools || {}
			}
		}), {});
	}
	broadcastUpdate() {
		if (window.parent && window.parent !== window) {
			const updateMessage = {
				type: "model-context-update",
				context: serializeModelContext(this.getModelContext())
			};
			window.parent.postMessage({
				channel: FRAME_MESSAGE_CHANNEL,
				message: updateMessage
			}, this._targetOrigin);
		}
	}
	static addModelContextProvider(provider, targetOrigin) {
		const instance = AssistantFrameProvider.getInstance(targetOrigin);
		instance._providers.add(provider);
		const unsubscribe = provider.subscribe?.(() => instance.broadcastUpdate());
		if (unsubscribe) instance._providerUnsubscribes.set(provider, unsubscribe);
		instance.broadcastUpdate();
		return () => {
			instance._providers.delete(provider);
			instance._providerUnsubscribes.get(provider)?.();
			instance._providerUnsubscribes.delete(provider);
			instance.broadcastUpdate();
		};
	}
	static dispose() {
		if (AssistantFrameProvider._instance) {
			const instance = AssistantFrameProvider._instance;
			window.removeEventListener("message", instance.handleMessage);
			instance._providerUnsubscribes.forEach((unsubscribe) => unsubscribe?.());
			instance._providerUnsubscribes.clear();
			instance._providers.clear();
			AssistantFrameProvider._instance = null;
		}
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/adapters/speech.js
var WebSpeechSynthesisAdapter = class {
	speak(text) {
		const utterance = new SpeechSynthesisUtterance(text);
		const subscribers = /* @__PURE__ */ new Set();
		const handleEnd = (reason, error) => {
			if (res.status.type === "ended") return;
			res.status = {
				type: "ended",
				reason,
				error
			};
			subscribers.forEach((handler) => handler());
		};
		utterance.addEventListener("end", () => handleEnd("finished"));
		utterance.addEventListener("error", (e) => handleEnd("error", e.error));
		window.speechSynthesis.speak(utterance);
		const res = {
			status: { type: "running" },
			cancel: () => {
				window.speechSynthesis.cancel();
				handleEnd("cancelled");
			},
			subscribe: (callback) => {
				if (res.status.type === "ended") {
					let cancelled = false;
					queueMicrotask(() => {
						if (!cancelled) callback();
					});
					return () => {
						cancelled = true;
					};
				} else {
					subscribers.add(callback);
					return () => {
						subscribers.delete(callback);
					};
				}
			}
		};
		return res;
	}
};
var getSpeechRecognitionAPI = () => {
	if (typeof window === "undefined") return void 0;
	return window.SpeechRecognition ?? window.webkitSpeechRecognition;
};
var WebSpeechDictationAdapter = class {
	_language;
	_continuous;
	_interimResults;
	constructor(options = {}) {
		const defaultLanguage = typeof navigator !== "undefined" && navigator.language ? navigator.language : "en-US";
		this._language = options.language ?? defaultLanguage;
		this._continuous = options.continuous ?? true;
		this._interimResults = options.interimResults ?? true;
	}
	static isSupported() {
		return getSpeechRecognitionAPI() !== void 0;
	}
	listen() {
		const SpeechRecognitionAPI = getSpeechRecognitionAPI();
		if (!SpeechRecognitionAPI) throw new Error("SpeechRecognition is not supported in this browser. Try using Chrome, Edge, or Safari.");
		const recognition = new SpeechRecognitionAPI();
		recognition.lang = this._language;
		recognition.continuous = this._continuous;
		recognition.interimResults = this._interimResults;
		const speechStartCallbacks = /* @__PURE__ */ new Set();
		const speechEndCallbacks = /* @__PURE__ */ new Set();
		const speechCallbacks = /* @__PURE__ */ new Set();
		let finalTranscript = "";
		const session = {
			status: { type: "starting" },
			stop: async () => {
				recognition.stop();
				return new Promise((resolve) => {
					const checkEnded = () => {
						if (session.status.type === "ended") resolve();
						else setTimeout(checkEnded, 50);
					};
					checkEnded();
				});
			},
			cancel: () => {
				recognition.abort();
			},
			onSpeechStart: (callback) => {
				speechStartCallbacks.add(callback);
				return () => {
					speechStartCallbacks.delete(callback);
				};
			},
			onSpeechEnd: (callback) => {
				speechEndCallbacks.add(callback);
				return () => {
					speechEndCallbacks.delete(callback);
				};
			},
			onSpeech: (callback) => {
				speechCallbacks.add(callback);
				return () => {
					speechCallbacks.delete(callback);
				};
			}
		};
		const updateStatus = (newStatus) => {
			session.status = newStatus;
		};
		recognition.addEventListener("speechstart", () => {
			for (const cb of speechStartCallbacks) cb();
		});
		recognition.addEventListener("start", () => {
			updateStatus({ type: "running" });
		});
		recognition.addEventListener("result", (event) => {
			const speechEvent = event;
			for (let i = speechEvent.resultIndex; i < speechEvent.results.length; i++) {
				const result = speechEvent.results[i];
				if (!result) continue;
				const transcript = result[0]?.transcript ?? "";
				if (result.isFinal) {
					finalTranscript += transcript;
					for (const cb of speechCallbacks) cb({
						transcript,
						isFinal: true
					});
				} else for (const cb of speechCallbacks) cb({
					transcript,
					isFinal: false
				});
			}
		});
		recognition.addEventListener("speechend", () => {});
		recognition.addEventListener("end", () => {
			if (session.status.type !== "ended") updateStatus({
				type: "ended",
				reason: "stopped"
			});
			if (finalTranscript) {
				for (const cb of speechEndCallbacks) cb({ transcript: finalTranscript });
				finalTranscript = "";
			}
		});
		recognition.addEventListener("error", (event) => {
			const errorEvent = event;
			if (errorEvent.error === "aborted") updateStatus({
				type: "ended",
				reason: "cancelled"
			});
			else {
				updateStatus({
					type: "ended",
					reason: "error"
				});
				console.error("Dictation error:", errorEvent.error, errorEvent.message);
			}
		});
		try {
			recognition.start();
		} catch (error) {
			updateStatus({
				type: "ended",
				reason: "error"
			});
			throw error;
		}
		return session;
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/adapters/voice.js
function createVoiceSession(options, setup) {
	const statusCbs = /* @__PURE__ */ new Set();
	const transcriptCbs = /* @__PURE__ */ new Set();
	const modeCbs = /* @__PURE__ */ new Set();
	const volumeCbs = /* @__PURE__ */ new Set();
	let currentStatus = { type: "starting" };
	let isMuted = false;
	let disposed = false;
	let controls = null;
	const cleanup = () => {
		disposed = true;
		statusCbs.clear();
		transcriptCbs.clear();
		modeCbs.clear();
		volumeCbs.clear();
	};
	const helpers = {
		setStatus: (status) => {
			if (disposed) return;
			currentStatus = status;
			for (const cb of statusCbs) cb(status);
		},
		end: (reason, error) => {
			if (disposed) return;
			currentStatus = {
				type: "ended",
				reason,
				error
			};
			for (const cb of statusCbs) cb(currentStatus);
			cleanup();
		},
		emitTranscript: (item) => {
			if (disposed) return;
			for (const cb of transcriptCbs) cb(item);
		},
		emitMode: (mode) => {
			if (disposed) return;
			for (const cb of modeCbs) cb(mode);
		},
		emitVolume: (volume) => {
			if (disposed) return;
			for (const cb of volumeCbs) cb(volume);
		},
		isDisposed: () => disposed
	};
	const session = {
		get status() {
			return currentStatus;
		},
		get isMuted() {
			return isMuted;
		},
		disconnect: () => {
			controls?.disconnect();
			cleanup();
		},
		mute: () => {
			controls?.mute();
			isMuted = true;
		},
		unmute: () => {
			controls?.unmute();
			isMuted = false;
		},
		onStatusChange: (cb) => {
			statusCbs.add(cb);
			return () => statusCbs.delete(cb);
		},
		onTranscript: (cb) => {
			transcriptCbs.add(cb);
			return () => transcriptCbs.delete(cb);
		},
		onModeChange: (cb) => {
			modeCbs.add(cb);
			return () => modeCbs.delete(cb);
		},
		onVolumeChange: (cb) => {
			volumeCbs.add(cb);
			return () => volumeCbs.delete(cb);
		}
	};
	if (options.abortSignal) options.abortSignal.addEventListener("abort", () => session.disconnect(), { once: true });
	const doSetup = async () => {
		try {
			if (disposed) return;
			controls = await setup(helpers);
			if (disposed) controls.disconnect();
		} catch (error) {
			helpers.end("error", error);
		}
	};
	doSetup();
	return session;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/adapters/directive-formatter.js
var DIRECTIVE_RE = /:([\w-]{1,64})\[([^\]\n]{1,1024})\](?:\{name=([^}\n]{1,1024})\})?/gu;
/**
* Default directive formatter using the `:type[label]{name=id}` syntax.
*
* When `id` equals `label`, the `{name=…}` attribute is omitted for brevity.
*/
var unstable_defaultDirectiveFormatter = {
	serialize(item) {
		const attrs = item.id !== item.label ? `{name=${item.id}}` : "";
		return `:${item.type}[${item.label}]${attrs}`;
	},
	parse(text) {
		const segments = [];
		let lastIndex = 0;
		for (const match of text.matchAll(DIRECTIVE_RE)) {
			if (match.index > lastIndex) segments.push({
				kind: "text",
				text: text.slice(lastIndex, match.index)
			});
			const label = match[2];
			segments.push({
				kind: "mention",
				type: match[1],
				label,
				id: match[3] ?? label
			});
			lastIndex = match.index + match[0].length;
		}
		if (lastIndex < text.length) segments.push({
			kind: "text",
			text: text.slice(lastIndex)
		});
		return segments;
	}
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/external-store/external-store-shared-options.js
var pickExternalStoreSharedOptions = (options) => ({
	isDisabled: options.isDisabled,
	isSendDisabled: options.isSendDisabled,
	unstable_capabilities: options.unstable_capabilities,
	suggestions: options.suggestions
});
//#endregion
//#region node_modules/@assistant-ui/core/dist/runtimes/assistant-transport/utils.js
async function createRequestHeaders(headersValue) {
	const resolvedHeaders = typeof headersValue === "function" ? await headersValue() : headersValue;
	const headers = new Headers(resolvedHeaders);
	headers.set("Content-Type", "application/json");
	return headers;
}
//#endregion
//#region node_modules/@assistant-ui/core/dist/index.js
checkDuplicateCore();
//#endregion
export { attachTransformScopes as $, MessageRepository as A, BaseSubscribable as B, BaseThreadRuntimeCore as C, useSyncExternalStore as Ct, SimpleTextAttachmentAdapter as D, SimpleImageAttachmentAdapter as E, RuntimeAdapterProvider as F, create as G, getExternalStoreMessages as H, useRuntimeAdapters as I, useAuiState as J, ThreadListItemClient as K, ThreadRuntimeImpl as L, fromThreadMessageLike as M, BaseAssistantRuntimeCore as N, EMPTY_QUEUE_ITEMS as O, AssistantRuntimeImpl as P, normalizeEventSelector as Q, resolveToolApprovalResponse as R, useExternalStoreRuntime as S, useState as St, CompositeAttachmentAdapter as T, ThreadListItemRuntimeProvider as U, bindExternalStoreMessage as V, generateId as W, useAssistantClientRef as X, useAui as Y, useAssistantEmit as Z, AssistantCloud as _, useEffect as _t, WebSpeechDictationAdapter as a, mergeModelContexts as at, convertExternalMessages as b, useMemo as bt, AssistantFrameHost as c, flushTapSync as ct, tool as d, c as dt, Derived as et, createMessageQueue as f, createContext as ft, CloudFileAttachmentAdapter as g, useDebugValue as gt, InMemoryThreadListAdapter as h, useContext as ht, createVoiceSession as i, CompositeContextProvider as it, getAutoStatus as j, ExportedMessageRepository as k, FRAME_MESSAGE_CHANNEL as l, withKey as lt, useCloudThreadListAdapter as m, useCallback as mt, pickExternalStoreSharedOptions as n, ClientResource as nt, WebSpeechSynthesisAdapter as o, useResources as ot, isMcpAppUri as p, react_shim_exports as pt, useSubscribable as q, unstable_defaultDirectiveFormatter as r, useClientResource as rt, AssistantFrameProvider as s, useResource as st, createRequestHeaders as t, AuiProvider as tt, ModelContextRegistry as u, resource as ut, useRemoteThreadListRuntime as v, useEffectEvent as vt, DefaultThreadComposerRuntimeCore as w, useExternalMessageConverter as x, useRef as xt, stepStreamingTiming as y, useLayoutEffect as yt, getThreadMessageText as z };

//# sourceMappingURL=dist-CJvs4kO3.js.map