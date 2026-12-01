import Ajv2020 from "ajv/dist/2020";
import DOMPurify from "dompurify";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useId } from "react";
import { Badge } from "@/components/ui/badge";
import {
  formatKnowledgeLocation,
  knowledgeReferenceUrl,
  parseKnowledgeLocations,
  safeKnowledgeText,
} from "@/features/knowledge/components/shared/source-location";
import type {
  KnowledgeContext,
  KnowledgeDelivery,
  KnowledgeSourceReview,
} from "@/features/chat/generated/presentation-contract";
import schema from "@/features/chat/generated/presentation-contract.schema.json";

const ajv = new Ajv2020({ strict: false, validateFormats: false });
const validateContext = ajv.compile<KnowledgeContext>({
  $defs: schema.$defs,
  $ref: "#/$defs/KnowledgeContext",
});
const validateReview = ajv.compile<KnowledgeSourceReview>({
  $defs: schema.$defs,
  $ref: "#/$defs/KnowledgeSourceReview",
});

const validateDelivery = ajv.compile<KnowledgeDelivery>({
  $defs: schema.$defs,
  $ref: "#/$defs/KnowledgeDelivery",
});

export function parseKnowledgeDelivery(
  value: unknown,
): KnowledgeDelivery | null {
  if (typeof value === "string") {
    if (value.length > 128_000) return null;
    try {
      value = JSON.parse(value);
    } catch {
      return null;
    }
  }
  return validateDelivery(value) ? value : null;
}

type Citation = NonNullable<KnowledgeDelivery["citations"]>[number];
type Finding = NonNullable<KnowledgeDelivery["items"]>[number];
type SourceText = NonNullable<KnowledgeDelivery["source_texts"]>[number];

function FindingWithSources({
  finding,
  citations,
  sources,
  prefix,
}: {
  finding: Finding;
  citations: readonly Citation[];
  sources: readonly SourceText[];
  prefix: string;
}) {
  const value =
    finding.value == null
      ? ""
      : `${finding.value}${finding.unit ? ` ${finding.unit}` : ""}`;
  const sourcePosition = sources.findIndex(
    (source) => source.id === finding.source_text_id,
  );
  return (
    <div className="space-y-1.5">
      <p className="leading-relaxed">
        {safeKnowledgeText(finding.claim)}
        {finding.evidence_ids.map((id) => {
          const index = citations.findIndex(
            (citation) => citation.evidence_id === id,
          );
          if (index === -1) return null;
          const number = index + 1;
          return (
            <a
              key={id}
              className="ms-1 whitespace-nowrap font-medium text-primary underline underline-offset-2"
              aria-label={`查看证据来源 ${number}`}
              href={`#${prefix}-source-${number}`}
            >
              [{number}]
            </a>
          );
        })}
      </p>
      {sourcePosition >= 0 && (
        <a
          className="text-primary underline underline-offset-2"
          href={`#${prefix}-transcript-${sourcePosition + 1}`}
        >
          查看完整原文 {sourcePosition + 1}
        </a>
      )}
      {value.length > 160 ? (
        <details>
          <summary className="cursor-pointer">查看完整交付内容</summary>
          <pre className="max-h-80 overflow-auto whitespace-pre-wrap wrap-anywhere rounded-md bg-muted p-3 text-xs">
            {safeKnowledgeText(value)}
          </pre>
        </details>
      ) : (
        value &&
        !finding.claim.includes(value) && (
          <p className="text-sm">{safeKnowledgeText(value)}</p>
        )
      )}
      {(
        [
          ["适用条件", finding.conditions],
          ["例外", finding.exceptions],
        ] as const
      ).map(([title, values]) =>
        values?.length ? (
          <dl
            key={title}
            className="text-xs leading-relaxed text-muted-foreground"
          >
            <dt className="font-medium">{title}</dt>
            {[...new Set(values)].map((value) => (
              <dd key={value}>{safeKnowledgeText(value)}</dd>
            ))}
          </dl>
        ) : null,
      )}
    </div>
  );
}

