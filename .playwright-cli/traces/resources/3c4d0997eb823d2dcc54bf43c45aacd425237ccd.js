import { i as __toESM, n as __exportAll } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { a as DialogTitle, c as DialogDescription, d as useRenderDialogRoot, i as DialogTrigger, l as DialogClose, n as createDialogHandle, o as DialogPortal, p as IsDrawerContext, r as DialogViewport, s as DialogPopup, t as DialogHandle, u as DialogBackdrop } from "/node_modules/.vite/deps/DialogHandle-zu-nxaE0.js?v=0cbe1635";
//#region node_modules/@base-ui/react/dialog/root/DialogRoot.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
/**
* Groups all parts of the dialog.
* Doesn't render its own HTML element.
*
* Documentation: [Base UI Dialog](https://base-ui.com/react/components/dialog)
*/
function DialogRoot(props) {
	return useRenderDialogRoot(props, import_react.useContext(IsDrawerContext) ? "drawer" : "dialog");
}
//#endregion
//#region node_modules/@base-ui/react/dialog/index.parts.mjs
var index_parts_exports = /* @__PURE__ */ __exportAll({
	Backdrop: () => DialogBackdrop,
	Close: () => DialogClose,
	Description: () => DialogDescription,
	Handle: () => DialogHandle,
	Popup: () => DialogPopup,
	Portal: () => DialogPortal,
	Root: () => DialogRoot,
	Title: () => DialogTitle,
	Trigger: () => DialogTrigger,
	Viewport: () => DialogViewport,
	createHandle: () => createDialogHandle
});
//#endregion
export { index_parts_exports as Dialog };

//# sourceMappingURL=@base-ui_react_dialog.js.map