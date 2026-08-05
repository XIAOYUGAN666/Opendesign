import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { t as require_jsx_runtime } from "/node_modules/.vite/deps/react_jsx-runtime.js?v=1c84469f";
import { s as useStableCallback, t as useRenderElement, u as EMPTY_ARRAY } from "/node_modules/.vite/deps/useRenderElement-HJNiGbNx.js?v=0cbe1635";
import { t as useControlled } from "/node_modules/.vite/deps/useControlled-C-qFzsAX.js?v=0cbe1635";
import { t as useToolbarRootContext } from "/node_modules/.vite/deps/ToolbarRootContext-CVIqFuC7.js?v=0cbe1635";
import { t as CompositeRoot } from "/node_modules/.vite/deps/CompositeRoot-BmBZM6Ao.js?v=0cbe1635";
import { t as ToggleGroupContext } from "/node_modules/.vite/deps/ToggleGroupContext-C-nS5GNQ.js?v=0cbe1635";
//#region node_modules/@base-ui/react/toolbar/group/ToolbarGroupContext.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var ToolbarGroupContext = /*#__PURE__*/ import_react.createContext(void 0);
ToolbarGroupContext.displayName = "ToolbarGroupContext";
function useToolbarGroupContext(optional) {
	const context = import_react.useContext(ToolbarGroupContext);
	if (context === void 0 && !optional) throw new Error("Base UI: ToolbarGroupContext is missing. ToolbarGroup parts must be placed within <Toolbar.Group>.");
	return context;
}
//#endregion
//#region node_modules/@base-ui/react/toggle-group/ToggleGroupDataAttributes.mjs
var ToggleGroupDataAttributes = /*#__PURE__*/ function(ToggleGroupDataAttributes) {
	/**
	* Present when the toggle group is disabled.
	*/
	ToggleGroupDataAttributes["disabled"] = "data-disabled";
	/**
	* Indicates the orientation of the toggle group.
	* @type {'horizontal' | 'vertical'}
	*/
	ToggleGroupDataAttributes["orientation"] = "data-orientation";
	/**
	* Present when the toggle group allows multiple buttons to be in the pressed state at the same time.
	*/
	ToggleGroupDataAttributes["multiple"] = "data-multiple";
	return ToggleGroupDataAttributes;
}({});
//#endregion
//#region node_modules/@base-ui/react/toggle-group/ToggleGroup.mjs
var import_jsx_runtime = require_jsx_runtime();
var stateAttributesMapping = { multiple(value) {
	if (value) return { [ToggleGroupDataAttributes.multiple]: "" };
	return null;
} };
/**
* Provides a shared state to a series of toggle buttons.
*
* Documentation: [Base UI Toggle Group](https://base-ui.com/react/components/toggle-group)
*/
var ToggleGroup = /*#__PURE__*/ import_react.forwardRef(function ToggleGroup(componentProps, forwardedRef) {
	const { defaultValue: defaultValueProp, disabled: disabledProp = false, loopFocus = true, onValueChange, orientation = "horizontal", multiple = false, value: valueProp, className, render, style, ...elementProps } = componentProps;
	const toolbarContext = useToolbarRootContext(true);
	const toolbarGroupContext = useToolbarGroupContext(true);
	const isValueInitialized = import_react.useMemo(() => valueProp !== void 0 || defaultValueProp !== void 0, [valueProp, defaultValueProp]);
	const disabled = (toolbarContext?.disabled ?? false) || (toolbarGroupContext?.disabled ?? false) || disabledProp;
	const [groupValue, setValueState] = useControlled({
		controlled: valueProp,
		default: valueProp === void 0 ? defaultValueProp ?? EMPTY_ARRAY : void 0,
		name: "ToggleGroup",
		state: "value"
	});
	const setGroupValue = useStableCallback((newValue, nextPressed, eventDetails) => {
		let newGroupValue;
		if (multiple) {
			newGroupValue = groupValue.slice();
			if (nextPressed) newGroupValue.push(newValue);
			else newGroupValue.splice(groupValue.indexOf(newValue), 1);
		} else newGroupValue = nextPressed ? [newValue] : [];
		onValueChange?.(newGroupValue, eventDetails);
		if (eventDetails.isCanceled) return;
		setValueState(newGroupValue);
	});
	const state = {
		disabled,
		multiple,
		orientation
	};
	const contextValue = import_react.useMemo(() => ({
		disabled,
		orientation,
		setGroupValue,
		value: groupValue,
		isValueInitialized
	}), [
		disabled,
		orientation,
		setGroupValue,
		groupValue,
		isValueInitialized
	]);
	const defaultProps = { role: "group" };
	const element = useRenderElement("div", componentProps, {
		enabled: Boolean(toolbarContext),
		state,
		ref: forwardedRef,
		props: [defaultProps, elementProps],
		stateAttributesMapping
	});
	return /*#__PURE__*/ (0, import_jsx_runtime.jsx)(ToggleGroupContext.Provider, {
		value: contextValue,
		children: toolbarContext ? element : /*#__PURE__*/ (0, import_jsx_runtime.jsx)(CompositeRoot, {
			render,
			className,
			style,
			state,
			refs: [forwardedRef],
			props: [defaultProps, elementProps],
			stateAttributesMapping,
			loopFocus,
			enableHomeAndEndKeys: true,
			orientation
		})
	});
});
ToggleGroup.displayName = "ToggleGroup";
//#endregion
export { ToggleGroup };

//# sourceMappingURL=@base-ui_react_toggle-group.js.map