function EvidenceSource({
  citation,
  prefix,
  number,
}: {
  citation: Citation;
  prefix: string;
  number: number;
}) {
  const locations = new Map<string, Citation["locations"][number]>();
  for (const location of citation.locations) {
    const label = formatKnowledgeLocation(location);
    if (location.kind !== "unknown" && !locations.has(label))
      locations.set(label, location);
  }
  const blocks = [
    ...new Map(
      citation.locators
        .filter(
          ({ canonicalRevisionId, location }) =>
            canonicalRevisionId === citation.canonical_revision_id &&
            location.kind !== "unknown",
        )
        .map((locator) => [locator.blockId, locator]),
    ).values(),
  ];
  const reference = (
    location?: Citation["locations"][number],
    blockId?: string,
  ) =>
    knowledgeReferenceUrl(
      citation.knowledge_base_id,
      citation.document_id,
      citation.canonical_revision_id,
      location ? parseKnowledgeLocations(JSON.stringify([location])) : [],
      blockId,
    );
  return (
    <article
      id={`${prefix}-source-${number}`}
      className="scroll-mt-14 space-y-2 rounded-md border p-3"
    >
      <h4 className="break-words font-medium">
        [{number}] {safeKnowledgeText(citation.document_name)}
      </h4>
      <div className="flex flex-wrap gap-x-3 gap-y-1" aria-label="查看原文位置">
        {locations.size ? (
          [...locations].map(([label, location]) => (
            <a
              key={label}
              className="text-primary underline underline-offset-2"
              href={reference(location)}
            >
              {label}
            </a>
          ))
        ) : (
          <a
            className="text-primary underline underline-offset-2"
            href={reference()}
          >
            打开原文
          </a>
        )}
      </div>
      {!!blocks.length && (
        <details>
          <summary className="cursor-pointer">
            原始分块（{blocks.length}）
          </summary>
          <ol className="mt-1 flex flex-wrap gap-x-3 gap-y-1">
            {blocks.map(({ blockId, location }, index) => (
              <li key={blockId}>
                <a
                  className="text-primary underline underline-offset-2"
                  href={reference(location, blockId)}
                >
                  {formatKnowledgeLocation(location)} · 分块 {index + 1}
                </a>
              </li>
            ))}
          </ol>
        </details>
      )}
      {citation.quote && (
        <details>
          <summary className="cursor-pointer">原文摘录</summary>
          <blockquote className="mt-1 max-h-44 overflow-auto whitespace-pre-wrap border-s ps-2 text-muted-foreground">
            {safeKnowledgeText(citation.quote)}
          </blockquote>
        </details>
      )}
    </article>
  );
}

