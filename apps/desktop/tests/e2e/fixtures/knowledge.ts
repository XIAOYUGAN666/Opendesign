/** Deterministic UI fixture; no provider, persistence or native proof. */
import { type Page, type Route } from "@playwright/test";
import { readFileSync } from "node:fs";
import path from "node:path";
export const BASE = "11111111-1111-4111-8111-111111111111",
  DOC = "22222222-2222-4222-8222-222222222222",
  VERSION = "33333333-3333-4333-8333-333333333333",
  ASSET = "44444444-4444-4444-8444-444444444444";
const NOW = "2026-11-02T00:00:00Z",
  ORIGIN = "http://127.0.0.1:8124";
const png = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aQWQAAAAASUVORK5CYII=",
  "base64",
);
const id = (index: number) =>
  `aaaaaaaa-aaaa-4aaa-8aaa-${String(index).padStart(12, "0")}`;
export async function installKnowledgeFixture(page: Page) {
  const base = {
    id: BASE,
    name: "木结构设计规范",
    description: null,
    sortOrder: 0,
    state: "active",
    documentCount: 2,
    processingCount: 0,
    failedCount: 0,
    createdAt: NOW,
    updatedAt: NOW,
  };
  const otherBase = {
    ...base,
    id: id(80),
    name: "连接节点资料",
    sortOrder: 1,
    documentCount: 0,
  };
  const document = {
    id: DOC,
    knowledgeBaseId: BASE,
    displayName: "完整文档.pdf",
    displayUrl: null,
    sourceKind: "local_file",
    currentVersionId: VERSION,
    indexCoverage: "complete",
    effectiveTemplate: "general",
    publishedTemplate: "general",
    state: "active",
    enabled: true,
    revision: 1,
    chunkCount: 16,
    sourceMimeType: "application/pdf",
    sourceSizeBytes: 1200,
    latestIngestion: null,
    createdAt: NOW,
    updatedAt: NOW,
  };
  const second = {
    ...document,
    id: id(99),
    displayName: "处理中的文件.pdf",
    publishedTemplate: null,
    currentVersionId: null,
    indexCoverage: null,
    chunkCount: null,
    enabled: false,
    latestIngestion: {
      id: id(100),
      knowledgeBaseId: BASE,
      documentId: id(99),
      sourceKind: "local_file",
      displayName: "处理中的文件.pdf",
      stage: "mineru_processing",
      progress: 30,
      attempt: 1,
      segmentCount: 6,
      errorCategory: null,
      createdAt: NOW,
      updatedAt: NOW,
    },
  };
  const documents = [document, second];
  const names = [
    "text",
    "title",
    "list",
    "index",
    "image",
    "chart",
    "table",
    "equation",
    "code",
    "algorithm",
    "seal",
    "page_header",
    "page_footer",
    "page_number",
    "page_footnote",
    "page_aside_text",
  ];
  let chunks = names.map((type, index) => {
    const kind = ["image", "seal"].includes(type)
      ? "image"
      : type === "chart"
        ? "chart"
        : type === "table"
          ? "table"
          : type === "equation"
            ? "formula"
            : ["code", "algorithm"].includes(type)
              ? "code"
              : type.startsWith("page_")
                ? "auxiliary"
                : "text_chunk";
    const content =
      kind === "image"
        ? { kind, assetIds: [ASSET] }
        : kind === "chart"
          ? { kind, assetIds: [ASSET], caption: "Chart caption" }
          : kind === "table"
            ? {
                kind,
                html: '<table><tr><th colspan="2">Table</th></tr><tr><td rowspan="2">Cell A</td><td>Cell B</td></tr><tr><td>Cell C</td></tr></table>',
                assetIds: [],
              }
            : kind === "formula"
              ? { kind, latex: "E=mc^2", assetIds: [] }
              : kind === "code"
                ? {
                    kind,
                    text:
                      `# ${type}\nvalue = 42\n` + "print(value)\n".repeat(80),
                    language: "python",
                  }
                : kind === "auxiliary"
                  ? {
                      kind,
                      role: type,
                      text:
                        `${type} ` + "Auxiliary source content. ".repeat(40),
                    }
                  : {
                      kind,
                      text: `${type} ` + "Document source content. ".repeat(40),
                      structure: [],
                    };
    return {
      chunkId: id(index + 1),
      versionId: VERSION,
      revision: 1,
      pointKind: kind,
      enabled: true,
      content,
      contentAssetId: null,
      location: { kind: "page", physicalPage: (index % 3) + 1 },
      sourceLinks: [
        {
          pageIndex: index % 3,
          bbox: [100, 100, 700, 400],
          coordinateSpace: "normalized_1000",
        },
      ],
      editableFields:
        kind === "image"
          ? []
          : kind === "table"
            ? ["html"]
            : kind === "formula"
              ? ["latex"]
              : kind === "chart"
                ? ["caption"]
                : ["text"],
      origin: "parsed",
    };
  });
  const operations = new Map<string, unknown>();
  let nextOperation = 200;
  async function json(route: Route, payload: unknown, status = 200) {
    await route.fulfill({
      status,
      contentType: "application/json",
      body: JSON.stringify(payload),
    });
  }
  await page.route(`${ORIGIN}/**`, async (route) => {
    const request = route.request(),
      url = new URL(request.url()),
      p = url.pathname,
      m = request.method();
    if (!p.includes("knowledge")) return route.fallback();
    if (p.endsWith("knowledge-ingestion-policy"))
      return json(route, {
        formats: [
          {
            extension: ".html",
            mimeType: "text/html",
            parserRoute: "MinerU-HTML",
            nativeLocationKind: "web",
            visualCapability: "provider_assets",
          },
          {
            extension: ".pdf",
            mimeType: "application/pdf",
            parserRoute: "vlm",
            nativeLocationKind: "page",
            visualCapability: "page_and_region",
          },
        ],
        maxFilesPerSelection: 20,
        maxLocalSourceBytes: 2147483648,
        providerSubmissionBytes: 52428800,
        providerSubmissionPages: 600,
        pdfAutoSegmentation: true,
      });
    if (p.endsWith("knowledge-bases/order")) {
      if (m === "PUT") {
        const ids = request.postDataJSON().baseIds;
        for (const item of [base, otherBase])
          item.sortOrder = ids.indexOf(item.id);
      }
      return json(route, {
        baseIds: [base, otherBase]
          .sort((a, b) => a.sortOrder - b.sortOrder)
          .map((item) => item.id),
        orderRevision: "a".repeat(64),
      });
    }
    if (p.endsWith("knowledge-bases") && m === "GET")
      return json(route, [base, otherBase]);
    if (p === `/api/v1/knowledge-bases/${BASE}`) {
      if (m === "PATCH") {
        base.name = request.postDataJSON().name;
        return json(route, base);
      }
      return json(route, {
        ...base,
        documentCount: documents.length,
        documents,
      });
    }
    if (p === `/api/v1/knowledge-bases/${BASE}/documents/${DOC}/chunking`) {
      if (m === "PUT")
        document.effectiveTemplate =
          request.postDataJSON().template ?? "general";
      const name = document.effectiveTemplate;
      return json(route, {
        template: name === "general" ? null : name,
        compatible: ["general", "laws"],
        effective: { name, kind: name === "laws" ? "title" : "general" },
        published: { name: "general", kind: "general" },
      });
    }
    if (p.includes("/knowledge-operations/"))
      return json(
        route,
        operations.get(p.split("/").pop()!) ?? {},
        operations.has(p.split("/").pop()!) ? 200 : 404,
      );
    if (p.endsWith("/ingestions"))
      return json(
        route,
        documents.flatMap((doc) =>
          doc.latestIngestion ? [doc.latestIngestion] : [],
        ),
      );
    if (p.includes("/knowledge-ingestions/")) {
      const job = second.latestIngestion;
      if (p.endsWith("/cancel")) {
        job.stage = "canceled";
        job.progress = 30;
      }
      if (p.endsWith("/retry")) {
        job.stage = "mineru_processing";
        job.attempt++;
      }
      return json(route, job);
    }
    if (p.includes("/assets/")) {
      const isImage = p.endsWith(ASSET);
      const bytes = isImage
        ? png
        : readFileSync(
            path.join(process.cwd(), "tests/e2e/fixtures/knowledge-source.pdf"),
          );
      const range = request.headers().range?.match(/^bytes=(\d+)-(\d*)$/);
      const start = range ? Number(range[1]) : 0,
        end = range
          ? Math.min(
              range[2] ? Number(range[2]) : bytes.length - 1,
              bytes.length - 1,
            )
          : bytes.length - 1;
      return route.fulfill({
        status: range ? 206 : 200,
        body: bytes.subarray(start, end + 1),
        contentType: isImage ? "image/png" : "application/pdf",
        headers: {
          ETag: `"${"b".repeat(64)}"`,
          "Accept-Ranges": "bytes",
          "Content-Length": String(end - start + 1),
          ...(range
            ? { "Content-Range": `bytes ${start}-${end}/${bytes.length}` }
            : {}),
        },
      });
    }
    if (p.includes("/previews/"))
      return json(route, {
        status: "ready",
        kind: "pdf",
        assetId: id(150),
        pageCount: 3,
        reason: null,
      });
    if (p.endsWith("/info"))
      return json(route, {
        document: { ...document, versions: [] },
        startedAt: NOW,
        finishedAt: NOW,
        logs: [
          { time: NOW, stage: "published", attempt: 1, errorCategory: null },
        ],
      });
    if (p.endsWith("/chunks")) {
      const kinds = url.searchParams.getAll("pointKinds"),
        enabled = url.searchParams.getAll("enabled"),
        search = url.searchParams.get("search") ?? "";
      const searchRows = chunks.filter((row) =>
        JSON.stringify(row.content)
          .toLowerCase()
          .includes(search.toLowerCase()),
      );
      const typeOK = (row: (typeof chunks)[number]) =>
          !kinds.length || kinds.includes(row.pointKind),
        statusOK = (row: (typeof chunks)[number]) =>
          !enabled.length || enabled.includes(String(row.enabled));
      const filtered = searchRows.filter((row) => typeOK(row) && statusOK(row)),
        pageNumber = Number(url.searchParams.get("page") ?? 1),
        pageSize = Number(url.searchParams.get("pageSize") ?? 10);
      return json(route, {
        knowledgeBaseId: BASE,
        documentId: DOC,
        versionId: document.currentVersionId,
        items: filtered.slice(
          (pageNumber - 1) * pageSize,
          pageNumber * pageSize,
        ),
        total: chunks.length,
        filteredTotal: filtered.length,
        page: pageNumber,
        pageSize,
        facets: {
          type: [...new Set(chunks.map((row) => row.pointKind))].map(
            (value) => ({
              value,
              count: searchRows.filter(
                (row) => statusOK(row) && row.pointKind === value,
              ).length,
            }),
          ),
          status: [true, false].map((value) => ({
            value: value ? "enabled" : "disabled",
            count: searchRows.filter(
              (row) => typeOK(row) && row.enabled === value,
            ).length,
          })),
        },
      });
    }
    if (p.endsWith("/chunk-mutations")) {
      const command = request.postDataJSON(),
        operationId = id(nextOperation++),
        items: unknown[] = [];
      for (const target of command.targets ?? []) {
        const row = chunks.find((row) => row.chunkId === target.chunkId);
        if (row) {
          row.enabled = command.action === "enable";
          row.revision++;
          items.push({ targetId: row.chunkId, state: "applied", reason: null });
        }
      }
      if (command.action === "delete")
        chunks = chunks.filter(
          (row) =>
            !(command.targets ?? []).some(
              (target: { chunkId: string }) => target.chunkId === row.chunkId,
            ),
        );
      if (command.patch) {
        const row = chunks.find((row) => row.chunkId === command.patch.chunkId);
        if (row) {
          Object.assign(row.content, command.patch.fields);
          row.revision++;
          items.push({ targetId: row.chunkId, state: "applied", reason: null });
        }
      }
      const result = {
        operationId,
        state: "applied",
        items,
        publishedVersionId: VERSION,
        errorCategory: null,
      };
      operations.set(operationId, result);
      return json(route, result, 202);
    }
    if (p === `/api/v1/knowledge-bases/${BASE}/documents/${DOC}`) {
      if (m === "PATCH") {
        const body = request.postDataJSON();
        if (typeof body.displayName === "string")
          document.displayName = body.displayName;
        if (typeof body.enabled === "boolean") document.enabled = body.enabled;
        document.revision++;
        return json(route, { ...document, versions: [] });
      }
      return json(route, { ...document, versions: [] });
    }
    return json(route, { detail: "fixture route absent" }, 404);
  });
  return {
    base,
    document,
    second,
    get chunks() {
      return chunks;
    },
    setStage(stage: string) {
      second.latestIngestion.stage = stage;
      second.latestIngestion.progress = stage === "published" ? 100 : 30;
    },
  };
}
