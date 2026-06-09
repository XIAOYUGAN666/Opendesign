import { describe, expect, it } from "vitest";

import type {
  AttachmentKind,
  AttachmentModelCapability,
  AttachmentRecord,
  DraftAttachment,
} from "../features/chat/extensions/attachments/types";
import {
  kindForFile,
  validateDraftFiles,
  validateDraftsForCapability,
} from "../features/chat/extensions/attachments/validation";

const allSupported: AttachmentModelCapability = {
  supports: {
    image: true,
    pdf: true,
    text: true,
  },
  supportedModels: ["openai:gpt-4.1"],
};

function file(name: string, type: string, size = 1024) {
  return new File([new Uint8Array(size)], name, { type });
}

function existingAttachment(id: string, size = 1024): DraftAttachment {
  return {
    id,
    file: file(`${id}.txt`, "text/plain", size),
    kind: "text",
    status: "ready",
    progress: 100,
  };
}

function requireDisplayName(record: AttachmentRecord) {
  const displayName: string = record.display_name;
  return displayName;
}

describe("chat attachment validation", () => {
  it("classifies every supported extension and MIME type combination", () => {
    const cases: Array<[string, string, AttachmentKind]> = [
      ["diagram.png", "image/png", "image"],
      ["photo.jpg", "image/jpeg", "image"],
      ["photo.jpeg", "image/jpeg", "image"],
      ["preview.webp", "image/webp", "image"],
      ["report.pdf", "application/pdf", "pdf"],
      ["notes.txt", "text/plain", "text"],
      ["notes.md", "text/markdown", "text"],
      ["notes.md", "text/plain", "text"],
      ["notes.markdown", "text/markdown", "text"],
      ["notes.markdown", "text/plain", "text"],
    ];

    for (const [name, type, kind] of cases) {
      expect(kindForFile(file(name, type))).toBe(kind);
    }
  });

  it("accepts PNG, PDF, and Markdown when the selected model supports them", () => {
    const files = [
      file("diagram.png", "image/png"),
      file("report.pdf", "application/pdf"),
      file("notes.md", "text/markdown"),
    ];

    expect(validateDraftFiles(files, [], allSupported).errors).toEqual([]);
  });

  it("accepts exactly five attachments across existing and new drafts", () => {
    const existing = [
      existingAttachment("existing-1"),
      existingAttachment("existing-2"),
      existingAttachment("existing-3"),
    ];

    const result = validateDraftFiles(
      [file("new-1.txt", "text/plain"), file("new-2.txt", "text/plain")],
      existing,
      allSupported,
    );

    expect(result.errors).toEqual([]);
  });

  it("accepts a single attachment exactly 20 MB large", () => {
    const result = validateDraftFiles(
      [file("exact.pdf", "application/pdf", 20 * 1024 * 1024)],
      [],
      allSupported,
    );

    expect(result.errors).toEqual([]);
  });

  it("accepts attachments exactly 50 MB in total", () => {
    const existing = [
      existingAttachment("existing-1", 15 * 1024 * 1024),
      existingAttachment("existing-2", 15 * 1024 * 1024),
    ];

    const result = validateDraftFiles(
      [
        file("new-1.txt", "text/plain", 10 * 1024 * 1024),
        file("new-2.txt", "text/plain", 10 * 1024 * 1024),
      ],
      existing,
      allSupported,
    );

    expect(result.errors).toEqual([]);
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

  it("rejects files without a supported extension even when MIME type is supported", () => {
    const candidate = file("diagram", "image/png");
    const result = validateDraftFiles([candidate], [], allSupported);

    expect(kindForFile(candidate)).toBeNull();
    expect(result.errors).toEqual([
      expect.objectContaining({
        code: "unsupported_type",
        fileName: "diagram",
      }),
    ]);
  });

  it("rejects files when extension and MIME type do not match", () => {
    const result = validateDraftFiles(
      [file("photo.png", "image/jpeg"), file("report.pdf", "text/plain")],
      [],
      allSupported,
    );

    expect(result.errors).toEqual([
      expect.objectContaining({
        code: "unsupported_type",
        fileName: "photo.png",
      }),
      expect.objectContaining({
        code: "unsupported_type",
        fileName: "report.pdf",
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

  it("rejects existing drafts when the current model no longer supports their kind", () => {
    const pdfUnsupported: AttachmentModelCapability = {
      supports: {
        image: true,
        pdf: false,
        text: true,
      },
      supportedModels: ["openai:gpt-4.1"],
      supportedModelsByKind: {
        image: ["openai:gpt-4.1"],
        pdf: ["openai:gpt-4.1"],
        text: ["openai:gpt-4.1"],
      },
    };
    const drafts: DraftAttachment[] = [
      {
        id: "draft-pdf",
        file: file("report.pdf", "application/pdf"),
        kind: "pdf",
        status: "ready",
        progress: 100,
      },
    ];

    const result = validateDraftsForCapability(drafts, pdfUnsupported);

    expect(result.errors).toEqual([
      expect.objectContaining({
        code: "model_unsupported",
        fileName: "report.pdf",
        supportedModels: ["openai:gpt-4.1"],
      }),
    ]);
  });

  it("rejects more than five attachments across existing and new drafts", () => {
    const existing = [
      existingAttachment("existing-1"),
      existingAttachment("existing-2"),
      existingAttachment("existing-3"),
      existingAttachment("existing-4"),
    ];

    const result = validateDraftFiles(
      [file("new-1.txt", "text/plain"), file("new-2.txt", "text/plain")],
      existing,
      allSupported,
    );

    expect(result.errors).toEqual([
      expect.objectContaining({
        code: "too_many",
      }),
    ]);
  });

  it("rejects a single attachment larger than 20 MB", () => {
    const result = validateDraftFiles(
      [file("large.pdf", "application/pdf", 20 * 1024 * 1024 + 1)],
      [],
      allSupported,
    );

    expect(result.errors).toEqual([
      expect.objectContaining({
        code: "too_large",
        fileName: "large.pdf",
      }),
    ]);
  });

  it("rejects attachments larger than 50 MB in total", () => {
    const existing = [existingAttachment("existing", 30 * 1024 * 1024)];
    const result = validateDraftFiles(
      [file("large.pdf", "application/pdf", 20 * 1024 * 1024 + 1)],
      existing,
      allSupported,
    );

    expect(result.errors).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          code: "total_too_large",
        }),
      ]),
    );
  });

  it("requires attachment records to include a display name", () => {
    expect(
      requireDisplayName({
        attachment_id: "att-1",
        display_name: "diagram.png",
        kind: "image",
        mime_type: "image/png",
        size_bytes: 1024,
        status: "stored",
      }),
    ).toBe("diagram.png");
  });
});
