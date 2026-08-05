import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { f as NOOP, m as useIsoLayoutEffect } from "/node_modules/.vite/deps/useRenderElement-HJNiGbNx.js?v=0cbe1635";
import { n as useFieldRootContext } from "/node_modules/.vite/deps/LabelableContext-CLWrZz60.js?v=0cbe1635";
//#region node_modules/@base-ui/react/internals/form-context/FormContext.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var FormContext = /*#__PURE__*/ import_react.createContext({
	formRef: { current: { fields: /* @__PURE__ */ new Map() } },
	errors: {},
	clearErrors: NOOP,
	validationMode: "onSubmit",
	submitAttemptedRef: { current: false }
});
FormContext.displayName = "FormContext";
function useFormContext() {
	return import_react.useContext(FormContext);
}
//#endregion
//#region node_modules/@base-ui/react/internals/field-register-control/useRegisterFieldControl.mjs
function useRegisterFieldControl(controlRef, id, value, getFormValueOverride, enabled = true, name) {
	const { registerFieldControl } = useFieldRootContext();
	const sourceRef = import_react.useRef(null);
	if (!sourceRef.current) sourceRef.current = Symbol();
	useIsoLayoutEffect(() => {
		const source = sourceRef.current;
		if (!source || !enabled) return;
		registerFieldControl(source, {
			controlRef,
			getValue: getFormValueOverride,
			id,
			name,
			value
		});
		return () => {
			registerFieldControl(source, void 0);
		};
	}, [
		controlRef,
		enabled,
		getFormValueOverride,
		id,
		name,
		registerFieldControl,
		value
	]);
}
//#endregion
export { useFormContext as n, useRegisterFieldControl as t };

//# sourceMappingURL=useRegisterFieldControl-C5AJ3gZU.js.map