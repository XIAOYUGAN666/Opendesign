"use client";
import { useEffect, useRef, useState } from "react";
import type {
  PDFDocumentProxy,
  PDFDocumentLoadingTask,
  RenderTask,
} from "pdfjs-dist";
import DOMPurify from "dompurify";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectGroup,
  SelectItem,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { formatKnowledgeLocation } from "@/features/knowledge/components/shared/source-location";
import { StructuredSourcePreview } from "./structured-source-preview";
import {
  ReaderControls,
  ReaderFooter,
  ReaderPageSelect,
  ReaderPageSteps,
} from "./reader-navigation";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";
import type {
  KnowledgeChunkView,
  KnowledgePreviewView,
} from "@/features/knowledge/knowledge-contract";
type Link = NonNullable<KnowledgeChunkView["sourceLinks"]>[number];
type Context = {
  client: KnowledgeClient;
  baseId: string;
  documentId: string;
  versionId: string;
};

function PdfPage({
  pdf,
  index,
  width,
  links,
}: {
  pdf: PDFDocumentProxy;
  index: number;
  width: number;
  links: readonly Link[];
}) {
  const root = useRef<HTMLDivElement | null>(null),
    canvas = useRef<HTMLCanvasElement | null>(null);
  const [size, setSize] = useState({ width: 595, height: 842 }),
    [visible, setVisible] = useState(false),
    [error, setError] = useState(false);
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => setVisible(entries.some((entry) => entry.isIntersecting)),
      { rootMargin: "600px" },
    );
    if (root.current) observer.observe(root.current);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    if (!visible) return;
    let canceled = false,
      task: RenderTask | undefined;
    void pdf
      .getPage(index + 1)
      .then((page) => {
        if (canceled || !canvas.current) return;
        const natural = page.getViewport({ scale: 1 });
        setSize({ width: natural.width, height: natural.height });
        const viewport = page.getViewport({ scale: width / natural.width });
        const ratio = window.devicePixelRatio || 1;
        canvas.current.width = Math.floor(viewport.width * ratio);
        canvas.current.height = Math.floor(viewport.height * ratio);
        canvas.current.style.width = `${viewport.width}px`;
        canvas.current.style.height = `${viewport.height}px`;
        task = page.render({
          canvas: canvas.current,
          viewport,
          transform: ratio !== 1 ? [ratio, 0, 0, ratio, 0, 0] : undefined,
        });
        return task.promise;
      })
      .catch(() => {
        if (!canceled) setError(true);
      });
    return () => {
      canceled = true;
      task?.cancel();
    };
  }, [pdf, index, width, visible]);
  return (
    <div
      ref={root}
      data-page-index={index}
      className="relative mx-auto shrink-0 bg-white shadow-[var(--ds-shadow-raised)]"
      style={{ width, height: (width * size.height) / size.width }}
    >
      <canvas ref={canvas} aria-label={`原文第 ${index + 1} 页`} />
      {error ? (
        <p className="absolute inset-4 text-sm text-destructive">
          此页渲染失败
        </p>
      ) : null}
      {links
        .filter(
          (link) =>
            link.pageIndex === index && link.bbox && link.coordinateSpace,
        )
        .map((link, i) => {
          const bbox = link.bbox!;
          const x =
              link.coordinateSpace === "normalized_1000"
                ? 1000
                : link.coordinateSpace === "normalized_1"
                  ? 1
                  : size.width,
            y = link.coordinateSpace === "page_points" ? size.height : x;
          return (
            <span
              key={i}
              className="pointer-events-none absolute border border-[var(--ds-border-selected)] bg-[var(--ds-background-selected)]/50"
              style={{
                left: `${(bbox[0] / x) * 100}%`,
                top: `${(bbox[1] / y) * 100}%`,
                width: `${((bbox[2] - bbox[0]) / x) * 100}%`,
                height: `${((bbox[3] - bbox[1]) / y) * 100}%`,
              }}
            />
          );
        })}
    </div>
  );
}

