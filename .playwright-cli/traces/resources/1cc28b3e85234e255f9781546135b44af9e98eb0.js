import { n as __exportAll } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { a as DialogTitle, c as DialogDescription, d as useRenderDialogRoot, f as DialogStore, i as DialogTrigger, l as DialogClose, o as DialogPortal, r as DialogViewport, s as DialogPopup, t as DialogHandle, u as DialogBackdrop } from "/node_modules/.vite/deps/DialogHandle-zu-nxaE0.js?v=0cbe1635";
//#region node_modules/@base-ui/react/alert-dialog/root/AlertDialogRoot.mjs
/**
* Groups all parts of the alert dialog.
* Doesn't render its own HTML element.
*
* Documentation: [Base UI Alert Dialog](https://base-ui.com/react/components/alert-dialog)
*/
function AlertDialogRoot(props) {
	return useRenderDialogRoot(props, "alert-dialog");
}
//#endregion
//#region node_modules/@base-ui/react/alert-dialog/trigger/AlertDialogTrigger.mjs
/**
* A button that opens the alert dialog.
* Renders a `<button>` element.
*
* Documentation: [Base UI Alert Dialog](https://base-ui.com/react/components/alert-dialog)
*/
var AlertDialogTrigger = DialogTrigger;
//#endregion
//#region node_modules/@base-ui/react/alert-dialog/handle.mjs
var alertDialogState = {
	modal: true,
	disablePointerDismissal: true,
	role: "alertdialog"
};
/**
* A handle to control an Alert Dialog imperatively and to associate detached triggers with it.
*/
var AlertDialogHandle = class extends DialogHandle {
	constructor(store) {
		const alertDialogStore = store ?? new DialogStore(alertDialogState);
		super(alertDialogStore);
		if (store) this.store.update(alertDialogState);
	}
};
/**
* Creates a new handle to connect an AlertDialog.Root with detached AlertDialog.Trigger components.
*/
function createAlertDialogHandle() {
	return new AlertDialogHandle();
}
//#endregion
//#region node_modules/@base-ui/react/alert-dialog/index.parts.mjs
var index_parts_exports = /* @__PURE__ */ __exportAll({
	Backdrop: () => DialogBackdrop,
	Close: () => DialogClose,
	Description: () => DialogDescription,
	Handle: () => AlertDialogHandle,
	Popup: () => DialogPopup,
	Portal: () => DialogPortal,
	Root: () => AlertDialogRoot,
	Title: () => DialogTitle,
	Trigger: () => AlertDialogTrigger,
	Viewport: () => DialogViewport,
	createHandle: () => createAlertDialogHandle
});
//#endregion
export { index_parts_exports as AlertDialog };

//# sourceMappingURL=@base-ui_react_alert-dialog.js.map