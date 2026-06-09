import { describe, expect, it } from "vitest";

import type { AttachmentModelCapability, DraftAttachment } from "../features/chat/extensions/attachments/types";
import { kindForFile, validateDraftFiles } from "../features/chat/extensions/attachments/validation";

const allSupported: AttachmentModelCapability = {
  supports: {
    image: true,
    pdf: true,
    text: true,
  },
  supportedModels: ["openai:gpt-4.1"],
};

function file(name: string, type: string, size = 1024) {
  return new File(["x".repeat(size)], name, { type });
}

describe("chat attachment validation", () => {
  it("accepts PNG, PDF, and Markdown when the selected model supports them", () => {
    const files = [
      file("diagram.png", "image/png"),
      file("report.pdf", "application/pdf"),
      file("notes.md", "text/markdown"),
    ];

    expect(files.map((candidate) => kindForFile(candidate))).toEqual(["image", "pdf", "text"]);
    expect(validateDraftFiles(files, [], allSupported).errors).toEqual([]);
  });

  it("rejects SVG files as an unsupported type", () => {
    const result = validateDraftFiles([file("icon.svg", "image/svg+xml")], [], allSupported);

    expect(result.errors).toEqual([
      expect.objectContaining({
        code: "unsupported_type",
        fileName: "icon.svg",
      }),
    ]);
  });

  it("rejects PDF when the selected model does not support PDFs", () => {
    const pdfUnsupported: AttachmentModelCapability = {
      supports: {
        image: true,
        pdf: false,
        text: true,
      },
      supportedModels: ["openai:gpt-4.1"],
    };

    const existing: DraftAttachment[] = [];
    const result = validateDraftFiles([file("report.pdf", "application/pdf")], existing, pdfUnsupported);

    expect(result.errors).toEqual([
      expect.objectContaining({
        code: "model_unsupported",
        fileName: "report.pdf",
        supportedModels: ["openai:gpt-4.1"],
      }),
    ]);
  });
});
