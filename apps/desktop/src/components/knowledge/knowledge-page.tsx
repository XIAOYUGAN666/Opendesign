"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { useApiServerRuntime } from "@/components/api-server-provider";
import { KnowledgeEmptyState } from "@/components/knowledge/catalog/knowledge-empty-state";
import { KnowledgeFormDialog } from "@/components/knowledge/catalog/knowledge-form-dialog";
import { KnowledgeList } from "@/components/knowledge/catalog/knowledge-list";
import { DocumentTable } from "@/components/knowledge/detail/document-table";
import { KnowledgeHeader } from "@/components/knowledge/detail/knowledge-header";
import { IngestionList } from "@/components/knowledge/ingestion/ingestion-list";
import { SourcePanel } from "@/components/knowledge/ingestion/source-panel";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyTitle,
} from "@/components/ui/empty";
import { Skeleton } from "@/components/ui/skeleton";
import { useKnowledgeCatalog } from "@/hooks/use-knowledge-catalog";
import { useKnowledgeDetail } from "@/hooks/use-knowledge-detail";
import { useKnowledgeIngestions } from "@/hooks/use-knowledge-ingestions";
import { KnowledgeClient } from "@/lib/api-server/knowledge-client";
import {
  assertKnowledgeId,
  type KnowledgeIngestion,
  type KnowledgeIngestionPolicy,
} from "@/lib/api-server/knowledge-contract";
import { pickKnowledgeFiles } from "@/lib/desktop/knowledge";

function validId(value: string | null) {
  try {
    return value ? assertKnowledgeId(value) : null;
  } catch {
    return null;
  }
}

