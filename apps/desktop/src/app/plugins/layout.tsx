import { Toaster } from "@/components/ui/toast";

export default function PluginsLayout({
  children,
}: {
  readonly children: React.ReactNode;
}) {
  return (
    <Toaster>
      <div className="flex h-full min-h-0 flex-col">
        <div className="min-h-0 flex-1">{children}</div>
      </div>
    </Toaster>
  );
}
