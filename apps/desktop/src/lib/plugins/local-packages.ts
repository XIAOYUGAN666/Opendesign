import { invoke, isTauri } from "@tauri-apps/api/core";
import Ajv2020 from "ajv/dist/2020";
import schema from "./generated/host-contract.v3.schema.json";
import type {
  PluginOperationV3,
  LocalCandidateView,
  LocalCommitResult,
  LocalPackageView,
  LocalUninstallResult,
  AvailableSkillPackageView,
  PackageSkillReferenceV1,
} from "./generated/host-contract.v3";
import { newRequestId } from "./client";

const ajv = new Ajv2020({ strict: true });
for (const format of ["uuid", "password", "uri", "email"])
  ajv.addFormat(format, true);
for (const format of ["uint32", "uint64"])
  ajv.addFormat(format, {
    type: "number",
    validate: (value: number) => Number.isSafeInteger(value) && value >= 0,
  });
ajv.addSchema(schema, "host");
const validators = new Map<string, ReturnType<typeof ajv.compile>>();
const invalid = () => ({ category: "contractViolation" });
function parse<T>(name: string, value: unknown): T {
  let validate = validators.get(name);
  if (!validate) {
    validate = ajv.compile({ $ref: `host#/$defs/${name}` });
    validators.set(name, validate);
  }
  if (!validate(value)) throw invalid();
  return value as T;
}
const isToken = (token: string) =>
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/u.test(token);
const isDigest = (digest: string) => /^sha256:[0-9a-f]{64}$/u.test(digest);
const isSkill = (skill: string) => /^[a-z][a-z0-9-]{0,63}$/u.test(skill);
const isPackage = (id: string) =>
  id.startsWith("local-")
    ? isToken(id.slice(6))
    : /^[a-z](?:[a-z0-9_.-]{0,126}[a-z0-9])?$/u.test(id) && !id.includes("..");
const isRevision = (revision: number) =>
  Number.isSafeInteger(revision) && revision > 0;
const validPackageView = (item: LocalPackageView) =>
  isPackage(item.packageId) &&
  isRevision(item.revision) &&
  isDigest(item.digest) &&
  item.skills.length > 0 &&
  item.skills.length <= 256 &&
  item.skills.every((skill) => isSkill(skill.skillId)) &&
  new Set(item.skills.map((skill) => skill.skillId)).size ===
    item.skills.length &&
  ((item.source === "local" &&
    item.packageId.startsWith("local-") &&
    item.version == null) ||
    (item.source === "official" &&
      !item.packageId.startsWith("local-") &&
      typeof item.version === "string"));

export interface LocalPackagesClient {
  references(): Promise<PackageSkillReferenceV1[]>;
  list(): Promise<LocalPackageView[]>;
  listAvailable(): Promise<AvailableSkillPackageView[]>;
  pick(targetPackageId: string | null): Promise<LocalCandidateView | null>;
  preview(token: string, skillId: string): Promise<string>;
  cancel(token: string): Promise<void>;
  confirm(
    token: string,
    digest: string,
    expectedRevision: number | null,
  ): Promise<LocalCommitResult>;
  reconcileConfirmation(
    token: string,
    digest: string,
  ): Promise<LocalCommitResult | null>;
  setEnabled(
    packageId: string,
    expectedRevision: number,
    enabled: boolean,
  ): Promise<LocalCommitResult>;
  setSkillEnabled(
    packageId: string,
    expectedRevision: number,
    skillId: string,
    enabled: boolean,
  ): Promise<LocalCommitResult>;
  readSkill(
    packageId: string,
    expectedRevision: number,
    skillId: string,
  ): Promise<string>;
  uninstall(
    packageId: string,
    expectedRevision: number,
  ): Promise<LocalUninstallResult>;
  reconcile(
    packageId: string,
    expectedRevision: number,
  ): Promise<LocalCommitResult>;
  installOfficial(packageId: string): Promise<PluginOperationV3>;
  listOperations(): Promise<PluginOperationV3[]>;
  updateOfficial(
    packageId: string,
    expectedRevision: number,
  ): Promise<PluginOperationV3>;
  previewAvailable(
    packageId: string,
    digest: string,
    skillId: string,
  ): Promise<string>;
}

