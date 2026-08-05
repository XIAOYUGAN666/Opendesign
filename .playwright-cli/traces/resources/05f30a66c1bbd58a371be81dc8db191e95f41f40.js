import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { t as require_jsx_runtime } from "/node_modules/.vite/deps/react_jsx-runtime.js?v=1c84469f";
import { m as useIsoLayoutEffect, t as useRenderElement } from "/node_modules/.vite/deps/useRenderElement-HJNiGbNx.js?v=0cbe1635";
import { t as createChangeEventDetails, u as none } from "/node_modules/.vite/deps/createBaseUIEventDetails-BjEH7_R7.js?v=0cbe1635";
import { t as useBaseUiId } from "/node_modules/.vite/deps/useBaseUiId-A3e7oIh0.js?v=0cbe1635";
import { t as error } from "/node_modules/.vite/deps/error-XQ9xu4Az.js?v=0cbe1635";
import { t as useButton } from "/node_modules/.vite/deps/useButton-CKHYqbec.js?v=0cbe1635";
import { t as useControlled } from "/node_modules/.vite/deps/useControlled-C-qFzsAX.js?v=0cbe1635";
import { t as CompositeItem } from "/node_modules/.vite/deps/CompositeItem-BOeb9WnS.js?v=0cbe1635";
import { n as useToggleGroupContext } from "/node_modules/.vite/deps/ToggleGroupContext-C-nS5GNQ.js?v=0cbe1635";
//#region node_modules/@base-ui/react/toggle/Toggle.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var import_jsx_runtime = require_jsx_runtime();
var Toggle = /*#__PURE__*/ import_react.forwardRef(function Toggle(componentProps, forwardedRef) {
	const { className, defaultPressed: defaultPressedProp = false, disabled: disabledProp = false, form, onPressedChange, pressed: pressedProp, render, type, value: valueProp, nativeButton = true, style, ...elementProps } = componentProps;
	const value = useBaseUiId(valueProp || void 0);
	const groupContext = useToggleGroupContext();
	const groupValue = groupContext?.value ?? [];
	const defaultPressed = groupContext ? void 0 : defaultPressedProp;
	const disabled = (disabledProp || groupContext?.disabled) ?? false;
	useIsoLayoutEffect(() => {
		if (groupContext && valueProp === void 0 && groupContext.isValueInitialized) error("A `<Toggle>` component rendered in a `<ToggleGroup>` has no explicit `value` prop.", "This will cause issues between the Toggle Group and Toggle values.", "Provide the `<Toggle>` with a `value` prop matching the `<ToggleGroup>` values prop type.");
	}, [
		groupContext,
		valueProp,
		groupContext?.isValueInitialized
	]);
	const [pressed, setPressedState] = useControlled({
		controlled: groupContext ? value !== void 0 && groupValue.indexOf(value) > -1 : pressedProp,
		default: defaultPressed,
		name: "Toggle",
		state: "pressed"
	});
	const { getButtonProps, buttonRef } = useButton({
		disabled,
		native: nativeButton
	});
	const state = {
		disabled,
		pressed
	};
	const refs = [buttonRef, forwardedRef];
	const props = [
		{
			"aria-pressed": pressed,
			onClick(event) {
				const nextPressed = !pressed;
				const details = createChangeEventDetails(none, event.nativeEvent);
				onPressedChange?.(nextPressed, details);
				if (details.isCanceled) return;
				if (value) groupContext?.setGroupValue?.(value, nextPressed, details);
				if (details.isCanceled) return;
				setPressedState(nextPressed);
			}
		},
		elementProps,
		getButtonProps
	];
	const element = useRenderElement("button", componentProps, {
		enabled: !groupContext,
		state,
		ref: refs,
		props
	});
	const itemMetadata = import_react.useMemo(() => ({
		disabled,
		focusableWhenDisabled: false
	}), [disabled]);
	if (groupContext) return /*#__PURE__*/ (0, import_jsx_runtime.jsx)(CompositeItem, {
		tag: "button",
		render,
		className,
		style,
		metadata: itemMetadata,
		state,
		refs,
		props
	});
	return element;
});
Toggle.displayName = "Toggle";
//#endregion
export { Toggle };

//# sourceMappingURL=@base-ui_react_toggle.js.map