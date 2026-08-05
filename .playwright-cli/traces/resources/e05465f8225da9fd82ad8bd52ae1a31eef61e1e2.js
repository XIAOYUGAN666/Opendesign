import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import "/node_modules/.vite/deps/useRenderElement-HJNiGbNx.js?v=0cbe1635";
//#region node_modules/@base-ui/react/internals/composite/root/CompositeRootContext.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var CompositeRootContext = /*#__PURE__*/ import_react.createContext(void 0);
CompositeRootContext.displayName = "CompositeRootContext";
function useCompositeRootContext(optional = false) {
	const context = import_react.useContext(CompositeRootContext);
	if (context === void 0 && !optional) throw new Error("Base UI: CompositeRootContext is missing. Composite parts must be placed within <Composite.Root>.");
	return context;
}
//#endregion
export { useCompositeRootContext as n, CompositeRootContext as t };

//# sourceMappingURL=CompositeRootContext-Cduha8_9.js.map