import { invoke, isTauri } from "@tauri-apps/api/core";
import Ajv2020 from "ajv/dist/2020";

import schema from "./generated/host-contract.schema.json";
import type {
  PendingSkillImportV1,
  SkillCatalogEntryV1,
  SkillFilePreviewV1,
} from "./generated/host-contract";

const ajv = new Ajv2020({ strict: true });
ajv.addFormat("uint64", {
  type: "number",
  validate: (n: number) => Number.isSafeInteger(n) && n >= 0,
});
ajv.addSchema(schema, "skill-host");
const entry = ajv.compile<SkillCatalogEntryV1>({
  $ref: "skill-host#/$defs/SkillCatalogEntryV1",
});
const preview = ajv.compile<SkillFilePreviewV1>({
  $ref: "skill-host#/$defs/SkillFilePreviewV1",
});
const pending = ajv.compile<PendingSkillImportV1>({
  $ref: "skill-host#/$defs/PendingSkillImportV1",
});
const ID = /^[a-z][a-z0-9-]{0,63}$/u;
const FILE_ID = /^sf_[a-f0-9]{32}$/u;
const DIGEST = /^sha256:[a-f0-9]{64}$/u;

function invalid(): never {
  throw Object.freeze({ category: "contractViolation" });
}
function validEntry(value: unknown): SkillCatalogEntryV1 {
  if (
    !entry(value) ||
    !ID.test(value.id) ||
    !DIGEST.test(value.digest) ||
    value.files.some((file) => !FILE_ID.test(file.id))
  )
    return invalid();
  return value;
}

export type SkillHostClient = {
  list(): Promise<SkillCatalogEntryV1[]>;
  read(
    id: string,
    fileId: string,
    pendingToken?: string,
  ): Promise<SkillFilePreviewV1>;
  pickFolder(): Promise<PendingSkillImportV1 | null>;
  install(
    id: string,
    expectedDigest: string,
    pendingToken?: string,
  ): Promise<SkillCatalogEntryV1>;
  trust(
    id: string,
    digest: string,
    expectedRevision: number,
  ): Promise<SkillCatalogEntryV1>;
  uninstall(id: string, expectedRevision: number): Promise<SkillCatalogEntryV1>;
  reconcile(): Promise<void>;
};

export const skillBrowserFixtureLabel =
  !isTauri() && process.env.NEXT_PUBLIC_SKILL_E2E_FIXTURE === "1"
    ? "浏览器技能示例；安装与 Agent 状态不代表本机运行。"
    : null;

export function createSkillHostClient(
  invokeImpl: typeof invoke = invoke,
): SkillHostClient {
  async function call<T>(command: string, request?: object): Promise<T> {
    if (!isTauri()) {
      if (!skillBrowserFixtureLabel)
        throw Object.freeze({ category: "nativeRequired" });
      return fixture(command, request) as T;
    }
    return invokeImpl<T>(command, request ? { request } : undefined);
  }
  return {
    async list() {
      const values = await call<unknown>("list_skills");
      if (!Array.isArray(values) || values.length > 256) return invalid();
      return values.map(validEntry);
    },
    async read(id, fileId, pendingToken) {
      if (
        !ID.test(id) ||
        !FILE_ID.test(fileId) ||
        (pendingToken && pendingToken.length > 128)
      )
        return invalid();
      const value = await call<unknown>("read_skill_file", {
        id,
        fileId,
        pendingToken,
      });
      if (!preview(value) || value.sizeBytes > 8 * 1024 * 1024)
        return invalid();
      return value;
    },
    async pickFolder() {
      const value = await call<unknown>("pick_skill_folder");
      if (value === null) return null;
      if (!pending(value) || !value.token || value.token.length > 128)
        return invalid();
      validEntry(value.entry);
      return value;
    },
    async install(id, expectedDigest, pendingToken) {
      if (!ID.test(id) || !DIGEST.test(expectedDigest)) return invalid();
      return validEntry(
        await call("install_skill", { id, expectedDigest, pendingToken }),
      );
    },
    async trust(id, digest, expectedRevision) {
      if (
        !ID.test(id) ||
        !DIGEST.test(digest) ||
        !Number.isSafeInteger(expectedRevision)
      )
        return invalid();
      return validEntry(
        await call("confirm_local_skill_trust", {
          id,
          digest,
          expectedRevision,
        }),
      );
    },
    async uninstall(id, expectedRevision) {
      if (!ID.test(id) || !Number.isSafeInteger(expectedRevision))
        return invalid();
      return validEntry(
        await call("uninstall_skill", { id, expectedRevision }),
      );
    },
    async reconcile() {
      await call("reconcile_skills");
    },
  };
}

let fixtureEntry: SkillCatalogEntryV1 = {
  id: "rfem-timber-engineering",
  name: "RFEM 木结构工程",
  description: "用于 RFEM 木结构工程分析的技能包。",
  digest: `sha256:${"0".repeat(64)}`,
  source: "bundled",
  installState: "available",
  trustState: "notRequired",
  revision: 0,
  files: [
    {
      id: `sf_${"0".repeat(32)}`,
      displayName: "SKILL.md",
      kind: "markdown",
      sizeBytes: 35,
    },
  ],
};
function fixture(command: string, request?: object): unknown {
  if (command === "list_skills") {
    if (sessionStorage.getItem("skill-e2e-catalog-size") === "50") {
      return Array.from({ length: 50 }, (_, index) =>
        index === 0
          ? fixtureEntry
          : {
              ...fixtureEntry,
              id: `reference-fixture-${index}`,
              name: `浏览器技能 ${index}`,
            },
      );
    }
    return [fixtureEntry];
  }
  if (command === "read_skill_file")
    return {
      kind: "markdown",
      sizeBytes: 35,
      text: "# RFEM 木结构工程\n\n浏览器示例。",
    };
  if (command === "pick_skill_folder") return null;
  if (command === "install_skill") {
    fixtureEntry = { ...fixtureEntry, installState: "installed", revision: 1 };
    return fixtureEntry;
  }
  if (command === "uninstall_skill") {
    fixtureEntry = { ...fixtureEntry, installState: "available", revision: 2 };
    return fixtureEntry;
  }
  if (command === "reconcile_skills") return undefined;
  if (command === "confirm_local_skill_trust")
    return { ...fixtureEntry, trustState: "confirmed", revision: 2 };
  void request;
  return invalid();
}
