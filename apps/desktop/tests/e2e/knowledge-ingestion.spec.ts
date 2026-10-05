import { expect, test, type Page, type Route } from "@playwright/test";

const API_ORIGIN = "http://127.0.0.1:8124";
const BASE_ID = "11111111-1111-4111-8111-111111111111";
const DOCUMENT_ID = "22222222-2222-4222-8222-222222222222";
const VERSION_ID = "33333333-3333-4333-8333-333333333333";
const CONFIRM_JOB_ID = "44444444-4444-4444-8444-444444444444";
const RETRY_JOB_ID = "55555555-5555-4555-8555-555555555555";
const DELETION_ID = "66666666-6666-4666-8666-666666666666";
const NOW = "2026-09-12T00:00:00Z";

type FixtureState = {
  baseExists: boolean;
  name: string;
  documents: boolean;
  jobs: Map<string, Record<string, unknown>>;
};

function baseSummary(state: FixtureState) {
  return {
    id: BASE_ID,
    name: state.name,
    description: null,
    sortOrder: 0,
    state: "active",
    documentCount: state.documents ? 1 : 0,
    processingCount: 0,
    failedCount: 0,
    createdAt: NOW,
    updatedAt: NOW,
  };
}

function documentSummary() {
  return {
    id: DOCUMENT_ID,
    knowledgeBaseId: BASE_ID,
    sourceKind: "web_page",
    displayName: "公开工程页面",
    displayUrl: "https://example.com/engineering",
    currentVersionId: VERSION_ID,
    state: "active",
    createdAt: NOW,
    updatedAt: NOW,
  };
}

function ingestion(
  id: string,
  stage: string,
  overrides: Record<string, unknown> = {},
) {
  return {
    id,
    knowledgeBaseId: BASE_ID,
    documentId: stage === "published" ? DOCUMENT_ID : null,
    sourceKind: "web_page",
    displayName: id === RETRY_JOB_ID ? "重试页面" : "公开工程页面",
    stage,
    progress:
      stage === "published" ? 100 : stage === "retryable_failed" ? 45 : 15,
    attempt: 1,
    segmentCount: stage === "awaiting_confirmation" ? 6 : null,
    confirmationRequired: stage === "awaiting_confirmation",
    errorCategory: stage === "retryable_failed" ? "mineru_unavailable" : null,
    createdAt: NOW,
    updatedAt: NOW,
    ...overrides,
  };
}

async function json(route: Route, payload: unknown, status = 200) {
  await route.fulfill({
    body: JSON.stringify(payload),
    contentType: "application/json",
    status,
  });
}

async function installKnowledgeFixture(page: Page) {
  const state: FixtureState = {
    baseExists: false,
    name: "",
    documents: false,
    jobs: new Map(),
  };

  await page.route(`${API_ORIGIN}/**`, async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const method = request.method();

    if (path === "/ok") return json(route, { ok: true });
    if (path === "/api/v1/knowledge-ingestion-policy") {
      return json(route, {
        acceptedExtensions: [
          ".docx",
          ".jpeg",
          ".jpg",
          ".pdf",
          ".png",
          ".pptx",
          ".webp",
        ],
        maxFilesPerSelection: 20,
        maxLocalSourceBytes: 2147483648,
        providerSubmissionBytes: 52428800,
        providerSubmissionPages: 600,
        pdfAutoSegmentation: true,
        segmentConfirmationThreshold: 5,
      });
    }
    if (path === "/api/v1/knowledge-bases" && method === "GET") {
      return json(route, state.baseExists ? [baseSummary(state)] : []);
    }
    if (path === "/api/v1/knowledge-bases" && method === "POST") {
      const body = request.postDataJSON() as { name: string };
      state.baseExists = true;
      state.name = body.name;
      return json(route, baseSummary(state), 201);
    }
    if (path === `/api/v1/knowledge-bases/${BASE_ID}` && method === "GET") {
      if (!state.baseExists) return json(route, { detail: "not found" }, 404);
      return json(route, {
        ...baseSummary(state),
        documents: state.documents ? [documentSummary()] : [],
      });
    }
    if (path === `/api/v1/knowledge-bases/${BASE_ID}` && method === "PATCH") {
      state.name = (request.postDataJSON() as { name: string }).name;
      return json(route, baseSummary(state));
    }
    if (path === `/api/v1/knowledge-bases/${BASE_ID}` && method === "DELETE") {
      state.baseExists = false;
      state.documents = false;
      return json(route, {
        id: DELETION_ID,
        knowledgeBaseId: BASE_ID,
        documentId: null,
        state: "deleted",
        errorCategory: null,
        createdAt: NOW,
        updatedAt: NOW,
      });
    }
    if (path.endsWith("/url-ingestions") && method === "POST") {
      const body = request.postDataJSON() as { url: string };
      const retryable = body.url.includes("retry");
      const job = retryable
        ? ingestion(RETRY_JOB_ID, "retryable_failed")
        : ingestion(CONFIRM_JOB_ID, "awaiting_confirmation");
      state.jobs.set(job.id as string, job);
      return json(route, job, 202);
    }
    const ingestionMatch = path.match(
      /^\/api\/v1\/knowledge-ingestions\/([^/]+)(?:\/(confirm|retry))?$/u,
    );
    if (ingestionMatch) {
      const [, id, action] = ingestionMatch;
      if (method === "POST" && action === "confirm") {
        const job = ingestion(id, "mineru_processing", {
          progress: 40,
          segmentCount: 6,
        });
        state.jobs.set(id, job);
        return json(route, job);
      }
      if (method === "POST" && action === "retry") {
        const job = ingestion(id, "accepted", { attempt: 2, progress: 5 });
        state.jobs.set(id, job);
        return json(route, job);
      }
      if (method === "GET") {
        const current = state.jobs.get(id);
        if (!current) return json(route, { detail: "not found" }, 404);
        const published = ingestion(id, "published", {
          attempt: current.attempt,
        });
        state.jobs.set(id, published);
        state.documents = true;
        return json(route, published);
      }
    }
    if (
      path === `/api/v1/knowledge-bases/${BASE_ID}/documents/${DOCUMENT_ID}` &&
      method === "GET"
    ) {
      return json(route, {
        ...documentSummary(),
        versions: [
          {
            id: VERSION_ID,
            versionNumber: 1,
            sourceMimeType: "text/html",
            sourceSizeBytes: 4096,
            segmented: true,
            segmentCount: 6,
            blockCount: 12,
            chunkCount: 7,
            pointCount: 7,
            publishState: "published",
            createdAt: NOW,
            publishedAt: NOW,
          },
        ],
      });
    }
    if (
      path === `/api/v1/knowledge-bases/${BASE_ID}/documents/${DOCUMENT_ID}` &&
      method === "DELETE"
    ) {
      state.documents = false;
      return json(route, {
        id: DELETION_ID,
        knowledgeBaseId: BASE_ID,
        documentId: DOCUMENT_ID,
        state: "deleted",
        errorCategory: null,
        createdAt: NOW,
        updatedAt: NOW,
      });
    }
    return json(route, { detail: "fixture route missing" }, 404);
  });
}

