import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { t as require_react_dom } from "/node_modules/.vite/deps/react-dom.js?v=1c84469f";
import { J as getNextTabbable, Q as isOutsideEvent, X as getTabbableAfterElement, Z as getTabbableBeforeElement } from "/node_modules/.vite/deps/inertValue-VdxCbZs-.js?v=0cbe1635";
import { t as ownerDocument } from "/node_modules/.vite/deps/owner-BDq0SB0M.js?v=0cbe1635";
import { m as useIsoLayoutEffect } from "/node_modules/.vite/deps/useRenderElement-HJNiGbNx.js?v=0cbe1635";
import { s as useScrollLock } from "/node_modules/.vite/deps/useOpenInteractionType-CUY7ZXEP.js?v=0cbe1635";
import { n as contains } from "/node_modules/.vite/deps/shadowDom-J5WGUSiN.js?v=0cbe1635";
import { o as focusOut, t as createChangeEventDetails } from "/node_modules/.vite/deps/createBaseUIEventDetails-BjEH7_R7.js?v=0cbe1635";
//#region node_modules/@base-ui/react/utils/useAnchoredPopupScrollLock.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var VIEWPORT_WIDTH_TOLERANCE_PX = 20;
/**
* Manages scroll lock for anchored popups. For non-touch opens, scroll lock is applied when
* enabled. For touch opens, scroll lock is applied only when the positioner width is effectively
* viewport-sized.
*/
function useAnchoredPopupScrollLock(enabled, touchOpen, positionerElement, referenceElement) {
	const [touchOpenShouldLockScroll, setTouchOpenShouldLockScroll] = import_react.useState(false);
	useIsoLayoutEffect(() => {
		if (!enabled || !touchOpen || positionerElement == null) {
			setTouchOpenShouldLockScroll(false);
			return;
		}
		const viewportWidth = ownerDocument(positionerElement).documentElement.clientWidth;
		const popupWidth = positionerElement.offsetWidth;
		setTouchOpenShouldLockScroll(viewportWidth > 0 && popupWidth > 0 && popupWidth >= viewportWidth - VIEWPORT_WIDTH_TOLERANCE_PX);
	}, [
		enabled,
		touchOpen,
		positionerElement
	]);
	useScrollLock(enabled && (!touchOpen || touchOpenShouldLockScroll), referenceElement);
}
//#endregion
//#region node_modules/@base-ui/react/utils/popups/useTriggerFocusGuards.mjs
var import_react_dom = /* @__PURE__ */ __toESM(require_react_dom(), 1);
/**
* Minimal store interface required by the focus guard hook.
* Both PopoverStore and MenuStore satisfy this interface.
*/
/**
* Provides focus guard handlers for popup triggers (Popover, Menu).
*
* When the popup is open, invisible focus guard elements are placed before and after
* the trigger. These handlers close the popup and move focus to the appropriate
* tabbable element when the guards receive focus (i.e. when the user tabs out).
*/
function useTriggerFocusGuards(store, triggerElementRef) {
	const preFocusGuardRef = import_react.useRef(null);
	function handlePreFocusGuardFocus(event) {
		import_react_dom.flushSync(() => {
			store.setOpen(false, createChangeEventDetails(focusOut, event.nativeEvent, event.currentTarget));
		});
		getTabbableBeforeElement(preFocusGuardRef.current)?.focus();
	}
	function handleFocusTargetFocus(event) {
		const positionerElement = store.select("positionerElement");
		if (positionerElement && isOutsideEvent(event, positionerElement)) store.context.beforeContentFocusGuardRef.current?.focus();
		else {
			import_react_dom.flushSync(() => {
				store.setOpen(false, createChangeEventDetails(focusOut, event.nativeEvent, event.currentTarget));
			});
			let nextTabbable = getTabbableAfterElement(store.context.triggerFocusTargetRef.current || triggerElementRef.current);
			while (nextTabbable !== null && contains(positionerElement, nextTabbable)) {
				const prevTabbable = nextTabbable;
				nextTabbable = getNextTabbable(nextTabbable);
				if (nextTabbable === prevTabbable) break;
			}
			nextTabbable?.focus();
		}
	}
	return {
		preFocusGuardRef,
		handlePreFocusGuardFocus,
		handleFocusTargetFocus
	};
}
//#endregion
export { useAnchoredPopupScrollLock as n, useTriggerFocusGuards as t };

//# sourceMappingURL=useTriggerFocusGuards-B0G5lA4W.js.map