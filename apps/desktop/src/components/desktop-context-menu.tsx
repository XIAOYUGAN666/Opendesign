"use client";

import { ContextMenu } from "@base-ui/react/context-menu";
import {
  $createRangeSelectionFromDom,
  $setSelection,
  getNearestEditorFromDOMNode,
} from "lexical";
import { useState, type ReactNode } from "react";
import { useOverlayMenuLayer } from "@/components/ui/overlay-layer";
import { toast } from "@/components/ui/toast";
import {
  readDesktopClipboardText,
  writeDesktopClipboardText,
} from "@/lib/desktop/window";

type MenuTarget = {
  content: HTMLElement | null;
  editor: HTMLElement | null;
  selection: Range | null;
  selectedText: string;
};

function menuTarget(element: Element): MenuTarget {
  const editor = element.closest<HTMLElement>(
    '[contenteditable="true"][aria-label="消息输入框"], [contenteditable="true"][aria-label="编辑消息"]',
  );
  const selection = window.getSelection();
  const range = selection?.rangeCount ? selection.getRangeAt(0) : null;
  const editorRange =
    editor && range && editor.contains(range.commonAncestorContainer)
      ? range.cloneRange()
      : null;
  const viewport = element.closest('[data-slot="aui_thread-viewport"]');
  const main = document.querySelector<HTMLElement>(
    'main[aria-label="应用内容"]',
  );
  return {
    editor,
    selection: editorRange,
    selectedText: editorRange?.toString() ?? "",
    content:
      element.closest<HTMLElement>("input, textarea, [role=dialog]") ??
      (viewport ?? main)?.querySelector<HTMLElement>(
        '[data-slot="aui_message-group"]',
      ) ??
      main,
  };
}

function editorStillTargeted(editor: HTMLElement | null) {
  const focused = document.activeElement;
  return (
    editor?.isConnected &&
    !(
      focused instanceof HTMLElement &&
      focused !== editor &&
      (focused.isContentEditable || focused.matches("input, textarea"))
    )
  );
}

async function copyOrCut(target: MenuTarget, cut: boolean) {
  if (!target.selectedText) return;
  try {
    await writeDesktopClipboardText(target.selectedText);
    if (
      cut &&
      editorStillTargeted(target.editor) &&
      target.selection?.toString() === target.selectedText &&
      target.editor
    ) {
      const editor = getNearestEditorFromDOMNode(target.editor);
      if (
        !editor?.isEditable() ||
        editor.isComposing() ||
        !restoreEditor(target)
      )
        return;
      editor.update(() => {
        const selection = $createRangeSelectionFromDom(
          window.getSelection(),
          editor,
        );
        if (selection?.getTextContent() !== target.selectedText) return;
        $setSelection(selection);
        selection.removeText();
      });
    }
  } catch {
    toast.add({ title: "无法写入剪贴板", type: "error" });
  }
}

function restoreEditor(target: MenuTarget) {
  const { editor, selection } = target;
  if (!editor?.isConnected) return null;
  editor.focus({ preventScroll: true });
  const current = window.getSelection();
  if (selection && editor.contains(selection.commonAncestorContainer)) {
    current?.removeAllRanges();
    current?.addRange(selection);
  }
  return editor;
}

function selectAll(target: MenuTarget) {
  const content = restoreEditor(target) ?? target.content;
  if (!content?.isConnected) return;
  if (
    content instanceof HTMLInputElement ||
    content instanceof HTMLTextAreaElement
  ) {
    content.select();
    return;
  }
  const selection = window.getSelection();
  const range = document.createRange();
  range.selectNodeContents(content);
  selection?.removeAllRanges();
  selection?.addRange(range);
}

async function paste(target: MenuTarget) {
  try {
    const text = await readDesktopClipboardText();
    if (!text) return;
    if (!editorStillTargeted(target.editor)) return;
    const editor = restoreEditor(target);
    if (!editor) return;
    const data = new DataTransfer();
    data.setData("text/plain", text);
    // Use the editor's normal paste path so Lexical owns the draft and undo.
    editor.dispatchEvent(
      new ClipboardEvent("paste", {
        bubbles: true,
        cancelable: true,
        clipboardData: data,
      }),
    );
  } catch {
    toast.add({ title: "无法读取剪贴板", type: "error" });
  }
}

const itemClass =
  "flex cursor-default items-center justify-between gap-8 rounded-[var(--ds-radius-medium)] px-2 py-1.5 text-sm outline-none select-none data-highlighted:bg-[var(--ds-background-neutral-subtle-hovered)] data-disabled:opacity-50";

export function DesktopContextMenu({ children }: { children: ReactNode }) {
  const [target, setTarget] = useState<MenuTarget | null>(null);
  const layer = useOverlayMenuLayer();
  const canEditSelection = !!target?.selectedText;
  return (
    <ContextMenu.Root>
      <ContextMenu.Trigger
        className="flex h-dvh min-h-0 flex-col overflow-hidden bg-background text-foreground"
        onContextMenu={(event) => {
          if (
            event.defaultPrevented ||
            !(event.target instanceof Element) ||
            event.target.closest('[aria-label="窗口标题栏"], [role="menu"]')
          ) {
            event.preventBaseUIHandler();
            return;
          }
          setTarget(menuTarget(event.target));
        }}
      >
        {children}
      </ContextMenu.Trigger>
      <ContextMenu.Portal>
        <ContextMenu.Positioner style={{ zIndex: layer }}>
          <ContextMenu.Popup
            aria-label={target?.editor ? "编辑菜单" : "内容菜单"}
            finalFocus={false}
            className="min-w-32 rounded-[var(--ds-radius-large)] bg-[var(--ds-surface-overlay)] p-1 text-[var(--ds-text)] shadow-[var(--ds-shadow-overlay)] ring-1 ring-[var(--ds-border)] outline-none"
          >
            {target?.editor && (
              <>
                <ContextMenu.Item
                  className={itemClass}
                  disabled={!canEditSelection}
                  onClick={() => void copyOrCut(target, true)}
                >
                  剪切 <span className="text-muted-foreground">Ctrl+X</span>
                </ContextMenu.Item>
                <ContextMenu.Item
                  className={itemClass}
                  disabled={!canEditSelection}
                  onClick={() => void copyOrCut(target, false)}
                >
                  复制 <span className="text-muted-foreground">Ctrl+C</span>
                </ContextMenu.Item>
                <ContextMenu.Item
                  className={itemClass}
                  onClick={() => void paste(target)}
                >
                  粘贴 <span className="text-muted-foreground">Ctrl+V</span>
                </ContextMenu.Item>
              </>
            )}
            <ContextMenu.Item
              className={itemClass}
              disabled={!target?.editor && !target?.content}
              onClick={() => {
                if (target) requestAnimationFrame(() => selectAll(target));
              }}
            >
              全选{" "}
              {target?.editor && (
                <span className="text-muted-foreground">Ctrl+A</span>
              )}
            </ContextMenu.Item>
          </ContextMenu.Popup>
        </ContextMenu.Positioner>
      </ContextMenu.Portal>
    </ContextMenu.Root>
  );
}
