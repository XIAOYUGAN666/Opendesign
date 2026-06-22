export type PluginInstallState = "not_installed" | "installed";

export type PluginCatalogEntry = {
  id: string;
  name: string;
  version: string;
  description: string;
  kind: "mcp" | "native" | "frontend";
  installState: PluginInstallState;
};
