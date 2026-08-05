import packageJson from "../../package.json";
import { describe, expect, it } from "vitest";

describe("runtime dependencies", () => {
  it("desktop renderer uses assistant-ui LangChain runtime packages", () => {
    const dependencies = packageJson.dependencies as Record<string, string | undefined>;
    const legacyLangGraphPackage = "@assistant-ui/react-" + "langgraph";
    const legacyMarkdownPackage = "@assistant-ui/react-" + "markdown";
    const adapterTitleStreamPackage = "assistant-" + "stream";

    expect(dependencies["@assistant-ui/react-langchain"]).toBeDefined();
    expect(dependencies["@langchain/react"]).toBeDefined();
    expect(dependencies["@langchain/langgraph-sdk"]).toBeDefined();
    expect(dependencies["@assistant-ui/react-streamdown"]).toBeDefined();
    expect(dependencies.streamdown).toBeDefined();
    expect(dependencies["@streamdown/code"]).toBeDefined();
    expect(dependencies["@streamdown/math"]).toBeDefined();
    expect(dependencies["@streamdown/mermaid"]).toBeDefined();
    expect(dependencies["@streamdown/cjk"]).toBeDefined();
    expect(dependencies.katex).toBeDefined();
    expect(dependencies[legacyLangGraphPackage]).toBeUndefined();
    expect(dependencies[legacyMarkdownPackage]).toBeUndefined();
    expect(dependencies[adapterTitleStreamPackage]).toBe("0.3.24");
  });
});
