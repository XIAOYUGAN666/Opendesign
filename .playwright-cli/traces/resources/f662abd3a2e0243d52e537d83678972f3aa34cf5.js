import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { H as getExternalStoreMessages, J as useAuiState, S as useExternalStoreRuntime, St as useState$1, W as generateId, Y as useAui, _t as useEffect$1, m as useCloudThreadListAdapter, n as pickExternalStoreSharedOptions, v as useRemoteThreadListRuntime, x as useExternalMessageConverter, xt as useRef$1, y as stepStreamingTiming } from "/node_modules/.vite/deps/dist-CJvs4kO3.js?v=0cbe1635";
import { b as STREAM_CONTROLLER, c as useChannel, x as useStream } from "/node_modules/.vite/deps/dist-CB9mQE60.js?v=0cbe1635";
//#region node_modules/@assistant-ui/core/dist/react/runtimes/useStreamingTiming.js
/**
* Tracks per-message streaming timing client-side and returns finalized
* `MessageTiming` keyed by message id.
*
* Observes `isRunning` transitions and content growth through the provided
* `accessors`, which adapt the hook to a runtime's message shape. Timing is
* finalized when streaming ends; adapters thread the result into
* `useExternalMessageConverter` metadata as `messageTiming`.
*
* @example
* ```ts
* const messageTiming = useStreamingTiming(messages, isRunning, {
*   getAssistantMessageId: (msgs) => msgs.findLast((m) => m.role === "assistant")?.id,
*   getTextLength: (msgs, id) => msgs.find((m) => m.id === id)?.content?.length ?? 0,
*   getToolCallCount: (msgs, id) => msgs.find((m) => m.id === id)?.tool_calls?.length ?? 0,
* });
* ```
*/
var useStreamingTiming = (messages, isRunning, accessors, options) => {
	const [timings, setTimings] = useState$1({});
	const stateRef = useRef$1(null);
	const accessorsRef = useRef$1(accessors);
	accessorsRef.current = accessors;
	const optionsRef = useRef$1(options);
	optionsRef.current = options;
	useEffect$1(() => {
		const result = stepStreamingTiming(stateRef.current, messages, isRunning, accessorsRef.current, optionsRef.current);
		stateRef.current = result.state;
		if (Object.keys(result.timings).length > 0) setTimings((prev) => ({
			...prev,
			...result.timings
		}));
	}, [messages, isRunning]);
	return timings;
};
//#endregion
//#region node_modules/@assistant-ui/core/dist/react/runtimes/createRuntimeExtras.js
/** @deprecated Internal API for external-store adapter authors. Not part of the public API; may change or be removed without notice. */
var createRuntimeExtras = (runtimeName) => {
	const brand = Symbol(`${runtimeName} extras`);
	const is = (extras) => typeof extras === "object" && extras !== null && brand in extras;
	const assert = (extras) => {
		if (!is(extras)) throw new Error(`The current thread is not backed by the ${runtimeName} runtime.`);
		return extras;
	};
	const provide = (value) => {
		Object.defineProperty(value, brand, {
			value: true,
			enumerable: false,
			configurable: true
		});
		return value;
	};
	const tryGet = (extras) => is(extras) ? extras : void 0;
	const get = (client) => assert(client.thread().getState().extras);
	function use(select, ...rest) {
		const hasFallback = rest.length > 0;
		const fallback = rest[0];
		return useAuiState((s) => {
			const extras = s.thread.extras;
			if (is(extras)) return select ? select(extras) : extras;
			if (hasFallback) return fallback;
			return assert(extras);
		});
	}
	return {
		provide,
		is,
		tryGet,
		get,
		use
	};
};
//#endregion
//#region node_modules/@assistant-ui/react-langchain/dist/convertMessages.js
var uiMessageToDataPart = (ui) => ({
	type: "data",
	name: ui.name,
	data: ui.props
});
var getMessageType = (message) => {
	if (typeof message._getType === "function") return message._getType();
	if ("type" in message) return message.type;
	throw new Error("Cannot determine message type");
};
var contentToParts = (content) => {
	if (typeof content === "string") return [{
		type: "text",
		text: content
	}];
	return content.map((part) => {
		switch (part.type) {
			case "text":
			case "text_delta": return {
				type: "text",
				text: part.text
			};
			case "image_url": {
				const image = typeof part.image_url === "string" ? part.image_url : part.image_url?.url;
				if (!image) return null;
				return {
					type: "image",
					image
				};
			}
			case "file": return {
				type: "file",
				filename: part.metadata?.filename ?? "file",
				data: part.data,
				mimeType: part.mime_type
			};
			case "thinking": return {
				type: "reasoning",
				text: part.thinking
			};
			case "reasoning": return {
				type: "reasoning",
				text: part.summary?.map((s) => s?.text ?? "").join("\n\n\n") ?? part.reasoning ?? ""
			};
			case "tool_use":
			case "input_json_delta": return null;
			default: return null;
		}
	}).filter((p) => p !== null);
};
var getCustomMetadata = (additionalKwargs) => additionalKwargs?.metadata ?? {};
var getStringContent = (content) => {
	if (typeof content === "string") return content;
	return content.filter((c) => c.type === "text").map((c) => c.text).join("");
};
var convertLangChainBaseMessage = (message, metadata = {}) => {
	switch (getMessageType(message)) {
		case "system": return {
			role: "system",
			id: message.id,
			content: [{
				type: "text",
				text: getStringContent(message.content)
			}],
			metadata: { custom: getCustomMetadata(message.additional_kwargs) }
		};
		case "human": return {
			role: "user",
			id: message.id,
			content: contentToParts(message.content),
			metadata: { custom: getCustomMetadata(message.additional_kwargs) }
		};
		case "ai": {
			const toolCallParts = message.tool_calls?.map((tc) => ({
				type: "tool-call",
				toolCallId: tc.id,
				toolName: tc.name,
				args: tc.args,
				argsText: JSON.stringify(tc.args)
			})) ?? [];
			const assistantStatus = typeof message.status === "object" ? message.status : void 0;
			const uiDataParts = (message.id ? metadata.uiMessagesByParent?.get(message.id)?.map(uiMessageToDataPart) : void 0) ?? [];
			const timing = metadata.messageTiming?.[message.id ?? ""];
			return {
				role: "assistant",
				id: message.id,
				content: [
					...contentToParts(message.content),
					...toolCallParts,
					...uiDataParts
				],
				metadata: {
					custom: getCustomMetadata(message.additional_kwargs),
					...timing && { timing }
				},
				...assistantStatus && { status: assistantStatus }
			};
		}
		case "tool": return {
			role: "tool",
			toolName: message.name ?? "",
			toolCallId: message.tool_call_id ?? "",
			result: message.content,
			artifact: message.artifact,
			isError: message.status === "error"
		};
		default: return {
			role: "system",
			id: message.id,
			content: [{
				type: "text",
				text: typeof message.content === "string" ? message.content : JSON.stringify(message.content)
			}]
		};
	}
};
var getMessageContent = (msg) => {
	const allContent = [...msg.content, ...msg.attachments?.flatMap((a) => a.content) ?? []];
	const hasNonText = allContent.some((part) => part.type === "file" || part.type === "image");
	const hasText = allContent.some((part) => part.type === "text");
	if (hasNonText && !hasText) allContent.unshift({
		type: "text",
		text: " "
	});
	const content = allContent.map((part) => {
		const type = part.type;
		switch (type) {
			case "text": return {
				type: "text",
				text: part.text
			};
			case "image": return {
				type: "image_url",
				image_url: { url: part.image }
			};
			case "file": return {
				type: "file",
				data: part.data,
				mime_type: part.mimeType,
				metadata: { filename: part.filename ?? "file" },
				source_type: "base64"
			};
			case "tool-call": throw new Error("Tool call appends are not supported.");
			default: throw new Error(`Unsupported append message part type: ${type}`);
		}
	});
	if (content.length === 1 && content[0]?.type === "text") return content[0].text ?? "";
	return content;
};
//#endregion
//#region node_modules/@assistant-ui/react-langchain/dist/runtimeExtras.js
var langChainExtras = createRuntimeExtras("useStreamRuntime");
//#endregion
//#region node_modules/@assistant-ui/react-langchain/dist/hooks.js
var EMPTY_TOOL_CALLS = [];
var EMPTY_INTERRUPTS = [];
var EMPTY_SUBAGENTS = /* @__PURE__ */ new Map();
var EMPTY_SUBGRAPHS = /* @__PURE__ */ new Map();
/**
* Read the current LangGraph interrupt state from the runtime extras.
*/
var useLangChainInterruptState = () => langChainExtras.use((e) => e.interrupt, void 0);
/**
* Read every interrupt pending at the current checkpoint, each with `id`
* and `value`. Defaults to an empty array. Pair with `useLangChainRespondAll`
* (keyed by interrupt id) to resolve several at once.
*/
var useLangChainInterrupts = () => langChainExtras.use((e) => e.interrupts ?? EMPTY_INTERRUPTS, EMPTY_INTERRUPTS);
/** Read the last run/hydration error from the runtime extras. */
var useLangChainError = () => langChainExtras.use((e) => e.error, void 0);
/**
* Read the root tool calls assembled by `useStream` from the `tools`
* channel. Defaults to an empty array, so consumers can `.map` without
* a guard. Useful for rendering pending/streamed tool calls and
* approval UIs.
*/
var useLangChainToolCalls = () => langChainExtras.use((e) => e.toolCalls ?? EMPTY_TOOL_CALLS, EMPTY_TOOL_CALLS);
/** Subagents discovered on the current run (multi-agent graphs). */
var useLangChainSubagents = () => langChainExtras.use((e) => e.subagents ?? EMPTY_SUBAGENTS, EMPTY_SUBAGENTS);
/** Subgraphs discovered on the current run. */
var useLangChainSubgraphs = () => langChainExtras.use((e) => e.subgraphs ?? EMPTY_SUBGRAPHS, EMPTY_SUBGRAPHS);
/**
* The underlying `useStream` handle, for advanced views — pass it to v1's
* `useMessages(stream, target)` / `useToolCalls(stream, target)` with a
* subagent/subgraph from `useLangChainSubagents` / `useLangChainSubgraphs`.
* `undefined` outside the runtime provider.
*/
var useLangChainStream = () => langChainExtras.use((e) => e.stream, void 0);
/**
* Returns a function to submit raw state updates to the LangGraph agent,
* bypassing the normal message flow. Useful for sending interrupt resume
* commands.
*/
var useLangChainSubmit = () => {
	const aui = useAui();
	return (values, options) => langChainExtras.get(aui).submit(values, options);
};
/**
* Resume a LangGraph interrupt with a response payload via
* `useStream().respond`. Preferred over `useLangChainSendCommand`; it
* carries the response cleanly and handles interrupt namespaces.
*/
var useLangChainRespond = () => {
	const aui = useAui();
	return (response, options) => langChainExtras.get(aui).respond(response, options);
};
/**
* Resume several LangGraph interrupts pending at the same checkpoint in
* one run via `useStream().respondAll`. Use when a run pauses on multiple
* interrupts at once; sequential `useLangChainRespond` calls can't service
* them (the first resume starts a run, stranding the rest).
*/
var useLangChainRespondAll = () => {
	const aui = useAui();
	return (responsesById, options) => langChainExtras.get(aui).respondAll(responsesById, options);
};
/**
* Submit a list of LangChain-shaped messages on the current thread.
* Parity helper for migrating from `useLangGraphSend`. Routes to
* `useStream().submit({ [messagesKey]: messages }, options)`.
*/
var useLangChainSend = () => {
	const aui = useAui();
	return (messages, options) => {
		const extras = langChainExtras.get(aui);
		return extras.submit({ [extras.messagesKey]: messages }, options);
	};
};
/**
* Submit a `useStream` command (e.g. interrupt resume). Parity helper
* for migrating from `useLangGraphSendCommand`. Note that v1's command
* shape (`{ resume?, goto?, update? }`) differs from the legacy
* `{ resume: string }` form; to carry a payload, use the input or
* `stream.respond` instead.
*/
var useLangChainSendCommand = () => {
	const submit = useLangChainSubmit();
	return (command) => submit(null, { command });
};
function useLangChainState(key, defaultValue) {
	return langChainExtras.use((e) => {
		const value = e.values[key];
		return value !== void 0 ? value : defaultValue;
	}, defaultValue);
}
//#endregion
//#region node_modules/@assistant-ui/react-langchain/dist/streamingTiming.js
var findAiMessage = (messages, messageId) => messages.find((m) => getMessageType(m) === "ai" && m.id === messageId);
var reasoningTextLength = (part) => {
	if (part.summary && part.summary.length > 0) return part.summary.map((s) => s?.text ?? "").join("\n\n\n").length;
	return part.reasoning?.length ?? 0;
};
var getTextLength = (messages, messageId) => {
	const m = findAiMessage(messages, messageId);
	if (!m) return 0;
	const content = m.content;
	if (typeof content === "string") return content.length;
	if (!Array.isArray(content)) return 0;
	let len = 0;
	for (const part of content) switch (part.type) {
		case "text":
		case "text_delta":
			if (typeof part.text === "string") len += part.text.length;
			break;
		case "thinking":
			if (typeof part.thinking === "string") len += part.thinking.length;
			break;
		case "reasoning":
			len += reasoningTextLength(part);
			break;
	}
	return len;
};
var getToolCallCount = (messages, messageId) => findAiMessage(messages, messageId)?.tool_calls?.length ?? 0;
var getAssistantMessageId = (messages) => {
	for (let i = messages.length - 1; i >= 0; i--) {
		const m = messages[i];
		if (m && getMessageType(m) === "ai" && m.id) return m.id;
	}
};
var langChainStreamingTimingAccessors = {
	getAssistantMessageId,
	getTextLength,
	getToolCallCount
};
/**
* Tracks per-message streaming timing for LangChain messages. Delegates to
* the shared `useStreamingTiming` primitive in `@assistant-ui/core/react`,
* adapted to the `LangChainBaseMessage` shape (`_getType() -> "ai"`, content
* blocks including text/thinking/reasoning, `tool_calls`).
*/
var useLangChainStreamingTiming = (messages, isRunning) => useStreamingTiming(messages, isRunning, langChainStreamingTimingAccessors);
//#endregion
//#region node_modules/@assistant-ui/react-langchain/dist/uiMessages.js
var isUIUpdate = (value) => {
	if (Array.isArray(value)) return value.length > 0 && value.every(isUIUpdate);
	if (value == null || typeof value !== "object") return false;
	const v = value;
	if (typeof v.id !== "string") return false;
	if (v.type === "remove-ui") return true;
	return v.type === "ui" && typeof v.name === "string" && typeof v.props === "object" && v.props !== null;
};
var applyUIUpdate = (list, update) => {
	const events = Array.isArray(update) ? update : [update];
	let next = list.slice();
	for (const event of events) {
		if (event.type === "remove-ui") {
			next = next.filter((ui) => ui.id !== event.id);
			continue;
		}
		const index = next.findIndex((ui) => ui.id === event.id);
		if (index === -1) {
			next.push(event);
			continue;
		}
		next[index] = event.metadata?.merge === true ? {
			...event,
			props: {
				...next[index].props,
				...event.props
			}
		} : event;
	}
	return next;
};
/**
* Pulls a UI update out of a raw `custom`-channel event. The graph writes the
* `UIMessage` straight to the channel, so it lands at `params.data`; some
* transports wrap it one level deeper at `params.data.payload`.
*/
var extractUIUpdate = (event) => {
	const data = event?.params?.data;
	if (isUIUpdate(data)) return data;
	const payload = data?.payload;
	if (isUIUpdate(payload)) return payload;
};
var foldUIUpdates = (events) => {
	let acc = [];
	for (const event of events) {
		const update = extractUIUpdate(event);
		if (update) acc = applyUIUpdate(acc, update);
	}
	return acc;
};
/**
* Merges live-streamed UI with the state snapshot. The snapshot is
* authoritative by id: once a UI lands in graph state it supersedes its live
* copy. A consequence is that a live `remove-ui` is overridden while the
* snapshot still contains that id; the removal only takes visible effect once
* the snapshot catches up.
*/
var mergeUIMessages = (live, snapshot) => {
	const byId = /* @__PURE__ */ new Map();
	for (const ui of live) byId.set(ui.id, ui);
	if (Array.isArray(snapshot)) for (const ui of snapshot) byId.set(ui.id, ui);
	return [...byId.values()];
};
//#endregion
//#region node_modules/@assistant-ui/react-langchain/dist/findForkCheckpointInHistory.js
var findForkCheckpointInHistory = async (client, threadId, messagesUpToParent, messagesKey, pageSize = 100) => {
	if (!messagesUpToParent.every((m) => typeof m.id === "string")) return null;
	const scanned = /* @__PURE__ */ new Set();
	let before;
	for (;;) {
		const page = await client.threads.getHistory(threadId, before ? {
			limit: pageSize,
			before
		} : { limit: pageSize });
		let oldestCheckpointId;
		let advanced = false;
		for (const state of page) {
			const checkpointId = state.checkpoint?.checkpoint_id;
			if (typeof checkpointId === "string") {
				oldestCheckpointId = checkpointId;
				if (!scanned.has(checkpointId)) {
					scanned.add(checkpointId);
					advanced = true;
				}
			}
			const stateMessages = state.values?.[messagesKey];
			if (!Array.isArray(stateMessages) || stateMessages.length !== messagesUpToParent.length) continue;
			if (!stateMessages.every((m) => typeof m.id === "string")) continue;
			if (messagesUpToParent.every((m, i) => m.id === stateMessages[i]?.id) && checkpointId) return checkpointId;
		}
		if (page.length < pageSize || oldestCheckpointId === void 0 || !advanced) return null;
		before = { configurable: { checkpoint_id: oldestCheckpointId } };
	}
};
//#endregion
//#region node_modules/@assistant-ui/react-langchain/dist/resolveForkCheckpoint.js
/**
* Hydration seeds every message with the head's parent checkpoint, so only the
* head's recorded fork checkpoint is reliable; older turns are matched against
* server history by message id. A `null` `parentId` edits the first human
* message and forks from the thread's initial (empty-message) checkpoint.
*/
var resolveForkCheckpoint = async (client, threadId, messages, parentId, sourceId, metadata, messagesKey) => {
	const lastMessage = messages[messages.length - 1];
	let checkpointId = sourceId != null && lastMessage?.id === sourceId ? metadata?.get(sourceId)?.parentCheckpointId ?? null : null;
	if (!checkpointId) {
		const parentIndex = parentId == null ? -1 : messages.findIndex((m) => m.id === parentId);
		if (parentId != null && parentIndex === -1) return null;
		try {
			checkpointId = await findForkCheckpointInHistory(client, threadId, messages.slice(0, parentIndex + 1), messagesKey);
		} catch {
			return null;
		}
	}
	return checkpointId;
};
//#endregion
//#region node_modules/@assistant-ui/react-langchain/dist/useStreamRuntime.js
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var UI_CUSTOM_CHANNELS = ["custom"];
var runConfigToSubmitOptions = (runConfig) => runConfig?.custom ? { config: { configurable: runConfig.custom } } : void 0;
/**
* Group the graph's accumulated `UIMessage`s by the assistant message they
* belong to. Non-array state and entries without a parent link are dropped.
* The parent id comes from `metadata.message_id` (Python SDK) or
* `metadata.id` (JS SDK).
*/
var groupUIMessagesByParent = (value) => {
	const map = /* @__PURE__ */ new Map();
	if (!Array.isArray(value)) return map;
	for (const ui of value) {
		const parentId = ui.metadata?.message_id ?? ui.metadata?.id;
		if (!parentId) continue;
		const existing = map.get(parentId);
		if (existing) existing.push(ui);
		else map.set(parentId, [ui]);
	}
	return map;
};
var getPendingToolCalls = (messages) => {
	const pending = /* @__PURE__ */ new Map();
	for (const m of messages) {
		const type = getMessageType(m);
		if (type === "ai") for (const tc of m.tool_calls ?? []) pending.set(tc.id, tc);
		else if (type === "tool" && m.tool_call_id) pending.delete(m.tool_call_id);
	}
	return [...pending.values()];
};
var toStagedHumanMessage = (msg, id = generateId()) => ({
	id,
	_getType: () => "human",
	content: getMessageContent(msg)
});
var truncateLangChainBaseMessages = (threadMessages, parentId) => {
	if (parentId === null) return [];
	const parentIndex = threadMessages.findIndex((m) => m.id === parentId);
	if (parentIndex === -1) return [];
	const truncated = [];
	for (let i = 0; i <= parentIndex && i < threadMessages.length; i++) truncated.push(...getExternalStoreMessages(threadMessages[i]));
	return truncated;
};
var useStreamThreadRuntime = (options) => {
	const { adapters, autoCancelPendingToolCalls, unstable_allowCancellation } = options;
	const messagesKey = options.messagesKey ?? "messages";
	const uiStateKey = options.uiStateKey ?? "ui";
	const externalId = useAuiState((s) => s.threadListItem.externalId);
	options.threadId = externalId;
	const stream = useStream(options);
	const [stagedMessages, setStagedMessages] = (0, import_react.useState)(null);
	const [toolStatuses, setToolStatuses] = (0, import_react.useState)({});
	const hasExecutingTools = Object.values(toolStatuses).some((s) => s?.type === "executing");
	const effectiveIsRunning = stream.isLoading || hasExecutingTools;
	const uiStateValue = stream.values[uiStateKey];
	const customEvents = useChannel(stream, UI_CUSTOM_CHANNELS);
	const liveUiMessages = (0, import_react.useMemo)(() => foldUIUpdates(customEvents), [customEvents]);
	const mergedUiMessages = (0, import_react.useMemo)(() => mergeUIMessages(liveUiMessages, uiStateValue), [liveUiMessages, uiStateValue]);
	const visibleMessages = stagedMessages ?? stream.messages;
	const messageTiming = useLangChainStreamingTiming(visibleMessages, effectiveIsRunning);
	const threadMessages = useExternalMessageConverter({
		callback: (0, import_react.useMemo)(() => {
			const uiMessagesByParent = groupUIMessagesByParent(mergedUiMessages);
			return (message, metadata) => convertLangChainBaseMessage(message, {
				...metadata,
				uiMessagesByParent,
				messageTiming
			});
		}, [mergedUiMessages, messageTiming]),
		messages: visibleMessages,
		isRunning: effectiveIsRunning
	});
	const streamRef = (0, import_react.useRef)(stream);
	streamRef.current = stream;
	const visibleMessagesRef = (0, import_react.useRef)(visibleMessages);
	visibleMessagesRef.current = visibleMessages;
	const threadMessagesRef = (0, import_react.useRef)(threadMessages);
	threadMessagesRef.current = threadMessages;
	const stagedMessagesRef = (0, import_react.useRef)(/* @__PURE__ */ new Map());
	const stagedBaseMessagesRef = (0, import_react.useRef)(null);
	(0, import_react.useEffect)(() => {
		if (stagedMessagesRef.current.size === 0) return;
		const baseMessages = stagedBaseMessagesRef.current ?? stream.messages;
		const baseMessageIds = new Set(baseMessages.flatMap((message) => message.id ? [message.id] : []));
		const remainingStagedMessages = [];
		const seenStagedIds = /* @__PURE__ */ new Set();
		for (const message of visibleMessagesRef.current) {
			if (!message.id || seenStagedIds.has(message.id)) continue;
			if (baseMessageIds.has(message.id)) continue;
			const staged = stagedMessagesRef.current.get(message.id);
			if (!staged) continue;
			remainingStagedMessages.push(staged.message);
			seenStagedIds.add(message.id);
		}
		if (remainingStagedMessages.length === 0) {
			stagedBaseMessagesRef.current = null;
			visibleMessagesRef.current = baseMessages;
			setStagedMessages(null);
			return;
		}
		const nextMessages = [...baseMessages, ...remainingStagedMessages];
		visibleMessagesRef.current = nextMessages;
		setStagedMessages(nextMessages);
	}, [stream.messages]);
	const getStagedRun = (parentId) => {
		if (!parentId || !stagedMessagesRef.current.has(parentId)) return null;
		const staged = [];
		for (const message of visibleMessagesRef.current) {
			if (message.id && stagedMessagesRef.current.has(message.id)) staged.push(stagedMessagesRef.current.get(message.id).message);
			if (message.id === parentId) break;
		}
		return {
			messages: staged,
			runConfig: stagedMessagesRef.current.get(parentId).runConfig
		};
	};
	const stageUserMessage = (msg) => {
		const stagedMessage = toStagedHumanMessage(msg);
		stagedMessagesRef.current.set(stagedMessage.id, {
			message: stagedMessage,
			runConfig: msg.runConfig
		});
		const nextMessages = [...visibleMessagesRef.current, stagedMessage];
		visibleMessagesRef.current = nextMessages;
		setStagedMessages(nextMessages);
	};
	const extras = (0, import_react.useMemo)(() => langChainExtras.provide({
		interrupt: stream.interrupt,
		interrupts: stream.interrupts,
		toolCalls: stream.toolCalls,
		subagents: stream.subagents,
		subgraphs: stream.subgraphs,
		stream,
		error: stream.error,
		submit: stream.submit,
		respond: stream.respond,
		respondAll: stream.respondAll,
		values: stream.values,
		messagesKey
	}), [stream, messagesKey]);
	return useExternalStoreRuntime({
		...pickExternalStoreSharedOptions(options),
		isRunning: effectiveIsRunning,
		isLoading: stream.isThreadLoading,
		messages: threadMessages,
		adapters,
		extras,
		unstable_enableToolInvocations: true,
		setToolStatuses,
		onNew: async (msg) => {
			if (!(msg.startRun ?? msg.role === "user")) {
				stageUserMessage(msg);
				return;
			}
			const content = getMessageContent(msg);
			const cancellations = autoCancelPendingToolCalls !== false ? getPendingToolCalls(streamRef.current.messages).map((t) => ({
				type: "tool",
				name: t.name,
				tool_call_id: t.id,
				content: JSON.stringify({ cancelled: true }),
				status: "error"
			})) : [];
			await stream.submit({ [messagesKey]: [...cancellations, {
				type: "human",
				content
			}] }, runConfigToSubmitOptions(msg.runConfig));
		},
		onAddToolResult: async ({ toolCallId, toolName, result, isError, artifact }) => {
			await stream.submit({ [messagesKey]: [{
				type: "tool",
				name: toolName,
				tool_call_id: toolCallId,
				content: JSON.stringify(result),
				...artifact !== void 0 && { artifact },
				status: isError ? "error" : "success"
			}] });
		},
		onReload: async (parentId, config) => {
			const stagedRun = getStagedRun(parentId);
			if (stagedRun) {
				const promotedIds = /* @__PURE__ */ new Set();
				for (const message of stagedRun.messages) {
					if (!message.id) continue;
					promotedIds.add(message.id);
					stagedMessagesRef.current.delete(message.id);
				}
				stagedBaseMessagesRef.current = null;
				if (stagedMessagesRef.current.size > 0) {
					const nextMessages = visibleMessagesRef.current.filter((message) => !message.id || !promotedIds.has(message.id));
					visibleMessagesRef.current = nextMessages;
					setStagedMessages(nextMessages);
				} else setStagedMessages(null);
				await stream.submit({ [messagesKey]: stagedRun.messages.map((message) => ({
					id: message.id,
					type: "human",
					content: message.content
				})) }, runConfigToSubmitOptions(config.runConfig ?? stagedRun.runConfig));
				return;
			}
			const threadId = externalId;
			if (!threadId || parentId == null) return;
			const s = streamRef.current;
			const checkpointId = await resolveForkCheckpoint(s.client, threadId, s.messages, parentId, config.sourceId, s[STREAM_CONTROLLER]?.messageMetadataStore?.getSnapshot?.(), messagesKey);
			if (!checkpointId) return;
			await s.submit(null, {
				forkFrom: checkpointId,
				...runConfigToSubmitOptions(config.runConfig)
			});
		},
		onEdit: async (message) => {
			if (!(message.startRun ?? message.role === "user")) {
				const truncated = truncateLangChainBaseMessages(threadMessagesRef.current, message.parentId);
				const stagedMessage = toStagedHumanMessage(message);
				stagedMessagesRef.current.set(stagedMessage.id, {
					message: stagedMessage,
					runConfig: message.runConfig
				});
				stagedBaseMessagesRef.current = truncated;
				const nextMessages = [...truncated, stagedMessage];
				visibleMessagesRef.current = nextMessages;
				setStagedMessages(nextMessages);
				return;
			}
			const threadId = externalId;
			if (!threadId) return;
			const s = streamRef.current;
			const checkpointId = await resolveForkCheckpoint(s.client, threadId, s.messages, message.parentId, message.sourceId, s[STREAM_CONTROLLER]?.messageMetadataStore?.getSnapshot?.(), messagesKey);
			if (!checkpointId) return;
			const content = getMessageContent(message);
			await s.submit({ [messagesKey]: [{
				type: "human",
				content
			}] }, {
				forkFrom: checkpointId,
				...runConfigToSubmitOptions(message.runConfig)
			});
		},
		onCancel: unstable_allowCancellation !== false ? async () => {
			await stream.stop();
		} : void 0
	});
};
/**
* Creates an assistant-ui runtime backed by LangChain's `useStream` hook.
* Accepts the same options as `useStream` from `@langchain/react`, plus
* `cloud` and `adapters`.
*
* @example
* ```tsx
* import { useStreamRuntime } from "@assistant-ui/react-langchain";
* import { AssistantRuntimeProvider, Thread } from "@assistant-ui/react";
*
* function App() {
*   const runtime = useStreamRuntime({
*     assistantId: "agent",
*     apiUrl: "http://localhost:2024",
*   });
*
*   return (
*     <AssistantRuntimeProvider runtime={runtime}>
*       <Thread />
*     </AssistantRuntimeProvider>
*   );
* }
* ```
*/
var useStreamRuntime = (rawOptions) => {
	const { cloud, unstable_threadListAdapter, create, delete: deleteFn, onThreadIdChange, ...options } = rawOptions;
	const optionsRef = (0, import_react.useRef)(options);
	optionsRef.current = options;
	const cloudAdapter = useCloudThreadListAdapter({
		cloud,
		create,
		delete: deleteFn
	});
	return useRemoteThreadListRuntime({
		runtimeHook: function RuntimeHook() {
			return useStreamThreadRuntime(optionsRef.current);
		},
		adapter: unstable_threadListAdapter ?? cloudAdapter,
		allowNesting: true,
		onThreadIdChange
	});
};
//#endregion
export { convertLangChainBaseMessage, useLangChainError, useLangChainInterruptState, useLangChainInterrupts, useLangChainRespond, useLangChainRespondAll, useLangChainSend, useLangChainSendCommand, useLangChainState, useLangChainStream, useLangChainStreamingTiming, useLangChainSubagents, useLangChainSubgraphs, useLangChainSubmit, useLangChainToolCalls, useStreamRuntime };

//# sourceMappingURL=@assistant-ui_react-langchain.js.map