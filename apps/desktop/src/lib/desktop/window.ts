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
  readonly showSystemMenu: () => Promise<void>;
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
    async showSystemMenu() {
      if (!isTauriWindow()) return;
      const { invoke } = await import("@tauri-apps/api/core");
      await invoke("show_window_system_menu");
    },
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

export async function openDesktopUrl(href: string) {
  const url = new URL(href);
  if (
    !["http:", "https:"].includes(url.protocol) ||
    url.username ||
    url.password
  )
    throw new Error("invalid_external_url");
  const { invoke } = await import("@tauri-apps/api/core");
  await invoke("open_external_url", { url: url.href });
}

export async function readDesktopClipboardText() {
  if (!isTauriWindow()) return navigator.clipboard.readText();
  const { invoke } = await import("@tauri-apps/api/core");
  const text = await invoke<unknown>("plugin:clipboard-manager|read_text");
  if (typeof text !== "string") throw new Error("invalid_clipboard_text");
  return text;
}

export async function writeDesktopClipboardText(text: string) {
  if (!isTauriWindow()) return navigator.clipboard.writeText(text);
  const { invoke } = await import("@tauri-apps/api/core");
  await invoke("plugin:clipboard-manager|write_text", { text });
}

export { isTauriWindow };
