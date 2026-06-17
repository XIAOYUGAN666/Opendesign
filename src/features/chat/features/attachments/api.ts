export type UploadedAttachment = {
  attachment_id: string;
  thread_id: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
  url: string;
  virtual_path: string;
};

export async function uploadAttachment(input: {
  threadId: string;
  file: File;
  fetchImpl?: typeof fetch;
}): Promise<UploadedAttachment> {
  const form = new FormData();
  form.append("thread_id", input.threadId);
  form.append("file", input.file);
  const response = await (input.fetchImpl ?? fetch)("/api/attachments", {
    method: "POST",
    body: form,
  });
  if (!response.ok) {
    throw new Error(`Attachment upload failed: ${response.status}`);
  }
  return response.json() as Promise<UploadedAttachment>;
}

export async function deleteAttachment(input: {
  attachmentId: string;
  fetchImpl?: typeof fetch;
}): Promise<void> {
  const response = await (input.fetchImpl ?? fetch)(`/api/attachments/${input.attachmentId}`, {
    method: "DELETE",
  });
  if (!response.ok && response.status !== 404) {
    throw new Error(`Attachment delete failed: ${response.status}`);
  }
}
