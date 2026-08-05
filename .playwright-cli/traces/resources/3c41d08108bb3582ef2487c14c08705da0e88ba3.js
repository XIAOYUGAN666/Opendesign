import { n as __name } from "/node_modules/.vite/deps/chunk-Y2CYZVJY-CrOJDJJy.js?v=0cbe1635";
import { B as select_default } from "/node_modules/.vite/deps/src-BDCGt4H_.js?v=0cbe1635";
import { x as getConfig2 } from "/node_modules/.vite/deps/chunk-WYO6CB5R-DPb0uMoD.js?v=0cbe1635";
//#region node_modules/mermaid/dist/chunks/mermaid.core/chunk-VAUOI2AC.mjs
var selectSvgElement = /* @__PURE__ */ __name((id) => {
	const { securityLevel } = getConfig2();
	let root = select_default("body");
	if (securityLevel === "sandbox") root = select_default((select_default(`#i${id}`).node()?.contentDocument ?? document).body);
	return root.select(`#${id}`);
}, "selectSvgElement");
//#endregion
export { selectSvgElement as t };

//# sourceMappingURL=chunk-VAUOI2AC-I1yCryK1.js.map