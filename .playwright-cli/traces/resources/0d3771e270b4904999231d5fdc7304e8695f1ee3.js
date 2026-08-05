import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
//#region node_modules/@base-ui/react/internals/composite/list/CompositeListContext.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var CompositeListContext = /*#__PURE__*/ import_react.createContext({
	register: () => {},
	unregister: () => {},
	subscribeMapChange: () => {
		return () => {};
	},
	elementsRef: { current: [] },
	nextIndexRef: { current: 0 }
});
CompositeListContext.displayName = "CompositeListContext";
function useCompositeListContext() {
	return import_react.useContext(CompositeListContext);
}
//#endregion
export { useCompositeListContext as n, CompositeListContext as t };

//# sourceMappingURL=CompositeListContext-BUiSA8_D.js.map