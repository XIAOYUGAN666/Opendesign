type TauriWindow = {
  readonly minimize: () => Promise<void>;
  readonly toggleMaximize: () => Promise<void>;
  readonly close: () => Promise<void>;
  readonly isMaximized: () => Promise<boolean>;
  readonly onResized: (
    handler: () => void | Promise<void>,
  ) => Promise<() => void>;
};

export type WindowControls = {
  readonly minimize: () => Promise<void>;
  readonly toggleMaximize: () => Promise<boolean>;
  readonly close: () => Promise<void>;
  readonly isMaximized: () => Promise<boolean>;
  readonly subscribeMaximized: (
    listener: (value: boolean) => void,
  ) => () => void;
};

type TauriWindowGlobals = Window & {
  readonly __TAURI_INTERNALS__?: unknown;
};

function isTauriWindow() {
  return (
    typeof window !== "undefined" &&
    Boolean((window as TauriWindowGlobals).__TAURI_INTERNALS__)
  );
}

async function loadTauriWindow(): Promise<TauriWindow | undefined> {
  if (!isTauriWindow()) return undefined;

  try {
    const { getCurrentWindow } = await import("@tauri-apps/api/window");
    return getCurrentWindow();
  } catch {
    return undefined;
  }
}

export function createWindowControls(): WindowControls {
  return {
    async minimize() {
      await (await loadTauriWindow())?.minimize();
    },
    async toggleMaximize() {
      const current = await loadTauriWindow();
      if (!current) return false;
      await current.toggleMaximize();
      return current.isMaximized();
    },
    async close() {
      await (await loadTauriWindow())?.close();
    },
    async isMaximized() {
      return (await loadTauriWindow())?.isMaximized() ?? false;
    },
    subscribeMaximized(listener) {
      let disposed = false;
      let unlisten: (() => void) | undefined;

      void loadTauriWindow().then(async (current) => {
        if (!current || disposed) return;
        const update = async () => listener(await current.isMaximized());
        await update();
        if (disposed) return;
        try {
          unlisten = await current.onResized(update);
          if (disposed) unlisten();
        } catch {
          // A browser-like host or an older WebView may not expose resize
          // events. The explicit maximize action remains authoritative.
        }
      });

      return () => {
        disposed = true;
        unlisten?.();
      };
    },
  };
}
