"use client";

import { createLocalPackagesClient } from "@/lib/plugins/local-packages";
import { createPackageE2EClient } from "@/lib/plugins/package-e2e-client";
import { LocalPackagesPageContent } from "./local-packages-page";

const fixture =
  process.env.NODE_ENV !== "production" &&
  process.env.NEXT_PUBLIC_SKILL_E2E_FIXTURE === "1";
const client = fixture ? createPackageE2EClient() : createLocalPackagesClient();

export function SkillsPage() {
  return (
    <>
      <LocalPackagesPageContent client={client} />
      {fixture ? (
        <p role="note">
          SKILL_E2E_FIXTURE_ONLY：浏览器夹具不访问本机文件或 Agent。
        </p>
      ) : null}
    </>
  );
}
