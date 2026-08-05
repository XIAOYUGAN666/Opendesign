import { i as __toESM } from "/node_modules/.vite/deps/chunk-Dg0SBOkb.js?v=0cbe1635";
import { t as require_react } from "/node_modules/.vite/deps/react.js?v=1c84469f";
import { t as require_jsx_runtime } from "/node_modules/.vite/deps/react_jsx-runtime.js?v=1c84469f";
import { M as useSmooth, N as useMessagePartText } from "/node_modules/.vite/deps/dist-BUXQrrOy.js?v=0cbe1635";
import { a as kt, c as rehypeRaw, i as R, l as harden, r as Qs, s as rehypeSanitize, u as $e } from "/node_modules/.vite/deps/chunk-BO2N2NFS-CBrNmG9F.js?v=0cbe1635";
//#region node_modules/@assistant-ui/react-streamdown/dist/defaults.js
/**
* Default Shiki theme for code highlighting.
* First value is light theme, second is dark theme.
*/
var DEFAULT_SHIKI_THEME = ["github-light", "github-dark"];
var PLUGIN_KEYS = [
	"code",
	"math",
	"cjk"
];
/**
* Merges user plugin configuration with detected defaults.
*
* Rules:
* - `false` = explicitly disable a plugin
* - `undefined` = use default (auto-detect)
* - plugin instance = use provided plugin
* - mermaid requires explicit enabling (not auto-detected)
*/
function mergePlugins(userPlugins, defaultPlugins) {
	const result = {};
	for (const key of PLUGIN_KEYS) {
		const userValue = userPlugins?.[key];
		if (userValue === false) continue;
		const value = userValue || defaultPlugins[key];
		if (value) result[key] = value;
	}
	const mermaid = userPlugins?.mermaid;
	if (mermaid && mermaid !== false) result.mermaid = mermaid;
	return result;
}
//#endregion
//#region node_modules/@assistant-ui/react-streamdown/dist/memoization.js
function isReactElement(node) {
	return typeof node === "object" && node !== null && "type" in node && "key" in node;
}
/**
* Compares two ReactNode values for shallow equality.
*/
function compareNodes(a, b) {
	if (a === b) return true;
	if (!isReactElement(a) || !isReactElement(b)) return false;
	return a.type === b.type && a.key === b.key;
}
/**
* Memo comparison function for components with children prop.
* Inspired by react-markdown's approach.
*/
function memoCompareNodes(prev, next) {
	const prevKeys = Object.keys(prev).filter((k) => k !== "children");
	const nextKeys = Object.keys(next).filter((k) => k !== "children");
	if (prevKeys.length !== nextKeys.length) return false;
	for (const key of prevKeys) if (prev[key] !== next[key]) return false;
	return compareNodes(prev.children, next.children);
}
//#endregion
//#region node_modules/@assistant-ui/react-streamdown/dist/adapters/PreOverride.js
var import_react = /* @__PURE__ */ __toESM(require_react(), 1);
var import_jsx_runtime = require_jsx_runtime();
/**
* Stores the original pre props for descendants inside a block code fence.
* Streamdown itself uses a data-block marker for block detection, but we keep
* this context for compatibility and access to pre metadata.
*/
var PreContext = (0, import_react.createContext)(null);
/**
* Hook to check if the current element is rendered within a block code fence.
*/
function useIsStreamdownCodeBlock() {
	return (0, import_react.useContext)(PreContext) !== null;
}
/**
* Hook to get the original pre element props for the current block code fence.
* Returns null if not inside a code block.
*/
function useStreamdownPreProps() {
	return (0, import_react.useContext)(PreContext);
}
/**
* Mirrors streamdown's pre override by marking the child code element as block
* content without adding an extra <pre> wrapper around it.
*/
var PreOverride = (0, import_react.memo)(function PreOverride({ children, node, ...rest }) {
	const childWithBlock = (0, import_react.isValidElement)(children) ? (0, import_react.cloneElement)(children, { "data-block": "true" }) : children;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(PreContext.Provider, {
		value: {
			node,
			...rest
		},
		children: childWithBlock
	});
}, memoCompareNodes);
//#endregion
//#region node_modules/@assistant-ui/react-streamdown/dist/remend.js
var BACKTICK = 96;
var TILDE = 126;
var SPACE = 32;
var TAB = 9;
var CR = 13;
var BACKSLASH = 92;
var isSpace = (c) => c === SPACE || c === TAB || c === CR;
function onlyWhitespace(text, from, to) {
	for (let i = from; i < to; i += 1) if (!isSpace(text.charCodeAt(i))) return false;
	return true;
}
/**
* Index of the start of the last top-level block: the character after the most
* recent blank line that sits outside any open code fence or `$$` math block.
* An unclosed fence or math span always begins after such a blank, so it stays
* wholly inside the returned window without separate tracking. One char pass.
*/
function findRemendWindowStart(text) {
	const n = text.length;
	let inFence = false;
	let fenceChar = 0;
	let fenceRun = 0;
	let inMath = false;
	let boundary = 0;
	let pending = -1;
	for (let lineStart = 0; lineStart <= n;) {
		let lineEnd = text.indexOf("\n", lineStart);
		if (lineEnd === -1) lineEnd = n;
		let i = lineStart;
		while (i < lineEnd && isSpace(text.charCodeAt(i))) i += 1;
		const first = i < lineEnd ? text.charCodeAt(i) : -1;
		let marker = false;
		if ((first === BACKTICK || first === TILDE) && i - lineStart <= 3) {
			let run = i;
			while (run < lineEnd && text.charCodeAt(run) === first) run += 1;
			if (run - i >= 3) {
				marker = true;
				if (!inFence) {
					inFence = true;
					fenceChar = first;
					fenceRun = run - i;
				} else if (first === fenceChar && run - i >= fenceRun && onlyWhitespace(text, run, lineEnd)) inFence = false;
			}
		}
		if (!inFence && !marker) {
			for (let s = text.indexOf("$$", lineStart); s !== -1 && s < lineEnd - 1; s = text.indexOf("$$", s + 2)) if (s === 0 || text.charCodeAt(s - 1) !== BACKSLASH) inMath = !inMath;
		}
		if (first === -1 && !inFence && !inMath) pending = lineEnd + 1;
		else if (pending !== -1) {
			boundary = pending;
			pending = -1;
		}
		lineStart = lineEnd + 1;
	}
	return boundary;
}
/**
* Run incomplete-markdown repair (`remend`) on only the trailing block rather
* than the whole message. Streamdown splits into blocks after repair and renders
* each independently, and inline constructs cannot cross a blank line, so a
* dangling opener can only be in the last block. Repairing just that block is
* render-equivalent to repairing the full text, but bounds the heavier `remend`
* repair to the tail instead of running it over the whole message every flush
* (the cheap boundary scan still runs over the full text).
*/
function tailBoundedRemend(text, options) {
	const start = findRemendWindowStart(text);
	return start <= 0 ? $e(text, options) : text.slice(0, start) + $e(text.slice(start), options);
}
//#endregion
//#region node_modules/@assistant-ui/react-streamdown/dist/adapters/code-adapter.js
var LANGUAGE_REGEX = /language-([^\s]+)/;
/**
* Extracts code string from children.
*/
function extractCode(children) {
	if (typeof children === "string") return children;
	if (!(0, import_react.isValidElement)(children)) return "";
	const props = children.props;
	if (props && typeof props.children === "string") return props.children;
	return "";
}
function DefaultPre({ node: _, ...props }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("pre", { ...props });
}
function DefaultCode({ node: _, ...props }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("code", { ...props });
}
/**
* Creates a code component adapter that bridges the assistant-ui
* SyntaxHighlighter/CodeHeader API to streamdown's code component.
*/
function createCodeAdapter(options) {
	const { SyntaxHighlighter: UserSyntaxHighlighter, CodeHeader: UserCodeHeader, componentsByLanguage = {} } = options;
	/**
	* Inner component that uses streamdown's data-block marker
	* for inline/block detection.
	*/
	function AdaptedCodeInner({ node, className, children, "data-block": dataBlock, ...props }) {
		if (!dataBlock) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("code", {
			className: `aui-streamdown-inline-code ${className ?? ""}`.trim(),
			...props,
			children
		});
		const language = (className?.match(LANGUAGE_REGEX))?.[1] ?? "";
		const code = extractCode(children);
		const SyntaxHighlighter = componentsByLanguage[language]?.SyntaxHighlighter ?? UserSyntaxHighlighter;
		const CodeHeader = componentsByLanguage[language]?.CodeHeader ?? UserCodeHeader;
		const headerElement = CodeHeader ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(CodeHeader, {
			node,
			language,
			code
		}) : null;
		if (SyntaxHighlighter) return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [headerElement, /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SyntaxHighlighter, {
			node,
			components: {
				Pre: DefaultPre,
				Code: DefaultCode
			},
			language,
			code
		})] });
		return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [headerElement, /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DefaultPre, {
			node,
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("code", {
				className,
				...props,
				children
			})
		})] });
	}
	const AdaptedCode = (0, import_react.memo)(AdaptedCodeInner, (prev, next) => {
		return prev.className === next.className && prev["data-block"] === next["data-block"] && prev.children === next.children && prev.node?.position?.start.line === next.node?.position?.start.line && prev.node?.position?.end.line === next.node?.position?.end.line;
	});
	AdaptedCode.displayName = "AdaptedCode";
	return AdaptedCode;
}
/**
* Checks if the code adapter should be used (i.e., user provided custom components).
*/
function shouldUseCodeAdapter(options) {
	return !!(options.SyntaxHighlighter || options.CodeHeader || options.componentsByLanguage && Object.keys(options.componentsByLanguage).length > 0);
}
//#endregion
//#region node_modules/@assistant-ui/react-streamdown/dist/adapters/components-adapter.js
/**
* Hook that adapts assistant-ui component API to streamdown's component API.
*
* Handles:
* - SyntaxHighlighter -> custom code component
* - CodeHeader -> custom code component
* - componentsByLanguage -> custom code component with language dispatch
* - PreOverride -> streamdown-style data-block marking plus pre props context
*/
function useAdaptedComponents({ components, componentsByLanguage }) {
	return (0, import_react.useMemo)(() => {
		const { SyntaxHighlighter, CodeHeader, ...htmlComponents } = components ?? {};
		const codeAdapterOptions = {
			SyntaxHighlighter,
			CodeHeader,
			componentsByLanguage
		};
		const baseComponents = { pre: PreOverride };
		if (!shouldUseCodeAdapter(codeAdapterOptions)) return {
			...htmlComponents,
			...baseComponents
		};
		const AdaptedCode = createCodeAdapter(codeAdapterOptions);
		return {
			...htmlComponents,
			...baseComponents,
			code: AdaptedCode
		};
	}, [components, componentsByLanguage]);
}
//#endregion
//#region node_modules/@assistant-ui/react-streamdown/dist/primitives/StreamdownText.js
/**
* Builds rehypePlugins array with security configuration.
*/
function buildSecurityRehypePlugins(security) {
	return [
		rehypeRaw,
		[rehypeSanitize, {}],
		[harden, {
			allowedImagePrefixes: security.allowedImagePrefixes ?? ["*"],
			allowedLinkPrefixes: security.allowedLinkPrefixes ?? ["*"],
			allowedProtocols: security.allowedProtocols ?? ["*"],
			allowDataImages: security.allowDataImages ?? true,
			defaultOrigin: security.defaultOrigin,
			blockedLinkClass: security.blockedLinkClass,
			blockedImageClass: security.blockedImageClass
		}]
	];
}
/**
* A primitive component for rendering markdown text using Streamdown.
*
* Streamdown is optimized for AI-powered streaming with features like:
* - Block-based rendering for better streaming performance
* - Incomplete markdown handling via remend
* - Built-in syntax highlighting via Shiki
* - Math, Mermaid, and CJK support via plugins
*
* @example
* ```tsx
* // Basic usage
* <StreamdownTextPrimitive />
*
* // With plugins
* import { code } from "@streamdown/code";
* import { math } from "@streamdown/math";
*
* <StreamdownTextPrimitive
*   plugins={{ code, math }}
*   shikiTheme={["github-light", "github-dark"]}
* />
*
* // Disable a specific plugin
* <StreamdownTextPrimitive plugins={{ code: false }} />
*
* // Migration from react-markdown (compatibility mode)
* <StreamdownTextPrimitive
*   components={{
*     SyntaxHighlighter: MySyntaxHighlighter,
*     CodeHeader: MyCodeHeader,
*   }}
*   componentsByLanguage={{
*     mermaid: { SyntaxHighlighter: MermaidRenderer }
*   }}
* />
* ```
*/
var StreamdownTextPrimitive = (0, import_react.forwardRef)(({ components, componentsByLanguage, preprocess, defer = false, smooth = false, plugins: userPlugins, containerProps, containerClassName, caret, controls, linkSafety, remend, mermaid, parseIncompleteMarkdown, allowedTags, remarkRehypeOptions, security, BlockComponent, parseMarkdownIntoBlocksFn, mode = "streaming", className, shikiTheme, ...streamdownProps }, ref) => {
	const messagePart = useMessagePartText();
	const { text, status } = useSmooth((0, import_react.useMemo)(() => preprocess ? {
		...messagePart,
		text: preprocess(messagePart.text)
	} : messagePart, [messagePart, preprocess]), smooth);
	const deferredText = (0, import_react.useDeferredValue)(text);
	const processedText = defer ? deferredText : text;
	const shouldTailRemend = mode === "streaming" && parseIncompleteMarkdown !== false && !parseMarkdownIntoBlocksFn;
	const repairedText = (0, import_react.useMemo)(() => shouldTailRemend ? tailBoundedRemend(processedText, remend) : processedText, [
		shouldTailRemend,
		processedText,
		remend
	]);
	const resolvedParseIncomplete = shouldTailRemend ? false : parseIncompleteMarkdown;
	const resolvedPlugins = (0, import_react.useMemo)(() => {
		const merged = mergePlugins(userPlugins, {});
		return Object.keys(merged).length > 0 ? merged : void 0;
	}, [userPlugins]);
	const resolvedShikiTheme = (0, import_react.useMemo)(() => shikiTheme ?? (resolvedPlugins?.code ? DEFAULT_SHIKI_THEME : void 0), [shikiTheme, resolvedPlugins?.code]);
	const adaptedComponents = useAdaptedComponents({
		components,
		componentsByLanguage
	});
	const mergedComponents = (0, import_react.useMemo)(() => {
		const { SyntaxHighlighter: _, CodeHeader: __, ...userHtmlComponents } = components ?? {};
		return {
			...userHtmlComponents,
			...adaptedComponents
		};
	}, [components, adaptedComponents]);
	const containerClass = (0, import_react.useMemo)(() => {
		return [containerClassName, containerProps?.className].filter(Boolean).join(" ") || void 0;
	}, [containerClassName, containerProps?.className]);
	const rehypePlugins = (0, import_react.useMemo)(() => security ? buildSecurityRehypePlugins(security) : void 0, [security]);
	const optionalProps = {
		...className && { className },
		...caret && { caret },
		...controls !== void 0 && { controls },
		...linkSafety && { linkSafety },
		...remend && { remend },
		...mermaid && { mermaid },
		...resolvedParseIncomplete !== void 0 && { parseIncompleteMarkdown: resolvedParseIncomplete },
		...allowedTags && { allowedTags },
		...resolvedPlugins && { plugins: resolvedPlugins },
		...resolvedShikiTheme && { shikiTheme: resolvedShikiTheme },
		...remarkRehypeOptions && { remarkRehypeOptions },
		...rehypePlugins && { rehypePlugins },
		...BlockComponent && { BlockComponent },
		...parseMarkdownIntoBlocksFn && { parseMarkdownIntoBlocksFn }
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		ref,
		"data-status": status.type,
		...containerProps,
		className: containerClass,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Qs, {
			mode,
			isAnimating: status.type === "running",
			components: mergedComponents,
			...optionalProps,
			...streamdownProps,
			children: repairedText
		})
	});
});
StreamdownTextPrimitive.displayName = "StreamdownTextPrimitive";
//#endregion
//#region node_modules/@assistant-ui/react-streamdown/dist/preprocess.js
/**
* Text transforms for the `preprocess` prop of `StreamdownTextPrimitive`.
*
* Language models routinely emit math in delimiters that remark-math does not
* recognize (LaTeX `\(...\)` / `\[...\]` brackets, `[/math]` / `[/inline]` tags),
* and they write currency amounts (`$5`) that single-dollar math otherwise eats.
* These helpers normalize that output to the `$...$` / `$$...$$` form remark-math
* parses, and are streaming safe (each runs on the full accumulated text before
* the parser sees it). Compose them in `preprocess`.
*/
var LATEX_INLINE_DELIMITER = /\\{1,2}\(([^\n]+?)\\{1,2}\)/g;
var LATEX_DISPLAY_DELIMITER = /\\{1,2}\[([\s\S]+?)\\{1,2}\]/g;
/**
* Rewrites LaTeX bracket delimiters to dollar delimiters: `\(...\)` becomes
* `$...$` (inline) and `\[...\]` becomes `$$...$$` (display). A single or double
* leading backslash is accepted, since models emit both depending on escaping.
* remark-math only recognizes the dollar form, so without this rewrite bracket
* math renders as plain text.
*/
function rewriteLatexBracketDelimiters(text) {
	return text.replace(LATEX_INLINE_DELIMITER, (_, body) => `$${body.trim()}$`).replace(LATEX_DISPLAY_DELIMITER, (_, body) => `$$${body.trim()}$$`);
}
var MATH_TAG = /\[\/math\]([\s\S]*?)\[\/math\]/g;
var INLINE_TAG = /\[\/inline\]([\s\S]*?)\[\/inline\]/g;
/**
* Rewrites the custom math tags some models emit to dollar delimiters:
* `[/math]...[/math]` becomes `$$...$$` and `[/inline]...[/inline]` becomes `$...$`.
*/
function rewriteCustomMathTags(text) {
	return text.replace(MATH_TAG, (_, body) => `$$${body.trim()}$$`).replace(INLINE_TAG, (_, body) => `$${body.trim()}$`);
}
/**
* Normalizes the alternative math delimiters language models commonly emit (LaTeX
* `\(...\)` / `\[...\]` brackets and `[/math]` / `[/inline]` tags) to the `$...$` /
* `$$...$$` delimiters remark-math parses. Pass it to the `preprocess` prop of
* `StreamdownTextPrimitive`.
*
* It does not touch currency. Compose it with {@link escapeCurrencyDollars} when
* single-dollar math is enabled and your content includes prices.
*/
function normalizeMathDelimiters(text) {
	return rewriteLatexBracketDelimiters(rewriteCustomMathTags(text));
}
var CURRENCY_DOLLAR = /(^|[^\\$])((?:\\\\)*)\$(?=\d)/g;
/**
* Escapes a `$` immediately followed by a digit (`$5`, `$19.99`, `$1,299`) so that
* remark-math with single-dollar math enabled does not consume currency amounts in
* prose as math delimiters. A math expression almost always opens with a letter or a
* `\command`, so a digit after `$` is treated as currency. The `$$` of display math
* is left intact, and an already-escaped `\$` is not escaped twice (the even run of
* backslashes before the `$` is preserved).
*
* Trade-off: an expression that genuinely opens with a digit (`$5x = 10$`) has its
* leading `$` escaped as well. This is rare in practice.
*/
function escapeCurrencyDollars(text) {
	return text.replace(CURRENCY_DOLLAR, "$1$2\\$");
}
//#endregion
export { DEFAULT_SHIKI_THEME, R as StreamdownContext, StreamdownTextPrimitive, escapeCurrencyDollars, findRemendWindowStart, memoCompareNodes, normalizeMathDelimiters, kt as parseMarkdownIntoBlocks, rewriteCustomMathTags, rewriteLatexBracketDelimiters, tailBoundedRemend, useIsStreamdownCodeBlock, useStreamdownPreProps };

//# sourceMappingURL=@assistant-ui_react-streamdown.js.map