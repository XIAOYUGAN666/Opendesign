import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import KnowledgeAdminPage from "../features/admin/pages/KnowledgeAdminPage";
import { jsonResponse } from "./chat-harness";

const nativePickerMocks = vi.hoisted(() => ({
  isNativeDesktop: vi.fn(() => true),
  pickKnowledgeFiles: vi.fn(async () => ["D:\\资料\\案例.md"]),
  pickKnowledgeDirectory: vi.fn(async () => "D:\\资料\\知识库"),
}));

vi.mock("../features/admin/knowledge/nativeDialog", () => nativePickerMocks);

function mockKnowledgeFetch() {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";
    if (url.endsWith("/api/admin/knowledge/sources") && method === "GET") {
      return jsonResponse({
        items: [
          {
            id: "source-1",
            source_type: "file",
            display_name: "案例2 柔性光伏支架.pdf",
            uri: "file:///case.pdf",
            enabled: true,
            status: "indexed",
            chunk_count: 12,
            updated_at: "2026-05-27T17:12:00Z",
          },
        ],
      });
    }
    if (url.endsWith("/api/admin/knowledge/retrieval-test") && method === "POST") {
      return jsonResponse({
        query: "支架",
        hits: [
          {
            chunk_id: "c1",
            content: "命中片段",
            citation: "case.pdf p.1",
            combined_score: 0.9,
          },
        ],
      });
    }
    if (url.endsWith("/api/admin/knowledge/urls") && method === "POST") {
      return jsonResponse({ summary: { file: 0, directory: 0, url: 1 }, items: [] });
    }
    if (url.endsWith("/api/admin/knowledge/files/import-paths") && method === "POST") {
      return jsonResponse({ summary: { file: 1, directory: 0, url: 0 }, items: [] });
    }
    if (url.endsWith("/api/admin/knowledge/directories") && method === "POST") {
      return jsonResponse({ summary: { file: 0, directory: 1, url: 0 }, items: [] });
    }
    if (url.endsWith("/api/admin/knowledge/sources/source-1/parse") && method === "POST") {
      return jsonResponse({ job: { id: "parse-1", status: "queued" } });
    }
    if (url.endsWith("/api/admin/knowledge/sources/source-1") && method === "DELETE") {
      return jsonResponse({ ok: true });
    }
    if (url.endsWith("/api/admin/knowledge/jobs")) {
      return jsonResponse({ items: [] });
    }
    if (url.endsWith("/api/admin/knowledge/logs")) {
      return jsonResponse({ items: [] });
    }
    if (url.endsWith("/api/admin/knowledge/config")) {
      return jsonResponse({
        chunk_size: 1000,
        chunk_overlap: 150,
        similarity_threshold: 0.2,
        vector_weight: 0.3,
        top_k: 8,
      });
    }
    throw new Error(`Unexpected request: ${method} ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("Knowledge workbench", () => {
  it("renders source tabs and loaded file rows in Chinese", async () => {
    mockKnowledgeFetch();
    render(<KnowledgeAdminPage />);

    expect(screen.getByRole("heading", { name: "知识库" })).toBeInTheDocument();
    expect(await screen.findByRole("tab", { name: /文件/ })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /目录/ })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /网址/ })).toBeInTheDocument();
    expect(screen.getByText("案例2 柔性光伏支架.pdf")).toBeInTheDocument();
    expect(screen.queryByText("System health")).toBeNull();
  });

  it("opens url dialog and submits one url per line", async () => {
    const fetchMock = mockKnowledgeFetch();
    render(<KnowledgeAdminPage />);

    fireEvent.click(await screen.findByRole("tab", { name: /网址/ }));
    fireEvent.click(screen.getByRole("button", { name: "添加网址" }));
    fireEvent.change(screen.getByLabelText("网址"), {
      target: { value: "https://example.com/a" },
    });
    fireEvent.click(screen.getByRole("button", { name: "确定" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/urls",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({ urls: ["https://example.com/a"], parse_now: true }),
        }),
      );
    });
  });

  it("uses native file and directory pickers in the desktop app", async () => {
    const fetchMock = mockKnowledgeFetch();
    render(<KnowledgeAdminPage />);

    fireEvent.click(await screen.findByRole("button", { name: "添加文件" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/files/import-paths",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({ paths: ["D:\\资料\\案例.md"], parse_now: true }),
        }),
      );
    });

    fireEvent.click(screen.getByRole("tab", { name: /目录/ }));
    fireEvent.click(screen.getByRole("button", { name: "添加目录" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/directories",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({ path: "D:\\资料\\知识库", parse_now: true }),
        }),
      );
    });
  });

  it("can parse and delete an existing source", async () => {
    const fetchMock = mockKnowledgeFetch();
    const confirmMock = vi.spyOn(window, "confirm").mockReturnValue(true);
    render(<KnowledgeAdminPage />);

    fireEvent.click(await screen.findByRole("button", { name: "解析 案例2 柔性光伏支架.pdf" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/sources/source-1/parse",
        expect.objectContaining({ method: "POST" }),
      );
    });

    fireEvent.click(screen.getByRole("button", { name: "删除 案例2 柔性光伏支架.pdf" }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/sources/source-1",
        expect.objectContaining({ method: "DELETE" }),
      );
    });
    expect(confirmMock).toHaveBeenCalled();
    confirmMock.mockRestore();
  });

  it("saves editable retrieval configuration", async () => {
    const fetchMock = mockKnowledgeFetch();
    render(<KnowledgeAdminPage />);

    const chunkSize = await screen.findByLabelText("分块大小");
    fireEvent.change(chunkSize, { target: { value: "800" } });
    fireEvent.click(screen.getByRole("button", { name: "保存配置" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/config",
        expect.objectContaining({
          method: "PUT",
          body: JSON.stringify({
            chunk_size: 800,
            chunk_overlap: 150,
            similarity_threshold: 0.2,
            vector_weight: 0.3,
            top_k: 8,
          }),
        }),
      );
    });
  });
});
