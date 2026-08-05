import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import "/node_modules/.vite/deps/useRenderElement-HJNiGbNx.js?v=0cbe1635";
//#region node_modules/@base-ui/react/toolbar/root/ToolbarRootContext.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var ToolbarRootContext = /*#__PURE__*/ import_react.createContext(void 0);
ToolbarRootContext.displayName = "ToolbarRootContext";
function useToolbarRootContext(optional) {
	const context = import_react.useContext(ToolbarRootContext);
	if (context === void 0 && !optional) throw new Error("Base UI: ToolbarRootContext is missing. Toolbar parts must be placed within <Toolbar.Root>.");
	return context;
}
//#endregion
export { useToolbarRootContext as t };

//# sourceMappingURL=ToolbarRootContext-CVIqFuC7.js.map