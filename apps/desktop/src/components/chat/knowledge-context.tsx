import Ajv2020 from "ajv/dist/2020";
import { Badge } from "@/components/ui/badge";
import {
  formatKnowledgeLocation,
  safeKnowledgeText,
} from "@/components/knowledge/shared/source-location";
import type {
  KnowledgeContext,
  KnowledgeSourceReview,
} from "@/lib/agent-server/generated/presentation-contract";
import schema from "@/lib/agent-server/generated/presentation-contract.schema.json";

const ajv = new Ajv2020({ strict: false, validateFormats: false });
const validateContext = ajv.compile<KnowledgeContext>({
  $defs: schema.$defs,
  $ref: "#/$defs/KnowledgeContext",
});
const validateReview = ajv.compile<KnowledgeSourceReview>({
  $defs: schema.$defs,
  $ref: "#/$defs/KnowledgeSourceReview",
});

export function parseKnowledgeContext(value: unknown): KnowledgeContext | null {
  let candidate = value;
  if (typeof value === "string") {
    if (value.length > 128_000) return null;
    try {
      candidate = JSON.parse(value);
    } catch {
      return null;
    }
  }
  return validateContext(candidate) ? candidate : null;
}

export function findKnowledgeSourceStatus(
  messages: readonly unknown[],
  toolCallId: string,
): KnowledgeSourceReview["status"] | undefined {
  for (let index = messages.length - 1; index >= 0; index--) {
    const message = messages[index];
    if (
      !message ||
      typeof message !== "object" ||
      !("response_metadata" in message)
    )
      continue;
    const metadata = message.response_metadata;
    if (
      !metadata ||
      typeof metadata !== "object" ||
      !("knowledge_source_review" in metadata)
    )
      continue;
    const reviews = metadata.knowledge_source_review;
    if (!Array.isArray(reviews)) continue;
    const review = reviews.find(
      (item) => validateReview(item) && item.taskToolCallId === toolCallId,
    );
    if (review) return review.status;
  }
}

const gapLabels: Record<string, string> = {
  citation_budget_exhausted: "仍有原文需要继续核对",
  visual_budget_exhausted: "仍有图像需要继续核对",
  visual_reference_unavailable: "部分图像当前无法读取",
  catalog_coverage_incomplete: "目录遍历尚未覆盖全部范围",
  citation_not_verified: "部分原文引用无法核验",
  quote_not_verified: "未能逐字核对引文",
  no_evidence: "当前范围内未找到可引用的证据",
  evidence_unavailable: "证据当前无法复核",
  retrieval_unavailable: "当前无法检索知识库",
};

export function KnowledgeContextView({
  context,
  sourceStatus,
}: {
  context: KnowledgeContext;
  sourceStatus?: KnowledgeSourceReview["status"];
}) {
  if (sourceStatus === "revoked" || sourceStatus === "recheck_required") {
    return (
      <div className="space-y-2" data-slot="knowledge-context">
        <Badge variant="status" tone="warning">
          {sourceStatus === "revoked" ? "证据已撤销" : "证据待复核"}
        </Badge>
        <p className="text-muted-foreground">
          请发起新的知识库研究以获取当前证据。
        </p>
      </div>
    );
  }
  const pending =
    (context.pendingCitations?.length ?? 0) +
    (context.pendingVisuals?.length ?? 0);
  const locations = [
    ...new Set(
      context.citations?.map(({ location }) =>
        formatKnowledgeLocation(location),
      ),
    ),
  ];
  const visuals = [
    ...new Set(
      context.visuals?.map(({ location }) => formatKnowledgeLocation(location)),
    ),
  ];
  return (
    <div className="min-w-0 space-y-3" data-slot="knowledge-context">
      <Badge
        variant="status"
        tone={context.status === "verified" ? "success" : "warning"}
      >
        {context.status === "verified"
          ? "证据已核验"
          : context.status === "partial"
            ? "部分证据已核验"
            : "暂无可核验证据"}
      </Badge>
      <p className="whitespace-pre-wrap break-words">
        {safeKnowledgeText(context.answer)}
      </p>
      {context.catalog?.length ? (
        <div>
          <h4 className="font-medium">授权目录</h4>
          {context.catalog.map(({ result }, index) => (
            <div key={index} className="mt-1 space-y-1 text-muted-foreground">
              {result.observedCount != null && (
                <p>已观察到 {result.observedCount} 项</p>
              )}
              <ul className="list-disc pl-4">
                {result.entries?.map((entry) =>
                  entry.kind === "document" || entry.kind === "base" ? (
                    <li key={entry.id}>{safeKnowledgeText(entry.name)}</li>
                  ) : null,
                )}
              </ul>
            </div>
          ))}
        </div>
      ) : null}
      {locations.length > 0 && (
        <div>
          <h4 className="font-medium">原文定位</h4>
          <ul className="mt-1 space-y-1 text-muted-foreground">
            {locations.map((location) => (
              <li key={location}>{location}</li>
            ))}
          </ul>
        </div>
      )}
      {visuals.length > 0 && (
        <p className="text-muted-foreground">
          已核验的图像来源 · {visuals.join("、")}
        </p>
      )}
      {context.requirements?.length ? (
        <div>
          <h4 className="font-medium">适用条件</h4>
          <ul className="mt-1 list-disc space-y-1 pl-4">
            {context.requirements.map((item, index) => (
              <li key={index}>{safeKnowledgeText(item)}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {context.quotes?.length ? (
        <div>
          <h4 className="font-medium">核验引文</h4>
          {context.quotes.map((quote, index) => (
            <blockquote
              key={index}
              className="mt-1 whitespace-pre-wrap break-words border-l-2 pl-2"
            >
              {safeKnowledgeText(quote.text)}
            </blockquote>
          ))}
        </div>
      ) : null}
      {context.gaps?.length ? (
        <div>
          <h4 className="font-medium">证据缺口</h4>
          <ul className="mt-1 list-disc space-y-1 pl-4 text-muted-foreground">
            {context.gaps.map((gap, index) => (
              <li key={index}>
                {gapLabels[gap] ??
                  (/^[a-z0-9_]+$/u.test(gap)
                    ? "部分证据尚未核验"
                    : safeKnowledgeText(gap))}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {pending > 0 && (
        <p className="text-muted-foreground">
          还有 {pending} 条证据可以继续核对。
        </p>
      )}
    </div>
  );
}
