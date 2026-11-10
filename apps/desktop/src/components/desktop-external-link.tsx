"use client";

import type { ComponentProps, MouseEvent } from "react";
import { toast } from "@/components/ui/toast";
import { isTauriWindow, openDesktopUrl } from "@/lib/desktop/window";

export function DesktopExternalLink({
  href,
  onClick,
  onAuxClick,
  ...props
}: ComponentProps<"a">) {
  function openExternal(event: MouseEvent<HTMLAnchorElement>) {
    if (event.defaultPrevented || !isTauriWindow() || !href) return;
    const url = URL.parse(event.currentTarget.href);
    if (!url) return;
    if (
      url.origin === window.location.origin ||
      (url.protocol === window.location.protocol &&
        url.host === window.location.host)
    )
      return;
    event.preventDefault();
    void openDesktopUrl(url.href).catch(() => {
      toast.add({ title: "无法在浏览器中打开链接", type: "error" });
    });
  }

  return (
    <a
      {...props}
      href={href}
      onClick={(event) => {
        onClick?.(event);
        openExternal(event);
      }}
      onAuxClick={(event) => {
        onAuxClick?.(event);
        if (event.button === 1) openExternal(event);
      }}
    />
  );
}