export function KnowledgeDeliveryView({
  delivery,
}: {
  delivery: KnowledgeDelivery;
}) {
  const prefix = useId();
  const citations = delivery.citations ?? [];
  const sources = delivery.source_texts ?? [];
  const label = {
    complete: "已完成",
    partial: "部分交付",
    no_evidence: "未取得证据",
    failed: "研究失败",
  }[delivery.outcome];
  return (
    <section
      aria-label="知识子智能体交付"
      className="w-full min-w-0 wrap-anywhere text-sm"
      data-slot="knowledge-delivery"
    >
      <header className="sticky top-0 z-10 flex items-center gap-2 border-b bg-card px-4 py-2.5">
        <h2 className="font-medium">知识研究结果</h2>
        <Badge variant="tag">{label}</Badge>
      </header>
      <div className="space-y-4 p-4">
        {!!delivery.items?.length && (
          <section className="space-y-2" aria-label="核验结论">
            <h3 className="font-medium">核验结论</h3>
            <ol className="space-y-3">
              {delivery.items.map((finding, i) => (
                <li
                  key={`${finding.item_id}:${i}`}
                  className="rounded-md border p-3"
                >
                  <FindingWithSources
                    finding={finding}
                    citations={citations}
                    sources={sources}
                    prefix={prefix}
                  />
                </li>
              ))}
            </ol>
          </section>
        )}
        {!!delivery.conflicts?.length && (
          <section className="space-y-2" aria-label="证据冲突">
            <h3 className="font-medium">证据冲突</h3>
            {delivery.conflicts.map((conflict) => (
              <div
                key={conflict.item_id}
                className="space-y-2 rounded-md border p-3"
              >
                {conflict.positions.map((position, i) => (
                  <FindingWithSources
                    key={`${position.item_id}:${i}`}
                    finding={position}
                    citations={citations}
                    sources={sources}
                    prefix={prefix}
                  />
                ))}
                {conflict.determination && (
                  <p>{safeKnowledgeText(conflict.determination)}</p>
                )}
              </div>
            ))}
          </section>
        )}
        {!!sources.length && (
          <section className="space-y-2" aria-label="完整原文">
            <h3 className="font-medium">完整原文</h3>
            {sources.map((source, index) => (
              <article
                key={source.id}
                id={`${prefix}-transcript-${index + 1}`}
                className="scroll-mt-14 space-y-2 rounded-md border p-3"
              >
                <h4 className="font-medium">原文 {index + 1}</h4>
                <SourceTranscript text={source.text} />
              </article>
            ))}
          </section>
        )}
        {!!citations.length && (
          <section className="space-y-2" aria-label="证据来源">
            <h3 className="font-medium">证据来源</h3>
            {citations.map((citation, i) => (
              <EvidenceSource
                key={citation.evidence_id}
                citation={citation}
                number={i + 1}
                prefix={prefix}
              />
            ))}
          </section>
        )}
        {(
          [
            ["证据缺口", delivery.gaps?.map((gap) => gap.missing)],
            [
              "可继续取回",
              delivery.deferred_items?.map((item) => item.description),
            ],
          ] as const
        ).map(([title, items]) =>
          items?.length ? (
            <section key={title} className="space-y-1" aria-label={title}>
              <h3 className="font-medium">{title}</h3>
              <ul className="list-disc space-y-1 ps-4 text-muted-foreground">
                {[...new Set(items)].map((item) => (
                  <li key={item}>{safeKnowledgeText(item)}</li>
                ))}
              </ul>
            </section>
          ) : null,
        )}
      </div>
    </section>
  );
}

function SourceTranscript({ text }: { text: string }) {
  const original = safeKnowledgeText(text);
  const tableClass =
    "max-h-80 w-full min-w-0 max-w-full overflow-auto text-xs [&_table]:border-collapse [&_td]:border [&_td]:p-1.5 [&_th]:border [&_th]:p-1.5";
  if (/<table(?:\s|>)/iu.test(original)) {
    return (
      <div
        className={tableClass}
        dangerouslySetInnerHTML={{
          __html: DOMPurify.sanitize(original, {
            ALLOWED_TAGS: [
              "table",
              "thead",
              "tbody",
              "tfoot",
              "tr",
              "td",
              "th",
              "caption",
              "p",
              "br",
              "sub",
              "sup",
              "strong",
              "em",
              "b",
              "i",
            ],
            ALLOWED_ATTR: ["colspan", "rowspan", "scope"],
          }),
        }}
      />
    );
  }
  if (/^\s*\|.+\|\s*$/mu.test(original)) {
    return (
      <div className={tableClass}>
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          skipHtml
          disallowedElements={["a", "img"]}
          unwrapDisallowed
        >
          {original}
        </ReactMarkdown>
      </div>
    );
  }
  return (
    <pre className="max-h-80 overflow-auto whitespace-pre-wrap wrap-anywhere text-xs">
      {original}
    </pre>
  );
}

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
