import { i as __toESM, t as __commonJSMin } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
//#region node_modules/assistant-stream/dist/core/AssistantStream.js
var AssistantStream = {
	/**
	* Converts an {@link AssistantStream} into a `Response` using the supplied
	* encoder.
	*
	* The encoder's `headers` are copied onto the response. Pair this with the
	* decoder for the same wire format when consuming the response.
	*/
	toResponse(stream, transformer) {
		return new Response(AssistantStream.toByteStream(stream, transformer), { headers: transformer.headers ?? {} });
	},
	/**
	* Reads an assistant stream from a `Response` body using the supplied
	* decoder.
	*
	* The response body must be present and encoded with the matching assistant
	* stream wire format.
	*/
	fromResponse(response, transformer) {
		return AssistantStream.fromByteStream(response.body, transformer);
	},
	/**
	* Pipes an {@link AssistantStream} through an encoder and returns the
	* resulting byte stream.
	*/
	toByteStream(stream, transformer) {
		return stream.pipeThrough(transformer);
	},
	/**
	* Pipes a byte stream through a decoder and returns normalized
	* {@link AssistantStreamChunk} values.
	*/
	fromByteStream(readable, transformer) {
		return readable.pipeThrough(transformer);
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/utils/promiseWithResolvers.js
var promiseWithResolvers = () => {
	let resolve;
	let reject;
	const promise = new Promise((res, rej) => {
		resolve = res;
		reject = rej;
	});
	if (!resolve || !reject) throw new Error("Failed to create promise");
	return {
		promise,
		resolve,
		reject
	};
};
//#endregion
//#region node_modules/assistant-stream/dist/core/utils/stream/merge.js
var createMergeStream = () => {
	const list = [];
	let sealed = false;
	let controller;
	let currentPull;
	const handlePull = (item) => {
		if (!item.promise) item.promise = item.reader.read().then(({ done, value }) => {
			item.promise = void 0;
			if (done) {
				list.splice(list.indexOf(item), 1);
				if (sealed && list.length === 0) controller.close();
			} else controller.enqueue(value);
			currentPull?.resolve();
			currentPull = void 0;
		}).catch((e) => {
			console.error(e);
			list.forEach((item) => {
				item.reader.cancel();
			});
			list.length = 0;
			controller.error(e);
			currentPull?.reject(e);
			currentPull = void 0;
		});
	};
	return {
		readable: new ReadableStream({
			start(c) {
				controller = c;
			},
			pull() {
				currentPull = promiseWithResolvers();
				list.forEach((item) => {
					handlePull(item);
				});
				return currentPull.promise;
			},
			cancel() {
				list.forEach((item) => {
					item.reader.cancel();
				});
				list.length = 0;
			}
		}),
		isSealed() {
			return sealed;
		},
		seal() {
			sealed = true;
			if (list.length === 0) controller.close();
		},
		addStream(stream) {
			if (sealed) throw new Error("Cannot add streams after the run callback has settled.");
			const item = { reader: stream.getReader() };
			list.push(item);
			handlePull(item);
		},
		enqueue(chunk) {
			this.addStream(new ReadableStream({ start(c) {
				c.enqueue(chunk);
				c.close();
			} }));
		}
	};
};
//#endregion
//#region node_modules/assistant-stream/dist/core/modules/text.js
var TextStreamControllerImpl = class {
	_controller;
	_isClosed = false;
	constructor(controller) {
		this._controller = controller;
	}
	append(textDelta) {
		this._controller.enqueue({
			type: "text-delta",
			path: [],
			textDelta
		});
		return this;
	}
	close() {
		if (this._isClosed) return;
		this._isClosed = true;
		this._controller.enqueue({
			type: "part-finish",
			path: []
		});
		this._controller.close();
	}
};
var createTextStream = (readable) => {
	return new ReadableStream({
		start(c) {
			return readable.start?.(new TextStreamControllerImpl(c));
		},
		pull(c) {
			return readable.pull?.(new TextStreamControllerImpl(c));
		},
		cancel(c) {
			return readable.cancel?.(c);
		}
	});
};
var createTextStreamController = () => {
	let controller;
	return [createTextStream({ start(c) {
		controller = c;
	} }), controller];
};
//#endregion
//#region node_modules/assistant-stream/dist/core/modules/tool-call.js
var ToolCallStreamControllerImpl = class {
	_controller;
	_isClosed = false;
	_mergeTask;
	constructor(_controller) {
		this._controller = _controller;
		const stream = createTextStream({ start: (c) => {
			this._argsTextController = c;
		} });
		let hasArgsText = false;
		this._mergeTask = stream.pipeTo(new WritableStream({ write: (chunk) => {
			switch (chunk.type) {
				case "text-delta":
					hasArgsText = true;
					this._controller.enqueue(chunk);
					break;
				case "part-finish":
					if (!hasArgsText) this._controller.enqueue({
						type: "text-delta",
						textDelta: "{}",
						path: []
					});
					this._controller.enqueue({
						type: "tool-call-args-text-finish",
						path: []
					});
					break;
				default: throw new Error(`Unexpected chunk type: ${chunk.type}`);
			}
		} }));
	}
	get argsText() {
		return this._argsTextController;
	}
	_argsTextController;
	async setResponse(response) {
		this._argsTextController.close();
		await Promise.resolve();
		this._controller.enqueue({
			type: "result",
			path: [],
			...response.artifact !== void 0 ? { artifact: response.artifact } : {},
			result: response.result,
			isError: response.isError ?? false,
			...response.modelContent !== void 0 ? { modelContent: response.modelContent } : {},
			...response.messages !== void 0 ? { messages: response.messages } : {}
		});
	}
	async close() {
		if (this._isClosed) return;
		this._isClosed = true;
		this._argsTextController.close();
		await this._mergeTask;
		this._controller.enqueue({
			type: "part-finish",
			path: []
		});
		this._controller.close();
	}
};
var createToolCallStream = (readable) => {
	return new ReadableStream({
		start(c) {
			return readable.start?.(new ToolCallStreamControllerImpl(c));
		},
		pull(c) {
			return readable.pull?.(new ToolCallStreamControllerImpl(c));
		},
		cancel(c) {
			return readable.cancel?.(c);
		}
	});
};
var createToolCallStreamController = () => {
	let controller;
	return [createToolCallStream({ start(c) {
		controller = c;
	} }), controller];
};
//#endregion
//#region node_modules/assistant-stream/dist/core/utils/Counter.js
var Counter = class {
	value = -1;
	up() {
		return ++this.value;
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/utils/stream/path-utils.js
var PathAppendEncoder = class extends TransformStream {
	constructor(idx) {
		super({ transform(chunk, controller) {
			controller.enqueue({
				...chunk,
				path: [idx, ...chunk.path]
			});
		} });
	}
};
TransformStream;
var PathMergeEncoder = class extends TransformStream {
	constructor(counter) {
		const innerCounter = new Counter();
		const mapping = /* @__PURE__ */ new Map();
		super({ transform(chunk, controller) {
			if (chunk.type === "part-start" && chunk.path.length === 0) mapping.set(innerCounter.up(), counter.up());
			const [idx, ...path] = chunk.path;
			if (idx === void 0) {
				controller.enqueue(chunk);
				return;
			}
			const mappedIdx = mapping.get(idx);
			if (mappedIdx === void 0) throw new Error("Path not found");
			controller.enqueue({
				...chunk,
				path: [mappedIdx, ...path]
			});
		} });
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/utils/stream/PipeableTransformStream.js
var PipeableTransformStream = class extends TransformStream {
	constructor(transform) {
		super();
		const readable = transform(super.readable);
		Object.defineProperty(this, "readable", {
			value: readable,
			writable: false
		});
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/utils/stream/LineDecoderStream.js
var LineDecoderStream = class extends TransformStream {
	buffer = "";
	constructor() {
		super({
			transform: (chunk, controller) => {
				this.buffer += chunk;
				const lines = this.buffer.split("\n");
				for (let i = 0; i < lines.length - 1; i++) {
					const line = lines[i];
					controller.enqueue(line.endsWith("\r") ? line.slice(0, -1) : line);
				}
				this.buffer = lines[lines.length - 1] || "";
			},
			flush: () => {
				if (this.buffer) throw new Error(`Stream ended with an incomplete line: "${this.buffer}"`);
			}
		});
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/serialization/data-stream/serialization.js
var DataStreamChunkEncoder = class extends TransformStream {
	constructor() {
		super({ transform: (chunk, controller) => {
			controller.enqueue(`${chunk.type}:${JSON.stringify(chunk.value)}\n`);
		} });
	}
};
var DataStreamChunkDecoder = class extends TransformStream {
	constructor() {
		super({ transform: (chunk, controller) => {
			const index = chunk.indexOf(":");
			if (index === -1) throw new Error("Invalid stream part");
			controller.enqueue({
				type: chunk.slice(0, index),
				value: JSON.parse(chunk.slice(index + 1))
			});
		} });
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/utils/stream/AssistantMetaTransformStream.js
var AssistantMetaTransformStream = class extends TransformStream {
	constructor() {
		const parts = [];
		super({ transform(chunk, controller) {
			if (chunk.type === "part-start") {
				if (chunk.path.length !== 0) {
					controller.error(/* @__PURE__ */ new Error("Nested parts are not supported"));
					return;
				}
				parts.push(chunk.part);
				controller.enqueue(chunk);
				return;
			}
			if (chunk.type === "text-delta" || chunk.type === "result" || chunk.type === "part-finish" || chunk.type === "tool-call-args-text-finish") {
				if (chunk.path.length !== 1) {
					controller.error(/* @__PURE__ */ new Error(`${chunk.type} chunks must have a path of length 1`));
					return;
				}
				const idx = chunk.path[0];
				if (idx < 0 || idx >= parts.length) {
					controller.error(/* @__PURE__ */ new Error(`Invalid path index: ${idx}`));
					return;
				}
				const part = parts[idx];
				controller.enqueue({
					...chunk,
					meta: part
				});
				return;
			}
			controller.enqueue(chunk);
		} });
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/serialization/data-stream/DataStream.js
var DataStreamEncoder = class extends PipeableTransformStream {
	headers = new Headers({
		"Content-Type": "text/plain; charset=utf-8",
		"x-vercel-ai-data-stream": "v1"
	});
	constructor() {
		super((readable) => {
			const transform = new TransformStream({ transform(chunk, controller) {
				const type = chunk.type;
				switch (type) {
					case "part-start": {
						const part = chunk.part;
						if (part.type === "tool-call") {
							const { type, ...value } = part;
							controller.enqueue({
								type: "b",
								value
							});
						}
						if (part.type === "source") {
							const { type, ...value } = part;
							controller.enqueue({
								type: "h",
								value
							});
						}
						if (part.type === "data") {
							const { type, ...value } = part;
							controller.enqueue({
								type: "aui-data",
								value
							});
						}
						break;
					}
					case "text-delta": {
						const part = chunk.meta;
						switch (part.type) {
							case "text":
								if (part.parentId) controller.enqueue({
									type: "aui-text-delta",
									value: {
										textDelta: chunk.textDelta,
										parentId: part.parentId
									}
								});
								else controller.enqueue({
									type: "0",
									value: chunk.textDelta
								});
								break;
							case "reasoning":
								if (part.parentId) controller.enqueue({
									type: "aui-reasoning-delta",
									value: {
										reasoningDelta: chunk.textDelta,
										parentId: part.parentId
									}
								});
								else controller.enqueue({
									type: "g",
									value: chunk.textDelta
								});
								break;
							case "tool-call":
								controller.enqueue({
									type: "c",
									value: {
										toolCallId: part.toolCallId,
										argsTextDelta: chunk.textDelta
									}
								});
								break;
							default: throw new Error(`Unsupported part type for text-delta: ${part.type}`);
						}
						break;
					}
					case "result": {
						const part = chunk.meta;
						if (part.type !== "tool-call") throw new Error(`Result chunk on non-tool-call part not supported: ${part.type}`);
						controller.enqueue({
							type: "a",
							value: {
								toolCallId: part.toolCallId,
								result: chunk.result,
								artifact: chunk.artifact,
								...chunk.isError ? { isError: chunk.isError } : {}
							}
						});
						break;
					}
					case "step-start": {
						const { type, ...value } = chunk;
						controller.enqueue({
							type: "f",
							value
						});
						break;
					}
					case "step-finish": {
						const { type, ...value } = chunk;
						controller.enqueue({
							type: "e",
							value
						});
						break;
					}
					case "message-finish": {
						const { type, ...value } = chunk;
						controller.enqueue({
							type: "d",
							value
						});
						break;
					}
					case "error":
						controller.enqueue({
							type: "3",
							value: chunk.error
						});
						break;
					case "annotations":
						controller.enqueue({
							type: "8",
							value: chunk.annotations
						});
						break;
					case "data":
						controller.enqueue({
							type: "2",
							value: chunk.data
						});
						break;
					case "update-state":
						controller.enqueue({
							type: "aui-state",
							value: chunk.operations
						});
						break;
					case "tool-call-args-text-finish":
					case "part-finish": break;
					default: throw new Error(`Unsupported chunk type: ${type}`);
				}
			} });
			return readable.pipeThrough(new AssistantMetaTransformStream()).pipeThrough(transform).pipeThrough(new DataStreamChunkEncoder()).pipeThrough(new TextEncoderStream());
		});
	}
};
var TOOL_CALL_ARGS_CLOSING_CHUNKS = [
	"b",
	"9",
	"0",
	"g",
	"h",
	"3",
	"e",
	"d",
	"aui-text-delta",
	"aui-reasoning-delta",
	"aui-data"
];
var DataStreamDecoder = class extends PipeableTransformStream {
	constructor() {
		super((readable) => {
			const toolCallControllers = /* @__PURE__ */ new Map();
			let activeToolCallArgsText;
			const transform = new AssistantTransformStream({
				transform(chunk, controller) {
					const { type, value } = chunk;
					if (TOOL_CALL_ARGS_CLOSING_CHUNKS.includes(type)) {
						activeToolCallArgsText?.close();
						activeToolCallArgsText = void 0;
					}
					switch (type) {
						case "g":
							controller.appendReasoning(value);
							break;
						case "0":
							controller.appendText(value);
							break;
						case "aui-text-delta":
							controller.withParentId(value.parentId).appendText(value.textDelta);
							break;
						case "aui-reasoning-delta":
							controller.withParentId(value.parentId).appendReasoning(value.reasoningDelta);
							break;
						case "b": {
							const { toolCallId, toolName, parentId } = value;
							const ctrl = parentId ? controller.withParentId(parentId) : controller;
							if (toolCallControllers.has(toolCallId)) throw new Error(`Encountered duplicate tool call id: ${toolCallId}`);
							const toolCallController = ctrl.addToolCallPart({
								toolCallId,
								toolName
							});
							toolCallControllers.set(toolCallId, toolCallController);
							activeToolCallArgsText = toolCallController.argsText;
							break;
						}
						case "c": {
							const { toolCallId, argsTextDelta } = value;
							const toolCallController = toolCallControllers.get(toolCallId);
							if (!toolCallController) throw new Error(`Encountered tool call with unknown id: ${toolCallId}`);
							toolCallController.argsText.append(argsTextDelta);
							break;
						}
						case "a": {
							const { toolCallId, artifact, result, isError } = value;
							const toolCallController = toolCallControllers.get(toolCallId);
							if (!toolCallController) throw new Error(`Encountered tool call result with unknown id: ${toolCallId}`);
							toolCallController.setResponse({
								artifact,
								result,
								isError
							});
							break;
						}
						case "9": {
							const { toolCallId, toolName, args } = value;
							let toolCallController = toolCallControllers.get(toolCallId);
							if (toolCallController) toolCallController.argsText.close();
							else {
								toolCallController = controller.addToolCallPart({
									toolCallId,
									toolName,
									args
								});
								toolCallControllers.set(toolCallId, toolCallController);
							}
							break;
						}
						case "d":
							controller.enqueue({
								type: "message-finish",
								path: [],
								...value
							});
							break;
						case "f":
							controller.enqueue({
								type: "step-start",
								path: [],
								...value
							});
							break;
						case "e":
							controller.enqueue({
								type: "step-finish",
								path: [],
								...value
							});
							break;
						case "2":
							controller.enqueue({
								type: "data",
								path: [],
								data: value
							});
							break;
						case "8":
							controller.enqueue({
								type: "annotations",
								path: [],
								annotations: value
							});
							break;
						case "h": {
							const { parentId, ...sourceData } = value;
							(parentId ? controller.withParentId(parentId) : controller).appendSource({
								type: "source",
								...sourceData
							});
							break;
						}
						case "3":
							controller.enqueue({
								type: "error",
								path: [],
								error: value
							});
							break;
						case "k":
							controller.appendFile({
								type: "file",
								...value
							});
							break;
						case "aui-data":
							controller.appendData({
								type: "data",
								...value
							});
							break;
						case "aui-state":
							controller.enqueue({
								type: "update-state",
								path: [],
								operations: value
							});
							break;
						case "j":
						case "i": break;
						default: throw new Error(`unsupported chunk type: ${type}`);
					}
				},
				flush() {
					activeToolCallArgsText?.close();
					activeToolCallArgsText = void 0;
					toolCallControllers.forEach((controller) => controller.close());
					toolCallControllers.clear();
				}
			});
			return readable.pipeThrough(new TextDecoderStream()).pipeThrough(new LineDecoderStream()).pipeThrough(new DataStreamChunkDecoder()).pipeThrough(transform);
		});
	}
};
//#endregion
//#region node_modules/nanoid/non-secure/index.js
var customAlphabet = (alphabet, defaultSize = 21) => {
	return (size = defaultSize) => {
		let id = "";
		let i = size | 0;
		while (i-- > 0) id += alphabet[Math.random() * alphabet.length | 0];
		return id;
	};
};
//#endregion
//#region node_modules/assistant-stream/dist/core/utils/generateId.js
var generateId = customAlphabet("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz", 7);
//#endregion
//#region node_modules/assistant-stream/dist/core/modules/assistant-stream.js
var AssistantStreamControllerImpl = class AssistantStreamControllerImpl {
	_state;
	_parentId;
	constructor(state) {
		this._state = state || {
			merger: createMergeStream(),
			contentCounter: new Counter()
		};
	}
	get __internal_isClosed() {
		return this._state.merger.isSealed();
	}
	__internal_getReadable() {
		return this._state.merger.readable;
	}
	__internal_subscribeToClose(callback) {
		this._state.closeSubscriber = callback;
	}
	_addPart(part, stream) {
		if (this._state.append) {
			this._state.append.controller.close();
			this._state.append = void 0;
		}
		this.enqueue({
			type: "part-start",
			part,
			path: []
		});
		this._state.merger.addStream(stream.pipeThrough(new PathAppendEncoder(this._state.contentCounter.value)));
	}
	merge(stream) {
		this._state.merger.addStream(stream.pipeThrough(new PathMergeEncoder(this._state.contentCounter)));
	}
	appendText(textDelta) {
		if (this._state.append?.kind !== "text" || this._state.append.parentId !== this._parentId) this._state.append = {
			kind: "text",
			parentId: this._parentId,
			controller: this.addTextPart()
		};
		this._state.append.controller.append(textDelta);
	}
	appendReasoning(textDelta) {
		if (this._state.append?.kind !== "reasoning" || this._state.append.parentId !== this._parentId) this._state.append = {
			kind: "reasoning",
			parentId: this._parentId,
			controller: this.addReasoningPart()
		};
		this._state.append.controller.append(textDelta);
	}
	addTextPart() {
		const [stream, controller] = createTextStreamController();
		this._addPart(this._withParentIdOption({ type: "text" }), stream);
		return controller;
	}
	addReasoningPart() {
		const [stream, controller] = createTextStreamController();
		this._addPart(this._withParentIdOption({ type: "reasoning" }), stream);
		return controller;
	}
	addToolCallPart(options) {
		const opt = typeof options === "string" ? { toolName: options } : options;
		const toolName = opt.toolName;
		const toolCallId = opt.toolCallId ?? generateId();
		const [stream, controller] = createToolCallStreamController();
		this._addPart({
			type: "tool-call",
			toolName,
			toolCallId,
			...this._parentId && { parentId: this._parentId }
		}, stream);
		if (opt.argsText !== void 0) {
			controller.argsText.append(opt.argsText);
			controller.argsText.close();
		}
		if (opt.args !== void 0) {
			controller.argsText.append(JSON.stringify(opt.args));
			controller.argsText.close();
		}
		if (opt.response !== void 0) controller.setResponse(opt.response);
		return controller;
	}
	_finishedPartStream() {
		return new ReadableStream({ start(controller) {
			controller.enqueue({
				type: "part-finish",
				path: []
			});
			controller.close();
		} });
	}
	_withParentIdOption(options) {
		if (!this._parentId) return options;
		return {
			...options,
			parentId: this._parentId
		};
	}
	appendSource(options) {
		this._addPart(this._withParentIdOption(options), this._finishedPartStream());
	}
	appendFile(options) {
		this._addPart(this._withParentIdOption(options), this._finishedPartStream());
	}
	appendData(options) {
		this._addPart(this._withParentIdOption(options), this._finishedPartStream());
	}
	enqueue(chunk) {
		this._state.merger.enqueue(chunk);
		if (chunk.type === "part-start" && chunk.path.length === 0) this._state.contentCounter.up();
	}
	withParentId(parentId) {
		const controller = new AssistantStreamControllerImpl(this._state);
		controller._parentId = parentId;
		return controller;
	}
	close() {
		this._state.append?.controller?.close();
		this._state.merger.seal();
		this._state.closeSubscriber?.();
	}
};
/**
* Creates an {@link AssistantStream} and writes to it with an
* {@link AssistantStreamController}.
*
* The callback may write synchronously or asynchronously. If it throws, an
* `error` chunk is emitted before the error is rethrown; when the callback
* settles, the stream is closed automatically unless the controller was
* already closed.
*/
function createAssistantStream(callback) {
	const controller = new AssistantStreamControllerImpl();
	const runTask = async () => {
		try {
			await callback(controller);
		} catch (e) {
			if (!controller.__internal_isClosed) controller.enqueue({
				type: "error",
				path: [],
				error: String(e)
			});
			throw e;
		} finally {
			if (!controller.__internal_isClosed) controller.close();
		}
	};
	runTask();
	return controller.__internal_getReadable();
}
/**
* Creates an {@link AssistantStream} together with the controller used to
* write into it.
*
* Use this when the stream needs to be returned before all writers are known.
* Closing the returned controller finishes the paired stream.
*/
function createAssistantStreamController() {
	const { resolve, promise } = promiseWithResolvers();
	let controller;
	return [createAssistantStream((c) => {
		controller = c;
		controller.__internal_subscribeToClose(resolve);
		return promise;
	}), controller];
}
/**
* Creates a `Response` whose body is an encoded {@link AssistantStream}.
*
* This is the HTTP-route convenience form of {@link createAssistantStream}; it
* uses {@link DataStreamEncoder} so the response can be consumed by matching
* assistant-ui data stream decoders.
*/
function createAssistantStreamResponse(callback) {
	return AssistantStream.toResponse(createAssistantStream(callback), new DataStreamEncoder());
}
//#endregion
//#region node_modules/assistant-stream/dist/core/utils/stream/AssistantTransformStream.js
var AssistantTransformStream = class extends TransformStream {
	constructor(transformer, writableStrategy, readableStrategy) {
		const [stream, runController] = createAssistantStreamController();
		let runPipeTask;
		super({
			start(controller) {
				runPipeTask = stream.pipeTo(new WritableStream({
					write(chunk) {
						controller.enqueue(chunk);
					},
					abort(reason) {
						controller.error(reason);
					},
					close() {
						controller.terminate();
					}
				})).catch((error) => {
					controller.error(error);
				});
				return transformer.start?.(runController);
			},
			transform(chunk) {
				return transformer.transform?.(chunk, runController);
			},
			async flush() {
				await transformer.flush?.(runController);
				runController.close();
				await runPipeTask;
			}
		}, writableStrategy, readableStrategy);
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/utils/json/fix-json.js
function fixJson(input) {
	const stack = ["ROOT"];
	let lastValidIndex = -1;
	let literalStart = null;
	const path = [];
	let currentKey;
	function pushCurrentKeyToPath() {
		if (currentKey !== void 0) {
			path.push(JSON.parse(`"${currentKey}"`));
			currentKey = void 0;
		}
	}
	function processValueStart(char, i, swapState) {
		switch (char) {
			case "\"":
				lastValidIndex = i;
				stack.pop();
				stack.push(swapState);
				stack.push("INSIDE_STRING");
				pushCurrentKeyToPath();
				break;
			case "f":
			case "t":
			case "n":
				lastValidIndex = i;
				literalStart = i;
				stack.pop();
				stack.push(swapState);
				stack.push("INSIDE_LITERAL");
				break;
			case "-":
				stack.pop();
				stack.push(swapState);
				stack.push("INSIDE_NUMBER");
				pushCurrentKeyToPath();
				break;
			case "0":
			case "1":
			case "2":
			case "3":
			case "4":
			case "5":
			case "6":
			case "7":
			case "8":
			case "9":
				lastValidIndex = i;
				stack.pop();
				stack.push(swapState);
				stack.push("INSIDE_NUMBER");
				pushCurrentKeyToPath();
				break;
			case "{":
				lastValidIndex = i;
				stack.pop();
				stack.push(swapState);
				stack.push("INSIDE_OBJECT_START");
				pushCurrentKeyToPath();
				break;
			case "[":
				lastValidIndex = i;
				stack.pop();
				stack.push(swapState);
				stack.push("INSIDE_ARRAY_START");
				pushCurrentKeyToPath();
				break;
		}
	}
	function processAfterObjectValue(char, i) {
		switch (char) {
			case ",":
				stack.pop();
				stack.push("INSIDE_OBJECT_AFTER_COMMA");
				break;
			case "}":
				lastValidIndex = i;
				stack.pop();
				currentKey = path.pop();
				break;
		}
	}
	function processAfterArrayValue(char, i) {
		switch (char) {
			case ",":
				stack.pop();
				stack.push("INSIDE_ARRAY_AFTER_COMMA");
				currentKey = (Number(currentKey) + 1).toString();
				break;
			case "]":
				lastValidIndex = i;
				stack.pop();
				currentKey = path.pop();
				break;
		}
	}
	for (let i = 0; i < input.length; i++) {
		const char = input[i];
		switch (stack[stack.length - 1]) {
			case "ROOT":
				processValueStart(char, i, "FINISH");
				break;
			case "INSIDE_OBJECT_START":
				switch (char) {
					case "\"":
						stack.pop();
						stack.push("INSIDE_OBJECT_KEY");
						currentKey = "";
						break;
					case "}":
						lastValidIndex = i;
						stack.pop();
						currentKey = path.pop();
						break;
				}
				break;
			case "INSIDE_OBJECT_AFTER_COMMA":
				switch (char) {
					case "\"":
						stack.pop();
						stack.push("INSIDE_OBJECT_KEY");
						currentKey = "";
						break;
				}
				break;
			case "INSIDE_OBJECT_KEY":
				switch (char) {
					case "\"":
						stack.pop();
						stack.push("INSIDE_OBJECT_AFTER_KEY");
						break;
					case "\\":
						stack.push("INSIDE_STRING_ESCAPE");
						currentKey += char;
						break;
					default:
						currentKey += char;
						break;
				}
				break;
			case "INSIDE_OBJECT_AFTER_KEY":
				switch (char) {
					case ":":
						stack.pop();
						stack.push("INSIDE_OBJECT_BEFORE_VALUE");
						break;
				}
				break;
			case "INSIDE_OBJECT_BEFORE_VALUE":
				processValueStart(char, i, "INSIDE_OBJECT_AFTER_VALUE");
				break;
			case "INSIDE_OBJECT_AFTER_VALUE":
				processAfterObjectValue(char, i);
				break;
			case "INSIDE_STRING":
				switch (char) {
					case "\"":
						stack.pop();
						lastValidIndex = i;
						currentKey = path.pop();
						break;
					case "\\":
						stack.push("INSIDE_STRING_ESCAPE");
						break;
					default: lastValidIndex = i;
				}
				break;
			case "INSIDE_ARRAY_START":
				switch (char) {
					case "]":
						lastValidIndex = i;
						stack.pop();
						currentKey = path.pop();
						break;
					default:
						lastValidIndex = i;
						currentKey = "0";
						processValueStart(char, i, "INSIDE_ARRAY_AFTER_VALUE");
						break;
				}
				break;
			case "INSIDE_ARRAY_AFTER_VALUE":
				switch (char) {
					case ",":
						stack.pop();
						stack.push("INSIDE_ARRAY_AFTER_COMMA");
						currentKey = (Number(currentKey) + 1).toString();
						break;
					case "]":
						lastValidIndex = i;
						stack.pop();
						currentKey = path.pop();
						break;
					default:
						lastValidIndex = i;
						break;
				}
				break;
			case "INSIDE_ARRAY_AFTER_COMMA":
				processValueStart(char, i, "INSIDE_ARRAY_AFTER_VALUE");
				break;
			case "INSIDE_STRING_ESCAPE":
				stack.pop();
				if (stack[stack.length - 1] === "INSIDE_STRING") lastValidIndex = i;
				else if (stack[stack.length - 1] === "INSIDE_OBJECT_KEY") currentKey += char;
				break;
			case "INSIDE_NUMBER":
				switch (char) {
					case "0":
					case "1":
					case "2":
					case "3":
					case "4":
					case "5":
					case "6":
					case "7":
					case "8":
					case "9":
						lastValidIndex = i;
						break;
					case "e":
					case "E":
					case "-":
					case ".": break;
					case ",":
						stack.pop();
						currentKey = path.pop();
						if (stack[stack.length - 1] === "INSIDE_ARRAY_AFTER_VALUE") processAfterArrayValue(char, i);
						if (stack[stack.length - 1] === "INSIDE_OBJECT_AFTER_VALUE") processAfterObjectValue(char, i);
						break;
					case "}":
						stack.pop();
						currentKey = path.pop();
						if (stack[stack.length - 1] === "INSIDE_OBJECT_AFTER_VALUE") processAfterObjectValue(char, i);
						break;
					case "]":
						stack.pop();
						currentKey = path.pop();
						if (stack[stack.length - 1] === "INSIDE_ARRAY_AFTER_VALUE") processAfterArrayValue(char, i);
						break;
					default:
						stack.pop();
						currentKey = path.pop();
						break;
				}
				break;
			case "INSIDE_LITERAL": {
				const partialLiteral = input.substring(literalStart, i + 1);
				if (!"false".startsWith(partialLiteral) && !"true".startsWith(partialLiteral) && !"null".startsWith(partialLiteral)) {
					stack.pop();
					if (stack[stack.length - 1] === "INSIDE_OBJECT_AFTER_VALUE") processAfterObjectValue(char, i);
					else if (stack[stack.length - 1] === "INSIDE_ARRAY_AFTER_VALUE") processAfterArrayValue(char, i);
				} else lastValidIndex = i;
				break;
			}
		}
	}
	let result = input.slice(0, lastValidIndex + 1);
	for (let i = stack.length - 1; i >= 0; i--) switch (stack[i]) {
		case "INSIDE_STRING":
			result += "\"";
			break;
		case "INSIDE_OBJECT_KEY":
		case "INSIDE_OBJECT_AFTER_KEY":
		case "INSIDE_OBJECT_AFTER_COMMA":
		case "INSIDE_OBJECT_START":
		case "INSIDE_OBJECT_BEFORE_VALUE":
		case "INSIDE_OBJECT_AFTER_VALUE":
			result += "}";
			break;
		case "INSIDE_ARRAY_START":
		case "INSIDE_ARRAY_AFTER_COMMA":
		case "INSIDE_ARRAY_AFTER_VALUE":
			result += "]";
			break;
		case "INSIDE_LITERAL": {
			const partialLiteral = input.substring(literalStart, input.length);
			if ("true".startsWith(partialLiteral)) result += "true".slice(partialLiteral.length);
			else if ("false".startsWith(partialLiteral)) result += "false".slice(partialLiteral.length);
			else if ("null".startsWith(partialLiteral)) result += "null".slice(partialLiteral.length);
		}
	}
	return [result, path];
}
//#endregion
//#region node_modules/assistant-stream/dist/utils/json/parse-partial-json-object.js
var import_secure_json_parse = /* @__PURE__ */ __toESM((/* @__PURE__ */ __commonJSMin(((exports, module) => {
	var hasBuffer = typeof Buffer !== "undefined";
	var suspectProtoRx = /"(?:_|\\u005[Ff])(?:_|\\u005[Ff])(?:p|\\u0070)(?:r|\\u0072)(?:o|\\u006[Ff])(?:t|\\u0074)(?:o|\\u006[Ff])(?:_|\\u005[Ff])(?:_|\\u005[Ff])"\s*:/;
	var suspectConstructorRx = /"(?:c|\\u0063)(?:o|\\u006[Ff])(?:n|\\u006[Ee])(?:s|\\u0073)(?:t|\\u0074)(?:r|\\u0072)(?:u|\\u0075)(?:c|\\u0063)(?:t|\\u0074)(?:o|\\u006[Ff])(?:r|\\u0072)"\s*:/;
	/**
	* @description Internal parse function that parses JSON text with security checks.
	* @private
	* @param {string|Buffer} text - The JSON text string or Buffer to parse.
	* @param {Function} [reviver] - The JSON.parse() optional reviver argument.
	* @param {import('./types').ParseOptions} [options] - Optional configuration object.
	* @returns {*} The parsed object.
	* @throws {SyntaxError} If a forbidden prototype property is found and `options.protoAction` or
	* `options.constructorAction` is `'error'`.
	*/
	function _parse(text, reviver, options) {
		if (options == null) {
			if (reviver !== null && typeof reviver === "object") {
				options = reviver;
				reviver = void 0;
			}
		}
		if (hasBuffer && Buffer.isBuffer(text)) text = text.toString();
		if (text && text.charCodeAt(0) === 65279) text = text.slice(1);
		const obj = JSON.parse(text, reviver);
		if (obj === null || typeof obj !== "object") return obj;
		const protoAction = options && options.protoAction || "error";
		const constructorAction = options && options.constructorAction || "error";
		if (protoAction === "ignore" && constructorAction === "ignore") return obj;
		if (protoAction !== "ignore" && constructorAction !== "ignore") {
			if (suspectProtoRx.test(text) === false && suspectConstructorRx.test(text) === false) return obj;
		} else if (protoAction !== "ignore" && constructorAction === "ignore") {
			if (suspectProtoRx.test(text) === false) return obj;
		} else if (suspectConstructorRx.test(text) === false) return obj;
		return filter(obj, {
			protoAction,
			constructorAction,
			safe: options && options.safe
		});
	}
	/**
	* @description Scans and filters an object for forbidden prototype properties.
	* @param {Object} obj - The object being scanned.
	* @param {import('./types').ParseOptions} [options] - Optional configuration object.
	* @returns {Object|null} The filtered object, or `null` if safe mode is enabled and issues are found.
	* @throws {SyntaxError} If a forbidden prototype property is found and `options.protoAction` or
	* `options.constructorAction` is `'error'`.
	*/
	function filter(obj, { protoAction = "error", constructorAction = "error", safe } = {}) {
		let next = [obj];
		while (next.length) {
			const nodes = next;
			next = [];
			for (const node of nodes) {
				if (protoAction !== "ignore" && Object.prototype.hasOwnProperty.call(node, "__proto__")) {
					if (safe === true) return null;
					else if (protoAction === "error") throw new SyntaxError("Object contains forbidden prototype property");
					delete node.__proto__;
				}
				if (constructorAction !== "ignore" && Object.prototype.hasOwnProperty.call(node, "constructor") && node.constructor !== null && typeof node.constructor === "object" && Object.prototype.hasOwnProperty.call(node.constructor, "prototype")) {
					if (safe === true) return null;
					else if (constructorAction === "error") throw new SyntaxError("Object contains forbidden prototype property");
					delete node.constructor;
				}
				for (const key in node) {
					const value = node[key];
					if (value && typeof value === "object") next.push(value);
				}
			}
		}
		return obj;
	}
	/**
	* @description Parses a given JSON-formatted text into an object.
	* @param {string|Buffer} text - The JSON text string or Buffer to parse.
	* @param {Function} [reviver] - The `JSON.parse()` optional reviver argument, or options object.
	* @param {import('./types').ParseOptions} [options] - Optional configuration object.
	* @returns {*} The parsed object.
	* @throws {SyntaxError} If the JSON text is malformed or contains forbidden prototype properties
	* when `options.protoAction` or `options.constructorAction` is `'error'`.
	*/
	function parse(text, reviver, options) {
		const { stackTraceLimit } = Error;
		Error.stackTraceLimit = 0;
		try {
			return _parse(text, reviver, options);
		} finally {
			Error.stackTraceLimit = stackTraceLimit;
		}
	}
	/**
	* @description Safely parses a given JSON-formatted text into an object.
	* @param {string|Buffer} text - The JSON text string or Buffer to parse.
	* @param {Function} [reviver] - The `JSON.parse()` optional reviver argument.
	* @returns {*|null|undefined} The parsed object, `null` if security issues found, or `undefined` on parse error.
	*/
	function safeParse(text, reviver) {
		const { stackTraceLimit } = Error;
		Error.stackTraceLimit = 0;
		try {
			return _parse(text, reviver, { safe: true });
		} catch {
			return;
		} finally {
			Error.stackTraceLimit = stackTraceLimit;
		}
	}
	module.exports = parse;
	module.exports.default = parse;
	module.exports.parse = parse;
	module.exports.safeParse = safeParse;
	module.exports.scan = filter;
})))(), 1);
var PARTIAL_JSON_OBJECT_META_SYMBOL = Symbol("aui.parse-partial-json-object.meta");
var getPartialJsonObjectMeta = (obj) => {
	return obj?.[PARTIAL_JSON_OBJECT_META_SYMBOL];
};
var parsePartialJsonObject = (json) => {
	if (json.length === 0) return { [PARTIAL_JSON_OBJECT_META_SYMBOL]: {
		state: "partial",
		partialPath: []
	} };
	try {
		const res = import_secure_json_parse.default.parse(json);
		if (typeof res !== "object" || res === null) throw new Error("argsText is expected to be an object");
		res[PARTIAL_JSON_OBJECT_META_SYMBOL] = {
			state: "complete",
			partialPath: []
		};
		return res;
	} catch {
		try {
			const [fixedJson, partialPath] = fixJson(json);
			const res = import_secure_json_parse.default.parse(fixedJson);
			if (typeof res !== "object" || res === null) throw new Error("argsText is expected to be an object");
			res[PARTIAL_JSON_OBJECT_META_SYMBOL] = {
				state: "partial",
				partialPath
			};
			return res;
		} catch {
			return;
		}
	}
};
var getFieldState = (parent, parentMeta, fieldPath) => {
	if (typeof parent !== "object" || parent === null) return parentMeta.state;
	if (parentMeta.state === "complete") return "complete";
	if (fieldPath.length === 0) return parentMeta.state;
	const [field, ...restPath] = fieldPath;
	if (!Object.hasOwn(parent, field)) return "partial";
	const [partialField, ...restPartialPath] = parentMeta.partialPath;
	if (field !== partialField) return "complete";
	const child = parent[field];
	return getFieldState(child, {
		state: "partial",
		partialPath: restPartialPath
	}, restPath);
};
var getPartialJsonObjectFieldState = (obj, fieldPath) => {
	const meta = getPartialJsonObjectMeta(obj);
	if (!meta) throw new Error("unable to determine object state");
	return getFieldState(obj, meta, fieldPath.map(String));
};
//#endregion
//#region node_modules/assistant-stream/dist/utils/AsyncIterableStream.js
async function* streamGeneratorPolyfill() {
	const reader = this.getReader();
	try {
		while (true) {
			const { done, value } = await reader.read();
			if (done) break;
			yield value;
		}
	} finally {
		reader.releaseLock();
	}
}
function asAsyncIterableStream(source) {
	source[Symbol.asyncIterator] ??= streamGeneratorPolyfill;
	return source;
}
//#endregion
//#region node_modules/assistant-stream/dist/core/object/ObjectStreamAccumulator.js
var ObjectStreamAccumulator = class ObjectStreamAccumulator {
	_state;
	constructor(initialValue = null) {
		this._state = initialValue;
	}
	get state() {
		return this._state;
	}
	append(ops) {
		this._state = ops.reduce((state, op) => ObjectStreamAccumulator.apply(state, op), this._state);
	}
	static apply(state, op) {
		const type = op.type;
		switch (type) {
			case "set": return ObjectStreamAccumulator.updatePath(state, op.path, () => op.value);
			case "append-text": return ObjectStreamAccumulator.updatePath(state, op.path, (current) => {
				if (typeof current !== "string") throw new Error(`Expected string at path [${op.path.join(", ")}]`);
				return current + op.value;
			});
			default: throw new Error(`Invalid operation type: ${type}`);
		}
	}
	static updatePath(state, path, updater) {
		if (path.length === 0) return updater(state);
		state ??= {};
		if (typeof state !== "object") throw new Error(`Invalid path: [${path.join(", ")}]`);
		const [key, ...rest] = path;
		if (Array.isArray(state)) {
			const idx = Number(key);
			if (Number.isNaN(idx)) throw new Error(`Expected array index at [${path.join(", ")}]`);
			if (idx > state.length || idx < 0) throw new Error(`Insert array index out of bounds`);
			const nextState = [...state];
			nextState[idx] = ObjectStreamAccumulator.updatePath(nextState[idx], rest, updater);
			return nextState;
		}
		const nextState = { ...state };
		nextState[key] = ObjectStreamAccumulator.updatePath(nextState[key], rest, updater);
		return nextState;
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/accumulators/TimingTracker.js
var TimingTracker = class {
	_streamStartTime;
	_firstTokenTime;
	_totalChunks = 0;
	_toolCallIds = /* @__PURE__ */ new Set();
	constructor() {
		this._streamStartTime = Date.now();
	}
	recordChunk() {
		this._totalChunks++;
	}
	recordFirstToken() {
		if (this._firstTokenTime === void 0) this._firstTokenTime = Date.now();
	}
	recordToolCallStart(toolCallId) {
		this._toolCallIds.add(toolCallId);
	}
	getTiming(outputTokens, totalText) {
		const totalStreamTime = Date.now() - this._streamStartTime;
		const tokenCount = outputTokens && outputTokens > 0 ? outputTokens : totalText ? Math.ceil(totalText.length / 4) : void 0;
		const tokensPerSecond = tokenCount && totalStreamTime > 0 ? tokenCount / totalStreamTime * 1e3 : void 0;
		return {
			streamStartTime: this._streamStartTime,
			...this._firstTokenTime !== void 0 ? { firstTokenTime: this._firstTokenTime - this._streamStartTime } : void 0,
			totalStreamTime,
			...tokenCount !== void 0 ? { tokenCount } : void 0,
			...tokensPerSecond !== void 0 ? { tokensPerSecond } : void 0,
			totalChunks: this._totalChunks,
			toolCallCount: this._toolCallIds.size
		};
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/accumulators/assistant-message-accumulator.js
var createInitialMessage = ({ unstable_state = null } = {}) => ({
	role: "assistant",
	status: { type: "running" },
	parts: [],
	get content() {
		return this.parts;
	},
	metadata: {
		unstable_state,
		unstable_data: [],
		unstable_annotations: [],
		steps: [],
		custom: {}
	}
});
var updatePartForPath = (message, chunk, updater) => {
	if (message.parts.length === 0) throw new Error("No parts available to update.");
	if (chunk.path.length !== 1) throw new Error("Nested paths are not supported yet.");
	const partIndex = chunk.path[0];
	const updatedPart = updater(message.parts[partIndex]);
	return {
		...message,
		parts: [
			...message.parts.slice(0, partIndex),
			updatedPart,
			...message.parts.slice(partIndex + 1)
		],
		get content() {
			return this.parts;
		}
	};
};
var handlePartStart = (message, chunk) => {
	const partInit = chunk.part;
	if (partInit.type === "text" || partInit.type === "reasoning") {
		const newTextPart = {
			type: partInit.type,
			text: "",
			status: { type: "running" },
			...partInit.parentId && { parentId: partInit.parentId }
		};
		return {
			...message,
			parts: [...message.parts, newTextPart],
			get content() {
				return this.parts;
			}
		};
	} else if (partInit.type === "tool-call") {
		const newToolCallPart = {
			type: "tool-call",
			state: "partial-call",
			status: {
				type: "running",
				isArgsComplete: false
			},
			toolCallId: partInit.toolCallId,
			toolName: partInit.toolName,
			argsText: "",
			args: {},
			timing: { startedAt: Date.now() },
			...partInit.parentId && { parentId: partInit.parentId }
		};
		return {
			...message,
			parts: [...message.parts, newToolCallPart],
			get content() {
				return this.parts;
			}
		};
	} else if (partInit.type === "source") {
		const newSourcePart = {
			type: "source",
			sourceType: partInit.sourceType,
			id: partInit.id,
			url: partInit.url,
			...partInit.title ? { title: partInit.title } : void 0,
			...partInit.parentId && { parentId: partInit.parentId }
		};
		return {
			...message,
			parts: [...message.parts, newSourcePart],
			get content() {
				return this.parts;
			}
		};
	} else if (partInit.type === "file") {
		const newFilePart = {
			type: "file",
			mimeType: partInit.mimeType,
			data: partInit.data,
			...partInit.parentId && { parentId: partInit.parentId }
		};
		return {
			...message,
			parts: [...message.parts, newFilePart],
			get content() {
				return this.parts;
			}
		};
	} else if (partInit.type === "data") {
		const newDataPart = {
			type: "data",
			name: partInit.name,
			data: partInit.data,
			...partInit.parentId && { parentId: partInit.parentId }
		};
		return {
			...message,
			parts: [...message.parts, newDataPart],
			get content() {
				return this.parts;
			}
		};
	} else throw new Error(`Unsupported part type: ${partInit.type}`);
};
var handleToolCallArgsTextFinish = (message, chunk) => {
	return updatePartForPath(message, chunk, (part) => {
		if (part.type !== "tool-call") throw new Error("Last is not a tool call");
		if (part.state !== "partial-call") return part;
		return {
			...part,
			state: "call"
		};
	});
};
var handlePartFinish = (message, chunk) => {
	return updatePartForPath(message, chunk, (part) => ({
		...part,
		status: {
			type: "complete",
			reason: "unknown"
		}
	}));
};
var handleTextDelta = (message, chunk) => {
	return updatePartForPath(message, chunk, (part) => {
		if (part.type === "text" || part.type === "reasoning") return {
			...part,
			text: part.text + chunk.textDelta
		};
		else if (part.type === "tool-call") {
			const newArgsText = part.argsText + chunk.textDelta;
			const newArgs = parsePartialJsonObject(newArgsText) ?? part.args;
			return {
				...part,
				argsText: newArgsText,
				args: newArgs
			};
		} else throw new Error("text-delta received but part is neither text nor tool-call");
	});
};
var handleResult = (message, chunk) => {
	return updatePartForPath(message, chunk, (part) => {
		if (part.type === "tool-call") return {
			...part,
			state: "result",
			...part.timing !== void 0 ? { timing: {
				...part.timing,
				completedAt: part.timing.completedAt ?? Date.now()
			} } : {},
			...chunk.artifact !== void 0 ? { artifact: chunk.artifact } : {},
			result: chunk.result,
			isError: chunk.isError ?? false,
			...chunk.modelContent !== void 0 ? { modelContent: chunk.modelContent } : {},
			...chunk.messages !== void 0 ? { messages: chunk.messages } : {},
			status: {
				type: "complete",
				reason: "stop"
			}
		};
		else throw new Error("Result chunk received but part is not a tool-call");
	});
};
var handleMessageFinish = (message, chunk) => {
	if (message.status?.type === "incomplete" && message.status?.reason === "error") return message;
	const newStatus = getStatus(chunk);
	return {
		...message,
		status: newStatus
	};
};
var getStatus = (chunk) => {
	if (chunk.finishReason === "tool-calls") return {
		type: "requires-action",
		reason: "tool-calls"
	};
	else if (chunk.finishReason === "stop" || chunk.finishReason === "unknown") return {
		type: "complete",
		reason: chunk.finishReason
	};
	else return {
		type: "incomplete",
		reason: chunk.finishReason
	};
};
var handleAnnotations = (message, chunk) => {
	return {
		...message,
		metadata: {
			...message.metadata,
			unstable_annotations: [...message.metadata.unstable_annotations, ...chunk.annotations]
		}
	};
};
var handleData = (message, chunk) => {
	return {
		...message,
		metadata: {
			...message.metadata,
			unstable_data: [...message.metadata.unstable_data, ...chunk.data]
		}
	};
};
var handleStepStart = (message, chunk) => {
	return {
		...message,
		metadata: {
			...message.metadata,
			steps: [...message.metadata.steps, {
				state: "started",
				messageId: chunk.messageId
			}]
		}
	};
};
var handleStepFinish = (message, chunk) => {
	const steps = message.metadata.steps.slice();
	const lastIndex = steps.length - 1;
	if (steps.length > 0 && steps[lastIndex]?.state === "started") steps[lastIndex] = {
		...steps[lastIndex],
		state: "finished",
		finishReason: chunk.finishReason,
		usage: chunk.usage,
		isContinued: chunk.isContinued
	};
	else steps.push({
		state: "finished",
		messageId: generateId(),
		finishReason: chunk.finishReason,
		usage: chunk.usage,
		isContinued: chunk.isContinued
	});
	return {
		...message,
		metadata: {
			...message.metadata,
			steps
		}
	};
};
var handleErrorChunk = (message, chunk) => {
	return {
		...message,
		status: {
			type: "incomplete",
			reason: "error",
			error: chunk.error
		}
	};
};
var handleUpdateState = (message, chunk) => {
	const acc = new ObjectStreamAccumulator(message.metadata.unstable_state);
	acc.append(chunk.operations);
	return {
		...message,
		metadata: {
			...message.metadata,
			unstable_state: acc.state
		}
	};
};
var computeTiming = (tracker, message) => {
	let outputTokens = 0;
	for (const step of message.metadata.steps) if (step.state === "finished" && step.usage) outputTokens += step.usage.outputTokens;
	let totalText = "";
	for (const part of message.parts) if (part.type === "text" || part.type === "reasoning") totalText += part.text;
	return tracker.getTiming(outputTokens > 0 ? outputTokens : void 0, totalText || void 0);
};
var throttleCallback = (callback) => {
	let hasScheduled = false;
	return () => {
		if (hasScheduled) return;
		hasScheduled = true;
		queueMicrotask(() => {
			hasScheduled = false;
			callback();
		});
	};
};
var AssistantMessageAccumulator = class extends TransformStream {
	constructor({ initialMessage, throttle, onError } = {}) {
		let message = initialMessage ?? createInitialMessage();
		const tracker = new TimingTracker();
		let controller;
		const emitChunk = throttle ? throttleCallback(() => {
			controller?.enqueue(message);
		}) : () => {
			controller?.enqueue(message);
		};
		super({
			start(c) {
				controller = c;
			},
			transform(chunk) {
				tracker.recordChunk();
				const type = chunk.type;
				switch (type) {
					case "part-start":
						message = handlePartStart(message, chunk);
						if (chunk.part.type === "tool-call") tracker.recordToolCallStart(chunk.part.toolCallId);
						break;
					case "tool-call-args-text-finish":
						message = handleToolCallArgsTextFinish(message, chunk);
						break;
					case "part-finish":
						message = handlePartFinish(message, chunk);
						break;
					case "text-delta":
						message = handleTextDelta(message, chunk);
						tracker.recordFirstToken();
						break;
					case "result":
						message = handleResult(message, chunk);
						break;
					case "message-finish":
						message = handleMessageFinish(message, chunk);
						break;
					case "annotations":
						message = handleAnnotations(message, chunk);
						break;
					case "data":
						message = handleData(message, chunk);
						break;
					case "step-start":
						message = handleStepStart(message, chunk);
						break;
					case "step-finish":
						message = handleStepFinish(message, chunk);
						break;
					case "error":
						message = handleErrorChunk(message, chunk);
						onError?.(chunk.error);
						break;
					case "update-state":
						message = handleUpdateState(message, chunk);
						break;
					default: throw new Error(`Unsupported chunk type: ${type}`);
				}
				if (message.status.type !== "running") message = {
					...message,
					metadata: {
						...message.metadata,
						timing: computeTiming(tracker, message)
					}
				};
				emitChunk();
			},
			flush(controller) {
				if (message.status?.type === "running") {
					const requiresAction = message.parts?.some((part) => part.type === "tool-call" && (part.state === "call" || part.state === "partial-call") && part.result === void 0) ?? false;
					message = handleMessageFinish(message, {
						type: "message-finish",
						path: [],
						finishReason: requiresAction ? "tool-calls" : "unknown",
						usage: {
							inputTokens: 0,
							outputTokens: 0
						}
					});
					message = {
						...message,
						metadata: {
							...message.metadata,
							timing: computeTiming(tracker, message)
						}
					};
					controller.enqueue(message);
				}
			}
		});
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/serialization/PlainText.js
var PlainTextEncoder = class extends PipeableTransformStream {
	headers = new Headers({
		"Content-Type": "text/plain; charset=utf-8",
		"x-vercel-ai-data-stream": "v1"
	});
	constructor() {
		super((readable) => {
			const transform = new TransformStream({ transform(chunk, controller) {
				const type = chunk.type;
				switch (type) {
					case "text-delta":
						controller.enqueue(chunk.textDelta);
						break;
					case "part-start":
					case "part-finish":
					case "step-start":
					case "step-finish":
					case "message-finish":
					case "error": break;
					default: throw new Error(`unsupported chunk type: ${type}`);
				}
			} });
			return readable.pipeThrough(transform).pipeThrough(new TextEncoderStream());
		});
	}
};
var PlainTextDecoder = class extends PipeableTransformStream {
	constructor() {
		super((readable) => {
			const transform = new AssistantTransformStream({ transform(chunk, controller) {
				controller.appendText(chunk);
			} });
			return readable.pipeThrough(new TextDecoderStream()).pipeThrough(transform);
		});
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/serialization/assistant-transport/AssistantTransport.js
/**
* AssistantTransportEncoder encodes AssistantStreamChunks into SSE format
* and emits [DONE] when the stream completes.
*/
var AssistantTransportEncoder = class extends PipeableTransformStream {
	headers = new Headers({
		"Content-Type": "text/event-stream",
		"Cache-Control": "no-cache",
		Connection: "keep-alive"
	});
	constructor() {
		super((readable) => {
			return readable.pipeThrough(new TransformStream({
				transform(chunk, controller) {
					controller.enqueue(`data: ${JSON.stringify(chunk)}\n\n`);
				},
				flush(controller) {
					controller.enqueue("data: [DONE]\n\n");
				}
			})).pipeThrough(new TextEncoderStream());
		});
	}
};
var SSEEventStream$2 = class extends TransformStream {
	constructor() {
		let eventBuffer = {};
		let dataLines = [];
		super({
			start() {
				eventBuffer = {};
				dataLines = [];
			},
			transform(line, controller) {
				if (line.startsWith(":")) return;
				if (line === "") {
					if (dataLines.length > 0) controller.enqueue({
						event: eventBuffer.event || "message",
						data: dataLines.join("\n"),
						id: eventBuffer.id,
						retry: eventBuffer.retry
					});
					eventBuffer = {};
					dataLines = [];
					return;
				}
				const [field, ...rest] = line.split(":");
				const value = rest.join(":").trimStart();
				switch (field) {
					case "event":
						eventBuffer.event = value;
						break;
					case "data":
						dataLines.push(value);
						break;
					case "id":
						eventBuffer.id = value;
						break;
					case "retry":
						eventBuffer.retry = Number(value);
						break;
				}
			},
			flush(controller) {
				if (dataLines.length > 0) controller.enqueue({
					event: eventBuffer.event || "message",
					data: dataLines.join("\n"),
					id: eventBuffer.id,
					retry: eventBuffer.retry
				});
			}
		});
	}
};
/**
* AssistantTransportDecoder decodes SSE format into AssistantStreamChunks.
* It stops decoding when it encounters [DONE].
*/
var AssistantTransportDecoder = class extends PipeableTransformStream {
	constructor() {
		super((readable) => {
			let receivedDone = false;
			return readable.pipeThrough(new TextDecoderStream()).pipeThrough(new LineDecoderStream()).pipeThrough(new SSEEventStream$2()).pipeThrough(new TransformStream({
				transform(event, controller) {
					switch (event.event) {
						case "message":
							if (event.data === "[DONE]") {
								receivedDone = true;
								controller.terminate();
							} else controller.enqueue(JSON.parse(event.data));
							break;
						default: throw new Error(`Unknown SSE event type: ${event.event}`);
					}
				},
				flush() {
					if (!receivedDone) throw new Error("Stream ended abruptly without receiving [DONE] marker");
				}
			}));
		});
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/serialization/ui-message-stream/UIMessageStream.js
var SSEEventStream$1 = class extends TransformStream {
	constructor() {
		let eventBuffer = {};
		let dataLines = [];
		super({
			start() {
				eventBuffer = {};
				dataLines = [];
			},
			transform(line, controller) {
				if (line.startsWith(":")) return;
				if (line === "") {
					if (dataLines.length > 0) controller.enqueue({
						event: eventBuffer.event || "message",
						data: dataLines.join("\n"),
						id: eventBuffer.id,
						retry: eventBuffer.retry
					});
					eventBuffer = {};
					dataLines = [];
					return;
				}
				const [field, ...rest] = line.split(":");
				const value = rest.join(":").trimStart();
				switch (field) {
					case "event":
						eventBuffer.event = value;
						break;
					case "data":
						dataLines.push(value);
						break;
					case "id":
						eventBuffer.id = value;
						break;
					case "retry":
						eventBuffer.retry = Number(value);
						break;
				}
			},
			flush(controller) {
				if (dataLines.length > 0) controller.enqueue({
					event: eventBuffer.event || "message",
					data: dataLines.join("\n"),
					id: eventBuffer.id,
					retry: eventBuffer.retry
				});
			}
		});
	}
};
var isDataChunk = (chunk) => chunk.type.startsWith("data-");
/**
* Decodes AI SDK v6 UI Message Stream format into AssistantStreamChunks.
*/
var UIMessageStreamDecoder = class extends PipeableTransformStream {
	constructor(options = {}) {
		super((readable) => {
			const toolCallControllers = /* @__PURE__ */ new Map();
			let activeToolCallArgsText;
			let currentMessageId;
			let receivedDone = false;
			const transform = new AssistantTransformStream({
				transform(chunk, controller) {
					const type = chunk.type;
					if (isDataChunk(chunk)) {
						const name = chunk.type.slice(5);
						if (options.onData) options.onData({
							type: chunk.type,
							name,
							data: chunk.data,
							...chunk.transient !== void 0 && { transient: chunk.transient }
						});
						if (!chunk.transient) controller.enqueue({
							type: "data",
							path: [],
							data: [{
								name,
								data: chunk.data
							}]
						});
						return;
					}
					switch (type) {
						case "start":
							currentMessageId = chunk.messageId;
							controller.enqueue({
								type: "step-start",
								path: [],
								messageId: chunk.messageId
							});
							break;
						case "text-start":
						case "text-end":
						case "reasoning-start":
						case "reasoning-end": break;
						case "text-delta":
							controller.appendText(chunk.textDelta);
							break;
						case "reasoning-delta":
							controller.appendReasoning(chunk.delta);
							break;
						case "source":
							controller.appendSource({
								type: "source",
								sourceType: chunk.source.sourceType,
								id: chunk.source.id,
								url: chunk.source.url,
								...chunk.source.title && { title: chunk.source.title }
							});
							break;
						case "file":
							controller.appendFile({
								type: "file",
								mimeType: chunk.file.mimeType,
								data: chunk.file.data
							});
							break;
						case "tool-call-start": {
							activeToolCallArgsText?.close();
							activeToolCallArgsText = void 0;
							if (toolCallControllers.has(chunk.toolCallId)) throw new Error(`Encountered duplicate tool call id: ${chunk.toolCallId}`);
							const toolCallController = controller.addToolCallPart({
								toolCallId: chunk.toolCallId,
								toolName: chunk.toolName
							});
							toolCallControllers.set(chunk.toolCallId, toolCallController);
							activeToolCallArgsText = toolCallController.argsText;
							break;
						}
						case "tool-call-delta":
							activeToolCallArgsText?.append(chunk.argsText);
							break;
						case "tool-call-end":
							activeToolCallArgsText?.close();
							activeToolCallArgsText = void 0;
							break;
						case "tool-result": {
							const toolCallController = toolCallControllers.get(chunk.toolCallId);
							if (!toolCallController) throw new Error(`Encountered tool result with unknown id: ${chunk.toolCallId}`);
							toolCallController.setResponse({
								result: chunk.result,
								isError: chunk.isError ?? false,
								...chunk.messages !== void 0 ? { messages: chunk.messages } : {}
							});
							break;
						}
						case "start-step":
							controller.enqueue({
								type: "step-start",
								path: [],
								messageId: chunk.messageId ?? currentMessageId ?? generateId()
							});
							break;
						case "finish-step":
							controller.enqueue({
								type: "step-finish",
								path: [],
								finishReason: chunk.finishReason,
								usage: chunk.usage,
								isContinued: chunk.isContinued
							});
							break;
						case "finish":
							controller.enqueue({
								type: "message-finish",
								path: [],
								finishReason: chunk.finishReason,
								usage: chunk.usage
							});
							break;
						case "error":
							controller.enqueue({
								type: "error",
								path: [],
								error: chunk.errorText
							});
							break;
						default: break;
					}
				},
				flush() {
					activeToolCallArgsText?.close();
					toolCallControllers.forEach((ctrl) => ctrl.close());
					toolCallControllers.clear();
				}
			});
			return readable.pipeThrough(new TextDecoderStream()).pipeThrough(new LineDecoderStream()).pipeThrough(new SSEEventStream$1()).pipeThrough(new TransformStream({
				transform(event, controller) {
					if (event.event !== "message") throw new Error(`Unknown SSE event type: ${event.event}`);
					if (event.data === "[DONE]") {
						receivedDone = true;
						controller.terminate();
						return;
					}
					controller.enqueue(JSON.parse(event.data));
				},
				flush() {
					if (!receivedDone) throw new Error("Stream ended abruptly without receiving [DONE] marker");
				}
			})).pipeThrough(transform);
		});
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/accumulators/AssistantMessageStream.js
var AssistantMessageStream = class AssistantMessageStream {
	readable;
	constructor(readable) {
		this.readable = readable;
		this.readable = readable;
	}
	static fromAssistantStream(stream) {
		return new AssistantMessageStream(stream.pipeThrough(new AssistantMessageAccumulator()));
	}
	async unstable_result() {
		let last;
		for await (const chunk of this) last = chunk;
		if (!last) return {
			role: "assistant",
			status: {
				type: "complete",
				reason: "unknown"
			},
			parts: [],
			content: [],
			metadata: {
				unstable_state: null,
				unstable_data: [],
				unstable_annotations: [],
				steps: [],
				custom: {}
			}
		};
		return last;
	}
	[Symbol.asyncIterator]() {
		const reader = this.readable.getReader();
		return { async next() {
			const { done, value } = await reader.read();
			return done ? {
				done: true,
				value: void 0
			} : {
				done: false,
				value
			};
		} };
	}
	tee() {
		const [readable1, readable2] = this.readable.tee();
		return [new AssistantMessageStream(readable1), new AssistantMessageStream(readable2)];
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/tool/ToolResponse.js
var TOOL_RESPONSE_SYMBOL = Symbol.for("aui.tool-response");
/**
* Tool result wrapper for separating UI-visible output from model-visible
* output.
*
* Return `ToolResponse` from a tool when you need to attach an artifact, mark
* the result as an error, or control the content sent back to the model.
*
* @example
* ```ts
* return new ToolResponse({
*   result: { title: "Report ready" },
*   artifact: { reportId },
*   modelContent: [{ type: "text", text: "The report is ready." }],
* });
* ```
*/
var ToolResponse = class ToolResponse {
	get [TOOL_RESPONSE_SYMBOL]() {
		return true;
	}
	artifact;
	result;
	isError;
	modelContent;
	messages;
	constructor(options) {
		if (options.artifact !== void 0) this.artifact = options.artifact;
		this.result = options.result;
		this.isError = options.isError ?? false;
		if (options.modelContent !== void 0) this.modelContent = options.modelContent;
		if (options.messages !== void 0) this.messages = options.messages;
	}
	static [Symbol.hasInstance](obj) {
		return typeof obj === "object" && obj !== null && TOOL_RESPONSE_SYMBOL in obj;
	}
	/**
	* Converts a plain tool return value into a {@link ToolResponse}.
	*
	* Existing `ToolResponse` instances are returned unchanged. `undefined`
	* becomes the string `"<no result>"` so downstream protocol chunks always
	* carry a concrete result.
	*/
	static toResponse(result) {
		if (result instanceof ToolResponse) return result;
		return new ToolResponse({ result: result === void 0 ? "<no result>" : result });
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/utils/withPromiseOrValue.js
function withPromiseOrValue(callback, thenHandler, catchHandler) {
	try {
		const promiseOrValue = callback();
		if (typeof promiseOrValue === "object" && promiseOrValue !== null && "then" in promiseOrValue) return promiseOrValue.then(thenHandler, catchHandler);
		else thenHandler(promiseOrValue);
	} catch (e) {
		catchHandler(e);
	}
}
//#endregion
//#region node_modules/assistant-stream/dist/core/tool/ToolCallReader.js
function getField(obj, fieldPath) {
	let current = obj;
	for (const key of fieldPath) {
		if (current === void 0 || current === null) return;
		current = current[key];
	}
	return current;
}
var GetHandle = class {
	resolve;
	reject;
	disposed = false;
	fieldPath;
	constructor(resolve, reject, fieldPath) {
		this.resolve = resolve;
		this.reject = reject;
		this.fieldPath = fieldPath;
	}
	update(args) {
		if (this.disposed) return;
		try {
			if (getPartialJsonObjectFieldState(args, this.fieldPath) === "complete") {
				const value = getField(args, this.fieldPath);
				if (value !== void 0) {
					this.resolve(value);
					this.dispose();
				}
			}
		} catch (e) {
			this.reject(e);
			this.dispose();
		}
	}
	end(args) {
		if (this.disposed) return;
		try {
			const value = getField(args, this.fieldPath);
			this.resolve(value);
		} catch (e) {
			this.reject(e);
		} finally {
			this.dispose();
		}
	}
	dispose() {
		this.disposed = true;
	}
};
var StreamValuesHandle = class {
	controller;
	disposed = false;
	fieldPath;
	constructor(controller, fieldPath) {
		this.controller = controller;
		this.fieldPath = fieldPath;
	}
	update(args) {
		if (this.disposed) return;
		try {
			const value = getField(args, this.fieldPath);
			if (value !== void 0) this.controller.enqueue(value);
			if (getPartialJsonObjectFieldState(args, this.fieldPath) === "complete") {
				this.controller.close();
				this.dispose();
			}
		} catch (e) {
			this.controller.error(e);
			this.dispose();
		}
	}
	end() {
		if (this.disposed) return;
		this.controller.close();
		this.dispose();
	}
	dispose() {
		this.disposed = true;
	}
};
var StreamTextHandle = class {
	controller;
	disposed = false;
	fieldPath;
	lastValue = void 0;
	constructor(controller, fieldPath) {
		this.controller = controller;
		this.fieldPath = fieldPath;
	}
	update(args) {
		if (this.disposed) return;
		try {
			const value = getField(args, this.fieldPath);
			if (value !== void 0 && typeof value === "string") {
				const delta = value.substring(this.lastValue?.length || 0);
				this.lastValue = value;
				this.controller.enqueue(delta);
			}
			if (getPartialJsonObjectFieldState(args, this.fieldPath) === "complete") {
				this.controller.close();
				this.dispose();
			}
		} catch (e) {
			this.controller.error(e);
			this.dispose();
		}
	}
	end() {
		if (this.disposed) return;
		this.controller.close();
		this.dispose();
	}
	dispose() {
		this.disposed = true;
	}
};
var ForEachHandle = class {
	controller;
	disposed = false;
	fieldPath;
	processedIndexes = /* @__PURE__ */ new Set();
	constructor(controller, fieldPath) {
		this.controller = controller;
		this.fieldPath = fieldPath;
	}
	update(args) {
		if (this.disposed) return;
		try {
			const array = getField(args, this.fieldPath);
			if (!Array.isArray(array)) return;
			for (let i = 0; i < array.length; i++) if (!this.processedIndexes.has(i)) {
				if (getPartialJsonObjectFieldState(args, [...this.fieldPath, i]) === "complete") {
					this.controller.enqueue(array[i]);
					this.processedIndexes.add(i);
				}
			}
			if (getPartialJsonObjectFieldState(args, this.fieldPath) === "complete") {
				this.controller.close();
				this.dispose();
			}
		} catch (e) {
			this.controller.error(e);
			this.dispose();
		}
	}
	end() {
		if (this.disposed) return;
		this.controller.close();
		this.dispose();
	}
	dispose() {
		this.disposed = true;
	}
};
var ToolCallArgsReaderImpl = class {
	argTextDeltas;
	handles = /* @__PURE__ */ new Set();
	args = parsePartialJsonObject("");
	finished = false;
	constructor(argTextDeltas) {
		this.argTextDeltas = argTextDeltas;
		this.processStream();
	}
	async processStream() {
		try {
			let accumulatedText = "";
			const reader = this.argTextDeltas.getReader();
			while (true) {
				const { value, done } = await reader.read();
				if (done) break;
				accumulatedText += value;
				const parsedArgs = parsePartialJsonObject(accumulatedText);
				if (parsedArgs !== void 0) {
					this.args = parsedArgs;
					for (const handle of this.handles) handle.update(parsedArgs);
				}
			}
		} catch (error) {
			console.error("Error processing argument stream:", error);
		} finally {
			this.finished = true;
			for (const handle of this.handles) handle.end(this.args);
			this.handles.clear();
		}
	}
	get(...fieldPath) {
		return new Promise((resolve, reject) => {
			const handle = new GetHandle(resolve, reject, fieldPath);
			if (this.args && getPartialJsonObjectFieldState(this.args, fieldPath) === "complete") {
				const value = getField(this.args, fieldPath);
				if (value !== void 0) {
					resolve(value);
					return;
				}
			}
			if (this.finished) {
				handle.end(this.args);
				return;
			}
			this.handles.add(handle);
			handle.update(this.args);
		});
	}
	streamValues(...fieldPath) {
		const simplePath = fieldPath;
		let handle;
		return asAsyncIterableStream(new ReadableStream({
			start: (controller) => {
				handle = new StreamValuesHandle(controller, simplePath);
				if (!this.finished) this.handles.add(handle);
				handle.update(this.args);
				if (this.finished) handle.end();
			},
			cancel: () => {
				if (handle) {
					handle.dispose();
					this.handles.delete(handle);
				}
			}
		}));
	}
	streamText(...fieldPath) {
		const simplePath = fieldPath;
		let handle;
		return asAsyncIterableStream(new ReadableStream({
			start: (controller) => {
				handle = new StreamTextHandle(controller, simplePath);
				if (!this.finished) this.handles.add(handle);
				handle.update(this.args);
				if (this.finished) handle.end();
			},
			cancel: () => {
				if (handle) {
					handle.dispose();
					this.handles.delete(handle);
				}
			}
		}));
	}
	forEach(...fieldPath) {
		const simplePath = fieldPath;
		let handle;
		return asAsyncIterableStream(new ReadableStream({
			start: (controller) => {
				handle = new ForEachHandle(controller, simplePath);
				if (!this.finished) this.handles.add(handle);
				handle.update(this.args);
				if (this.finished) handle.end();
			},
			cancel: () => {
				if (handle) {
					handle.dispose();
					this.handles.delete(handle);
				}
			}
		}));
	}
};
var ToolCallResponseReaderImpl = class {
	promise;
	constructor(promise) {
		this.promise = promise;
	}
	get() {
		return this.promise;
	}
};
var ToolCallReaderImpl = class {
	args;
	response;
	writable;
	resolve;
	argsText = "";
	constructor() {
		const stream = new TransformStream();
		this.writable = stream.writable;
		this.args = new ToolCallArgsReaderImpl(stream.readable);
		const { promise, resolve } = promiseWithResolvers();
		this.resolve = resolve;
		this.response = new ToolCallResponseReaderImpl(promise);
	}
	async appendArgsTextDelta(text) {
		const writer = this.writable.getWriter();
		try {
			await writer.write(text);
		} catch (err) {
			console.warn(err);
		} finally {
			writer.releaseLock();
		}
		this.argsText += text;
	}
	async finishArgsText() {
		const writer = this.writable.getWriter();
		try {
			await writer.close();
		} catch (err) {
			console.warn(err);
		} finally {
			writer.releaseLock();
		}
	}
	setResponse(value) {
		this.resolve(value);
	}
	result = { get: async () => {
		return (await this.response.get()).result;
	} };
};
//#endregion
//#region node_modules/assistant-stream/dist/core/tool/ToolExecutionStream.js
var ToolExecutionStream = class extends PipeableTransformStream {
	constructor(options) {
		const toolCallPromises = /* @__PURE__ */ new Map();
		const toolCallControllers = /* @__PURE__ */ new Map();
		super((readable) => {
			const transform = new TransformStream({
				async transform(chunk, controller) {
					if (chunk.type !== "part-finish" || chunk.meta.type !== "tool-call") controller.enqueue(chunk);
					switch (chunk.type) {
						case "part-start":
							if (chunk.part.type === "tool-call") {
								const reader = new ToolCallReaderImpl();
								toolCallControllers.set(chunk.part.toolCallId, reader);
								options.streamCall({
									reader,
									toolCallId: chunk.part.toolCallId,
									toolName: chunk.part.toolName
								});
							}
							break;
						case "text-delta":
							if (chunk.meta.type === "tool-call") {
								const toolCallId = chunk.meta.toolCallId;
								const controller = toolCallControllers.get(toolCallId);
								if (!controller) throw new Error("No controller found for tool call");
								await controller.appendArgsTextDelta(chunk.textDelta);
							}
							break;
						case "result": {
							if (chunk.meta.type !== "tool-call") break;
							const { toolCallId } = chunk.meta;
							const controller = toolCallControllers.get(toolCallId);
							if (!controller) throw new Error("No controller found for tool call");
							controller.setResponse(new ToolResponse({
								result: chunk.result,
								artifact: chunk.artifact,
								isError: chunk.isError,
								modelContent: chunk.modelContent
							}));
							break;
						}
						case "tool-call-args-text-finish": {
							if (chunk.meta.type !== "tool-call") break;
							const { toolCallId, toolName } = chunk.meta;
							const streamController = toolCallControllers.get(toolCallId);
							if (!streamController) throw new Error("No controller found for tool call");
							await streamController.finishArgsText();
							let isExecuting = false;
							const promise = withPromiseOrValue(() => {
								let args;
								try {
									args = import_secure_json_parse.default.parse(streamController.argsText);
								} catch (e) {
									throw new Error(`Function parameter parsing failed. ${JSON.stringify(e.message)}`);
								}
								const executeResult = options.execute({
									toolCallId,
									toolName,
									args
								});
								if (executeResult !== void 0) {
									isExecuting = true;
									options.onExecutionStart?.(toolCallId, toolName);
								}
								return executeResult;
							}, (c) => {
								if (isExecuting) options.onExecutionEnd?.(toolCallId, toolName);
								if (c === void 0) return;
								const result = new ToolResponse({
									artifact: c.artifact,
									result: c.result,
									isError: c.isError,
									messages: c.messages,
									modelContent: c.modelContent
								});
								streamController.setResponse(result);
								controller.enqueue({
									type: "result",
									path: chunk.path,
									...result
								});
							}, (e) => {
								if (isExecuting) options.onExecutionEnd?.(toolCallId, toolName);
								const result = new ToolResponse({
									result: String(e),
									isError: true
								});
								streamController.setResponse(result);
								controller.enqueue({
									type: "result",
									path: chunk.path,
									...result
								});
							});
							if (promise) toolCallPromises.set(toolCallId, promise);
							break;
						}
						case "part-finish": {
							if (chunk.meta.type !== "tool-call") break;
							const { toolCallId } = chunk.meta;
							const toolCallPromise = toolCallPromises.get(toolCallId);
							if (toolCallPromise) toolCallPromise.then(() => {
								toolCallPromises.delete(toolCallId);
								toolCallControllers.delete(toolCallId);
								controller.enqueue(chunk);
							});
							else controller.enqueue(chunk);
						}
					}
				},
				async flush() {
					await Promise.all(toolCallPromises.values());
				}
			});
			return readable.pipeThrough(new AssistantMetaTransformStream()).pipeThrough(transform);
		});
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/tool/toolResultStream.js
var isStandardSchemaV1 = (schema) => {
	return typeof schema === "object" && schema !== null && "~standard" in schema && schema["~standard"].version === 1;
};
function getToolResponse(tools, abortSignal, toolCall, human) {
	const tool = tools?.[toolCall.toolName];
	if (!tool?.execute) return void 0;
	const getResult = async (toolExecute) => {
		if (abortSignal.aborted) return new ToolResponse({
			result: "Tool execution was cancelled.",
			isError: true
		});
		let executeFn = toolExecute;
		if (isStandardSchemaV1(tool.parameters)) {
			let result = tool.parameters["~standard"].validate(toolCall.args);
			if (result instanceof Promise) result = await result;
			if (result.issues) executeFn = tool.experimental_onSchemaValidationError ?? (() => {
				throw new Error(`Function parameter validation failed. ${JSON.stringify(result.issues)}`);
			});
		}
		const abortPromise = new Promise((resolve) => {
			const onAbort = () => {
				queueMicrotask(() => {
					queueMicrotask(() => {
						resolve(new ToolResponse({
							result: "Tool execution was cancelled.",
							isError: true
						}));
					});
				});
			};
			if (abortSignal.aborted) onAbort();
			else abortSignal.addEventListener("abort", onAbort, { once: true });
		});
		const executePromise = (async () => {
			const result = await executeFn(toolCall.args, {
				toolCallId: toolCall.toolCallId,
				abortSignal,
				human: (payload) => human(toolCall.toolCallId, payload)
			});
			const response = ToolResponse.toResponse(result);
			if (tool.toModelOutput && !response.isError && response.modelContent === void 0) try {
				const modelContent = await tool.toModelOutput({
					toolCallId: toolCall.toolCallId,
					input: toolCall.args,
					output: response.result
				});
				return new ToolResponse({
					result: response.result,
					artifact: response.artifact,
					isError: response.isError,
					messages: response.messages,
					modelContent
				});
			} catch (e) {
				console.warn(`[assistant-stream] tool "${toolCall.toolName}" toModelOutput threw; falling back to default projection.`, e);
			}
			return response;
		})();
		return Promise.race([executePromise, abortPromise]);
	};
	return getResult(tool.execute);
}
function getToolStreamResponse(tools, abortSignal, reader, context, human) {
	tools?.[context.toolName]?.streamCall?.(reader, {
		toolCallId: context.toolCallId,
		abortSignal,
		human: (payload) => human(context.toolCallId, payload)
	});
}
async function unstable_runPendingTools(message, tools, abortSignal, human) {
	const toolCallPromises = message.parts.filter((part) => part.type === "tool-call").map(async (part) => {
		const promiseOrUndefined = getToolResponse(tools, abortSignal, part, human ?? (async () => {
			throw new Error("Tool human input is not supported in this context");
		}));
		if (promiseOrUndefined) {
			const result = await promiseOrUndefined;
			return {
				toolCallId: part.toolCallId,
				result
			};
		}
		return null;
	});
	const toolCallResults = (await Promise.all(toolCallPromises)).filter((result) => result !== null);
	if (toolCallResults.length === 0) return message;
	const toolCallResultsById = toolCallResults.reduce((acc, { toolCallId, result }) => {
		acc[toolCallId] = result;
		return acc;
	}, {});
	const updatedParts = message.parts.map((p) => {
		if (p.type === "tool-call") {
			const toolResponse = toolCallResultsById[p.toolCallId];
			if (toolResponse) return {
				...p,
				state: "result",
				...toolResponse.artifact !== void 0 ? { artifact: toolResponse.artifact } : {},
				...toolResponse.modelContent !== void 0 ? { modelContent: toolResponse.modelContent } : {},
				result: toolResponse.result,
				isError: toolResponse.isError
			};
		}
		return p;
	});
	return {
		...message,
		parts: updatedParts,
		content: updatedParts
	};
}
/**
* Transform stream that executes frontend tools and appends tool results.
*
* The transform watches streamed tool-call arguments, runs the matching
* frontend tool once its arguments are complete, and emits a result chunk for
* the tool call. Backend and human tools pass through according to their tool
* definition.
*
* @param tools Tool registry or function returning the current registry.
* @param abortSignal Signal, or signal getter, used for the current run.
* @param human Callback used to resolve human-tool requests from UI input.
* @param options Optional execution lifecycle callbacks.
*/
function toolResultStream(tools, abortSignal, human, options) {
	const toolsFn = typeof tools === "function" ? tools : () => tools;
	const abortSignalFn = typeof abortSignal === "function" ? abortSignal : () => abortSignal;
	return new ToolExecutionStream({
		execute: (toolCall) => getToolResponse(toolsFn(), abortSignalFn(), toolCall, human),
		streamCall: ({ reader, ...context }) => getToolStreamResponse(toolsFn(), abortSignalFn(), reader, context, human),
		onExecutionStart: options?.onExecutionStart,
		onExecutionEnd: options?.onExecutionEnd
	});
}
//#endregion
//#region node_modules/assistant-stream/dist/core/tool/schema-utils.js
function isStandardSchema(schema) {
	return typeof schema === "object" && schema !== null && "~standard" in schema && typeof schema["~standard"] === "object";
}
function hasToJSONSchemaMethod(schema) {
	return typeof schema === "object" && schema !== null && "toJSONSchema" in schema && typeof schema.toJSONSchema === "function";
}
function hasToJSONMethod(schema) {
	return typeof schema === "object" && schema !== null && "toJSON" in schema && typeof schema.toJSON === "function";
}
/**
* Converts a schema to JSONSchema7.
* Supports:
* - StandardSchemaV1 with ~standard.toJSONSchema (e.g., Zod v4)
* - StandardSchemaV1 with ~standard.jsonSchema.input() (e.g., Zod v4)
* - Objects with toJSONSchema() method (e.g., Zod v4)
* - Objects with toJSON() method
* - Plain JSONSchema7 objects (must have a "type" property)
*/
function toJSONSchema(schema) {
	if (isStandardSchema(schema)) {
		const toJSONSchemaMethod = schema["~standard"].toJSONSchema;
		if (typeof toJSONSchemaMethod === "function") return toJSONSchemaMethod();
		const jsonSchema = schema["~standard"].jsonSchema;
		if (typeof jsonSchema === "object" && jsonSchema !== null && typeof jsonSchema.input === "function") return jsonSchema.input();
	}
	if (hasToJSONSchemaMethod(schema)) return schema.toJSONSchema();
	if (hasToJSONMethod(schema)) return schema.toJSON();
	if (isStandardSchema(schema)) throw new Error("Could not convert schema to JSON Schema. The schema implements Standard Schema but does not support JSON Schema conversion. If you are using Zod, please upgrade to Zod v4 (npm install zod@latest). Alternatively, pass a plain JSON Schema object instead.");
	return schema;
}
/**
* Returns a copy of the JSON Schema with `required` removed recursively,
* making every property optional. Array item schemas are left unchanged.
*/
function toPartialJSONSchema(schema) {
	const { required: _, ...result } = schema;
	if (result.properties) result.properties = Object.fromEntries(Object.entries(result.properties).map(([key, prop]) => {
		if (typeof prop === "object" && prop !== null && !Array.isArray(prop)) {
			const p = prop;
			return [key, p.properties != null ? toPartialJSONSchema(p) : prop];
		}
		return [key, prop];
	}));
	return result;
}
function defaultToolFilter(_name, tool) {
	return !tool.disabled && tool.type !== "backend" && (tool.type !== "frontend" || tool.execute !== void 0);
}
function toolHasUploadableParameters(tool) {
	return tool.parameters !== void 0 && !tool.unstable_backendDefault?.parameters;
}
/**
* Converts a record of tools to a record of tool definitions with JSON Schema parameters.
* By default, filters out disabled tools and backend tools.
*
* Entries are emitted in alphabetical order so the resulting request body is
* byte-identical regardless of the order in which tools were registered. This
* keeps provider prompt caches stable across renders that mount tools in
* different orders.
*/
function toToolsJSONSchema(tools, options = {}) {
	if (!tools) return {};
	const filter = options.filter ?? defaultToolFilter;
	return Object.fromEntries(Object.entries(tools).filter(([name, tool]) => filter(name, tool)).filter((entry) => toolHasUploadableParameters(entry[1])).sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0).map(([name, tool]) => [name, {
		...tool.description && { description: tool.description },
		parameters: toJSONSchema(tool.parameters),
		...tool.providerOptions && { providerOptions: tool.providerOptions }
	}]));
}
//#endregion
//#region node_modules/assistant-stream/dist/core/object/createObjectStream.js
var ObjectStreamControllerImpl = class {
	_controller;
	_abortController = new AbortController();
	_accumulator;
	get abortSignal() {
		return this._abortController.signal;
	}
	constructor(controller, defaultValue) {
		this._controller = controller;
		this._accumulator = new ObjectStreamAccumulator(defaultValue);
	}
	enqueue(operations) {
		this._accumulator.append(operations);
		this._controller.enqueue({
			snapshot: this._accumulator.state,
			operations
		});
	}
	__internalError(error) {
		this._controller.error(error);
	}
	__internalClose() {
		this._controller.close();
	}
	__internalCancel(reason) {
		this._abortController.abort(reason);
	}
};
var getStreamControllerPair = (defaultValue) => {
	let controller;
	return [new ReadableStream({
		start(c) {
			controller = new ObjectStreamControllerImpl(c, defaultValue);
		},
		cancel(reason) {
			controller.__internalCancel(reason);
		}
	}), controller];
};
var createObjectStream = ({ execute, defaultValue = {} }) => {
	const [stream, controller] = getStreamControllerPair(defaultValue);
	withPromiseOrValue(() => execute(controller), () => {
		controller.__internalClose();
	}, (e) => {
		controller.__internalError(e);
	});
	return stream;
};
//#endregion
//#region node_modules/assistant-stream/dist/core/utils/stream/SSE.js
var SSEEncoder = class SSEEncoder extends PipeableTransformStream {
	static headers = new Headers({
		"Content-Type": "text/event-stream",
		"Cache-Control": "no-cache",
		Connection: "keep-alive"
	});
	headers = SSEEncoder.headers;
	constructor() {
		super((readable) => readable.pipeThrough(new TransformStream({ transform(chunk, controller) {
			controller.enqueue(`data: ${JSON.stringify(chunk)}\n\n`);
		} })).pipeThrough(new TextEncoderStream()));
	}
};
var SSEEventStream = class extends TransformStream {
	constructor() {
		let eventBuffer = {};
		let dataLines = [];
		super({
			start() {
				eventBuffer = {};
				dataLines = [];
			},
			transform(line, controller) {
				if (line.startsWith(":")) return;
				if (line === "") {
					if (dataLines.length > 0) controller.enqueue({
						event: eventBuffer.event || "message",
						data: dataLines.join("\n"),
						id: eventBuffer.id,
						retry: eventBuffer.retry
					});
					eventBuffer = {};
					dataLines = [];
					return;
				}
				const [field, ...rest] = line.split(":");
				const value = rest.join(":").trimStart();
				switch (field) {
					case "event":
						eventBuffer.event = value;
						break;
					case "data":
						dataLines.push(value);
						break;
					case "id":
						eventBuffer.id = value;
						break;
					case "retry":
						eventBuffer.retry = Number(value);
						break;
				}
			},
			flush(controller) {
				if (dataLines.length > 0) controller.enqueue({
					event: eventBuffer.event || "message",
					data: dataLines.join("\n"),
					id: eventBuffer.id,
					retry: eventBuffer.retry
				});
			}
		});
	}
};
var SSEDecoder = class extends PipeableTransformStream {
	constructor() {
		super((readable) => readable.pipeThrough(new TextDecoderStream()).pipeThrough(new LineDecoderStream()).pipeThrough(new SSEEventStream()).pipeThrough(new TransformStream({ transform(event, controller) {
			switch (event.event) {
				case "message":
					controller.enqueue(JSON.parse(event.data));
					break;
				default: throw new Error(`Unknown SSE event type: ${event.event}`);
			}
		} })));
	}
};
//#endregion
//#region node_modules/assistant-stream/dist/core/object/ObjectStreamResponse.js
var ObjectStreamEncoder = class extends PipeableTransformStream {
	constructor() {
		super((readable) => readable.pipeThrough((() => {
			class ObjectStreamTransformer {
				#isFirstChunk = true;
				start() {}
				transform(chunk, controller) {
					if (this.#isFirstChunk && chunk.snapshot && Object.keys(chunk.snapshot).length > 0) controller.enqueue([{
						type: "set",
						path: [],
						value: chunk.snapshot
					}, ...chunk.operations]);
					else controller.enqueue(chunk.operations);
					this.#isFirstChunk = false;
				}
			}
			return new TransformStream(new ObjectStreamTransformer());
		})()).pipeThrough(new SSEEncoder()));
	}
};
var ObjectStreamDecoder = class extends PipeableTransformStream {
	constructor() {
		const accumulator = new ObjectStreamAccumulator();
		super((readable) => readable.pipeThrough(new SSEDecoder()).pipeThrough(new TransformStream({ transform(operations, controller) {
			accumulator.append(operations);
			controller.enqueue({
				snapshot: accumulator.state,
				operations
			});
		} })));
	}
};
var ObjectStreamResponse = class extends Response {
	constructor(body) {
		super(body.pipeThrough(new ObjectStreamEncoder()), { headers: new Headers({
			"Content-Type": "text/event-stream",
			"Cache-Control": "no-cache",
			Connection: "keep-alive",
			"Assistant-Stream-Format": "object-stream/v0"
		}) });
	}
};
var fromObjectStreamResponse = (response) => {
	if (!response.ok) throw new Error(`Response failed, status ${response.status}`);
	if (!response.body) throw new Error("Response body is null");
	if (response.headers.get("Content-Type") !== "text/event-stream") throw new Error("Response is not an event stream");
	if (response.headers.get("Assistant-Stream-Format") !== "object-stream/v0") throw new Error("Unsupported Assistant-Stream-Format header");
	return response.body.pipeThrough(new ObjectStreamDecoder());
};
//#endregion
//#region node_modules/assistant-stream/dist/core/converters/toGenericMessages.js
var IMAGE_MEDIA_TYPES = {
	jpg: "image/jpeg",
	jpeg: "image/jpeg",
	png: "image/png",
	gif: "image/gif",
	webp: "image/webp",
	svg: "image/svg+xml",
	avif: "image/avif",
	bmp: "image/bmp",
	ico: "image/x-icon",
	tiff: "image/tiff",
	tif: "image/tiff",
	heic: "image/heic",
	heif: "image/heif"
};
function inferImageMediaType(url) {
	if (url.startsWith("data:")) {
		const match = url.match(/^data:([^;,]+)/);
		if (match?.[1]) return match[1];
	}
	const [pathWithoutParams = ""] = url.split(/[?#]/);
	return IMAGE_MEDIA_TYPES[pathWithoutParams.split(".").pop()?.toLowerCase() ?? ""] ?? "image/png";
}
function toUrlOrString(value) {
	try {
		return new URL(value);
	} catch {
		return value;
	}
}
function processToolCall(part, accumulator) {
	if (!part.toolCallId || !part.toolName) return false;
	accumulator.textParts.push({
		type: "tool-call",
		toolCallId: part.toolCallId,
		toolName: part.toolName,
		args: part.args ?? {}
	});
	if (part.result !== void 0) {
		const toolResult = {
			type: "tool-result",
			toolCallId: part.toolCallId,
			toolName: part.toolName,
			result: part.result
		};
		if (part.isError) toolResult.isError = true;
		accumulator.toolResults.push(toolResult);
		return true;
	}
	return false;
}
function flushAccumulator(accumulator, result) {
	if (accumulator.textParts.length > 0) {
		result.push({
			role: "assistant",
			content: accumulator.textParts
		});
		accumulator.textParts = [];
	}
	if (accumulator.toolResults.length > 0) {
		result.push({
			role: "tool",
			content: accumulator.toolResults
		});
		accumulator.toolResults = [];
	}
}
function convertSystemMessage(message, result) {
	const textPart = message.content.find((p) => p.type === "text");
	if (textPart?.text) result.push({
		role: "system",
		content: textPart.text
	});
}
function convertUserMessage(message, result) {
	const attachments = message.attachments ?? [];
	const allContent = [...message.content, ...attachments.flatMap((a) => a.content)];
	const content = [];
	for (const part of allContent) if (part.type === "text" && part.text) content.push({
		type: "text",
		text: part.text
	});
	else if (part.type === "image" && part.image) content.push({
		type: "file",
		data: toUrlOrString(part.image),
		mediaType: inferImageMediaType(part.image)
	});
	else if (part.type === "file" && part.data && part.mimeType) content.push({
		type: "file",
		data: toUrlOrString(part.data),
		mediaType: part.mimeType
	});
	if (content.length > 0) result.push({
		role: "user",
		content
	});
}
function convertAssistantMessage(message, result) {
	const accumulator = {
		textParts: [],
		toolResults: []
	};
	let hasPendingToolResults = false;
	for (const part of message.content) if (part.type === "text" && part.text) {
		if (hasPendingToolResults) {
			flushAccumulator(accumulator, result);
			hasPendingToolResults = false;
		}
		accumulator.textParts.push({
			type: "text",
			text: part.text
		});
	} else if (part.type === "tool-call") {
		if (processToolCall(part, accumulator)) hasPendingToolResults = true;
	}
	flushAccumulator(accumulator, result);
}
/**
* Converts thread messages to generic LLM messages.
* This format can then be easily converted to provider-specific formats.
*/
function toGenericMessages(messages) {
	const result = [];
	for (const message of messages) switch (message.role) {
		case "system":
			convertSystemMessage(message, result);
			break;
		case "user":
			convertUserMessage(message, result);
			break;
		case "assistant":
			convertAssistantMessage(message, result);
			break;
	}
	return result;
}
//#endregion
export { AssistantMetaTransformStream as A, parsePartialJsonObject as C, customAlphabet as D, createAssistantStreamResponse as E, DataStreamDecoder as O, getPartialJsonObjectMeta as S, createAssistantStreamController as T, PlainTextEncoder as _, toJSONSchema as a, asAsyncIterableStream as b, toolResultStream as c, ToolResponse as d, AssistantMessageStream as f, PlainTextDecoder as g, AssistantTransportEncoder as h, createObjectStream as i, AssistantStream as j, DataStreamEncoder as k, unstable_runPendingTools as l, AssistantTransportDecoder as m, ObjectStreamResponse as n, toPartialJSONSchema as o, UIMessageStreamDecoder as p, fromObjectStreamResponse as r, toToolsJSONSchema as s, toGenericMessages as t, ToolExecutionStream as u, AssistantMessageAccumulator as v, createAssistantStream as w, getPartialJsonObjectFieldState as x, createInitialMessage as y };

//# sourceMappingURL=dist-B7AFgo39.js.map