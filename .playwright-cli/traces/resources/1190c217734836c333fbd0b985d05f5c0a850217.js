import { i as __toESM, n as __exportAll } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { t as require_jsx_runtime } from "/node_modules/.vite/deps/react_jsx-runtime.js?v=1c84469f";
import { f as NOOP, m as useIsoLayoutEffect, s as useStableCallback, t as useRenderElement } from "/node_modules/.vite/deps/useRenderElement-HJNiGbNx.js?v=0cbe1635";
import { a as useTransitionStatus, i as transitionStatusMapping, t as useOpenChangeComplete } from "/node_modules/.vite/deps/useOpenChangeComplete-CirMSOsA.js?v=0cbe1635";
import { n as useTimeout } from "/node_modules/.vite/deps/useTimeout-CAvz3sip.js?v=0cbe1635";
//#region node_modules/@base-ui/react/avatar/root/AvatarRootContext.mjs
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var AvatarRootContext = /*#__PURE__*/ import_react.createContext(void 0);
AvatarRootContext.displayName = "AvatarRootContext";
function useAvatarRootContext() {
	const context = import_react.useContext(AvatarRootContext);
	if (context === void 0) throw new Error("Base UI: AvatarRootContext is missing. Avatar parts must be placed within <Avatar.Root>.");
	return context;
}
//#endregion
//#region node_modules/@base-ui/react/avatar/root/stateAttributesMapping.mjs
var avatarStateAttributesMapping = { imageLoadingStatus: () => null };
//#endregion
//#region node_modules/@base-ui/react/avatar/root/AvatarRoot.mjs
var import_jsx_runtime = require_jsx_runtime();
var AvatarRoot = /*#__PURE__*/ import_react.forwardRef(function AvatarRoot(componentProps, forwardedRef) {
	const { className, render, style, ...elementProps } = componentProps;
	const [imageLoadingStatus, setImageLoadingStatus] = import_react.useState("idle");
	const state = { imageLoadingStatus };
	const contextValue = import_react.useMemo(() => ({
		imageLoadingStatus,
		setImageLoadingStatus
	}), [imageLoadingStatus, setImageLoadingStatus]);
	const element = useRenderElement("span", componentProps, {
		state,
		ref: forwardedRef,
		props: elementProps,
		stateAttributesMapping: avatarStateAttributesMapping
	});
	return /*#__PURE__*/ (0, import_jsx_runtime.jsx)(AvatarRootContext.Provider, {
		value: contextValue,
		children: element
	});
});
AvatarRoot.displayName = "AvatarRoot";
//#endregion
//#region node_modules/@base-ui/react/avatar/image/useImageLoadingStatus.mjs
function useImageLoadingStatus(src, { referrerPolicy, crossOrigin, sizes, srcSet }) {
	const [loadingStatus, setLoadingStatus] = import_react.useState("idle");
	useIsoLayoutEffect(() => {
		if (!src && !srcSet) {
			setLoadingStatus("error");
			return NOOP;
		}
		let isMounted = true;
		const image = new window.Image();
		const updateStatus = (status) => () => {
			if (!isMounted) return;
			setLoadingStatus(status);
		};
		setLoadingStatus("loading");
		image.onload = updateStatus("loaded");
		image.onerror = updateStatus("error");
		if (referrerPolicy) image.referrerPolicy = referrerPolicy;
		image.crossOrigin = crossOrigin ?? null;
		if (sizes) image.sizes = sizes;
		if (srcSet) image.srcset = srcSet;
		if (src) image.src = src;
		if (image.complete) setLoadingStatus(image.naturalWidth > 0 ? "loaded" : "error");
		return () => {
			isMounted = false;
		};
	}, [
		src,
		srcSet,
		sizes,
		crossOrigin,
		referrerPolicy
	]);
	return loadingStatus;
}
//#endregion
//#region node_modules/@base-ui/react/avatar/image/AvatarImage.mjs
var stateAttributesMapping = {
	...avatarStateAttributesMapping,
	...transitionStatusMapping
};
/**
* The image to be displayed in the avatar.
* Renders an `<img>` element.
*
* Documentation: [Base UI Avatar](https://base-ui.com/react/components/avatar)
*/
var AvatarImage = /*#__PURE__*/ import_react.forwardRef(function AvatarImage(componentProps, forwardedRef) {
	const { className, render, onLoadingStatusChange: onLoadingStatusChangeProp, style, ...elementProps } = componentProps;
	const { setImageLoadingStatus } = useAvatarRootContext();
	const imageLoadingStatus = useImageLoadingStatus(elementProps.src, elementProps);
	const isVisible = imageLoadingStatus === "loaded";
	const { mounted, transitionStatus, setMounted } = useTransitionStatus(isVisible);
	const imageRef = import_react.useRef(null);
	const handleLoadingStatusChange = useStableCallback((status) => {
		onLoadingStatusChangeProp?.(status);
		setImageLoadingStatus(status);
	});
	useIsoLayoutEffect(() => {
		if (imageLoadingStatus !== "idle") handleLoadingStatusChange(imageLoadingStatus);
	}, [imageLoadingStatus, handleLoadingStatusChange]);
	useIsoLayoutEffect(() => {
		return () => setImageLoadingStatus("idle");
	}, [setImageLoadingStatus]);
	useOpenChangeComplete({
		open: isVisible,
		ref: imageRef,
		onComplete() {
			if (!isVisible) setMounted(false);
		}
	});
	const element = useRenderElement("img", componentProps, {
		state: {
			imageLoadingStatus,
			transitionStatus
		},
		ref: [forwardedRef, imageRef],
		props: elementProps,
		stateAttributesMapping,
		enabled: mounted
	});
	if (!mounted) return null;
	return element;
});
AvatarImage.displayName = "AvatarImage";
//#endregion
//#region node_modules/@base-ui/react/avatar/fallback/AvatarFallback.mjs
/**
* Rendered when the image fails to load or when no image is provided.
* Renders a `<span>` element.
*
* Documentation: [Base UI Avatar](https://base-ui.com/react/components/avatar)
*/
var AvatarFallback = /*#__PURE__*/ import_react.forwardRef(function AvatarFallback(componentProps, forwardedRef) {
	const { className, render, delay, style, ...elementProps } = componentProps;
	const { imageLoadingStatus } = useAvatarRootContext();
	const [delayPassed, setDelayPassed] = import_react.useState(delay === void 0);
	const timeout = useTimeout();
	import_react.useEffect(() => {
		if (delay !== void 0) timeout.start(delay, () => setDelayPassed(true));
		else setDelayPassed(true);
		return timeout.clear;
	}, [timeout, delay]);
	return useRenderElement("span", componentProps, {
		state: { imageLoadingStatus },
		ref: forwardedRef,
		props: elementProps,
		stateAttributesMapping: avatarStateAttributesMapping,
		enabled: imageLoadingStatus !== "loaded" && (delay === void 0 || delayPassed)
	});
});
AvatarFallback.displayName = "AvatarFallback";
//#endregion
//#region node_modules/@base-ui/react/avatar/index.parts.mjs
var index_parts_exports = /* @__PURE__ */ __exportAll({
	Fallback: () => AvatarFallback,
	Image: () => AvatarImage,
	Root: () => AvatarRoot
});
//#endregion
export { index_parts_exports as Avatar };

//# sourceMappingURL=@base-ui_react_avatar.js.map