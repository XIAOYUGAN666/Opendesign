import { render, screen } from "@testing-library/react";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";

const complete = { type: "complete", reason: "stop" } as const;
const imageData = "AQIDBA==";

describe("ToolFallback error and media results", () => {
  it("keeps a tool error visible after the tool and assistant turn complete", () => {
    render(
      <ToolFallback.Error
        status={complete}
        isError
        result="The provider rejected the tool image output."
      />,
    );

    expect(screen.getByText("失败原因：")).toBeVisible();
    expect(
      screen.getByText("The provider rejected the tool image output."),
    ).toBeVisible();
  });

  it("renders MCP image blocks inline without exposing their Base64 payload", () => {
    const result = [
      { type: "text", text: "Before the screenshot." },
      { type: "image", data: imageData, mimeType: "image/png" },
      { type: "text", text: "After the screenshot." },
    ];
    const { container } = render(<ToolFallback.Result result={result} />);

    expect(screen.getByText("Before the screenshot.")).toBeVisible();
    expect(screen.getByText("After the screenshot.")).toBeVisible();
    expect(screen.getByAltText("MCP tool result image")).toHaveAttribute(
      "src",
      `data:image/png;base64,${imageData}`,
    );
    expect(container).not.toHaveTextContent(imageData);
  });

  it("does not print encoded file blocks from tool media results", () => {
    const encoded = "JVBERi0xLjcgZml4dHVyZQ==";
    const { container } = render(
      <ToolFallback.Result
        result={[
          { type: "text", text: "Report generated." },
          { type: "file", mime_type: "application/pdf", base64: encoded },
        ]}
      />,
    );

    expect(screen.getByText("Report generated.")).toBeVisible();
    expect(screen.getByText("File preview unavailable.")).toBeVisible();
    expect(container).not.toHaveTextContent(encoded);
  });

  it("shows unavailable for malformed images and ignores unknown artifacts", () => {
    const { container } = render(
      <>
        <ToolFallback.Error
          status={complete}
          isError
          result={["The tool result could not be delivered."]}
          artifact={{ kind: "unknown", version: 9 }}
        />
        <ToolFallback.Result
          result={[
            { type: "image", data: "not-base64", mime_type: "image/png" },
          ]}
          artifact="not an artifact object"
        />
      </>,
    );

    expect(screen.getByText("The tool result could not be delivered.")).toBeVisible();
    expect(screen.getByText("Image preview unavailable.")).toBeVisible();
    expect(container).not.toHaveTextContent("not-base64");
  });

  it("shows the original image from a validated media-delivery artifact beside its error", () => {
    const artifact = {
      kind: "media-delivery",
      version: 1,
      phase: "tool_media_delivery",
      original_content: [
        { type: "text", text: "Viewport capture succeeded." },
        { type: "image", data: imageData, mimeType: "image/png" },
      ],
      original_artifact: { source: "mcp", id: "capture-1" },
      failures: [
        {
          code: "unsupported_media",
          media_index: 1,
          safe_message: "The selected model cannot accept this image.",
        },
      ],
    };
    const { container } = render(
      <>
        <ToolFallback.Error
          status={complete}
          isError
          result="The screenshot succeeded, but its image was not delivered."
        />
        <ToolFallback.Result
          result="The screenshot succeeded, but its image was not delivered."
          artifact={artifact}
        />
      </>,
    );

    expect(
      screen.getByText("The screenshot succeeded, but its image was not delivered."),
    ).toBeVisible();
    expect(screen.getByText("Viewport capture succeeded.")).toBeVisible();
    expect(screen.getByAltText("MCP tool result image")).toHaveAttribute(
      "src",
      `data:image/png;base64,${imageData}`,
    );
    expect(container).not.toHaveTextContent(imageData);
  });

  it("keeps cancelled and incomplete status errors intact", () => {
    const { rerender } = render(
      <ToolFallback.Error
        status={{ type: "incomplete", reason: "cancelled", error: "Stopped." }}
      />,
    );
    expect(screen.getByText("取消原因：")).toBeVisible();
    expect(screen.getByText("Stopped.")).toBeVisible();

    rerender(
      <ToolFallback.Error
        status={{ type: "incomplete", reason: "error", error: "Tool failed." }}
      />,
    );
    expect(screen.getByText("失败原因：")).toBeVisible();
    expect(screen.getByText("Tool failed.")).toBeVisible();
  });
});

it('preserves media nested inside validated file-change evidence',()=>{
 const artifact={kind:'file-change',version:1,fileChange:{identity:{threadId:'00000000-0000-0000-0000-000000000001',logicalRunId:'00000000-0000-0000-0000-000000000002',branchCheckpointId:null,taskToolCallId:null,sourceMessageId:'ai',toolCallId:'a',sandboxGeneration:1},operation:'edit',virtualPath:'/workspace/a',evidence:'unavailable',reason:'capture_failed'},originalArtifact:{kind:'media-delivery',version:1,phase:'tool_media_delivery',original_content:[{type:'image',data:'AQIDBA==',mimeType:'image/png'}],original_artifact:null,failures:[{code:'unsupported_media',media_index:0,safe_message:'Unsupported image'}]}};
 const view=render(<ToolFallback.Result result='Delivery failed' artifact={artifact}/>);
 expect(screen.getByAltText('MCP tool result image')).toBeVisible();
 view.rerender(<ToolFallback.Result result='Delivery failed' artifact={{...artifact,fileChange:{evidence:'damaged'}}}/>);
 expect(screen.getByAltText('MCP tool result image')).toBeVisible();
});
