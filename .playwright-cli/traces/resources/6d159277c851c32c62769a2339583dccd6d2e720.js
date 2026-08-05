import { createHotContext as __vite__createHotContext } from "/@vite/client";import.meta.hot = __vite__createHotContext("/src/components/assistant-ui/dot-matrix.tsx");const _jsxDEV = __vite__cjsImport1_react_jsxDevRuntime["jsxDEV"];import { cn } from "/src/lib/utils.ts";
var _jsxFileName = "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/dot-matrix.tsx";
import __vite__cjsImport1_react_jsxDevRuntime from "/node_modules/.vite/deps/react_jsx-dev-runtime.js?v=1c84469f";
const GRID = 5;
const CENTER = (GRID - 1) / 2;
const DOT_INDEXES = Array.from({ length: GRID * GRID }, (_, i) => i);
/* Deterministic bit-mixing hash so server and client render identical markup; takes a range in milliseconds and returns seconds. A plain (i * prime) % range correlates indexes a grid-stride apart and renders as column-synchronized waves instead of a twinkle. */
const hash = (n, salt, range) => {
	let h = Math.imul(n, 374761393) + Math.imul(salt, 668265263) >>> 0;
	h = Math.imul(h ^ h >>> 13, 1274126177) >>> 0;
	return (h ^ h >>> 16) % range / 1e3;
};
const glyph = (dots) => new Set(dots.map(([row, col]) => row * GRID + col));
const CHECK = glyph([
	[1, 4],
	[2, 3],
	[3, 0],
	[3, 2],
	[4, 1]
]);
const CROSS = glyph([
	[0, 0],
	[0, 4],
	[1, 1],
	[1, 3],
	[2, 2],
	[3, 1],
	[3, 3],
	[4, 0],
	[4, 4]
]);
const BANG = glyph([
	[0, 2],
	[1, 2],
	[2, 2],
	[4, 2]
]);
const INFO = glyph([
	[0, 2],
	[2, 2],
	[3, 2],
	[4, 2]
]);
const PAUSE = glyph([
	[1, 1],
	[2, 1],
	[3, 1],
	[1, 3],
	[2, 3],
	[3, 3]
]);
const STOP = glyph([
	[1, 1],
	[1, 2],
	[1, 3],
	[2, 1],
	[2, 2],
	[2, 3],
	[3, 1],
	[3, 2],
	[3, 3]
]);
const RECORD = glyph([
	[1, 2],
	[2, 1],
	[2, 2],
	[2, 3],
	[3, 2]
]);
const ELLIPSIS = glyph([
	[2, 0],
	[2, 2],
	[2, 4]
]);
const STATES = {
	idle: {
		color: "text-muted-foreground",
		base: .3
	},
	loading: { blink: (i) => ({
		duration: .9 + hash(i, 2, 700),
		delay: -hash(i, 1, 1200),
		lo: .15
	}) },
	thinking: { blink: (_i, row, col) => ({
		duration: 1.2,
		delay: -(row + col) * .09,
		lo: .2
	}) },
	streaming: { blink: (_i, row, col) => ({
		duration: .9,
		delay: -(row * .12 + hash(col, 3, 900)),
		lo: .15
	}) },
	searching: { blink: (_i, _row, col) => ({
		duration: 1.1,
		delay: -col * .12,
		lo: .2
	}) },
	syncing: { blink: (_i, row, col) => {
		const turn = (Math.atan2(row - CENTER, col - CENTER) + Math.PI) / (2 * Math.PI);
		return {
			duration: 1.3,
			delay: -turn * 1.3,
			lo: .2
		};
	} },
	connecting: { blink: (_i, row, col) => ({
		duration: 1.4,
		delay: -Math.max(Math.abs(row - CENTER), Math.abs(col - CENTER)) * .18,
		lo: .15
	}) },
	waiting: {
		glyph: ELLIPSIS,
		blink: (_i, _row, col) => ({
			duration: 1.2,
			delay: -col * .09,
			lo: .2
		})
	},
	uploading: { blink: (_i, row) => ({
		duration: 1,
		delay: -(GRID - 1 - row) * .12,
		lo: .2
	}) },
	downloading: { blink: (_i, row) => ({
		duration: 1,
		delay: -row * .12,
		lo: .2
	}) },
	listening: { blink: (_i, _row, col) => ({
		duration: .7 + hash(col, 4, 500),
		delay: -hash(col, 5, 900),
		lo: .25
	}) },
	speaking: { blink: (_i, _row, col) => ({
		duration: .4 + hash(col, 6, 350),
		delay: -hash(col, 7, 700),
		lo: .2
	}) },
	recording: {
		color: "text-red-500",
		glyph: RECORD,
		dim: .12,
		blink: () => ({
			duration: 1.4,
			delay: 0,
			lo: .3
		})
	},
	success: {
		color: "text-emerald-500",
		glyph: CHECK
	},
	error: {
		color: "text-red-500",
		glyph: CROSS,
		blink: () => ({
			duration: 1.1,
			delay: 0,
			lo: .4
		})
	},
	warning: {
		color: "text-amber-500",
		glyph: BANG,
		blink: () => ({
			duration: 1.6,
			delay: 0,
			lo: .45
		})
	},
	info: {
		color: "text-blue-500",
		glyph: INFO
	},
	paused: {
		color: "text-muted-foreground",
		glyph: PAUSE
	},
	stopped: {
		color: "text-muted-foreground",
		glyph: STOP
	},
	offline: {
		color: "text-muted-foreground",
		base: .15
	}
};
const dotMatrixStates = Object.keys(STATES);
/* The blink animation runs on every dot in every state (static states set hi = lo) and the registered hi/lo custom properties carry a transition, because removing or adding an animation never triggers a CSS transition on the animated property itself; transitioning the amplitude bounds is what makes state changes cross-fade. */
const DOT_MATRIX_CSS = "@property --aui-dot-matrix-hi{syntax:\"<number>\";inherits:false;initial-value:1}@property --aui-dot-matrix-lo{syntax:\"<number>\";inherits:false;initial-value:0.15}@keyframes aui-dot-matrix-blink{0%,100%{opacity:var(--aui-dot-matrix-hi,1)}50%{opacity:var(--aui-dot-matrix-lo,0.15)}}";
/**
* Tiny 5x5 dot-matrix status indicator with 20 built-in states. Dots inherit the text color and animate in state-specific patterns: twinkle, waves, ripples, sweeps, equalizer columns, and check/cross/bang glyphs. State changes cross-fade per dot.
*
* ```tsx
* <DotMatrix state={isRunning ? "loading" : "success"} />
* ```
*/
function DotMatrix({ className, state = "loading", label, ...props }) {
	const config = STATES[state];
	return /* @__PURE__ */ _jsxDEV("span", {
		"data-slot": "dot-matrix",
		"data-state": state,
		role: "status",
		className: cn("inline-block size-4 shrink-0", config.color, className),
		...props,
		children: [
			/* @__PURE__ */ _jsxDEV("span", {
				className: "sr-only",
				children: label ?? state
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 225,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("style", {
				href: "aui-dot-matrix",
				precedence: "low",
				children: DOT_MATRIX_CSS
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 227,
				columnNumber: 7
			}, this),
			/* @__PURE__ */ _jsxDEV("svg", {
				"aria-hidden": true,
				viewBox: "0 0 20 20",
				fill: "currentColor",
				className: "size-full",
				children: DOT_INDEXES.map((i) => {
					const row = Math.floor(i / GRID);
					const col = i % GRID;
					const on = !config.glyph || config.glyph.has(i);
					const hi = on ? config.base ?? 1 : config.dim ?? .15;
					const blink = on ? config.blink?.(i, row, col) : undefined;
					return /* @__PURE__ */ _jsxDEV("circle", {
						"data-slot": "dot-matrix-dot",
						cx: 2 + col * 4,
						cy: 2 + row * 4,
						r: 1.3,
						className: "[transition-property:--aui-dot-matrix-hi,--aui-dot-matrix-lo,opacity] duration-300 [animation-iteration-count:infinite] [animation-name:aui-dot-matrix-blink] [animation-timing-function:ease-in-out] motion-reduce:[animation-name:none]",
						style: {
							opacity: hi,
							animationDuration: `${blink?.duration ?? 1}s`,
							animationDelay: `${blink?.delay ?? 0}s`,
							"--aui-dot-matrix-hi": hi,
							"--aui-dot-matrix-lo": blink?.lo ?? hi
						}
					}, i, false, {
						fileName: _jsxFileName,
						lineNumber: 243,
						columnNumber: 13
					}, this);
				})
			}, void 0, false, {
				fileName: _jsxFileName,
				lineNumber: 230,
				columnNumber: 7
			}, this)
		]
	}, void 0, true, {
		fileName: _jsxFileName,
		lineNumber: 218,
		columnNumber: 5
	}, this);
}
_c = DotMatrix;
export { DotMatrix, dotMatrixStates };
var _c;
$RefreshReg$(_c, "DotMatrix");
import * as RefreshRuntime from "/@react-refresh";
const inWebWorker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
import * as __vite_react_currentExports from "/src/components/assistant-ui/dot-matrix.tsx";
if (import.meta.hot && !inWebWorker) {
  if (!window.$RefreshReg$) {
    throw new Error(
      "@vitejs/plugin-react can't detect preamble. Something is wrong."
    );
  }

  const currentExports = __vite_react_currentExports;
  queueMicrotask(() => {
    RefreshRuntime.registerExportsForReactRefresh("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/dot-matrix.tsx", currentExports);
    import.meta.hot.accept((nextExports) => {
      if (!nextExports) return;
      const invalidateMessage = RefreshRuntime.validateRefreshBoundaryAndEnqueueUpdate("D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/dot-matrix.tsx", currentExports, nextExports);
      if (invalidateMessage) import.meta.hot.invalidate(invalidateMessage);
    });
  });
}
function $RefreshReg$(type, id) { return RefreshRuntime.register(type, "D:/AI/Opendesign/apps/desktop-host/src/components/assistant-ui/dot-matrix.tsx" + ' ' + id); }
function $RefreshSig$() { return RefreshRuntime.createSignatureFunctionForTransform(); }

//# sourceMappingURL=data:application/json;base64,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QWlCLFlBQVc7Y0FDckM7R0FDSTs7Ozs7R0FDUCx3QkFBQyxPQUFEO0lBQ0U7SUFDQSxTQUFRO0lBQ1IsTUFBSztJQUNMLFdBQVU7Y0FFVCxZQUFZLEtBQUssTUFBTTtLQUN0QixNQUFNLE1BQU0sS0FBSyxNQUFNLElBQUksSUFBSTtLQUMvQixNQUFNLE1BQU0sSUFBSTtLQUNoQixNQUFNLEtBQUssQ0FBQyxPQUFPLFNBQVMsT0FBTyxNQUFNLElBQUksQ0FBQztLQUM5QyxNQUFNLEtBQUssS0FBTSxPQUFPLFFBQVEsSUFBTSxPQUFPLE9BQU87S0FDcEQsTUFBTSxRQUFRLEtBQUssT0FBTyxRQUFRLEdBQUcsS0FBSyxHQUFHLElBQUk7S0FDakQsT0FDRSx3QkFBQyxVQUFEO01BRUUsYUFBVTtNQUNWLElBQUksSUFBSSxNQUFNO01BQ2QsSUFBSSxJQUFJLE1BQU07TUFDZCxHQUFHO01BQ0gsV0FBVTtNQUNWLE9BQ0U7T0FDRSxTQUFTO09BQ1QsbUJBQW1CLEdBQUcsT0FBTyxZQUFZLEVBQUU7T0FDM0MsZ0JBQWdCLEdBQUcsT0FBTyxTQUFTLEVBQUU7T0FDckMsdUJBQXVCO09BQ3ZCLHVCQUF1QixPQUFPLE1BQU07TUFDdEM7S0FFSCxHQWZNOzs7O1lBZU47SUFFTCxDQUFDO0dBQ0U7Ozs7O0VBQ0Q7Ozs7OztBQUVWOztBQUVBLFNBQVMsV0FBVyIsIm5hbWVzIjpbXSwic291cmNlcyI6WyJkb3QtbWF0cml4LnRzeCJdLCJ2ZXJzaW9uIjozLCJzb3VyY2VzQ29udGVudCI6WyJpbXBvcnQgdHlwZSB7IENvbXBvbmVudFByb3BzLCBDU1NQcm9wZXJ0aWVzIH0gZnJvbSBcInJlYWN0XCI7XG5pbXBvcnQgeyBjbiB9IGZyb20gXCJAL2xpYi91dGlsc1wiO1xuXG5jb25zdCBHUklEID0gNTtcbmNvbnN0IENFTlRFUiA9IChHUklEIC0gMSkgLyAyO1xuY29uc3QgRE9UX0lOREVYRVMgPSBBcnJheS5mcm9tKHsgbGVuZ3RoOiBHUklEICogR1JJRCB9LCAoXywgaSkgPT4gaSk7XG5cbi8qIERldGVybWluaXN0aWMgYml0LW1peGluZyBoYXNoIHNvIHNlcnZlciBhbmQgY2xpZW50IHJlbmRlciBpZGVudGljYWwgbWFya3VwOyB0YWtlcyBhIHJhbmdlIGluIG1pbGxpc2Vjb25kcyBhbmQgcmV0dXJucyBzZWNvbmRzLiBBIHBsYWluIChpICogcHJpbWUpICUgcmFuZ2UgY29ycmVsYXRlcyBpbmRleGVzIGEgZ3JpZC1zdHJpZGUgYXBhcnQgYW5kIHJlbmRlcnMgYXMgY29sdW1uLXN5bmNocm9uaXplZCB3YXZlcyBpbnN0ZWFkIG9mIGEgdHdpbmtsZS4gKi9cbmNvbnN0IGhhc2ggPSAobjogbnVtYmVyLCBzYWx0OiBudW1iZXIsIHJhbmdlOiBudW1iZXIpID0+IHtcbiAgbGV0IGggPSAoTWF0aC5pbXVsKG4sIDM3NDc2MTM5MykgKyBNYXRoLmltdWwoc2FsdCwgNjY4MjY1MjYzKSkgPj4+IDA7XG4gIGggPSBNYXRoLmltdWwoaCBeIChoID4+PiAxMyksIDEyNzQxMjYxNzcpID4+PiAwO1xuICByZXR1cm4gKChoIF4gKGggPj4+IDE2KSkgJSByYW5nZSkgLyAxMDAwO1xufTtcblxuY29uc3QgZ2x5cGggPSAoZG90czogW251bWJlciwgbnVtYmVyXVtdKSA9PlxuICBuZXcgU2V0KGRvdHMubWFwKChbcm93LCBjb2xdKSA9PiByb3cgKiBHUklEICsgY29sKSk7XG5cbmNvbnN0IENIRUNLID0gZ2x5cGgoW1xuICBbMSwgNF0sXG4gIFsyLCAzXSxcbiAgWzMsIDBdLFxuICBbMywgMl0sXG4gIFs0LCAxXSxcbl0pO1xuY29uc3QgQ1JPU1MgPSBnbHlwaChbXG4gIFswLCAwXSxcbiAgWzAsIDRdLFxuICBbMSwgMV0sXG4gIFsxLCAzXSxcbiAgWzIsIDJdLFxuICBbMywgMV0sXG4gIFszLCAzXSxcbiAgWzQsIDBdLFxuICBbNCwgNF0sXG5dKTtcbmNvbnN0IEJBTkcgPSBnbHlwaChbXG4gIFswLCAyXSxcbiAgWzEsIDJdLFxuICBbMiwgMl0sXG4gIFs0LCAyXSxcbl0pO1xuY29uc3QgSU5GTyA9IGdseXBoKFtcbiAgWzAsIDJdLFxuICBbMiwgMl0sXG4gIFszLCAyXSxcbiAgWzQsIDJdLFxuXSk7XG5jb25zdCBQQVVTRSA9IGdseXBoKFtcbiAgWzEsIDFdLFxuICBbMiwgMV0sXG4gIFszLCAxXSxcbiAgWzEsIDNdLFxuICBbMiwgM10sXG4gIFszLCAzXSxcbl0pO1xuY29uc3QgU1RPUCA9IGdseXBoKFtcbiAgWzEsIDFdLFxuICBbMSwgMl0sXG4gIFsxLCAzXSxcbiAgWzIsIDFdLFxuICBbMiwgMl0sXG4gIFsyLCAzXSxcbiAgWzMsIDFdLFxuICBbMywgMl0sXG4gIFszLCAzXSxcbl0pO1xuY29uc3QgUkVDT1JEID0gZ2x5cGgoW1xuICBbMSwgMl0sXG4gIFsyLCAxXSxcbiAgWzIsIDJdLFxuICBbMiwgM10sXG4gIFszLCAyXSxcbl0pO1xuY29uc3QgRUxMSVBTSVMgPSBnbHlwaChbXG4gIFsyLCAwXSxcbiAgWzIsIDJdLFxuICBbMiwgNF0sXG5dKTtcblxudHlwZSBCbGluayA9IHsgZHVyYXRpb246IG51bWJlcjsgZGVsYXk6IG51bWJlcjsgbG86IG51bWJlciB9O1xuXG50eXBlIFN0YXRlQ29uZmlnID0ge1xuICAvKiogVGV4dCBjb2xvciBjbGFzczsgZG90cyBpbmhlcml0IHRoZSBzdXJyb3VuZGluZyBjb2xvciB3aGVuIG9taXR0ZWQuICovXG4gIGNvbG9yPzogc3RyaW5nO1xuICAvKiogRG90cyB0aGF0IHJlbmRlciBhdCBmdWxsIG9wYWNpdHk7IGFsbCBvdGhlcnMgcmVzdCBhdCBgZGltYC4gT21pdCBmb3IgdGhlIGZ1bGwgZ3JpZC4gKi9cbiAgZ2x5cGg/OiBTZXQ8bnVtYmVyPjtcbiAgLyoqIFJlc3Rpbmcgb3BhY2l0eSBvZiBvbiBkb3RzLiAqL1xuICBiYXNlPzogbnVtYmVyO1xuICAvKiogUmVzdGluZyBvcGFjaXR5IG9mIG9mZiBkb3RzIHdoZW4gYSBnbHlwaCBpcyBzZXQuICovXG4gIGRpbT86IG51bWJlcjtcbiAgLyoqIEJsaW5rIHBhcmFtZXRlcnMgcGVyIG9uIGRvdCwga2V5ZWQgYnkgaW5kZXggYW5kIGdyaWQgcG9zaXRpb24uICovXG4gIGJsaW5rPzogKGk6IG51bWJlciwgcm93OiBudW1iZXIsIGNvbDogbnVtYmVyKSA9PiBCbGluaztcbn07XG5cbmNvbnN0IFNUQVRFUyA9IHtcbiAgaWRsZTogeyBjb2xvcjogXCJ0ZXh0LW11dGVkLWZvcmVncm91bmRcIiwgYmFzZTogMC4zIH0sXG4gIGxvYWRpbmc6IHtcbiAgICBibGluazogKGkpID0+ICh7XG4gICAgICBkdXJhdGlvbjogMC45ICsgaGFzaChpLCAyLCA3MDApLFxuICAgICAgZGVsYXk6IC1oYXNoKGksIDEsIDEyMDApLFxuICAgICAgbG86IDAuMTUsXG4gICAgfSksXG4gIH0sXG4gIHRoaW5raW5nOiB7XG4gICAgYmxpbms6IChfaSwgcm93LCBjb2wpID0+ICh7XG4gICAgICBkdXJhdGlvbjogMS4yLFxuICAgICAgZGVsYXk6IC0ocm93ICsgY29sKSAqIDAuMDksXG4gICAgICBsbzogMC4yLFxuICAgIH0pLFxuICB9LFxuICBzdHJlYW1pbmc6IHtcbiAgICBibGluazogKF9pLCByb3csIGNvbCkgPT4gKHtcbiAgICAgIGR1cmF0aW9uOiAwLjksXG4gICAgICBkZWxheTogLShyb3cgKiAwLjEyICsgaGFzaChjb2wsIDMsIDkwMCkpLFxuICAgICAgbG86IDAuMTUsXG4gICAgfSksXG4gIH0sXG4gIHNlYXJjaGluZzoge1xuICAgIGJsaW5rOiAoX2ksIF9yb3csIGNvbCkgPT4gKHsgZHVyYXRpb246IDEuMSwgZGVsYXk6IC1jb2wgKiAwLjEyLCBsbzogMC4yIH0pLFxuICB9LFxuICBzeW5jaW5nOiB7XG4gICAgYmxpbms6IChfaSwgcm93LCBjb2wpID0+IHtcbiAgICAgIGNvbnN0IHR1cm4gPVxuICAgICAgICAoTWF0aC5hdGFuMihyb3cgLSBDRU5URVIsIGNvbCAtIENFTlRFUikgKyBNYXRoLlBJKSAvICgyICogTWF0aC5QSSk7XG4gICAgICByZXR1cm4geyBkdXJhdGlvbjogMS4zLCBkZWxheTogLXR1cm4gKiAxLjMsIGxvOiAwLjIgfTtcbiAgICB9LFxuICB9LFxuICBjb25uZWN0aW5nOiB7XG4gICAgYmxpbms6IChfaSwgcm93LCBjb2wpID0+ICh7XG4gICAgICBkdXJhdGlvbjogMS40LFxuICAgICAgZGVsYXk6IC1NYXRoLm1heChNYXRoLmFicyhyb3cgLSBDRU5URVIpLCBNYXRoLmFicyhjb2wgLSBDRU5URVIpKSAqIDAuMTgsXG4gICAgICBsbzogMC4xNSxcbiAgICB9KSxcbiAgfSxcbiAgd2FpdGluZzoge1xuICAgIGdseXBoOiBFTExJUFNJUyxcbiAgICBibGluazogKF9pLCBfcm93LCBjb2wpID0+ICh7XG4gICAgICBkdXJhdGlvbjogMS4yLFxuICAgICAgZGVsYXk6IC1jb2wgKiAwLjA5LFxuICAgICAgbG86IDAuMixcbiAgICB9KSxcbiAgfSxcbiAgdXBsb2FkaW5nOiB7XG4gICAgYmxpbms6IChfaSwgcm93KSA9PiAoe1xuICAgICAgZHVyYXRpb246IDEsXG4gICAgICBkZWxheTogLShHUklEIC0gMSAtIHJvdykgKiAwLjEyLFxuICAgICAgbG86IDAuMixcbiAgICB9KSxcbiAgfSxcbiAgZG93bmxvYWRpbmc6IHtcbiAgICBibGluazogKF9pLCByb3cpID0+ICh7IGR1cmF0aW9uOiAxLCBkZWxheTogLXJvdyAqIDAuMTIsIGxvOiAwLjIgfSksXG4gIH0sXG4gIGxpc3RlbmluZzoge1xuICAgIGJsaW5rOiAoX2ksIF9yb3csIGNvbCkgPT4gKHtcbiAgICAgIGR1cmF0aW9uOiAwLjcgKyBoYXNoKGNvbCwgNCwgNTAwKSxcbiAgICAgIGRlbGF5OiAtaGFzaChjb2wsIDUsIDkwMCksXG4gICAgICBsbzogMC4yNSxcbiAgICB9KSxcbiAgfSxcbiAgc3BlYWtpbmc6IHtcbiAgICBibGluazogKF9pLCBfcm93LCBjb2wpID0+ICh7XG4gICAgICBkdXJhdGlvbjogMC40ICsgaGFzaChjb2wsIDYsIDM1MCksXG4gICAgICBkZWxheTogLWhhc2goY29sLCA3LCA3MDApLFxuICAgICAgbG86IDAuMixcbiAgICB9KSxcbiAgfSxcbiAgcmVjb3JkaW5nOiB7XG4gICAgY29sb3I6IFwidGV4dC1yZWQtNTAwXCIsXG4gICAgZ2x5cGg6IFJFQ09SRCxcbiAgICBkaW06IDAuMTIsXG4gICAgYmxpbms6ICgpID0+ICh7IGR1cmF0aW9uOiAxLjQsIGRlbGF5OiAwLCBsbzogMC4zIH0pLFxuICB9LFxuICBzdWNjZXNzOiB7IGNvbG9yOiBcInRleHQtZW1lcmFsZC01MDBcIiwgZ2x5cGg6IENIRUNLIH0sXG4gIGVycm9yOiB7XG4gICAgY29sb3I6IFwidGV4dC1yZWQtNTAwXCIsXG4gICAgZ2x5cGg6IENST1NTLFxuICAgIGJsaW5rOiAoKSA9PiAoeyBkdXJhdGlvbjogMS4xLCBkZWxheTogMCwgbG86IDAuNCB9KSxcbiAgfSxcbiAgd2FybmluZzoge1xuICAgIGNvbG9yOiBcInRleHQtYW1iZXItNTAwXCIsXG4gICAgZ2x5cGg6IEJBTkcsXG4gICAgYmxpbms6ICgpID0+ICh7IGR1cmF0aW9uOiAxLjYsIGRlbGF5OiAwLCBsbzogMC40NSB9KSxcbiAgfSxcbiAgaW5mbzogeyBjb2xvcjogXCJ0ZXh0LWJsdWUtNTAwXCIsIGdseXBoOiBJTkZPIH0sXG4gIHBhdXNlZDogeyBjb2xvcjogXCJ0ZXh0LW11dGVkLWZvcmVncm91bmRcIiwgZ2x5cGg6IFBBVVNFIH0sXG4gIHN0b3BwZWQ6IHsgY29sb3I6IFwidGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCIsIGdseXBoOiBTVE9QIH0sXG4gIG9mZmxpbmU6IHsgY29sb3I6IFwidGV4dC1tdXRlZC1mb3JlZ3JvdW5kXCIsIGJhc2U6IDAuMTUgfSxcbn0gc2F0aXNmaWVzIFJlY29yZDxzdHJpbmcsIFN0YXRlQ29uZmlnPjtcblxuZXhwb3J0IHR5cGUgRG90TWF0cml4U3RhdGUgPSBrZXlvZiB0eXBlb2YgU1RBVEVTO1xuXG5jb25zdCBkb3RNYXRyaXhTdGF0ZXMgPSBPYmplY3Qua2V5cyhTVEFURVMpIGFzIHJlYWRvbmx5IERvdE1hdHJpeFN0YXRlW107XG5cbmV4cG9ydCB0eXBlIERvdE1hdHJpeFByb3BzID0gT21pdDxDb21wb25lbnRQcm9wczxcInNwYW5cIj4sIFwiY2hpbGRyZW5cIj4gJiB7XG4gIHN0YXRlPzogRG90TWF0cml4U3RhdGU7XG4gIGxhYmVsPzogc3RyaW5nO1xufTtcblxuLyogVGhlIGJsaW5rIGFuaW1hdGlvbiBydW5zIG9uIGV2ZXJ5IGRvdCBpbiBldmVyeSBzdGF0ZSAoc3RhdGljIHN0YXRlcyBzZXQgaGkgPSBsbykgYW5kIHRoZSByZWdpc3RlcmVkIGhpL2xvIGN1c3RvbSBwcm9wZXJ0aWVzIGNhcnJ5IGEgdHJhbnNpdGlvbiwgYmVjYXVzZSByZW1vdmluZyBvciBhZGRpbmcgYW4gYW5pbWF0aW9uIG5ldmVyIHRyaWdnZXJzIGEgQ1NTIHRyYW5zaXRpb24gb24gdGhlIGFuaW1hdGVkIHByb3BlcnR5IGl0c2VsZjsgdHJhbnNpdGlvbmluZyB0aGUgYW1wbGl0dWRlIGJvdW5kcyBpcyB3aGF0IG1ha2VzIHN0YXRlIGNoYW5nZXMgY3Jvc3MtZmFkZS4gKi9cbmNvbnN0IERPVF9NQVRSSVhfQ1NTID1cbiAgJ0Bwcm9wZXJ0eSAtLWF1aS1kb3QtbWF0cml4LWhpe3N5bnRheDpcIjxudW1iZXI+XCI7aW5oZXJpdHM6ZmFsc2U7aW5pdGlhbC12YWx1ZToxfUBwcm9wZXJ0eSAtLWF1aS1kb3QtbWF0cml4LWxve3N5bnRheDpcIjxudW1iZXI+XCI7aW5oZXJpdHM6ZmFsc2U7aW5pdGlhbC12YWx1ZTowLjE1fUBrZXlmcmFtZXMgYXVpLWRvdC1tYXRyaXgtYmxpbmt7MCUsMTAwJXtvcGFjaXR5OnZhcigtLWF1aS1kb3QtbWF0cml4LWhpLDEpfTUwJXtvcGFjaXR5OnZhcigtLWF1aS1kb3QtbWF0cml4LWxvLDAuMTUpfX0nO1xuXG4vKipcbiAqIFRpbnkgNXg1IGRvdC1tYXRyaXggc3RhdHVzIGluZGljYXRvciB3aXRoIDIwIGJ1aWx0LWluIHN0YXRlcy4gRG90cyBpbmhlcml0IHRoZSB0ZXh0IGNvbG9yIGFuZCBhbmltYXRlIGluIHN0YXRlLXNwZWNpZmljIHBhdHRlcm5zOiB0d2lua2xlLCB3YXZlcywgcmlwcGxlcywgc3dlZXBzLCBlcXVhbGl6ZXIgY29sdW1ucywgYW5kIGNoZWNrL2Nyb3NzL2JhbmcgZ2x5cGhzLiBTdGF0ZSBjaGFuZ2VzIGNyb3NzLWZhZGUgcGVyIGRvdC5cbiAqXG4gKiBgYGB0c3hcbiAqIDxEb3RNYXRyaXggc3RhdGU9e2lzUnVubmluZyA/IFwibG9hZGluZ1wiIDogXCJzdWNjZXNzXCJ9IC8+XG4gKiBgYGBcbiAqL1xuZnVuY3Rpb24gRG90TWF0cml4KHtcbiAgY2xhc3NOYW1lLFxuICBzdGF0ZSA9IFwibG9hZGluZ1wiLFxuICBsYWJlbCxcbiAgLi4ucHJvcHNcbn06IERvdE1hdHJpeFByb3BzKSB7XG4gIGNvbnN0IGNvbmZpZzogU3RhdGVDb25maWcgPSBTVEFURVNbc3RhdGVdO1xuICByZXR1cm4gKFxuICAgIDxzcGFuXG4gICAgICBkYXRhLXNsb3Q9XCJkb3QtbWF0cml4XCJcbiAgICAgIGRhdGEtc3RhdGU9e3N0YXRlfVxuICAgICAgcm9sZT1cInN0YXR1c1wiXG4gICAgICBjbGFzc05hbWU9e2NuKFwiaW5saW5lLWJsb2NrIHNpemUtNCBzaHJpbmstMFwiLCBjb25maWcuY29sb3IsIGNsYXNzTmFtZSl9XG4gICAgICB7Li4ucHJvcHN9XG4gICAgPlxuICAgICAgPHNwYW4gY2xhc3NOYW1lPVwic3Itb25seVwiPntsYWJlbCA/PyBzdGF0ZX08L3NwYW4+XG4gICAgICB7LyogSG9pc3RlZCBhbmQgZGVkdXBsaWNhdGVkIGFjcm9zcyBpbnN0YW5jZXMgYnkgUmVhY3Q7IG11c3QgbGl2ZSBpbiBIVE1MIHNjb3BlLCBpbnNpZGUgdGhlIFNWRyBpdCB3b3VsZCBiZSBhbiBTVkctbmFtZXNwYWNlIGVsZW1lbnQgUmVhY3QgZG9lcyBub3QgaG9pc3QuICovfVxuICAgICAgPHN0eWxlIGhyZWY9XCJhdWktZG90LW1hdHJpeFwiIHByZWNlZGVuY2U9XCJsb3dcIj5cbiAgICAgICAge0RPVF9NQVRSSVhfQ1NTfVxuICAgICAgPC9zdHlsZT5cbiAgICAgIDxzdmdcbiAgICAgICAgYXJpYS1oaWRkZW5cbiAgICAgICAgdmlld0JveD1cIjAgMCAyMCAyMFwiXG4gICAgICAgIGZpbGw9XCJjdXJyZW50Q29sb3JcIlxuICAgICAgICBjbGFzc05hbWU9XCJzaXplLWZ1bGxcIlxuICAgICAgPlxuICAgICAgICB7RE9UX0lOREVYRVMubWFwKChpKSA9PiB7XG4gICAgICAgICAgY29uc3Qgcm93ID0gTWF0aC5mbG9vcihpIC8gR1JJRCk7XG4gICAgICAgICAgY29uc3QgY29sID0gaSAlIEdSSUQ7XG4gICAgICAgICAgY29uc3Qgb24gPSAhY29uZmlnLmdseXBoIHx8IGNvbmZpZy5nbHlwaC5oYXMoaSk7XG4gICAgICAgICAgY29uc3QgaGkgPSBvbiA/IChjb25maWcuYmFzZSA/PyAxKSA6IChjb25maWcuZGltID8/IDAuMTUpO1xuICAgICAgICAgIGNvbnN0IGJsaW5rID0gb24gPyBjb25maWcuYmxpbms/LihpLCByb3csIGNvbCkgOiB1bmRlZmluZWQ7XG4gICAgICAgICAgcmV0dXJuIChcbiAgICAgICAgICAgIDxjaXJjbGVcbiAgICAgICAgICAgICAga2V5PXtpfVxuICAgICAgICAgICAgICBkYXRhLXNsb3Q9XCJkb3QtbWF0cml4LWRvdFwiXG4gICAgICAgICAgICAgIGN4PXsyICsgY29sICogNH1cbiAgICAgICAgICAgICAgY3k9ezIgKyByb3cgKiA0fVxuICAgICAgICAgICAgICByPXsxLjN9XG4gICAgICAgICAgICAgIGNsYXNzTmFtZT1cIlt0cmFuc2l0aW9uLXByb3BlcnR5Oi0tYXVpLWRvdC1tYXRyaXgtaGksLS1hdWktZG90LW1hdHJpeC1sbyxvcGFjaXR5XSBkdXJhdGlvbi0zMDAgW2FuaW1hdGlvbi1pdGVyYXRpb24tY291bnQ6aW5maW5pdGVdIFthbmltYXRpb24tbmFtZTphdWktZG90LW1hdHJpeC1ibGlua10gW2FuaW1hdGlvbi10aW1pbmctZnVuY3Rpb246ZWFzZS1pbi1vdXRdIG1vdGlvbi1yZWR1Y2U6W2FuaW1hdGlvbi1uYW1lOm5vbmVdXCJcbiAgICAgICAgICAgICAgc3R5bGU9e1xuICAgICAgICAgICAgICAgIHtcbiAgICAgICAgICAgICAgICAgIG9wYWNpdHk6IGhpLFxuICAgICAgICAgICAgICAgICAgYW5pbWF0aW9uRHVyYXRpb246IGAke2JsaW5rPy5kdXJhdGlvbiA/PyAxfXNgLFxuICAgICAgICAgICAgICAgICAgYW5pbWF0aW9uRGVsYXk6IGAke2JsaW5rPy5kZWxheSA/PyAwfXNgLFxuICAgICAgICAgICAgICAgICAgXCItLWF1aS1kb3QtbWF0cml4LWhpXCI6IGhpLFxuICAgICAgICAgICAgICAgICAgXCItLWF1aS1kb3QtbWF0cml4LWxvXCI6IGJsaW5rPy5sbyA/PyBoaSxcbiAgICAgICAgICAgICAgICB9IGFzIENTU1Byb3BlcnRpZXNcbiAgICAgICAgICAgICAgfVxuICAgICAgICAgICAgLz5cbiAgICAgICAgICApO1xuICAgICAgICB9KX1cbiAgICAgIDwvc3ZnPlxuICAgIDwvc3Bhbj5cbiAgKTtcbn1cblxuZXhwb3J0IHsgRG90TWF0cml4LCBkb3RNYXRyaXhTdGF0ZXMgfTtcbiJdfQ==