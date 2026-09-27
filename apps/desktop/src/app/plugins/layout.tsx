import { CatalogNav } from "@/components/plugins/catalog-nav";

export default function PluginsLayout({
  children,
}: {
  readonly children: React.ReactNode;
}) {
  return (
    <div className="flex h-full min-h-0 flex-col">
      <CatalogNav />
      <div className="min-h-0 flex-1">{children}</div>
    </div>
  );
}
