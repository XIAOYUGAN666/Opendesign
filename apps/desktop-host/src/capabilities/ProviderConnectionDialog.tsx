import { useMemo, useState } from "react";
import { PlugZapIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { PluginCatalogEntry } from "@/lib/pluginCatalog";

export type ProviderConnectionRequest =
  | {
      mode: "managed-local";
      providerId: string;
    }
  | {
      mode: "remote-mcp";
      name: string;
      endpoint: string;
      auth: { type: "none" } | { type: "secretRef"; secretRef: string };
    };

type ProviderConnectionDialogProps = {
  catalog: PluginCatalogEntry[];
  disabled: boolean;
  onConnect: (request: ProviderConnectionRequest) => void;
};

export function ProviderConnectionDialog({
  catalog,
  disabled,
  onConnect,
}: ProviderConnectionDialogProps) {
  const [open, setOpen] = useState(false);
  const [mode, setMode] =
    useState<ProviderConnectionRequest["mode"]>("managed-local");
  const managedProviders = useMemo(
    () => catalog.filter((entry) => entry.kind === "mcp"),
    [catalog],
  );
  const [providerId, setProviderId] = useState(managedProviders[0]?.id ?? "");
  const [name, setName] = useState("");
  const [endpoint, setEndpoint] = useState("");
  const [authMode, setAuthMode] = useState<"none" | "secret-ref">("none");
  const [secretRef, setSecretRef] = useState("");

  const selectedProviderId = providerId || managedProviders[0]?.id || "";
  const canSubmit =
    mode === "managed-local"
      ? Boolean(selectedProviderId)
      : Boolean(name.trim() && endpoint.trim());

  return (
    <div className="space-y-3">
      <Button
        type="button"
        size="sm"
        variant="outline"
        disabled={disabled}
        onClick={() => setOpen((value) => !value)}
      >
        <PlugZapIcon className="size-3.5" />
        连接 Provider
      </Button>
      {open ? (
        <div
          role="dialog"
          aria-label="连接 Provider"
          className="space-y-3 rounded-md border border-border/60 p-3"
        >
          <label className="grid gap-1 text-xs font-medium">
            连接类型
            <select
              className="h-8 rounded-md border bg-background px-2 text-sm"
              aria-label="连接类型"
              value={mode}
              onChange={(event) =>
                setMode(event.target.value as ProviderConnectionRequest["mode"])
              }
            >
              <option value="managed-local">本地 Provider</option>
              <option value="remote-mcp">Remote MCP</option>
            </select>
          </label>

          {mode === "managed-local" ? (
            <label className="grid gap-1 text-xs font-medium">
              本地 Provider
              <select
                className="h-8 rounded-md border bg-background px-2 text-sm"
                aria-label="本地 Provider"
                value={selectedProviderId}
                onChange={(event) => setProviderId(event.target.value)}
              >
                {managedProviders.map((provider) => (
                  <option key={provider.id} value={provider.id}>
                    {provider.name}
                  </option>
                ))}
              </select>
            </label>
          ) : (
            <div className="grid gap-2">
              <label className="grid gap-1 text-xs font-medium">
                名称
                <Input
                  aria-label="名称"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                />
              </label>
              <label className="grid gap-1 text-xs font-medium">
                Endpoint
                <Input
                  aria-label="Endpoint"
                  value={endpoint}
                  onChange={(event) => setEndpoint(event.target.value)}
                />
              </label>
              <label className="grid gap-1 text-xs font-medium">
                认证
                <select
                  className="h-8 rounded-md border bg-background px-2 text-sm"
                  aria-label="认证"
                  value={authMode}
                  onChange={(event) =>
                    setAuthMode(event.target.value as "none" | "secret-ref")
                  }
                >
                  <option value="none">None</option>
                  <option value="secret-ref">Secret reference</option>
                </select>
              </label>
              {authMode === "secret-ref" ? (
                <label className="grid gap-1 text-xs font-medium">
                  Secret reference
                  <Input
                    aria-label="Secret reference"
                    value={secretRef}
                    onChange={(event) => setSecretRef(event.target.value)}
                  />
                </label>
              ) : null}
            </div>
          )}

          <div className="flex justify-end">
            <Button
              type="button"
              size="sm"
              disabled={!canSubmit || disabled}
              onClick={() => {
                onConnect(
                  mode === "managed-local"
                    ? { mode, providerId: selectedProviderId }
                    : {
                        mode,
                        name: name.trim(),
                        endpoint: endpoint.trim(),
                        auth:
                          authMode === "secret-ref"
                            ? { type: "secretRef", secretRef: secretRef.trim() }
                            : { type: "none" },
                      },
                );
                setOpen(false);
              }}
            >
              连接
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
