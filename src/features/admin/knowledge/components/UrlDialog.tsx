import { X } from "lucide-react";
import { useState } from "react";

type UrlDialogProps = {
  onClose: () => void;
  onSubmit: (urls: string[]) => Promise<void>;
};

export function UrlDialog({ onClose, onSubmit }: UrlDialogProps) {
  const [value, setValue] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  async function submit(): Promise<void> {
    const urls = value
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);
    if (urls.length === 0) {
      return;
    }
    setIsSaving(true);
    try {
      await onSubmit(urls);
      onClose();
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div className="knowledge-dialog-backdrop" role="presentation">
      <section className="knowledge-dialog" role="dialog" aria-modal="true" aria-labelledby="url-dialog-title">
        <header>
          <h3 id="url-dialog-title">添加网址</h3>
          <button type="button" className="knowledge-icon-button" onClick={onClose} aria-label="关闭">
            <X size={17} />
          </button>
        </header>
        <label className="knowledge-field">
          <span>网址</span>
          <textarea
            value={value}
            onChange={(event) => setValue(event.target.value)}
            placeholder="请输入网址，多个网址用回车分隔"
            autoFocus
          />
        </label>
        <footer>
          <button type="button" className="knowledge-secondary-button" onClick={onClose}>
            取消
          </button>
          <button type="button" className="knowledge-primary-button" onClick={() => void submit()} disabled={isSaving}>
            确定
          </button>
        </footer>
      </section>
    </div>
  );
}