export function SourcePreview({
  client,
  baseId,
  documentId,
  versionId,
  links,
  locations = [],
  onDownload,
}: Context & {
  links: readonly Link[];
  locations?: KnowledgeChunkView["location"][];
  onDownload: () => Promise<void>;
}) {
  const [preview, setPreview] = useState<KnowledgePreviewView | null>(null),
    [pdf, setPdf] = useState<PDFDocumentProxy | null>(null),
    [media, setMedia] = useState<string | null>(null),
    [html, setHtml] = useState<string | null>(null),
    [error, setError] = useState(false),
    [retry, setRetry] = useState(0),
    [zoom, setZoom] = useState("fit"),
    [page, setPage] = useState(0),
    [width, setWidth] = useState(480);
  const viewport = useRef<HTMLDivElement | null>(null);
  const [selectedLocation, setSelectedLocation] = useState<{
    locations: readonly KnowledgeChunkView["location"][];
    index: number;
  }>();
  const located = locations.filter((location) => location.kind !== "unknown");
  const focusIndex =
    selectedLocation?.locations === locations ? selectedLocation.index : 0;
  useEffect(() => {
    const node = viewport.current;
    if (!node) return;
    const observer = new ResizeObserver((entries) =>
      setWidth(Math.max(180, entries[0].contentRect.width - 40)),
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    const controller = new AbortController(),
      urls: string[] = [];
    let loading: PDFDocumentLoadingTask | undefined;
    async function load() {
      try {
        setPreview(null);
        setPdf(null);
        setMedia(null);
        setHtml(null);
        setError(false);
        setPage(0);
        const next = await client.getKnowledgePreview(
          baseId,
          documentId,
          versionId,
          { signal: controller.signal },
        );
        if (controller.signal.aborted) return;
        setPreview(next);
        setError(false);
        if (next.status !== "ready" || !next.assetId) return;
        if (next.kind === "pdf") {
          const library = await import("pdfjs-dist");
          if (controller.signal.aborted) return;
          library.GlobalWorkerOptions.workerSrc = "/pdf.worker.min.mjs";
          const request = client.getKnowledgeAssetRequest(
            baseId,
            documentId,
            versionId,
            next.assetId,
          );
          loading = library.getDocument({
            url: request.url,
            httpHeaders: request.headers,
            enableXfa: false,
            disableAutoFetch: true,
            disableStream: true,
            standardFontDataUrl: "/pdfjs/standard_fonts/",
            cMapUrl: "/pdfjs/cmaps/",
            cMapPacked: true,
            wasmUrl: "/pdfjs/wasm/",
            verbosity: 0,
          });
          const document = await loading.promise;
          if (!controller.signal.aborted) setPdf(document);
        } else {
          const response = await client.readKnowledgeAsset(
            baseId,
            documentId,
            versionId,
            next.assetId,
            { signal: controller.signal },
          );
          if (next.kind === "image") {
            const blob = await response.blob();
            if (controller.signal.aborted) return;
            const url = URL.createObjectURL(blob);
            urls.push(url);
            if (!controller.signal.aborted) setMedia(url);
          } else {
            const sanitized = DOMPurify.sanitize(await response.text(), {
              USE_PROFILES: { html: true },
              FORBID_TAGS: [
                "form",
                "input",
                "button",
                "iframe",
                "object",
                "embed",
                "video",
                "audio",
                "style",
              ],
              FORBID_ATTR: ["src", "href", "srcset", "style"],
            });
            const document = new DOMParser().parseFromString(
              sanitized,
              "text/html",
            );
            for (const image of document.querySelectorAll(
              "img[data-asset-id]",
            )) {
              const asset = image.getAttribute("data-asset-id")!;
              const file = await client.readKnowledgeAsset(
                baseId,
                documentId,
                versionId,
                asset,
                { signal: controller.signal },
              );
              const blob = await file.blob();
              if (controller.signal.aborted) return;
              const url = URL.createObjectURL(blob);
              urls.push(url);
              image.setAttribute("src", url);
            }
            if (!controller.signal.aborted)
              setHtml(
                `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src blob:; style-src 'unsafe-inline'"><style>body{font:16px/1.8 sans-serif;padding:24px;color:#171717}img,table{max-width:100%}table{border-collapse:collapse}td,th{border:1px solid #ddd;padding:8px}</style>${document.body.innerHTML}`,
              );
          }
        }
      } catch {
        if (!controller.signal.aborted) setError(true);
      }
    }
    void load();
    return () => {
      controller.abort();
      void loading?.destroy();
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [client, baseId, documentId, versionId, retry]);
  useEffect(() => {
    const index = links.find(
      (link) => link.pageIndex !== null && link.pageIndex !== undefined,
    )?.pageIndex;
    if (index === null || index === undefined) return;
    const node = viewport.current?.querySelector<HTMLElement>(
      `[data-page-index="${index}"]`,
    );
    node?.scrollIntoView({
      block: "center",
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
    });
  }, [links, pdf]);
  const pageCount = pdf?.numPages ?? preview?.pageCount ?? 0;
  const goToPage = (index: number) => {
    setPage(index);
    viewport.current
      ?.querySelector(`[data-page-index="${index}"]`)
      ?.scrollIntoView({ block: "start" });
  };
  if (!error && preview?.status === "unavailable")
    return (
      <>
        {located.length > 1 && (
          <ReaderControls>
            <Select
              value={String(focusIndex)}
              onValueChange={(value) => {
                if (value !== null)
                  setSelectedLocation({ locations, index: Number(value) });
              }}
            >
              <SelectTrigger size="sm" aria-label="原文位置">
                <SelectValue>
                  {formatKnowledgeLocation(located[focusIndex])}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  {located.map((location, index) => (
                    <SelectItem key={index} value={String(index)}>
                      {formatKnowledgeLocation(location)}
                    </SelectItem>
                  ))}
                </SelectGroup>
              </SelectContent>
            </Select>
          </ReaderControls>
        )}
        <StructuredSourcePreview
          key={versionId}
          client={client}
          baseId={baseId}
          documentId={documentId}
          versionId={versionId}
          focus={located[focusIndex]}
          onDownload={onDownload}
        />
      </>
    );
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      {locations.some((location) => location.kind !== "page") ? (
        <p className="border-b px-4 py-2 text-xs text-muted-foreground">
          {locations.map(formatKnowledgeLocation).join(" · ")}
        </p>
      ) : null}
      <div
        ref={viewport}
        onScroll={(event) => {
          const container = event.currentTarget;
          const top = container.getBoundingClientRect().top + 20;
          const current = Array.from(
            container.querySelectorAll<HTMLElement>("[data-page-index]"),
          ).find((node) => node.getBoundingClientRect().bottom > top);
          if (current) setPage(Number(current.dataset.pageIndex));
        }}
        className="flex min-h-0 flex-1 flex-col gap-5 overflow-auto bg-muted p-5"
        aria-label="完整原文预览"
      >
        {error ? (
          <div role="alert">
            原文读取失败
            <Button
              variant="link"
              onClick={() => setRetry((value) => value + 1)}
            >
              重试
            </Button>
          </div>
        ) : pdf ? (
          Array.from({ length: pdf.numPages }, (_, index) => (
            <PdfPage
              key={index}
              pdf={pdf}
              index={index}
              width={zoom === "fit" ? width : (595 * Number(zoom)) / 100}
              links={links}
            />
          ))
        ) : media ? (
          <div className="relative mx-auto w-fit max-w-full">
            {/* eslint-disable-next-line @next/next/no-img-element -- authorized object URL */}
            <img
              src={media}
              alt="完整原文"
              className="h-auto max-w-full object-contain"
            />
            {locations.map((location, index) => {
              if (
                location.kind !== "image" ||
                !location.region ||
                location.region.coordinateSpace === "page_points"
              )
                return null;
              const { bbox, coordinateSpace } = location.region;
              const scale = coordinateSpace === "normalized_1" ? 100 : 0.1;
              return (
                <span
                  key={index}
                  className="pointer-events-none absolute border-2 border-[var(--ds-border-selected)] bg-[var(--ds-background-selected)]/50"
                  style={{
                    left: `${bbox[0] * scale}%`,
                    top: `${bbox[1] * scale}%`,
                    width: `${(bbox[2] - bbox[0]) * scale}%`,
                    height: `${(bbox[3] - bbox[1]) * scale}%`,
                  }}
                />
              );
            })}
          </div>
        ) : html ? (
          <iframe
            title="完整原文"
            sandbox=""
            srcDoc={html}
            className="min-h-full w-full bg-white"
          />
        ) : (
          <Skeleton className="min-h-96" />
        )}
      </div>
      <ReaderFooter
        label="原文导航"
        start={
          <Button
            variant="outline"
            size="sm"
            onClick={() => void onDownload().catch(() => undefined)}
          >
            下载原件
          </Button>
        }
        end={
          pageCount > 0 && (
            <Select
              value={zoom}
              onValueChange={(value) => {
                if (value) setZoom(value);
              }}
            >
              <SelectTrigger size="sm" aria-label="原文缩放">
                <SelectValue>
                  {zoom === "fit" ? "适合宽度" : `${zoom}%`}
                </SelectValue>
              </SelectTrigger>
              <SelectContent side="top">
                <SelectGroup>
                  <SelectItem value="fit">适合宽度</SelectItem>
                  <SelectItem value="80">80%</SelectItem>
                  <SelectItem value="100">100%</SelectItem>
                  <SelectItem value="125">125%</SelectItem>
                </SelectGroup>
              </SelectContent>
            </Select>
          )
        }
      >
        {pageCount > 0 && (
          <ReaderPageSteps
            onPrevious={page > 0 ? () => goToPage(page - 1) : undefined}
            onNext={page + 1 < pageCount ? () => goToPage(page + 1) : undefined}
          >
            <ReaderPageSelect
              label="原文页码"
              page={page + 1}
              total={pageCount}
              onPage={(next) => goToPage(next - 1)}
            />
          </ReaderPageSteps>
        )}
      </ReaderFooter>
    </div>
  );
}
