import Ajv2020 from "ajv/dist/2020";
import schema from "./attachments.schema.generated.json";
import type { components } from "./attachments-contract.generated";
import { parseApiServerConnection } from "@/lib/backend/lifecycle/api-server-contract";

export type AttachmentView = components["schemas"]["AttachmentView"];
export type AttachmentPolicy = components["schemas"]["AttachmentPolicy"];
const ajv = new Ajv2020({ strict: false, validateFormats: false });
ajv.addSchema(schema, "attachments-public");
const viewValidator = ajv.compile<AttachmentView>({
  $ref: "attachments-public#/components/schemas/AttachmentView",
});
const policyValidator = ajv.compile<AttachmentPolicy>({
  $ref: "attachments-public#/components/schemas/AttachmentPolicy",
});
export class AttachmentRequestError extends Error {
  constructor(readonly category: string) {
    super(`附件请求失败（${category}）`);
  }
}
export function assertAttachmentId(id: string) {
  if (
    !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)
  )
    throw new AttachmentRequestError("invalidId");
}
export function parseAttachmentView(value: unknown): AttachmentView {
  if (!viewValidator(value))
    throw new AttachmentRequestError("contractViolation");
  assertAttachmentId(value.id);
  assertAttachmentId(value.scope.threadId);
  assertAttachmentId(value.scope.workspaceId);
  return value;
}
export async function readAttachmentResponse(
  response: Response,
  limit: number,
): Promise<Uint8Array<ArrayBuffer>> {
  if (!response.ok) throw new AttachmentRequestError(`http${response.status}`);
  const reader = response.body?.getReader();
  if (!reader) throw new AttachmentRequestError("emptyResponse");
  const chunks: Uint8Array[] = [];
  let size = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > limit) throw new AttachmentRequestError("responseTooLarge");
      chunks.push(value);
    }
  } finally {
    await reader.cancel();
    reader.releaseLock();
  }
  const data = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    data.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return data;
}

export class AttachmentsClient {
  private connection;
  constructor(
    connection: { apiServerUrl: string; publicAccessToken: string },
    private fetchImpl: typeof fetch = (...args) => globalThis.fetch(...args),
  ) {
    this.connection = parseApiServerConnection(connection);
  }
  private async request(
    path: string,
    init: RequestInit = {},
    limit = 1024 * 1024,
  ) {
    const signal = init.signal
      ? AbortSignal.any([init.signal, AbortSignal.timeout(60000)])
      : AbortSignal.timeout(60000);
    try {
      const response = await this.fetchImpl(
        `${this.connection.apiServerUrl}/api/v1/attachments${path}`,
        {
          ...init,
          signal,
          redirect: "error",
          credentials: "omit",
          cache: "no-store",
          headers: {
            Authorization: `Bearer ${this.connection.publicAccessToken}`,
            ...init.headers,
          },
        },
      );
      if (response.status === 204) return new Uint8Array();
      return await readAttachmentResponse(response, limit);
    } catch (error) {
      if (error instanceof AttachmentRequestError || signal.aborted)
        throw error;
      throw new AttachmentRequestError("unavailable");
    }
  }
  private async view(path: string, init?: RequestInit) {
    const data = await this.request(path, init);
    try {
      return parseAttachmentView(JSON.parse(new TextDecoder().decode(data)));
    } catch {
      throw new AttachmentRequestError("contractViolation");
    }
  }
  async policy(signal?: AbortSignal): Promise<AttachmentPolicy> {
    const data = await this.request("/policy", { signal });
    try {
      const value: unknown = JSON.parse(new TextDecoder().decode(data));
      if (!policyValidator(value))
        throw new AttachmentRequestError("contractViolation");
      return value;
    } catch {
      throw new AttachmentRequestError("contractViolation");
    }
  }
  metadata(id: string, signal?: AbortSignal) {
    assertAttachmentId(id);
    return this.view(`/${id}`, { signal });
  }
  upload(
    id: string,
    file: globalThis.File,
    options: {
      signal?: AbortSignal;
      onProgress?: (progress: number) => void;
    } = {},
  ) {
    assertAttachmentId(id);
    const body = new FormData();
    body.set("file", file);
    const url = `${this.connection.apiServerUrl}/api/v1/attachments/${id}/content`;
    return new Promise<AttachmentView>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      const cleanup = () => options.signal?.removeEventListener("abort", abort);
      const fail = (category: string) => {
        cleanup();
        reject(new AttachmentRequestError(category));
      };
      const abort = () => xhr.abort();
      // Standard browser upload events work in Chrome and WebView2. A 100%
      // upload remains running until API finalize returns its validated view.
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && event.total > 0)
          options.onProgress?.(event.loaded / event.total);
      };
      xhr.open("PUT", url);
      xhr.responseType = "arraybuffer";
      xhr.timeout = 60000;
      xhr.withCredentials = false;
      xhr.setRequestHeader(
        "Authorization",
        `Bearer ${this.connection.publicAccessToken}`,
      );
      xhr.onprogress = (event) => {
        if (event.loaded > 65536) {
          fail("responseTooLarge");
          xhr.abort();
        }
      };
      xhr.onerror = () => fail("unavailable");
      xhr.ontimeout = () => fail("timeout");
      xhr.onabort = () => fail("cancelled");
      xhr.onload = () => {
        cleanup();
        try {
          if (xhr.responseURL !== url)
            throw new AttachmentRequestError("unexpectedRedirect");
          if (xhr.status < 200 || xhr.status >= 300)
            throw new AttachmentRequestError(`http${xhr.status}`);
          const bytes = xhr.response as ArrayBuffer;
          if (!(bytes instanceof ArrayBuffer) || bytes.byteLength > 65536)
            throw new AttachmentRequestError("contractViolation");
          const view = parseAttachmentView(
            JSON.parse(new TextDecoder().decode(bytes)),
          );
          if (view.id !== id)
            throw new AttachmentRequestError("contractViolation");
          options.onProgress?.(1);
          resolve(view);
        } catch (error) {
          reject(
            error instanceof AttachmentRequestError
              ? error
              : new AttachmentRequestError("contractViolation"),
          );
        }
      };
      if (options.signal?.aborted) {
        fail("cancelled");
        return;
      }
      options.signal?.addEventListener("abort", abort, { once: true });
      options.onProgress?.(0);
      xhr.send(body);
    });
  }
  seal(id: string, signal?: AbortSignal) {
    assertAttachmentId(id);
    return this.view(`/${id}/seal`, { method: "POST", signal });
  }
  async remove(id: string) {
    assertAttachmentId(id);
    await this.request(`/${id}`, { method: "DELETE" });
  }
  async download(id: string, signal?: AbortSignal): Promise<Blob> {
    const view = await this.metadata(id, signal);
    const policy = await this.policy(signal);
    if (!policy.maxFileBytes || view.sizeBytes > policy.maxFileBytes)
      throw new AttachmentRequestError("responseTooLarge");
    const data = await this.request(
      `/${id}/content`,
      { signal },
      view.sizeBytes,
    );
    const hash = Array.from(
      new Uint8Array(await crypto.subtle.digest("SHA-256", data)),
    )
      .map((n) => n.toString(16).padStart(2, "0"))
      .join("");
    if (data.length !== view.sizeBytes || hash !== view.sha256)
      throw new AttachmentRequestError("integrityFailure");
    return new Blob([data], { type: view.mimeType });
  }
}