export function KnowledgePage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const api = useApiServerRuntime();
  const catalog = useKnowledgeCatalog();
  const requestedId = validId(searchParams.get("base"));
  const selectedId =
    requestedId && catalog.byId.has(requestedId) ? requestedId : null;
  const detail = useKnowledgeDetail(selectedId);
  const client = useMemo(
    () =>
      api.state.phase === "ready"
        ? new KnowledgeClient(api.state.connection)
        : null,
    [api.state],
  );
  const [policyState, setPolicyState] = useState<{
    readonly client: KnowledgeClient;
    readonly policy: KnowledgeIngestionPolicy;
  } | null>(null);
  const policy = policyState?.client === client ? policyState.policy : null;
  const [intakeJobs, setIntakeJobs] = useState<readonly KnowledgeIngestion[]>(
    [],
  );

  useEffect(() => {
    if (!client) return;
    const controller = new AbortController();
    void client
      .getIngestionPolicy({ signal: controller.signal })
      .then((nextPolicy) => setPolicyState({ client, policy: nextPolicy }))
      .catch(() => undefined);
    return () => controller.abort();
  }, [client]);

  const ingestions = useKnowledgeIngestions({
    knowledgeBaseId: selectedId,
    ingestions: intakeJobs,
    enabled: !!client,
    refreshCatalog: catalog.reload,
    refreshDetail: detail.reload,
  });

  async function addUrl(url: string) {
    if (!client || !selectedId)
      throw new Error("Knowledge service unavailable");
    const job = await client.acceptUrlIngestion(selectedId, {
      url,
      idempotencyKey: crypto.randomUUID(),
    });
    setIntakeJobs((current) => [...current, job]);
    ingestions.upsert([job]);
  }
  async function pickFiles() {
    if (!selectedId) return;
    const outcome = await pickKnowledgeFiles(selectedId, crypto.randomUUID());
    if (outcome.outcome === "accepted") {
      setIntakeJobs((current) => [...current, ...outcome.ingestions]);
      ingestions.upsert(outcome.ingestions);
    }
  }

  return (
    <div className="grid h-full min-h-0 grid-cols-1 overflow-y-auto lg:grid-cols-[18rem_minmax(0,1fr)] lg:overflow-hidden">
      <aside
        aria-label="知识库目录"
        className="flex min-w-0 flex-col gap-3 border-b p-4 lg:overflow-y-auto lg:border-r lg:border-b-0"
      >
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-2xl font-medium tracking-tight">知识库</h1>
          <KnowledgeFormDialog
            onSubmit={async (name) => {
              const created = await catalog.createBase({ name });
              router.push(`/knowledge?base=${created.id}`);
            }}
          />
        </div>
        {catalog.phase === "loading" ? (
          <div className="flex flex-col gap-2" aria-label="知识库目录加载中">
            <Skeleton className="h-14 w-full" />
            <Skeleton className="h-14 w-full" />
          </div>
        ) : catalog.phase === "unavailable" ? (
          <Alert variant="destructive">
            <AlertTitle>知识库暂时不可用</AlertTitle>
            <AlertDescription>
              <button
                type="button"
                className="underline"
                onClick={() => void catalog.reload()}
              >
                重试
              </button>
            </AlertDescription>
          </Alert>
        ) : catalog.bases.length === 0 ? (
          <KnowledgeEmptyState />
        ) : (
          <KnowledgeList bases={catalog.bases} selectedId={selectedId} />
        )}
      </aside>
      <section
        aria-label="知识库详情"
        className="min-h-0 min-w-0 overflow-y-auto p-4 sm:p-6"
      >
        {!selectedId ? (
          <Empty>
            <EmptyHeader>
              <EmptyTitle>
                {requestedId ? "找不到这个知识库" : "选择一个知识库"}
              </EmptyTitle>
              <EmptyDescription>
                {requestedId
                  ? "链接可能已过期，或知识库正在删除。"
                  : "从左侧目录选择，或新建知识库。"}
              </EmptyDescription>
            </EmptyHeader>
          </Empty>
        ) : detail.phase === "loading" || detail.phase === "idle" ? (
          <Skeleton aria-label="知识库详情加载中" className="h-64 w-full" />
        ) : detail.phase === "unavailable" || !detail.base ? (
          <Alert variant="destructive">
            <AlertTitle>知识库详情不可用</AlertTitle>
            <AlertDescription>
              <button
                type="button"
                className="underline"
                onClick={() => void detail.reload()}
              >
                重试
              </button>
            </AlertDescription>
          </Alert>
        ) : (
          <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
            <Breadcrumb>
              <BreadcrumbList>
                <BreadcrumbItem>知识库</BreadcrumbItem>
                <BreadcrumbSeparator />
                <BreadcrumbItem>
                  <BreadcrumbPage>{detail.base.name}</BreadcrumbPage>
                </BreadcrumbItem>
              </BreadcrumbList>
            </Breadcrumb>
            <KnowledgeHeader
              key={detail.base.id}
              base={detail.base}
              onRename={async (name) => {
                await catalog.patchBase(detail.base!.id, { name });
                await detail.reload();
              }}
              onDelete={async () => {
                await catalog.deleteBase(detail.base!.id);
                router.push("/knowledge");
              }}
            />
            <SourcePanel
              policy={policy}
              disabled={!client || detail.base.state !== "active"}
              onPickFiles={pickFiles}
              onAddUrl={addUrl}
            />
            <IngestionList
              jobs={ingestions.jobs}
              onConfirm={async (id) => {
                await ingestions.confirm(id);
              }}
              onRetry={async (id) => {
                await ingestions.retry(id);
              }}
            />
            <section aria-labelledby="documents-title">
              <h3 id="documents-title" className="mb-3 font-medium">
                文档
              </h3>
              {detail.base.documents.length ? (
                <DocumentTable
                  documents={detail.base.documents}
                  loadDocument={detail.loadDocument}
                  deleteDocument={async (id) => {
                    await detail.deleteDocument(id);
                  }}
                />
              ) : (
                <p className="text-sm text-muted-foreground">还没有文档。</p>
              )}
            </section>
          </div>
        )}
      </section>
    </div>
  );
}
