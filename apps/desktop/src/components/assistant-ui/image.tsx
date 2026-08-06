import * as React from "react";
import { Dialog as BaseDialog } from "@base-ui/react";
import { cva, type VariantProps } from "class-variance-authority";
import { ImageOffIcon, Loader2Icon, XIcon, ZoomInIcon } from "lucide-react";

import { cn } from "@/lib/utils";

const imageVariants = cva(
  "relative overflow-hidden rounded-xl transition-all duration-200",
  {
    variants: {
      variant: {
        outline: "border bg-card shadow-xs",
        ghost: "bg-transparent",
        muted: "bg-muted/50 border border-border/50",
      },
      size: {
        sm: "max-w-64",
        default: "max-w-96",
        lg: "max-w-[512px]",
        full: "w-full",
      },
    },
    defaultVariants: {
      variant: "outline",
      size: "default",
    },
  }
);

export type ImageRootProps = React.HTMLAttributes<HTMLDivElement> &
  VariantProps<typeof imageVariants>;

export const ImageRoot = React.forwardRef<HTMLDivElement, ImageRootProps>(
  ({ className, variant, size, children, ...props }, ref) => {
    return (
      <div
        ref={ref}
        className={cn(imageVariants({ variant, size }), className)}
        {...props}
      >
        {children}
      </div>
    );
  }
);
ImageRoot.displayName = "ImageRoot";

export type ImagePreviewProps = React.ImgHTMLAttributes<HTMLImageElement> & {
  readonly fallback?: React.ReactNode;
};

export const ImagePreview = React.forwardRef<HTMLImageElement, ImagePreviewProps>(
  ({ className, src, alt, fallback, onLoad, onError, ...props }, ref) => {
    const [loading, setLoading] = React.useState(true);
    const [error, setError] = React.useState(false);

    if (error) {
      return (
        fallback ?? (
          <div className="flex h-36 w-full flex-col items-center justify-center gap-2 bg-muted/30 text-xs text-muted-foreground">
            <ImageOffIcon className="size-5 opacity-70" />
            <span>无法加载图片</span>
          </div>
        )
      );
    }

    return (
      <div className="relative flex items-center justify-center">
        {loading && (
          <div className="absolute inset-0 flex items-center justify-center bg-muted/20 backdrop-blur-xs">
            <Loader2Icon className="size-5 animate-spin text-muted-foreground" />
          </div>
        )}
        <img
          ref={ref}
          src={src}
          alt={alt ?? "消息图片"}
          className={cn(
            "h-auto w-full object-cover transition-opacity duration-200",
            loading ? "opacity-0" : "opacity-100",
            className
          )}
          onLoad={(e) => {
            setLoading(false);
            onLoad?.(e);
          }}
          onError={(e) => {
            setLoading(false);
            setError(true);
            onError?.(e);
          }}
          {...props}
        />
      </div>
    );
  }
);
ImagePreview.displayName = "ImagePreview";

export type ImageFilenameProps = React.HTMLAttributes<HTMLParagraphElement>;

export const ImageFilename = React.forwardRef<
  HTMLParagraphElement,
  ImageFilenameProps
>(({ className, children, ...props }, ref) => {
  if (!children) return null;
  return (
    <p
      ref={ref}
      className={cn("px-3 py-1.5 text-xs text-muted-foreground truncate", className)}
      {...props}
    >
      {children}
    </p>
  );
});
ImageFilename.displayName = "ImageFilename";

export type ImageZoomProps = {
  readonly src: string;
  readonly alt?: string;
  readonly children: React.ReactNode;
};

export function ImageZoom({ src, alt, children }: ImageZoomProps) {
  return (
    <BaseDialog.Root>
      <BaseDialog.Trigger
        render={(props) => (
          <div
            {...props}
            className={cn(
              "group/zoom relative cursor-zoom-in",
              props.className
            )}
          >
            {children}
            <div className="absolute inset-0 flex items-center justify-center bg-black/0 opacity-0 transition-all group-hover/zoom:bg-black/20 group-hover/zoom:opacity-100">
              <span className="flex items-center gap-1 rounded-full bg-background/90 px-2.5 py-1 text-xs font-medium text-foreground shadow-md backdrop-blur-xs">
                <ZoomInIcon className="size-3.5" /> 放大
              </span>
            </div>
          </div>
        )}
      />
      <BaseDialog.Portal>
        <BaseDialog.Backdrop className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm transition-all animate-in fade-in-0" />
        <BaseDialog.Popup className="fixed inset-0 z-50 flex items-center justify-center p-4 outline-none">
          <div className="relative max-h-[90vh] max-w-[90vw] overflow-hidden rounded-2xl border bg-card p-2 shadow-2xl">
            <img
              src={src}
              alt={alt ?? "全屏预览"}
              className="max-h-[85vh] max-w-[85vw] rounded-xl object-contain"
            />
            <BaseDialog.Close
              render={(props) => (
                <button
                  {...props}
                  type="button"
                  aria-label="关闭预览"
                  className={cn(
                    "absolute right-4 top-4 rounded-full border bg-background/80 p-1.5 text-foreground shadow-md transition-colors hover:bg-accent",
                    props.className
                  )}
                >
                  <XIcon className="size-4" />
                </button>
              )}
            />
          </div>
        </BaseDialog.Popup>
      </BaseDialog.Portal>
    </BaseDialog.Root>
  );
}

export type ImageProps = {
  readonly image?: string;
  readonly src?: string;
  readonly alt?: string;
  readonly filename?: string;
  readonly variant?: VariantProps<typeof imageVariants>["variant"];
  readonly size?: VariantProps<typeof imageVariants>["size"];
  readonly className?: string;
};

export function Image({
  image,
  src: srcProp,
  alt,
  filename,
  variant,
  size,
  className,
}: ImageProps) {
  const imageUrl = srcProp ?? image;
  if (!imageUrl) return null;

  return (
    <ImageRoot variant={variant} size={size} className={className}>
      <ImageZoom src={imageUrl} alt={alt}>
        <ImagePreview src={imageUrl} alt={alt} />
      </ImageZoom>
      <ImageFilename>{filename}</ImageFilename>
    </ImageRoot>
  );
}
