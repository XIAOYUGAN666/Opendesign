import type { LocalPackagesClient } from "./local-packages";
import type { LocalPackageView } from "./generated/host-contract.v3";

/** Deterministic browser fixture; it does not touch native files or an Agent. */
export function createPackageE2EClient(): LocalPackagesClient {
  const token = "9af13617-15fa-4ab8-8e3c-a261372c70cd";
  const digest = `sha256:${"a".repeat(64)}`;
  let item: LocalPackageView = {
    packageId: `local-${token}`,
    revision: 1,
    digest,
    enabled: true,
    uninstallPending: false,
    revoked: false,
    source: "local",
    version: null,
    skills: [
      {
        skillId: "first",
        name: "Fixture First",
        description: "First fixture skill",
        enabled: true,
      },
      {
        skillId: "second",
        name: "Fixture Second",
        description: `Second fixture skill ${"long description for checking layout and truncation ".repeat(20)}`,
        enabled: true,
      },
    ],
  };
  let installed = true;
  const result = () => ({ package: structuredClone(item), synced: false });
  return {
    references: async () => {
      const count =
        typeof window !== "undefined" &&
        sessionStorage.getItem("skill-e2e-catalog-size") === "50"
          ? 50
          : 1;
      return Array.from({ length: count }, (_, index) => ({
        id: `package-0000000000000000--example-${index}`,
        digest: `sha256:${"0".repeat(64)}`,
        name: index === 0 ? "示例技能" : `Fixture ${index}`,
        description: "Synthetic browser fixture",
      }));
    },
    list: async () => (installed ? [structuredClone(item)] : []),
    listAvailable: async () => [],
    listOperations: async () => [],
    pick: async () => ({ token, digest, skills: structuredClone(item.skills) }),
    preview: async (_token, id) => `# ${id}\n\nSynthetic browser fixture.`,
    cancel: async () => {},
    confirm: async () => {
      installed = true;
      return result();
    },
    reconcileConfirmation: async () => result(),
    setEnabled: async (_id, _revision, enabled) => {
      item = { ...item, revision: item.revision + 1, enabled };
      return result();
    },
    setSkillEnabled: async (_id, _revision, skillId, enabled) => {
      item = {
        ...item,
        revision: item.revision + 1,
        skills: item.skills.map((skill) =>
          skill.skillId === skillId ? { ...skill, enabled } : skill,
        ),
      };
      return result();
    },
    readSkill: async (_id, _revision, skillId) =>
      `# ${skillId}\n\nSynthetic browser fixture.`,
    uninstall: async () => {
      installed = false;
      return { removed: true, package: null };
    },
    reconcile: async () => result(),
    installOfficial: async () => {
      throw { category: "invalidContract" };
    },
    updateOfficial: async () => {
      throw { category: "invalidContract" };
    },
    previewAvailable: async () => {
      throw { category: "invalidContract" };
    },
  };
}