test("runs the static knowledge URL, confirmation, retry, detail and deletion contract", async ({
  page,
}) => {
  await installKnowledgeFixture(page);
  await page.goto("/knowledge");

  const navigation = page.getByRole("navigation", { name: "主导航" });
  await expect(navigation.getByText("知识库", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "新建知识库" }).click();
  await page.getByLabel("名称").fill("结构知识库");
  await page.getByRole("button", { name: "保存" }).click();
  await expect(page).toHaveURL(
    new RegExp(`/knowledge\\?base=${BASE_ID}$`, "u"),
  );
  await expect(page.getByRole("heading", { name: "结构知识库" })).toBeVisible();
  await expect(page.getByText(/源数据会离开本机/u)).toBeVisible();

  await page.getByRole("button", { name: "添加网页链接" }).click();
  await page.getByLabel("HTTPS 地址").fill("https://example.com/engineering");
  await page.getByRole("button", { name: "开始处理" }).click();
  await page.getByRole("button", { name: "确认分段处理" }).click();
  await expect(
    page.getByText(/增加解析、嵌入时间和外部服务用量/u),
  ).toBeVisible();
  await page.getByRole("button", { name: "确认并继续" }).click();
  await expect(page.getByText("已发布")).toBeVisible({ timeout: 5_000 });
  await expect(page.getByRole("cell", { name: "公开工程页面" })).toBeVisible();

  await page.getByRole("button", { name: "查看详情" }).click();
  await expect(page.getByText("12 块 · 7 分块 · 7 向量")).toBeVisible();
  await page.getByRole("button", { name: "Close" }).click();

  await page.getByRole("button", { name: "添加网页链接" }).click();
  await page.getByLabel("HTTPS 地址").fill("https://example.com/retry");
  await page.getByRole("button", { name: "开始处理" }).click();
  await expect(page.getByText("MinerU 暂时不可用")).toBeVisible();
  await page.getByRole("button", { name: "重试" }).click();
  await expect(page.getByText("已发布")).toHaveCount(2, { timeout: 5_000 });

  await page.reload();
  await expect(page).toHaveURL(
    new RegExp(`/knowledge\\?base=${BASE_ID}$`, "u"),
  );
  await expect(page.getByRole("heading", { name: "结构知识库" })).toBeVisible();

  await page.getByRole("button", { name: "删除文档" }).click();
  await page.getByRole("button", { name: "确认删除" }).click();
  await expect(page.getByText("还没有文档。")).toBeVisible();
  await page.getByRole("button", { name: "删除知识库" }).click();
  await page.getByRole("button", { name: "确认删除" }).click();
  await expect(page).toHaveURL(/\/knowledge$/u);
  await expect(page.getByText("还没有知识库")).toBeVisible();
  await expect(page.locator("body")).not.toContainText("C:\\");
  await expect(page.locator("body")).not.toContainText("sk-");
});
