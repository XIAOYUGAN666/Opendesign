"use client";

import { Copy, Minus, Square, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { ModeToggle } from "@/components/mode-toggle";
import {
  createWindowControls,
  type WindowControls,
} from "@/lib/desktop/window";
import { Button } from "@/components/ui/button";

export type TitleBarProps = {
  readonly controls?: WindowControls;
};

export function TitleBar({ controls: providedControls }: TitleBarProps = {}) {
  const controls = useMemo(
    () => providedControls ?? createWindowControls(),
    [providedControls],
  );
  const [isMaximized, setIsMaximized] = useState(false);

  useEffect(() => controls.subscribeMaximized(setIsMaximized), [controls]);

  return (
    <header
      aria-label="窗口标题栏"
      className="bg-card flex h-[var(--window-titlebar-height)] shrink-0 items-center border-b border-border"
      data-tauri-drag-region
      onContextMenu={(event) => {
        event.preventDefault();
        const target = event.target;
        if (
          target instanceof HTMLElement &&
          target.matches(
            "[data-tauri-drag-region]:not([data-tauri-drag-region='false'])",
          )
        ) {
          void controls.showSystemMenu().catch(() => {
            // The command can be unavailable outside the Windows desktop.
          });
        }
      }}
    >
      <div className="px-3 text-sm font-medium" data-tauri-drag-region>
        OpenDesign
      </div>
      <div
        className="ml-auto flex h-full items-center"
        data-tauri-drag-region={false}
      >
        <ModeToggle />
        <Button
          aria-label="最小化窗口"
          className="h-full w-11 rounded-none"
          onClick={() => void controls.minimize()}
          size="icon"
          variant="ghost"
        >
          <Minus aria-hidden="true" />
        </Button>
        <Button
          aria-label={isMaximized ? "还原窗口" : "最大化窗口"}
          className="h-full w-11 rounded-none"
          onClick={async () => setIsMaximized(await controls.toggleMaximize())}
          size="icon"
          variant="ghost"
        >
          {isMaximized ? (
            <Copy aria-hidden="true" />
          ) : (
            <Square aria-hidden="true" />
          )}
        </Button>
        <Button
          aria-label="关闭窗口"
          className="h-full w-11 rounded-none hover:bg-destructive hover:text-[var(--ds-text-inverse)]"
          onClick={() => void controls.close()}
          size="icon"
          variant="ghost"
        >
          <X aria-hidden="true" />
        </Button>
      </div>
    </header>
  );
}
