"use client";

import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { PluginViewV1 } from "@/lib/plugins/generated/host-contract";

type RfemDetail = Extract<PluginViewV1["detail"], { kind: "dlubalRfem" }>;

export function RfemCredentialPanel({
  detail,
  busy,
  onDelete,
  onSave,
  onValidate,
}: {
  readonly detail: RfemDetail;
  readonly busy: boolean;
  readonly onDelete: () => Promise<void>;
  readonly onSave: (value: string) => Promise<void>;
  readonly onValidate: () => Promise<void>;
}) {
  const [value, setValue] = useState("");
  const [visible, setVisible] = useState(false);
  const save = async () => {
    const submitted = value;
    try {
      await onSave(submitted);
    } finally {
      setValue("");
    }
  };
  return (
    <section aria-labelledby="plugin-key-title" className="space-y-3">
      <div>
        <h3 className="font-medium" id="plugin-key-title">
          Dlubal API 密钥
        </h3>
        <p className="text-sm text-muted-foreground">
          {detail.credentialConfigured
            ? "已安全保存；原值不会显示。"
            : "请手动输入密钥。"}
        </p>
      </div>
      <div className="flex gap-2">
        <Input
          aria-label="Dlubal API 密钥"
          autoComplete="off"
          disabled={busy}
          onChange={(event) => setValue(event.target.value)}
          type={visible ? "text" : "password"}
          value={value}
        />
        <Button
          aria-label={visible ? "隐藏密钥" : "显示密钥"}
          onClick={() => setVisible((current) => !current)}
          size="icon"
          type="button"
          variant="outline"
        >
          {visible ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
        </Button>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button
          disabled={busy || value.length === 0}
          onClick={() => void save()}
          type="button"
        >
          {detail.credentialConfigured ? "替换" : "保存"}
        </Button>
        <Button
          disabled={busy || !detail.credentialConfigured}
          onClick={() => void onDelete()}
          type="button"
          variant="outline"
        >
          删除
        </Button>
        <Button
          disabled={busy || !detail.credentialConfigured}
          onClick={() => void onValidate()}
          type="button"
          variant="outline"
        >
          验证 Dlubal 密钥
        </Button>
      </div>
    </section>
  );
}
