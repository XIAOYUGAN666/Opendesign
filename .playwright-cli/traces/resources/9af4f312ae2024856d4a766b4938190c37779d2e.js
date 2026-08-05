import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/assistant-ui/model-selector.tsx");const memo = __vite__cjsImport0_react["memo"]; const useCallback = __vite__cjsImport0_react["useCallback"]; const useEffect = __vite__cjsImport0_react["useEffect"]; const useMemo = __vite__cjsImport0_react["useMemo"]; const useRef = __vite__cjsImport0_react["useRef"]; const useState = __vite__cjsImport0_react["useState"]; const createContext = __vite__cjsImport0_react["createContext"]; const useContext = __vite__cjsImport0_react["useContext"];const _jsxDEV = __vite__cjsImport10_react_jsxDevRuntime["jsxDEV"]; const _Fragment = __vite__cjsImport10_react_jsxDevRuntime["Fragment"];"use client";
import __vite__cjsImport0_react from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { cva } from "/node_modules/.vite/deps/class-variance-authority.js?v=ce841870";
import { CheckIcon, ChevronDownIcon } from "/node_modules/.vite/deps/lucide-react.js?v=4c432e3e";
import { useAui } from "/node_modules/.vite/deps/@assistant-ui_react.js?v=6f655696";
import { cn } from "/src/lib/utils.ts";
import { buttonInteractionClasses } from "/src/components/ui/button.tsx";
import { Popover, PopoverContent, PopoverTrigger } from "/src/components/ui/popover.tsx";
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandSeparator } from "/src/components/ui/command.tsx";
import { RadioGroup } from "/node_modules/.vite/deps/@base-ui_react_radio-group.js?v=7f42aebf";
import { Radio } from "/node_modules/.vite/deps/@base-ui_react_radio.js?v=6f77a922";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/model-selector.tsx";
import __vite__cjsImport10_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
var _s = $RefreshSig$(), _s2 = $RefreshSig$(), _s3 = $RefreshSig$(), _s4 = $RefreshSig$(), _s5 = $RefreshSig$(), _s6 = $RefreshSig$(), _s7 = $RefreshSig$(), _s8 = $RefreshSig$(), _s9 = $RefreshSig$(), _s10 = $RefreshSig$(), _s11 = $RefreshSig$();
export const DEFAULT_EFFORT_OPTIONS = [
	{
		id: "low",
		name: "Low"
	},
	{
		id: "medium",
		name: "Med"
	},
	{
		id: "high",
		name: "High"
	}
];
function getModelEfforts(model) {
	if (!model?.efforts) return undefined;
	return model.efforts === true ? DEFAULT_EFFORT_OPTIONS : model.efforts;
}
function resolveEffort(efforts, effort) {
	if (effort === undefined) return undefined;
	return efforts?.some((e) => e.id === effort) ? effort : undefined;
}
/**
* Returns the effort id if the given model supports it, otherwise undefined.
* Effort selection is kept sticky across model switches; this resolves what
* actually applies to the current model.
*/
export function resolveModelEffort(models, modelId, effort) {
	return resolveEffort(getModelEfforts(models.find((m) => m.id === modelId)), effort);
}
function useControllableState({ prop, defaultProp, onChange }) {
	_s();
	const [internal, setInternal] = useState(defaultProp);
	const isControlled = prop !== undefined;
	const value = isControlled ? prop : internal;
	// Read onChange through a ref so inline callbacks don't recreate the setter
	// (and with it the memoized context value) every render.
	const onChangeRef = useRef(onChange);
	useEffect(() => {
		onChangeRef.current = onChange;
	});
	const setValue = useCallback((next) => {
		if (!isControlled) setInternal(next);
		onChangeRef.current?.(next);
	}, [isControlled]);
	return [value, setValue];
}
_s(useControllableState, "azZFKCo4qan4Ar1bH/okU07rWug=");
const ModelSelectorContext = createContext(null);
_c = ModelSelectorContext;
function useModelSelectorContext() {
	_s2();
	const ctx = useContext(ModelSelectorContext);
	if (!ctx) {
		throw new Error("ModelSelector sub-components must be used within ModelSelector.Root");
	}
	return ctx;
}
_s2(useModelSelectorContext, "/dMy7t63NXD4eYACoT93CePwGrg=");
/**
* The selected model's effort levels and the active selection. Use it to build
* a custom effort UI inside ModelSelector.Content (e.g. a slider or a shadcn
* DropdownMenu) when the built-in ModelSelector.Effort layout doesn't fit.
* `efforts` is undefined for models without configurable reasoning.
*/
export function useModelSelectorEfforts() {
	_s3();
	const { efforts, effort, setEffort } = useModelSelectorContext();
	return {
		efforts,
		effort,
		setEffort
	};
}
_s3(useModelSelectorEfforts, "20n91dXbXFm4IDYubyYFzY9FP2I=", false, function() {
	return [useModelSelectorContext];
});
function ModelSelectorRoot({ models, value: valueProp, defaultValue, onValueChange, effort: effortProp, defaultEffort, onEffortChange, open: openProp, defaultOpen, onOpenChange, children }) {
	_s4();
	const [value, setValue] = useControllableState({
		prop: valueProp,
		defaultProp: defaultValue ?? models[0]?.id,
		onChange: onValueChange
	});
	const [effort, setEffort] = useControllableState({
		prop: effortProp,
		defaultProp: defaultEffort,
		onChange: onEffortChange
	});
	const [open, setOpen] = useControllableState({
		prop: openProp,
		defaultProp: defaultOpen ?? false,
		onChange: onOpenChange
	});
	const selectedModel = models.find((m) => m.id === value);
	const efforts = getModelEfforts(selectedModel);
	const activeEffort = resolveEffort(efforts, effort);
	const contextValue = useMemo(() => ({
		models,
		value,
		setValue,
		selectedModel,
		efforts,
		effort: activeEffort,
		setEffort,
		setOpen
	}), [
		models,
		value,
		setValue,
		selectedModel,
		efforts,
		activeEffort,
		setEffort,
		setOpen
	]);
	return /* @__PURE__ */ _jsxDEV(ModelSelectorContext.Provider, {
		value: contextValue,
		children: /* @__PURE__ */ _jsxDEV(Popover, {
			open: open ?? false,
			onOpenChange: setOpen,
			children
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 237,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 236,
		columnNumber: 5
	}, this);
}
_s4(ModelSelectorRoot, "HYKMkLbWUS+mYITJ96zeAsX9TW0=", false, function() {
	return [
		useControllableState,
		useControllableState,
		useControllableState
	];
});
_c2 = ModelSelectorRoot;
export const modelSelectorTriggerVariants = cva(cn("focus-visible:ring-ring/50 flex w-fit items-center justify-between gap-2 overflow-hidden rounded-md text-sm whitespace-nowrap transition-colors outline-none focus-visible:ring-2 disabled:cursor-not-allowed disabled:opacity-50 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-3.5", buttonInteractionClasses), {
	variants: {
		variant: {
			outline: "border-input hover:bg-accent hover:text-accent-foreground border bg-transparent",
			ghost: "hover:bg-accent hover:text-accent-foreground",
			muted: "bg-secondary text-secondary-foreground hover:bg-secondary/80"
		},
		size: {
			default: "h-9 px-3 py-2",
			sm: "h-8 px-2.5 py-1.5 text-xs",
			lg: "h-10 px-4 py-2.5"
		}
	},
	defaultVariants: {
		variant: "outline",
		size: "default"
	}
});
function ModelSelectorTrigger({ className, variant, size, children, onKeyDown, ...props }) {
	_s5();
	const { setOpen } = useModelSelectorContext();
	return /* @__PURE__ */ _jsxDEV(PopoverTrigger, {
		"data-slot": "model-selector-trigger",
		"data-variant": variant ?? "outline",
		"data-size": size ?? "default",
		role: "combobox",
		"aria-haspopup": "listbox",
		className: cn(modelSelectorTriggerVariants({
			variant,
			size
		}), className),
		onKeyDown: (e) => {
			onKeyDown?.(e);
			if (e.defaultPrevented) return;
			// ARIA combobox: arrows open the listbox from a focused trigger.
			// Popover leaves this to the consumer.
			if (e.key === "ArrowDown" || e.key === "ArrowUp") {
				e.preventDefault();
				setOpen(true);
			}
		},
		...props,
		children: [children ?? /* @__PURE__ */ _jsxDEV(ModelSelectorValue, {}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 305,
			columnNumber: 20
		}, this), /* @__PURE__ */ _jsxDEV(ChevronDownIcon, { className: "size-4 opacity-50" }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 306,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 286,
		columnNumber: 5
	}, this);
}
_s5(ModelSelectorTrigger, "IxuHAq3YcSoWrw0RQBG+eUC6huE=", false, function() {
	return [useModelSelectorContext];
});
_c3 = ModelSelectorTrigger;
function ModelIcon({ children, className }) {
	return /* @__PURE__ */ _jsxDEV("span", {
		className: cn("flex size-3.5 shrink-0 items-center justify-center [&_svg]:size-3.5", className),
		children
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 326,
		columnNumber: 5
	}, this);
}
_c4 = ModelIcon;
function ModelSelectorValue({ placeholder = "Select model", showEffort = true, className }) {
	_s6();
	const { selectedModel, efforts, effort } = useModelSelectorContext();
	if (!selectedModel) {
		return /* @__PURE__ */ _jsxDEV("span", {
			"data-slot": "model-selector-value",
			className: cn("text-muted-foreground", className),
			children: placeholder
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 346,
			columnNumber: 7
		}, this);
	}
	const effortName = showEffort && effort !== undefined ? efforts?.find((e) => e.id === effort)?.name : undefined;
	return /* @__PURE__ */ _jsxDEV("span", {
		"data-slot": "model-selector-value",
		className: cn("flex min-w-0 items-center gap-2", className),
		children: [
			selectedModel.icon && /* @__PURE__ */ _jsxDEV(ModelIcon, { children: selectedModel.icon }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 365,
				columnNumber: 30
			}, this),
			/* @__PURE__ */ _jsxDEV("span", {
				className: "truncate font-medium",
				children: selectedModel.name
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 366,
				columnNumber: 7
			}, this),
			effortName && /* @__PURE__ */ _jsxDEV("span", {
				className: "text-muted-foreground min-w-7.5 truncate text-center",
				children: effortName
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 368,
				columnNumber: 9
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 361,
		columnNumber: 5
	}, this);
}
_s6(ModelSelectorValue, "LzFG5kmsp/nwdaD5ZdZbmN1Goo8=", false, function() {
	return [useModelSelectorContext];
});
_c5 = ModelSelectorValue;
/**
* Hidden input that anchors cmdk's keyboard navigation, keeping the list
* keyboard-operable without a visible search box. ModelSelectorContent renders
* one automatically when unfiltered.
*/
function ModelSelectorFocusAnchor() {
	return /* @__PURE__ */ _jsxDEV("div", {
		className: "sr-only",
		children: /* @__PURE__ */ _jsxDEV(CommandInput, {
			readOnly: true,
			"aria-label": "Model"
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 390,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 389,
		columnNumber: 5
	}, this);
}
_c6 = ModelSelectorFocusAnchor;
function ModelSelectorContent({ className, align = "start", sideOffset = 6, searchable, children, ...props }) {
	_s7();
	const { value } = useModelSelectorContext();
	const unfiltered = searchable === false || !searchable && children === undefined;
	return /* @__PURE__ */ _jsxDEV(PopoverContent, {
		"data-slot": "model-selector-content",
		align,
		sideOffset,
		className: cn("bg-popover/95 w-72 min-w-(--anchor-width) overflow-hidden rounded-xl p-0 shadow-lg backdrop-blur-sm", className),
		...props,
		children: /* @__PURE__ */ _jsxDEV(Command, {
			className: "bg-transparent",
			shouldFilter: !unfiltered,
			...value !== undefined ? { defaultValue: value } : {},
			children: [unfiltered && /* @__PURE__ */ _jsxDEV(ModelSelectorFocusAnchor, {}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 423,
				columnNumber: 24
			}, this), children ?? /* @__PURE__ */ _jsxDEV(_Fragment, { children: [
				searchable && /* @__PURE__ */ _jsxDEV(ModelSelectorSearch, {}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 426,
					columnNumber: 28
				}, this),
				/* @__PURE__ */ _jsxDEV(ModelSelectorList, {}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 427,
					columnNumber: 13
				}, this),
				/* @__PURE__ */ _jsxDEV(ModelSelectorEffort, {}, void 0, false, {
					fileName: _jsxFileName,
					lineNumber: 428,
					columnNumber: 13
				}, this)
			] }, void 0, true, {
				fileName: _jsxFileName,
				lineNumber: 425,
				columnNumber: 11
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 418,
			columnNumber: 7
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 408,
		columnNumber: 5
	}, this);
}
_s7(ModelSelectorContent, "LUf+IN73ABqkUYM0/CASn7a9GHQ=", false, function() {
	return [useModelSelectorContext];
});
_c7 = ModelSelectorContent;
function ModelSelectorSearch({ placeholder = "Search models...", ...props }) {
	return /* @__PURE__ */ _jsxDEV(CommandInput, {
		"data-slot": "model-selector-search",
		placeholder,
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 445,
		columnNumber: 5
	}, this);
}
_c8 = ModelSelectorSearch;
function ModelSelectorList({ className, children, ...props }) {
	_s8();
	const { models } = useModelSelectorContext();
	return /* @__PURE__ */ _jsxDEV(CommandList, {
		"data-slot": "model-selector-list",
		className: cn("[-ms-overflow-style:none] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden", className),
		...props,
		children: children ?? /* @__PURE__ */ _jsxDEV(_Fragment, { children: [/* @__PURE__ */ _jsxDEV(ModelSelectorEmpty, {}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 475,
			columnNumber: 11
		}, this), /* @__PURE__ */ _jsxDEV(CommandGroup, { children: models.map((model) => /* @__PURE__ */ _jsxDEV(ModelSelectorItem, { model }, model.id, false, {
			fileName: _jsxFileName,
			lineNumber: 478,
			columnNumber: 15
		}, this)) }, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 476,
			columnNumber: 11
		}, this)] }, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 474,
			columnNumber: 9
		}, this)
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 465,
		columnNumber: 5
	}, this);
}
_s8(ModelSelectorList, "EQtkFZkdzgek1pAa3LcO4g1qWyQ=", false, function() {
	return [useModelSelectorContext];
});
_c9 = ModelSelectorList;
function ModelSelectorEmpty({ children, ...props }) {
	return /* @__PURE__ */ _jsxDEV(CommandEmpty, {
		"data-slot": "model-selector-empty",
		...props,
		children: children ?? "No models found."
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 493,
		columnNumber: 5
	}, this);
}
_c10 = ModelSelectorEmpty;
function ModelSelectorGroup(props) {
	return /* @__PURE__ */ _jsxDEV(CommandGroup, {
		"data-slot": "model-selector-group",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 504,
		columnNumber: 10
	}, this);
}
_c11 = ModelSelectorGroup;
function ModelSelectorSeparator(props) {
	return /* @__PURE__ */ _jsxDEV(CommandSeparator, {
		"data-slot": "model-selector-separator",
		...props
	}, void 0, false, {
		fileName: _jsxFileName,
		lineNumber: 512,
		columnNumber: 10
	}, this);
}
_c12 = ModelSelectorSeparator;
function ModelSelectorItem({ model, className, children, onSelect, ...props }) {
	_s9();
	const { value, setValue, setOpen } = useModelSelectorContext();
	const isSelected = value === model.id;
	return /* @__PURE__ */ _jsxDEV(CommandItem, {
		"data-slot": "model-selector-item",
		"data-current": isSelected ? "true" : undefined,
		value: model.id,
		keywords: [model.name, ...model.keywords ?? []],
		...model.disabled ? { disabled: true } : undefined,
		onSelect: (selectedValue) => {
			setValue(model.id);
			setOpen(false);
			onSelect?.(selectedValue);
		},
		className: cn(buttonInteractionClasses, "relative items-start gap-2 rounded-lg py-2 ps-3 pe-9 hover:bg-muted hover:text-foreground data-current:bg-muted data-current:text-foreground [&_svg:not([class*='size-'])]:size-3.5", className),
		...props,
		children: [children ?? /* @__PURE__ */ _jsxDEV(_Fragment, { children: [model.icon && /* @__PURE__ */ _jsxDEV(ModelIcon, {
			className: "mt-[3px]",
			children: model.icon
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 554,
			columnNumber: 13
		}, this), /* @__PURE__ */ _jsxDEV("span", {
			className: "flex min-w-0 flex-col",
			children: [/* @__PURE__ */ _jsxDEV("span", {
				className: "truncate font-medium",
				children: model.name
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 557,
				columnNumber: 13
			}, this), model.description && /* @__PURE__ */ _jsxDEV("span", {
				className: "text-muted-foreground truncate text-xs",
				children: model.description
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 559,
				columnNumber: 15
			}, this)]
		}, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 556,
			columnNumber: 11
		}, this)] }, void 0, true, {
			fileName: _jsxFileName,
			lineNumber: 552,
			columnNumber: 9
		}, this), isSelected && /* @__PURE__ */ _jsxDEV("span", {
			className: "absolute end-3 top-2.5 flex size-4 items-center justify-center",
			children: /* @__PURE__ */ _jsxDEV(CheckIcon, { className: "size-4" }, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 568,
				columnNumber: 11
			}, this)
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 567,
			columnNumber: 9
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 533,
		columnNumber: 5
	}, this);
}
_s9(ModelSelectorItem, "QY0Bj4We6fBv1suFvYta6+t+iuU=", false, function() {
	return [useModelSelectorContext];
});
_c13 = ModelSelectorItem;
function ModelSelectorEffort({ label = "Thinking", className, onKeyDown, onKeyDownCapture, ...props }) {
	_s10();
	const { efforts, effort, setEffort } = useModelSelectorEfforts();
	if (!efforts?.length) return null;
	return /* @__PURE__ */ _jsxDEV("div", {
		"data-slot": "model-selector-effort",
		className: cn("flex items-center justify-between gap-3 border-t px-3 py-2", className),
		onKeyDownCapture: (e) => {
			onKeyDownCapture?.(e);
			if (e.defaultPrevented) return;
			if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
			// Base UI's RadioGroup composite claims vertical arrows for roving
			// focus (orientation "both", not configurable), so intercept them in
			// capture and hand the keypress to cmdk: the model list owns vertical
			// navigation, and cmdk's Enter is inert while a radio has focus.
			onKeyDown?.(e);
			if (e.defaultPrevented) return;
			const input = e.currentTarget.closest("[cmdk-root]")?.querySelector("[cmdk-input]");
			if (!input) return;
			e.preventDefault();
			e.stopPropagation();
			input.focus();
			input.dispatchEvent(new KeyboardEvent("keydown", e.nativeEvent));
		},
		onKeyDown: (e) => {
			if (e.key === "ArrowUp" || e.key === "ArrowDown") return;
			onKeyDown?.(e);
			if (e.defaultPrevented) return;
			// Base UI's radio composite ignores Home/End and cmdk's Command
			// root would claim them to jump the model list; move radio focus
			// here so only the radiogroup reacts.
			if (e.key === "Home" || e.key === "End") {
				e.preventDefault();
				e.stopPropagation();
				const radios = Array.from(e.currentTarget.querySelectorAll("[role=\"radio\"]:not([data-disabled])"));
				(e.key === "Home" ? radios[0] : radios[radios.length - 1])?.focus();
			}
		},
		...props,
		children: [/* @__PURE__ */ _jsxDEV("span", {
			className: "text-muted-foreground text-xs",
			children: label
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 636,
			columnNumber: 7
		}, this), /* @__PURE__ */ _jsxDEV(RadioGroup, {
			value: effort ?? "",
			onValueChange: setEffort,
			"aria-label": typeof label === "string" ? label : "Reasoning effort",
			className: "flex items-center gap-0.5",
			children: efforts.map((option) => /* @__PURE__ */ _jsxDEV(Radio.Root, {
				value: option.id,
				className: cn(buttonInteractionClasses, "focus-visible:ring-ring/50 cursor-pointer text-muted-foreground hover:bg-muted hover:text-foreground rounded-md px-2 py-1 text-xs outline-none focus-visible:ring-2", "data-checked:bg-accent data-checked:text-accent-foreground data-checked:font-medium"),
				children: option.name
			}, option.id, false, {
				fileName: _jsxFileName,
				lineNumber: 644,
				columnNumber: 11
			}, this))
		}, void 0, false, {
			fileName: _jsxFileName,
			lineNumber: 637,
			columnNumber: 7
		}, this)]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 591,
		columnNumber: 5
	}, this);
}
_s10(ModelSelectorEffort, "G/in0vj3Fnr+fID4qU/S20uGUV0=", false, function() {
	return [useModelSelectorEfforts];
});
_c14 = ModelSelectorEffort;
/** Registers the selection with assistant-ui's ModelContext system. The
* context's effort is already resolved against the selected model. */
function ModelSelectorModelContext() {
	_s11();
	const { value, effort } = useModelSelectorContext();
	const api = useAui();
	useEffect(() => {
		if (value === undefined) return;
		const config = { config: {
			modelName: value,
			...effort !== undefined ? { reasoningEffort: effort } : undefined
		} };
		return api.modelContext().register({ getModelContext: () => config });
	}, [
		api,
		value,
		effort
	]);
	return null;
}
_s11(ModelSelectorModelContext, "WUhSVVREnfPFUN5Lh+5hW82X9aA=", false, function() {
	return [useModelSelectorContext, useAui];
});
_c15 = ModelSelectorModelContext;
const ModelSelectorImpl = ({ searchable, variant, size, align, className, contentClassName, ...rootProps }) => {
	return /* @__PURE__ */ _jsxDEV(ModelSelectorRoot, {
		...rootProps,
		children: [
			/* @__PURE__ */ _jsxDEV(ModelSelectorModelContext, {}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 705,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(ModelSelectorTrigger, {
				variant,
				size,
				className
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 706,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV(ModelSelectorContent, {
				...align !== undefined ? { align } : {},
				className: contentClassName,
				searchable: searchable ?? false
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 711,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 704,
		columnNumber: 5
	}, this);
};
_c16 = ModelSelectorImpl;
const ModelSelector = memo(ModelSelectorImpl);
ModelSelector.displayName = "ModelSelector";
ModelSelector.Root = ModelSelectorRoot;
ModelSelector.Trigger = ModelSelectorTrigger;
ModelSelector.Value = ModelSelectorValue;
ModelSelector.Content = ModelSelectorContent;
ModelSelector.Search = ModelSelectorSearch;
ModelSelector.FocusAnchor = ModelSelectorFocusAnchor;
ModelSelector.List = ModelSelectorList;
ModelSelector.Empty = ModelSelectorEmpty;
ModelSelector.Group = ModelSelectorGroup;
ModelSelector.Separator = ModelSelectorSeparator;
ModelSelector.Item = ModelSelectorItem;
ModelSelector.Effort = ModelSelectorEffort;
export { ModelSelector, ModelSelectorRoot, ModelSelectorTrigger, ModelSelectorValue, ModelSelectorContent, ModelSelectorSearch, ModelSelectorFocusAnchor, ModelSelectorList, ModelSelectorEmpty, ModelSelectorGroup, ModelSelectorSeparator, ModelSelectorItem, ModelSelectorEffort };
var _c, _c2, _c3, _c4, _c5, _c6, _c7, _c8, _c9, _c10, _c11, _c12, _c13, _c14, _c15, _c16;
$RefreshReg$(_c, "ModelSelectorContext");
$RefreshReg$(_c2, "ModelSelectorRoot");
$RefreshReg$(_c3, "ModelSelectorTrigger");
$RefreshReg$(_c4, "ModelIcon");
$RefreshReg$(_c5, "ModelSelectorValue");
$RefreshReg$(_c6, "ModelSelectorFocusAnchor");
$RefreshReg$(_c7, "ModelSelectorContent");
$RefreshReg$(_c8, "ModelSelectorSearch");
$RefreshReg$(_c9, "ModelSelectorList");
$RefreshReg$(_c10, "ModelSelectorEmpty");
$RefreshReg$(_c11, "ModelSelectorGroup");
$RefreshReg$(_c12, "ModelSelectorSeparator");
$RefreshReg$(_c13, "ModelSelectorItem");
$RefreshReg$(_c14, "ModelSelectorEffort");
$RefreshReg$(_c15, "ModelSelectorModelContext");
$RefreshReg$(_c16, "ModelSelectorImpl");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/assistant-ui/model-selector.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/model-selector.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/model-selector.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/model-selector.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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LG9CQUNBLHdCQUNBLG1CQUNBIiwibmFtZXMiOltdLCJzb3VyY2VzIjpbIm1vZGVsLXNlbGVjdG9yLnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJcInVzZSBjbGllbnRcIjtcblxuaW1wb3J0IHtcbiAgbWVtbyxcbiAgdXNlQ2FsbGJhY2ssXG4gIHVzZUVmZmVjdCxcbiAgdXNlTWVtbyxcbiAgdXNlUmVmLFxuICB1c2VTdGF0ZSxcbiAgY3JlYXRlQ29udGV4dCxcbiAgdXNlQ29udGV4dCxcbiAgdHlwZSBDb21wb25lbnRQcm9wc1dpdGhvdXRSZWYsXG4gIHR5cGUgUmVhY3ROb2RlLFxufSBmcm9tIFwicmVhY3RcIjtcbmltcG9ydCB7IGN2YSwgdHlwZSBWYXJpYW50UHJvcHMgfSBmcm9tIFwiY2xhc3MtdmFyaWFuY2UtYXV0aG9yaXR5XCI7XG5pbXBvcnQgeyBDaGVja0ljb24sIENoZXZyb25Eb3duSWNvbiB9IGZyb20gXCJsdWNpZGUtcmVhY3RcIjtcbmltcG9ydCB7IHVzZUF1aSB9IGZyb20gXCJAYXNzaXN0YW50LXVpL3JlYWN0XCI7XG5pbXBvcnQgeyBjbiB9IGZyb20gXCJAL2xpYi91dGlsc1wiO1xuaW1wb3J0IHsgYnV0dG9uSW50ZXJhY3Rpb25DbGFzc2VzIH0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9idXR0b25cIjtcbmltcG9ydCB7XG4gIFBvcG92ZXIsXG4gIFBvcG92ZXJDb250ZW50LFxuICBQb3BvdmVyVHJpZ2dlcixcbn0gZnJvbSBcIkAvY29tcG9uZW50cy91aS9wb3BvdmVyXCI7XG5pbXBvcnQge1xuICBDb21tYW5kLFxuICBDb21tYW5kRW1wdHksXG4gIENvbW1hbmRHcm91cCxcbiAgQ29tbWFuZElucHV0LFxuICBDb21tYW5kSXRlbSxcbiAgQ29tbWFuZExpc3QsXG4gIENvbW1hbmRTZXBhcmF0b3IsXG59IGZyb20gXCJAL2NvbXBvbmVudHMvdWkvY29tbWFuZFwiO1xuaW1wb3J0IHsgUmFkaW9Hcm91cCB9IGZyb20gXCJAYmFzZS11aS9yZWFjdC9yYWRpby1ncm91cFwiO1xuaW1wb3J0IHsgUmFkaW8gfSBmcm9tIFwiQGJhc2UtdWkvcmVhY3QvcmFkaW9cIjtcblxuZXhwb3J0IHR5cGUgTW9kZWxTZWxlY3RvckVmZm9ydE9wdGlvbiA9IHtcbiAgaWQ6IHN0cmluZztcbiAgbmFtZTogc3RyaW5nO1xufTtcblxuZXhwb3J0IGNvbnN0IERFRkFVTFRfRUZGT1JUX09QVElPTlM6IHJlYWRvbmx5IE1vZGVsU2VsZWN0b3JFZmZvcnRPcHRpb25bXSA9IFtcbiAgeyBpZDogXCJsb3dcIiwgbmFtZTogXCJMb3dcIiB9LFxuICB7IGlkOiBcIm1lZGl1bVwiLCBuYW1lOiBcIk1lZFwiIH0sXG4gIHsgaWQ6IFwiaGlnaFwiLCBuYW1lOiBcIkhpZ2hcIiB9LFxuXTtcblxuZXhwb3J0IHR5cGUgTW9kZWxPcHRpb24gPSB7XG4gIGlkOiBzdHJpbmc7XG4gIG5hbWU6IHN0cmluZztcbiAgZGVzY3JpcHRpb24/OiBzdHJpbmc7XG4gIGljb24/OiBSZWFjdE5vZGU7XG4gIGRpc2FibGVkPzogYm9vbGVhbjtcbiAgLyoqIEV4dHJhIHRlcm1zIG1hdGNoZWQgYnkgTW9kZWxTZWxlY3Rvci5TZWFyY2gsIGluIGFkZGl0aW9uIHRvIGlkIGFuZCBuYW1lLiAqL1xuICBrZXl3b3Jkcz86IHJlYWRvbmx5IHN0cmluZ1tdO1xuICAvKipcbiAgICogUmVhc29uaW5nIGVmZm9ydCBsZXZlbHMgdGhlIG1vZGVsIHN1cHBvcnRzLiBQYXNzIGB0cnVlYCBmb3IgdGhlIGRlZmF1bHRcbiAgICogbG93L21lZGl1bS9oaWdoIGxldmVscywgb3IgYSBjdXN0b20gbGlzdC4gT21pdCBmb3IgbW9kZWxzIHdpdGhvdXRcbiAgICogY29uZmlndXJhYmxlIHJlYXNvbmluZy5cbiAgICovXG4gIGVmZm9ydHM/OiBib29sZWFuIHwgcmVhZG9ubHkgTW9kZWxTZWxlY3RvckVmZm9ydE9wdGlvbltdO1xufTtcblxuZnVuY3Rpb24gZ2V0TW9kZWxFZmZvcnRzKFxuICBtb2RlbDogTW9kZWxPcHRpb24gfCB1bmRlZmluZWQsXG4pOiByZWFkb25seSBNb2RlbFNlbGVjdG9yRWZmb3J0T3B0aW9uW10gfCB1bmRlZmluZWQge1xuICBpZiAoIW1vZGVsPy5lZmZvcnRzKSByZXR1cm4gdW5kZWZpbmVkO1xuICByZXR1cm4gbW9kZWwuZWZmb3J0cyA9PT0gdHJ1ZSA/IERFRkFVTFRfRUZGT1JUX09QVElPTlMgOiBtb2RlbC5lZmZvcnRzO1xufVxuXG5mdW5jdGlvbiByZXNvbHZlRWZmb3J0KFxuICBlZmZvcnRzOiByZWFkb25seSBNb2RlbFNlbGVjdG9yRWZmb3J0T3B0aW9uW10gfCB1bmRlZmluZWQsXG4gIGVmZm9ydDogc3RyaW5nIHwgdW5kZWZpbmVkLFxuKTogc3RyaW5nIHwgdW5kZWZpbmVkIHtcbiAgaWYgKGVmZm9ydCA9PT0gdW5kZWZpbmVkKSByZXR1cm4gdW5kZWZpbmVkO1xuICByZXR1cm4gZWZmb3J0cz8uc29tZSgoZSkgPT4gZS5pZCA9PT0gZWZmb3J0KSA/IGVmZm9ydCA6IHVuZGVmaW5lZDtcbn1cblxuLyoqXG4gKiBSZXR1cm5zIHRoZSBlZmZvcnQgaWQgaWYgdGhlIGdpdmVuIG1vZGVsIHN1cHBvcnRzIGl0LCBvdGhlcndpc2UgdW5kZWZpbmVkLlxuICogRWZmb3J0IHNlbGVjdGlvbiBpcyBrZXB0IHN0aWNreSBhY3Jvc3MgbW9kZWwgc3dpdGNoZXM7IHRoaXMgcmVzb2x2ZXMgd2hhdFxuICogYWN0dWFsbHkgYXBwbGllcyB0byB0aGUgY3VycmVudCBtb2RlbC5cbiAqL1xuZXhwb3J0IGZ1bmN0aW9uIHJlc29sdmVNb2RlbEVmZm9ydChcbiAgbW9kZWxzOiByZWFkb25seSBNb2RlbE9wdGlvbltdLFxuICBtb2RlbElkOiBzdHJpbmcgfCB1bmRlZmluZWQsXG4gIGVmZm9ydDogc3RyaW5nIHwgdW5kZWZpbmVkLFxuKTogc3RyaW5nIHwgdW5kZWZpbmVkIHtcbiAgcmV0dXJuIHJlc29sdmVFZmZvcnQoXG4gICAgZ2V0TW9kZWxFZmZvcnRzKG1vZGVscy5maW5kKChtKSA9PiBtLmlkID09PSBtb2RlbElkKSksXG4gICAgZWZmb3J0LFxuICApO1xufVxuXG5mdW5jdGlvbiB1c2VDb250cm9sbGFibGVTdGF0ZTxUPih7XG4gIHByb3AsXG4gIGRlZmF1bHRQcm9wLFxuICBvbkNoYW5nZSxcbn06IHtcbiAgcHJvcDogVCB8IHVuZGVmaW5lZDtcbiAgZGVmYXVsdFByb3A6IFQgfCB1bmRlZmluZWQ7XG4gIG9uQ2hhbmdlOiAoKG5leHQ6IFQpID0+IHZvaWQpIHwgdW5kZWZpbmVkO1xufSkge1xuICBjb25zdCBbaW50ZXJuYWwsIHNldEludGVybmFsXSA9IHVzZVN0YXRlKGRlZmF1bHRQcm9wKTtcbiAgY29uc3QgaXNDb250cm9sbGVkID0gcHJvcCAhPT0gdW5kZWZpbmVkO1xuICBjb25zdCB2YWx1ZSA9IGlzQ29udHJvbGxlZCA/IHByb3AgOiBpbnRlcm5hbDtcbiAgLy8gUmVhZCBvbkNoYW5nZSB0aHJvdWdoIGEgcmVmIHNvIGlubGluZSBjYWxsYmFja3MgZG9uJ3QgcmVjcmVhdGUgdGhlIHNldHRlclxuICAvLyAoYW5kIHdpdGggaXQgdGhlIG1lbW9pemVkIGNvbnRleHQgdmFsdWUpIGV2ZXJ5IHJlbmRlci5cbiAgY29uc3Qgb25DaGFuZ2VSZWYgPSB1c2VSZWYob25DaGFuZ2UpO1xuICB1c2VFZmZlY3QoKCkgPT4ge1xuICAgIG9uQ2hhbmdlUmVmLmN1cnJlbnQgPSBvbkNoYW5nZTtcbiAgfSk7XG4gIGNvbnN0IHNldFZhbHVlID0gdXNlQ2FsbGJhY2soXG4gICAgKG5leHQ6IFQpID0+IHtcbiAgICAgIGlmICghaXNDb250cm9sbGVkKSBzZXRJbnRlcm5hbChuZXh0KTtcbiAgICAgIG9uQ2hhbmdlUmVmLmN1cnJlbnQ/LihuZXh0KTtcbiAgICB9LFxuICAgIFtpc0NvbnRyb2xsZWRdLFxuICApO1xuICByZXR1cm4gW3ZhbHVlLCBzZXRWYWx1ZV0gYXMgY29uc3Q7XG59XG5cbnR5cGUgTW9kZWxTZWxlY3RvckNvbnRleHRWYWx1ZSA9IHtcbiAgbW9kZWxzOiByZWFkb25seSBNb2RlbE9wdGlvbltdO1xuICB2YWx1ZTogc3RyaW5nIHwgdW5kZWZpbmVkO1xuICBzZXRWYWx1ZTogKHZhbHVlOiBzdHJpbmcpID0+IHZvaWQ7XG4gIC8qKiBUaGUgbW9kZWwgbWF0Y2hpbmcgYHZhbHVlYCwgZGVyaXZlZCBvbmNlIGZvciBhbGwgc3ViLWNvbXBvbmVudHMuICovXG4gIHNlbGVjdGVkTW9kZWw6IE1vZGVsT3B0aW9uIHwgdW5kZWZpbmVkO1xuICAvKiogVGhlIHNlbGVjdGVkIG1vZGVsJ3MgZWZmb3J0IGxldmVscywgdW5kZWZpbmVkIHdoZW4gbm90IGNvbmZpZ3VyYWJsZS4gKi9cbiAgZWZmb3J0czogcmVhZG9ubHkgTW9kZWxTZWxlY3RvckVmZm9ydE9wdGlvbltdIHwgdW5kZWZpbmVkO1xuICAvKiogRWZmb3J0IHJlc29sdmVkIGFnYWluc3QgdGhlIHNlbGVjdGVkIG1vZGVsJ3Mgc3VwcG9ydGVkIGxldmVscy4gKi9cbiAgZWZmb3J0OiBzdHJpbmcgfCB1bmRlZmluZWQ7XG4gIHNldEVmZm9ydDogKGVmZm9ydDogc3RyaW5nKSA9PiB2b2lkO1xuICBzZXRPcGVuOiAob3BlbjogYm9vbGVhbikgPT4gdm9pZDtcbn07XG5cbmNvbnN0IE1vZGVsU2VsZWN0b3JDb250ZXh0ID0gY3JlYXRlQ29udGV4dDxNb2RlbFNlbGVjdG9yQ29udGV4dFZhbHVlIHwgbnVsbD4oXG4gIG51bGwsXG4pO1xuXG5mdW5jdGlvbiB1c2VNb2RlbFNlbGVjdG9yQ29udGV4dCgpIHtcbiAgY29uc3QgY3R4ID0gdXNlQ29udGV4dChNb2RlbFNlbGVjdG9yQ29udGV4dCk7XG4gIGlmICghY3R4KSB7XG4gICAgdGhyb3cgbmV3IEVycm9yKFxuICAgICAgXCJNb2RlbFNlbGVjdG9yIHN1Yi1jb21wb25lbnRzIG11c3QgYmUgdXNlZCB3aXRoaW4gTW9kZWxTZWxlY3Rvci5Sb290XCIsXG4gICAgKTtcbiAgfVxuICByZXR1cm4gY3R4O1xufVxuXG4vKipcbiAqIFRoZSBzZWxlY3RlZCBtb2RlbCdzIGVmZm9ydCBsZXZlbHMgYW5kIHRoZSBhY3RpdmUgc2VsZWN0aW9uLiBVc2UgaXQgdG8gYnVpbGRcbiAqIGEgY3VzdG9tIGVmZm9ydCBVSSBpbnNpZGUgTW9kZWxTZWxlY3Rvci5Db250ZW50IChlLmcuIGEgc2xpZGVyIG9yIGEgc2hhZGNuXG4gKiBEcm9wZG93bk1lbnUpIHdoZW4gdGhlIGJ1aWx0LWluIE1vZGVsU2VsZWN0b3IuRWZmb3J0IGxheW91dCBkb2Vzbid0IGZpdC5cbiAqIGBlZmZvcnRzYCBpcyB1bmRlZmluZWQgZm9yIG1vZGVscyB3aXRob3V0IGNvbmZpZ3VyYWJsZSByZWFzb25pbmcuXG4gKi9cbmV4cG9ydCBmdW5jdGlvbiB1c2VNb2RlbFNlbGVjdG9yRWZmb3J0cygpOiB7XG4gIGVmZm9ydHM6IHJlYWRvbmx5IE1vZGVsU2VsZWN0b3JFZmZvcnRPcHRpb25bXSB8IHVuZGVmaW5lZDtcbiAgZWZmb3J0OiBzdHJpbmcgfCB1bmRlZmluZWQ7XG4gIHNldEVmZm9ydDogKGVmZm9ydDogc3RyaW5nKSA9PiB2b2lkO1xufSB7XG4gIGNvbnN0IHsgZWZmb3J0cywgZWZmb3J0LCBzZXRFZmZvcnQgfSA9IHVzZU1vZGVsU2VsZWN0b3JDb250ZXh0KCk7XG4gIHJldHVybiB7IGVmZm9ydHMsIGVmZm9ydCwgc2V0RWZmb3J0IH07XG59XG5cbmV4cG9ydCB0eXBlIE1vZGVsU2VsZWN0b3JSb290UHJvcHMgPSB7XG4gIG1vZGVsczogcmVhZG9ubHkgTW9kZWxPcHRpb25bXTtcbiAgdmFsdWU/OiBzdHJpbmc7XG4gIGRlZmF1bHRWYWx1ZT86IHN0cmluZztcbiAgb25WYWx1ZUNoYW5nZT86ICh2YWx1ZTogc3RyaW5nKSA9PiB2b2lkO1xuICBlZmZvcnQ/OiBzdHJpbmc7XG4gIGRlZmF1bHRFZmZvcnQ/OiBzdHJpbmc7XG4gIG9uRWZmb3J0Q2hhbmdlPzogKGVmZm9ydDogc3RyaW5nKSA9PiB2b2lkO1xuICBvcGVuPzogYm9vbGVhbjtcbiAgZGVmYXVsdE9wZW4/OiBib29sZWFuO1xuICBvbk9wZW5DaGFuZ2U/OiAob3BlbjogYm9vbGVhbikgPT4gdm9pZDtcbiAgY2hpbGRyZW46IFJlYWN0Tm9kZTtcbn07XG5cbmZ1bmN0aW9uIE1vZGVsU2VsZWN0b3JSb290KHtcbiAgbW9kZWxzLFxuICB2YWx1ZTogdmFsdWVQcm9wLFxuICBkZWZhdWx0VmFsdWUsXG4gIG9uVmFsdWVDaGFuZ2UsXG4gIGVmZm9ydDogZWZmb3J0UHJvcCxcbiAgZGVmYXVsdEVmZm9ydCxcbiAgb25FZmZvcnRDaGFuZ2UsXG4gIG9wZW46IG9wZW5Qcm9wLFxuICBkZWZhdWx0T3BlbixcbiAgb25PcGVuQ2hhbmdlLFxuICBjaGlsZHJlbixcbn06IE1vZGVsU2VsZWN0b3JSb290UHJvcHMpIHtcbiAgY29uc3QgW3ZhbHVlLCBzZXRWYWx1ZV0gPSB1c2VDb250cm9sbGFibGVTdGF0ZSh7XG4gICAgcHJvcDogdmFsdWVQcm9wLFxuICAgIGRlZmF1bHRQcm9wOiBkZWZhdWx0VmFsdWUgPz8gbW9kZWxzWzBdPy5pZCxcbiAgICBvbkNoYW5nZTogb25WYWx1ZUNoYW5nZSxcbiAgfSk7XG4gIGNvbnN0IFtlZmZvcnQsIHNldEVmZm9ydF0gPSB1c2VDb250cm9sbGFibGVTdGF0ZSh7XG4gICAgcHJvcDogZWZmb3J0UHJvcCxcbiAgICBkZWZhdWx0UHJvcDogZGVmYXVsdEVmZm9ydCxcbiAgICBvbkNoYW5nZTogb25FZmZvcnRDaGFuZ2UsXG4gIH0pO1xuICBjb25zdCBbb3Blbiwgc2V0T3Blbl0gPSB1c2VDb250cm9sbGFibGVTdGF0ZSh7XG4gICAgcHJvcDogb3BlblByb3AsXG4gICAgZGVmYXVsdFByb3A6IGRlZmF1bHRPcGVuID8/IGZhbHNlLFxuICAgIG9uQ2hhbmdlOiBvbk9wZW5DaGFuZ2UsXG4gIH0pO1xuXG4gIGNvbnN0IHNlbGVjdGVkTW9kZWwgPSBtb2RlbHMuZmluZCgobSkgPT4gbS5pZCA9PT0gdmFsdWUpO1xuICBjb25zdCBlZmZvcnRzID0gZ2V0TW9kZWxFZmZvcnRzKHNlbGVjdGVkTW9kZWwpO1xuICBjb25zdCBhY3RpdmVFZmZvcnQgPSByZXNvbHZlRWZmb3J0KGVmZm9ydHMsIGVmZm9ydCk7XG4gIGNvbnN0IGNvbnRleHRWYWx1ZSA9IHVzZU1lbW8oXG4gICAgKCkgPT4gKHtcbiAgICAgIG1vZGVscyxcbiAgICAgIHZhbHVlLFxuICAgICAgc2V0VmFsdWUsXG4gICAgICBzZWxlY3RlZE1vZGVsLFxuICAgICAgZWZmb3J0cyxcbiAgICAgIGVmZm9ydDogYWN0aXZlRWZmb3J0LFxuICAgICAgc2V0RWZmb3J0LFxuICAgICAgc2V0T3BlbixcbiAgICB9KSxcbiAgICBbXG4gICAgICBtb2RlbHMsXG4gICAgICB2YWx1ZSxcbiAgICAgIHNldFZhbHVlLFxuICAgICAgc2VsZWN0ZWRNb2RlbCxcbiAgICAgIGVmZm9ydHMsXG4gICAgICBhY3RpdmVFZmZvcnQsXG4gICAgICBzZXRFZmZvcnQsXG4gICAgICBzZXRPcGVuLFxuICAgIF0sXG4gICk7XG5cbiAgcmV0dXJuIChcbiAgICA8TW9kZWxTZWxlY3RvckNvbnRleHQuUHJvdmlkZXIgdmFsdWU9e2NvbnRleHRWYWx1ZX0+XG4gICAgICA8UG9wb3ZlciBvcGVuPXtvcGVuID8/IGZhbHNlfSBvbk9wZW5DaGFuZ2U9e3NldE9wZW59PlxuICAgICAgICB7Y2hpbGRyZW59XG4gICAgICA8L1BvcG92ZXI+XG4gICAgPC9Nb2RlbFNlbGVjdG9yQ29udGV4dC5Qcm92aWRlcj5cbiAgKTtcbn1cblxuZXhwb3J0IGNvbnN0IG1vZGVsU2VsZWN0b3JUcmlnZ2VyVmFyaWFudHMgPSBjdmEoXG4gIGNuKFxuICAgIFwiZm9jdXMtdmlzaWJsZTpyaW5nLXJpbmcvNTAgZmxleCB3LWZpdCBpdGVtcy1jZW50ZXIganVzdGlmeS1iZXR3ZWVuIGdhcC0yIG92ZXJmbG93LWhpZGRlbiByb3VuZGVkLW1kIHRleHQtc20gd2hpdGVzcGFjZS1ub3dyYXAgdHJhbnNpdGlvbi1jb2xvcnMgb3V0bGluZS1ub25lIGZvY3VzLXZpc2libGU6cmluZy0yIGRpc2FibGVkOmN1cnNvci1ub3QtYWxsb3dlZCBkaXNhYmxlZDpvcGFjaXR5LTUwIFsmX3N2Z106cG9pbnRlci1ldmVudHMtbm9uZSBbJl9zdmddOnNocmluay0wIFsmX3N2Zzpub3QoW2NsYXNzKj0nc2l6ZS0nXSldOnNpemUtMy41XCIsXG4gICAgYnV0dG9uSW50ZXJhY3Rpb25DbGFzc2VzLFxuICApLFxuICB7XG4gICAgdmFyaWFudHM6IHtcbiAgICAgIHZhcmlhbnQ6IHtcbiAgICAgICAgb3V0bGluZTpcbiAgICAgICAgICBcImJvcmRlci1pbnB1dCBob3ZlcjpiZy1hY2NlbnQgaG92ZXI6dGV4dC1hY2NlbnQtZm9yZWdyb3VuZCBib3JkZXIgYmctdHJhbnNwYXJlbnRcIixcbiAgICAgICAgZ2hvc3Q6IFwiaG92ZXI6YmctYWNjZW50IGhvdmVyOnRleHQtYWNjZW50LWZvcmVncm91bmRcIixcbiAgICAgICAgbXV0ZWQ6IFwiYmctc2Vjb25kYXJ5IHRleHQtc2Vjb25kYXJ5LWZvcmVncm91bmQgaG92ZXI6Ymctc2Vjb25kYXJ5LzgwXCIsXG4gICAgICB9LFxuICAgICAgc2l6ZToge1xuICAgICAgICBkZWZhdWx0OiBcImgtOSBweC0zIHB5LTJcIixcbiAgICAgICAgc206IFwiaC04IHB4LTIuNSBweS0xLjUgdGV4dC14c1wiLFxuICAgICAgICBsZzogXCJoLTEwIHB4LTQgcHktMi41XCIsXG4gICAgICB9LFxuICAgIH0sXG4gICAgZGVmYXVsdFZhcmlhbnRzOiB7XG4gICAgICB2YXJpYW50OiBcIm91dGxpbmVcIixcbiAgICAgIHNpemU6IFwiZGVmYXVsdFwiLFxuICAgIH0sXG4gIH0sXG4pO1xuXG5leHBvcnQgdHlwZSBNb2RlbFNlbGVjdG9yVHJpZ2dlclByb3BzID0gQ29tcG9uZW50UHJvcHNXaXRob3V0UmVmPFxuICB0eXBlb2YgUG9wb3ZlclRyaWdnZXJcbj4gJlxuICBWYXJpYW50UHJvcHM8dHlwZW9mIG1vZGVsU2VsZWN0b3JUcmlnZ2VyVmFyaWFudHM+O1xuXG5mdW5jdGlvbiBNb2RlbFNlbGVjdG9yVHJpZ2dlcih7XG4gIGNsYXNzTmFtZSxcbiAgdmFyaWFudCxcbiAgc2l6ZSxcbiAgY2hpbGRyZW4sXG4gIG9uS2V5RG93bixcbiAgLi4ucHJvcHNcbn06IE1vZGVsU2VsZWN0b3JUcmlnZ2VyUHJvcHMpIHtcbiAgY29uc3QgeyBzZXRPcGVuIH0gPSB1c2VNb2RlbFNlbGVjdG9yQ29udGV4dCgpO1xuXG4gIHJldHVybiAoXG4gICAgPFBvcG92ZXJUcmlnZ2VyXG4gICAgICBkYXRhLXNsb3Q9XCJtb2RlbC1zZWxlY3Rvci10cmlnZ2VyXCJcbiAgICAgIGRhdGEtdmFyaWFudD17dmFyaWFudCA/PyBcIm91dGxpbmVcIn1cbiAgICAgIGRhdGEtc2l6ZT17c2l6ZSA/PyBcImRlZmF1bHRcIn1cbiAgICAgIHJvbGU9XCJjb21ib2JveFwiXG4gICAgICBhcmlhLWhhc3BvcHVwPVwibGlzdGJveFwiXG4gICAgICBjbGFzc05hbWU9e2NuKG1vZGVsU2VsZWN0b3JUcmlnZ2VyVmFyaWFudHMoeyB2YXJpYW50LCBzaXplIH0pLCBjbGFzc05hbWUpfVxuICAgICAgb25LZXlEb3duPXsoZSkgPT4ge1xuICAgICAgICBvbktleURvd24/LihlKTtcbiAgICAgICAgaWYgKGUuZGVmYXVsdFByZXZlbnRlZCkgcmV0dXJuO1xuICAgICAgICAvLyBBUklBIGNvbWJvYm94OiBhcnJvd3Mgb3BlbiB0aGUgbGlzdGJveCBmcm9tIGEgZm9jdXNlZCB0cmlnZ2VyLlxuICAgICAgICAvLyBQb3BvdmVyIGxlYXZlcyB0aGlzIHRvIHRoZSBjb25zdW1lci5cbiAgICAgICAgaWYgKGUua2V5ID09PSBcIkFycm93RG93blwiIHx8IGUua2V5ID09PSBcIkFycm93VXBcIikge1xuICAgICAgICAgIGUucHJldmVudERlZmF1bHQoKTtcbiAgICAgICAgICBzZXRPcGVuKHRydWUpO1xuICAgICAgICB9XG4gICAgICB9fVxuICAgICAgey4uLnByb3BzfVxuICAgID5cbiAgICAgIHtjaGlsZHJlbiA/PyA8TW9kZWxTZWxlY3RvclZhbHVlIC8+fVxuICAgICAgPENoZXZyb25Eb3duSWNvbiBjbGFzc05hbWU9XCJzaXplLTQgb3BhY2l0eS01MFwiIC8+XG4gICAgPC9Qb3BvdmVyVHJpZ2dlcj5cbiAgKTtcbn1cblxuZXhwb3J0IHR5cGUgTW9kZWxTZWxlY3RvclZhbHVlUHJvcHMgPSB7XG4gIHBsYWNlaG9sZGVyPzogUmVhY3ROb2RlO1xuICAvKiogU2hvdyB0aGUgYWN0aXZlIGVmZm9ydCBsZXZlbCBuZXh0IHRvIHRoZSBtb2RlbCBuYW1lLiAqL1xuICBzaG93RWZmb3J0PzogYm9vbGVhbjtcbiAgY2xhc3NOYW1lPzogc3RyaW5nO1xufTtcblxuZnVuY3Rpb24gTW9kZWxJY29uKHtcbiAgY2hpbGRyZW4sXG4gIGNsYXNzTmFtZSxcbn06IHtcbiAgY2hpbGRyZW46IFJlYWN0Tm9kZTtcbiAgY2xhc3NOYW1lPzogc3RyaW5nO1xufSkge1xuICByZXR1cm4gKFxuICAgIDxzcGFuXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcImZsZXggc2l6ZS0zLjUgc2hyaW5rLTAgaXRlbXMtY2VudGVyIGp1c3RpZnktY2VudGVyIFsmX3N2Z106c2l6ZS0zLjVcIixcbiAgICAgICAgY2xhc3NOYW1lLFxuICAgICAgKX1cbiAgICA+XG4gICAgICB7Y2hpbGRyZW59XG4gICAgPC9zcGFuPlxuICApO1xufVxuXG5mdW5jdGlvbiBNb2RlbFNlbGVjdG9yVmFsdWUoe1xuICBwbGFjZWhvbGRlciA9IFwiU2VsZWN0IG1vZGVsXCIsXG4gIHNob3dFZmZvcnQgPSB0cnVlLFxuICBjbGFzc05hbWUsXG59OiBNb2RlbFNlbGVjdG9yVmFsdWVQcm9wcykge1xuICBjb25zdCB7IHNlbGVjdGVkTW9kZWwsIGVmZm9ydHMsIGVmZm9ydCB9ID0gdXNlTW9kZWxTZWxlY3RvckNvbnRleHQoKTtcblxuICBpZiAoIXNlbGVjdGVkTW9kZWwpIHtcbiAgICByZXR1cm4gKFxuICAgICAgPHNwYW5cbiAgICAgICAgZGF0YS1zbG90PVwibW9kZWwtc2VsZWN0b3ItdmFsdWVcIlxuICAgICAgICBjbGFzc05hbWU9e2NuKFwidGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCIsIGNsYXNzTmFtZSl9XG4gICAgICA+XG4gICAgICAgIHtwbGFjZWhvbGRlcn1cbiAgICAgIDwvc3Bhbj5cbiAgICApO1xuICB9XG5cbiAgY29uc3QgZWZmb3J0TmFtZSA9XG4gICAgc2hvd0VmZm9ydCAmJiBlZmZvcnQgIT09IHVuZGVmaW5lZFxuICAgICAgPyBlZmZvcnRzPy5maW5kKChlKSA9PiBlLmlkID09PSBlZmZvcnQpPy5uYW1lXG4gICAgICA6IHVuZGVmaW5lZDtcblxuICByZXR1cm4gKFxuICAgIDxzcGFuXG4gICAgICBkYXRhLXNsb3Q9XCJtb2RlbC1zZWxlY3Rvci12YWx1ZVwiXG4gICAgICBjbGFzc05hbWU9e2NuKFwiZmxleCBtaW4tdy0wIGl0ZW1zLWNlbnRlciBnYXAtMlwiLCBjbGFzc05hbWUpfVxuICAgID5cbiAgICAgIHtzZWxlY3RlZE1vZGVsLmljb24gJiYgPE1vZGVsSWNvbj57c2VsZWN0ZWRNb2RlbC5pY29ufTwvTW9kZWxJY29uPn1cbiAgICAgIDxzcGFuIGNsYXNzTmFtZT1cInRydW5jYXRlIGZvbnQtbWVkaXVtXCI+e3NlbGVjdGVkTW9kZWwubmFtZX08L3NwYW4+XG4gICAgICB7ZWZmb3J0TmFtZSAmJiAoXG4gICAgICAgIDxzcGFuIGNsYXNzTmFtZT1cInRleHQtbXV0ZWQtZm9yZWdyb3VuZCBtaW4tdy03LjUgdHJ1bmNhdGUgdGV4dC1jZW50ZXJcIj5cbiAgICAgICAgICB7ZWZmb3J0TmFtZX1cbiAgICAgICAgPC9zcGFuPlxuICAgICAgKX1cbiAgICA8L3NwYW4+XG4gICk7XG59XG5cbmV4cG9ydCB0eXBlIE1vZGVsU2VsZWN0b3JDb250ZW50UHJvcHMgPSBDb21wb25lbnRQcm9wc1dpdGhvdXRSZWY8XG4gIHR5cGVvZiBQb3BvdmVyQ29udGVudFxuPiAmIHtcbiAgc2VhcmNoYWJsZT86IGJvb2xlYW47XG59O1xuXG4vKipcbiAqIEhpZGRlbiBpbnB1dCB0aGF0IGFuY2hvcnMgY21kaydzIGtleWJvYXJkIG5hdmlnYXRpb24sIGtlZXBpbmcgdGhlIGxpc3RcbiAqIGtleWJvYXJkLW9wZXJhYmxlIHdpdGhvdXQgYSB2aXNpYmxlIHNlYXJjaCBib3guIE1vZGVsU2VsZWN0b3JDb250ZW50IHJlbmRlcnNcbiAqIG9uZSBhdXRvbWF0aWNhbGx5IHdoZW4gdW5maWx0ZXJlZC5cbiAqL1xuZnVuY3Rpb24gTW9kZWxTZWxlY3RvckZvY3VzQW5jaG9yKCkge1xuICByZXR1cm4gKFxuICAgIDxkaXYgY2xhc3NOYW1lPVwic3Itb25seVwiPlxuICAgICAgPENvbW1hbmRJbnB1dCByZWFkT25seSBhcmlhLWxhYmVsPVwiTW9kZWxcIiAvPlxuICAgIDwvZGl2PlxuICApO1xufVxuXG5mdW5jdGlvbiBNb2RlbFNlbGVjdG9yQ29udGVudCh7XG4gIGNsYXNzTmFtZSxcbiAgYWxpZ24gPSBcInN0YXJ0XCIsXG4gIHNpZGVPZmZzZXQgPSA2LFxuICBzZWFyY2hhYmxlLFxuICBjaGlsZHJlbixcbiAgLi4ucHJvcHNcbn06IE1vZGVsU2VsZWN0b3JDb250ZW50UHJvcHMpIHtcbiAgY29uc3QgeyB2YWx1ZSB9ID0gdXNlTW9kZWxTZWxlY3RvckNvbnRleHQoKTtcbiAgY29uc3QgdW5maWx0ZXJlZCA9XG4gICAgc2VhcmNoYWJsZSA9PT0gZmFsc2UgfHwgKCFzZWFyY2hhYmxlICYmIGNoaWxkcmVuID09PSB1bmRlZmluZWQpO1xuXG4gIHJldHVybiAoXG4gICAgPFBvcG92ZXJDb250ZW50XG4gICAgICBkYXRhLXNsb3Q9XCJtb2RlbC1zZWxlY3Rvci1jb250ZW50XCJcbiAgICAgIGFsaWduPXthbGlnbn1cbiAgICAgIHNpZGVPZmZzZXQ9e3NpZGVPZmZzZXR9XG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcImJnLXBvcG92ZXIvOTUgdy03MiBtaW4tdy0oLS1hbmNob3Itd2lkdGgpIG92ZXJmbG93LWhpZGRlbiByb3VuZGVkLXhsIHAtMCBzaGFkb3ctbGcgYmFja2Ryb3AtYmx1ci1zbVwiLFxuICAgICAgICBjbGFzc05hbWUsXG4gICAgICApfVxuICAgICAgey4uLnByb3BzfVxuICAgID5cbiAgICAgIDxDb21tYW5kXG4gICAgICAgIGNsYXNzTmFtZT1cImJnLXRyYW5zcGFyZW50XCJcbiAgICAgICAgc2hvdWxkRmlsdGVyPXshdW5maWx0ZXJlZH1cbiAgICAgICAgey4uLih2YWx1ZSAhPT0gdW5kZWZpbmVkID8geyBkZWZhdWx0VmFsdWU6IHZhbHVlIH0gOiB7fSl9XG4gICAgICA+XG4gICAgICAgIHt1bmZpbHRlcmVkICYmIDxNb2RlbFNlbGVjdG9yRm9jdXNBbmNob3IgLz59XG4gICAgICAgIHtjaGlsZHJlbiA/PyAoXG4gICAgICAgICAgPD5cbiAgICAgICAgICAgIHtzZWFyY2hhYmxlICYmIDxNb2RlbFNlbGVjdG9yU2VhcmNoIC8+fVxuICAgICAgICAgICAgPE1vZGVsU2VsZWN0b3JMaXN0IC8+XG4gICAgICAgICAgICA8TW9kZWxTZWxlY3RvckVmZm9ydCAvPlxuICAgICAgICAgIDwvPlxuICAgICAgICApfVxuICAgICAgPC9Db21tYW5kPlxuICAgIDwvUG9wb3ZlckNvbnRlbnQ+XG4gICk7XG59XG5cbmV4cG9ydCB0eXBlIE1vZGVsU2VsZWN0b3JTZWFyY2hQcm9wcyA9IENvbXBvbmVudFByb3BzV2l0aG91dFJlZjxcbiAgdHlwZW9mIENvbW1hbmRJbnB1dFxuPjtcblxuZnVuY3Rpb24gTW9kZWxTZWxlY3RvclNlYXJjaCh7XG4gIHBsYWNlaG9sZGVyID0gXCJTZWFyY2ggbW9kZWxzLi4uXCIsXG4gIC4uLnByb3BzXG59OiBNb2RlbFNlbGVjdG9yU2VhcmNoUHJvcHMpIHtcbiAgcmV0dXJuIChcbiAgICA8Q29tbWFuZElucHV0XG4gICAgICBkYXRhLXNsb3Q9XCJtb2RlbC1zZWxlY3Rvci1zZWFyY2hcIlxuICAgICAgcGxhY2Vob2xkZXI9e3BsYWNlaG9sZGVyfVxuICAgICAgey4uLnByb3BzfVxuICAgIC8+XG4gICk7XG59XG5cbmV4cG9ydCB0eXBlIE1vZGVsU2VsZWN0b3JMaXN0UHJvcHMgPSBDb21wb25lbnRQcm9wc1dpdGhvdXRSZWY8XG4gIHR5cGVvZiBDb21tYW5kTGlzdFxuPjtcblxuZnVuY3Rpb24gTW9kZWxTZWxlY3Rvckxpc3Qoe1xuICBjbGFzc05hbWUsXG4gIGNoaWxkcmVuLFxuICAuLi5wcm9wc1xufTogTW9kZWxTZWxlY3Rvckxpc3RQcm9wcykge1xuICBjb25zdCB7IG1vZGVscyB9ID0gdXNlTW9kZWxTZWxlY3RvckNvbnRleHQoKTtcblxuICByZXR1cm4gKFxuICAgIDxDb21tYW5kTGlzdFxuICAgICAgZGF0YS1zbG90PVwibW9kZWwtc2VsZWN0b3ItbGlzdFwiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcIlstbXMtb3ZlcmZsb3ctc3R5bGU6bm9uZV0gW3Njcm9sbGJhci13aWR0aDpub25lXSBbJjo6LXdlYmtpdC1zY3JvbGxiYXJdOmhpZGRlblwiLFxuICAgICAgICBjbGFzc05hbWUsXG4gICAgICApfVxuICAgICAgey4uLnByb3BzfVxuICAgID5cbiAgICAgIHtjaGlsZHJlbiA/PyAoXG4gICAgICAgIDw+XG4gICAgICAgICAgPE1vZGVsU2VsZWN0b3JFbXB0eSAvPlxuICAgICAgICAgIDxDb21tYW5kR3JvdXA+XG4gICAgICAgICAgICB7bW9kZWxzLm1hcCgobW9kZWwpID0+IChcbiAgICAgICAgICAgICAgPE1vZGVsU2VsZWN0b3JJdGVtIGtleT17bW9kZWwuaWR9IG1vZGVsPXttb2RlbH0gLz5cbiAgICAgICAgICAgICkpfVxuICAgICAgICAgIDwvQ29tbWFuZEdyb3VwPlxuICAgICAgICA8Lz5cbiAgICAgICl9XG4gICAgPC9Db21tYW5kTGlzdD5cbiAgKTtcbn1cblxuZXhwb3J0IHR5cGUgTW9kZWxTZWxlY3RvckVtcHR5UHJvcHMgPSBDb21wb25lbnRQcm9wc1dpdGhvdXRSZWY8XG4gIHR5cGVvZiBDb21tYW5kRW1wdHlcbj47XG5cbmZ1bmN0aW9uIE1vZGVsU2VsZWN0b3JFbXB0eSh7IGNoaWxkcmVuLCAuLi5wcm9wcyB9OiBNb2RlbFNlbGVjdG9yRW1wdHlQcm9wcykge1xuICByZXR1cm4gKFxuICAgIDxDb21tYW5kRW1wdHkgZGF0YS1zbG90PVwibW9kZWwtc2VsZWN0b3ItZW1wdHlcIiB7Li4ucHJvcHN9PlxuICAgICAge2NoaWxkcmVuID8/IFwiTm8gbW9kZWxzIGZvdW5kLlwifVxuICAgIDwvQ29tbWFuZEVtcHR5PlxuICApO1xufVxuXG5leHBvcnQgdHlwZSBNb2RlbFNlbGVjdG9yR3JvdXBQcm9wcyA9IENvbXBvbmVudFByb3BzV2l0aG91dFJlZjxcbiAgdHlwZW9mIENvbW1hbmRHcm91cFxuPjtcblxuZnVuY3Rpb24gTW9kZWxTZWxlY3Rvckdyb3VwKHByb3BzOiBNb2RlbFNlbGVjdG9yR3JvdXBQcm9wcykge1xuICByZXR1cm4gPENvbW1hbmRHcm91cCBkYXRhLXNsb3Q9XCJtb2RlbC1zZWxlY3Rvci1ncm91cFwiIHsuLi5wcm9wc30gLz47XG59XG5cbmV4cG9ydCB0eXBlIE1vZGVsU2VsZWN0b3JTZXBhcmF0b3JQcm9wcyA9IENvbXBvbmVudFByb3BzV2l0aG91dFJlZjxcbiAgdHlwZW9mIENvbW1hbmRTZXBhcmF0b3Jcbj47XG5cbmZ1bmN0aW9uIE1vZGVsU2VsZWN0b3JTZXBhcmF0b3IocHJvcHM6IE1vZGVsU2VsZWN0b3JTZXBhcmF0b3JQcm9wcykge1xuICByZXR1cm4gPENvbW1hbmRTZXBhcmF0b3IgZGF0YS1zbG90PVwibW9kZWwtc2VsZWN0b3Itc2VwYXJhdG9yXCIgey4uLnByb3BzfSAvPjtcbn1cblxuZXhwb3J0IHR5cGUgTW9kZWxTZWxlY3Rvckl0ZW1Qcm9wcyA9IE9taXQ8XG4gIENvbXBvbmVudFByb3BzV2l0aG91dFJlZjx0eXBlb2YgQ29tbWFuZEl0ZW0+LFxuICBcInZhbHVlXCJcbj4gJiB7XG4gIG1vZGVsOiBNb2RlbE9wdGlvbjtcbn07XG5cbmZ1bmN0aW9uIE1vZGVsU2VsZWN0b3JJdGVtKHtcbiAgbW9kZWwsXG4gIGNsYXNzTmFtZSxcbiAgY2hpbGRyZW4sXG4gIG9uU2VsZWN0LFxuICAuLi5wcm9wc1xufTogTW9kZWxTZWxlY3Rvckl0ZW1Qcm9wcykge1xuICBjb25zdCB7IHZhbHVlLCBzZXRWYWx1ZSwgc2V0T3BlbiB9ID0gdXNlTW9kZWxTZWxlY3RvckNvbnRleHQoKTtcbiAgY29uc3QgaXNTZWxlY3RlZCA9IHZhbHVlID09PSBtb2RlbC5pZDtcblxuICByZXR1cm4gKFxuICAgIDxDb21tYW5kSXRlbVxuICAgICAgZGF0YS1zbG90PVwibW9kZWwtc2VsZWN0b3ItaXRlbVwiXG4gICAgICBkYXRhLWN1cnJlbnQ9e2lzU2VsZWN0ZWQgPyBcInRydWVcIiA6IHVuZGVmaW5lZH1cbiAgICAgIHZhbHVlPXttb2RlbC5pZH1cbiAgICAgIGtleXdvcmRzPXtbbW9kZWwubmFtZSwgLi4uKG1vZGVsLmtleXdvcmRzID8/IFtdKV19XG4gICAgICB7Li4uKG1vZGVsLmRpc2FibGVkID8geyBkaXNhYmxlZDogdHJ1ZSB9IDogdW5kZWZpbmVkKX1cbiAgICAgIG9uU2VsZWN0PXsoc2VsZWN0ZWRWYWx1ZSkgPT4ge1xuICAgICAgICBzZXRWYWx1ZShtb2RlbC5pZCk7XG4gICAgICAgIHNldE9wZW4oZmFsc2UpO1xuICAgICAgICBvblNlbGVjdD8uKHNlbGVjdGVkVmFsdWUpO1xuICAgICAgfX1cbiAgICAgIGNsYXNzTmFtZT17Y24oXG4gICAgICAgIGJ1dHRvbkludGVyYWN0aW9uQ2xhc3NlcyxcbiAgICAgICAgXCJyZWxhdGl2ZSBpdGVtcy1zdGFydCBnYXAtMiByb3VuZGVkLWxnIHB5LTIgcHMtMyBwZS05IGhvdmVyOmJnLW11dGVkIGhvdmVyOnRleHQtZm9yZWdyb3VuZCBkYXRhLWN1cnJlbnQ6YmctbXV0ZWQgZGF0YS1jdXJyZW50OnRleHQtZm9yZWdyb3VuZCBbJl9zdmc6bm90KFtjbGFzcyo9J3NpemUtJ10pXTpzaXplLTMuNVwiLFxuICAgICAgICBjbGFzc05hbWUsXG4gICAgICApfVxuICAgICAgey4uLnByb3BzfVxuICAgID5cbiAgICAgIHtjaGlsZHJlbiA/PyAoXG4gICAgICAgIDw+XG4gICAgICAgICAge21vZGVsLmljb24gJiYgKFxuICAgICAgICAgICAgPE1vZGVsSWNvbiBjbGFzc05hbWU9XCJtdC1bM3B4XVwiPnttb2RlbC5pY29ufTwvTW9kZWxJY29uPlxuICAgICAgICAgICl9XG4gICAgICAgICAgPHNwYW4gY2xhc3NOYW1lPVwiZmxleCBtaW4tdy0wIGZsZXgtY29sXCI+XG4gICAgICAgICAgICA8c3BhbiBjbGFzc05hbWU9XCJ0cnVuY2F0ZSBmb250LW1lZGl1bVwiPnttb2RlbC5uYW1lfTwvc3Bhbj5cbiAgICAgICAgICAgIHttb2RlbC5kZXNjcmlwdGlvbiAmJiAoXG4gICAgICAgICAgICAgIDxzcGFuIGNsYXNzTmFtZT1cInRleHQtbXV0ZWQtZm9yZWdyb3VuZCB0cnVuY2F0ZSB0ZXh0LXhzXCI+XG4gICAgICAgICAgICAgICAge21vZGVsLmRlc2NyaXB0aW9ufVxuICAgICAgICAgICAgICA8L3NwYW4+XG4gICAgICAgICAgICApfVxuICAgICAgICAgIDwvc3Bhbj5cbiAgICAgICAgPC8+XG4gICAgICApfVxuICAgICAge2lzU2VsZWN0ZWQgJiYgKFxuICAgICAgICA8c3BhbiBjbGFzc05hbWU9XCJhYnNvbHV0ZSBlbmQtMyB0b3AtMi41IGZsZXggc2l6ZS00IGl0ZW1zLWNlbnRlciBqdXN0aWZ5LWNlbnRlclwiPlxuICAgICAgICAgIDxDaGVja0ljb24gY2xhc3NOYW1lPVwic2l6ZS00XCIgLz5cbiAgICAgICAgPC9zcGFuPlxuICAgICAgKX1cbiAgICA8L0NvbW1hbmRJdGVtPlxuICApO1xufVxuXG5leHBvcnQgdHlwZSBNb2RlbFNlbGVjdG9yRWZmb3J0UHJvcHMgPSBDb21wb25lbnRQcm9wc1dpdGhvdXRSZWY8XCJkaXZcIj4gJiB7XG4gIGxhYmVsPzogUmVhY3ROb2RlO1xufTtcblxuZnVuY3Rpb24gTW9kZWxTZWxlY3RvckVmZm9ydCh7XG4gIGxhYmVsID0gXCJUaGlua2luZ1wiLFxuICBjbGFzc05hbWUsXG4gIG9uS2V5RG93bixcbiAgb25LZXlEb3duQ2FwdHVyZSxcbiAgLi4ucHJvcHNcbn06IE1vZGVsU2VsZWN0b3JFZmZvcnRQcm9wcykge1xuICBjb25zdCB7IGVmZm9ydHMsIGVmZm9ydCwgc2V0RWZmb3J0IH0gPSB1c2VNb2RlbFNlbGVjdG9yRWZmb3J0cygpO1xuXG4gIGlmICghZWZmb3J0cz8ubGVuZ3RoKSByZXR1cm4gbnVsbDtcblxuICByZXR1cm4gKFxuICAgIDxkaXZcbiAgICAgIGRhdGEtc2xvdD1cIm1vZGVsLXNlbGVjdG9yLWVmZm9ydFwiXG4gICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICBcImZsZXggaXRlbXMtY2VudGVyIGp1c3RpZnktYmV0d2VlbiBnYXAtMyBib3JkZXItdCBweC0zIHB5LTJcIixcbiAgICAgICAgY2xhc3NOYW1lLFxuICAgICAgKX1cbiAgICAgIG9uS2V5RG93bkNhcHR1cmU9eyhlKSA9PiB7XG4gICAgICAgIG9uS2V5RG93bkNhcHR1cmU/LihlKTtcbiAgICAgICAgaWYgKGUuZGVmYXVsdFByZXZlbnRlZCkgcmV0dXJuO1xuICAgICAgICBpZiAoZS5rZXkgIT09IFwiQXJyb3dVcFwiICYmIGUua2V5ICE9PSBcIkFycm93RG93blwiKSByZXR1cm47XG4gICAgICAgIC8vIEJhc2UgVUkncyBSYWRpb0dyb3VwIGNvbXBvc2l0ZSBjbGFpbXMgdmVydGljYWwgYXJyb3dzIGZvciByb3ZpbmdcbiAgICAgICAgLy8gZm9jdXMgKG9yaWVudGF0aW9uIFwiYm90aFwiLCBub3QgY29uZmlndXJhYmxlKSwgc28gaW50ZXJjZXB0IHRoZW0gaW5cbiAgICAgICAgLy8gY2FwdHVyZSBhbmQgaGFuZCB0aGUga2V5cHJlc3MgdG8gY21kazogdGhlIG1vZGVsIGxpc3Qgb3ducyB2ZXJ0aWNhbFxuICAgICAgICAvLyBuYXZpZ2F0aW9uLCBhbmQgY21kaydzIEVudGVyIGlzIGluZXJ0IHdoaWxlIGEgcmFkaW8gaGFzIGZvY3VzLlxuICAgICAgICBvbktleURvd24/LihlKTtcbiAgICAgICAgaWYgKGUuZGVmYXVsdFByZXZlbnRlZCkgcmV0dXJuO1xuICAgICAgICBjb25zdCBpbnB1dCA9IGUuY3VycmVudFRhcmdldFxuICAgICAgICAgIC5jbG9zZXN0KFwiW2NtZGstcm9vdF1cIilcbiAgICAgICAgICA/LnF1ZXJ5U2VsZWN0b3I8SFRNTElucHV0RWxlbWVudD4oXCJbY21kay1pbnB1dF1cIik7XG4gICAgICAgIGlmICghaW5wdXQpIHJldHVybjtcbiAgICAgICAgZS5wcmV2ZW50RGVmYXVsdCgpO1xuICAgICAgICBlLnN0b3BQcm9wYWdhdGlvbigpO1xuICAgICAgICBpbnB1dC5mb2N1cygpO1xuICAgICAgICBpbnB1dC5kaXNwYXRjaEV2ZW50KG5ldyBLZXlib2FyZEV2ZW50KFwia2V5ZG93blwiLCBlLm5hdGl2ZUV2ZW50KSk7XG4gICAgICB9fVxuICAgICAgb25LZXlEb3duPXsoZSkgPT4ge1xuICAgICAgICBpZiAoZS5rZXkgPT09IFwiQXJyb3dVcFwiIHx8IGUua2V5ID09PSBcIkFycm93RG93blwiKSByZXR1cm47XG4gICAgICAgIG9uS2V5RG93bj8uKGUpO1xuICAgICAgICBpZiAoZS5kZWZhdWx0UHJldmVudGVkKSByZXR1cm47XG4gICAgICAgIC8vIEJhc2UgVUkncyByYWRpbyBjb21wb3NpdGUgaWdub3JlcyBIb21lL0VuZCBhbmQgY21kaydzIENvbW1hbmRcbiAgICAgICAgLy8gcm9vdCB3b3VsZCBjbGFpbSB0aGVtIHRvIGp1bXAgdGhlIG1vZGVsIGxpc3Q7IG1vdmUgcmFkaW8gZm9jdXNcbiAgICAgICAgLy8gaGVyZSBzbyBvbmx5IHRoZSByYWRpb2dyb3VwIHJlYWN0cy5cbiAgICAgICAgaWYgKGUua2V5ID09PSBcIkhvbWVcIiB8fCBlLmtleSA9PT0gXCJFbmRcIikge1xuICAgICAgICAgIGUucHJldmVudERlZmF1bHQoKTtcbiAgICAgICAgICBlLnN0b3BQcm9wYWdhdGlvbigpO1xuICAgICAgICAgIGNvbnN0IHJhZGlvcyA9IEFycmF5LmZyb20oXG4gICAgICAgICAgICBlLmN1cnJlbnRUYXJnZXQucXVlcnlTZWxlY3RvckFsbDxIVE1MRWxlbWVudD4oXG4gICAgICAgICAgICAgICdbcm9sZT1cInJhZGlvXCJdOm5vdChbZGF0YS1kaXNhYmxlZF0pJyxcbiAgICAgICAgICAgICksXG4gICAgICAgICAgKTtcbiAgICAgICAgICAoZS5rZXkgPT09IFwiSG9tZVwiID8gcmFkaW9zWzBdIDogcmFkaW9zW3JhZGlvcy5sZW5ndGggLSAxXSk/LmZvY3VzKCk7XG4gICAgICAgIH1cbiAgICAgIH19XG4gICAgICB7Li4ucHJvcHN9XG4gICAgPlxuICAgICAgPHNwYW4gY2xhc3NOYW1lPVwidGV4dC1tdXRlZC1mb3JlZ3JvdW5kIHRleHQteHNcIj57bGFiZWx9PC9zcGFuPlxuICAgICAgPFJhZGlvR3JvdXBcbiAgICAgICAgdmFsdWU9e2VmZm9ydCA/PyBcIlwifVxuICAgICAgICBvblZhbHVlQ2hhbmdlPXtzZXRFZmZvcnR9XG4gICAgICAgIGFyaWEtbGFiZWw9e3R5cGVvZiBsYWJlbCA9PT0gXCJzdHJpbmdcIiA/IGxhYmVsIDogXCJSZWFzb25pbmcgZWZmb3J0XCJ9XG4gICAgICAgIGNsYXNzTmFtZT1cImZsZXggaXRlbXMtY2VudGVyIGdhcC0wLjVcIlxuICAgICAgPlxuICAgICAgICB7ZWZmb3J0cy5tYXAoKG9wdGlvbikgPT4gKFxuICAgICAgICAgIDxSYWRpby5Sb290XG4gICAgICAgICAgICBrZXk9e29wdGlvbi5pZH1cbiAgICAgICAgICAgIHZhbHVlPXtvcHRpb24uaWR9XG4gICAgICAgICAgICBjbGFzc05hbWU9e2NuKFxuICAgICAgICAgICAgICBidXR0b25JbnRlcmFjdGlvbkNsYXNzZXMsXG4gICAgICAgICAgICAgIFwiZm9jdXMtdmlzaWJsZTpyaW5nLXJpbmcvNTAgY3Vyc29yLXBvaW50ZXIgdGV4dC1tdXRlZC1mb3JlZ3JvdW5kIGhvdmVyOmJnLW11dGVkIGhvdmVyOnRleHQtZm9yZWdyb3VuZCByb3VuZGVkLW1kIHB4LTIgcHktMSB0ZXh0LXhzIG91dGxpbmUtbm9uZSBmb2N1cy12aXNpYmxlOnJpbmctMlwiLFxuICAgICAgICAgICAgICBcImRhdGEtY2hlY2tlZDpiZy1hY2NlbnQgZGF0YS1jaGVja2VkOnRleHQtYWNjZW50LWZvcmVncm91bmQgZGF0YS1jaGVja2VkOmZvbnQtbWVkaXVtXCIsXG4gICAgICAgICAgICApfVxuICAgICAgICAgID5cbiAgICAgICAgICAgIHtvcHRpb24ubmFtZX1cbiAgICAgICAgICA8L1JhZGlvLlJvb3Q+XG4gICAgICAgICkpfVxuICAgICAgPC9SYWRpb0dyb3VwPlxuICAgIDwvZGl2PlxuICApO1xufVxuXG5leHBvcnQgdHlwZSBNb2RlbFNlbGVjdG9yUHJvcHMgPSBPbWl0PE1vZGVsU2VsZWN0b3JSb290UHJvcHMsIFwiY2hpbGRyZW5cIj4gJlxuICBWYXJpYW50UHJvcHM8dHlwZW9mIG1vZGVsU2VsZWN0b3JUcmlnZ2VyVmFyaWFudHM+ICYge1xuICAgIC8qKiBSZW5kZXIgYSBzZWFyY2ggaW5wdXQgYWJvdmUgdGhlIG1vZGVsIGxpc3QuICovXG4gICAgc2VhcmNoYWJsZT86IGJvb2xlYW47XG4gICAgLyoqIEFsaWdubWVudCBvZiB0aGUgZHJvcGRvd24gcmVsYXRpdmUgdG8gdGhlIHRyaWdnZXIuIFVzZSBgXCJlbmRcImAgd2hlbiB0aGVcbiAgICAgKiB0cmlnZ2VyIHNpdHMgYXQgdGhlIHJpZ2h0IGVkZ2Ugb2YgaXRzIGNvbnRhaW5lci4gKi9cbiAgICBhbGlnbj86IE1vZGVsU2VsZWN0b3JDb250ZW50UHJvcHNbXCJhbGlnblwiXTtcbiAgICBjbGFzc05hbWU/OiBzdHJpbmc7XG4gICAgY29udGVudENsYXNzTmFtZT86IHN0cmluZztcbiAgfTtcblxuLyoqIFJlZ2lzdGVycyB0aGUgc2VsZWN0aW9uIHdpdGggYXNzaXN0YW50LXVpJ3MgTW9kZWxDb250ZXh0IHN5c3RlbS4gVGhlXG4gKiBjb250ZXh0J3MgZWZmb3J0IGlzIGFscmVhZHkgcmVzb2x2ZWQgYWdhaW5zdCB0aGUgc2VsZWN0ZWQgbW9kZWwuICovXG5mdW5jdGlvbiBNb2RlbFNlbGVjdG9yTW9kZWxDb250ZXh0KCkge1xuICBjb25zdCB7IHZhbHVlLCBlZmZvcnQgfSA9IHVzZU1vZGVsU2VsZWN0b3JDb250ZXh0KCk7XG4gIGNvbnN0IGFwaSA9IHVzZUF1aSgpO1xuXG4gIHVzZUVmZmVjdCgoKSA9PiB7XG4gICAgaWYgKHZhbHVlID09PSB1bmRlZmluZWQpIHJldHVybjtcbiAgICBjb25zdCBjb25maWcgPSB7XG4gICAgICBjb25maWc6IHtcbiAgICAgICAgbW9kZWxOYW1lOiB2YWx1ZSxcbiAgICAgICAgLi4uKGVmZm9ydCAhPT0gdW5kZWZpbmVkID8geyByZWFzb25pbmdFZmZvcnQ6IGVmZm9ydCB9IDogdW5kZWZpbmVkKSxcbiAgICAgIH0sXG4gICAgfTtcbiAgICByZXR1cm4gYXBpLm1vZGVsQ29udGV4dCgpLnJlZ2lzdGVyKHtcbiAgICAgIGdldE1vZGVsQ29udGV4dDogKCkgPT4gY29uZmlnLFxuICAgIH0pO1xuICB9LCBbYXBpLCB2YWx1ZSwgZWZmb3J0XSk7XG5cbiAgcmV0dXJuIG51bGw7XG59XG5cbmNvbnN0IE1vZGVsU2VsZWN0b3JJbXBsID0gKHtcbiAgc2VhcmNoYWJsZSxcbiAgdmFyaWFudCxcbiAgc2l6ZSxcbiAgYWxpZ24sXG4gIGNsYXNzTmFtZSxcbiAgY29udGVudENsYXNzTmFtZSxcbiAgLi4ucm9vdFByb3BzXG59OiBNb2RlbFNlbGVjdG9yUHJvcHMpID0+IHtcbiAgcmV0dXJuIChcbiAgICA8TW9kZWxTZWxlY3RvclJvb3Qgey4uLnJvb3RQcm9wc30+XG4gICAgICA8TW9kZWxTZWxlY3Rvck1vZGVsQ29udGV4dCAvPlxuICAgICAgPE1vZGVsU2VsZWN0b3JUcmlnZ2VyXG4gICAgICAgIHZhcmlhbnQ9e3ZhcmlhbnR9XG4gICAgICAgIHNpemU9e3NpemV9XG4gICAgICAgIGNsYXNzTmFtZT17Y2xhc3NOYW1lfVxuICAgICAgLz5cbiAgICAgIDxNb2RlbFNlbGVjdG9yQ29udGVudFxuICAgICAgICB7Li4uKGFsaWduICE9PSB1bmRlZmluZWQgPyB7IGFsaWduIH0gOiB7fSl9XG4gICAgICAgIGNsYXNzTmFtZT17Y29udGVudENsYXNzTmFtZX1cbiAgICAgICAgc2VhcmNoYWJsZT17c2VhcmNoYWJsZSA/PyBmYWxzZX1cbiAgICAgIC8+XG4gICAgPC9Nb2RlbFNlbGVjdG9yUm9vdD5cbiAgKTtcbn07XG5cbnR5cGUgTW9kZWxTZWxlY3RvckNvbXBvbmVudCA9IHR5cGVvZiBNb2RlbFNlbGVjdG9ySW1wbCAmIHtcbiAgZGlzcGxheU5hbWU/OiBzdHJpbmc7XG4gIFJvb3Q6IHR5cGVvZiBNb2RlbFNlbGVjdG9yUm9vdDtcbiAgVHJpZ2dlcjogdHlwZW9mIE1vZGVsU2VsZWN0b3JUcmlnZ2VyO1xuICBWYWx1ZTogdHlwZW9mIE1vZGVsU2VsZWN0b3JWYWx1ZTtcbiAgQ29udGVudDogdHlwZW9mIE1vZGVsU2VsZWN0b3JDb250ZW50O1xuICBTZWFyY2g6IHR5cGVvZiBNb2RlbFNlbGVjdG9yU2VhcmNoO1xuICBGb2N1c0FuY2hvcjogdHlwZW9mIE1vZGVsU2VsZWN0b3JGb2N1c0FuY2hvcjtcbiAgTGlzdDogdHlwZW9mIE1vZGVsU2VsZWN0b3JMaXN0O1xuICBFbXB0eTogdHlwZW9mIE1vZGVsU2VsZWN0b3JFbXB0eTtcbiAgR3JvdXA6IHR5cGVvZiBNb2RlbFNlbGVjdG9yR3JvdXA7XG4gIFNlcGFyYXRvcjogdHlwZW9mIE1vZGVsU2VsZWN0b3JTZXBhcmF0b3I7XG4gIEl0ZW06IHR5cGVvZiBNb2RlbFNlbGVjdG9ySXRlbTtcbiAgRWZmb3J0OiB0eXBlb2YgTW9kZWxTZWxlY3RvckVmZm9ydDtcbn07XG5cbmNvbnN0IE1vZGVsU2VsZWN0b3IgPSBtZW1vKFxuICBNb2RlbFNlbGVjdG9ySW1wbCxcbikgYXMgdW5rbm93biBhcyBNb2RlbFNlbGVjdG9yQ29tcG9uZW50O1xuXG5Nb2RlbFNlbGVjdG9yLmRpc3BsYXlOYW1lID0gXCJNb2RlbFNlbGVjdG9yXCI7XG5Nb2RlbFNlbGVjdG9yLlJvb3QgPSBNb2RlbFNlbGVjdG9yUm9vdDtcbk1vZGVsU2VsZWN0b3IuVHJpZ2dlciA9IE1vZGVsU2VsZWN0b3JUcmlnZ2VyO1xuTW9kZWxTZWxlY3Rvci5WYWx1ZSA9IE1vZGVsU2VsZWN0b3JWYWx1ZTtcbk1vZGVsU2VsZWN0b3IuQ29udGVudCA9IE1vZGVsU2VsZWN0b3JDb250ZW50O1xuTW9kZWxTZWxlY3Rvci5TZWFyY2ggPSBNb2RlbFNlbGVjdG9yU2VhcmNoO1xuTW9kZWxTZWxlY3Rvci5Gb2N1c0FuY2hvciA9IE1vZGVsU2VsZWN0b3JGb2N1c0FuY2hvcjtcbk1vZGVsU2VsZWN0b3IuTGlzdCA9IE1vZGVsU2VsZWN0b3JMaXN0O1xuTW9kZWxTZWxlY3Rvci5FbXB0eSA9IE1vZGVsU2VsZWN0b3JFbXB0eTtcbk1vZGVsU2VsZWN0b3IuR3JvdXAgPSBNb2RlbFNlbGVjdG9yR3JvdXA7XG5Nb2RlbFNlbGVjdG9yLlNlcGFyYXRvciA9IE1vZGVsU2VsZWN0b3JTZXBhcmF0b3I7XG5Nb2RlbFNlbGVjdG9yLkl0ZW0gPSBNb2RlbFNlbGVjdG9ySXRlbTtcbk1vZGVsU2VsZWN0b3IuRWZmb3J0ID0gTW9kZWxTZWxlY3RvckVmZm9ydDtcblxuZXhwb3J0IHtcbiAgTW9kZWxTZWxlY3RvcixcbiAgTW9kZWxTZWxlY3RvclJvb3QsXG4gIE1vZGVsU2VsZWN0b3JUcmlnZ2VyLFxuICBNb2RlbFNlbGVjdG9yVmFsdWUsXG4gIE1vZGVsU2VsZWN0b3JDb250ZW50LFxuICBNb2RlbFNlbGVjdG9yU2VhcmNoLFxuICBNb2RlbFNlbGVjdG9yRm9jdXNBbmNob3IsXG4gIE1vZGVsU2VsZWN0b3JMaXN0LFxuICBNb2RlbFNlbGVjdG9yRW1wdHksXG4gIE1vZGVsU2VsZWN0b3JHcm91cCxcbiAgTW9kZWxTZWxlY3RvclNlcGFyYXRvcixcbiAgTW9kZWxTZWxlY3Rvckl0ZW0sXG4gIE1vZGVsU2VsZWN0b3JFZmZvcnQsXG59O1xuIl19