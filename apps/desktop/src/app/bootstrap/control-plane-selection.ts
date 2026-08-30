import {
  type AgentServerControlPlane,
  createTauriAgentServerControlPlane,
} from "@/app/bootstrap/agent-server-control-plane";

type E2EControlPlaneModule =
  typeof import("@/app/bootstrap/e2e-agent-server-control-plane");
type LoadE2EControlPlane = () => Promise<E2EControlPlaneModule>;

/**
 * Selects the control-plane boundary without evaluating E2E configuration in
 * the default/production path. The E2E module is dynamically loaded only for
 * the explicit Vite `e2e` mode.
 */
export async function createAgentServerControlPlane(
  mode: string,
  readE2EAgentServerUrl: () => unknown,
  loadE2EControlPlane: LoadE2EControlPlane = () =>
    import("@/app/bootstrap/e2e-agent-server-control-plane"),
): Promise<AgentServerControlPlane> {
  if (mode !== "e2e") {
    return createTauriAgentServerControlPlane();
  }

  const { createE2eAgentServerControlPlane } = await loadE2EControlPlane();
  return createE2eAgentServerControlPlane(readE2EAgentServerUrl());
}
