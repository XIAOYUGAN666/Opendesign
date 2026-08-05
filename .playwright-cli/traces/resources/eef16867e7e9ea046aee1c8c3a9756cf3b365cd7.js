import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { m as useIsoLayoutEffect, s as useStableCallback } from "/node_modules/.vite/deps/useRenderElement-HJNiGbNx.js?v=0cbe1635";
//#region node_modules/@base-ui/react/internals/useValueChanged.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
function useValueChanged(value, onChange) {
	const valueRef = import_react.useRef(value);
	const onChangeCallback = useStableCallback(onChange);
	useIsoLayoutEffect(() => {
		if (valueRef.current === value) return;
		onChangeCallback(valueRef.current);
	}, [value, onChangeCallback]);
	useIsoLayoutEffect(() => {
		valueRef.current = value;
	}, [value]);
}
//#endregion
export { useValueChanged as t };

//# sourceMappingURL=useValueChanged-ldZ2SmZB.js.map