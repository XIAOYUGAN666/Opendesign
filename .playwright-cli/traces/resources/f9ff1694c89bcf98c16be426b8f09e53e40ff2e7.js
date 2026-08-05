import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import "/node_modules/.vite/deps/useRenderElement-HJNiGbNx.js?v=0cbe1635";
//#region node_modules/@base-ui/react/toggle-group/ToggleGroupContext.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var ToggleGroupContext = /*#__PURE__*/ import_react.createContext(void 0);
ToggleGroupContext.displayName = "ToggleGroupContext";
function useToggleGroupContext(optional = true) {
	const context = import_react.useContext(ToggleGroupContext);
	if (context === void 0 && !optional) throw new Error("Base UI: ToggleGroupContext is missing. ToggleGroup parts must be placed within <ToggleGroup>.");
	return context;
}
//#endregion
export { useToggleGroupContext as n, ToggleGroupContext as t };

//# sourceMappingURL=ToggleGroupContext-C-nS5GNQ.js.map