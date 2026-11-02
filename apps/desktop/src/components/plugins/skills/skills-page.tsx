"use client";
import { Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { usePluginRuntime } from "@/components/plugins/plugins/plugin-runtime-provider";
import { CatalogSkeleton } from "@/components/plugins/catalog-skeleton";
import { LocalPackagesPageContent } from "./local-packages-page";
function SkillsContent() {
  const runtime = usePluginRuntime();
  const router = useRouter();
  const params = useSearchParams();
  const view = params.get("view") === "installed" ? "installed" : "discover";
  const navigate = (path: string, change: (query: URLSearchParams) => void) => {
    const next = new URLSearchParams(params);
    change(next);
    router.push(`${path}?${next}`, { scroll: false });
  };
  return (
    <LocalPackagesPageContent
      client={runtime.localClient}
      initialView={view}
      routeCategory={params.get("category")}
      selectedPackage={params.get("package")}
      onSelectPackage={(id) =>
        navigate("/plugins/skills", (next) => {
          if (id) next.set("package", id);
          else next.delete("package");
        })
      }
      onNavigateKind={(kind) => {
        if (kind === "plugin")
          navigate("/plugins", (next) => {
            next.delete("category");
            next.delete("package");
          });
      }}
      onViewChange={(value) =>
        navigate("/plugins/skills", (next) => {
          if (value === "installed") next.set("view", value);
          else next.delete("view");
        })
      }
      onNavigateCategory={(category) =>
        navigate("/plugins/skills", (next) => {
          if (category) next.set("category", category);
          else next.delete("category");
          next.delete("package");
        })
      }
    />
  );
}
export function SkillsPage() {
  return (
    <Suspense fallback={<CatalogSkeleton variant="list" />}>
      <SkillsContent />
    </Suspense>
  );
}
