import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import {
  File,
  FileDownload,
  formatFileSize,
  getBase64Size,
  getFileDataKind,
  getMimeTypeIcon,
} from "../file";

describe("File Utilities", () => {
  it("formats file sizes correctly", () => {
    expect(formatFileSize(0)).toBe("0 B");
    expect(formatFileSize(500)).toBe("500 B");
    expect(formatFileSize(1024)).toBe("1.0 KB");
    expect(formatFileSize(1572864)).toBe("1.5 MB");
    expect(formatFileSize(-1)).toBe("");
    expect(formatFileSize(undefined)).toBe("");
  });

  it("calculates base64 byte size", () => {
    // "SGVsbG8=" represents "Hello" (5 bytes)
    expect(getBase64Size("SGVsbG8=")).toBe(5);
  });

  it("detects file data kinds", () => {
    expect(getFileDataKind("https://example.com/file.pdf")).toBe("url");
    expect(getFileDataKind("blob:http://localhost/123")).toBe("url");
    expect(getFileDataKind("data:text/plain;base64,123")).toBe("base64");
    expect(getFileDataKind("some-id", "id")).toBe("id");
    expect(getFileDataKind(undefined)).toBe("unknown");
  });

  it("selects correct mime type icons", () => {
    expect(getMimeTypeIcon("application/pdf")).toBeDefined();
    expect(getMimeTypeIcon("application/json")).toBeDefined();
    expect(getMimeTypeIcon("image/png")).toBeDefined();
    expect(getMimeTypeIcon("audio/mp3")).toBeDefined();
    expect(getMimeTypeIcon("unknown/type")).toBeDefined();
  });
});

describe("File Component", () => {
  it("renders filename and formatted size", () => {
    render(
      <File
        filename="report.pdf"
        mimeType="application/pdf"
        bytes={2048}
        data="https://example.com/report.pdf"
      />
    );

    expect(screen.getByText("report.pdf")).toBeInTheDocument();
    expect(screen.getByText("2.0 KB")).toBeInTheDocument();
  });

  it("renders download button for valid url", () => {
    render(
      <FileDownload
        data="https://example.com/report.pdf"
        filename="report.pdf"
      />
    );

    const link = screen.getByRole("link");
    expect(link).toHaveAttribute("href", "https://example.com/report.pdf");
    expect(link).toHaveAttribute("download", "report.pdf");
  });

  it("does not render download link for id sourceType", () => {
    const { container } = render(
      <FileDownload
        data="file-id-123"
        filename="report.pdf"
        sourceType="id"
      />
    );

    expect(container.firstChild).toBeNull();
  });
});
