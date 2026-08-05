import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { t as require_jsx_runtime } from "/node_modules/.vite/deps/react_jsx-runtime.js?v=1c84469f";
import { S as filterOutHeadlessToolInterrupts, a as videoProjection, b as applyHeadlessToolResumeCommand, c as extensionProjection, d as messagesProjection, f as StreamController, i as imagesProjection, l as valuesProjection, m as resolveClientApiUrl, n as audioProjection, o as acquireChannelEffect, p as Client, r as filesProjection, s as channelProjection, u as toolCallsProjection, w as flushPendingHeadlessToolInterrupts } from "/node_modules/.vite/deps/dist-BLW_641Z.js?v=0cbe1635";
//#region node_modules/@langchain/react/dist/use-stream.js
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
/**
* Private field on the hook return that carries the
* {@link StreamController} reference. Selector hooks (`useMessages`,
* `useToolCalls`, …) read this to reach the shared
* {@link ChannelRegistry}. Typed as a symbol-keyed field to discourage
* end-user access — use the selector hooks instead.
*
* Exported as a unique symbol so type narrowing works across
* `useMessages(stream, target)` call sites.
*/
var STREAM_CONTROLLER = Symbol.for("@langchain/react/controller");
/**
* React binding for the v2-native stream runtime.
*
* `useStream` exposes three always-on projections
* (`values` / `messages` / `toolCalls`) at the thread root plus
* cheap discovery maps for subagents / subgraphs. Scoped views of
* subagents, subgraphs, or any namespaced projection are surfaced via
* the companion selector hooks:
*
* ```tsx
* const stream = useStream({ assistantId: "deep-agent" });
*
* // Root messages — always on, already class instances.
* stream.messages.map((m) => <Bubble key={m.id} msg={m} />);
*
* // Subagent view — mount = subscribe, unmount = unsubscribe.
* function SubagentCard({ subagent }) {
*   const messages = useMessages(stream, subagent);
*   const toolCalls = useToolCalls(stream, subagent);
*   return <>{messages.map(...)}</>;
* }
* ```
*
* The first generic accepts either a plain state type
* (`useStream<MyState>()`) *or* a compiled graph type
* (`useStream<typeof agent>()`); in the latter case the
* state shape is unwrapped from the graph via {@link InferStateType}, so
* `stream.values` is always typed as the state, never as the graph
* class itself.
*/
function useStream(options) {
	const asBag = options;
	const hasCustomAdapter = asBag.transport != null && typeof asBag.transport !== "string";
	const transport = asBag.transport;
	const resolvedApiUrl = resolveClientApiUrl({
		apiUrl: asBag.apiUrl,
		transport: hasCustomAdapter ? transport : asBag.transport
	});
	const clientDeps = [
		asBag.client,
		resolvedApiUrl,
		asBag.apiKey,
		asBag.callerOptions,
		asBag.defaultHeaders
	];
	const clientRef = (0, import_react.useRef)(null);
	if (clientRef.current == null || clientRef.current.deps.some((dep, i) => dep !== clientDeps[i])) clientRef.current = {
		deps: clientDeps,
		client: asBag.client ?? new Client({
			apiUrl: resolvedApiUrl,
			apiKey: asBag.apiKey,
			callerOptions: asBag.callerOptions,
			defaultHeaders: asBag.defaultHeaders
		})
	};
	const client = clientRef.current.client;
	const sentinel = "_";
	const assistantId = "assistantId" in options ? options.assistantId ?? sentinel : sentinel;
	const controllerDeps = [
		client,
		assistantId,
		transport
	];
	const controllerRef = (0, import_react.useRef)(null);
	if (controllerRef.current == null || controllerRef.current.deps.some((dep, i) => dep !== controllerDeps[i])) controllerRef.current = {
		deps: controllerDeps,
		controller: new StreamController({
			assistantId,
			client,
			threadId: options.threadId ?? null,
			transport,
			fetch: hasCustomAdapter ? void 0 : asBag.fetch,
			webSocketFactory: hasCustomAdapter ? void 0 : asBag.webSocketFactory,
			onThreadId: options.onThreadId,
			onCreated: options.onCreated,
			onCompleted: options.onCompleted,
			initialValues: options.initialValues,
			messagesKey: options.messagesKey,
			optimistic: asBag.optimistic
		})
	};
	const controller = controllerRef.current.controller;
	const lastHydratedRef = (0, import_react.useRef)(null);
	(0, import_react.useEffect)(() => {
		const target = options.threadId ?? null;
		const last = lastHydratedRef.current;
		if (last?.controller !== controller) {
			lastHydratedRef.current = {
				controller,
				threadId: target
			};
			return;
		}
		if (last.threadId === target) return;
		lastHydratedRef.current = {
			controller,
			threadId: target
		};
		controller.hydrate(target);
	}, [controller, options.threadId]);
	(0, import_react.useEffect)(() => controller.activate(), [controller]);
	const handledToolsRef = (0, import_react.useRef)(/* @__PURE__ */ new Set());
	(0, import_react.useEffect)(() => {
		handledToolsRef.current.clear();
	}, [options.threadId]);
	const tools = options.tools;
	const onTool = options.onTool;
	const rootValuesForTools = (0, import_react.useSyncExternalStore)(controller.rootStore.subscribe, () => controller.rootStore.getSnapshot().values, () => controller.rootStore.getSnapshot().values);
	const rootInterruptsForTools = (0, import_react.useSyncExternalStore)(controller.rootStore.subscribe, () => controller.rootStore.getSnapshot().interrupts, () => controller.rootStore.getSnapshot().interrupts);
	(0, import_react.useEffect)(() => {
		if (!tools?.length) return;
		const valuesBag = rootValuesForTools;
		const protocolInterrupts = rootInterruptsForTools;
		const valuesInterrupts = Array.isArray(valuesBag?.__interrupt__) ? valuesBag.__interrupt__ : [];
		const headlessInterrupts = protocolInterrupts.length > 0 ? protocolInterrupts : valuesInterrupts;
		if (headlessInterrupts.length === 0) return;
		flushPendingHeadlessToolInterrupts({
			...valuesBag,
			__interrupt__: headlessInterrupts
		}, tools, handledToolsRef.current, {
			onTool,
			defer: (run) => {
				Promise.resolve().then(run);
			},
			resumeSubmit: (command) => applyHeadlessToolResumeCommand(controller, command)
		});
	}, [
		controller,
		tools,
		onTool,
		rootValuesForTools,
		rootInterruptsForTools
	]);
	const root = (0, import_react.useSyncExternalStore)(controller.rootStore.subscribe, controller.rootStore.getSnapshot, controller.rootStore.getSnapshot);
	const subagents = (0, import_react.useSyncExternalStore)(controller.subagentStore.subscribe, controller.subagentStore.getSnapshot, controller.subagentStore.getSnapshot);
	const subgraphs = (0, import_react.useSyncExternalStore)(controller.subgraphStore.subscribe, controller.subgraphStore.getSnapshot, controller.subgraphStore.getSnapshot);
	const subgraphsByNode = (0, import_react.useSyncExternalStore)(controller.subgraphByNodeStore.subscribe, controller.subgraphByNodeStore.getSnapshot, controller.subgraphByNodeStore.getSnapshot);
	return (0, import_react.useMemo)(() => {
		const userFacingInterrupts = filterOutHeadlessToolInterrupts(root.interrupts);
		return {
			values: root.values,
			messages: root.messages,
			toolCalls: root.toolCalls,
			interrupts: userFacingInterrupts,
			interrupt: userFacingInterrupts[0],
			isLoading: root.isLoading,
			isThreadLoading: root.isThreadLoading,
			hydrationPromise: controller.hydrationPromise,
			error: root.error,
			threadId: root.threadId,
			subagents,
			subgraphs,
			subgraphsByNode,
			submit: (input, submitOptions) => controller.submit(input, submitOptions),
			stop: (options) => controller.stop(options),
			disconnect: () => controller.disconnect(),
			respond: (response, options) => controller.respond(response, options),
			respondAll: (responsesById, options) => controller.respondAll(responsesById, options),
			getThread: () => controller.getThread(),
			client,
			assistantId,
			[STREAM_CONTROLLER]: controller
		};
	}, [
		root,
		subagents,
		subgraphs,
		subgraphsByNode,
		controller,
		client,
		assistantId
	]);
}
/**
* Helper used by the selector hooks to reach the underlying
* {@link ChannelRegistry} from a stream handle. Kept internal —
* application code should call `useMessages`, `useToolCalls`, etc.
* instead of reading this directly.
*
* @internal
*/
function getRegistry(stream) {
	return stream[STREAM_CONTROLLER].registry;
}
//#endregion
//#region node_modules/@langchain/react/dist/use-projection.js
/**
* React-side primitive that composes {@link ChannelRegistry.acquire}
* with {@link useSyncExternalStore}.
*
* Contract:
*  - On mount (or when `key` changes) this hook acquires a
*    ref-counted projection from the registry and subscribes to its
*    store. React re-renders automatically whenever the store's
*    snapshot changes.
*  - On unmount (or when `key` changes) the previous acquisition is
*    released. If this was the last consumer of that spec, the
*    registry closes the underlying server subscription.
*
* The first render (before `useEffect` runs) returns `initialValue`.
* Subsequent renders read from the acquired store.
*
* Framework bindings for Vue/Svelte/Angular follow the same shape —
* acquire on setup/mount, release on scope-dispose/unmount — but use
* their own reactivity primitive instead of `useSyncExternalStore`.
*/
function useProjection(registry, specFactory, key, initialValue) {
	const [store, setStore] = (0, import_react.useState)(null);
	(0, import_react.useEffect)(() => {
		if (registry == null) return void 0;
		const acquired = registry.acquire(specFactory());
		setStore(acquired.store);
		return () => {
			acquired.release();
			setStore(null);
		};
	}, [registry, key]);
	return (0, import_react.useSyncExternalStore)(store != null ? store.subscribe : NOOP_SUBSCRIBE, () => store != null ? store.getSnapshot() : initialValue, () => initialValue);
}
var NOOP_SUBSCRIBE = () => () => {};
//#endregion
//#region node_modules/@langchain/react/dist/selectors.js
function resolveNamespace(target) {
	if (target == null) return EMPTY_NAMESPACE;
	if (Array.isArray(target)) return target;
	return target.namespace ?? EMPTY_NAMESPACE;
}
/**
* If `target` is a subagent snapshot still on its default
* `tools:<toolCallId>` namespace, return that tool-call id so the
* caller can trigger lazy execution-namespace resolution. Returns
* `null` for root targets, subgraph hosts, explicit namespaces, and
* already-promoted subagents.
*/
function subagentNeedingNamespace(target) {
	if (target == null || Array.isArray(target)) return null;
	const obj = target;
	if (typeof obj.id !== "string" || !Array.isArray(obj.namespace)) return null;
	if (obj.namespace.length === 1 && obj.namespace[0] === `tools:${obj.id}`) return obj.id;
	return null;
}
/**
* Lazily resolve a subagent's execution namespace on the first scoped
* mount. Deep-agent subagents execute under a `tools:<uuid>` namespace
* distinct from their `tools:<toolCallId>` discovery key; until that is
* known a scoped `useMessages`/`useToolCalls` would target the wrong
* scope. The controller de-dupes and skips already-promoted ids, so
* this is safe to call from every consumer of the same subagent.
*/
function useResolveSubagentNamespace(stream, target) {
	const controller = stream[STREAM_CONTROLLER];
	const toolCallId = subagentNeedingNamespace(target);
	(0, import_react.useEffect)(() => {
		if (toolCallId == null) return;
		controller.resolveSubagentNamespace(toolCallId);
	}, [controller, toolCallId]);
}
var EMPTY_NAMESPACE = [];
function isRoot(namespace) {
	return namespace.length === 0;
}
function namespaceKey(namespace) {
	return namespace.join("\0");
}
/**
* Subscribe to a scoped `messages` stream. Pass `stream` and
* optionally a subagent/subgraph snapshot (or any namespaced target).
*
* Contract:
*  - At the root (no target) this returns `stream.messages` directly
*    — no extra subscription is opened. `stream.messages` is the
*    live merge of `messages`-channel token deltas and
*    `values.messages` snapshots (see
*    {@link UseStreamReturn.messages}), so token-by-token
*    streaming here depends on the backend emitting `messages`
*    channel events. Backends that only emit `values` updates will
*    render full turns at once rather than streaming.
*  - For any other namespace, the mount triggers a ref-counted
*    `messages` subscription scoped to that namespace. Unmounting
*    the last component that watches this namespace closes the
*    subscription automatically.
*
* Messages are always `BaseMessage` class instances from
* `@langchain/core/messages`.
*/
function useMessages(stream, target) {
	useResolveSubagentNamespace(stream, target);
	const namespace = resolveNamespace(target);
	const key = `messages|${namespaceKey(namespace)}`;
	const scoped = useProjection(isRoot(namespace) ? null : getRegistry(stream), () => messagesProjection(namespace), key, EMPTY_MESSAGES);
	return isRoot(namespace) ? stream.messages : scoped;
}
var EMPTY_MESSAGES = [];
function useToolCalls(stream, target) {
	useResolveSubagentNamespace(stream, target);
	const namespace = resolveNamespace(target);
	const key = `toolCalls|${namespaceKey(namespace)}`;
	const scoped = useProjection(isRoot(namespace) ? null : getRegistry(stream), () => toolCallsProjection(namespace), key, EMPTY_TOOLCALLS);
	return isRoot(namespace) ? stream.toolCalls : scoped;
}
var EMPTY_TOOLCALLS = [];
function useValues(stream, target, options) {
	const namespace = resolveNamespace(target);
	const messagesKey = options?.messagesKey ?? "messages";
	const key = `values|${messagesKey}|${namespaceKey(namespace)}`;
	const scoped = useProjection(isRoot(namespace) ? null : getRegistry(stream), () => valuesProjection(namespace, messagesKey), key, void 0);
	return isRoot(namespace) ? stream.values : scoped;
}
/**
* Subscribe to a `custom:<name>` stream extension — the most-recent
* payload emitted by the transformer, scoped to the target namespace.
*
* Returns only the latest value and resumes across serial runs, so it is
* ideal for "current state" panels (progress, score, status). When you
* need the full history of events rather than just the latest payload,
* use {@link useChannel} instead.
*/
function useExtension(stream, name, target) {
	const namespace = resolveNamespace(target);
	const key = `extension|${name}|${namespaceKey(namespace)}`;
	return useProjection(getRegistry(stream), () => extensionProjection(name, namespace), key, void 0);
}
/**
* Subscribe to a scoped audio-media stream. Returns an array of
* {@link AudioMedia} handles, one per message containing at least one
* `AudioBlock` in the target namespace.
*
* Each handle is yielded on its first matching `content-block-start`,
* exposes `.partialBytes` for live access, settles `.blob` /
* `.objectURL` / `.transcript` on `message-finish`, and surfaces
* fail-loud errors via `.error`.
*
* Pair with {@link useMediaURL} to turn a handle into an `<audio src>`.
*/
function useAudio(stream, target) {
	const namespace = resolveNamespace(target);
	const key = `audio|${namespaceKey(namespace)}`;
	return useProjection(getRegistry(stream), () => audioProjection(namespace), key, EMPTY_AUDIO);
}
var EMPTY_AUDIO = [];
/**
* Subscribe to a scoped image-media stream. See {@link useAudio} for
* shared semantics; pair with {@link useMediaURL} for `<img src>`.
*/
function useImages(stream, target) {
	const namespace = resolveNamespace(target);
	const key = `images|${namespaceKey(namespace)}`;
	return useProjection(getRegistry(stream), () => imagesProjection(namespace), key, EMPTY_IMAGES);
}
var EMPTY_IMAGES = [];
/**
* Subscribe to a scoped video-media stream. See {@link useAudio} for
* shared semantics; pair with {@link useMediaURL} for `<video src>`.
*/
function useVideo(stream, target) {
	const namespace = resolveNamespace(target);
	const key = `video|${namespaceKey(namespace)}`;
	return useProjection(getRegistry(stream), () => videoProjection(namespace), key, EMPTY_VIDEO);
}
var EMPTY_VIDEO = [];
/**
* Subscribe to a scoped file-media stream. See {@link useAudio} for
* shared semantics; pair with {@link useMediaURL} for an
* `<a download href>` target.
*/
function useFiles(stream, target) {
	const namespace = resolveNamespace(target);
	const key = `files|${namespaceKey(namespace)}`;
	return useProjection(getRegistry(stream), () => filesProjection(namespace), key, EMPTY_FILES);
}
var EMPTY_FILES = [];
/**
* Raw-events escape hatch. Subscribes to one or more channels at a
* namespace and returns a bounded buffer of raw protocol events.
*
* The buffer keeps accumulating across serial runs for the lifetime of
* the thread, so this is the hook to use for an event log / stream of a
* custom channel (e.g. `["custom:redaction-stats"]`). When you only need
* the latest payload of a single `custom:<name>` channel, prefer
* {@link useExtension}. For the common message/tool/value cases prefer
* {@link useMessages} / {@link useToolCalls} / {@link useValues}.
*/
function useChannel(stream, channels, target, options) {
	const namespace = resolveNamespace(target);
	const channelKey = (0, import_react.useMemo)(() => [...channels].sort().join(","), [channels]);
	const key = `channel|${options?.bufferSize ?? "default"}|${options?.replay ?? true ? "replay" : "live"}|${channelKey}|${namespaceKey(namespace)}`;
	return useProjection(getRegistry(stream), () => channelProjection(channels, namespace, options), key, EMPTY_EVENTS);
}
var EMPTY_EVENTS = [];
/**
* Side-effect counterpart to {@link useChannel}. Instead of returning a
* buffer of events that re-renders the component, it invokes `onEvent`
* once per event for as long as the hook is mounted — the idiomatic
* place for analytics, logging, and other fire-and-forget side effects.
*
* ```tsx
* useChannelEffect(stream, ["lifecycle", "tools"], {
*   replay: false,
*   onEvent(event) {
*     sendAnalytics(event);
*   },
*   onError(error) {
*     logger.error(error);
*   },
* });
* ```
*
* Notes:
*  - `onEvent` / `onError` are read from a ref, so passing a fresh
*    closure each render is fine — it never re-subscribes.
*  - The underlying subscription is shared (ref-counted) with any
*    matching {@link useChannel} consumer, so you only ever pay for one
*    server subscription per channel set.
*  - `replay` defaults to `false` (live-only). Set it to `true` only if
*    you genuinely want to (re)process replayed history.
*  - Events buffered before the hook mounts are not re-delivered.
*/
function useChannelEffect(stream, channels, options) {
	const { target, enabled = true, replay, bufferSize, onEvent, onError } = options;
	const onEventRef = (0, import_react.useRef)(onEvent);
	const onErrorRef = (0, import_react.useRef)(onError);
	onEventRef.current = onEvent;
	onErrorRef.current = onError;
	useResolveSubagentNamespace(stream, target);
	const namespace = resolveNamespace(target);
	const channelKey = (0, import_react.useMemo)(() => [...channels].sort().join(","), [channels]);
	const key = `channelEffect|${bufferSize ?? "default"}|${replay ?? false ? "replay" : "live"}|${channelKey}|${namespaceKey(namespace)}`;
	const registry = getRegistry(stream);
	(0, import_react.useEffect)(() => {
		if (!enabled || registry == null) return void 0;
		return acquireChannelEffect(registry, channels, namespace, {
			replay,
			bufferSize,
			onEvent: (event) => onEventRef.current(event),
			onError: (error) => onErrorRef.current?.(error)
		});
	}, [
		registry,
		key,
		enabled
	]);
}
/**
* Read metadata recorded for a specific message id — today exposes
* `parentCheckpointId`, the checkpoint the message was first seen on.
* Designed for fork / edit flows:
*
* ```tsx
* const { parentCheckpointId } = useMessageMetadata(stream, msg.id) ?? {};
* if (parentCheckpointId) {
*   await stream.submit(input, { forkFrom: parentCheckpointId });
* }
* ```
*
* Returns `undefined` when the id isn't known yet (e.g. the server
* hasn't emitted `parent_checkpoint` for that message, or the message
* arrived via `messages`-channel deltas only and no `values` snapshot
* has landed for it yet).
*/
function useMessageMetadata(stream, messageId) {
	const store = stream[STREAM_CONTROLLER].messageMetadataStore;
	const snapshot = (0, import_react.useSyncExternalStore)(store.subscribe, store.getSnapshot, store.getSnapshot);
	return messageId == null ? void 0 : snapshot.get(messageId);
}
function useSubmissionQueue(stream) {
	const controller = stream[STREAM_CONTROLLER];
	const store = controller.queueStore;
	const entries = (0, import_react.useSyncExternalStore)(store.subscribe, store.getSnapshot, store.getSnapshot);
	return (0, import_react.useMemo)(() => ({
		entries,
		size: entries.length,
		cancel: (id) => controller.cancelQueued(id),
		clear: () => controller.clearQueue()
	}), [entries, controller]);
}
//#endregion
//#region node_modules/@langchain/react/dist/use-media-url.js
/**
* Resolve the lazy {@link MediaBase.objectURL} promise into a string
* suitable for direct use in `<audio src>` / `<img src>` /
* `<video src>` / `<a href download>`. Returns `undefined` until the
* URL is available.
*
* Lifecycle:
*  - On mount (or when `media` changes) the hook awaits
*    `media.objectURL`, then commits the resolved string to state.
*  - On unmount (or when `media` changes) the hook calls
*    `media.revoke()` to free the object URL slot. The next consumer
*    that accesses `media.objectURL` mints a fresh URL from the same
*    `Blob`, so live re-renders just work.
*  - If the underlying handle errored before settling, the promise
*    rejects and `useMediaURL` stays at `undefined`. Inspect
*    `media.error` to surface the failure.
*
* Pair with {@link useAudio} / {@link useImages} / {@link useVideo} /
* {@link useFiles} to bridge SDK media handles into React DOM nodes
* without manual `URL.createObjectURL` bookkeeping.
*/
function useMediaURL(media) {
	const [url, setUrl] = (0, import_react.useState)();
	(0, import_react.useEffect)(() => {
		if (media == null) {
			setUrl(void 0);
			return;
		}
		let cancelled = false;
		media.objectURL.then((resolved) => {
			if (!cancelled) setUrl(resolved);
		}, () => {});
		return () => {
			cancelled = true;
			setUrl(void 0);
			try {
				media.revoke();
			} catch {}
		};
	}, [media]);
	return url;
}
//#endregion
//#region node_modules/@langchain/react/dist/use-audio-player.js
var DEFAULT_SAMPLE_RATE = 24e3;
var DEFAULT_CHANNELS = 1;
var ANALYSER_FFT_SIZE = 512;
/**
* Module-level registry of shared readers keyed by {@link MediaBase}
* identity. We hold exactly one {@link ReadableStreamDefaultReader} per
* media handle and fan the chunks out to every live hook subscriber.
*
* Keying on identity (WeakMap) gives us three properties for free:
* - React StrictMode's simulated unmount/remount finds the same
*   controller on re-attach, so we never `getReader()` twice on the
*   same locked stream.
* - New media instances get a fresh reader — no cross-talk.
* - When callers drop their last reference to the media handle, the
*   WeakMap entry is reclaimed alongside it.
*/
var pumpRegistry = /* @__PURE__ */ new WeakMap();
function attachToPump(media, listener) {
	let controller = pumpRegistry.get(media);
	if (controller == null) {
		const reader = media.stream.getReader();
		controller = {
			chunks: [],
			finished: false,
			error: void 0,
			listeners: /* @__PURE__ */ new Set()
		};
		pumpRegistry.set(media, controller);
		const owned = controller;
		(async () => {
			try {
				while (true) {
					const { value, done } = await reader.read();
					if (done) break;
					if (value == null || value.byteLength === 0) continue;
					owned.chunks.push(value);
					for (const l of owned.listeners) try {
						l({
							type: "chunk",
							bytes: value
						});
					} catch {}
				}
				owned.finished = true;
				for (const l of owned.listeners) try {
					l({ type: "finished" });
				} catch {}
			} catch (err) {
				owned.error = err;
				for (const l of owned.listeners) try {
					l({
						type: "error",
						error: err
					});
				} catch {}
			} finally {
				try {
					reader.releaseLock();
				} catch {}
			}
		})();
	}
	for (const chunk of controller.chunks) listener({
		type: "chunk",
		bytes: chunk
	});
	if (controller.finished) listener({ type: "finished" });
	if (controller.error != null) listener({
		type: "error",
		error: controller.error
	});
	controller.listeners.add(listener);
	return () => {
		controller.listeners.delete(listener);
	};
}
/**
* Parse the RIFF/WAVE header of a WAV stream. Only the `fmt ` and `data`
* chunks are interpreted; other chunks are skipped. The parser
* requires the complete `fmt ` chunk and the `data` chunk header before
* returning `"parsed"`, so callers may need several retries while
* buffering incoming bytes. WAV uses little-endian integers throughout.
*/
function tryParseWavHeader(bytes) {
	if (bytes.byteLength < 12) return { status: "need-more" };
	if (bytes[0] !== 82 || bytes[1] !== 73 || bytes[2] !== 70 || bytes[3] !== 70 || bytes[8] !== 87 || bytes[9] !== 65 || bytes[10] !== 86 || bytes[11] !== 69) return {
		status: "invalid",
		reason: "not a RIFF/WAVE stream"
	};
	const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
	let fmt = null;
	let offset = 12;
	while (offset + 8 <= bytes.byteLength) {
		const id = String.fromCharCode(bytes[offset], bytes[offset + 1], bytes[offset + 2], bytes[offset + 3]);
		const size = view.getUint32(offset + 4, true);
		const payloadStart = offset + 8;
		if (id === "fmt ") {
			if (payloadStart + 16 > bytes.byteLength) return { status: "need-more" };
			fmt = {
				audioFormat: view.getUint16(payloadStart, true),
				channels: view.getUint16(payloadStart + 2, true),
				sampleRate: view.getUint32(payloadStart + 4, true),
				bitsPerSample: view.getUint16(payloadStart + 14, true)
			};
			if (fmt.audioFormat !== 1) return {
				status: "invalid",
				reason: `unsupported WAV audioFormat=${fmt.audioFormat} (expected 1, linear PCM)`
			};
			if (fmt.bitsPerSample !== 16) return {
				status: "invalid",
				reason: `unsupported WAV bitsPerSample=${fmt.bitsPerSample} (expected 16)`
			};
		} else if (id === "data") {
			if (fmt == null) return {
				status: "invalid",
				reason: "data chunk preceded fmt chunk"
			};
			return {
				status: "parsed",
				format: {
					sampleRate: fmt.sampleRate,
					channels: fmt.channels,
					bitsPerSample: fmt.bitsPerSample
				},
				dataOffset: payloadStart
			};
		}
		offset = payloadStart + size + (size & 1);
	}
	return { status: "need-more" };
}
function concatChunks(chunks) {
	if (chunks.length === 1) return chunks[0];
	let total = 0;
	for (const c of chunks) total += c.byteLength;
	const out = new Uint8Array(total);
	let at = 0;
	for (const c of chunks) {
		out.set(c, at);
		at += c.byteLength;
	}
	return out;
}
function resolveAudioContextCtor() {
	if (typeof window === "undefined") return void 0;
	return window.AudioContext ?? window.webkitAudioContext;
}
/**
* Decide which playback strategy the hook should use for a handle.
* PCM16 / L16 / WAV flow through the progressive Web Audio path; every
* other mime drops to a hidden `HTMLAudioElement`.
*/
function detectStrategy(mimeType, override, pcmPrefixes) {
	if (override === "pcm" || override === "element") return override;
	const m = mimeType ?? "";
	return m === "audio/pcm" || m === "audio/L16" || m.startsWith("audio/pcm;") || m.startsWith("audio/L16;") || m === "audio/wav" || m === "audio/wave" || m === "audio/x-wav" || m === "audio/vnd.wave" || (pcmPrefixes?.some((p) => m.startsWith(p)) ?? false) ? "pcm" : "element";
}
/**
* Progressive audio playback for {@link AudioMedia} handles with a
* uniform surface across PCM (streamed) and container (`HTMLAudioElement`)
* strategies.
*
* ### Behaviour
*
* - Strategy selection is derived from `media.mimeType` and may be
*   overridden via `options.strategy`. PCM / L16 / WAV all flow through
*   the progressive Web Audio path; every other mime uses a hidden
*   `HTMLAudioElement`.
*
* - **PCM strategy.** Chunks are decoded in real time and scheduled on
*   a single `AudioContext`; playback begins within one chunk of the
*   first byte. `seek` / `duration` are `undefined` because random
*   access on a live scheduled buffer is not supported.
*
* - **Element strategy.** `status` stays in `"buffering"` until
*   `message-finish` materialises a blob URL; the element then owns
*   playback. `seek` / `duration` are available.
*
* - Both strategies expose `level`, `getFrequencyData()`, and
*   `getTimeDomainData()` by tapping an {@link AnalyserNode} in the
*   audio graph.
*
* - React StrictMode's simulated unmount/remount is safe: the shared
*   reader and replay buffer mean a second attach sees the same bytes
*   that the first one did.
*
* @param media - Audio handle from `useAudio` etc.
* @param options - Strategy overrides and PCM format hints.
*/
function useAudioPlayer(media, options) {
	const sampleRate = options?.pcm?.sampleRate ?? DEFAULT_SAMPLE_RATE;
	const channels = options?.pcm?.channels ?? DEFAULT_CHANNELS;
	const pcmPrefixes = options?.pcmMimePrefixes;
	const strategyOverride = options?.strategy ?? "auto";
	const autoPlay = options?.autoPlay ?? false;
	const strategy = media ? detectStrategy(media.mimeType, strategyOverride, pcmPrefixes) : "element";
	const [status, setStatus] = (0, import_react.useState)("idle");
	const [error, setError] = (0, import_react.useState)(void 0);
	const [currentTime, setCurrentTime] = (0, import_react.useState)(0);
	const [duration, setDuration] = (0, import_react.useState)(void 0);
	const [level, setLevel] = (0, import_react.useState)(0);
	const ctxRef = (0, import_react.useRef)(null);
	const analyserRef = (0, import_react.useRef)(null);
	const freqBufRef = (0, import_react.useRef)(null);
	const timeBufRef = (0, import_react.useRef)(null);
	const rafRef = (0, import_react.useRef)(null);
	const playStartCtxTimeRef = (0, import_react.useRef)(0);
	const nextStartTimeRef = (0, import_react.useRef)(0);
	const shouldPlayRef = (0, import_react.useRef)(false);
	const pendingChunksRef = (0, import_react.useRef)([]);
	const activeSourcesRef = (0, import_react.useRef)(/* @__PURE__ */ new Set());
	const formatRef = (0, import_react.useRef)(null);
	const upstreamFinishedRef = (0, import_react.useRef)(false);
	const audioElRef = (0, import_react.useRef)(null);
	const elementSourceRef = (0, import_react.useRef)(null);
	const pendingSrcRef = (0, import_react.useRef)(void 0);
	const statusRef = (0, import_react.useRef)("idle");
	(0, import_react.useEffect)(() => {
		statusRef.current = status;
	}, [status]);
	const pendingResolveRef = (0, import_react.useRef)(null);
	const pendingRejectRef = (0, import_react.useRef)(null);
	const resolvePending = (0, import_react.useCallback)(() => {
		const resolve = pendingResolveRef.current;
		pendingResolveRef.current = null;
		pendingRejectRef.current = null;
		resolve?.();
	}, []);
	const rejectPending = (0, import_react.useCallback)((err) => {
		const reject = pendingRejectRef.current;
		pendingResolveRef.current = null;
		pendingRejectRef.current = null;
		reject?.(err);
	}, []);
	(0, import_react.useEffect)(() => {
		if (status === "finished" || status === "paused" || status === "idle") resolvePending();
		else if (status === "error") rejectPending(error ?? /* @__PURE__ */ new Error("playback error"));
	}, [
		status,
		error,
		resolvePending,
		rejectPending
	]);
	const tickAnalyser = (0, import_react.useCallback)(() => {
		const analyser = analyserRef.current;
		const ctx = ctxRef.current;
		if (analyser == null) {
			rafRef.current = null;
			return;
		}
		const buf = timeBufRef.current;
		if (buf != null) {
			analyser.getByteTimeDomainData(buf);
			let sum = 0;
			for (let i = 0; i < buf.length; i += 1) {
				const v = (buf[i] - 128) / 128;
				sum += v * v;
			}
			setLevel(Math.sqrt(sum / buf.length));
		}
		if (ctx != null && statusRef.current === "playing") setCurrentTime(ctx.currentTime - playStartCtxTimeRef.current);
		if (typeof window !== "undefined") rafRef.current = window.requestAnimationFrame(tickAnalyser);
	}, []);
	const startAnalyserLoop = (0, import_react.useCallback)(() => {
		if (rafRef.current != null) return;
		if (typeof window === "undefined") return;
		rafRef.current = window.requestAnimationFrame(tickAnalyser);
	}, [tickAnalyser]);
	const stopAnalyserLoop = (0, import_react.useCallback)(() => {
		if (rafRef.current == null) return;
		if (typeof window !== "undefined") window.cancelAnimationFrame(rafRef.current);
		rafRef.current = null;
		setLevel(0);
	}, []);
	const ensureAnalyser = (0, import_react.useCallback)((ctx) => {
		if (analyserRef.current != null) return analyserRef.current;
		const analyser = ctx.createAnalyser();
		analyser.fftSize = ANALYSER_FFT_SIZE;
		analyser.connect(ctx.destination);
		analyserRef.current = analyser;
		freqBufRef.current = new Uint8Array(analyser.frequencyBinCount);
		timeBufRef.current = new Uint8Array(analyser.fftSize);
		return analyser;
	}, []);
	const ensureContextForPcm = (0, import_react.useCallback)(() => {
		if (ctxRef.current != null) return ctxRef.current;
		const format = formatRef.current;
		if (format == null) return null;
		const AudioCtx = resolveAudioContextCtor();
		if (AudioCtx == null) {
			setError(/* @__PURE__ */ new Error("Web Audio API is not available in this environment"));
			setStatus("error");
			return null;
		}
		const ctx = new AudioCtx({ sampleRate: format.sampleRate });
		ctxRef.current = ctx;
		nextStartTimeRef.current = ctx.currentTime;
		ensureAnalyser(ctx);
		return ctx;
	}, [ensureAnalyser]);
	const ensureContextForElement = (0, import_react.useCallback)(() => {
		if (ctxRef.current != null) return ctxRef.current;
		const AudioCtx = resolveAudioContextCtor();
		if (AudioCtx == null) return null;
		const ctx = new AudioCtx();
		ctxRef.current = ctx;
		ensureAnalyser(ctx);
		return ctx;
	}, [ensureAnalyser]);
	const scheduleChunk = (0, import_react.useCallback)((ctx, bytes) => {
		const format = formatRef.current;
		const analyser = analyserRef.current;
		if (format == null || analyser == null) return;
		const { sampleRate: bufSampleRate, channels: bufChannels } = format;
		const sampleCount = Math.floor(bytes.byteLength / 2);
		if (sampleCount === 0) return;
		const framesPerChannel = Math.floor(sampleCount / bufChannels);
		if (framesPerChannel === 0) return;
		const buffer = ctx.createBuffer(bufChannels, framesPerChannel, bufSampleRate);
		const view = new DataView(bytes.buffer, bytes.byteOffset, framesPerChannel * bufChannels * 2);
		for (let channel = 0; channel < bufChannels; channel += 1) {
			const channelData = buffer.getChannelData(channel);
			for (let frame = 0; frame < framesPerChannel; frame += 1) {
				const sampleOffset = (frame * bufChannels + channel) * 2;
				const int = view.getInt16(sampleOffset, true);
				channelData[frame] = int < 0 ? int / 32768 : int / 32767;
			}
		}
		const source = ctx.createBufferSource();
		source.buffer = buffer;
		source.connect(analyser);
		const now = ctx.currentTime;
		const startAt = Math.max(now, nextStartTimeRef.current);
		source.start(startAt);
		nextStartTimeRef.current = startAt + buffer.duration;
		activeSourcesRef.current.add(source);
		source.onended = () => {
			activeSourcesRef.current.delete(source);
			if (activeSourcesRef.current.size === 0 && upstreamFinishedRef.current && pendingChunksRef.current.length === 0) setStatus("finished");
		};
	}, []);
	const flushPendingPcm = (0, import_react.useCallback)(() => {
		if (!shouldPlayRef.current) return;
		const ctx = ensureContextForPcm();
		if (ctx == null) return;
		if (ctx.state === "suspended") ctx.resume();
		const chunks = pendingChunksRef.current;
		pendingChunksRef.current = [];
		for (const bytes of chunks) scheduleChunk(ctx, bytes);
		if (chunks.length > 0 && statusRef.current !== "playing") {
			playStartCtxTimeRef.current = ctx.currentTime;
			setCurrentTime(0);
			setStatus("playing");
			startAnalyserLoop();
		}
	}, [
		ensureContextForPcm,
		scheduleChunk,
		startAnalyserLoop
	]);
	const play = (0, import_react.useCallback)(() => {
		if (media == null) return;
		if (statusRef.current === "error") return;
		if (strategy === "pcm") {
			shouldPlayRef.current = true;
			if (statusRef.current !== "playing") setStatus("buffering");
			const ctx = ensureContextForPcm();
			if (ctx != null && ctx.state === "suspended") ctx.resume();
			flushPendingPcm();
			return;
		}
		const audio = audioElRef.current;
		if (audio == null) {
			shouldPlayRef.current = true;
			setStatus("buffering");
			return;
		}
		shouldPlayRef.current = true;
		const ctx = ensureContextForElement();
		if (ctx != null && ctx.state === "suspended") ctx.resume();
		audio.play().catch((err) => {
			setError(err);
			setStatus("error");
		});
	}, [
		media,
		strategy,
		ensureContextForPcm,
		ensureContextForElement,
		flushPendingPcm
	]);
	const pause = (0, import_react.useCallback)(() => {
		shouldPlayRef.current = false;
		if (strategy === "pcm") {
			const ctx = ctxRef.current;
			if (ctx != null && ctx.state === "running") ctx.suspend();
		} else audioElRef.current?.pause();
		if (statusRef.current === "playing" || statusRef.current === "buffering") setStatus("paused");
	}, [strategy]);
	const stop = (0, import_react.useCallback)(() => {
		shouldPlayRef.current = false;
		stopAnalyserLoop();
		if (strategy === "pcm") {
			for (const source of activeSourcesRef.current) try {
				source.stop();
			} catch {}
			activeSourcesRef.current.clear();
			pendingChunksRef.current = [];
			nextStartTimeRef.current = 0;
		} else {
			const audio = audioElRef.current;
			if (audio != null) {
				audio.pause();
				audio.currentTime = 0;
			}
		}
		const ctx = ctxRef.current;
		ctxRef.current = null;
		analyserRef.current = null;
		freqBufRef.current = null;
		timeBufRef.current = null;
		elementSourceRef.current = null;
		if (ctx != null) ctx.close();
		setCurrentTime(0);
		setStatus(media == null ? "idle" : "paused");
	}, [
		strategy,
		media,
		stopAnalyserLoop
	]);
	const reset = (0, import_react.useCallback)(() => {
		stop();
		setError(void 0);
		setDuration(void 0);
		upstreamFinishedRef.current = false;
		setStatus("idle");
	}, [stop]);
	const toggle = (0, import_react.useCallback)(() => {
		if (statusRef.current === "playing") pause();
		else play();
	}, [play, pause]);
	const playToEnd = (0, import_react.useCallback)(() => {
		pendingResolveRef.current?.();
		pendingResolveRef.current = null;
		pendingRejectRef.current = null;
		return new Promise((resolve, reject) => {
			pendingResolveRef.current = resolve;
			pendingRejectRef.current = reject;
			play();
		});
	}, [play]);
	const seek = (0, import_react.useCallback)((seconds) => {
		if (strategy !== "element") return;
		const audio = audioElRef.current;
		if (audio == null) return;
		audio.currentTime = seconds;
		setCurrentTime(seconds);
	}, [strategy]);
	const getFrequencyData = (0, import_react.useCallback)(() => {
		const analyser = analyserRef.current;
		const buf = freqBufRef.current;
		if (analyser == null || buf == null) return void 0;
		analyser.getByteFrequencyData(buf);
		return buf;
	}, []);
	const getTimeDomainData = (0, import_react.useCallback)(() => {
		const analyser = analyserRef.current;
		const buf = timeBufRef.current;
		if (analyser == null || buf == null) return void 0;
		analyser.getByteTimeDomainData(buf);
		return buf;
	}, []);
	const autoPlayRef = (0, import_react.useRef)(autoPlay);
	(0, import_react.useEffect)(() => {
		autoPlayRef.current = autoPlay;
	}, [autoPlay]);
	(0, import_react.useEffect)(() => {
		if (media?.error == null) return;
		setError(new Error(media.error.message));
		setStatus("error");
	}, [media]);
	(0, import_react.useEffect)(() => {
		if (media == null || strategy !== "pcm") return void 0;
		setError(void 0);
		setStatus("buffering");
		setCurrentTime(0);
		setDuration(void 0);
		upstreamFinishedRef.current = false;
		pendingChunksRef.current = [];
		const mimeType = media.mimeType ?? "";
		const isRawPcm = mimeType === "audio/pcm" || mimeType === "audio/L16" || mimeType.startsWith("audio/pcm;") || mimeType.startsWith("audio/L16;") || pcmPrefixes != null && pcmPrefixes.some((prefix) => mimeType.startsWith(prefix));
		const isWav = mimeType === "audio/wav" || mimeType === "audio/wave" || mimeType === "audio/x-wav" || mimeType === "audio/vnd.wave";
		if (isRawPcm) formatRef.current = {
			sampleRate,
			channels,
			bitsPerSample: 16
		};
		else if (isWav) formatRef.current = null;
		else {
			setError(/* @__PURE__ */ new Error(`useAudioPlayer: forced PCM strategy for unsupported mime ${JSON.stringify(mimeType)}`));
			setStatus("error");
			return;
		}
		const wavHeaderChunks = [];
		let wavHeaderParsed = !isWav;
		let wavHeaderFailed = false;
		const routeChunk = (bytes) => {
			if (wavHeaderFailed) return;
			if (wavHeaderParsed) {
				pendingChunksRef.current.push(bytes);
				if (shouldPlayRef.current) flushPendingPcm();
				return;
			}
			wavHeaderChunks.push(bytes);
			const combined = concatChunks(wavHeaderChunks);
			const result = tryParseWavHeader(combined);
			if (result.status === "need-more") return;
			if (result.status === "invalid") {
				wavHeaderFailed = true;
				setError(/* @__PURE__ */ new Error(`useAudioPlayer: invalid WAV stream: ${result.reason}`));
				setStatus("error");
				return;
			}
			formatRef.current = result.format;
			wavHeaderParsed = true;
			wavHeaderChunks.length = 0;
			const tail = combined.subarray(result.dataOffset);
			if (tail.byteLength > 0) {
				pendingChunksRef.current.push(tail);
				if (shouldPlayRef.current) flushPendingPcm();
			}
		};
		if (autoPlayRef.current) shouldPlayRef.current = true;
		const unsubscribe = attachToPump(media, (event) => {
			switch (event.type) {
				case "chunk":
					routeChunk(event.bytes);
					break;
				case "finished":
					upstreamFinishedRef.current = true;
					if (pendingChunksRef.current.length === 0 && activeSourcesRef.current.size === 0) setStatus("finished");
					break;
				case "error":
					setError(event.error);
					setStatus("error");
					break;
			}
		});
		return () => {
			unsubscribe();
			stop();
		};
	}, [
		media,
		strategy,
		sampleRate,
		channels,
		pcmPrefixes,
		flushPendingPcm,
		stop
	]);
	(0, import_react.useEffect)(() => {
		if (media == null || strategy !== "element") return void 0;
		if (typeof window === "undefined") return void 0;
		setError(void 0);
		setStatus("buffering");
		setCurrentTime(0);
		setDuration(void 0);
		let cancelled = false;
		let audio = null;
		media.objectURL.then((resolved) => {
			if (cancelled) return;
			pendingSrcRef.current = resolved;
			audio = new Audio(resolved);
			audio.preload = "auto";
			audioElRef.current = audio;
			const onPlay = () => {
				if (statusRef.current === "error") return;
				const ctx = ensureContextForElement();
				if (ctx != null && elementSourceRef.current == null && audio != null) try {
					const src = ctx.createMediaElementSource(audio);
					src.connect(analyserRef.current);
					elementSourceRef.current = src;
				} catch {}
				playStartCtxTimeRef.current = 0;
				setCurrentTime(audio?.currentTime ?? 0);
				setStatus("playing");
				startAnalyserLoop();
			};
			const onPause = () => {
				if (audio != null && audio.ended) return;
				if (statusRef.current === "playing") setStatus("paused");
			};
			const onEnded = () => {
				setStatus("finished");
			};
			const onTimeUpdate = () => {
				if (audio != null) setCurrentTime(audio.currentTime);
			};
			const onLoadedMetadata = () => {
				if (audio != null && Number.isFinite(audio.duration)) setDuration(audio.duration);
			};
			const onError = () => {
				setError(/* @__PURE__ */ new Error("HTMLAudioElement error"));
				setStatus("error");
			};
			audio.addEventListener("play", onPlay);
			audio.addEventListener("pause", onPause);
			audio.addEventListener("ended", onEnded);
			audio.addEventListener("timeupdate", onTimeUpdate);
			audio.addEventListener("loadedmetadata", onLoadedMetadata);
			audio.addEventListener("error", onError);
			if (shouldPlayRef.current || autoPlayRef.current) audio.play().catch((err) => {
				setError(err);
				setStatus("error");
			});
			else setStatus("paused");
		}, () => {
			if (!cancelled) {
				setError(/* @__PURE__ */ new Error("media failed to materialise"));
				setStatus("error");
			}
		});
		return () => {
			cancelled = true;
			const el = audioElRef.current;
			audioElRef.current = null;
			elementSourceRef.current = null;
			if (el != null) try {
				el.pause();
				el.removeAttribute("src");
				el.load();
			} catch {}
			stop();
			try {
				media.revoke();
			} catch {}
		};
	}, [
		media,
		strategy,
		ensureContextForElement,
		startAnalyserLoop,
		stop
	]);
	(0, import_react.useEffect)(() => {
		if (media != null) return;
		setStatus("idle");
		setError(void 0);
		setCurrentTime(0);
		setDuration(void 0);
		setLevel(0);
		upstreamFinishedRef.current = false;
	}, [media]);
	return {
		status,
		strategy,
		play,
		pause,
		stop,
		toggle,
		reset,
		playToEnd,
		currentTime,
		duration: strategy === "element" ? duration : void 0,
		seek: strategy === "element" ? seek : void 0,
		level,
		getFrequencyData,
		getTimeDomainData,
		error
	};
}
//#endregion
//#region node_modules/@langchain/react/dist/use-video-player.js
/**
* Bind a {@link VideoMedia} handle to a caller-owned `<video>` element.
*
* ### Contract
*
* - The caller renders `<video ref={videoRef}>` and styles it however
*   they like; the hook never injects DOM nor overrides layout.
* - On `message-finish`, the underlying blob URL is minted and assigned
*   as `video.src`. Progressive playback of streamed container video
*   (fragmented mp4 / webm via MSE) is out of scope for this version;
*   `status` stays in `"buffering"` until the blob resolves.
* - Element events (`play` / `pause` / `ended` / `timeupdate` /
*   `loadedmetadata` / `error`) are translated into the shared
*   {@link PlayerStatus} enum.
* - On unmount, `media.revoke()` is called to free the object URL.
*
* @param videoRef - Ref to the `<video>` element the caller renders.
* @param media    - Video handle from {@link useVideo}.
* @param options  - Auto-play toggle.
*/
function useVideoPlayer(videoRef, media, options) {
	const autoPlay = options?.autoPlay ?? false;
	const [status, setStatus] = (0, import_react.useState)("idle");
	const [error, setError] = (0, import_react.useState)(void 0);
	const [currentTime, setCurrentTime] = (0, import_react.useState)(0);
	const [duration, setDuration] = (0, import_react.useState)(void 0);
	const statusRef = (0, import_react.useRef)("idle");
	(0, import_react.useEffect)(() => {
		statusRef.current = status;
	}, [status]);
	const shouldPlayRef = (0, import_react.useRef)(false);
	const pendingResolveRef = (0, import_react.useRef)(null);
	const pendingRejectRef = (0, import_react.useRef)(null);
	const resolvePending = (0, import_react.useCallback)(() => {
		const resolve = pendingResolveRef.current;
		pendingResolveRef.current = null;
		pendingRejectRef.current = null;
		resolve?.();
	}, []);
	const rejectPending = (0, import_react.useCallback)((err) => {
		const reject = pendingRejectRef.current;
		pendingResolveRef.current = null;
		pendingRejectRef.current = null;
		reject?.(err);
	}, []);
	(0, import_react.useEffect)(() => {
		if (status === "finished" || status === "paused" || status === "idle") resolvePending();
		else if (status === "error") rejectPending(error ?? /* @__PURE__ */ new Error("playback error"));
	}, [
		status,
		error,
		resolvePending,
		rejectPending
	]);
	const play = (0, import_react.useCallback)(() => {
		if (media == null) return;
		if (statusRef.current === "error") return;
		shouldPlayRef.current = true;
		const video = videoRef.current;
		if (video == null) {
			setStatus("buffering");
			return;
		}
		video.play().catch((err) => {
			setError(err);
			setStatus("error");
		});
	}, [media, videoRef]);
	const pause = (0, import_react.useCallback)(() => {
		shouldPlayRef.current = false;
		videoRef.current?.pause();
		if (statusRef.current === "playing" || statusRef.current === "buffering") setStatus("paused");
	}, [videoRef]);
	const stop = (0, import_react.useCallback)(() => {
		shouldPlayRef.current = false;
		const video = videoRef.current;
		if (video != null) {
			video.pause();
			video.currentTime = 0;
		}
		setCurrentTime(0);
		setStatus(media == null ? "idle" : "paused");
	}, [videoRef, media]);
	const reset = (0, import_react.useCallback)(() => {
		stop();
		setError(void 0);
		setDuration(void 0);
		setStatus("idle");
	}, [stop]);
	const toggle = (0, import_react.useCallback)(() => {
		if (statusRef.current === "playing") pause();
		else play();
	}, [play, pause]);
	const playToEnd = (0, import_react.useCallback)(() => {
		pendingResolveRef.current?.();
		pendingResolveRef.current = null;
		pendingRejectRef.current = null;
		return new Promise((resolve, reject) => {
			pendingResolveRef.current = resolve;
			pendingRejectRef.current = reject;
			play();
		});
	}, [play]);
	const seek = (0, import_react.useCallback)((seconds) => {
		const video = videoRef.current;
		if (video == null) return;
		video.currentTime = seconds;
		setCurrentTime(seconds);
	}, [videoRef]);
	(0, import_react.useEffect)(() => {
		if (media?.error == null) return;
		setError(new Error(media.error.message));
		setStatus("error");
	}, [media]);
	(0, import_react.useEffect)(() => {
		if (media == null) {
			setStatus("idle");
			setError(void 0);
			setCurrentTime(0);
			setDuration(void 0);
			return;
		}
		setError(void 0);
		setStatus("buffering");
		setCurrentTime(0);
		setDuration(void 0);
		let cancelled = false;
		const video = videoRef.current;
		media.objectURL.then((resolved) => {
			if (cancelled) return;
			if (video == null) return;
			video.src = resolved;
			if (shouldPlayRef.current || autoPlay) video.play().catch((err) => {
				setError(err);
				setStatus("error");
			});
			else setStatus("paused");
		}, () => {
			if (!cancelled) {
				setError(/* @__PURE__ */ new Error("media failed to materialise"));
				setStatus("error");
			}
		});
		if (video == null) return () => {
			cancelled = true;
			try {
				media.revoke();
			} catch {}
		};
		const onPlay = () => {
			if (statusRef.current !== "error") setStatus("playing");
		};
		const onPause = () => {
			if (video.ended) return;
			if (statusRef.current === "playing") setStatus("paused");
		};
		const onEnded = () => {
			setStatus("finished");
		};
		const onTimeUpdate = () => {
			setCurrentTime(video.currentTime);
		};
		const onLoadedMetadata = () => {
			if (Number.isFinite(video.duration)) setDuration(video.duration);
		};
		const onError = () => {
			setError(/* @__PURE__ */ new Error("HTMLVideoElement error"));
			setStatus("error");
		};
		video.addEventListener("play", onPlay);
		video.addEventListener("pause", onPause);
		video.addEventListener("ended", onEnded);
		video.addEventListener("timeupdate", onTimeUpdate);
		video.addEventListener("loadedmetadata", onLoadedMetadata);
		video.addEventListener("error", onError);
		return () => {
			cancelled = true;
			video.removeEventListener("play", onPlay);
			video.removeEventListener("pause", onPause);
			video.removeEventListener("ended", onEnded);
			video.removeEventListener("timeupdate", onTimeUpdate);
			video.removeEventListener("loadedmetadata", onLoadedMetadata);
			video.removeEventListener("error", onError);
			try {
				video.pause();
				video.removeAttribute("src");
				video.load();
			} catch {}
			try {
				media.revoke();
			} catch {}
		};
	}, [
		media,
		videoRef,
		autoPlay
	]);
	return {
		status,
		play,
		pause,
		stop,
		toggle,
		reset,
		playToEnd,
		currentTime,
		duration,
		seek,
		error
	};
}
//#endregion
//#region node_modules/@langchain/react/dist/suspense-stream.js
var suspenseEntries = /* @__PURE__ */ new Map();
function suspenseKey(options) {
	if (options.threadId == null) return null;
	return `${options.apiUrl ?? "_"}::${options.assistantId ?? "_"}::${options.threadId}`;
}
function useSuspenseStream(options) {
	const key = suspenseKey(options);
	const stream = useStream(options);
	if (key != null && !suspenseEntries.has(key)) {
		const entry = {
			promise: stream.hydrationPromise.then(() => {
				entry.settled = true;
			}, (error) => {
				entry.settled = true;
				entry.error = error instanceof Error ? error : new Error(String(error));
				throw entry.error;
			}),
			settled: false
		};
		suspenseEntries.set(key, entry);
	}
	const entry = key != null ? suspenseEntries.get(key) : void 0;
	if (entry && !entry.settled) throw entry.promise;
	if (entry?.error != null) throw entry.error;
	if (stream.error != null && !stream.isLoading) throw stream.error instanceof Error ? stream.error : new Error(String(stream.error));
	return {
		get values() {
			return stream.values;
		},
		get messages() {
			return stream.messages;
		},
		get toolCalls() {
			return stream.toolCalls;
		},
		get interrupt() {
			return stream.interrupt;
		},
		get interrupts() {
			return stream.interrupts;
		},
		get subagents() {
			return stream.subagents;
		},
		get subgraphs() {
			return stream.subgraphs;
		},
		get subgraphsByNode() {
			return stream.subgraphsByNode;
		},
		submit: stream.submit,
		stop: stream.stop,
		disconnect: stream.disconnect,
		respond: stream.respond,
		getThread: stream.getThread,
		get client() {
			return stream.client;
		},
		get assistantId() {
			return stream.assistantId;
		},
		get threadId() {
			return stream.threadId;
		},
		get error() {
			return stream.error;
		},
		get isStreaming() {
			return stream.isLoading;
		}
	};
}
//#endregion
//#region node_modules/@langchain/react/dist/context.js
var import_jsx_runtime = require_jsx_runtime();
var StreamContext = (0, import_react.createContext)(null);
/**
* Provides a shared {@link useStream} instance to all descendants via
* React Context.
*
* Use `StreamProvider` when multiple components in a subtree need
* access to the same stream state (messages, loading status, errors,
* interrupts, …) without prop drilling.
*
* @example
* ```tsx
* import { StreamProvider, useStreamContext } from "@langchain/react";
*
* function App() {
*   return (
*     <StreamProvider assistantId="agent" apiUrl="http://localhost:2024">
*       <ChatHeader />
*       <MessageList />
*       <MessageInput />
*     </StreamProvider>
*   );
* }
*
* function ChatHeader() {
*   const { isLoading, error } = useStreamContext();
*   return (
*     <header>
*       {isLoading && <span>Thinking...</span>}
*       {error && <span>Error</span>}
*     </header>
*   );
* }
* ```
*
* Multiple providers can be nested for multi-agent scenarios:
*
* @example
* ```tsx
* <StreamProvider assistantId="researcher" apiUrl="http://localhost:2024">
*   <ResearchPanel />
* </StreamProvider>
* <StreamProvider assistantId="writer" apiUrl="http://localhost:2024">
*   <WriterPanel />
* </StreamProvider>
* ```
*/
function StreamProvider(props) {
	const { children, ...options } = props;
	const stream = useStream(options);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(StreamContext.Provider, {
		value: stream,
		children
	});
}
/**
* Accesses the shared stream instance from the nearest
* {@link StreamProvider}. Throws if called outside of one.
*
* @example
* ```tsx
* function MessageList() {
*   const { messages } = useStreamContext();
*   return messages.map((m, i) => <div key={m.id ?? i}>{String(m.content)}</div>);
* }
* ```
*
* @example With a type parameter for full type safety:
* ```tsx
* import type { agent } from "./agent";
*
* function Chat() {
*   const { toolCalls } = useStreamContext<typeof agent>();
* }
* ```
*/
function useStreamContext() {
	const context = (0, import_react.useContext)(StreamContext);
	if (context === null) throw new Error("useStreamContext must be used within a <StreamProvider>. Wrap your component tree with <StreamProvider> or use useStream() directly.");
	return context;
}
//#endregion
export { useValues as _, useAudioPlayer as a, STREAM_CONTROLLER as b, useChannel as c, useFiles as d, useImages as f, useToolCalls as g, useSubmissionQueue as h, useVideoPlayer as i, useChannelEffect as l, useMessages as m, useStreamContext as n, useMediaURL as o, useMessageMetadata as p, useSuspenseStream as r, useAudio as s, StreamProvider as t, useExtension as u, useVideo as v, useStream as x, useProjection as y };

//# sourceMappingURL=dist-CB9mQE60.js.map