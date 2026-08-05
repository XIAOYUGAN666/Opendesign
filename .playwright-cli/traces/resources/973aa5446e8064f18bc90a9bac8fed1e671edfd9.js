import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
//#region node_modules/@base-ui/react/internals/direction-context/DirectionContext.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
/**
* @internal
*/
var DirectionContext = /*#__PURE__*/ import_react.createContext(void 0);
DirectionContext.displayName = "DirectionContext";
function useDirection() {
	return import_react.useContext(DirectionContext)?.direction ?? "ltr";
}
//#endregion
export { useDirection as t };

//# sourceMappingURL=DirectionContext-DWtLDL69.js.map