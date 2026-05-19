import { useState } from 'react';

type MessageEditorProps = {
  initialContent: string;
  onSubmit: (nextContent: string) => Promise<void> | void;
  onCancel?: () => void;
  disabled?: boolean;
};

export default function MessageEditor({
  initialContent,
  onSubmit,
  onCancel,
  disabled = false,
}: MessageEditorProps) {
  const [value, setValue] = useState(initialContent);
  const [saving, setSaving] = useState(false);

  async function handleSave(): Promise<void> {
    const cleaned = value.trim();
    if (!cleaned || saving || disabled) {
      return;
    }
    setSaving(true);
    try {
      await onSubmit(cleaned);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="message-editor" data-testid="message-editor">
      <textarea
        className="message-editor-input"
        data-testid="message-editor-input"
        value={value}
        disabled={disabled || saving}
        onChange={(event) => setValue(event.target.value)}
      />
      <div className="message-editor-actions">
        <button
          className="message-editor-primary"
          data-testid="message-editor-save"
          type="button"
          disabled={disabled || saving || !value.trim()}
          onClick={() => void handleSave()}
        >
          {saving ? '保存中' : '保存并重算'}
        </button>
        <button
          className="message-editor-secondary"
          data-testid="message-editor-cancel"
          type="button"
          disabled={disabled || saving}
          onClick={onCancel}
        >
          取消
        </button>
      </div>
    </div>
  );
}
