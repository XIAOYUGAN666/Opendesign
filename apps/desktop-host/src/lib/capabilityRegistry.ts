export type CapabilityExecution = "server" | "mcp" | "client";

export type CapabilitySnapshot = {
  capabilityId: string;
  providerId: string;
  domain: string;
  resourceType: string;
  actions: string[];
  risks: string[];
  execution: CapabilityExecution;
  displayName?: string;
  description?: string;
  sourceManifestId?: string;
  sourceManifestVersion?: string;
  profiles?: Record<string, unknown>;
};

export type CapabilityRegistrySnapshot = {
  version: number;
  capabilities: CapabilitySnapshot[];
};

export function findCapability(
  snapshot: CapabilityRegistrySnapshot | null,
  capabilityId: string,
) {
  return (
    snapshot?.capabilities.find(
      (capability) => capability.capabilityId === capabilityId,
    ) ?? null
  );
}

export function capabilitiesForProvider(
  snapshot: CapabilityRegistrySnapshot | null,
  providerId: string,
) {
  return (
    snapshot?.capabilities.filter(
      (capability) => capability.providerId === providerId,
    ) ?? []
  );
}
