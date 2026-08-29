import { getCurrentWindow } from "@tauri-apps/api/window";
import { Minus, Square, X } from "lucide-react";

import { Button } from "@/components/ui/button";

export function TitleBar() {
  return (
    <header
      aria-label="窗口标题栏"
      className="flex h-10 shrink-0 items-center border-b border-border-subtle bg-surface-panel"
      data-tauri-drag-region
    >
      <div className="px-3 text-sm font-medium" data-tauri-drag-region>
        OpenDesign
      </div>
      <div
        className="ml-auto flex h-full items-center"
        data-tauri-drag-region={false}
      >
        <Button
          aria-label="最小化窗口"
          className="h-full w-11 rounded-none"
          onClick={() => void getCurrentWindow().minimize()}
          size="icon"
          variant="ghost"
        >
          <Minus aria-hidden="true" />
        </Button>
        <Button
          aria-label="切换窗口最大化"
          className="h-full w-11 rounded-none"
          onClick={() => void getCurrentWindow().toggleMaximize()}
          size="icon"
          variant="ghost"
        >
          <Square aria-hidden="true" />
        </Button>
        <Button
          aria-label="关闭窗口"
          className="h-full w-11 rounded-none hover:bg-status-danger hover:text-white"
          onClick={() => void getCurrentWindow().close()}
          size="icon"
          variant="ghost"
        >
          <X aria-hidden="true" />
        </Button>
      </div>
    </header>
  );
}
