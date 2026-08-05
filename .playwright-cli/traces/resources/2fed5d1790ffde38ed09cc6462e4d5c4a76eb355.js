import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { t as require_jsx_runtime } from "/node_modules/.vite/deps/react_jsx-runtime.js?v=1c84469f";
import { s as useStableCallback } from "/node_modules/.vite/deps/useRenderElement-HJNiGbNx.js?v=0cbe1635";
import { n as contains } from "/node_modules/.vite/deps/shadowDom-J5WGUSiN.js?v=0cbe1635";
import { t as useBaseUiId } from "/node_modules/.vite/deps/useBaseUiId-A3e7oIh0.js?v=0cbe1635";
import { d as SHIFT } from "/node_modules/.vite/deps/composite-C2cUFmnr.js?v=0cbe1635";
import { t as useValueChanged } from "/node_modules/.vite/deps/useValueChanged-ldZ2SmZB.js?v=0cbe1635";
import { t as useControlled } from "/node_modules/.vite/deps/useControlled-C-qFzsAX.js?v=0cbe1635";
import { n as useFieldRootContext, r as fieldValidityMapping, t as useLabelableContext } from "/node_modules/.vite/deps/LabelableContext-CLWrZz60.js?v=0cbe1635";
import { n as useFormContext, t as useRegisterFieldControl } from "/node_modules/.vite/deps/useRegisterFieldControl-C5AJ3gZU.js?v=0cbe1635";
import { t as RadioGroupContext } from "/node_modules/.vite/deps/RadioGroupContext-hMEZGtXO.js?v=0cbe1635";
import { t as CompositeRoot } from "/node_modules/.vite/deps/CompositeRoot-BmBZM6Ao.js?v=0cbe1635";
//#region node_modules/@base-ui/react/fieldset/root/FieldsetRootContext.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var FieldsetRootContext = /*#__PURE__*/ import_react.createContext(void 0);
FieldsetRootContext.displayName = "FieldsetRootContext";
function useFieldsetRootContext(optional = false) {
	const context = import_react.useContext(FieldsetRootContext);
	if (!context && !optional) throw new Error("Base UI: FieldsetRootContext is missing. Fieldset parts must be placed within <Fieldset.Root>.");
	return context;
}
//#endregion
//#region node_modules/@base-ui/react/radio-group/RadioGroup.mjs
var import_jsx_runtime = require_jsx_runtime();
var MODIFIER_KEYS = [SHIFT];
/**
* Provides a shared state to a series of radio buttons.
* Renders a `<div>` element.
*
* Documentation: [Base UI Radio Group](https://base-ui.com/react/components/radio)
*/
var RadioGroup = /*#__PURE__*/ import_react.forwardRef(function RadioGroup(componentProps, forwardedRef) {
	const { render, className, disabled: disabledProp, readOnly, required, onValueChange: onValueChangeProp, value: externalValue, defaultValue, form, name: nameProp, inputRef: inputRefProp, id: idProp, style, ...elementProps } = componentProps;
	const { setTouched: setFieldTouched, setFocused, validationMode, name: fieldName, disabled: fieldDisabled, state: fieldState, validation, setDirty, setFilled, validityData } = useFieldRootContext();
	const { labelId } = useLabelableContext();
	const { clearErrors } = useFormContext();
	const fieldsetContext = useFieldsetRootContext(true);
	const disabled = fieldDisabled || disabledProp;
	const name = fieldName ?? nameProp;
	const id = useBaseUiId(idProp);
	const [checkedValue, setCheckedValueUnwrapped] = useControlled({
		controlled: externalValue,
		default: defaultValue,
		name: "RadioGroup",
		state: "value"
	});
	const [touched, setTouched] = import_react.useState(false);
	const setCheckedValue = useStableCallback((value, eventDetails) => {
		onValueChangeProp?.(value, eventDetails);
		if (eventDetails.isCanceled) return;
		setCheckedValueUnwrapped(value);
	});
	const controlRef = import_react.useRef(null);
	const groupInputRef = import_react.useRef(null);
	const firstEnabledInputRef = import_react.useRef(null);
	function setInputRef(hiddenInput) {
		let cleanup = void 0;
		if (inputRefProp) if (typeof inputRefProp === "function") cleanup = inputRefProp(hiddenInput);
		else inputRefProp.current = hiddenInput;
		groupInputRef.current = hiddenInput;
		validation.inputRef.current = hiddenInput;
		return cleanup;
	}
	const registerControlRef = useStableCallback((element, isDisabled = false) => {
		if (!element) return;
		if (isDisabled) {
			if (controlRef.current === element) controlRef.current = null;
			return;
		}
		if (controlRef.current == null) controlRef.current = element;
	});
	const registerInputRef = useStableCallback((input) => {
		if (!input || input.disabled) return;
		if (!firstEnabledInputRef.current) firstEnabledInputRef.current = input;
		const currentInput = groupInputRef.current;
		if (input.checked || currentInput == null || currentInput.disabled) return setInputRef(input);
	});
	const getFormValue = useStableCallback(() => {
		const input = groupInputRef.current;
		if (!input || input.disabled || !input.checked) return null;
		return checkedValue ?? null;
	});
	useRegisterFieldControl(controlRef, id, checkedValue ?? null, getFormValue, !disabled, nameProp);
	useValueChanged(checkedValue, () => {
		clearErrors(name);
		setDirty(checkedValue !== validityData.initialValue);
		setFilled(checkedValue != null);
		validation.change(checkedValue);
		const fallbackInput = firstEnabledInputRef.current;
		if (checkedValue == null && fallbackInput && !fallbackInput.disabled) setInputRef(fallbackInput);
	});
	const ariaLabelledby = elementProps["aria-labelledby"] ?? labelId ?? fieldsetContext?.legendId;
	const state = {
		...fieldState,
		disabled: disabled ?? false,
		required: required ?? false,
		readOnly: readOnly ?? false
	};
	const contextValue = import_react.useMemo(() => ({
		...fieldState,
		checkedValue,
		disabled,
		form,
		validation,
		name,
		readOnly,
		registerControlRef,
		registerInputRef,
		required,
		setCheckedValue,
		setTouched,
		touched
	}), [
		checkedValue,
		disabled,
		form,
		validation,
		fieldState,
		name,
		readOnly,
		registerControlRef,
		registerInputRef,
		required,
		setCheckedValue,
		setTouched,
		touched
	]);
	const defaultProps = {
		id: idProp,
		role: "radiogroup",
		"aria-required": required || void 0,
		"aria-disabled": disabled || void 0,
		"aria-readonly": readOnly || void 0,
		"aria-labelledby": ariaLabelledby,
		onFocus() {
			setFocused(true);
		},
		onBlur(event) {
			if (!contains(event.currentTarget, event.relatedTarget)) {
				setFieldTouched(true);
				setFocused(false);
				if (validationMode === "onBlur") validation.commit(checkedValue);
			}
		},
		onKeyDownCapture(event) {
			if (event.key.startsWith("Arrow")) {
				setTouched(true);
				setFocused(true);
			}
		}
	};
	return /*#__PURE__*/ (0, import_jsx_runtime.jsx)(RadioGroupContext.Provider, {
		value: contextValue,
		children: /*#__PURE__*/ (0, import_jsx_runtime.jsx)(CompositeRoot, {
			render,
			className,
			style,
			state,
			props: [
				defaultProps,
				elementProps,
				(props) => validation.getValidationProps(disabled ?? false, props)
			],
			refs: [forwardedRef],
			stateAttributesMapping: fieldValidityMapping,
			enableHomeAndEndKeys: false,
			modifierKeys: MODIFIER_KEYS
		})
	});
});
RadioGroup.displayName = "RadioGroup";
//#endregion
export { RadioGroup };

//# sourceMappingURL=@base-ui_react_radio-group.js.map