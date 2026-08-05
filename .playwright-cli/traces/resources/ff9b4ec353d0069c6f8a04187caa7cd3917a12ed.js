import { i as __toESM, n as __exportAll } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { t as require_jsx_runtime } from "/node_modules/.vite/deps/react_jsx-runtime.js?v=1c84469f";
import { l as getWindow } from "/node_modules/.vite/deps/floating-ui.utils.dom-B-EGpYBm.js?v=0cbe1635";
import { d as EMPTY_OBJECT, f as NOOP, l as useMergedRefs, m as useIsoLayoutEffect, s as useStableCallback, t as useRenderElement } from "/node_modules/.vite/deps/useRenderElement-HJNiGbNx.js?v=0cbe1635";
import { a as useTransitionStatus, i as transitionStatusMapping, t as useOpenChangeComplete } from "/node_modules/.vite/deps/useOpenChangeComplete-CirMSOsA.js?v=0cbe1635";
import { t as createChangeEventDetails, u as none } from "/node_modules/.vite/deps/createBaseUIEventDetails-BjEH7_R7.js?v=0cbe1635";
import { n as visuallyHiddenInput, t as visuallyHidden } from "/node_modules/.vite/deps/visuallyHidden-DhkJ3tLx.js?v=0cbe1635";
import { t as useBaseUiId } from "/node_modules/.vite/deps/useBaseUiId-A3e7oIh0.js?v=0cbe1635";
import { t as useButton } from "/node_modules/.vite/deps/useButton-CKHYqbec.js?v=0cbe1635";
import { n as useFieldRootContext, r as fieldValidityMapping, t as useLabelableContext } from "/node_modules/.vite/deps/LabelableContext-CLWrZz60.js?v=0cbe1635";
import { t as useLabelableId } from "/node_modules/.vite/deps/useLabelableId-n7ToJcRF.js?v=0cbe1635";
import { t as CompositeItem } from "/node_modules/.vite/deps/CompositeItem-BOeb9WnS.js?v=0cbe1635";
import { t as ACTIVE_COMPOSITE_ITEM } from "/node_modules/.vite/deps/constants-BitqINzc.js?v=0cbe1635";
import { n as useRadioGroupContext } from "/node_modules/.vite/deps/RadioGroupContext-hMEZGtXO.js?v=0cbe1635";
//#region node_modules/@base-ui/react/internals/labelable-provider/useAriaLabelledBy.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
/**
* @internal
*/
function useAriaLabelledBy(explicitAriaLabelledBy, labelId, labelSourceRef, enableFallback = true, labelSourceId) {
	const [fallbackAriaLabelledBy, setFallbackAriaLabelledBy] = import_react.useState();
	const generatedLabelId = useBaseUiId(labelSourceId ? `${labelSourceId}-label` : void 0);
	const ariaLabelledBy = explicitAriaLabelledBy ?? labelId ?? fallbackAriaLabelledBy;
	useIsoLayoutEffect(() => {
		const nextAriaLabelledBy = explicitAriaLabelledBy || labelId || !enableFallback ? void 0 : getAriaLabelledBy(labelSourceRef.current, generatedLabelId);
		if (fallbackAriaLabelledBy !== nextAriaLabelledBy) setFallbackAriaLabelledBy(nextAriaLabelledBy);
	});
	return ariaLabelledBy;
}
function getAriaLabelledBy(labelSource, generatedLabelId) {
	const label = findAssociatedLabel(labelSource);
	if (!label) return;
	if (!label.id && generatedLabelId) label.id = generatedLabelId;
	return label.id || void 0;
}
function findAssociatedLabel(labelSource) {
	if (!labelSource) return;
	const parent = labelSource.parentElement;
	if (parent && parent.tagName === "LABEL") return parent;
	const controlId = labelSource.id;
	if (controlId) {
		const nextSibling = labelSource.nextElementSibling;
		if (nextSibling && nextSibling.htmlFor === controlId) return nextSibling;
	}
	const labels = labelSource.labels;
	return labels && labels[0];
}
//#endregion
//#region node_modules/@base-ui/react/field/item/FieldItemContext.mjs
var FieldItemContext = /*#__PURE__*/ import_react.createContext({ disabled: false });
FieldItemContext.displayName = "FieldItemContext";
function useFieldItemContext() {
	return import_react.useContext(FieldItemContext);
}
//#endregion
//#region node_modules/@base-ui/react/radio/root/RadioRootDataAttributes.mjs
var RadioRootDataAttributes = /*#__PURE__*/ function(RadioRootDataAttributes) {
	/**
	* Present when the radio is checked.
	*/
	RadioRootDataAttributes["checked"] = "data-checked";
	/**
	* Present when the radio is not checked.
	*/
	RadioRootDataAttributes["unchecked"] = "data-unchecked";
	/**
	* Present when the radio is disabled.
	*/
	RadioRootDataAttributes["disabled"] = "data-disabled";
	/**
	* Present when the radio is readonly.
	*/
	RadioRootDataAttributes["readonly"] = "data-readonly";
	/**
	* Present when the radio is required.
	*/
	RadioRootDataAttributes["required"] = "data-required";
	/**
	* Present when the radio is in a valid state (when wrapped in Field.Root).
	*/
	RadioRootDataAttributes["valid"] = "data-valid";
	/**
	* Present when the radio is in an invalid state (when wrapped in Field.Root).
	*/
	RadioRootDataAttributes["invalid"] = "data-invalid";
	/**
	* Present when the radio has been touched (when wrapped in Field.Root).
	*/
	RadioRootDataAttributes["touched"] = "data-touched";
	/**
	* Present when the radio's value has changed (when wrapped in Field.Root).
	*/
	RadioRootDataAttributes["dirty"] = "data-dirty";
	/**
	* Present when the radio is checked (when wrapped in Field.Root).
	*/
	RadioRootDataAttributes["filled"] = "data-filled";
	/**
	* Present when the radio is focused (when wrapped in Field.Root).
	*/
	RadioRootDataAttributes["focused"] = "data-focused";
	return RadioRootDataAttributes;
}({});
//#endregion
//#region node_modules/@base-ui/react/radio/utils/stateAttributesMapping.mjs
var stateAttributesMapping = {
	checked(value) {
		if (value) return { [RadioRootDataAttributes.checked]: "" };
		return { [RadioRootDataAttributes.unchecked]: "" };
	},
	...transitionStatusMapping,
	...fieldValidityMapping
};
//#endregion
//#region node_modules/@base-ui/react/internals/serializeValue.mjs
function serializeValue(value) {
	if (value == null) return "";
	if (typeof value === "string") return value;
	try {
		return JSON.stringify(value);
	} catch {
		return String(value);
	}
}
//#endregion
//#region node_modules/@base-ui/react/radio/root/RadioRootContext.mjs
var RadioRootContext = /*#__PURE__*/ import_react.createContext(void 0);
RadioRootContext.displayName = "RadioRootContext";
function useRadioRootContext() {
	const value = import_react.useContext(RadioRootContext);
	if (value === void 0) throw new Error("Base UI: RadioRootContext is missing. Radio parts must be placed within <Radio.Root>.");
	return value;
}
//#endregion
//#region node_modules/@base-ui/react/radio/root/RadioRoot.mjs
var import_jsx_runtime = require_jsx_runtime();
var RadioRoot = /*#__PURE__*/ import_react.forwardRef(function RadioRoot(componentProps, forwardedRef) {
	const { render, className, disabled: disabledProp = false, readOnly: readOnlyProp = false, required: requiredProp = false, "aria-labelledby": ariaLabelledByProp, value, inputRef: inputRefProp, nativeButton = false, id: idProp, style, ...elementProps } = componentProps;
	const groupContext = useRadioGroupContext();
	const { disabled: disabledGroup, readOnly: readOnlyGroup, required: requiredGroup, form: formGroup, checkedValue, touched = false, validation, name } = groupContext ?? {};
	const setCheckedValue = groupContext?.setCheckedValue ?? NOOP;
	const setTouched = groupContext?.setTouched ?? NOOP;
	const registerControlRef = groupContext?.registerControlRef ?? NOOP;
	const registerInputRef = groupContext?.registerInputRef ?? NOOP;
	const { setTouched: setFieldTouched, setFilled, state: fieldState, disabled: fieldDisabled } = useFieldRootContext();
	const fieldItemContext = useFieldItemContext();
	const { labelId, getDescriptionProps } = useLabelableContext();
	const disabled = fieldDisabled || fieldItemContext.disabled || disabledGroup || disabledProp;
	const readOnly = readOnlyGroup || readOnlyProp;
	const required = requiredGroup || requiredProp;
	const form = formGroup;
	const checked = groupContext ? checkedValue === value : value === "";
	const radioRef = import_react.useRef(null);
	const inputRef = import_react.useRef(null);
	const handleControlRef = useStableCallback((element) => {
		if (!element) return;
		registerControlRef(element, disabled);
	});
	const mergedInputRef = useMergedRefs(inputRefProp, inputRef, registerInputRef);
	useIsoLayoutEffect(() => {
		if (inputRef.current?.checked) setFilled(true);
	}, [setFilled]);
	useIsoLayoutEffect(() => {
		if (!inputRef.current) return;
		if (disabled && checked) {
			registerInputRef(null);
			return;
		}
		if (radioRef.current) registerControlRef(radioRef.current, disabled);
		registerInputRef(inputRef.current);
	}, [
		checked,
		disabled,
		registerControlRef,
		registerInputRef
	]);
	const id = useBaseUiId();
	const inputId = useLabelableId({
		id: idProp,
		implicit: false,
		controlRef: radioRef
	});
	const hiddenInputId = nativeButton ? void 0 : inputId;
	const ariaLabelledBy = useAriaLabelledBy(ariaLabelledByProp, labelId, inputRef, !nativeButton, hiddenInputId);
	const rootProps = {
		role: "radio",
		"aria-checked": checked,
		"aria-required": required || void 0,
		"aria-readonly": readOnly || void 0,
		"aria-labelledby": ariaLabelledBy,
		[ACTIVE_COMPOSITE_ITEM]: checked ? "" : void 0,
		id: nativeButton ? inputId : id,
		onKeyDown(event) {
			if (event.key === "Enter") event.preventDefault();
		},
		onClick(event) {
			if (event.defaultPrevented || disabled || readOnly) return;
			event.preventDefault();
			const input = inputRef.current;
			if (!input) return;
			input.dispatchEvent(new (getWindow(input)).PointerEvent("click", {
				bubbles: true,
				shiftKey: event.shiftKey,
				ctrlKey: event.ctrlKey,
				altKey: event.altKey,
				metaKey: event.metaKey
			}));
		},
		onFocus(event) {
			if (event.defaultPrevented || disabled || readOnly || !touched) return;
			inputRef.current?.click();
			setTouched(false);
		}
	};
	const { getButtonProps, buttonRef } = useButton({
		disabled,
		native: nativeButton,
		composite: false
	});
	const inputProps = {
		type: "radio",
		ref: mergedInputRef,
		form,
		id: hiddenInputId,
		name,
		tabIndex: -1,
		style: name ? visuallyHiddenInput : visuallyHidden,
		"aria-hidden": true,
		...value !== void 0 ? { value: serializeValue(value) } : EMPTY_OBJECT,
		disabled,
		checked,
		required,
		readOnly,
		onChange(event) {
			if (event.nativeEvent.defaultPrevented) return;
			if (disabled || readOnly || value === void 0) return;
			const details = createChangeEventDetails(none, event.nativeEvent);
			setCheckedValue(value, details);
			if (details.isCanceled) return;
			setFieldTouched(true);
		},
		onFocus() {
			radioRef.current?.focus();
		}
	};
	const state = import_react.useMemo(() => ({
		...fieldState,
		required,
		disabled,
		readOnly,
		checked
	}), [
		fieldState,
		disabled,
		readOnly,
		checked,
		required
	]);
	const contextValue = state;
	const isRadioGroup = groupContext !== void 0;
	const refs = [
		forwardedRef,
		radioRef,
		buttonRef,
		handleControlRef
	];
	const props = [
		rootProps,
		elementProps,
		getButtonProps,
		getDescriptionProps,
		validation ? (validationProps) => validation.getValidationProps(disabled, validationProps) : EMPTY_OBJECT
	];
	const element = useRenderElement("span", componentProps, {
		enabled: !isRadioGroup,
		state,
		ref: refs,
		props,
		stateAttributesMapping
	});
	return /*#__PURE__*/ (0, import_jsx_runtime.jsxs)(RadioRootContext.Provider, {
		value: contextValue,
		children: [isRadioGroup ? /*#__PURE__*/ (0, import_jsx_runtime.jsx)(CompositeItem, {
			tag: "span",
			render,
			className,
			style,
			state,
			refs,
			props,
			stateAttributesMapping
		}) : element, /*#__PURE__*/ (0, import_jsx_runtime.jsx)("input", {
			...inputProps,
			suppressHydrationWarning: true
		})]
	});
});
RadioRoot.displayName = "RadioRoot";
//#endregion
//#region node_modules/@base-ui/react/radio/indicator/RadioIndicator.mjs
/**
* Indicates whether the radio button is selected.
* Renders a `<span>` element.
*
* Documentation: [Base UI Radio](https://base-ui.com/react/components/radio)
*/
var RadioIndicator = /*#__PURE__*/ import_react.forwardRef(function RadioIndicator(componentProps, forwardedRef) {
	const { render, className, style, keepMounted = false, ...elementProps } = componentProps;
	const rootState = useRadioRootContext();
	const rendered = rootState.checked;
	const { mounted, transitionStatus, setMounted } = useTransitionStatus(rendered);
	const state = {
		...rootState,
		transitionStatus
	};
	const indicatorRef = import_react.useRef(null);
	const shouldRender = keepMounted || mounted;
	const element = useRenderElement("span", componentProps, {
		ref: [forwardedRef, indicatorRef],
		state,
		props: elementProps,
		stateAttributesMapping
	});
	useOpenChangeComplete({
		open: rendered,
		ref: indicatorRef,
		onComplete() {
			if (!rendered) setMounted(false);
		}
	});
	if (!shouldRender) return null;
	return element;
});
RadioIndicator.displayName = "RadioIndicator";
//#endregion
//#region node_modules/@base-ui/react/radio/index.parts.mjs
var index_parts_exports = /* @__PURE__ */ __exportAll({
	Indicator: () => RadioIndicator,
	Root: () => RadioRoot
});
//#endregion
export { index_parts_exports as Radio };

//# sourceMappingURL=@base-ui_react_radio.js.map