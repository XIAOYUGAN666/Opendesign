import type { AttachmentRecord } from "./types";

export interface UploadAttachmentOptions {
  apiUrl: string;
  threadId: string;
  file: File;
  onProgress?: (progress: number) => void;
}

function attachmentUrl(apiUrl: string, threadId: string) {
  return `${apiUrl.replace(/\/+$/, "")}/api/threads/${encodeURIComponent(threadId)}/attachments`;
}

export function uploadAttachment(options: UploadAttachmentOptions): Promise<AttachmentRecord> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const formData = new FormData();
    formData.append("file", options.file);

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