export function createLocalPackagesClient({
  invokeImpl = invoke,
  isTauriRuntime = isTauri,
}: {
  invokeImpl?: typeof invoke;
  isTauriRuntime?: () => boolean;
} = {}): LocalPackagesClient {
  const call = async (command: string, args: Record<string, unknown>) => {
    if (!isTauriRuntime()) throw { category: "nativeUnavailable" };
    try {
      return await invokeImpl<unknown>(command, args);
    } catch (error) {
      const category =
        typeof error === "string"
          ? error
          : typeof error === "object" && error !== null && "category" in error
            ? error.category
            : undefined;
      throw {
        category:
          typeof category === "string" &&
          schema.$defs.PluginError.enum.includes(category as never)
            ? category
            : "hostUnavailable",
      };
    }
  };
  const markdown = (value: unknown) => {
    if (
      typeof value !== "string" ||
      new TextEncoder().encode(value).length > 512 * 1024
    )
      throw invalid();
    return value;
  };
  const officialOperation = async (
    command: string,
    request: Record<string, unknown>,
    packageId: string,
  ): Promise<PluginOperationV3> => {
    const operation = parse<PluginOperationV3>(
      "PluginOperationV3",
      await call(command, { request }),
    );
    if (operation.packageId !== packageId || !isToken(operation.operationId))
      throw invalid();
    return operation;
  };
  const mutation = async (
    command: string,
    request: Record<string, unknown>,
    packageId: string,
  ) => {
    const result = parse<LocalCommitResult>(
      "LocalCommitResult",
      await call(command, { request }),
    );
    if (
      result.package.packageId !== packageId ||
      !validPackageView(result.package)
    )
      throw invalid();
    return result;
  };
  return {
    async references() {
      const value = await call("list_package_skill_references", {});
      if (!Array.isArray(value) || value.length > 256) throw invalid();
      const items = value.map((item) =>
        parse<PackageSkillReferenceV1>("PackageSkillReferenceV1", item),
      );
      if (
        items.some(
          (item) =>
            !/^(?:package|plugin)-[0-9a-f]{16}--[a-z][a-z0-9-]{0,63}$/u.test(
              item.id,
            ) || !isDigest(item.digest),
        ) ||
        new Set(items.map((item) => item.id)).size !== items.length
      )
        throw invalid();
      return items;
    },
    async list() {
      const value = await call("list_local_packages", {});
      if (!Array.isArray(value) || value.length > 256) throw invalid();
      const items = value.map((item) =>
        parse<LocalPackageView>("LocalPackageView", item),
      );
      if (items.some((item) => !validPackageView(item))) throw invalid();
      return items;
    },
    async listAvailable() {
      const value = await call("list_available_skill_packages", {});
      if (!Array.isArray(value) || value.length > 64) throw invalid();
      const items = value.map((item) =>
        parse<AvailableSkillPackageView>("AvailableSkillPackageView", item),
      );
      if (
        items.some(
          (item) =>
            !isPackage(item.packageId) ||
            item.packageId.startsWith("local-") ||
            item.skills.length === 0 ||
            item.skills.length > 256 ||
            item.skills.some((skill) => !isSkill(skill.skillId)) ||
            new Set(item.skills.map((skill) => skill.skillId)).size !==
              item.skills.length,
        )
      )
        throw invalid();
      return items;
    },
    async pick(targetPackageId) {
      if (
        targetPackageId !== null &&
        (!isPackage(targetPackageId) || !targetPackageId.startsWith("local-"))
      )
        throw invalid();
      const result = await call("pick_local_package", {
        request: { targetPackageId },
      });
      if (result === null) return null;
      const candidate = parse<LocalCandidateView>("LocalCandidateView", result);
      if (
        !isToken(candidate.token) ||
        !isDigest(candidate.digest) ||
        !candidate.skills.length ||
        candidate.skills.some((skill) => !isSkill(skill.skillId))
      )
        throw invalid();
      return candidate;
    },
    async preview(token, skillId) {
      if (!isToken(token) || !isSkill(skillId)) throw invalid();
      return markdown(
        await call("preview_local_candidate", { request: { token, skillId } }),
      );
    },
    async cancel(token) {
      if (!isToken(token)) throw invalid();
      await call("cancel_local_candidate", { request: { token } });
    },
    async confirm(token, digest, expectedRevision) {
      if (
        !isToken(token) ||
        !isDigest(digest) ||
        (expectedRevision !== null && !isRevision(expectedRevision))
      )
        throw invalid();
      const result = parse<LocalCommitResult>(
        "LocalCommitResult",
        await call("confirm_local_package", {
          request: { token, digest, expectedRevision },
        }),
      );
      if (
        result.package.digest !== digest ||
        !validPackageView(result.package) ||
        result.package.source !== "local"
      )
        throw invalid();
      return result;
    },
    async reconcileConfirmation(token, digest) {
      if (!isToken(token) || !isDigest(digest)) throw invalid();
      const value = await call("reconcile_local_confirmation", {
        request: { token, digest },
      });
      if (value === null) return null;
      const result = parse<LocalCommitResult>("LocalCommitResult", value);
      if (
        result.package.digest !== digest ||
        !validPackageView(result.package) ||
        result.package.source !== "local"
      )
        throw invalid();
      return result;
    },
    async setEnabled(packageId, expectedRevision, enabled) {
      if (!isPackage(packageId) || !isRevision(expectedRevision))
        throw invalid();
      return mutation(
        "set_local_package_enabled",
        { packageId, expectedRevision, requestId: newRequestId(), enabled },
        packageId,
      );
    },
    async setSkillEnabled(packageId, expectedRevision, skillId, enabled) {
      if (
        !isPackage(packageId) ||
        !isRevision(expectedRevision) ||
        !isSkill(skillId)
      )
        throw invalid();
      return mutation(
        "set_local_skill_enabled",
        {
          packageId,
          expectedRevision,
          skillId,
          requestId: newRequestId(),
          enabled,
        },
        packageId,
      );
    },
    async readSkill(packageId, expectedRevision, skillId) {
      if (
        !isPackage(packageId) ||
        !isRevision(expectedRevision) ||
        !isSkill(skillId)
      )
        throw invalid();
      return markdown(
        await call("read_local_skill", {
          request: { packageId, expectedRevision, skillId },
        }),
      );
    },
    async uninstall(packageId, expectedRevision) {
      if (!isPackage(packageId) || !isRevision(expectedRevision))
        throw invalid();
      const result = parse<LocalUninstallResult>(
        "LocalUninstallResult",
        await call("uninstall_local_package", {
          request: { packageId, expectedRevision },
        }),
      );
      if (
        (result.removed && result.package != null) ||
        (!result.removed &&
          (!result.package ||
            result.package.packageId !== packageId ||
            !validPackageView(result.package)))
      )
        throw invalid();
      return result;
    },
    async reconcile(packageId, expectedRevision) {
      if (!isPackage(packageId) || !isRevision(expectedRevision))
        throw invalid();
      return mutation(
        "reconcile_local_package",
        { packageId, expectedRevision },
        packageId,
      );
    },
    async listOperations() {
      const value = await call("list_official_skill_operations", {});
      if (!Array.isArray(value) || value.length > 32) throw invalid();
      const operations = value.map((item) =>
        parse<PluginOperationV3>("PluginOperationV3", item),
      );
      if (
        new Set(operations.map((op) => op.operationId)).size !==
          operations.length ||
        operations.some(
          (op) =>
            !isToken(op.operationId) ||
            !isPackage(op.packageId) ||
            op.packageId.startsWith("local-"),
        )
      )
        throw invalid();
      return operations;
    },
    async installOfficial(packageId) {
      if (!isPackage(packageId) || packageId.startsWith("local-"))
        throw invalid();
      return officialOperation(
        "install_official_skill_package",
        { packageId },
        packageId,
      );
    },
    async updateOfficial(packageId, expectedRevision) {
      if (
        !isPackage(packageId) ||
        packageId.startsWith("local-") ||
        !isRevision(expectedRevision)
      )
        throw invalid();
      return officialOperation(
        "update_official_skill_package",
        { packageId, expectedRevision },
        packageId,
      );
    },
    async previewAvailable(packageId, digest, skillId) {
      if (
        !isPackage(packageId) ||
        packageId.startsWith("local-") ||
        !isDigest(digest) ||
        !isSkill(skillId)
      )
        throw invalid();
      return markdown(
        await call("preview_available_skill", {
          request: { packageId, digest, skillId },
        }),
      );
    },
  };
}
