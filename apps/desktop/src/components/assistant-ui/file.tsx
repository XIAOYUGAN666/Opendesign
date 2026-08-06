import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import {
  BracesIcon,
  DownloadIcon,
  FileIcon,
  FileTextIcon,
  ImageIcon,
  MusicIcon,
  VideoIcon,
} from "lucide-react";

import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { cn } from "@/lib/utils";

export function formatFileSize(bytes?: number): string {
  if (bytes === undefined || bytes === null || Number.isNaN(bytes) || bytes < 0) {
    return "";
  }
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  const formatted = (bytes / Math.pow(k, i)).toFixed(i === 0 ? 0 : 1);
  return `${formatted} ${sizes[i]}`;
}

export function getBase64Size(base64: string): number {
  const cleanBase64 = base64.replace(/^data:[^;]+;base64,/, "");
  const padding = (cleanBase64.match(/=/g) || []).length;
  return Math.floor((cleanBase64.length * 3) / 4) - padding;
}

export function getFileDataKind(
  data?: string,
  sourceType?: string
): "url" | "id" | "base64" | "unknown" {
  if (sourceType === "id") return "id";
  if (!data) return "unknown";
  if (data.startsWith("http://") || data.startsWith("https://") || data.startsWith("blob:")) {
    return "url";
  }
  if (data.startsWith("data:")) return "base64";
  return "unknown";
}

export function getMimeTypeIcon(mimeType?: string): React.ComponentType<{ className?: string }> {
  if (!mimeType) return FileIcon;
  const lower = mimeType.toLowerCase();
  if (lower.startsWith("image/")) return ImageIcon;
  if (lower === "application/pdf" || lower.startsWith("text/")) return FileTextIcon;
  if (lower === "application/json") return BracesIcon;
  if (lower.startsWith("audio/")) return MusicIcon;
  if (lower.startsWith("video/")) return VideoIcon;
  return FileIcon;
}

const fileVariants = cva(
  "inline-flex items-center gap-3 rounded-xl transition-colors max-w-full",
  {
    variants: {
      variant: {
        outline: "border bg-card shadow-xs hover:bg-accent/40",
        ghost: "bg-transparent hover:bg-muted/40",
        muted: "bg-muted/50 border border-border/50 hover:bg-muted/80",
      },
      size: {
        sm: "px-2.5 py-1.5 text-xs",
        default: "px-3 py-2 text-sm",
        lg: "px-4 py-2.5 text-base",
      },
    },
    defaultVariants: {
      variant: "outline",
      size: "default",
    },
  }
);

export type FileRootProps = React.HTMLAttributes<HTMLDivElement> &
  VariantProps<typeof fileVariants>;

export const FileRoot = React.forwardRef<HTMLDivElement, FileRootProps>(
  ({ className, variant, size, children, ...props }, ref) => {
    return (
      <div
        ref={ref}
        className={cn(fileVariants({ variant, size }), className)}
        {...props}
      >
        {children}
      </div>
    );
  }
);
FileRoot.displayName = "FileRoot";

export type FileIconDisplayProps = {
  readonly mimeType?: string;
  readonly children?: React.ReactNode;
  readonly className?: string;
};

export function FileIconDisplay({ mimeType, children, className }: FileIconDisplayProps) {
  if (children) {
    return <div className={cn("shrink-0 text-muted-foreground", className)}>{children}</div>;
  }
  const IconComponent = getMimeTypeIcon(mimeType);
  return <IconComponent className={cn("size-5 shrink-0 text-primary/80", className)} />;
}

export type FileNameProps = React.HTMLAttributes<HTMLSpanElement>;

export const FileName = React.forwardRef<HTMLSpanElement, FileNameProps>(
  ({ className, children, ...props }, ref) => {
    if (!children) return null;
    return (
      <span
        ref={ref}
        className={cn("truncate font-medium text-foreground", className)}
        {...props}
      >
        {children}
      </span>
    );
  }
);
FileName.displayName = "FileName";

export type FileSizeProps = React.HTMLAttributes<HTMLSpanElement> & {
  readonly bytes?: number;
};

export const FileSize = React.forwardRef<HTMLSpanElement, FileSizeProps>(
  ({ className, bytes, children, ...props }, ref) => {
    const formatted = bytes !== undefined ? formatFileSize(bytes) : children;
    if (!formatted) return null;
    return (
      <span
        ref={ref}
        className={cn("text-xs text-muted-foreground shrink-0", className)}
        {...props}
      >
        {formatted}
      </span>
    );
  }
);
FileSize.displayName = "FileSize";

export type FileDownloadProps = {
  readonly data?: string;
  readonly mimeType?: string;
  readonly filename?: string;
  readonly sourceType?: string;
  readonly className?: string;
};

export function FileDownload({
  data,
  filename,
  sourceType,
  className,
}: FileDownloadProps) {
  const kind = getFileDataKind(data, sourceType);
  if (kind !== "url" && kind !== "base64") return null;

  return (
    <a
      href={data}
      download={filename ?? "download"}
      target="_blank"
      rel="noopener noreferrer"
      className={cn("ml-auto shrink-0", className)}
    >
      <TooltipIconButton tooltip="下载文件" variant="ghost" className="size-7">
        <DownloadIcon className="size-4" />
      </TooltipIconButton>
    </a>
  );
}

export type FileProps = {
  readonly data?: string;
  readonly name?: string;
  readonly filename?: string;
  readonly mimeType?: string;
  readonly size?: VariantProps<typeof fileVariants>["size"];
  readonly variant?: VariantProps<typeof fileVariants>["variant"];
  readonly bytes?: number;
  readonly sourceType?: string;
  readonly className?: string;
};

export function File({
  data,
  name,
  filename: filenameProp,
  mimeType,
  size,
  variant,
  bytes,
  sourceType,
  className,
}: FileProps) {
  const displayName = filenameProp ?? name ?? "未命名文件";

  return (
    <FileRoot variant={variant} size={size} className={className}>
      <FileIconDisplay mimeType={mimeType} />
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <FileName>{displayName}</FileName>
        <FileSize bytes={bytes} />
      </div>
      <FileDownload
        data={data}
        mimeType={mimeType}
        filename={displayName}
        sourceType={sourceType}
      />
    </FileRoot>
  );
}
