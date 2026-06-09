import type { AttachmentModelCapability, AttachmentModelSupport, AttachmentRecord } from "./types";

export interface UploadAttachmentOptions {
  apiUrl: string;
  threadId: string;
  file: File;
  modelId: string;
  onProgress?: (progress: number) => void;
}

function attachmentUrl(apiUrl: string, threadId: string) {
  return `${apiUrl.replace(/\/+$/, "")}/api/threads/${encodeURIComponent(threadId)}/attachments`;
}

export async function fetchAttachmentCapabilities(apiUrl: string): Promise<AttachmentModelCapability> {
  const response = await fetch(`${apiUrl.replace(/\/+$/, "")}/api/models/attachment-capabilities`);
  if (!response.ok) {
    throw new Error("无法加载附件模型能力");
  }

  const body = await response.json();
  const models = Array.isArray(body?.models) ? body.models : [];
  const defaultModelName = typeof body?.default_model === "string" ? body.default_model : "";
  const namedModels: AttachmentModelSupport[] = models
    .filter((model: { name?: unknown }) => typeof model.name === "string" && model.name)
    .map((model: { name: string; image?: unknown; pdf?: unknown; text?: unknown }) => ({
      name: model.name,
      image: Boolean(model.image),
      pdf: Boolean(model.pdf),
      text: Boolean(model.text),
    }));
  const defaultModel = namedModels.find((model) => model.name === defaultModelName);
  const modelsByName = Object.fromEntries(namedModels.map((model) => [model.name, model]));
  return {
    supports: {
      image: Boolean(defaultModel?.image),
      pdf: Boolean(defaultModel?.pdf),
      text: Boolean(defaultModel?.text),
    },
    supportedModels: namedModels
      .filter((model) => model.image || model.pdf || model.text)
      .map((model) => model.name),
    supportedModelsByKind: {
      image: namedModels
        .filter((model) => model.image)
        .map((model) => model.name),
      pdf: namedModels
        .filter((model) => model.pdf)
        .map((model) => model.name),
      text: namedModels
        .filter((model) => model.text)
        .map((model) => model.name),
    },
    defaultModel: defaultModel?.name,
    modelsByName,
  };
}

export function uploadAttachment(options: UploadAttachmentOptions): Promise<AttachmentRecord> {
  const modelId = options.modelId.trim();
  if (!modelId) {
    return Promise.reject(new Error("Attachment upload requires a model id."));
  }

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const formData = new FormData();
    formData.append("file", options.file);
    formData.append("model_id", modelId);

    xhr.open("POST", attachmentUrl(options.apiUrl, options.threadId));

    xhr.upload.onprogress = (event) => {
      if (!event.lengthComputable || !options.onProgress) {
        return;
      }

      options.onProgress(Math.round((event.loaded / event.total) * 100));
    };

    xhr.onload = () => {
      if (xhr.status < 200 || xhr.status >= 300) {
        reject(new Error(`Attachment upload failed with status ${xhr.status}.`));
        return;
      }

      try {
        resolve(JSON.parse(xhr.responseText) as AttachmentRecord);
      } catch (error) {
        reject(error);
      }
    };

    xhr.onerror = () => {
      reject(new Error("Attachment upload failed due to a network error."));
    };

    xhr.send(formData);
  });
}
