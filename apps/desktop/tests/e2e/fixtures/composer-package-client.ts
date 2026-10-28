// Test-only Host projection; the Agent status response is routed in the spec.
export function createLocalPackagesClient() {
  return {
    references: async () =>
      ["first", "second"].map((name) => ({
        id: `package-0123456789abcdef--${name}`,
        name: `${name === "first" ? "First" : "Second"} skill`,
        description: "Fixture skill",
        digest: `sha256:${"a".repeat(64)}`,
      })),
  };
}
