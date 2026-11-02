export function fileIconFamily(mimeType?: string | null, filename = "") {
  const mime = (mimeType ?? "").toLowerCase();
  if (mime === "application/pdf") return "pdf";
  if (mime.includes("word") || mime === "application/msword") return "word";
  if (mime.includes("spreadsheet") || mime.includes("excel")) return "excel";
  if (mime.includes("presentation") || mime.includes("powerpoint"))
    return "powerpoint";
  if (mime.startsWith("image/")) return "image";
  if (mime.includes("html")) return "html";
  // A confirmed MIME never changes because the display name was renamed.
  if (mime) return "default";
  const extension = filename.split(".").pop()?.toLowerCase();
  if (extension === "pdf") return "pdf";
  if (["doc", "docx"].includes(extension ?? "")) return "word";
  if (["xls", "xlsx"].includes(extension ?? "")) return "excel";
  if (["ppt", "pptx"].includes(extension ?? "")) return "powerpoint";
  if (
    ["bmp", "gif", "jp2", "jpeg", "jpg", "png", "webp"].includes(
      extension ?? "",
    )
  )
    return "image";
  if (["htm", "html"].includes(extension ?? "")) return "html";
  return "default";
}

export function FileTypeIcon({
  mimeType,
  filename,
}: {
  mimeType?: string | null;
  filename?: string;
}) {
  const family = fileIconFamily(mimeType, filename);
  return (
    // eslint-disable-next-line @next/next/no-img-element -- scoped original media; static export has no optimizer
    <img
      src={`/file-icons/${family === "default" ? "default_file" : `file_type_${family}`}.svg`}
      alt=""
      aria-hidden="true"
      className="size-6 shrink-0"
    />
  );
}
