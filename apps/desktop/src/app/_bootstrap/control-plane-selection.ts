import {
  type AgentServerControlPlane,
  createTauriAgentServerControlPlane,
  parseAgentServerConnection,
} from "@/app/_bootstrap/agent-server-control-plane";

type E2EControlPlaneModule =
  typeof import("@/app/_bootstrap/e2e-agent-server-control-plane");
type LoadE2EControlPlane = () => Promise<E2EControlPlaneModule>;

export type ControlPlaneSelectionOptions = {
  readonly e2eEnabled: string | undefined;
  readonly e2eAgentServerUrl: unknown;
  readonly loadE2EControlPlane?: LoadE2EControlPlane;
};

function hasValidE2EConfiguration(
  e2eEnabled: string | undefined,
  e2eAgentServerUrl: unknown,
) {
  if (e2eEnabled !== "1") return false;

  try {
    parseAgentServerConnection({
      agentServerUrl: e2eAgentServerUrl,
      assistantId: "agent",
    });
    return true;
  } catch {
    return false;
  }
}

/** Selects the browser-only E2E seam only for an explicit validated loopback URL. */
export async function createAgentServerControlPlane({
  e2eEnabled,
  e2eAgentServerUrl,
  loadE2EControlPlane = () =>
    import("@/app/_bootstrap/e2e-agent-server-control-plane"),
}: ControlPlaneSelectionOptions): Promise<AgentServerControlPlane> {
  if (!hasValidE2EConfiguration(e2eEnabled, e2eAgentServerUrl)) {
    return createTauriAgentServerControlPlane();
  }

  const { createE2eAgentServerControlPlane } = await loadE2EControlPlane();
  return createE2eAgentServerControlPlane(e2eAgentServerUrl);
}
